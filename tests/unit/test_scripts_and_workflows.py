"""The verification kit itself: scripts parse, workflows are safe, docs point at real files."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(os.name == "nt" or shutil.which("bash") is None, reason="needs a POSIX bash")
def test_the_demo_script_has_valid_shell_syntax() -> None:
    result = subprocess.run(  # noqa: S603
        [shutil.which("bash") or "bash", "-n", str(ROOT / "scripts" / "demo.sh")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_the_container_workflow_runs_the_demo_without_risky_triggers() -> None:
    workflow = yaml.safe_load((ROOT / ".github/workflows/container.yml").read_text())
    triggers = workflow.get("on") or workflow.get(True)  # YAML reads a bare `on` as True
    assert "pull_request_target" not in triggers
    assert workflow["permissions"] == {"contents": "read"}
    steps = workflow["jobs"]["demo"]["steps"]
    assert any("scripts/demo.sh" in str(step.get("run", "")) for step in steps)
    assert any("add-mask" in str(step.get("run", "")) for step in steps)


def test_the_ci_workflow_still_type_checks() -> None:
    assert "mypy" in (ROOT / ".github/workflows/ci.yml").read_text()


def test_dependabot_watches_every_ecosystem_we_use() -> None:
    config = yaml.safe_load((ROOT / ".github/dependabot.yml").read_text())
    assert {u["package-ecosystem"] for u in config["updates"]} == {
        "github-actions",
        "pip",
        "docker",
    }


@pytest.mark.parametrize("doc", ["verify.md", "evidence/README.md"])
def test_docs_only_point_at_files_that_exist(doc: str) -> None:
    text = (ROOT / "docs" / doc).read_text()
    for needed in ["scripts/demo.sh", "adding-an-adapter.md"] if doc == "verify.md" else []:
        assert needed in text
    assert (ROOT / "scripts" / "demo.sh").is_file()
    assert (ROOT / "docs" / "adding-an-adapter.md").is_file()
    for entry in (ROOT / "docs" / "evidence").glob("2*.md"):
        assert entry.name in (ROOT / "docs" / "evidence" / "README.md").read_text()
