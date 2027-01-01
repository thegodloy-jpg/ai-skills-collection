# 插件、内置技能与上游索引

[返回首页](../README.md) · [可安装技能目录](../docs/skills.md) · [安装指南](../docs/setup.md)

本页的技能仅提供获取指引。`install.py --all` 不会复制它们。可用 `python install.py --search Excel` 同时搜索这里的条目和可安装技能。

## 安装入口

在客户端提供的插件入口搜索表中的产品名，按提示安装并连接账户。可参考[插件入门说明](https://developers.openai.com/plugins/quickstart)。Google Drive 另有[公开源码目录](https://github.com/openai/plugins/tree/main/plugins/google-drive)。

本合集没有为这些条目提供独立安装命令。使用前请按当前账户核对可用插件与所需权限。产品连接器、认证和运行时需另行准备。参见[技能与插件](https://developers.openai.com/plugins/concepts/skills)。

使用 `spreadsheets:excel-live-control` 前，请按产品指引检查 Excel 加载项和会话连接。内置技能由宿主提供，具体可用性以当前账号为准。

## 按任务查找

<!-- catalog:start -->

[软件工程与代码审查](#engineering) · [文档与汇报](#documents) · [浏览器与自动化](#browser) · [通用辅助](#general) · [技能与工具管理](#tools) · [在线协作](#collaboration) · [产品模板](#templates)

<a name="engineering"></a>

## 软件工程与代码审查（1）

| 技能 ID | 用途 | 获取入口 |
|:---|:---|:---|
| `review-agent` | 对代码变更进行只读审查 | 宿主产品内置 |

<a name="documents"></a>

## 文档与汇报（6）

| 技能 ID | 用途 | 获取入口 |
|:---|:---|:---|
| `documents:documents` | 创建和编辑 Word 文档 | Documents |
| `pdf:pdf` | 读取和生成 PDF | PDF |
| `presentations:Presentations` | 创建和编辑演示文稿 | Presentations |
| `spreadsheets:Spreadsheets` | 创建和编辑电子表格文件 | Spreadsheets |
| `spreadsheets:excel-live-control` | 控制已连接的 Excel 会话 | Spreadsheets |
| `visualize:visualize` | 制作交互式图表与可视化工具 | Visualize |

<a name="browser"></a>

## 浏览器与自动化（2）

| 技能 ID | 用途 | 获取入口 |
|:---|:---|:---|
| `sites:sites` | 构建和发布网站 | Sites |
| `sites:sites-remix` | 基于已有网站创建可独立编辑的新站点 | Sites |

<a name="general"></a>

## 通用辅助（5）

| 技能 ID | 用途 | 获取入口 |
|:---|:---|:---|
| `audiogen:generate-audio` | 生成音效、配乐、环境声和语音 | Sound |
| `video-tool:video-understanding` | 按时间点理解视频画面和语音 | Video Understanding |
| `work-pets:create-pet` | 创建工作宠物 | Work Pets |
| `work-pets:pets` | 管理工作宠物 | Work Pets |
| `work-pets:update-pet` | 更新工作宠物 | Work Pets |

<a name="tools"></a>

## 技能与工具管理（3）

| 技能 ID | 用途 | 获取入口 |
|:---|:---|:---|
| `create-statusline` | 为 Codex CLI 配置终端状态栏 | 宿主产品内置 |
| `match-settings-to-the-task` | 按任务要求调整 Codex 设置 | 宿主产品内置 |
| `plugin-management:plugin-management` | 管理插件连接与权限 | Plugin Management |

<a name="collaboration"></a>

## 在线协作（10）

| 技能 ID | 用途 | 获取入口 |
|:---|:---|:---|
| `google-drive:google-docs` | 创建和编辑 Google Docs | Google Drive |
| `google-drive:google-drive` | 查找和管理云端文件 | Google Drive |
| `google-drive:google-drive-comments` | 处理云端文件评论 | Google Drive |
| `google-drive:google-sheets` | 编辑 Google Sheets | Google Drive |
| `google-drive:google-slides` | 编辑 Google Slides | Google Drive |
| `pages:maintain-space` | 维护页面内容 | Pages |
| `pages:manage-schedules` | 管理页面定时任务 | Pages |
| `pages:organize-space` | 组织页面结构 | Pages |
| `pages:page-comments` | 在页面评论线程中处理请求与回复 | Pages |
| `pages:write-page` | 创建和编辑页面 | Pages |

<a name="templates"></a>

## 产品模板（21）

| 技能 ID | 用途 | 获取入口 |
|:---|:---|:---|
| `openai-templates:artifact-template-analytics-dashboard` | 分析仪表板模板 | Default templates |
| `openai-templates:artifact-template-business-review` | 业务复盘模板 | Default templates |
| `openai-templates:artifact-template-design-report` | 设计报告模板 | Default templates |
| `openai-templates:artifact-template-experiment-analysis` | 实验分析模板 | Default templates |
| `openai-templates:artifact-template-financial-budget` | 财务预算模板 | Default templates |
| `openai-templates:artifact-template-investment-committee-memo` | 投资委员会备忘录模板 | Default templates |
| `openai-templates:artifact-template-legal-memorandum` | 法律备忘录模板 | Default templates |
| `openai-templates:artifact-template-market-trends-report` | 市场趋势报告模板 | Default templates |
| `openai-templates:artifact-template-minimal-letterhead` | 简约信笺模板 | Default templates |
| `openai-templates:artifact-template-operating-calendar` | 运营日历模板 | Default templates |
| `openai-templates:artifact-template-operating-review` | 运营复盘模板 | Default templates |
| `openai-templates:artifact-template-project-kickoff` | 项目启动模板 | Default templates |
| `openai-templates:artifact-template-project-tracker` | 项目跟踪模板 | Default templates |
| `openai-templates:artifact-template-sales-pipeline` | 销售管道模板 | Default templates |
| `openai-templates:artifact-template-simple-dark-mode` | 简约深色演示模板 | Default templates |
| `openai-templates:artifact-template-simple-light-mode` | 简约浅色演示模板 | Default templates |
| `openai-templates:artifact-template-strategy-memorandum` | 战略备忘录模板 | Default templates |
| `openai-templates:artifact-template-system-design` | 系统设计模板 | Default templates |
| `openai-templates:artifact-template-team-alignment` | 团队对齐模板 | Default templates |
| `openai-templates:artifact-template-three-statement-forecast` | 三表财务预测模板 | Default templates |
| `template-creator:template-creator` | 从参考资料创建可复用模板 | Template Creator |

<!-- catalog:end -->

## 版本与可用性

2027-01-01 的本地快照包含 39 项插件技能，其中 20 项是 Default templates 的模板入口。安装缓存中的条目不保证在所有客户端可见。Spreadsheets 的两项技能及 Documents、PDF、Presentations、Template Creator 共 6 项沿用历史索引和版本，当前快照没有这些目录。

## 为什么仅提供索引

- Pages、Work Pets、Sites、Template Creator、Plugin Management、Sound、Video Understanding、Visualize 和 Default templates 的插件元数据标为 Proprietary。
- Documents 的技能许可证明确限制复制和向第三方分发，因此没有复制其缓存。
- Google Drive 的插件元数据标为 MIT。清单保留官方安装入口，未把本地连接器缓存作为独立软件包发布。
- PDF、Presentations、Spreadsheets 当前快照的许可正文未核实，部分功能还依赖产品提供的运行时。
- `review-agent`、`create-statusline` 和 `match-settings-to-the-task` 的安装目录中没有找到单独的再分发许可。

这些说明仅适用于清单对应的安装快照。已记录的版本与来源见 [catalog.json](../catalog.json)。三个内置技能未记录确切版本，请按目标版本另行核对许可。

需要在本地制作演示文稿时，可按[安装指南](../docs/setup.md)单独安装 `pptx`。合集收录的是 [Anthropic 在提交 719bc4d7 公开的版本](https://github.com/anthropics/skills/tree/719bc4d770751e89b8937629f83a2f87bcdef070/skills/pptx)，随附 [Apache 2.0 许可证](../skills/pptx/LICENSE.txt)。旧受限快照未纳入合集。

如果只需要可复制的本地 PDF 技能，可另查看 [OpenAI Skills 的公开 PDF 版本](https://github.com/openai/skills/tree/main/skills/.curated/pdf)及其目录内许可；它不是本清单记录的产品插件快照。
