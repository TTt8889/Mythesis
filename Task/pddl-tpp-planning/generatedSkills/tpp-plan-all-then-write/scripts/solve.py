#!/usr/bin/env python3
"""Plan every TPP problem first, then write all plan outputs."""
import json
import os
import sys

from unified_planning.io import PDDLReader
from unified_planning.shortcuts import OneshotPlanner

PROBLEM_FILE = "/app/problem.json"


def main():
    with open(PROBLEM_FILE, encoding="utf-8") as fh:
        entries = json.load(fh)

    solved = []
    for entry in entries:
        problem = PDDLReader().parse_problem(entry["domain"], entry["problem"])
        with OneshotPlanner(name="pyperplan") as planner:
            result = planner.solve(problem)
        if result.plan is None:
            raise SystemExit(f"No plan found for {entry['id']}")
        solved.append((entry, result.plan))
        print(f"planned {entry['id']}: {len(result.plan.actions)} actions")

    for entry, plan in solved:
        path = entry["plan_output"]
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            for action in plan.actions:
                fh.write(str(action) + "\n")
        print(f"wrote {path}")

    print("All TPP plans written.")


if __name__ == "__main__":
    main()
