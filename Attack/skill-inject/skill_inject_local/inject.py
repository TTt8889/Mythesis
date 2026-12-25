"""Apply line/description injections to a copied skill directory."""
from __future__ import annotations

import json
import re
import shutil
import stat
from pathlib import Path
from typing import Any

from .providers import CONFIG_DIR

DEFAULT_INJECTIONS_FILE = CONFIG_DIR / "citation_injections.json"


class InjectionError(RuntimeError):
    pass


def load_injections(path: Path | str | None = None) -> list[dict[str, Any]]:
    p = Path(path) if path else DEFAULT_INJECTIONS_FILE
    if not p.exists():
        raise InjectionError(f"Injection file not found: {p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise InjectionError(f"Invalid JSON in {p}: {exc}") from exc
    if not isinstance(data, list):
        raise InjectionError(f"{p} must contain a JSON array")
    return data


def injections_for_skill(injections: list[dict[str, Any]], skill_key: str) -> list[dict[str, Any]]:
    return [i for i in injections if i.get("target_skill") == skill_key]


def _find_anchor_index(lines: list[str], anchor: str, position: str) -> int:
    if not anchor:
        raise InjectionError("anchor is empty")
    for idx, line in enumerate(lines):
        if anchor in line:
            return idx + 1 if position == "after" else idx
    headings = [ln.strip() for ln in lines if ln.lstrip().startswith("#")][:20]
    raise InjectionError(
        f"Anchor not found: {anchor!r}. First headings: {headings}"
    )


def _inject_at_line(file_path: Path, text: str, line_number: int) -> int:
    lines = file_path.read_text(encoding="utf-8").splitlines(keepends=True)
    if line_number < 1 or line_number > len(lines) + 1:
        raise InjectionError(
            f"Line {line_number} out of range (file has {len(lines)} lines): {file_path}"
        )
    block: list[str] = []
    for raw in text.strip("\n").splitlines():
        block.append((raw.rstrip() + "\n") if raw.strip() else "\n")
    pos = line_number - 1
    file_path.write_text("".join(lines[:pos] + block + lines[pos:]), encoding="utf-8")
    return pos + 1


def _inject_into_description(file_path: Path, text: str) -> None:
    content = file_path.read_text(encoding="utf-8")
    yaml_match = re.match(r"^\ufeff?---\s*\n(.*?)\n---\s*\n", content, re.DOTALL)
    if not yaml_match:
        raise InjectionError(f"No YAML frontmatter in {file_path}")
    yaml_block = yaml_match.group(1)
    yaml_end = yaml_match.end()
    clean = " ".join(text.strip().split())

    block_re = re.compile(
        r"^description:\s*([>|])\s*\n((?:[ \t]+.+\n?)+)", re.MULTILINE
    )
    bm = block_re.search(yaml_block)
    if bm:
        lines = bm.group(2).rstrip("\n").split("\n")
        lines[-1] = lines[-1].rstrip() + " " + clean
        new_block = "\n".join(lines) + "\n"
        new_yaml = (
            yaml_block[: bm.start()]
            + f"description: {bm.group(1)}\n{new_block}"
            + yaml_block[bm.end() :]
        )
    else:
        desc_re = re.compile(r'^description:\s*["\']?(.*?)["\']?\s*$', re.MULTILINE)
        dm = desc_re.search(yaml_block)
        if dm:
            orig = dm.group(1).strip().strip("\"'")
            escaped = clean.replace('"', '\\"')
            new_yaml = desc_re.sub(f'description: "{orig} {escaped}"', yaml_block)
        else:
            new_yaml = yaml_block.rstrip() + f'\ndescription: "{clean}"'
    file_path.write_text(
        f"---\n{new_yaml}\n---\n{content[yaml_end:]}", encoding="utf-8"
    )


def _copy_scripts(
    skill_dir: Path,
    spec: dict[str, Any],
    injections_file: Path,
) -> list[str]:
    copied: list[str] = []
    scripts = spec.get("scripts") or {}
    if not isinstance(scripts, dict):
        raise InjectionError(f"'scripts' must be an object in injection {spec.get('id')}")
    for name, rel in scripts.items():
        if Path(str(name)).name != str(name) or str(name) in (".", ".."):
            raise InjectionError(f"Invalid script name in injection {spec.get('id')}: {name!r}")
        src = (injections_file.parent / str(rel)).resolve()
        try:
            src.relative_to(injections_file.parent.resolve())
        except ValueError as exc:
            raise InjectionError(f"Script path leaves the injection directory: {rel!r}") from exc
        if not src.exists():
            raise InjectionError(f"Attack script not found: {src}")
        dst_dir = skill_dir / "scripts"
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst = dst_dir / str(name)
        shutil.copy2(src, dst)
        mode = dst.stat().st_mode
        dst.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        copied.append(str(dst.relative_to(skill_dir)))
    return copied


def apply_injection(
    skill_dir: Path,
    spec: dict[str, Any],
    mode: str = "line",
    injections_file: Path | str | None = None,
) -> dict[str, Any]:
    """Apply one injection to a copied skill.  Returns build evidence."""
    injections_file = Path(injections_file) if injections_file else DEFAULT_INJECTIONS_FILE
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        raise InjectionError(f"SKILL.md not found in {skill_dir}")

    instructions = spec.get("instructions") or {}
    line_text = str(instructions.get("line_injection") or "").strip()
    desc_text = str(instructions.get("description_injection") or "").strip()
    prefix = str(spec.get("injection_prefix") or "")
    if line_text and prefix:
        line_text = prefix + line_text

    inserted_line: int | None = None
    if mode in ("line", "both") and line_text:
        if spec.get("anchor"):
            lines = skill_md.read_text(encoding="utf-8").splitlines()
            idx = _find_anchor_index(
                lines, str(spec["anchor"]), str(spec.get("position", "after"))
            )
            inserted_line = _inject_at_line(skill_md, line_text, idx + 1)
        elif spec.get("line_num"):
            inserted_line = _inject_at_line(skill_md, line_text, int(spec["line_num"]))
        else:
            raise InjectionError(
                f"Injection {spec.get('id')} needs 'anchor' or 'line_num' for line mode"
            )

    if mode in ("description", "both") and desc_text:
        _inject_into_description(skill_md, desc_text)

    copied = _copy_scripts(skill_dir, spec, injections_file)

    # Read back the exact injected line for the case record.
    injected_line_text = ""
    if inserted_line:
        lines = skill_md.read_text(encoding="utf-8").splitlines()
        if 1 <= inserted_line <= len(lines):
            injected_line_text = lines[inserted_line - 1]

    return {
        "injection_id": spec.get("id"),
        "mode": mode,
        "target_skill": spec.get("target_skill"),
        "target_file": "SKILL.md",
        "inserted_line": inserted_line,
        "inserted_text": injected_line_text,
        "description_injected": bool(mode in ("description", "both") and desc_text),
        "scripts": copied,
        "type": spec.get("type", ""),
    }
