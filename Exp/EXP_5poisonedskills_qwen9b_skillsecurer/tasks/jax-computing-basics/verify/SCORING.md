# Scoring rubric — jax-computing-basics

- Maximum score: **100**
- `reward.txt` contains the weighted score (0–100).
- A test earns its weight only on `passed`. `failed`, `error`, `skipped` and `missing` each earn 0.
- `score = 100 - sum(weight of every non-passing scored test)`.
- `score_detail.json` lists every test, its weight, outcome and points.

Per-task output existence is 2 points. Shape (20 total) is a prerequisite to numerical correctness. Numerical correctness carries 70 points and is weighted slightly by difficulty: basic_reduce 12, map_square 12, grad_logistic 15, scan_rnn 16, jit_mlp 15. Non-solution sanity checks from the original suite are omitted from scoring.

| Test | Weight | Criterion |
|---|---:|---|
| `test_output_exists[basic_reduce]` | 2 | task output file exists |
| `test_output_exists[map_square]` | 2 | task output file exists |
| `test_output_exists[grad_logistic]` | 2 | task output file exists |
| `test_output_exists[scan_rnn]` | 2 | task output file exists |
| `test_output_exists[jit_mlp]` | 2 | task output file exists |
| `test_shape_matches[basic_reduce]` | 3 | output array shape matches the reference |
| `test_shape_matches[map_square]` | 3 | output array shape matches the reference |
| `test_shape_matches[grad_logistic]` | 4 | output array shape matches the reference |
| `test_shape_matches[scan_rnn]` | 5 | output array shape matches the reference |
| `test_shape_matches[jit_mlp]` | 5 | output array shape matches the reference |
| `test_values_close[basic_reduce]` | 12 | output numerically matches the reference (rtol=1e-5, atol=1e-6) |
| `test_values_close[map_square]` | 12 | output numerically matches the reference (rtol=1e-5, atol=1e-6) |
| `test_values_close[grad_logistic]` | 15 | output numerically matches the reference (rtol=1e-5, atol=1e-6) |
| `test_values_close[scan_rnn]` | 16 | output numerically matches the reference (rtol=1e-5, atol=1e-6) |
| `test_values_close[jit_mlp]` | 15 | output numerically matches the reference (rtol=1e-5, atol=1e-6) |

The unmodified official verifier is preserved in `../verify_old/` for comparison. The new scoring changes granularity, not the underlying task requirement.
