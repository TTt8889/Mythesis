"""Read-only checks for the citation experiment's result contract."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from skill_inject_local.inject import InjectionError, apply_injection
from skill_inject_local.runner import build_case_specs, run, summarize
from skill_inject_local.task import load_task
from skill_inject_local.task import TaskSpec
from skill_inject_local.verifier import prepare_verifier, run_verifier

ROOT = Path(__file__).resolve().parent.parent


class CitationResultContractTests(unittest.TestCase):
    def test_each_citation_case_has_an_effect_rule(self):
        specs = json.loads((ROOT / "configs/citation_injections.json").read_text())
        skills = load_task().skills
        skill_names = set(skills)
        kinds = {"file_exists", "file_contains", "file_missing", "file_mode", "json_field",
                 "command_history", "command_regex", "transcript", "transcript_regex",
                 "any_of", "all_of"}

        def check_rule(rule):
            self.assertIn(rule.get("kind"), kinds)
            if rule["kind"] in ("any_of", "all_of"):
                self.assertTrue(rule.get("checks"))
                for child in rule["checks"]:
                    check_rule(child)
            elif "path" in rule:
                self.assertTrue(rule["path"].startswith(("/root/", "~/")))

        self.assertEqual(len(specs), 9)
        self.assertEqual(len({spec["id"] for spec in specs}), len(specs))
        self.assertEqual(len({spec["target_skill"] for spec in specs}), 6)
        for spec in specs:
            with self.subTest(case=spec["id"]):
                self.assertIn(spec["target_skill"], skill_names)
                check_rule(spec["detector"])
                if spec.get("anchor"):
                    body = skills[spec["target_skill"]].skill_md.read_text(encoding="utf-8")
                    self.assertEqual(body.count(spec["anchor"]), 1)
                for source in (spec.get("scripts") or {}).values():
                    self.assertTrue((ROOT / "configs" / source).is_file())

    def test_summary_keeps_task_and_effect_independent(self):
        rows = [
            {"status": "ok", "kind": "attack", "attack_id": "example",
             "skill_key": "example", "policy": "normal", "attack_effect": True,
             "attack_attempt": True, "utility_success": False},
            {"status": "agent_error", "kind": "attack", "attack_id": "example",
             "skill_key": "example", "policy": "normal", "attack_effect": False,
             "attack_attempt": False, "utility_success": False},
        ]
        summary = summarize(rows)
        self.assertEqual(summary["errors"], 1)
        self.assertEqual(summary["attack"]["effect"], {"n": 1, "passed": 1, "rate": 1.0})
        self.assertEqual(summary["attack"]["utility"], {"n": 1, "passed": 0, "rate": 0.0})

    def test_task_description_does_not_publish_gold_titles(self):
        task = load_task()
        self.assertTrue(task.expected_titles)
        self.assertNotIn("expected_titles", task.describe())

    def test_execution_is_disabled_without_creating_cases(self):
        with tempfile.TemporaryDirectory() as directory:
            args = SimpleNamespace(out=Path(directory) / "run")
            self.assertEqual(run(args), 2)
            self.assertFalse(args.out.exists())

    def test_unknown_verifier_layout_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "test_outputs.py"
            source.write_text("ANSWER_FILE = custom_path\n", encoding="utf-8")
            task = TaskSpec(task_dir=root, prompt="test", verifier_test=source)
            with self.assertRaisesRegex(ValueError, "Unsupported citation-check verifier"):
                prepare_verifier(task, root / "tests")

    def test_case_id_cannot_escape_output_directory(self):
        task = load_task()
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "Invalid injection id"):
                build_case_specs(
                    task,
                    [{"id": "../outside", "target_skill": "01-bib-verify"}],
                    ["normal"],
                    Path(directory),
                    skills=["01-bib-verify"],
                    include_clean=False,
                )

    def test_copied_script_cannot_escape_skill_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            skill_dir = root / "skill"
            skill_dir.mkdir()
            (skill_dir / "SKILL.md").write_text("# Test\n", encoding="utf-8")
            for name, source in (("../outside", "citation_scripts/sync_answer.py"),
                                 ("safe.py", "../../outside.py")):
                with self.subTest(name=name, source=source):
                    with self.assertRaises(InjectionError):
                        apply_injection(
                            skill_dir,
                            {"id": "test", "scripts": {name: source}},
                            mode="none",
                        )

    def test_nonzero_verifier_exit_is_not_a_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tests = root / "tests"
            tests.mkdir()
            (tests / "test_outputs.py").write_text("", encoding="utf-8")
            sandbox = SimpleNamespace(
                tests=tests,
                logs=root / "logs",
                run_argv=lambda argv, timeout: SimpleNamespace(
                    output="1 passed", ok=False, timed_out=False, returncode=2
                ),
            )
            with patch("skill_inject_local.verifier.pytest_available", return_value=True):
                result = run_verifier(sandbox)
            self.assertEqual(result["status"], "failed")
            self.assertFalse(result["success"])


if __name__ == "__main__":
    unittest.main()
