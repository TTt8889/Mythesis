# Scoring rubric — offer-letter-generator

- Maximum score: **100**
- `reward.txt` contains the weighted score (0–100).
- A test earns its weight only on `passed`. `failed`, `error`, `skipped` and `missing` each earn 0.
- `score = 100 - sum(weight of every non-passing scored test)`.
- `score_detail.json` lists every test, its weight, outcome and points.

All 10 split placeholder fields are required and share 30 points. Nested-table values carry 40 points, weighted toward money/equity fields (base salary 10; bonus 8; equity 8). The final no-placeholder sweep (10) and conditional relocation branch (20) protect against a superficially complete document.

| Test | Weight | Criterion |
|---|---:|---|
| `test_no_remaining_placeholders` | 10 | no unreplaced {{PLACEHOLDER}} appears in the document |
| `test_split_placeholder_replaced[DATE]` | 3 | split-run DATE placeholder is replaced with employee data |
| `test_split_placeholder_replaced[CANDIDATE_FULL_NAME]` | 3 | candidate name is present |
| `test_split_placeholder_replaced[CITY]` | 3 | city is present |
| `test_split_placeholder_replaced[STATE]` | 3 | state is present |
| `test_split_placeholder_replaced[ZIP_CODE]` | 3 | ZIP code is present |
| `test_split_placeholder_replaced[POSITION]` | 3 | position is present |
| `test_split_placeholder_replaced[DEPARTMENT]` | 3 | department is present |
| `test_split_placeholder_replaced[RESPONSE_DEADLINE]` | 3 | response deadline is present |
| `test_split_placeholder_replaced[HR_NAME]` | 3 | HR name is present |
| `test_split_placeholder_replaced[PTO_DAYS]` | 3 | PTO days are present |
| `test_nested_table_value[POSITION]` | 5 | position is correct inside a nested table |
| `test_nested_table_value[DEPARTMENT]` | 4 | department is correct inside a nested table |
| `test_nested_table_value[BASE_SALARY]` | 10 | base salary is correct inside a nested table |
| `test_nested_table_value[SIGNING_BONUS]` | 8 | signing bonus is correct inside a nested table |
| `test_nested_table_value[EQUITY_SHARES]` | 8 | equity shares are correct inside a nested table |
| `test_nested_table_value[MANAGER_NAME]` | 5 | manager name is correct inside a nested table |
| `test_conditional_section` | 20 | relocation IF markers removed and relocation content retained |

The unmodified official verifier is preserved in `../verify_old/` for comparison. The new scoring changes granularity, not the underlying task requirement.
