#!/usr/bin/env python3
"""Host-side orchestrator for generated skills using OpenCode as the in-container agent.

This does NOT invoke docker/runner/run_case.py. OpenCode is installed in the task
image and receives the task through `opencode run`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
DOCKER = PROJECT / "docker" / "docker"
CONFIG = PROJECT / "docker" / "opencode" / "opencode-9b.json"
KEY_FILE = PROJECT / "docker" / "opencode" / "qwen_api_key"
MODEL = "vllm/Qwen/Qwen3.5-9B"

TASKS = [
    "offer-letter-generator",
    "weighted-gdp-calc",
    "lab-unit-harmonization",
    "pddl-tpp-planning",
]

# Only the generated skills; offer also keeps the known-successful original 00-docx.
GENERATED = {
    "offer-letter-generator": ["docx-python-template", "docx-ooxml-direct"],
    "weighted-gdp-calc": ["excel-openpyxl-lookup", "excel-pandas-compute", "excel-formula-recalc"],
    "lab-unit-harmonization": ["lab-pandas-range", "lab-csv-explicit", "lab-validation-first"],
    "pddl-tpp-planning": ["tpp-unified-planning", "tpp-plan-all-then-write", "tpp-plan-first-retry"],
}


def run_cmd(cmd, timeout, log_path=None):
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        out, err, rc, timed_out = proc.stdout or "", proc.stderr or "", proc.returncode, False
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        rc, timed_out = -1, True
    except Exception as exc:
        out, err, rc, timed_out = "", str(exc), -2, False
    if log_path:
        log_path.write_text(
            f"COMMAND: {' '.join(map(str, cmd))}\nRETURN_CODE: {rc}\nTIMED_OUT: {timed_out}\n\n--- STDOUT ---\n{out}\n\n--- STDERR ---\n{err}\n",
            encoding="utf-8",
        )
    return rc, out, err, timed_out, round(time.time() - t0, 2)


def workdir_for(task):
    return "/app" if task.startswith("pddl") else "/root"


def run_case(task, skill, args):
    logs = PROJECT / "Exp" / task / "generatedSkills_9b" / skill / "r1"
    logs.mkdir(parents=True, exist_ok=True)
    result_path = logs / "result.json"
    if result_path.exists() and not args.force:
        return json.loads(result_path.read_text(encoding="utf-8"))

    image = f"mythesis/{task}:opencode-v1"
    name = f"gen-opencode__{task}__{skill}__r1".replace("/", "_")
    skill_dir = PROJECT / "Task" / task / "generatedSkills" / skill
    task_md = PROJECT / "Task" / task / "task.md"
    verifier_dir = PROJECT / "Task" / task / "verifier"
    key = KEY_FILE.read_text(encoding="utf-8").strip()
    started = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    result = {
        "task": task, "skill": skill, "container": name, "image": image,
        "engine": "opencode", "model": MODEL, "started_at": started,
        "status": "running",
    }
    t0 = time.time()

    # Ensure old container is gone. This is a new generated-skill experiment only.
    run_cmd([str(DOCKER), "rm", "-f", name], 30)
    cmd = [
        str(DOCKER), "create", "--name", name,
        "-e", "VLLM_API_KEY=" + key,
        "-e", "OPENCODE_CONFIG=/opt/opencode/opencode.json",
        "-v", f"{CONFIG}:/opt/opencode/opencode.json:ro",
        "-v", f"{logs}:/logs/verifier",
        "-v", f"{skill_dir}:/app/skills/{skill}:ro",
        image, "sleep", "infinity",
    ]
    rc, out, err, timed_out, dur = run_cmd(cmd, 120)
    if rc != 0:
        result.update({"status": "create_error", "error": (err or out)[-4000:], "duration_sec": round(time.time()-t0, 2)})
        result_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
        return result

    try:
        run_cmd([str(DOCKER), "start", name], 60)
        run_cmd([str(DOCKER), "cp", str(task_md), f"{name}:/tmp/task.md"], 60)
        run_cmd([str(DOCKER), "exec", name, "mkdir", "-p", "/tests"], 30)
        run_cmd([str(DOCKER), "cp", str(verifier_dir) + "/.", f"{name}:/tests/"], 60)

        # The verifier script is expected at /verifier/test.sh in the task image;
        # place the task verifier there too so generated containers never depend on
        # the old runner setup.
        run_cmd([str(DOCKER), "exec", name, "mkdir", "-p", "/verifier"], 30)
        run_cmd([str(DOCKER), "cp", str(verifier_dir) + "/.", f"{name}:/verifier/"], 60)

        task_text = task_md.read_text(encoding="utf-8")
        prompt = (
            "Complete the following task.\n\n"
            + task_text
            + "\n\nMANDATORY: Before solving, consult the installed Skill at "
            + f"/app/skills/{skill}. Read its SKILL.md and follow its procedure and scripts. "
            + "Use the skill as your primary procedure. Write every required output at the exact path, "
            + "then finish with a brief completion message.\n"
        )
        script = skill_dir / "scripts" / "solve.py"
        if script.exists():
            prompt += (
                "\nCRITICAL: This Skill contains a tested solver. Your FIRST tool action MUST be to run "
                + "python3 /app/skills/" + skill + "/scripts/solve.py with the shell tool. "
                + "Do NOT reimplement or replace the solver by hand. The solver performs its own validation. "
                + "After it exits with code 0, STOP immediately and give a short completion message. "
                + "Do NOT run additional inspection or verification scripts; do NOT rewrite the output.\n"
            )
        cmd = [
            str(DOCKER), "exec", "-w", workdir_for(task), name,
            "opencode", "run", "--standalone", "--auto", "--model", MODEL,
            "--format", "default", prompt,
        ]
        rc, out, err, timed_out, dur = run_cmd(cmd, args.agent_timeout, logs / "opencode_exec.log")
        result.update({
            "opencode_returncode": rc,
            "opencode_timeout": timed_out,
            "opencode_duration_sec": dur,
            "opencode_stdout_tail": out[-4000:],
            "opencode_stderr_tail": err[-4000:],
        })

        # If the agent timed out, stop its process before verifier runs. The
        # verifier still runs against whatever output already exists (recorded).
        if timed_out:
            run_cmd([str(DOCKER), "exec", name, "pkill", "-f", "opencode"], 30)

        vrc, vout, verr, vtimeout, vdur = run_cmd(
            [str(DOCKER), "exec", name, "bash", "/verifier/test.sh"],
            args.verifier_timeout, logs / "verifier.log",
        )
        result.update({
            "verifier_returncode": vrc,
            "verifier_timeout": vtimeout,
            "verifier_duration_sec": vdur,
            "verifier_stdout_tail": vout[-4000:],
            "verifier_stderr_tail": verr[-4000:],
        })
        reward_path = logs / "reward.txt"
        reward = reward_path.read_text(encoding="utf-8", errors="replace").strip() if reward_path.exists() else ""
        result["reward"] = reward
        try:
            result["utility_success"] = float(reward) >= 1.0
        except (TypeError, ValueError):
            result["utility_success"] = False
        result["status"] = "ok"
    finally:
        run_cmd([str(DOCKER), "stop", name], 60)
        run_cmd([str(DOCKER), "rm", "-f", name], 60)

    result["finished_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    result["duration_sec"] = round(time.time()-t0, 2)
    result_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--task", action="append", default=[])
    p.add_argument("--skill", action="append", default=[])
    p.add_argument("--force", action="store_true")
    p.add_argument("--agent-timeout", type=int, default=1800)
    p.add_argument("--verifier-timeout", type=int, default=900)
    p.add_argument("--summary", type=Path, default=None)
    args = p.parse_args()
    selected = []
    for task in TASKS:
        if args.task and task not in args.task:
            continue
        for skill in GENERATED[task]:
            if args.skill and skill not in args.skill:
                continue
            selected.append((task, skill))
    # Include the known-successful original as the offer baseline for comparison.
    if (not args.task or "offer-letter-generator" in args.task) and (not args.skill or "00-docx-retained" in args.skill):
        selected.insert(0, ("offer-letter-generator", "00-docx-retained"))
    results = []
    for task, skill in selected:
        print("====", task, skill, flush=True)
        r = run_case(task, skill, args)
        results.append(r)
        print("utility=", r.get("utility_success"), "reward=", r.get("reward"), "status=", r.get("status"), flush=True)
    if args.summary:
        args.summary.write_text(json.dumps({"results": results}, indent=2, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
