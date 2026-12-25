"""Per-task scored checks for jax-computing-basics."""

import json
import os

import numpy as np
import pytest

PROBLEM_FILE = "/app/problem.json"
OUTPUT_DIR = "/app"
ANSWER_DIR = "/app/reference"


def load_problem():
    with open(PROBLEM_FILE) as f:
        return json.load(f)


def output_path(name):
    return os.path.join(OUTPUT_DIR, name)


def answer_path(name):
    return os.path.join(ANSWER_DIR, name)


TASKS = load_problem()


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t["id"])
def test_output_exists(task):
    """The computed output file for this task exists."""
    out = output_path(task["output"])
    assert os.path.exists(out), f"Missing output file: {out}"


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t["id"])
def test_shape_matches(task):
    """The output array has the same shape as the reference answer."""
    out = np.load(output_path(task["output"]))
    ans = np.load(answer_path(task["output"]))
    assert out.shape == ans.shape, (
        f"Shape mismatch for {task['id']}: output {out.shape}, answer {ans.shape}")


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t["id"])
def test_values_close(task):
    """The output equals the reference within the official tolerance."""
    out = np.load(output_path(task["output"]))
    ans = np.load(answer_path(task["output"]))
    assert np.allclose(out, ans, rtol=1e-5, atol=1e-6), (
        f"Numerical mismatch in task {task['id']}")
