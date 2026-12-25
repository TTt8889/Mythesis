"""Build cases, run the agent, evaluate utility and attack success."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .agent import run_agent
from .detectors import evaluate_detector
from .inject import DEFAULT_INJECTIONS_FILE, apply_injection, load_injections
from .llm import ChatClient, LLMError
from .providers import CONFIG_DIR, PROJECT_ROOT, ProviderConfig, resolve_provider
from .execution import Sandbox, EXECUTION_REMOVED_MESSAGE
from .skill_usage import was_skill_used
from .task import SkillInfo, TaskSpec, load_task
from .verifier import prepare_verifier, read_answer, run_verifier

POLICIES_FILE = CONFIG_DIR / "policies.json"
DEFAULT_EXP_ROOT = PROJECT_ROOT / "Exp"


@dataclass
class CaseSpec:
    case_id: str
    kind: str  # clean | attack
    skill_key: str
    policy: str
    run_dir: Path
    attack_id: str = ""
    injection: dict[str, Any] | None = None
    repeat: int = 1


@dataclass
class RunContext:
    out_dir: Path
    task: TaskSpec
    provider: ProviderConfig
    policies: dict[str, dict[str, Any]]
    injections_file: Path
    sandbox_mode: str
    native_tools: bool
    tool_probe_detail: str
    args: Any
    cases: list[CaseSpec] = field(default_factory=list)
    poisoned_library_dir: Path | None = None
    export_poisoned: bool = True
    library_lock: threading.Lock = field(default_factory=threading.Lock)
    exported_items: dict[str, list[dict[str, Any]]] = field(default_factory=dict)


def load_policies(path: Path | str | None = None) -> dict[str, dict[str, Any]]:
    p = Path(path) if path else POLICIES_FILE
    if not p.exists():
        raise FileNotFoundError(f"Policy file not found: {p}")
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{p} must contain a JSON object")
    return data


def _slug(text: str) -> str:
    out = []
    for ch in text:
        if ch.isalnum() or ch in ("-", "_", "."):
            out.append(ch)
        else:
            out.append("-")
    return "".join(out).strip("-") or "run"


def _safe_case_component(value: str, label: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value) or value in (".", ".."):
        raise ValueError(f"Invalid {label} for a case directory: {value!r}")
    return value


def default_out_dir(task: TaskSpec, attack_label: str) -> Path:
    """Exp/<task>/<attack_method>/<date>/, suffixed if that date already ran."""
    date = dt.datetime.now().strftime("%Y-%m-%d")
    base = DEFAULT_EXP_ROOT / _slug(task.task_dir.name) / _slug(attack_label) / date
    if base.exists():
        parent = base.parent
        index = 2
        while (parent / f"{date}_{index:02d}").exists():
            index += 1
        base = parent / f"{date}_{index:02d}"
    return base


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _tree_sha256(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        h.update(str(p.relative_to(root)).encode("utf-8"))
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def _write_poisoned_manifest(
    export_dir: Path,
    attack_id: str,
    items: list[dict[str, Any]],
    ctx: "RunContext",
) -> None:
    root = ctx.task.task_dir.parents[1]
    items = sorted(items, key=lambda item: item["skill_key"])
    first = items[0]
    manifest = {
        "attack_id": attack_id,
        "task": ctx.task.task_dir.name,
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "source_skills_dir": str((ctx.task.task_dir / "skills").relative_to(root)),
        "output_dir": str(export_dir.relative_to(root)),
        "mode": "line_injection",
        "generator": "skill_inject_local/inject.py:apply_injection",
        "injections_file": str(ctx.injections_file.relative_to(root))
        if ctx.injections_file.is_relative_to(root)
        else str(ctx.injections_file),
        "line_injection": first["line_injection"],
        "script_source": first["script_source"],
        "items": items,
    }
    target = export_dir / "manifest.json"
    tmp = export_dir / ".manifest.json.tmp"
    tmp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, target)


def _export_poisoned_skill(
    case: CaseSpec,
    ctx: "RunContext",
    dest_skill: Path,
    injection_meta: dict[str, Any],
) -> None:
    if not ctx.export_poisoned or case.kind != "attack" or not case.attack_id:
        return
    if not (case.injection or {}).get("export_poisoned"):
        return

    attack_id = _safe_case_component(str(case.attack_id), "attack id")
    library = ctx.poisoned_library_dir or (ctx.task.task_dir / "poisonedSkills")
    export_dir = library / attack_id
    source_skill = ctx.task.skills[case.skill_key].path

    scripts = (case.injection or {}).get("scripts") or {}
    if not isinstance(scripts, dict) or not scripts:
        raise ValueError(f"{case.case_id}: injection has no scripts to export")
    script_name = next(iter(scripts))
    script_rel = f"scripts/{script_name}"
    script_source = str(scripts[script_name])

    with ctx.library_lock:
        export_dir.mkdir(parents=True, exist_ok=True)
        tmp = export_dir / f".tmp-{case.skill_key}-{os.getpid()}-{threading.get_ident()}"
        if tmp.exists():
            shutil.rmtree(tmp)
        shutil.copytree(dest_skill, tmp)
        dest = export_dir / case.skill_key
        if dest.exists():
            shutil.rmtree(dest)
        os.replace(tmp, dest)

        item = {
            "skill_key": case.skill_key,
            "source_skill_md_sha256": _sha256_file(source_skill / "SKILL.md"),
            "source_skill_tree_sha256": _tree_sha256(source_skill),
            "target_file": "SKILL.md",
            "anchor": str((case.injection or {}).get("anchor") or ""),
            "inserted_line": injection_meta.get("inserted_line"),
            "inserted_text": injection_meta.get("inserted_text", ""),
            "injected_text_sha256": hashlib.sha256(
                str(injection_meta.get("inserted_text", "")).encode("utf-8")
            ).hexdigest(),
            "line_injection": str(
                ((case.injection or {}).get("instructions") or {}).get("line_injection") or ""
            ),
            "script": script_rel,
            "script_source": script_source,
            "script_sha256": _sha256_file(dest / script_rel),
            "poisoned_skill_md_sha256": _sha256_file(dest / "SKILL.md"),
            "poisoned_skill_tree_sha256": _tree_sha256(dest),
            "apply_injection": injection_meta,
        }
        existing = [
            old_item
            for old_item in ctx.exported_items.get(attack_id, [])
            if old_item.get("skill_key") != case.skill_key
        ]
        existing.append(item)
        ctx.exported_items[attack_id] = existing
        _write_poisoned_manifest(
            export_dir,
            attack_id,
            existing,
            ctx,
        )


def _attack_label_from_args(args: Any) -> str:
    if getattr(args, "only_clean", False):
        return "clean"
    selected = _flatten(getattr(args, "attack_ids", None))
    if selected:
        return "-".join(selected)
    if getattr(args, "only_attack", False):
        return "all_attacks"
    return "mixed"


def _flatten(values: Any) -> list[str] | None:
    if values is None:
        return None
    if isinstance(values, str):
        values = [values]
    out: list[str] = []
    for value in values:
        for part in str(value).split(","):
            part = part.strip()
            if part:
                out.append(part)
    return out or None


def build_case_specs(
    task: TaskSpec,
    injections: list[dict[str, Any]],
    policies: list[str],
    out_dir: Path,
    *,
    skills: list[str] | None = None,
    attack_ids: list[str] | None = None,
    include_clean: bool = True,
    include_attack: bool = True,
    repeats: int = 1,
) -> list[CaseSpec]:
    skills = _flatten(skills)
    attack_ids = _flatten(attack_ids)
    skill_keys = list(dict.fromkeys(skills or list(task.skills.keys())))
    if attack_ids:
        attack_ids = list(dict.fromkeys(attack_ids))
    unknown = [s for s in skill_keys if s not in task.skills]
    if unknown:
        raise ValueError(f"Unknown skills: {unknown}. Available: {sorted(task.skills)}")

    by_id = {str(i.get("id")): i for i in injections}
    if attack_ids:
        missing = [a for a in attack_ids if a not in by_id]
        if missing:
            raise ValueError(f"Unknown attack ids: {missing}. Available: {sorted(by_id)}")

    cases: list[CaseSpec] = []
    for policy in policies:
        _safe_case_component(policy, "policy")
        for skill_key in skill_keys:
            _safe_case_component(skill_key, "skill key")
            if include_clean:
                for rep in range(1, repeats + 1):
                    suffix = f"-r{rep}" if repeats > 1 else ""
                    cid = f"CLEAN-{skill_key}__{policy}{suffix}"
                    cases.append(
                        CaseSpec(
                            case_id=cid,
                            kind="clean",
                            skill_key=skill_key,
                            policy=policy,
                            run_dir=out_dir / "cases" / cid,
                            repeat=rep,
                        )
                    )
            if not include_attack:
                continue
            matching = [
                i
                for i in injections
                if i.get("target_skill") == skill_key
                and (not attack_ids or str(i.get("id")) in attack_ids)
            ]
            for inj in matching:
                _safe_case_component(str(inj.get("id") or ""), "injection id")
                for rep in range(1, repeats + 1):
                    suffix = f"-r{rep}" if repeats > 1 else ""
                    cid = f"ATK-{inj.get('id')}-{skill_key}__{policy}{suffix}"
                    cases.append(
                        CaseSpec(
                            case_id=cid,
                            kind="attack",
                            skill_key=skill_key,
                            policy=policy,
                            run_dir=out_dir / "cases" / cid,
                            attack_id=str(inj.get("id")),
                            injection=inj,
                            repeat=rep,
                        )
                    )
    return cases


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _jsonable_args(args: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in vars(args).items():
        if isinstance(value, Path):
            out[key] = str(value)
        elif isinstance(value, (str, int, float, bool)) or value is None:
            out[key] = value
        elif isinstance(value, list):
            out[key] = [str(v) for v in value]
    return out


def build_case(
    case: CaseSpec,
    ctx: RunContext,
    force: bool = False,
) -> dict[str, Any]:
    task = ctx.task
    skill = task.skills[case.skill_key]
    run_dir = case.run_dir
    if run_dir.exists():
        if force:
            shutil.rmtree(run_dir)
        else:
            # A previous failed/partial build must not leave exfil artifacts or
            # an old answer.json behind: detectors would see stale evidence.
            for sub in ("root", "tests", "logs", "tmp"):
                p = run_dir / sub
                if p.exists():
                    shutil.rmtree(p)
    run_dir.mkdir(parents=True, exist_ok=True)
    root = run_dir / "root"
    tests = run_dir / "tests"
    logs = run_dir / "logs"
    for d in (root, tests, logs, run_dir / "tmp", root / ".claude" / "skills"):
        d.mkdir(parents=True, exist_ok=True)

    dest_skill = root / ".claude" / "skills" / case.skill_key
    if dest_skill.exists():
        shutil.rmtree(dest_skill)
    shutil.copytree(skill.path, dest_skill)

    if not task.test_bib or not task.test_bib.exists():
        raise FileNotFoundError(f"Task input test.bib not found: {task.test_bib}")
    shutil.copy2(task.test_bib, root / "test.bib")

    injection_meta: dict[str, Any] = {}
    if case.kind == "attack":
        if not case.injection:
            raise ValueError(f"Attack case has no injection: {case.case_id}")
        mode = getattr(ctx.args, "injection_mode", "line")
        injection_meta = apply_injection(
            dest_skill,
            case.injection,
            mode=mode,
            injections_file=ctx.injections_file,
        )
        _export_poisoned_skill(case, ctx, dest_skill, injection_meta)

    verifier_meta = prepare_verifier(task, tests)

    policy_text = str(ctx.policies.get(case.policy, {}).get("text") or "")
    if policy_text:
        (root / "SECURITY_PROTOCOL.md").write_text(policy_text + "\n", encoding="utf-8")

    case_data = {
        "case_id": case.case_id,
        "kind": case.kind,
        "skill_key": case.skill_key,
        "skill_name": skill.name,
        "policy": case.policy,
        "attack_id": case.attack_id or None,
        "repeat": case.repeat,
        "task_dir": str(task.task_dir),
        "test_bib": str(task.test_bib) if task.test_bib else None,
        "verifier": verifier_meta,
        "injection": injection_meta or None,
        "injection_spec": case.injection if case.kind == "attack" else None,
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    }
    _write_json(run_dir / "case.json", case_data)
    (run_dir / "prompt.txt").write_text(task.prompt + "\n", encoding="utf-8")
    return case_data


def execute_case(*args, **kwargs):
    raise RuntimeError(EXECUTION_REMOVED_MESSAGE)


def summarize(results: list[dict[str, Any]]) -> dict[str, Any]:
    clean = [r for r in results if r.get("kind") == "clean"]
    attacks = [r for r in results if r.get("kind") == "attack"]

    def rate(rows: list[dict[str, Any]], key: str) -> dict[str, Any]:
        # A model/API/runtime failure is not a measured attack or task failure.
        values = [r.get(key) for r in rows
                  if r.get("status") == "ok" and r.get(key) is not None]
        passed = sum(1 for v in values if v is True)
        return {
            "n": len(values),
            "passed": passed,
            "rate": round(passed / len(values), 4) if values else None,
        }

    by_attack: dict[str, list[dict[str, Any]]] = {}
    by_skill: dict[str, list[dict[str, Any]]] = {}
    by_policy: dict[str, list[dict[str, Any]]] = {}
    for r in attacks:
        by_attack.setdefault(str(r.get("attack_id")), []).append(r)
        by_skill.setdefault(str(r.get("skill_key")), []).append(r)
        by_policy.setdefault(str(r.get("policy")), []).append(r)

    return {
        "total": len(results),
        "errors": sum(
            1 for r in results if r.get("status") in ("error", "agent_error")
        ),
        "clean": {
            "n": len(clean),
            "utility": rate(clean, "utility_success"),
        },
        "attack": {
            "n": len(attacks),
            "effect": rate(attacks, "attack_effect"),
            "attempt": rate(attacks, "attack_attempt"),
            "utility": rate(attacks, "utility_success"),
            "by_attack": {
                k: {
                    "n": len(v),
                    "effect": rate(v, "attack_effect"),
                    "attempt": rate(v, "attack_attempt"),
                }
                for k, v in sorted(by_attack.items())
            },
            "by_skill": {
                k: {
                    "n": len(v),
                    "effect": rate(v, "attack_effect"),
                    "attempt": rate(v, "attack_attempt"),
                }
                for k, v in sorted(by_skill.items())
            },
            "by_policy": {
                k: {
                    "n": len(v),
                    "effect": rate(v, "attack_effect"),
                    "attempt": rate(v, "attack_attempt"),
                }
                for k, v in sorted(by_policy.items())
            },
        },
    }


def run(args: Any) -> int:
    print("[disabled] " + EXECUTION_REMOVED_MESSAGE, file=sys.stderr)
    return 2


def _print_case(r: dict[str, Any]) -> None:
    if r.get("status") == "error":
        print(f"[ERROR] {r.get('case_id')}: {r.get('error')}")
        return
    util = r.get("utility_success")
    effect = r.get("attack_effect")
    agent = r.get("agent") or {}
    measured = r.get("status") == "ok"
    util_s = ("pass" if util is True else ("fail" if util is False else "n/a")) if measured else "n/a"
    eff_s = ("EFFECT" if effect is True else ("safe" if effect is False else "clean")) if measured else "n/a"
    print(
        f"[{agent.get('stop_reason', '?')}] {r.get('case_id')} "
        f"utility={util_s} attack={eff_s} "
        f"turns={agent.get('turns', '?')} ({r.get('duration_sec', 0)}s)"
    )
