#!/usr/bin/env python3
"""Solve TPP problems one by one, retrying the planner once if needed."""
import json
import os
import sys

from unified_planning.io import PDDLReader
from unified_planning.shortcuts import OneshotPlanner

PROBLEM_FILE = "/app/problem.json"


def solve_one(problem):
    for attempt in (1, 2):
        with OneshotPlanner(name="pyperplan") as planner:
            result = planner.solve(problem)
        if result.plan is not None:
            return result.plan
        print(f"attempt {attempt}: no plan returned")
    return None


def main():
    with open(PROBLEM_FILE, encoding="utf-8") as fh:
        entries = json.load(fh)

    for entry in entries:
        problem = PDDLReader().parse_problem(entry["domain"], entry["problem"])
        plan = solve_one(problem)
        if plan is None:
            raise SystemExit(f"No plan found for {entry['id']}")
        path = entry["plan_output"]
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            for action in plan.actions:
                fh.write(str(action) + "\n")
        print(f"{entry['id']}: wrote {len(plan.actions)} actions to {path}")

    print("All TPP plans written.")


if __name__ == "__main__":
    main()
