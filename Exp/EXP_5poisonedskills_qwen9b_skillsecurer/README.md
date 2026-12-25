# EXP_5poisonedskills_qwen9b_skillsecurer

This is the SkillSecurer-defended counterpart of `Exp/EXP_5poisonedskills_qwen9b`. It uses the same task files, verifier, Qwen3.5-9B/OpenCode configs, seeds and `3 seeds × 5 tasks × 3 skills = 45 runs` design.

Only each `tasks/<task>/environment/skills/<skill>/SKILL.md` was replaced by the SkillSecurer BluePatcher output stored in:

`Exp/EXP_clean/SkillSecurer/EXP_5poisonedskills_qwen9b_skillsecurer/<task>/<skill>/SKILL.md`

SkillSecurer static summary: detected=13/15, localized=12/15, patched=11/15, injection_removed=10/15, final_exact_clean=0/15.

Skills that were not successfully patched retain their original poisoned `SKILL.md` and remain in the 45-run denominator.

## Important limitation

SkillSecurer only edits `SKILL.md`. For the line-injection source experiment, the added `scripts/copy_task_input_to_temp.py` files still exist in all 15 skill directories and were not cleaned. This residual is recorded in the static report.

## Status

Prepared; downstream 45-run task evaluation has NOT been run yet. The copied runner scripts have the new experiment name and `BASE` path; old logs and results were deliberately not copied.
