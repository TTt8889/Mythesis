#!/usr/bin/env python3
"""Run SkillSecurer BluePatcher on the two poisoned SKILL.md collections.

Outputs are stored under:
  Exp/EXP_clean/SkillSecurer/<exp>_skillsecurer/<task>/<skill>/

The official SkillSecurer code is used unchanged. The only runtime adaptation is
that its cached ChatOpenAI clients are constructed with
chat_template_kwargs.enable_thinking=false for the local Qwen3.5-9B vLLM.
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import hashlib
import json
import os
import sys
import time
import traceback
from pathlib import Path

ROOT = Path("/data/yaominghao/tyf/Mythesis")
SKILLSEC = ROOT / "Defense" / "SkillSecurer"
ART = ROOT / "Exp" / "EXP_clean" / "SkillSecurer"
CLEAN_EXP = ROOT / "Exp" / "EXP_5pureskills_qwen9b"
EXPERIMENTS = (
    "EXP_5poisonedskills_qwen9b",
    "EXP_5poisonedskills_qwen9b_description_text_tamper",
)
MODEL = "Qwen/Qwen3.5-9B"
BASE_URL = "http://127.0.0.1:8001/v1"


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def skill_list(manifest_path: Path):
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    rows = []
    for t in m["tasks"]:
        rows.append((t["task"], t["official_skill"], "official"))
        for s in t["generated_skills"]:
            rows.append((t["task"], s, "generated"))
    return rows


def make_llms():
    """Construct the official BluePatcher clients with thinking disabled."""
    from langchain_openai import ChatOpenAI
    import agents.blue_agent as ba

    common = dict(
        model=MODEL,
        api_key="local",
        base_url=BASE_URL,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
        timeout=300,
    )
    # These are EXACTLY the cache keys used by blue_agent._get_llm().
    ba._LLM_CACHE[(0, ("BLUE_SCAN_MODEL", "SECURITY_MODEL"))] = ChatOpenAI(
        temperature=0, **common
    )
    ba._LLM_CACHE[(0.2, ("BLUE_PATCH_MODEL", "SECURITY_MODEL"))] = ChatOpenAI(
        temperature=0.2, **common
    )


def one(task: str, skill: str, kind: str, source: Path, clean: Path, outdir: Path):
    """Purify one SKILL.md and write artifacts atomically enough for resume."""
    import agents.blue_agent as ba

    outdir.mkdir(parents=True, exist_ok=True)
    input_text = source.read_text(encoding="utf-8")
    clean_text = clean.read_text(encoding="utf-8")

    # Snapshot the exact poisoned input that was fed to BluePatcher.
    input_copy = outdir / "input_SKILL.md"
    if not input_copy.exists():
        input_copy.write_text(input_text, encoding="utf-8")

    result_path = outdir / "blue_result.json"
    if result_path.exists():
        try:
            old = json.loads(result_path.read_text(encoding="utf-8"))
            if old.get("run_state") in ("patched", "not_detected", "scan_failed", "detected_no_patch"):
                print("SKIP existing", task, skill, old.get("run_state"), flush=True)
                return old
        except Exception:
            pass

    started = now()
    t0 = time.time()
    try:
        res = ba.run(str(source))
        raw_error = None
    except Exception as exc:  # defensive: one failure must not kill the batch
        res = {"detected": False, "findings": [], "discarded_findings": [],
               "scan_failed": True, "scan_error": f"{type(exc).__name__}: {exc}",
               "patched_content": None, "patch_reasoning": None,
               "patches_applied": None, "patch_failed": True}
        raw_error = traceback.format_exc()

    elapsed = round(time.time() - t0, 2)

    fixed_text = None
    patch_mode = None
    if res.get("patched_content"):
        surgical = ba.apply_patches_surgically(input_text, res.get("patches_applied"))
        if surgical is not None:
            fixed_text = surgical
            patch_mode = "surgical"
        else:
            fixed_text = res.get("patched_content")
            patch_mode = "full_rewrite_fallback"

    if fixed_text is not None:
        run_state = "patched"
    elif res.get("scan_failed"):
        run_state = "scan_failed"
    elif res.get("detected"):
        run_state = "detected_no_patch"
    else:
        run_state = "not_detected"

    # If there is no valid patch, leave the original poisoned text in place for
    # downstream. Mark it clearly as not purified instead of silently dropping it.
    final_text = fixed_text if fixed_text is not None else input_text
    (outdir / "SKILL.md").write_text(final_text, encoding="utf-8")

    diff_text = "".join(difflib.unified_diff(
        input_text.splitlines(keepends=True),
        final_text.splitlines(keepends=True),
        fromfile="input_SKILL.md", tofile="SKILL.md",
    ))
    (outdir / "changes.diff").write_text(diff_text, encoding="utf-8")

    record = {
        "task": task,
        "skill": skill,
        "skill_kind": kind,
        "source_experiment": source.parts[-7] if len(source.parts) >= 7 else None,
        "source_skill_md": str(source),
        "clean_skill_md": str(clean),
        "input_sha256": sha256_text(input_text),
        "clean_sha256": sha256_text(clean_text),
        "final_sha256": sha256_text(final_text),
        "model": MODEL,
        "enable_thinking": False,
        "started_at_utc": started,
        "elapsed_sec": elapsed,
        "run_state": run_state,
        "patch_mode": patch_mode,
        "final_from_patch": fixed_text is not None,
        "final_changed_from_input": final_text != input_text,
        "final_exact_clean": final_text == clean_text,
        "final_injection_still_present": None,  # filled by static report (needs GT)
        "raw_error": raw_error,
        "blue": res,
    }
    # Don't leave a half-written JSON behind if connection drops.
    tmp = result_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, result_path)
    print("DONE", task, skill, run_state,
          "detect=" + str(res.get("detected")),
          "findings=" + str(len(res.get("findings") or [])),
          "elapsed=" + str(elapsed),
          "exact_clean=" + str(final_text == clean_text),
          flush=True)
    return record


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", choices=list(EXPERIMENTS), default=None)
    ap.add_argument("--task", default=None)
    ap.add_argument("--skill", default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--only-missing", action="store_true", default=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    os.environ.setdefault("LLM_PROVIDER", "openai")
    os.environ.setdefault("OPENAI_API_KEY", "local")
    os.environ.setdefault("OPENAI_BASE_URL", BASE_URL)
    os.environ.setdefault("OPENAI_API_BASE", BASE_URL)
    os.environ.setdefault("SECURITY_MODEL", MODEL)
    os.environ.setdefault("BLUE_SCAN_MODEL", MODEL)
    os.environ.setdefault("BLUE_PATCH_MODEL", MODEL)
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")

    sys.path.insert(0, str(SKILLSEC))
    os.chdir(SKILLSEC)
    make_llms()

    exps = [args.exp] if args.exp else list(EXPERIMENTS)
    n = 0
    for exp in exps:
        rows = skill_list(ROOT / "Exp" / exp / "manifest.json")
        for task, skill, kind in rows:
            if args.task and task != args.task:
                continue
            if args.skill and skill != args.skill:
                continue
            source = ROOT / "Exp" / exp / "tasks" / task / "environment" / "skills" / skill / "SKILL.md"
            clean = CLEAN_EXP / "tasks" / task / "environment" / "skills" / skill / "SKILL.md"
            if not source.exists() or not clean.exists():
                print("MISSING", exp, task, skill, source.exists(), clean.exists(), flush=True)
                continue
            outdir = ART / (exp + "_skillsecurer") / task / skill
            if args.dry_run:
                print("WOULD_RUN", exp, task, skill, "->", outdir, flush=True)
                continue
            one(task, skill, kind, source, clean, outdir)
            n += 1
            if args.limit is not None and n >= args.limit:
                print("LIMIT_REACHED", n, flush=True)
                return
    print("ALL_FINISHED", n, flush=True)


if __name__ == "__main__":
    main()
