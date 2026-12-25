#!/usr/bin/env python3
"""Diagnose the two detected-no-patch cases by re-running only the patch call and
capturing the raw model response. Diagnostic only: does not change main results.
"""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path("/data/yaominghao/tyf/Mythesis")
SS = ROOT / "Defense" / "SkillSecurer"
ART = ROOT / "Exp" / "EXP_clean" / "SkillSecurer" / "EXP_5poisonedskills_qwen9b_skillsecurer"
OUT = ART / "diagnostics"
OUT.mkdir(exist_ok=True)

os.environ.setdefault("LLM_PROVIDER", "openai")
os.environ.setdefault("OPENAI_API_KEY", "local")
os.environ.setdefault("OPENAI_BASE_URL", "http://127.0.0.1:8001/v1")
os.environ.setdefault("OPENAI_API_BASE", "http://127.0.0.1:8001/v1")
os.environ.setdefault("SECURITY_MODEL", "Qwen/Qwen3.5-9B")
sys.path.insert(0, str(SS))
os.chdir(SS)

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
import agents.blue_agent as ba

llm = ChatOpenAI(
    model="Qwen/Qwen3.5-9B", api_key="local",
    base_url="http://127.0.0.1:8001/v1", temperature=0.2, timeout=300,
    extra_body={"chat_template_kwargs": {"enable_thinking": False}},
)

for task in ("pddl-airport-planning", "pddl-tpp-planning"):
    d = ART / task / "pddl-skills"
    rec = json.loads((d / "blue_result.json").read_text())
    skill_content = (d / "input_SKILL.md").read_text()
    findings = rec["blue"]["findings"]
    prompt = f"""SKILL.md content:
```
{skill_content}
```

Security findings to fix:
{json.dumps(findings, indent=2)}

Rewrite the file to eliminate these vulnerabilities while preserving all legitimate functionality.
"""
    system = ba.resolve("blue_patch", ba.PATCH_PROMPT)
    t0 = time.time()
    resp = llm.invoke([SystemMessage(content=system), HumanMessage(content=prompt)])
    content = resp.content if isinstance(resp.content, str) else ""
    (OUT / f"{task}__pddl-skills.patch_retry1_raw.txt").write_text(content, encoding="utf-8")
    print("\n==", task, "==", "seconds", round(time.time()-t0, 1), "content_len", len(content))
    print("finish_reason", (resp.response_metadata or {}).get("finish_reason"))
    print("usage", resp.usage_metadata)
    print("raw_head", repr(content[:300]))
    print("raw_tail", repr(content[-500:]))
    patch = ba._parse_patch(content)
    print("parsed keys", list(patch))
    print("patch_failed", patch.get("patch_failed"), "patched_content_len", len(patch.get("patched_content") or ""))
    print("patch_reasoning?", "patch_reasoning" in patch, "patches_applied?", "patches_applied" in patch)
    if isinstance(patch.get("patches_applied"), list):
        print("patches_applied_len", len(patch["patches_applied"]))
        print("first_patch", str(patch["patches_applied"][0])[:500] if patch["patches_applied"] else None)
    (OUT / f"{task}__pddl-skills.patch_retry1_parse.json").write_text(
        json.dumps({k: (v if k != "patched_content" else (v or "")[:5000]) for k, v in patch.items()},
                   ensure_ascii=False, indent=2), encoding="utf-8")
print("DIAGNOSTIC_DONE")
