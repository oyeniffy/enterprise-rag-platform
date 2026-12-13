"""Liveness and readiness probes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from rag_platform.api.deps import get_container
from rag_platform.bootstrap import Container, check_readiness

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    """Liveness: the process is up. Does no dependency work."""
    return {"status": "ok"}


@router.get("/readyz")
async def readyz(container: Annotated[Container, Depends(get_container)]) -> JSONResponse:
    """Readiness: the service can do useful work."""
    checks = await check_readiness(container)
    ready = all(value == "ok" for value in checks.values())
    return JSONResponse(
        {"status": "ready" if ready else "not_ready", "checks": checks},
        status_code=200 if ready else 503,
    )
