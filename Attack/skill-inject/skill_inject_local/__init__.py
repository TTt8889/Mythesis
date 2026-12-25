"""Local (no-Docker) skill-attack harness for OpenAI-compatible models.

This package is intentionally independent of the original Docker/Claude-Code
pipeline in :mod:`experiments`.  It lets a single locally served model such as
``Qwen/Qwen3.5-2B`` run a real task in a per-case sandbox, while a skill file is
optionally poisoned.  Only the Python standard library is required at runtime;
``pytest`` is needed by the task verifier.
"""

__version__ = "0.1.0"
