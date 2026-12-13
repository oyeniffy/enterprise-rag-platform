"""Print a development bearer token for the local profile.

Reads RAG_SECRET_DEV_TOKEN_SECRET from the environment or from ./.env.
Example: python scripts/dev_token.py --tenant tenant-a --group staff
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from pydantic import SecretStr

from rag_platform.adapters.local.dev_tokens import issue_dev_token
from rag_platform.config import Settings

_NAME = "RAG_SECRET_DEV_TOKEN_SECRET"


def _read_secret() -> str:
    value = os.environ.get(_NAME, "")
    if value:
        return value
    env_file = Path(".env")
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            key, _, raw = line.partition("=")
            if key.strip() == _NAME and raw.strip():
                return raw.strip()
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--subject", default="dev-user")
    parser.add_argument("--tenant", default="tenant-a")
    parser.add_argument("--group", action="append", default=[], help="group id (repeatable)")
    parser.add_argument("--role", action="append", default=[], help="role (repeatable)")
    parser.add_argument("--ttl", type=int, default=3600, help="lifetime in seconds")
    args = parser.parse_args()

    secret = _read_secret()
    if not secret:
        print(f"{_NAME} is not set. Run 'make env' first.", file=sys.stderr)
        return 1
    settings = Settings()
    print(
        issue_dev_token(
            secret=SecretStr(secret),
            subject=args.subject,
            tenant_id=args.tenant,
            issuer=settings.auth_issuer,
            audience=settings.auth_audience,
            groups=args.group,
            roles=args.role,
            ttl_s=args.ttl,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
