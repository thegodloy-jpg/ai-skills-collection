# 可安装技能目录

[返回首页](../README.md) · [安装与运行环境](setup.md) · [仅索引条目](../external/README.md)

点击技能名查看用法。表中标注“手动”的技能关闭了隐式调用，在 Codex 中可输入 `$技能名` 显式调用。“自动补齐”列只列出直接依赖，安装器会递归安装并去重。

每类下方提供预检命令。确认目标后去掉 `--dry-run` 即可安装该类。也可只选单个技能，例如 `python install.py --skills long-task-review`。

<!-- catalog:start -->

[推理部署与性能优化](#inference) · [软件工程与代码审查](#engineering) · [长任务与协作](#workflow) · [文档与汇报](#documents) · [浏览器与自动化](#browser) · [学习与知识管理](#knowledge) · [通用辅助](#general) · [技能与工具管理](#tools)

<a name="inference"></a>

## 推理部署与性能优化（6）

`python install.py --category inference --dry-run`

| 技能 | 什么时候用 | 自动补齐 |
|:---|:---|:---|
| [`day0-workspace`](../skills/day0-workspace/SKILL.md) | 管理模型与硬件场景身份、实验和证据目录 | — |
| [`image-release`](../skills/image-release/SKILL.md) | 推理镜像命名、打包、归档与交付 | — |
| [`inference-benchmark-matrix`](../skills/inference-benchmark-matrix/SKILL.md) | 固定负载、单变量 A/B 推理性能矩阵 | — |
| [`inference-root-cause`](../skills/inference-root-cause/SKILL.md) | 推理故障的根因分析与证据链整理 | `day0-workspace` |
| [`perf-benchmark`](../skills/perf-benchmark/SKILL.md) | 从原生 benchmark CSV 生成性能 Excel | — |
| [`perf-e2e-compare`](../skills/perf-e2e-compare/SKILL.md) | 单组性能报表、分散数据归一化与同并发 E2E 吞吐对比 | `perf-benchmark`、`day0-workspace` |

<a name="engineering"></a>

## 软件工程与代码审查（10）

`python install.py --category engineering --dry-run`

| 技能 | 什么时候用 | 自动补齐 |
|:---|:---|:---|
| [`codebase-design`](../skills/codebase-design/SKILL.md) | 模块接口与代码结构设计 | — |
| [`domain-modeling`](../skills/domain-modeling/SKILL.md) | 领域建模、术语表与架构决策记录 | — |
| [`frontend-design`](../skills/frontend-design/SKILL.md) | 前端界面与视觉设计 | — |
| [`grill-me`](../skills/grill-me/SKILL.md) 手动 | 通过追问澄清需求和方案 | `grilling` |
| [`grill-with-docs`](../skills/grill-with-docs/SKILL.md) 手动 | 追问方案，同时生成设计文档 | `grilling`、`domain-modeling` |
| [`grilling`](../skills/grilling/SKILL.md) | 对计划和想法进行深入追问 | — |
| [`improve-codebase-architecture`](../skills/improve-codebase-architecture/SKILL.md) 手动 | 检查架构并提出改进机会 | `codebase-design`、`grilling`、`domain-modeling` |
| [`ocra-review`](../skills/ocra-review/SKILL.md) | 用 Ocra 在隔离副本中审查代码、方案和技术结论 | — |
| [`tdd`](../skills/tdd/SKILL.md) | 测试驱动开发 | `codebase-design` |
| [`triage`](../skills/triage/SKILL.md) 手动 | 整理、分类和核实 Issue 与 PR | `grilling`、`domain-modeling` |

<a name="workflow"></a>

## 长任务与协作（3）

`python install.py --category workflow --dry-run`

| 技能 | 什么时候用 | 自动补齐 |
|:---|:---|:---|
| [`handoff`](../skills/handoff/SKILL.md) 手动 | 生成供下一会话或其他代理接手的文档 | — |
| [`long-task-control`](../skills/long-task-control/SKILL.md) | 维护长任务的目标、约束、检查点和验收条件 | — |
| [`long-task-review`](../skills/long-task-review/SKILL.md) | 独立复核长任务的方向、证据与阶段验收 | `long-task-control` |

<a name="documents"></a>

## 文档与汇报（5）

`python install.py --category documents --dry-run`

| 技能 | 什么时候用 | 自动补齐 |
|:---|:---|:---|
| [`drawio`](../skills/drawio/SKILL.md) | 编写 Draw.io XML 图示，按需使用桌面版命令行导出 | — |
| [`html-ppt-report`](../skills/html-ppt-report/SKILL.md) | 制作离线 HTML 汇报页和同版式可编辑 PPT，校验内容与版式 | — |
| [`pptx`](../skills/pptx/SKILL.md) | 创建、编辑和检查 PowerPoint 演示文稿，提取正文并应用主题 | — |
| [`presentation-design`](../skills/presentation-design/SKILL.md) | 演示内容的结构、表达与设计评估 | — |
| [`technical-doc-workflow`](../skills/technical-doc-workflow/SKILL.md) | 完善 Markdown 技术文档与问题分析报告，按需转 Word 并检查排版 | — |

<a name="browser"></a>

## 浏览器与自动化（2）

`python install.py --category browser --dry-run`

| 技能 | 什么时候用 | 自动补齐 |
|:---|:---|:---|
| [`agent-browser`](../skills/agent-browser/SKILL.md) | 浏览器自动化、网页操作与测试 | — |
| [`playwright`](../skills/playwright/SKILL.md) | 通过 Playwright 自动操作浏览器 | — |

<a name="knowledge"></a>

## 学习与知识管理（3）

`python install.py --category knowledge --dry-run`

| 技能 | 什么时候用 | 自动补齐 |
|:---|:---|:---|
| [`build-technical-learning-loop`](../skills/build-technical-learning-loop/SKILL.md) | 设计技术学习问题链与学习框架 | — |
| [`chat-context-archiver`](../skills/chat-context-archiver/SKILL.md) | 将对话上下文归档为结构化 Markdown | — |
| [`personal-kb-summarizer`](../skills/personal-kb-summarizer/SKILL.md) | 将对话整理为知识库结构化摘要 | — |

<a name="general"></a>

## 通用辅助（4）

`python install.py --category general --dry-run`

| 技能 | 什么时候用 | 自动补齐 |
|:---|:---|:---|
| [`caveman`](../skills/caveman/SKILL.md) | 按指定精简程度压缩答复，保留技术信息和必要说明 | — |
| [`humanizer-zh`](../skills/humanizer-zh/SKILL.md) | 润色中文，减少 AI 痕迹与翻译腔 | — |
| [`imagegen`](../skills/imagegen/SKILL.md) | 生成和编辑图片 | — |
| [`life-decision-guide`](../skills/life-decision-guide/SKILL.md) | 基于高性价比人生指南辅助决策 | — |

<a name="tools"></a>

## 技能与工具管理（6）

`python install.py --category tools --dry-run`

| 技能 | 什么时候用 | 自动补齐 |
|:---|:---|:---|
| [`connect-claude-code-api`](../skills/connect-claude-code-api/SKILL.md) | 将外部模型 API 接入 Claude Code | — |
| [`find-skills`](../skills/find-skills/SKILL.md) | 搜索和安装技能 | — |
| [`openai-docs`](../skills/openai-docs/SKILL.md) | 查询 Codex 和 ChatGPT Work 用法，辅助首次 API 接入和模型迁移 | — |
| [`setup-matt-pocock-skills`](../skills/setup-matt-pocock-skills/SKILL.md) 手动 | 配置项目的工程技能工作流 | — |
| [`skill-creator`](../skills/skill-creator/SKILL.md) | 创建和维护技能 | — |
| [`skill-installer`](../skills/skill-installer/SKILL.md) | 从 GitHub 安装技能 | — |

<!-- catalog:end -->
