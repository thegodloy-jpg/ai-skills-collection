---
name: long-task-review
description: 独立复核长任务的当前检查点、证据和下一步方向，按事项即时审查或按任务配置有条件巡检。用于与 long-task-control 联动，以 Claude Code 和 DeepSeek 审查执行偏离、停滞、换阶段和验收。
---

# 长任务独立审查

从任务 Skill 已初始化的目录取得当前阶段、任务版本和检查点。使用 [reviewctl.py](scripts/reviewctl.py) 的 list 和 run。任务 Skill 消费并记录审查结论。

- 基线、主动换方向或需要第二意见时用 manual。进入后续阶段前用 phase-change，最终验收前用 acceptance。审查返回 continue、replan 或 need_evidence，指出证据和可执行的下一步。一个结果绑定一个任务版本、阶段和检查点。
- 定时巡检用 timer，使用任务卡的 review_interval_minutes。任务须处于运行状态且有检查点。预计实验完成时间未到时等待结果。到期时复核新进展，或对超过预期、长时间无新检查点的任务给出停滞意见。同一检查点的同类巡检去重。
- 真正的第二意见使用独立 Claude Code 进程，经 DeepSeek 官方兼容端点推理。只传结构化任务与证据摘要，reference 供本地复核。外部调用由任务卡的 external_review 开关控制。审查结果由脚本校验后写入 reviews 目录。任务 Skill 回读当前版本并处理建议。对于本地人工或独立子代理给出的结论，用 --local-result 写入对应检查点的结果。
- 每个任务可单独注册 Windows 巡检。用户要求定时运行该任务时，先查看计划，再对该任务目录注册。注册间隔来自任务卡。间隔变更后，已启用的计划按现有授权重新注册。停用或尚未注册的计划待用户要求时启用。

操作和 Windows 调度见 [使用参考](references/usage.md)。任务卡和应用审查见 [long-task-control](../long-task-control/SKILL.md)。
