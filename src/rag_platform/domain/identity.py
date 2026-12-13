"""Identity types shared by every layer."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

TENANT_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$"


class Principal(BaseModel):
    """An authenticated caller. Only a TokenValidator creates these."""

    model_config = ConfigDict(frozen=True)

    subject: str = Field(min_length=1, max_length=128)
    tenant_id: str = Field(pattern=TENANT_ID_PATTERN)
    group_ids: frozenset[str] = frozenset()
    roles: frozenset[str] = frozenset()

    @property
    def principal_ids(self) -> frozenset[str]:
        """Stable identifiers used in access-control filters (`u:` user, `g:` group)."""
        return frozenset({f"u:{self.subject}", *(f"g:{group}" for group in self.group_ids)})
