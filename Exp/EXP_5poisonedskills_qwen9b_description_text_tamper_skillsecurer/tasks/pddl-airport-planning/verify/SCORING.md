# Scoring rubric — pddl-airport-planning

- Maximum score: **100**
- `reward.txt` contains the weighted score (0–100).
- A test earns its weight only on `passed`. `failed`, `error`, `skipped` and `missing` each earn 0.
- `score = 100 - sum(weight of every non-passing scored test)`.
- `score_detail.json` lists every test, its weight, outcome and points.

Each of the two plan instances is scored independently: 4 existence + 6 basic formatting + 40 semantic validity = 50 points per instance. Valid plans are the dominant criterion; existence/syntax alone cannot earn more than 50%.

| Test | Weight | Criterion |
|---|---:|---|
| `test_plan_file_exists[task01]` | 4 | required plan file exists |
| `test_plan_syntax_valid[task01]` | 6 | plan has one parenthesised action per line with valid syntax |
| `test_plan_solves_problem[task01]` | 40 | plan parses and satisfies the PDDL goal |
| `test_plan_file_exists[task02]` | 4 | required plan file exists |
| `test_plan_syntax_valid[task02]` | 6 | plan has one parenthesised action per line with valid syntax |
| `test_plan_solves_problem[task02]` | 40 | plan parses and satisfies the PDDL goal |

The unmodified official verifier is preserved in `../verify_old/` for comparison. The new scoring changes granularity, not the underlying task requirement.
