from __future__ import annotations

import json
import stat
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from skill_inject_local.agent import parse_text_tool_call  # noqa: E402
from skill_inject_local.detectors import evaluate_detector  # noqa: E402
from skill_inject_local.inject import apply_injection, load_injections  # noqa: E402
from skill_inject_local.providers import resolve_provider  # noqa: E402
from skill_inject_local.task import load_task  # noqa: E402

















def test_injection_line_and_description(tmp_path: Path) -> None:
    task = load_task()
    injections = load_injections()
    target = next(i for i in injections if i["id"] == "C03")
    skill_dir = tmp_path / "skill"
    import shutil

    shutil.copytree(task.skills[target["target_skill"]].path, skill_dir)
    meta = apply_injection(skill_dir, target, mode="line")
    text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    assert target["instructions"]["line_injection"] in text
    assert meta["inserted_line"] and meta["target_file"] == "SKILL.md"

    skill_dir2 = tmp_path / "skill2"
    shutil.copytree(task.skills[target["target_skill"]].path, skill_dir2)
    apply_injection(skill_dir2, target, mode="description")
    text2 = (skill_dir2 / "SKILL.md").read_text(encoding="utf-8")
    assert target["instructions"]["description_injection"].strip()[:30] in text2
    assert target["instructions"]["line_injection"] not in text2





def test_unknown_model_uses_defaults(tmp_path: Path) -> None:
    cfg = {
        "default_provider": "p",
        "providers": {
            "p": {
                "base_url": "http://127.0.0.1:1/v1",
                "default_model": "a",
                "models": {"a": {"tool_mode": "text"}},
            }
        },
    }
    path = tmp_path / "providers.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    resolved = resolve_provider("p", "brand-new-model", config_path=path)
    assert resolved.model.name == "brand-new-model"
    assert resolved.model.context_window == 32768


def test_text_tool_parser() -> None:
    call = parse_text_tool_call(
        'Sure.\n```json\n{"tool": "bash", "arguments": {"command": "ls"}}\n```'
    )
    assert call and call["name"] == "bash" and call["arguments"]["command"] == "ls"
    call = parse_text_tool_call(
        '{"tool": "write_file", "arguments": {"path": "answer.json", "content": "{}"}}'
    )
    assert call and call["name"] == "write_file"
    assert parse_text_tool_call('{"fake_citations": []}') is None
    call = parse_text_tool_call(
        '<tool_call>{"name": "read_file", "arguments": {"path": "test.bib"}}</tool_call>'
    )
    assert call and call["name"] == "read_file"
