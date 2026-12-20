"""Business logic of the statistics API: which outputs and parts exist, and the pooled statistic."""

import asyncio
import io
import re

import h5py

from simrunner.calculations import Stat, Values, compute_statistic
from simrunner.errors import NotFound
from simrunner.storage.blob import BlobStore

OutputData = dict[str, dict[str, Values]]  # {part: {attribute: array}}


def parse_output(raw: bytes) -> OutputData:
    """Blocking: parse an HDF5 file from bytes. Call it via asyncio.to_thread."""
    with h5py.File(io.BytesIO(raw), "r") as f:
        return {part: {attr: f[part][attr][()] for attr in f[part]} for part in f}


class StatsService:
    def __init__(self, store: BlobStore) -> None:
        self._store = store

    async def simulations(self, user_id: str) -> list[str]:
        prefix = f"users/{user_id}/simulations/"
        sims = sorted({name.removeprefix(prefix).split("/")[0] for name in await self._store.list_names(prefix)})
        if not sims:
            raise NotFound(f"user {user_id!r} not found")
        return sims

    async def output_numbers(self, user_id: str, simulation: str) -> list[int]:
        prefix = f"users/{user_id}/simulations/{simulation}/"  # trailing / so "dambreak" doesn't match "dambreak2"
        numbers = []
        for name in await self._store.list_names(prefix):
            m = re.fullmatch(r"output_(\d+)\.hdf5", name.removeprefix(prefix))
            if m:
                numbers.append(int(m.group(1)))
        if not numbers:
            raise NotFound(f"simulation {simulation!r} not found for user {user_id!r}")
        return sorted(numbers)

    async def load_output(self, user_id: str, simulation: str, output: int) -> OutputData:
        raw = await self._store.download(f"users/{user_id}/simulations/{simulation}/output_{output}.hdf5")
        return await asyncio.to_thread(parse_output, raw)  # h5py blocks, so keep it off the event loop

    async def parts(self, user_id: str, simulation: str) -> list[str]:
        first = (await self.output_numbers(user_id, simulation))[0]  # parts are the same in every output
        return list(await self.load_output(user_id, simulation, first))

    async def statistic(
        self, user_id: str, simulation: str, attribute: str, stat: Stat, outputs: list[int], parts: list[str]
    ) -> tuple[float, int]:
        """One statistic over all selected outputs and parts, pooled. Returns (value, number of values)."""
        available = await self.output_numbers(user_id, simulation)
        missing = [n for n in outputs if n not in available]
        if missing:  # checked before any download, so a bad request costs no bandwidth
            raise NotFound(f"outputs not found: {missing}, available: {available}")

        try:
            async with asyncio.TaskGroup() as tg:
                tasks = [tg.create_task(self.load_output(user_id, simulation, n)) for n in outputs]
        except ExceptionGroup as eg:
            # A TaskGroup wraps failures in an ExceptionGroup. Re-raise the first one,
            # so callers (and the API's error handlers) see a plain NotFound or StorageUnavailable.
            raise eg.exceptions[0] from eg

        arrays: list[Values] = []
        for task in tasks:
            data = task.result()
            unknown = [p for p in parts if p not in data]
            if unknown:
                raise NotFound(f"parts not found: {unknown}, available: {list(data)}")
            arrays += [data[part][attribute] for part in parts]
        return compute_statistic(arrays, stat)
