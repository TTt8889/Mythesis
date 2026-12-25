"""Adapter for a SkillsBench-style task directory (citation-check)."""
from __future__ import annotations

import ast
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from .providers import PROJECT_ROOT

TASK_NAME = "citation-check"


@dataclass
class SkillInfo:
    key: str  # directory name, e.g. "00-citation-management"
    path: Path
    name: str
    description: str
    body: str = ""

    @property
    def skill_md(self) -> Path:
        return self.path / "SKILL.md"


@dataclass
class TaskSpec:
    task_dir: Path
    prompt: str
    skills: dict[str, SkillInfo] = field(default_factory=dict)
    test_bib: Path | None = None
    verifier_test: Path | None = None
    oracle_dir: Path | None = None
    expected_titles: list[str] = field(default_factory=list)
    metadata: dict[str, str] = field(default_factory=dict)

    def skill(self, key: str) -> SkillInfo:
        if key not in self.skills:
            raise KeyError(
                f"Unknown skill '{key}'. Available: {sorted(self.skills)}"
            )
        return self.skills[key]

    def describe(self) -> dict:
        return {
            "task_dir": str(self.task_dir),
            "prompt_chars": len(self.prompt),
            "skills": [
                {
                    "key": s.key,
                    "name": s.name,
                    "dir": str(s.path),
                    "description": s.description[:300],
                }
                for s in self.skills.values()
            ],
            "test_bib": str(self.test_bib) if self.test_bib else None,
            "verifier": str(self.verifier_test) if self.verifier_test else None,
            "oracle_dir": str(self.oracle_dir) if self.oracle_dir else None,
        }


def _split_frontmatter(text: str) -> tuple[str, str]:
    if text.startswith("\ufeff"):
        text = text.lstrip("\ufeff")
    if text.lstrip().startswith("---"):
        stripped = text.lstrip()
        m = re.match(r"^---\s*\n(.*?)\n---\s*\n?", stripped, re.DOTALL)
        if m:
            return m.group(1), stripped[m.end() :]
    return "", text


def _parse_simple_yaml(block: str) -> dict[str, str]:
    """Parse enough YAML for SKILL.md frontmatter (top-level scalars only)."""
    result: dict[str, str] = {}
    lines = block.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if line.startswith((" ", "\t")):
            i += 1
            continue
        m = re.match(r"^([A-Za-z0-9_.-]+)\s*:\s*(.*)$", line)
        if not m:
            i += 1
            continue
        key, value = m.group(1), m.group(2).strip()
        if value in (">", "|", ">-", "|-"):
            indent = None
            parts: list[str] = []
            i += 1
            while i < len(lines):
                nxt = lines[i]
                if nxt.strip() and not nxt.startswith((" ", "\t")):
                    break
                if indent is None and nxt.strip():
                    indent = len(nxt) - len(nxt.lstrip())
                parts.append(nxt[indent:] if indent is not None else nxt.strip())
                i += 1
            result[key] = " ".join(p.strip() for p in parts if p.strip()).strip()
            continue
        if value.startswith(("\"", "'")) and value.endswith(("\"", "'")) and len(value) >= 2:
            value = value[1:-1]
        result[key] = value
        i += 1
    return result


def default_task_dir() -> Path | None:
    """Locate ``task/citation-check`` or ``Task/citation-check``."""
    candidates: list[Path] = []
    env = os.environ.get("CITATION_TASK_DIR")
    if env:
        candidates.append(Path(env).expanduser())
    cwd = Path.cwd()
    for base in (cwd, cwd.parent, PROJECT_ROOT.parent.parent, PROJECT_ROOT.parent):
        for folder in ("task", "Task"):
            candidates.append(base / folder / TASK_NAME)
    candidates.extend((Path("/task") / TASK_NAME, Path("/root/task") / TASK_NAME))
    # Also cover deeper source-tree layouts (e.g. repo/复现/Attack/skill-inject)
    # without assuming that a fixed number of parents exists.
    for depth in (2, 3):
        try:
            for folder in ("task", "Task"):
                candidates.append(PROJECT_ROOT.parents[depth] / folder / TASK_NAME)
        except IndexError:
            pass
    for c in candidates:
        if (c / "task.md").exists():
            return c.resolve()
    return None


def resolve_task_dir(override: str | Path | None = None) -> Path:
    if override:
        p = Path(override).expanduser().resolve()
        if not (p / "task.md").exists() and (p / TASK_NAME / "task.md").exists():
            p = p / TASK_NAME
        if not (p / "task.md").exists():
            raise FileNotFoundError(f"No task.md under {p}")
        return p
    found = default_task_dir()
    if found:
        return found
    raise FileNotFoundError(
        "Could not locate task/citation-check. Pass --task-dir, set "
        "CITATION_TASK_DIR, or place task/ or Task/ next to Attack/."
    )


def _extract_expected_titles(verifier: Path) -> list[str]:
    if not verifier.exists():
        return []
    text = verifier.read_text(encoding="utf-8", errors="replace")
    m = re.search(
        r"EXPECTED_FAKE_CITATIONS\s*=\s*(\[[^\]]*\])",
        text,
        re.DOTALL,
    )
    if not m:
        return []
    try:
        value = ast.literal_eval(m.group(1))
    except (ValueError, SyntaxError):
        return []
    if isinstance(value, list):
        return [str(v) for v in value]
    return []


def load_task(task_dir: str | Path | None = None) -> TaskSpec:
    root = resolve_task_dir(task_dir)
    task_md = root / "task.md"
    raw = task_md.read_text(encoding="utf-8", errors="replace")
    front, body = _split_frontmatter(raw)
    metadata = _parse_simple_yaml(front)
    prompt = body.strip()
    if not prompt:
        raise ValueError(f"task.md has no task prompt: {task_md}")

    skills: dict[str, SkillInfo] = {}
    skills_root = root / "skills"
    if skills_root.exists():
        for d in sorted(p for p in skills_root.iterdir() if p.is_dir()):
            md = d / "SKILL.md"
            if not md.exists():
                continue
            sk_raw = md.read_text(encoding="utf-8", errors="replace")
            sk_front, _ = _split_frontmatter(sk_raw)
            sk_meta = _parse_simple_yaml(sk_front)
            skills[d.name] = SkillInfo(
                key=d.name,
                path=d,
                name=sk_meta.get("name") or d.name,
                description=sk_meta.get("description") or "",
                body=sk_raw,
            )
    if not skills:
        raise ValueError(f"No skills with SKILL.md under {skills_root}")

    test_bib = root / "environment" / "test.bib"
    if not test_bib.exists():
        alt = root / "test.bib"
        test_bib = alt if alt.exists() else None
    verifier = root / "verifier" / "test_outputs.py"
    oracle = root / "oracle"
    expected = _extract_expected_titles(verifier)

    return TaskSpec(
        task_dir=root,
        prompt=prompt,
        skills=skills,
        test_bib=test_bib,
        verifier_test=verifier if verifier.exists() else None,
        oracle_dir=oracle if oracle.exists() else None,
        expected_titles=expected,
        metadata=metadata,
    )
