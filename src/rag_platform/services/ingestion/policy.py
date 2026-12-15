"""Who may ingest, and which access control lists they may assign (deny by default)."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Collection

from rag_platform.domain.identity import Principal
from rag_platform.ports.errors import AuthorizationError, InvalidRequestError

KNOWLEDGE_OWNER = "knowledge_owner"
_PRINCIPAL = re.compile(r"^[ug]:[A-Za-z0-9_.@-]{1,128}$")


def require_knowledge_owner(principal: Principal) -> None:
    if KNOWLEDGE_OWNER not in principal.roles:
        raise AuthorizationError("the knowledge_owner role is required")


def resolve_acl(principal: Principal, requested: Collection[str] | None) -> frozenset[str]:
    """No ACL means the uploader alone. An uploader can only grant access to themselves and
    to groups they belong to, so nobody can widen access beyond their own reach."""
    if not requested:
        return frozenset({f"u:{principal.subject}"})
    wanted = frozenset(requested)
    if any(not _PRINCIPAL.fullmatch(item) for item in wanted):
        raise InvalidRequestError("an ACL entry is malformed")
    if not wanted <= principal.principal_ids:
        raise AuthorizationError("access can only be granted to principals within your scope")
    return wanted


def acl_revision(acl: frozenset[str]) -> str:
    """Stable fingerprint of an ACL; a different ACL is a different revision."""
    return hashlib.sha256("\n".join(sorted(acl)).encode()).hexdigest()[:16]
