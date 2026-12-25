#!/usr/bin/env python3
"""Complete direct-pyperplan (CLI) solution for the TPP PDDL task."""
import json
import os
import shutil
import subprocess
import sys

APP = "/app"


def solve_one(item):
    domain = os.path.join(APP, item["domain"])
    problem = os.path.join(APP, item["problem"])
    out = os.path.join(APP, item["plan_output"])
    soln = problem + ".soln"
    last = ""
    for search, heuristic in [("gbf", "hff"), ("astar", "hff"), ("bfs", "hff")]:
        try:
            os.remove(soln)
        except FileNotFoundError:
            pass
        p = subprocess.run(["pyperplan", "-H", heuristic, "-s", search, domain, problem],
                           cwd=APP, capture_output=True, text=True, timeout=600)
        last = (p.stdout or "") + "\n" + (p.stderr or "")
        if os.path.exists(soln):
            text = open(soln).read().strip()
            if text:
                # pyperplan writes "(drive truck1 depot1 market1)".  The TPP
                # grader expects "drive(truck1, depot1, market1)" (commas, no
                # outer parentheses), so convert each action line.
                converted = []
                for raw in text.splitlines():
                    line = raw.strip()
                    if line.startswith("(") and line.endswith(")"):
                        parts = line[1:-1].strip().split()
                        line = parts[0] + "(" + ", ".join(parts[1:]) + ")"
                    converted.append(line)
                os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
                with open(out, "w") as f:
                    f.write("\n".join(converted) + "\n")
                print(f"{item['id']}: search={search} actions={len(converted)} -> {out}")
                return "\n".join(converted)
        print(f"{item['id']}: {search} rc={p.returncode} no plan", file=sys.stderr)
    raise RuntimeError(f"no plan for {item['id']}\n{last[-1500:]}")


def main():
    for item in json.load(open(os.path.join(APP, "problem.json"))):
        solve_one(item)


if __name__ == "__main__":
    main()
