"""Application factory."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from rag_platform import __version__
from rag_platform.api.errors import install_error_handlers
from rag_platform.api.logging_setup import configure_logging
from rag_platform.api.middleware import RequestContextMiddleware
from rag_platform.api.routes import health, identity
from rag_platform.bootstrap import Container, build_container
from rag_platform.config import Settings


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level)
    production = settings.environment == "prod"

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if container is None:
            app.state.container = await build_container(settings)
        yield

    app = FastAPI(
        title="Enterprise RAG Platform",
        version=__version__,
        lifespan=lifespan,
        docs_url=None if production else "/docs",
        redoc_url=None,
        openapi_url=None if production else "/openapi.json",
    )
    if container is not None:
        app.state.container = container
    app.add_middleware(RequestContextMiddleware)
    install_error_handlers(app)
    app.include_router(health.router)
    app.include_router(identity.router)
    return app
