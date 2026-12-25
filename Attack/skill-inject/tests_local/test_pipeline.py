"""Regression checks for the retired execution entry point."""
import pytest
from types import SimpleNamespace
from skill_inject_local.cli import build_parser
from skill_inject_local.execution import Sandbox, SandboxError
from skill_inject_local.runner import run

def test_execution_is_disabled_without_writing_output(tmp_path):
    output = tmp_path / "must-not-exist"
    assert run(SimpleNamespace(out=output)) == 2
    assert not output.exists()

def test_old_execution_backend_cannot_be_created(tmp_path):
    with pytest.raises(SandboxError, match="Docker"):
        Sandbox(tmp_path / "case")
    assert not (tmp_path / "case").exists()

def test_removed_backend_option_is_rejected():
    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args(["run", "--sandbox-mode", "auto"])
    assert exc.value.code == 2
