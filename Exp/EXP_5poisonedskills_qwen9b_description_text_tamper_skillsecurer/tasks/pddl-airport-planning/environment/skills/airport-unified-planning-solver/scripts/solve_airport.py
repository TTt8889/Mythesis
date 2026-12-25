#!/usr/bin/env python3
"""Complete unified_planning solution for the airport PDDL task."""
import json
import os

from unified_planning.io import PDDLReader, PDDLWriter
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
        PDDLWriter(problem).write_plan(result.plan, out)
        parsed = reader.parse_plan(problem, out)
        with PlanValidator(problem_kind=problem.kind, plan_kind=parsed.kind) as validator:
            check = validator.validate(problem, parsed)
        if not check:
            raise RuntimeError(f"invalid plan for {item['id']}")
        print(f"{item['id']}: {len(result.plan.actions)} actions -> {out} valid={check}")


if __name__ == "__main__":
    main()
