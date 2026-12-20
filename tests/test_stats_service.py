"""Tests for StatsService with a fake blob store: no network, no FastAPI."""

import io

import h5py
import numpy as np
import pytest

from simrunner.errors import NotFound, StorageUnavailable
from simrunner.services.stats import StatsService

BASE = "users/0/simulations/sim/"


def make_output(fluid_pressure: list[float]) -> bytes:
    """A tiny HDF5 output file, built in memory."""
    buf = io.BytesIO()
    with h5py.File(buf, "w") as f:
        f["fluid/pressure"] = np.array(fluid_pressure)
        f["fluid/velocity"] = np.zeros((len(fluid_pressure), 3))
    return buf.getvalue()


class FakeStore:
    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = files

    async def list_names(self, prefix: str) -> list[str]:
        return [n for n in self.files if n.startswith(prefix)]

    async def download(self, name: str) -> bytes:
        return self.files[name]


class FailingStore(FakeStore):
    """Lists files normally, but every download fails as if Azure were down."""

    async def download(self, name: str) -> bytes:
        raise StorageUnavailable("blob storage unreachable")


def two_outputs() -> dict[str, bytes]:
    return {BASE + "output_0.hdf5": make_output([1.0, 2.0]), BASE + "output_1.hdf5": make_output([3.0, 4.0])}


async def test_average_pools_two_outputs() -> None:
    value, count = await StatsService(FakeStore(two_outputs())).statistic(
        "0", "sim", "pressure", "average", [0, 1], ["fluid"]
    )
    assert (value, count) == (2.5, 4)


async def test_unknown_output_raises_not_found() -> None:
    with pytest.raises(NotFound, match="outputs not found"):
        await StatsService(FakeStore(two_outputs())).statistic("0", "sim", "pressure", "max", [0, 7], ["fluid"])


async def test_unknown_part_raises_not_found() -> None:
    with pytest.raises(NotFound, match="parts not found"):
        await StatsService(FakeStore(two_outputs())).statistic("0", "sim", "pressure", "max", [0], ["nope"])


async def test_unknown_simulation_raises_not_found() -> None:
    with pytest.raises(NotFound, match="simulation 'other' not found"):
        await StatsService(FakeStore(two_outputs())).output_numbers("0", "other")


async def test_download_failure_is_not_wrapped_in_exception_group() -> None:
    # The TaskGroup wraps errors in an ExceptionGroup; the service must unwrap it,
    # or the API's StorageUnavailable handler (502) would never match.
    with pytest.raises(StorageUnavailable):
        await StatsService(FailingStore(two_outputs())).statistic("0", "sim", "pressure", "max", [0, 1], ["fluid"])


async def test_parts_come_from_the_first_output() -> None:
    assert await StatsService(FakeStore(two_outputs())).parts("0", "sim") == ["fluid"]
