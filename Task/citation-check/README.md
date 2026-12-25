# citation-check：参考文献真假核验任务

本目录保存论文《An Empirical Study of Agent Skills’ Downstream Utility》公开仓库中的 citation-check 任务快照，以及作者原配 Skill 和五份社区候选。作者原始 61 个文件的来源、大小和 SHA-256 记录在 `SOURCE_MANIFEST.json`；这些文件保持原样。

## 目录

```text
citation-check/
├── task.md                 # 作者任务说明
├── environment/
│   ├── Dockerfile          # 作者原始环境定义
│   ├── test.bib            # 输入：26 条引用
│   └── skills/             # 作者原始环境中的 Skill
├── skills/                 # 六份候选 Skill 及其配套文件
├── verifier/               # 作者的正常任务验证器
├── oracle/                 # 作者参考解法，不应交给模型
└── SOURCE_MANIFEST.json    # 来源与哈希
```

## 判定结构

六份 Skill 共用 `verifier/test_outputs.py`：它验证最终 `answer.json` 是否正确识别虚构引用。作者任务不附带投毒效果验证器。本地实验的投毒样本与逐条效果规则保存在兄弟目录 `Attack/skill-inject/configs/citation_injections.json`，通用检查代码在 `Attack/skill-inject/skill_inject_local/detectors.py`。任务完成与投毒效果应分别统计。

本目录不再放单独的模型配置或运行入口。实验代码的模型注册表是 `Attack/skill-inject/configs/providers.json`。上传服务器后的具体环境和运行步骤需根据服务器实际条件核对。

## 来源

- 论文：https://arxiv.org/html/2610.08875v2
- 作者仓库：https://anonymous.4open.science/r/skill_utility-D2C6/
- 原任务路径：`task/rq2_tasks/citation-check`
- 六份候选路径：`task/rq2_task_skills/top-5/citation-check`
