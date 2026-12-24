import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from simrunner.storage.tables import Job


class JobRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, simulation_id: int, parameters: dict[str, Any]) -> Job:
        job = Job(simulation_id=simulation_id, parameters=parameters)
        self._session.add(job)
        await self._session.flush()  # sends the INSERT, so the database fills in id and status
        return job

    async def get(self, job_id: uuid.UUID) -> Job | None:
        return await self._session.get(Job, job_id)
