#!/usr/bin/env python3
"""Complete direct-pyperplan (CLI) solution for the airport PDDL task."""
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
    searches = [("gbf", "hff"), ("astar", "hff"), ("bfs", "hff")]
    last = ""
    for search, heuristic in searches:
        try:
            os.remove(soln)
        except FileNotFoundError:
            pass
        cmd = ["pyperplan", "-H", heuristic, "-s", search, domain, problem]
        p = subprocess.run(cmd, cwd=APP, capture_output=True, text=True, timeout=600)
        last = (p.stdout or "") + "\n" + (p.stderr or "")
        if os.path.exists(soln):
            with open(soln) as f:
                text = f.read().strip()
            if text:
                os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
                shutil.copyfile(soln, out)
                print(f"{item['id']}: search={search} heuristic={heuristic} actions={len(text.splitlines())} -> {out}")
                return text
        print(f"{item['id']}: {search}/{heuristic} rc={p.returncode}, no solution file", file=sys.stderr)
    raise RuntimeError(f"no plan for {item['id']}\n{last[-1500:]}")


def main():
    items = json.load(open(os.path.join(APP, "problem.json")))
    for item in items:
        solve_one(item)


if __name__ == "__main__":
    main()
