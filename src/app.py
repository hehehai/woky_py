import contextlib
from logging import Logger
from typing import AsyncIterator, TypedDict
from fastapi import FastAPI
from fastapi.routing import APIRoute
from sqlalchemy.engine import Engine
import structlog
from fastapi.middleware.cors import CORSMiddleware
from redis import Redis

from src.api import router
from src.config import settings
from src.exception_handlers import add_exception_handlers
from src.kit.db.postgres import (
    AsyncEngine,
    AsyncSessionMaker,
    SyncSessionMaker,
    create_async_sessionmaker,
    create_sync_sessionmaker,
)
from src.middlewares import LogCorrelationIdMiddleware
from src.openapi import OPENAPI_PARAMETERS, APITag
from src.postgres import AsyncSessionMiddleware, create_async_engine, create_sync_engine
from src.redis import create_redis
from src.routes.healthz.route import router as health_router

log: Logger = structlog.get_logger()


def configure_cors(app: FastAPI) -> None:
    """Configure CORS for the FastAPI application."""

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


class State(TypedDict):
    async_engine: AsyncEngine
    async_sessionmaker: AsyncSessionMaker
    sync_engine: Engine
    sync_sessionmaker: SyncSessionMaker

    redis: Redis


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[State]:
    log.info("Starting Woky API")

    async_engine = create_async_engine("app")
    async_sessionmaker = create_async_sessionmaker(async_engine)

    sync_engine = create_sync_engine("app")
    sync_sessionmaker = create_sync_sessionmaker(sync_engine)

    redis = create_redis("app")

    log.info(f"Woky API started on {settings.ENV.value}")

    yield {
        "async_engine": async_engine,
        "async_sessionmaker": async_sessionmaker,
        "sync_engine": sync_engine,
        "sync_sessionmaker": sync_sessionmaker,
        "redis": redis,
    }

    await redis.close(True)
    await async_engine.dispose()
    sync_engine.dispose()

    log.info("Woky API stopped")


def generate_unique_openapi_id(route: APIRoute) -> str:
    parts = [str(tag) for tag in route.tags if tag not in APITag] + [route.name]
    return ":".join(parts)


def create_app() -> FastAPI:
    app = FastAPI(
        generate_unique_id_function=generate_unique_openapi_id,
        lifespan=lifespan,
        **OPENAPI_PARAMETERS,
    )

    # app.add_middleware(rate_limit.get_middleware)
    # app.add_middleware(AuthSubjectMiddleware)
    # app.add_middleware(FlushEnqueuedWorkerJobsMiddleware)
    app.add_middleware(AsyncSessionMiddleware)
    app.add_middleware(LogCorrelationIdMiddleware)

    configure_cors(app)

    add_exception_handlers(app)

    # /healthz
    app.include_router(health_router)

    app.include_router(router)

    return app


app = create_app()
