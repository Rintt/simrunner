"""SimRunner API. Run: uv run uvicorn simrunner.main:app --reload"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from simrunner.api.routes import router
from simrunner.config import settings
from simrunner.errors import NotFound, StorageUnavailable
from simrunner.services.stats import StatsService
from simrunner.storage.blob import AzureBlobStore


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    engine = create_async_engine(settings.database_url)  # new
    app.state.sessions = async_sessionmaker(engine, expire_on_commit=False)  # new
    async with httpx.AsyncClient(timeout=settings.timeout_seconds) as client:  # one client, one connection pool
        app.state.stats = StatsService(AzureBlobStore(client, settings.container_url))
        yield  # the app runs here
    # leaving the "async with" closes the client and its connections
    await engine.dispose()  # new


app = FastAPI(title="SimRunner", lifespan=lifespan)
app.include_router(router)


def error(status: int, type_: str, msg: str) -> JSONResponse:
    """The same shape as FastAPI's own 422 errors, so clients need one way to read errors."""
    return JSONResponse(status_code=status, content={"detail": [{"type": type_, "loc": [], "msg": msg}]})


@app.exception_handler(NotFound)
async def not_found(request: Request, exc: NotFound) -> JSONResponse:
    return error(404, "not_found", str(exc))


@app.exception_handler(StorageUnavailable)
async def storage_unavailable(request: Request, exc: StorageUnavailable) -> JSONResponse:
    return error(502, "blob_storage_error", str(exc))
