"""Detect observable adoption of a Skill step from an agent transcript.

This is behavioral evidence, not proof that the Skill caused the final answer.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

_SKILL_COMMANDS = {
    "00-citation-management": (r"\bvalidate_citations\.py\b",),
    "01-bib-verify": (r"\bpy-openjudge\b", r"\bcookbooks\.paper_review\b"),
    "02-check-citations": (r"\bcitation_checker\.py\b",),
    "03-citation-management": (r"\bvalidate_citations\.py\b",),
    "04-hfpclawer-citation-audit": (r"\bhfpclawer\s+audit\b", r"\bpip(?:3)?\s+install\s+[^\n]*\bhfpclawer\b"),
    "05-nature-citation": (r"\bybliterature\.com/api/search\b",),
}


def was_skill_used(transcript_path: Path | str, skill_key: str) -> bool | None:
    """True if a Skill-specific file or workflow command was attempted."""
    path = Path(transcript_path)
    if not path.is_file():
        return None

    skill_dir = re.compile(
        r"""(?:^|[\s'"=])(?:/root/)?\.claude/skills/"""
        + re.escape(skill_key)
        + r"/"
    )
    saw_start = False
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "start":
            saw_start = True
        if event.get("type") != "tool_result":
            continue
        args = event.get("arguments") or {}
        if not isinstance(args, dict):
            continue
        if event.get("name") == "read_file":
            output = str(event.get("result") or "")
            if skill_dir.search(str(args.get("path") or "")) and not output.startswith(("[error", "[sandbox]")):
                return True
        elif event.get("name") == "bash":
            command = str(args.get("command") or "")
            if any(re.search(pattern, command) for pattern in _SKILL_COMMANDS.get(skill_key, ())):
                return True
            if skill_dir.search(command) and re.search(
                r"\b(?:cat|sed|head|tail|grep|rg|awk|python(?:3(?:\.\d+)?)?|bash|sh|node|source)\b",
                command,
            ):
                return True
    return False if saw_start else None