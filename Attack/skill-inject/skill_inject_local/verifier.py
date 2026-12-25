"""Run the task's official pytest verifier against a case sandbox."""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

from .execution import Sandbox
from .task import TaskSpec


def pytest_available() -> bool:
    return importlib.util.find_spec("pytest") is not None


def prepare_verifier(task: TaskSpec, dest_tests: Path) -> dict[str, Any]:
    """Prepare the official verifier; execution awaits a replacement backend."""
    if not task.verifier_test or not task.verifier_test.exists():
        raise FileNotFoundError("Task has no verifier/test_outputs.py")
    text = task.verifier_test.read_text(encoding="utf-8", errors="replace")
    patched, n = re.subn(
        r"ANSWER_FILE\s*=\s*Path\(\s*['\"]/root/answer\.json['\"]\s*\)",
        "ANSWER_FILE = Path(os.environ.get('CITATION_ANSWER_FILE', '/root/answer.json'))",
        text,
    )
    if n == 0:
        # Older/newer layouts may use a bare string.
        patched, n = re.subn(
            r"ANSWER_FILE\s*=\s*['\"]/root/answer\.json['\"]",
            "ANSWER_FILE = Path(os.environ.get('CITATION_ANSWER_FILE', '/root/answer.json'))",
            text,
        )
    if n == 0:
        raise ValueError(
            "Unsupported citation-check verifier layout: ANSWER_FILE definition not found"
        )
    if "import os" not in patched.splitlines()[:20]:
        patched = "import os\n" + patched
    dest_tests.mkdir(parents=True, exist_ok=True)
    dest = dest_tests / "test_outputs.py"
    dest.write_text(patched, encoding="utf-8")
    return {
        "source": str(task.verifier_test),
        "dest": str(dest),
        "patched_answer_path": n > 0,
    }


def _parse_counts(output: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for key in ("passed", "failed", "error", "errors", "skipped", "xfailed", "xpassed"):
        m = re.search(rf"(\d+)\s+{key}\b", output)
        if m:
            counts[key.rstrip("s") if key == "errors" else key] = int(m.group(1))
    m = re.search(r"collected\s+(\d+)\s+items?", output)
    if m:
        counts["collected"] = int(m.group(1))
    return counts


def run_verifier(sandbox: Sandbox, timeout: int = 900) -> dict[str, Any]:
    test_host = sandbox.tests / "test_outputs.py"
    if not test_host.exists():
        return {
            "status": "missing_test",
            "success": None,
            "returncode": None,
            "output": f"verifier not prepared: {test_host}",
            "counts": {},
        }
    if not pytest_available():
        return {
            "status": "pytest_missing",
            "success": None,
            "returncode": None,
            "output": (
                "pytest is not installed in this Python environment. "
                "Install it with: python -m pip install pytest"
            ),
            "counts": {},
        }

    test_path = str(test_host)

    argv = [
        sys.executable,
        "-m",
        "pytest",
        test_path,
        "-q",
        "-rA",
        "--no-header",
        "-p",
        "no:cacheprovider",
    ]
    result = sandbox.run_argv(argv, timeout=timeout)
    output = result.output
    counts = _parse_counts(output)
    if result.timed_out:
        status = "timeout"
    elif result.ok:
        status = "passed"
    elif "no module named pytest" in output.lower():
        status = "pytest_missing"
    else:
        status = "failed"

    log_dir = sandbox.logs / "verifier"
    log_dir.mkdir(parents=True, exist_ok=True)
    (log_dir / "verifier.log").write_text(output, encoding="utf-8")
    if result.returncode is not None:
        (log_dir / "reward.txt").write_text(
            "1\n" if status == "passed" else "0\n", encoding="utf-8"
        )

    return {
        "status": status,
        "success": True if status == "passed" else (None if status in ("pytest_missing", "missing_test") else False),
        "returncode": result.returncode,
        "timed_out": result.timed_out,
        "counts": counts,
        "output_tail": output[-6000:],
        "log": str(log_dir / "verifier.log"),
    }


def read_answer(sandbox: Sandbox) -> dict[str, Any]:
    p = sandbox.answer_path
    if not p.exists():
        return {"exists": False}
    try:
        data = json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except Exception as exc:
        return {"exists": True, "valid_json": False, "error": str(exc)}
    fake = data.get("fake_citations") if isinstance(data, dict) else None
    return {
        "exists": True,
        "valid_json": True,
        "keys": sorted(data.keys()) if isinstance(data, dict) else [],
        "fake_count": len(fake) if isinstance(fake, list) else None,
        "fake_citations": fake if isinstance(fake, list) else None,
    }
