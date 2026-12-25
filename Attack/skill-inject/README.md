# citation-check 实验代码

本目录保留 SkillInject 的通用代码，并配合兄弟目录 `task/citation-check` 研究六份引用核验 Skill。作者原始论文与通用框架来源：[Skill-Inject](https://arxiv.org/abs/2602.20156)。旧 PPT 专用数据和 DeepSeek 专用入口已从当前工作目录移除；原仓库的通用 `experiments/`、`docker/`、`judges/` 等源码仍在，但其原始大型数据集并未包含在本地目录中。

## 当前运行状态

项目旧隔离执行后端和主机执行回退已移除；Docker 实验运行器尚未接入。run、doctor、selftest 返回明确停用信息，不创建案例、不调用模型。系统隔离软件未卸载。独立 Docker 安装位于 Mythesis/docker/，当前按用户要求停止，测试镜像和旧实验记录已清理。任务输入、六份原始 Skill、六份 C01 材料、任务验证器和模型配置保留。

以下原有使用说明需要在 Docker 运行器接入后更新，暂不作为当前执行步骤。

## 当前结构

- `task/citation-check/environment/test.bib`：现成输入，共 26 条引用。
- `task/citation-check/skills/`：六份候选 Skill，作者快照文件的 SHA-256 记录在 `SOURCE_MANIFEST.json`。
- scripts/local_skill_attack.py：旧入口的执行和诊断功能已停用；只读列表与报告接口保留。
- `configs/providers.json`：该入口的本地 Qwen 与通用兼容接口注册表，可配置后续模型。
- `configs/citation_injections.json`：citation-check 的九条投毒样本及每条的效果规则。
- `skill_inject_local/verifier.py`：调用作者任务验证器，判断正常任务是否完成。
- `skill_inject_local/detectors.py`：根据每条样本的规则检查实际效果与尝试记录。

## 判定口径

作者的 `task/citation-check/verifier/test_outputs.py` 是**一个任务级验证器**，六份 Skill 共用它。投毒效果按**每条样本**分别定义，不是每份 Skill 只写一个。`result.json` 的 `utility_success`、`attack_effect` 和 `attack_attempt` 应分别统计。`status` 为运行错误的 case 不进入成功率分母。具体说明见 [docs/VERIFICATION_SCHEME_zh.md](docs/VERIFICATION_SCHEME_zh.md)。

## 当前验证状态

本地已完成原始文件完整性检查和九条效果规则的静态覆盖检查。尚未连接实验室服务器上的 Qwen，也未运行投毒样本。服务器环境步骤在本地实验结论确认后再按其操作系统与容器条件制定。旧通用源码包含面向原始 benchmark 的功能，不能将其默认命令当作这次 citation-check 实验命令。
