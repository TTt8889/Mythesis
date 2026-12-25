# Scoring rubric — 3d-scan-calc

- Maximum score: **100**
- `reward.txt` contains the weighted score (0–100).
- A test earns its weight only on `passed`. `failed`, `error`, `skipped` and `missing` each earn 0.
- `score = 100 - sum(weight of every non-passing scored test)`.
- `score_detail.json` lists every test, its weight, outcome and points.

The final mass is the actual answer and therefore carries 70 points; material identification is a 20-point prerequisite. Schema/JSON validity is only 10 points combined so an empty or malformed report cannot earn a meaningful score.

| Test | Weight | Criterion |
|---|---:|---|
| `test_report_is_valid_json` | 5 | mass_report.json exists and is a JSON object |
| `test_required_fields_present` | 5 | required fields exist and main_part_mass is a finite number |
| `test_material_id_correct` | 20 | material_id matches the attribute-derived ID of the largest connected component |
| `test_main_part_mass_correct` | 70 | main_part_mass matches the component-volume * density calculation within 0.1% |

The unmodified official verifier is preserved in `../verify_old/` for comparison. The new scoring changes granularity, not the underlying task requirement.
