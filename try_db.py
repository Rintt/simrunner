import asyncio

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from simrunner.config import settings
from simrunner.storage.jobs import JobRepository
from simrunner.storage.tables import Job, Simulation


async def main() -> None:
    engine = create_async_engine(settings.database_url)

    async with AsyncSession(engine) as session:
        simulation = Simulation(user_id="0", name="dambreak")
        session.add(simulation)
        await session.flush()
        job = await JobRepository(session).add(simulation.id, {"resolution": 0.01})
        print("saved:", job.id, job.status)
        await session.commit()

    async with AsyncSession(engine) as session:
        count = await session.scalar(select(func.count()).select_from(Job))
        print("jobs in the database:", count)

    await engine.dispose()


asyncio.run(main())
