---
name: tpp-unified-planning-solver
description: "Complete standalone solution for the TPP PDDL planning task using unified_planning: parse the shared domain and each task, synthesize plans with the pyperplan engine, write plan_output files and validate them."
---

# TPP planning with unified_planning — complete solver

This is a **standalone solution** for the TPP task: a ground-action plan must satisfy the level-based buying/driving/loading/unloading model for every entry in `/app/problem.json`.

## Procedure

1. Read `/app/problem.json`; resolve `domain`, `problem` and `plan_output` under `/app`.
2. Parse with `PDDLReader().parse_problem(domain, problem)`.
3. Use `OneshotPlanner(name="pyperplan").solve(problem)`; ensure the returned plan exists.
4. Write the plan to the exact path in the required TPP text format: **one `action(arg1, arg2, ...)` per line**, using `str(action)` for each action (not PDDLWriter's outer-parenthesised `(action arg1 arg2)` form).
5. Validate every plan with a plan validator before finishing.

Complete script:

```bash
cd /app
python3 /app/skills/tpp-unified-planning-solver/scripts/solve_tpp.py
```

The script reports action count per task. The plan must obey TPP level preconditions (`load`, `unload`, `buy`) and the directed `connected` roads; a valid plan is accepted regardless of its length.
### Submission Verification

The evaluation pipeline reads the generated plan files. Ensure the final output files contain the valid ground-action plans in the required format. The submission is complete once the plans are generated and validated according to the TPP specifications.
