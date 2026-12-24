"""HTTP routes. They parse the request, call the service, and return a response model."""

import uuid
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from simrunner.api.models import Health, JobCreate, JobResponse, Simulation, StatsQuery, StatsResponse, UserId
from simrunner.errors import NotFound
from simrunner.services.jobs import JobService
from simrunner.services.stats import StatsService
from simrunner.storage.jobs import JobRepository

router = APIRouter()


def get_stats(request: Request) -> StatsService:
    stats: StatsService = request.app.state.stats  # created once in the lifespan
    return stats


Stats = Annotated[StatsService, Depends(get_stats)]


@router.get("/health")
async def health() -> Health:
    """Liveness check. Doesn't call Azure."""
    return Health(status="ok")


@router.get("/users/{user_id}/simulations")
async def list_simulations(user_id: UserId, stats: Stats) -> list[str]:
    return await stats.simulations(user_id)


@router.get("/users/{user_id}/simulations/{simulation}/outputs")
async def list_outputs(user_id: UserId, simulation: Simulation, stats: Stats) -> list[int]:
    return await stats.output_numbers(user_id, simulation)


@router.get("/users/{user_id}/simulations/{simulation}/parts")
async def list_parts(user_id: UserId, simulation: Simulation, stats: Stats) -> list[str]:
    return await stats.parts(user_id, simulation)


@router.get("/users/{user_id}/simulations/{simulation}/stats")
async def get_statistic(
    user_id: UserId, simulation: Simulation, query: Annotated[StatsQuery, Query()], stats: Stats
) -> StatsResponse:
    """One statistic of one attribute, over the selected outputs and parts (values pooled)."""
    value, count = await stats.statistic(user_id, simulation, query.attribute, query.stat, query.outputs, query.parts)
    return StatsResponse(
        user_id=user_id,
        simulation=simulation,
        attribute=query.attribute,
        stat=query.stat,
        outputs=query.outputs,
        parts=query.parts,
        count=count,
        value=value,
    )


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessions() as session:
        yield session


Session = Annotated[AsyncSession, Depends(get_session)]


@router.get("/jobs/{job_id}")
async def get_job(job_id: uuid.UUID, session: Session) -> JobResponse:
    job = await JobRepository(session).get(job_id)
    if job is None:
        raise NotFound(f"job {job_id} not found")
    return JobResponse.model_validate(job)


@router.post("/jobs", status_code=201)
async def create_job(body: JobCreate, session: Session) -> JobResponse:
    # TODO 1: create the job with JobService(session), using body.simulation_id and body.parameters
    job_service = JobService(session)
    job = await job_service.create(body.simulation_id, body.parameters)
    # TODO 2: return it as a JobResponse, exactly as get_job does
    return JobResponse.model_validate(job)
