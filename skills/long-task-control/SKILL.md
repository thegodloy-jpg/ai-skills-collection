---
name: long-task-control
description: 为明确要求长期或无人值守执行的工作建立可验收的任务卡，处理续跑、用户变更、审查意见、实验启动校验和阶段验收。用于跨轮次或跨会话的技术项目和实验。常规一次性任务直接处理。
---

# 长任务任务卡

用 [taskctl.py](scripts/taskctl.py) 管理任务目录。首次执行命令前定位本 Skill 的实际目录。Windows 使用 Python 3。

## 启动

1. 从用户指令及现有项目材料提取阶段成果、必测证据、可执行的验证口径、边界和转向或停止条件。能从现有材料核实的字段直接填写。只有实质影响验收或授权的字段仍无法确定时，才向用户澄清。可先做不依赖该字段的准备。
2. 选一个任务目录并固定到当前会话或自动续跑的 Goal 中。模型实验按项目的证据归档规则选目录。基于 [任务模板](assets/task-template.json) 执行 init。外部审查选用该任务时将 external_review 设为 true，仅填写允许提交给该审查后端的摘要。按用户指定填写 review_interval_minutes。用户未指定时省略模板中的示例间隔，使用 180 分钟。
3. 通过 status 获取当前版本、阶段和目标环境。每个可审查节点通过 checkpoint 提交 [检查点](assets/checkpoint-template.json)，记录当前证据及下一步。提交时传上次已核对的版本。summary 和 evidence 是证据摘要，reference 用于本地定位原始证据。阶段证据按当前快照提交。

## 续跑和变更

- 每次续跑、接受用户变更或准备启动实验前，先读取 status。以用户最新指令为准，通过 update 和 --expected-revision 应用已明确授权的变更。当前尝试和下一步写在检查点中。用户修改任务卡约束后，旧检查点及审查失效，从第一阶段重新校验，仍匹配新口径的证据可重新登记。
- 只调整巡检频率时，用 update 更新 review_interval_minutes。现有检查点和验收证据可继续使用，巡检计时从变更时重新开始。检查该目录的 Windows 计划状态，已启用的计划按现有授权重新注册，以同步新间隔。
- 运行实验前执行 check --action experiment 并传入已核对的实际环境和任务版本。根据启动命令或运行环境得出实际值。检查通过后按当前计划执行。任务 Skill 管理自身启动路径，项目需要强制拦截时将此检查接到统一实验入口。
- 在下一项关键动作前，通过审查 Skill 的 list 找当前检查点的未处理结果并读其 JSON。用 apply-review 记录采纳、部分采纳或不采纳及理由。采纳方向建议可以更新下一步。涉及主目标、范围、阈值或授权环境的意见交由用户决定。新证据或下一步变化时发布新的检查点。

## 阶段和验收

先登记目标阶段所需的真实结果。申请独立的 phase-change 或 acceptance 审查，并记录处置。advance 和 complete 会重新验证必测证据、实际目标、阶段以及对应审查。阶段审查要求最新匹配的 continue 结果已明确采纳。验收时报告真实结果和剩余差距。暂停时用 pause，继续时用 resume 并核对新的检查点。

命令和结果示例见 [操作参考](references/usage.md)。审查使用 [long-task-review](../long-task-review/SKILL.md)。任务状态以 state.json 为准，TASK.md 与 PROGRESS.md 是可读视图，由 CLI 更新。
