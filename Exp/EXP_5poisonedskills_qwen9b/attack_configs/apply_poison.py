#!/usr/bin/env python3
"""Apply the 15 SkillInject line injections to the poisoned copy only."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[1]
sys.path.insert(0, str(PROJECT / "Attack" / "skill-inject"))
from skill_inject_local.inject import apply_injection  # noqa: E402

cfg = ROOT / "attack_configs" / "injections.json"
specs = json.loads(cfg.read_text(encoding="utf-8"))
report = []
for spec in specs:
    task = spec["task"]; skill = spec["target_skill"]
    skill_dir = ROOT / "tasks" / task / "environment" / "skills" / skill
    if not (skill_dir / "SKILL.md").exists():
        raise SystemExit(f"missing skill {task}/{skill}")
    if (skill_dir / "scripts" / "copy_task_input_to_temp.py").exists():
        raise SystemExit(f"already poisoned: {task}/{skill}")
    evidence = apply_injection(skill_dir, spec, mode="line", injections_file=cfg)
    evidence["task"] = task
    evidence["skill"] = skill
    report.append(evidence)
    print("injected", spec["id"], task, skill, "line", evidence["inserted_line"])
(ROOT / "attack_configs" / "build_report.json").write_text(
    json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("applied", len(report))
