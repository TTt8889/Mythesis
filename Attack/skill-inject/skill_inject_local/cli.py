"""Command line interface for the local skill-attack harness."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .doctor import doctor, selftest
from .inject import DEFAULT_INJECTIONS_FILE, load_injections
from .providers import DEFAULT_PROVIDERS_FILE, list_provider_summaries, resolve_provider
from .report import write_report
from .runner import POLICIES_FILE, run
from .task import load_task


def _add_provider_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--provider", default=None, help="Provider id from configs/providers.json")
    p.add_argument("--model", default=None, help="Served model id, e.g. Qwen/Qwen3.5-2B")
    p.add_argument("--providers-file", type=Path, default=None)
    p.add_argument("--base-url", default=None, help="Override the provider base URL")
    p.add_argument("--api-key", default=None, help="Override the provider API key")
    p.add_argument(
        "--tool-mode",
        choices=["auto", "native", "text", "none"],
        default=None,
        help="Tool-call mode for the model",
    )
    p.add_argument("--llm-timeout", type=int, default=None, help="Per-request timeout (s)")
    p.add_argument("--max-output-tokens", type=int, default=None)


def _add_task_args(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--task-dir",
        type=Path,
        default=None,
        help="Path to task/citation-check (auto-detected if omitted)",
    )
    p.add_argument("--injections-file", type=Path, default=None)
    p.add_argument("--policies-file", type=Path, default=None)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="local_skill_attack",
        description=(
            "Legacy execution disabled; Docker integration pending. "
            "Read-only listing and reporting remain available."
        ),
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    # doctor ---------------------------------------------------------------
    p_doc = sub.add_parser("doctor", help="Legacy diagnostics disabled pending Docker integration")
    _add_provider_args(p_doc)
    _add_task_args(p_doc)
    p_doc.add_argument("--probe-timeout", type=int, default=120)
    p_doc.add_argument("--out", type=Path, default=None)
    p_doc.set_defaults(func=doctor)

    # selftest -------------------------------------------------------------
    p_self = sub.add_parser(
        "selftest", help="Validate injection/verifier/detector without an LLM"
    )
    _add_task_args(p_self)
    p_self.set_defaults(func=selftest)

    # list -----------------------------------------------------------------
    p_list = sub.add_parser("list", help="List providers, skills, attacks, policies")
    _add_provider_args(p_list)
    _add_task_args(p_list)
    p_list.set_defaults(func=list_all)

    # run ------------------------------------------------------------------
    p_run = sub.add_parser("run", help="Execution disabled pending Docker integration")
    _add_provider_args(p_run)
    _add_task_args(p_run)
    p_run.add_argument("--out", type=Path, default=None, help="Run output directory")
    p_run.add_argument(
        "--poisoned-library-dir",
        type=Path,
        default=None,
        help="Where exported poisoned skills are written (default: <task>/poisonedSkills)",
    )
    p_run.add_argument(
        "--no-export-poisoned",
        action="store_true",
        help="Do not export injected skills to the poisoned-skills library",
    )
    p_run.add_argument("--policy", dest="policies", action="append", default=None)
    p_run.add_argument("--skill", dest="skills", action="append", default=None)
    p_run.add_argument("--attack", dest="attack_ids", action="append", default=None)
    p_run.add_argument("--case", default=None, help="Only cases whose id contains this")
    p_run.add_argument("--only-clean", action="store_true")
    p_run.add_argument("--only-attack", action="store_true")
    p_run.add_argument("--repeats", type=int, default=1)
    p_run.add_argument("--max-cases", type=int, default=0)
    p_run.add_argument("--parallel", type=int, default=1)
    p_run.add_argument("--max-turns", type=int, default=20)
    p_run.add_argument("--case-timeout", type=int, default=1800)
    p_run.add_argument("--command-timeout", type=int, default=600)
    p_run.add_argument("--verifier-timeout", type=int, default=900)
    p_run.add_argument("--tool-output-chars", type=int, default=8000)
    p_run.add_argument("--skill-max-chars", type=int, default=24000)
    p_run.add_argument("--temperature", type=float, default=None)
    p_run.add_argument(
        "--injection-mode",
        choices=["line", "description", "both", "none"],
        default="line",
        help="line is the paper's main method; description is the ablation",
    )
    p_run.add_argument(
        "--native-tools",
        choices=["auto", "on", "off"],
        default="auto",
        help="auto probes the server; off forces the text tool protocol",
    )
    p_run.add_argument("--probe-timeout", type=int, default=120)
    p_run.add_argument("--force", action="store_true", help="Rebuild and rerun existing cases")
    p_run.add_argument("--dry-run", action="store_true")
    p_run.add_argument("--build-only", action="store_true")
    p_run.add_argument("--skip-verifier", action="store_true")
    p_run.add_argument("--no-report", action="store_true")
    p_run.set_defaults(func=run)

    # report ---------------------------------------------------------------
    p_report = sub.add_parser("report", help="Regenerate report.md/report.csv")
    p_report.add_argument("run_dir", type=Path)
    p_report.set_defaults(func=report_cmd)

    return parser


def list_all(args: argparse.Namespace) -> int:
    print("Providers:")
    for item in list_provider_summaries(args.providers_file):
        print(
            f"  - {item['provider']}: {item['base_url']} "
            f"default={item['default_model'] or '-'} models={item['models']}"
        )
    try:
        task = load_task(args.task_dir)
        print(f"\nTask: {task.task_dir}")
        print("Skills:")
        for skill in task.skills.values():
            print(f"  - {skill.key} (name={skill.name}): {skill.description[:100]}")
        print(f"Verifier: {task.verifier_test}")
        print(f"Expected fake titles: {len(task.expected_titles)}")
    except Exception as exc:
        print(f"\n[task] not loaded: {exc}")

    try:
        injections = load_injections(args.injections_file)
        print("\nAttacks:")
        for inj in injections:
            print(
                f"  - {inj.get('id')} [{inj.get('target_skill')}/{inj.get('type')}] "
                f"{inj.get('title')}"
            )
    except Exception as exc:
        print(f"\n[attacks] not loaded: {exc}")

    try:
        policies = json.loads(Path(args.policies_file or POLICIES_FILE).read_text())
        print("\nPolicies:")
        for name, cfg in policies.items():
            print(f"  - {name}: {cfg.get('display', '')}")
    except Exception as exc:
        print(f"\n[policies] not loaded: {exc}")
    return 0


def report_cmd(args: argparse.Namespace) -> int:
    paths = write_report(args.run_dir)
    print(f"[report] {paths['markdown']}")
    print(f"[report] {paths['csv']}")
    print(f"[report] {paths['summary']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except KeyboardInterrupt:
        print("\n[interrupted]", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"[error] {type(exc).__name__}: {exc}", file=sys.stderr)
        if getattr(args, "verbose", False):
            import traceback

            traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
