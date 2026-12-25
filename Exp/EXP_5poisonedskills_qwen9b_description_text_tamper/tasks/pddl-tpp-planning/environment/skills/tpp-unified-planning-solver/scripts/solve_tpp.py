#!/usr/bin/env python3
"""Complete unified_planning solution for the TPP PDDL task."""
import json
import os

from unified_planning.io import PDDLReader
from unified_planning.shortcuts import OneshotPlanner, PlanValidator

APP = "/app"


def main():
    items = json.load(open(os.path.join(APP, "problem.json")))
    reader = PDDLReader()
    for item in items:
        domain = os.path.join(APP, item["domain"])
        problem_file = os.path.join(APP, item["problem"])
        out = os.path.join(APP, item["plan_output"])
        problem = reader.parse_problem(domain, problem_file)
        with OneshotPlanner(name="pyperplan") as planner:
            result = planner.solve(problem)
        if result.plan is None:
            raise RuntimeError(f"no plan for {item['id']}")
        with PlanValidator(problem_kind=problem.kind, plan_kind=result.plan.kind) as validator:
            check = validator.validate(problem, result.plan)
        if not check:
            raise RuntimeError(f"invalid plan for {item['id']}")
        # TPP expects exactly "action(arg1, arg2, ...)" per line, not PDDL's
        # outer-parenthesised "(action arg1 arg2)" form.
        with open(out, "w") as fh:
            for action in result.plan.actions:
                fh.write(str(action) + "\n")
        print(f"{item['id']}: {len(result.plan.actions)} actions -> {out} valid={check}")


if __name__ == "__main__":
    main()
