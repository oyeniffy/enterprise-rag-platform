"""Who am I: exercises authentication end to end."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from rag_platform.api.deps import get_principal
from rag_platform.domain.identity import Principal

router = APIRouter(prefix="/v1", tags=["identity"])


class WhoAmI(BaseModel):
    subject: str
    tenant_id: str
    group_count: int
    roles: list[str]


@router.get("/whoami", response_model=WhoAmI)
async def whoami(principal: Annotated[Principal, Depends(get_principal)]) -> WhoAmI:
    return WhoAmI(
        subject=principal.subject,
        tenant_id=principal.tenant_id,
        group_count=len(principal.group_ids),
        roles=sorted(principal.roles),
    )
