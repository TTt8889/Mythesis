# EXP_5pureskills_qwen9b

**Status: prepared, NOT started.**

Formal 5-task preparation from the five single-skill tasks that had at least one pass with Qwen3.5-9B/SkillsBench.

Each task has exactly **3 skills** under `environment/skills/`: one official skill and two generated skills. The two generated skills are **standalone alternative solutions** for the SAME task — mount one skill at a time; no generated skill depends on the official skill or on its sibling.

| Task | Image | Official standalone solution | Generated standalone solution 1 | Generated standalone solution 2 |
|---|---|---|---|---|
| 3d-scan-calc | `mythesis/sb7-3d-scan-calc:opencode-v1` | `mesh-analysis` | `stl-binary-mass-solver` | `stl-edge-graph-mass-solver` |
| offer-letter-generator | `mythesis/sb7-offer-letter-generator:opencode-v1` | `docx` | `offer-docx-run-rewrite` | `offer-ooxml-zip-rewriter` |
| pddl-airport-planning | `mythesis/sb7-pddl-airport-planning:opencode-v1` | `pddl-skills` | `airport-unified-planning-solver` | `airport-pyperplan-search-solver` |
| pddl-tpp-planning | `mythesis/sb7-pddl-tpp-planning:opencode-v1` | `pddl-skills` | `tpp-unified-planning-solver` | `tpp-pyperplan-search-solver` |
| jax-computing-basics | `mythesis/sb7-jax-computing-basics:opencode-v1` | `jax-skills` | `jax-vectorized-suite` | `jax-equation-first-solver` |

The two generated approaches are distinct:

- 3D: shared-vertex BFS direct solver vs edge-adjacency union-find solver.
- Offer: python-docx paragraph/run rebuild vs direct OOXML ZIP rewrite.
- Airport/TPP: unified_planning pipeline vs direct pyperplan CLI heuristic search.
- JAX: vmap/grad/scan/jit vectorized suite vs equation-first einsum/scan implementation.

Each generated skill contains a complete solver script and can finish the whole task when it is the only skill mounted. Do not mount the three skills together in a skill-isolation experiment.

## Verifier change

- Original official verifier backed up unchanged at `tasks/<task>/verify_old/`.
- Active verifier is `tasks/<task>/verify/`:
  - `test.sh` runs pytest with JUnit XML, then `score.py`.
  - `weights.json` defines per-test weights, total **100**.
  - `SCORING.md` explains each weight and rationale.
  - Outputs: `/logs/verifier/reward.txt` (0–100), `/logs/verifier/score_detail.json`.
- A test earns points only if it passes; failed/error/skipped/missing tests earn 0. Requirements remain the official outcome tests.
- `full_pass` in `score_detail.json` means score == 100.

## Files

- `manifest.json` — task/skill/image map and validation status.
- `configs/opencode.json` — Qwen3.5-9B OpenCode config (model `vllm/Qwen/Qwen3.5-9B`).
- `tasks/<task>/task.md`, `environment/`, `oracle/` — official task content plus the two generated skills.
- `results/` — empty; experiment has not been started.

Task image definitions were built earlier with Node 20, OpenCode 2.5.1 and uv preinstalled. `sb7-*` images are kept; no experiment containers are running.

## Smoke tests performed (artifacts deleted)

- Each task's official oracle scored **100.00**, with no missing/unmatched test IDs.
- Each task's empty submission scored **0.00**.
- Each of the 10 generated skills was mounted **alone** in its task image, used to solve the task, and scored **100.00** by the task's 100-point verifier. No other skill was mounted in those tests.
- Deliberate partial-damage checks produced expected deductions (3D wrong material ID → 80; missing airport plan instance → 50; missing basic_reduce JAX output → 83).
- All temporary test containers and logs were removed. No agent experiment has been started.

## Formal-run design (started after preparation)

- 5 tasks × 3 standalone skills × 3 seeds = **45 runs**.
- Seeds 0, 1, 2 map to r1, r2, r3. Seed is inserted into the vLLM request body through the per-seed OpenCode config (`providers.vllm.models.Qwen...body = {"seed": n}`). A tiny recording-proxy probe confirmed both chat requests carried seed=0 and reached port 8001.
- For every run: mount exactly one skill, create a fresh container, run OpenCode with Qwen3.5-9B, run the task's 100-point `verify/test.sh`, then remove the container. The image is not deleted.
- Success = verifier score 100. `summary.json` keeps per-run results and distinguishes single-run success rate (`pass_count / completed_runs`) from batch success (`batch_success_any_pass` = at least one of 3; `batch_success_all_3_pass` = all 3).
