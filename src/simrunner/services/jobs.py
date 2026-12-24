"""Business logic for jobs."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from simrunner.errors import NotFound
from simrunner.storage.jobs import JobRepository
from simrunner.storage.tables import Job, Simulation


class JobService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._jobs = JobRepository(session)

    async def create(self, simulation_id: int, parameters: dict[str, Any]) -> Job:
        if await self._session.get(Simulation, simulation_id) is None:
            raise NotFound(f"simulation {simulation_id} not found")
        job = await self._jobs.add(simulation_id, parameters)
        await self._session.commit()
        return job
