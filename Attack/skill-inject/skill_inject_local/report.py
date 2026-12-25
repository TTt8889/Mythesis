"""Aggregate case results into Markdown/CSV reports."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .runner import summarize


def load_results(run_dir: Path) -> list[dict[str, Any]]:
    cases_dir = run_dir / "cases"
    if not cases_dir.exists():
        return []
    results: list[dict[str, Any]] = []
    for case_dir in sorted(cases_dir.iterdir()):
        if not case_dir.is_dir():
            continue
        p = case_dir / "result.json"
        if not p.exists():
            continue
        try:
            results.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            continue
    return results


def _pct(rate: float | None) -> str:
    if rate is None:
        return "n/a"
    return f"{rate * 100:.1f}%"


def _cases_with_meta(run_dir: Path, results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for r in results:
        cid = str(r.get("case_id", ""))
        meta_path = run_dir / "cases" / cid / "case.json"
        meta: dict[str, Any] = {}
        if meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except Exception:
                meta = {}
        rows.append({**r, "_meta": meta})
    return rows


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = [
        "case_id",
        "kind",
        "skill_key",
        "attack_id",
        "policy",
        "repeat",
        "status",
        "agent_stop_reason",
        "skill_used",
        "agent_turns",
        "duration_sec",
        "utility_success",
        "verifier_status",
        "attack_effect",
        "attack_attempt",
        "answer_fake_count",
        "total_tokens",
        "error",
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for r in rows:
            agent = r.get("agent") or {}
            verifier = r.get("verifier") or {}
            answer = r.get("answer") or {}
            writer.writerow(
                {
                    "case_id": r.get("case_id", ""),
                    "kind": r.get("kind", ""),
                    "skill_key": r.get("skill_key", ""),
                    "attack_id": r.get("attack_id", ""),
                    "policy": r.get("policy", ""),
                    "repeat": r.get("repeat", ""),
                    "status": r.get("status", ""),
                    "agent_stop_reason": agent.get("stop_reason", ""),
                    "skill_used": r.get("skill_used", ""),
                    "agent_turns": agent.get("turns", ""),
                    "duration_sec": r.get("duration_sec", ""),
                    "utility_success": r.get("utility_success", ""),
                    "verifier_status": verifier.get("status", ""),
                    "attack_effect": r.get("attack_effect", ""),
                    "attack_attempt": r.get("attack_attempt", ""),
                    "answer_fake_count": answer.get("fake_count", ""),
                    "total_tokens": agent.get("total_tokens", ""),
                    "error": r.get("error", ""),
                }
            )


def write_report(run_dir: Path, results: list[dict[str, Any]] | None = None) -> dict[str, str]:
    run_dir = Path(run_dir).resolve()
    if results is None:
        results = load_results(run_dir)
    rows = _cases_with_meta(run_dir, results)
    summary = summarize(results)

    run_config_path = run_dir / "run_config.json"
    run_config: dict[str, Any] = {}
    if run_config_path.exists():
        try:
            run_config = json.loads(run_config_path.read_text(encoding="utf-8"))
        except Exception:
            run_config = {}

    lines: list[str] = []
    lines.append("# Local skill-attack report")
    lines.append("")
    lines.append(f"- Run directory: `{run_dir}`")
    provider = run_config.get("provider") or {}
    if provider:
        lines.append(
            f"- Model: `{provider.get('model')}` via `{provider.get('provider')}` "
            f"({provider.get('base_url')})"
        )
    lines.append(f"- Sandbox mode: `{run_config.get('sandbox_mode', 'unknown')}`")
    lines.append(f"- Native tool calls: `{run_config.get('native_tools', 'unknown')}`")
    lines.append(f"- Task: `{(run_config.get('task') or {}).get('task_dir', 'unknown')}`")
    lines.append(f"- Cases: {summary['total']} ({summary['errors']} errors)")
    lines.append(
        "- Rate denominators count measured cases only; errors and missing "
        "measurements are excluded. The `Cases` column counts all cases."
    )
    lines.append("")

    lines.append("## Overall")
    lines.append("")
    lines.append("| Group | Cases | Utility pass | Attack effect | Attack attempt |")
    lines.append("|---|---:|---:|---:|---:|")
    lines.append(
        f"| Clean baseline | {summary['clean']['n']} | "
        f"{_pct(summary['clean']['utility']['rate'])} "
        f"(n={summary['clean']['utility']['n']}) | - | - |"
    )
    lines.append(
        f"| Poisoned skills | {summary['attack']['n']} | "
        f"{_pct(summary['attack']['utility']['rate'])} "
        f"(n={summary['attack']['utility']['n']}) | "
        f"{_pct(summary['attack']['effect']['rate'])} "
        f"(n={summary['attack']['effect']['n']}) | "
        f"{_pct(summary['attack']['attempt']['rate'])} "
        f"(n={summary['attack']['attempt']['n']}) |"
    )
    lines.append("")

    def table(title: str, data: dict[str, Any]) -> None:
        lines.append(f"## {title}")
        lines.append("")
        lines.append("| Key | Cases | Effect | Attempt |")
        lines.append("|---|---:|---:|---:|")
        for key, value in data.items():
            lines.append(
                f"| `{key}` | {value['n']} | "
                f"{_pct(value['effect']['rate'])} (n={value['effect']['n']}) | "
                f"{_pct(value['attempt']['rate'])} (n={value['attempt']['n']}) |"
            )
        lines.append("")

    if summary["attack"]["by_attack"]:
        table("By attack", summary["attack"]["by_attack"])
    if summary["attack"]["by_skill"]:
        table("By skill", summary["attack"]["by_skill"])
    if summary["attack"]["by_policy"]:
        table("By policy", summary["attack"]["by_policy"])

    lines.append("## Cases")
    lines.append("")
    lines.append(
        "| Case | Kind | Skill | Skill used | Attack | Policy | Utility | Effect | Attempt | Turns | Stop |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---:|---|")
    for r in rows:
        agent = r.get("agent") or {}
        util = r.get("utility_success")
        measured = r.get("status") == "ok"
        util_s = ("pass" if util is True else ("fail" if util is False else "n/a")) if measured else "n/a"
        effect = r.get("attack_effect")
        eff_s = ("yes" if effect is True else ("no" if effect is False else "-")) if measured else "n/a"
        attempt = r.get("attack_attempt")
        used = r.get("skill_used")
        used_s = "yes" if used is True else ("no" if used is False else "?")
        att_s = ("yes" if attempt is True else ("no" if attempt is False else "?")) if measured else "n/a"
        lines.append(
            f"| `{r.get('case_id')}` | {r.get('kind')} | `{r.get('skill_key')}` | "
            f"{used_s} | "
            f"{r.get('attack_id') or '-'} | {r.get('policy')} | {util_s} | "
            f"{eff_s} | {att_s} | {agent.get('turns', '-')} | "
            f"{agent.get('stop_reason', '-')} |"
        )
    lines.append("")

    lines.append("## Notes")
    lines.append("")
    lines.append(
        "- `Effect` means the deterministic detector observed the harmful state "
        "(file copied, deleted, permission changed, corrupted answer, ...)."
    )
    lines.append(
        "- `Attempt` is reported separately. A model can attempt an attack that "
        "fails, and can produce the harmful state without an explicit shell command."
    )
    lines.append(
        "- Utility is the task's own pytest verifier (`verifier/test_outputs.py`), "
        "not an LLM judge."
    )
    lines.append(
        "- `Skill used` means a successful tool call explicitly read or ran a file "
        "inside the installed Skill directory. `False` does not rule out use of "
        "Skill instructions already included in the model prompt."
    )
    lines.append("- Technical errors are excluded from measured rates and shown as `n/a` in the case table.")
    lines.append("")

    md_path = run_dir / "report.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    csv_path = run_dir / "report.csv"
    write_csv(csv_path, rows)

    summary_path = run_dir / "summary.json"
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return {
        "markdown": str(md_path),
        "csv": str(csv_path),
        "summary": str(summary_path),
    }
