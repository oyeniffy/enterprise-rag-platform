"""Enforces the layering from the system design: core code depends on ports, never on adapters.

These are checked by reading the source, so a violation fails CI before it can ship.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src" / "rag_platform"

SDKS_AND_FRAMEWORKS = (
    "fastapi",
    "starlette",
    "uvicorn",
    "httpx",
    "httpx2",
    "jwt",
    "azure",
    "boto3",
    "psycopg",
    "sqlalchemy",
)

# package directory -> module prefixes it must never import
RULES: dict[str, tuple[str, ...]] = {
    "domain": (
        "rag_platform.adapters",
        "rag_platform.ports",
        "rag_platform.api",
        "rag_platform.bootstrap",
        *SDKS_AND_FRAMEWORKS,
    ),
    "ports": (
        "rag_platform.adapters",
        "rag_platform.api",
        "rag_platform.bootstrap",
        *SDKS_AND_FRAMEWORKS,
    ),
    "services": (
        "rag_platform.adapters",
        "rag_platform.api",
        "rag_platform.bootstrap",
        *SDKS_AND_FRAMEWORKS,
    ),
    "adapters": ("rag_platform.api", "rag_platform.bootstrap"),
    # The API talks to ports through the container; only bootstrap may pick adapters.
    "api": (
        "rag_platform.adapters",
        "azure",
        "boto3",
        "psycopg",
        "sqlalchemy",
    ),
}

# single modules at the package root
ROOT_MODULE_RULES: dict[str, tuple[str, ...]] = {
    "config.py": ("rag_platform.adapters", "rag_platform.api", "rag_platform.bootstrap"),
}


def imported_modules(path: Path) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules.add(node.module)
    return modules


def violations(files: list[Path], forbidden: tuple[str, ...]) -> list[str]:
    found = []
    for path in files:
        for module in sorted(imported_modules(path)):
            if any(module == prefix or module.startswith(prefix + ".") for prefix in forbidden):
                found.append(f"{path.name} imports {module}")
    return found


@pytest.mark.parametrize("package", sorted(RULES))
def test_package_respects_its_boundaries(package: str) -> None:
    files = sorted((SRC / package).rglob("*.py"))
    assert files, f"no source files found for {package}: the check would pass vacuously"
    assert violations(files, RULES[package]) == []


@pytest.mark.parametrize("module", sorted(ROOT_MODULE_RULES))
def test_root_module_respects_its_boundaries(module: str) -> None:
    path = SRC / module
    assert path.is_file()
    assert violations([path], ROOT_MODULE_RULES[module]) == []


def test_only_bootstrap_wires_adapters_into_the_service() -> None:
    importers = {
        path.relative_to(SRC).as_posix()
        for path in SRC.rglob("*.py")
        if "adapters" not in path.relative_to(SRC).parts
        and any(m.startswith("rag_platform.adapters") for m in imported_modules(path))
    }
    assert importers == {"bootstrap.py"}


def test_the_checker_detects_a_violation(tmp_path: Path) -> None:
    bad = tmp_path / "bad.py"
    bad.write_text("import azure.storage.blob\nfrom rag_platform.adapters.local import x\n")
    found = violations([bad], RULES["domain"])
    assert len(found) == 2
