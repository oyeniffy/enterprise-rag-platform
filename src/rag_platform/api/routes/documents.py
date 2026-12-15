"""Document ingestion endpoints (requires the knowledge_owner role)."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, Field

from rag_platform.api.deps import get_container, get_principal
from rag_platform.bootstrap import Container
from rag_platform.domain.identity import Principal

router = APIRouter(prefix="/v1", tags=["documents"])
_ID = r"^[0-9a-f]{32}$"
DocumentId = Annotated[str, Path(pattern=_ID)]
VersionId = Annotated[str, Path(pattern=_ID)]


class SubmitDocument(BaseModel):
    source_id: str = Field(min_length=1, max_length=128)
    external_key: str = Field(min_length=1, max_length=512)
    mime_type: Literal["text/plain", "text/markdown"]
    content: str = Field(min_length=1)
    acl: list[str] | None = Field(default=None, max_length=100)


class SubmissionOut(BaseModel):
    document_id: str
    version_id: str
    state: str
    unchanged: bool


class DocumentOut(BaseModel):
    document_id: str
    active_version_id: str | None


class VersionOut(BaseModel):
    version_id: str
    state: str
    failure_reason: str | None


class DeletionOut(BaseModel):
    document_id: str
    status: str


@router.post("/documents", status_code=202, response_model=SubmissionOut)
async def submit_document(
    body: SubmitDocument,
    principal: Annotated[Principal, Depends(get_principal)],
    container: Annotated[Container, Depends(get_container)],
) -> SubmissionOut:
    result = await container.ingestion.submit(
        principal,
        source_id=body.source_id,
        external_key=body.external_key,
        mime_type=body.mime_type,
        data=body.content.encode("utf-8"),
        acl=body.acl,
    )
    return SubmissionOut(
        document_id=result.document_id,
        version_id=result.version_id,
        state=result.state.value,
        unchanged=result.unchanged,
    )


@router.get("/documents/{document_id}", response_model=DocumentOut)
async def get_document(
    document_id: DocumentId,
    principal: Annotated[Principal, Depends(get_principal)],
    container: Annotated[Container, Depends(get_container)],
) -> DocumentOut:
    document = await container.ingestion.get_document(principal, document_id)
    return DocumentOut(
        document_id=document.document_id, active_version_id=document.active_version_id
    )


@router.get("/documents/{document_id}/versions/{version_id}", response_model=VersionOut)
async def get_version(
    document_id: DocumentId,
    version_id: VersionId,
    principal: Annotated[Principal, Depends(get_principal)],
    container: Annotated[Container, Depends(get_container)],
) -> VersionOut:
    version = await container.ingestion.get_version(principal, document_id, version_id)
    return VersionOut(
        version_id=version.version_id,
        state=version.state.value,
        failure_reason=version.failure_reason,
    )


@router.delete("/documents/{document_id}", status_code=202, response_model=DeletionOut)
async def delete_document(
    document_id: DocumentId,
    principal: Annotated[Principal, Depends(get_principal)],
    container: Annotated[Container, Depends(get_container)],
) -> DeletionOut:
    await container.ingestion.delete(principal, document_id)
    return DeletionOut(document_id=document_id, status="deleted")
