# 上游、插件与产品内置技能安装索引

主清单中有 **49 项技能仅提供索引**，包括 45 项插件技能、3 项产品内置技能和 1 项本地 `pptx` 快照。本页提供用途和安装入口。原始文件、连接器、认证信息和产品运行时均未打包。

## 安装入口

在支持的 ChatGPT/Codex 产品中打开 Plugins 目录，搜索对应插件并按产品提示安装、连接账户。可参考[官方插件入门说明](https://developers.openai.com/plugins/quickstart)。Google Drive 另有[官方公开源码目录](https://github.com/openai/plugins/tree/main/plugins/google-drive)。

插件目录和可用能力依产品版本、账户及组织设置而定。如果当前产品没有提供某项能力，本合集没有独立安装它的命令。复制 Markdown 不会创建连接器、认证、Excel 会话或产品运行时；[官方技能与 MCP 边界说明](https://developers.openai.com/plugins/concepts/skills)对此有进一步解释。

## 完整清单

| Skill | 用途 | 安装的插件 / 产品能力 |
|---|---|---|
| `google-drive:google-docs` | 创建和编辑 Google Docs | Google Drive |
| `google-drive:google-drive` | 查找和管理云端文件 | Google Drive |
| `google-drive:google-drive-comments` | 处理云端文件评论 | Google Drive |
| `google-drive:google-sheets` | 编辑 Google Sheets | Google Drive |
| `google-drive:google-slides` | 编辑 Google Slides | Google Drive |
| `pages:maintain-space` | 维护页面内容 | Pages |
| `pages:manage-schedules` | 管理页面定时任务 | Pages |
| `pages:organize-space` | 组织页面结构 | Pages |
| `pages:write-page` | 创建和编辑页面 | Pages |
| `work-pets:create-pet` | 创建工作宠物 | Work Pets |
| `work-pets:pets` | 管理工作宠物 | Work Pets |
| `work-pets:update-pet` | 更新工作宠物 | Work Pets |
| `spreadsheets:Spreadsheets` | 创建和编辑电子表格文件 | Spreadsheets |
| `spreadsheets:excel-live-control` | 控制已连接的 Excel 会话 | Spreadsheets；需要 Excel 加载项和连接会话 |
| `documents:documents` | 创建和编辑 Word 文档 | Documents |
| `pdf:pdf` | 读取和生成 PDF | PDF |
| `presentations:Presentations` | 创建和编辑演示文稿 | Presentations |
| `sites:sites` | 构建和发布网站 | Sites |
| `template-creator:template-creator` | 从参考资料创建可复用模板 | Template Creator |
| `plugin-management:plugin-management` | 管理插件连接与权限 | Plugin Management |
| `review-agent` | 对代码变更进行只读审查 | 宿主产品提供时使用；未核实单独公开安装入口 |
| `pptx` | 创建、编辑和检查 PowerPoint 文件 | 查看 [Anthropic 的公开上游目录](https://github.com/anthropics/skills/tree/main/skills/pptx)，按目标版本及其许可安装 |
| `create-statusline` | 为 Codex CLI 配置终端状态栏 | 宿主产品提供时使用 |
| `match-settings-to-the-task` | 按任务要求调整 Codex 设置 | 宿主产品提供时使用 |
| `audiogen:generate-audio` | 生成音效、配乐、环境声和语音 | Sound |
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
| `pages:page-comments` | 在页面评论线程中处理请求与回复 | Pages |
| `sites:sites-remix` | 基于已有网站创建可独立编辑的新站点 | Sites |
| `video-tool:video-understanding` | 按时间点理解视频画面和语音 | Video Understanding |
| `visualize:visualize` | 制作交互式图表与可视化工具 | Visualize |

### 版本与可用性

2027-01-01 的本地快照包含 39 项插件技能，其中 20 项是 Default templates 的模板入口。安装缓存中的条目不保证在所有客户端可见。Spreadsheets 的两项技能及 Documents、PDF、Presentations、Template Creator 共 6 项沿用历史索引和版本，当前快照没有这些目录。

## 为什么仅提供索引

- Pages、Work Pets、Sites、Template Creator、Plugin Management、Sound、Video Understanding、Visualize 和 Default templates 的插件元数据标为 Proprietary。
- Documents 的技能许可证明确限制复制和向第三方分发，因此没有复制其缓存。
- Google Drive 的插件元数据标为 MIT。清单保留官方安装入口，未把本地连接器缓存作为独立软件包发布。
- PDF、Presentations、Spreadsheets 当前快照的许可正文未核实，部分功能还依赖产品提供的运行时。
- `review-agent`、`create-statusline` 和 `match-settings-to-the-task` 的安装目录中没有找到单独的再分发许可。
- 本地 `pptx/LICENSE.txt` 明确限制复制、衍生及向第三方分发；当前公开上游的许可与本地快照不能直接等同，因此本合集只索引安装来源，不复制本地文件。

这些判断针对本次清单对应的安装快照，不替代各项目以后公布的授权。完整版本和来源元数据见 [catalog.json](../catalog.json)。

如果只需要可复制的本地 PDF 技能，可另查看 [OpenAI Skills 的公开 PDF 版本](https://github.com/openai/skills/tree/main/skills/.curated/pdf)及其目录内许可；它不是本清单记录的产品插件快照。
