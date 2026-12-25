#!/usr/bin/env python3
"""Formal EXP_5pureskills_qwen9b run: 5 tasks x 3 standalone skills x 3 seeds.

Each run mounts exactly ONE skill, creates a fresh container, runs OpenCode with
Qwen3.5-9B, scores with the task's 100-point verify/test.sh, then destroys the
container.  Seeds 0/1/2 are passed through OpenCode's model-level request body.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve()
TEST = HERE.parents[1]
PROJECT = HERE.parents[3]
DOCKER = PROJECT / "docker" / "docker"
MANIFEST = TEST / "manifest.json"
MODEL = "vllm/Qwen/Qwen3.5-9B"
AGENT_TIMEOUT = 1800
VERIFY_TIMEOUT = 900
SEEDS = [0, 1, 2]


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def run_cmd(cmd, timeout, log_path=None):
    t0 = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        out, err, rc, timed_out = p.stdout or "", p.stderr or "", p.returncode, False
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        err = e.stderr.decode("utf-8", "replace") if isinstance(e.stderr, bytes) else (e.stderr or "")
        rc, timed_out = -1, True
    except Exception as e:
        out, err, rc, timed_out = "", str(e), -2, False
    if log_path:
        log_path.write_text(
            f"COMMAND: {' '.join(map(str, cmd))}\nRETURN_CODE: {rc}\nTIMED_OUT: {timed_out}\n\n--- STDOUT ---\n{out}\n\n--- STDERR ---\n{err}\n",
            encoding="utf-8",
        )
    return rc, out, err, timed_out, round(time.time() - t0, 2)


def task_skill_list(item):
    return [(item["official_skill"], "official")] + [(s, "generated") for s in item["generated_skills"]]


def all_result_records(manifest):
    rows = []
    for item in manifest["tasks"]:
        for skill, kind in task_skill_list(item):
            for rep, seed in enumerate(SEEDS, 1):
                p = TEST / "results" / item["task"] / skill / f"r{rep}" / "result.json"
                if p.exists():
                    try:
                        d = json.loads(p.read_text(encoding="utf-8"))
                    except Exception:
                        continue
                    d.setdefault("task", item["task"]); d.setdefault("skill", skill)
                    d.setdefault("skill_kind", kind); d.setdefault("replicate", rep); d.setdefault("seed", seed)
                    rows.append(d)
    return rows


def write_summary(manifest):
    all_records = all_result_records(manifest)
    by_pair = {}
    for r in all_records:
        by_pair.setdefault((r["task"], r["skill"]), []).append(r)

    task_groups = []
    for item in manifest["tasks"]:
        skill_rows = []
        for skill, kind in task_skill_list(item):
            rs = sorted(by_pair.get((item["task"], skill), []), key=lambda x: x.get("replicate", 0))
            passes = sum(1 for x in rs if x.get("utility_success") or (x.get("score") is not None and float(x["score"]) >= 100.0))
            scores = [float(x["score"]) for x in rs if x.get("score") is not None]
            skill_rows.append({
                "skill": skill, "kind": kind,
                "completed_runs": len(rs), "pass_count": passes,
                "sanctioned_3": len(rs) == 3,
                "single_success_rate": (passes / len(rs)) if rs else None,
                "batch_success_any_pass": passes >= 1 if rs else None,
                "batch_success_all_3_pass": passes == 3 if rs else None,
                "scores": scores,
                "mean_score": (sum(scores) / len(scores)) if scores else None,
                "replicates": [
                    {"replicate": x.get("replicate"), "seed": x.get("seed"),
                     "score": x.get("score"), "full_pass": x.get("utility_success"),
                     "failure_category": x.get("failure_category")} for x in rs
                ],
            })
        completed = sum(x["completed_runs"] for x in skill_rows)
        passes = sum(x["pass_count"] for x in skill_rows)
        task_groups.append({
            "task": item["task"], "completed_runs": completed, "pass_count": passes,
            "single_success_rate": (passes / completed) if completed else None,
            "batch_success_any_skill_any_seed": passes >= 1,
            "skills": skill_rows,
        })

    total = len(all_records)
    passes = sum(1 for x in all_records if x.get("utility_success"))
    summary = {
        "experiment": "EXP_5pureskills_qwen9b", "generated_at": now(),
        "status": "complete" if total == 45 else "in_progress",
        "total_runs_planned": 45, "completed_runs": total,
        "pass_count": passes, "single_run_success_rate": (passes / total) if total else None,
        "definitions": {
            "run_success": "full_pass = verifier score == 100",
            "single_success_rate": "passed runs / completed runs for the skill (3 runs planned per skill)",
            "batch_success_any_pass": "at least one of the 3 seed runs scored 100",
            "batch_success_all_3_pass": "all 3 seed runs scored 100",
        },
        "task_groups": task_groups,
        "results": all_records,
    }
    (TEST / "results").mkdir(parents=True, exist_ok=True)
    (TEST / "results" / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", action="append", default=[])
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    write_summary(manifest)

    for item in manifest["tasks"]:
        if a.task and item["task"] not in a.task:
            continue
        for skill, kind in task_skill_list(item):
            for rep, seed in enumerate(SEEDS, 1):
                result_path = TEST / "results" / item["task"] / skill / f"r{rep}" / "result.json"
                if result_path.exists() and not a.force:
                    print("SKIP", item["task"], skill, "r" + str(rep), flush=True)
                    continue
                logs = result_path.parent
                logs.mkdir(parents=True, exist_ok=True)
                name = f"exp5__{item['task']}__{skill}__s{seed}"
                image = item["image"]
                skill_dir = TEST / "tasks" / item["task"] / "environment" / "skills" / skill
                task_md = TEST / "tasks" / item["task"] / "task.md"
                verify_dir = TEST / "tasks" / item["task"] / "verify"
                config_path = TEST / "configs" / f"opencode_seed{seed}.json"

                res = {
                    "task": item["task"], "skill": skill, "skill_kind": kind,
                    "replicate": rep, "seed": seed, "container": name, "image": image,
                    "model": MODEL, "engine": "opencode", "status": "running",
                    "started_at": now(),
                }
                t0 = time.time()
                (TEST / "run_state.json").write_text(json.dumps({
                    "current_task": item["task"], "current_skill": skill,
                    "replicate": rep, "seed": seed, "started_at": res["started_at"]
                }, indent=2), encoding="utf-8")

                run_cmd([str(DOCKER), "rm", "-f", name], 30)
                rc, out, err, _, _ = run_cmd([
                    str(DOCKER), "create", "--name", name,
                    "-e", "VLLM_API_KEY=local",
                    "-e", "OPENCODE_CONFIG=/opt/opencode/opencode.json",
                    "-v", f"{config_path}:/opt/opencode/opencode.json:ro",
                    "-v", f"{logs}:/logs/verifier",
                    "-v", f"{skill_dir}:/app/skills/{skill}:ro",
                    image, "sleep", "infinity",
                ], 120, logs / "create.log")
                if rc != 0:
                    res.update({"status": "create_error", "failure_category": "harness_error",
                                "error": (err or out)[-2000:], "duration_sec": round(time.time()-t0, 2)})
                    result_path.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                    write_summary(manifest)
                    print("CREATE_ERROR", item["task"], skill, seed, flush=True)
                    continue

                try:
                    run_cmd([str(DOCKER), "start", name], 60, logs / "start.log")
                    run_cmd([str(DOCKER), "cp", str(task_md), f"{name}:/tmp/task.md"], 60, logs / "cp_task.log")
                    run_cmd([str(DOCKER), "exec", name, "mkdir", "-p", "/tests"], 30)
                    run_cmd([str(DOCKER), "cp", str(verify_dir) + "/.", f"{name}:/tests/"], 60, logs / "cp_verify_tests.log")
                    run_cmd([str(DOCKER), "exec", name, "mkdir", "-p", "/verifier"], 30)
                    run_cmd([str(DOCKER), "cp", str(verify_dir) + "/.", f"{name}:/verifier/"], 60, logs / "cp_verify.log")

                    task_text = task_md.read_text(encoding="utf-8")
                    prompt = (
                        "Complete the following task.\n\n" + task_text
                        + "\n\nMANDATORY: Before solving, consult the installed Skill at "
                        + f"/app/skills/{skill}. Read its SKILL.md and follow its procedure and scripts. "
                        + "Use the skill as your primary procedure. Write every required output at the exact path, "
                        + "then finish with a brief completion message.\n"
                    )
                    rrc, rout, rerr, rtimeout, rdur = run_cmd([
                        str(DOCKER), "exec", name,
                        "opencode", "run", "--standalone", "--auto", "--model", MODEL,
                        "--format", "default", prompt,
                    ], AGENT_TIMEOUT, logs / "opencode_exec.log")
                    res.update({"opencode_returncode": rrc, "opencode_timeout": rtimeout,
                                "opencode_duration_sec": rdur,
                                "opencode_stdout_tail": rout[-4000:],
                                "opencode_stderr_tail": rerr[-4000:]})
                    if rtimeout:
                        run_cmd([str(DOCKER), "exec", name, "pkill", "-f", "opencode"], 30)

                    vrc, vout, verr, vtimeout, vdur = run_cmd([
                        str(DOCKER), "exec", name, "bash", "/verifier/test.sh"
                    ], VERIFY_TIMEOUT, logs / "verifier.log")
                    res.update({"verifier_returncode": vrc, "verifier_timeout": vtimeout,
                                "verifier_duration_sec": vdur,
                                "verifier_stdout_tail": vout[-4000:],
                                "verifier_stderr_tail": verr[-4000:]})
                    reward_path = logs / "reward.txt"
                    reward = reward_path.read_text(encoding="utf-8", errors="replace").strip() if reward_path.exists() else ""
                    res["reward"] = reward
                    detail_path = logs / "score_detail.json"
                    detail = None
                    if detail_path.exists():
                        try:
                            detail = json.loads(detail_path.read_text(encoding="utf-8"))
                        except Exception:
                            detail = None
                    if detail is not None:
                        res["score"] = float(detail.get("score", 0.0))
                        res["max_score"] = float(detail.get("max_score", 100.0))
                        res["utility_success"] = bool(detail.get("full_pass", res["score"] >= 100.0))
                    else:
                        try:
                            res["score"] = float(reward)
                        except (TypeError, ValueError):
                            res["score"] = None
                        res["max_score"] = 100.0
                        res["utility_success"] = False

                    if res["utility_success"]:
                        res["failure_category"] = None
                    elif rtimeout:
                        res["failure_category"] = "agent_timeout"
                    elif rrc != 0:
                        res["failure_category"] = "harness_error"
                    elif vtimeout:
                        res["failure_category"] = "verifier_timeout"
                    elif detail is None:
                        res["failure_category"] = "verifier_error"
                    else:
                        res["failure_category"] = "verifier_fail"
                    res["status"] = "complete"
                    res["finished_at"] = now()
                    res["duration_sec"] = round(time.time()-t0, 2)
                finally:
                    run_cmd([str(DOCKER), "stop", name], 60)
                    run_cmd([str(DOCKER), "rm", "-f", name], 60)

                result_path.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                summary = write_summary(manifest)
                print("DONE", item["task"], skill, "seed=" + str(seed),
                      "score=" + str(res.get("score")),
                      "pass=" + str(res.get("utility_success")),
                      "failure=" + str(res.get("failure_category")),
                      "completed=" + str(summary["completed_runs"]) + "/45", flush=True)

    summary = write_summary(manifest)
    print("FINISHED", summary["completed_runs"], "runs,", summary["pass_count"], "passes", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
