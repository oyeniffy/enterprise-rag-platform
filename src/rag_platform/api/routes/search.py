"""Retrieval-only search: authorized passages, no generation yet."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from rag_platform.api.deps import get_container, get_principal
from rag_platform.bootstrap import Container
from rag_platform.domain.identity import Principal

router = APIRouter(prefix="/v1", tags=["search"])


class SearchBody(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=8, ge=1, le=20)


class PassageOut(BaseModel):
    chunk_id: str
    document_id: str
    version_id: str
    score: float
    text: str
    source_location: str


class SearchOut(BaseModel):
    results: list[PassageOut]


@router.post("/search", response_model=SearchOut)
async def search(
    body: SearchBody,
    principal: Annotated[Principal, Depends(get_principal)],
    container: Annotated[Container, Depends(get_container)],
) -> SearchOut:
    found = await container.retrieval.retrieve(principal, body.query, body.top_k)
    return SearchOut(
        results=[
            PassageOut(
                chunk_id=item.chunk_id,
                document_id=item.document_id,
                version_id=item.version_id,
                score=item.score,
                text=item.text,
                source_location=item.source_location,
            )
            for item in found
        ]
    )
