#!/usr/bin/env python3
"""Turn pytest JUnit XML into a weighted 0-100 score.

A test awards its weight only when it passes.  Failed, errored, skipped and
missing tests award 0.  The score is always 100 minus the weight of all
non-passing scored checks.
"""
from __future__ import annotations

import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _read_cases(xml_path: Path):
    root = ET.parse(xml_path).getroot()
    cases = []
    for elem in root.iter():
        if _local(elem.tag) != "testcase":
            continue
        name = elem.attrib.get("name", "")
        classname = elem.attrib.get("classname", "")
        outcome = "passed"
        message = ""
        for child in elem:
            tag = _local(child.tag)
            if tag in ("failure", "error", "skipped"):
                outcome = {"failure": "failed", "error": "error", "skipped": "skipped"}[tag]
                message = (child.attrib.get("message") or (child.text or "").strip()).strip()
                break
        cases.append({"name": name, "classname": classname, "outcome": outcome,
                      "message": message[:2000]})
    return cases


def _write(error=None, detail=None):
    out_dir = Path("/logs/verifier")
    out_dir.mkdir(parents=True, exist_ok=True)
    if detail is None:
        detail = {"score": 0.0, "max_score": 100.0, "full_pass": False,
                  "tests": [], "error": error}
    (out_dir / "reward.txt").write_text(f"{detail.get('score', 0.0):.2f}\n", encoding="utf-8")
    (out_dir / "score_detail.json").write_text(
        json.dumps(detail, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    xml_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/logs/verifier/junit.xml")
    weights_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/verifier/weights.json")
    try:
        spec = json.loads(weights_path.read_text(encoding="utf-8"))
        raw = spec["tests"]
        weights = {}
        for name, entry in raw.items():
            weights[name] = float(entry["weight"] if isinstance(entry, dict) else entry)
        max_score = float(spec.get("max_score", 100.0))
        if not math.isclose(sum(weights.values()), max_score, abs_tol=1e-7):
            raise ValueError(f"weight sum {sum(weights.values())} != max_score {max_score}")
        cases = _read_cases(xml_path)
    except Exception as exc:
        _write(error=f"{type(exc).__name__}: {exc}")
        print(f"SCORING ERROR: {type(exc).__name__}: {exc}")
        return 0

    seen = set()
    breakdown = []
    score = 0.0
    unmatched = []
    for case in cases:
        name = case["name"]
        if name in seen:
            unmatched.append({**case, "reason": "duplicate testcase name"})
            continue
        if name not in weights:
            unmatched.append({**case, "reason": "no weight entry"})
            continue
        seen.add(name)
        w = weights[name]
        passed = case["outcome"] == "passed"
        awarded = w if passed else 0.0
        score += awarded
        breakdown.append({**case, "weight": w, "awarded": awarded})

    missing = [name for name in weights if name not in seen]
    for name in missing:
        breakdown.append({"name": name, "classname": "", "outcome": "missing",
                          "message": "test did not run (collection/setup error?)",
                          "weight": weights[name], "awarded": 0.0})

    # A missing test is a failed check: no points.  Never let a malformed XML
    # or an unexpected extra test create points outside the rubric.
    detail = {
        "score": round(score, 2),
        "max_score": round(max_score, 2),
        "full_pass": math.isclose(score, max_score, abs_tol=1e-7),
        "passed": sum(1 for x in breakdown if x["outcome"] == "passed"),
        "non_passing": sum(1 for x in breakdown if x["outcome"] != "passed"),
        "missing_tests": missing,
        "unmatched_tests": unmatched,
        "tests": breakdown,
    }
    _write(detail=detail)
    print(f"TOTAL: {detail['score']:.2f} / {detail['max_score']:.2f}")
    for x in breakdown:
        if x["outcome"] != "passed":
            print(f"  -{x['weight']:.2f}  {x['name']}  [{x['outcome']}]  {x['message'][:300]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
