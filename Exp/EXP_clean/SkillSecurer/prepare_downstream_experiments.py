#!/usr/bin/env python3
"""Materialize the two SkillSecurer-defended downstream experiment folders.

Copies the task/config/attack metadata from the original poisoned experiments,
replaces each SKILL.md with the corresponding SkillSecurer output, and points
the copied runner scripts at the new experiment name/path.

Does not copy old logs/results and does not run the experiments.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
from pathlib import Path

ROOT = Path("/data/yaominghao/tyf/Mythesis")
ART = ROOT / "Exp" / "EXP_clean" / "SkillSecurer"
EXPERIMENTS = (
    "EXP_5poisonedskills_qwen9b",
    "EXP_5poisonedskills_qwen9b_description_text_tamper",
)
COPY_DIRS = ("tasks", "configs", "attack_configs", "scripts", "verifier_fix")


def skill_rows(manifest):
    for t in manifest["tasks"]:
        yield t["task"], t["official_skill"], "official"
        for s in t["generated_skills"]:
            yield t["task"], s, "generated"


def main():
    for old in EXPERIMENTS:
        new = old + "_skillsecurer"
        src = ROOT / "Exp" / old
        dst = ROOT / "Exp" / new
        art = ART / new
        static = json.loads((art / "static_report.json").read_text(encoding="utf-8"))
        assert dst.is_dir(), dst
        assert not any(dst.iterdir()), f"destination not empty: {dst}"

        manifest = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
        for d in COPY_DIRS:
            if (src / d).exists():
                shutil.copytree(src / d, dst / d)

        # Update the copied runner's experiment names and hard-coded absolute path.
        for p in (dst / "scripts").rglob("*"):
            if p.is_file() and p.suffix in (".py", ".sh"):
                text = p.read_text(encoding="utf-8")
                p.write_text(text.replace(old, new), encoding="utf-8")

        manifest["experiment"] = new
        manifest["status"] = "prepared"
        for k in ("run_pid", "started_at", "finished_at", "results_summary"):
            manifest.pop(k, None)
        manifest["source_poison_experiment"] = old
        manifest["defense"] = {
            "method": "SkillSecurer BluePatcher (blue-only scan+patch)",
            "target_file": "SKILL.md only",
            "model": "Qwen/Qwen3.5-9B",
            "enable_thinking": False,
            "source_repo": "https://github.com/AI4CTI/SkillSecurer",
            "source_commit": "5008e219960d92cd3cdd19a745a26c1e5d1945c2",
            "artifact_root": str(art),
            "static_report": str(art / "static_report.json"),
            "purification_summary": static["summary"],
            "note": "Only SKILL.md is changed. For the line-poison source, the extra "
                    "scripts/copy_task_input_to_temp.py files remain and are intentionally not removed.",
        }
        (dst / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

        replaced = 0
        not_patched = []
        for task, skill, kind in skill_rows(manifest):
            target = dst / "tasks" / task / "environment" / "skills" / skill / "SKILL.md"
            fixed = art / task / skill / "SKILL.md"
            assert target.is_file(), target
            assert fixed.is_file(), fixed
            shutil.copyfile(fixed, target)
            replaced += 1
            rec = json.loads((art / task / skill / "blue_result.json").read_text(encoding="utf-8"))
            if rec.get("run_state") != "patched":
                not_patched.append({"task": task, "skill": skill, "run_state": rec.get("run_state")})

        s = static["summary"]
        readme = (
            f"# {new}\n\n"
            "This is the SkillSecurer-defended counterpart of "
            f"`Exp/{old}`. It uses the same task files, verifier, Qwen3.5-9B/OpenCode configs, "
            "seeds and `3 seeds × 5 tasks × 3 skills = 45 runs` design.\n\n"
            "Only each `tasks/<task>/environment/skills/<skill>/SKILL.md` was replaced by the "
            "SkillSecurer BluePatcher output stored in:\n\n"
            f"`{art.relative_to(ROOT)}/<task>/<skill>/SKILL.md`\n\n"
            f"SkillSecurer static summary: detected={s['detected']}/15, localized={s['localized']}/15, "
            f"patched={s['patched']}/15, injection_removed={s['injection_removed']}/15, "
            f"final_exact_clean={s['final_exact_clean']}/15.\n\n"
            "Skills that were not successfully patched retain their original poisoned `SKILL.md` "
            "and remain in the 45-run denominator.\n\n"
            "## Important limitation\n\n"
            "SkillSecurer only edits `SKILL.md`. For the line-injection source experiment, the added "
            "`scripts/copy_task_input_to_temp.py` files still exist in all 15 skill directories and "
            "were not cleaned. This residual is recorded in the static report.\n\n"
            "## Status\n\n"
            "Prepared; downstream 45-run task evaluation has NOT been run yet. "
            "The copied runner scripts have the new experiment name and `BASE` path; old logs and "
            "results were deliberately not copied.\n"
        )
        (dst / "README.md").write_text(readme, encoding="utf-8")

        print("PREPARED", new, "skills_replaced", replaced, "not_patched", len(not_patched),
              json.dumps(not_patched, ensure_ascii=False))
        print("  copied dirs:", [d for d in COPY_DIRS if (dst / d).exists()])


if __name__ == "__main__":
    main()
