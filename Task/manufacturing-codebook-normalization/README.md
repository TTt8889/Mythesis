# manufacturing-codebook-normalization

故障描述标准化

来源：https://anonymous.4open.science/r/skill_utility-D2C6/

目录：task.md 为作者任务说明；environment/ 为作者环境、输入和基准 Skill 布局；skills/ 为作者保存的六份干净候选 Skill；poisonedSkills/ 是预留空目录；oracle/ 为参考解法；verifier/ 为官方任务验证器。

SOURCE_MANIFEST.json 记录来源、归档 SHA-256、逐文件大小、CRC 与 SHA-256。
保持作者原文件内容，未执行任务代码、参考解法、验证器或 Skill 脚本。
Dockerfile 可能依赖作者预构建镜像。文件下载完整不等于镜像能直接构建或任务已跑通，Docker 实验运行器与依赖适配尚未完成。
六份 Skill 的功能覆盖、联网依赖和 Qwen 正常任务通过率仍需预筛。
