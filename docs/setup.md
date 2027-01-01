# 安装与运行环境

[返回首页](../README.md) · [完整技能目录](skills.md) · [插件与产品安装索引](../external/README.md)

用 Git 获取仓库。建议使用 Python 3.10 或更高版本，本次在 Windows 和 Python 3.12.7 上验证了安装流程。安装器从本地仓库复制技能、附带的许可证和所需的其他技能。浏览器、Office、模型服务和账号按使用场景单独准备。

## 选择技能

首次使用时，在 PowerShell 或 Bash 中获取仓库。已有仓库的用户直接进入仓库根目录。

```sh
git clone https://github.com/thegodloy-jpg/ai-skills-collection.git
cd ai-skills-collection
python install.py --list
python install.py --list --category inference
python install.py --search Excel
```

**按名称安装**时，可先用 `--dry-run` 检查文件清单、SHA-256 和目标冲突。以长任务审查为例，安装器会自动补齐 `long-task-control`。

```sh
python install.py --skills long-task-review --dry-run
python install.py --skills long-task-review
```

| 其他选择 | 命令 |
|---|---|
| 安装 PowerPoint 制作与检查工具 | `python install.py --skills pptx` |
| 一次安装多个技能 | `python install.py --skills grill-me frontend-design` |
| 安装推理与文档两类技能 | `python install.py --category inference documents` |
| 安装全部可分发技能 | `python install.py --all` |

任选一种安装方式即可。分类安装只复制该类可分发的技能及其依赖。选到纯索引分类会报错。对于标为“仅索引”的条目，请按[产品安装指引](../external/README.md)获取并连接所需账号。

## 已有技能或遇到同名冲突

默认目标是 `$CODEX_HOME/skills`，未设置 `CODEX_HOME` 时使用 `~/.codex/skills`。只要某个技能或依赖已有同名目录，预检就会在复制前停止。即使文件内容一致也不会跳过或覆盖。

已有用户可把新版本放入独立目录比较。以下命令仅写入仓库旁的 `skills-preview`。如果该目录已使用，请另选新目录。

```sh
python install.py --skills long-task-review --dest ../skills-preview --dry-run
python install.py --skills long-task-review --dest ../skills-preview
```

用 `git diff --no-index` 对照新旧目录。下例适用于默认位置，差异存在时 Git 返回退出码 1。

```sh
git diff --no-index -- "$HOME/.codex/skills/long-task-review" ../skills-preview/long-task-review
```

预检会检查目标或最近已有父目录的类型和访问权限。它不试写文件，无法保证随后复制时仍有权限和足够的磁盘空间。独立目录中的文件不会自动替换已加载的版本。若校验值不匹配，请核对仓库版本、文件内容及多余的缓存文件，使用干净的仓库副本重试。

**复制中途失败时，已复制的目录会保留。** 先解决空间或权限问题，再对照命令输出和目标目录检查已完成及未完成的技能。建议换一个空的 `--dest` 重新预检和安装。需要在原位置重试时，先备份并移走确认由本次操作创建的目录，包括只复制了一部分的目录。保留原有技能和来源不明的文件。

## 在客户端调用

安装到默认目录后重启 Codex。在对话中输入 `$技能名` 和任务说明。

```text
$grill-me 帮我梳理这个需求
$tdd 为这个功能先写行为测试
$technical-doc-workflow 先调整这份 Markdown 草稿的章节逻辑
$technical-doc-workflow 将定稿按参考模板转为 Word
```

**需要显式调用的六项**为 `grill-me`、`grill-with-docs`、`improve-codebase-architecture`、`setup-matt-pocock-skills`、`handoff`、`triage`。其中 `setup-matt-pocock-skills` 只在调用时配置目标项目。

使用其他支持 Agent Skills 的客户端时，请先核对其加载规则、工具和连接器。此处未验证跨客户端兼容性。详见[技能结构与加载方式](https://learn.chatgpt.com/docs/build-skills)及[技能与插件的关系](https://developers.openai.com/plugins/concepts/skills)。

## 按任务准备运行环境

### 推理部署与性能报表

| 技能 | 运行前准备 |
|---|---|
| [day0-workspace](../skills/day0-workspace/SKILL.md) | Python、PyYAML 和 `Asia/Shanghai` 时区数据。按技能说明创建 `workspace.yaml` 和 `catalog.yaml`。默认根目录为 `F:\DAY0`，可通过 `--workspace-root` 或 `DAY0_WORKSPACE_ROOT` 指定。仓库不含真实工作区数据。 |
| [inference-root-cause](../skills/inference-root-cause/SKILL.md) | 自动安装 `day0-workspace`。初始化案例前，先在工作区登记模型和硬件场景。 |
| [inference-benchmark-matrix](../skills/inference-benchmark-matrix/SKILL.md) | 内置运行脚本只需 Python 标准库。实际压测还需 Bash、兼容的 `vllm bench serve` 和推理服务。示例使用文档保留地址，运行前替换并核对服务与硬件。 |
| [image-release](../skills/image-release/SKILL.md) | 镜像命名只需 Python 标准库。交付时按环境准备 Docker、压缩工具、SSH、rsync 和归档平台配置。 |
| [perf-benchmark](../skills/perf-benchmark/SKILL.md) · [perf-e2e-compare](../skills/perf-e2e-compare/SKILL.md) | 需 Windows PowerShell 5.1 和桌面版 Microsoft Excel COM。分散数据归一化和单组双页报表另需 Python、`openpyxl`，单组报表还需 `pywin32`。安装 `perf-e2e-compare` 会补齐 `perf-benchmark` 和 `day0-workspace`。常规安装测试未覆盖 Excel 集成。 |

### 文档、演示与图片

| 技能 | 运行前准备 |
|---|---|
| [pptx](../skills/pptx/SKILL.md) | 新建演示文稿需 Node.js 和 `pptxgenjs`。提取文字、生成缩略图和检查文件需 `python-pptx`、`Pillow`、`defusedxml`、`lxml`。按指南编辑模板时需 `zip`，渲染预览需 LibreOffice 的 `soffice` 和 Poppler 的 `pdftoppm`。 |
| [html-ppt-report](../skills/html-ppt-report/SKILL.md) | 生成可编辑 PPT 需 `python-pptx>=1.0`。检查 HTML 需 Python Playwright 和 Chromium，检查 PDF 需 PyMuPDF。使用 PowerPoint 或 LibreOffice 渲染幻灯片。 |
| [technical-doc-workflow](../skills/technical-doc-workflow/SKILL.md) | 默认先修改 Markdown，明确要求后再转 Word。检查 Markdown 需 `markdown-it-py`。转换另需 `python-docx`、`Pillow` 和 `lxml`，检查排版还需 Word 或相应渲染环境。 |
| [drawio](../skills/drawio/SKILL.md) | 可用随附的离线参考直接编写 XML，生成可编辑的 `.drawio` 文件。转换 Mermaid、应用 ELK 布局或导出 PNG、SVG、PDF 时需 draw.io 桌面版 CLI。生成编辑器链接的示例使用 Node.js，链接包含完整图示内容。 |
| [imagegen](../skills/imagegen/SKILL.md) | 使用客户端的图片工具，或为脚本配置所需的 OpenAI API 凭据。安装时不会调用 API。 |
| [chat-context-archiver](../skills/chat-context-archiver/SKILL.md) | 归档脚本需要 PowerShell。 |

本合集的 `pptx` 取自 [Anthropic 的固定版本 719bc4d7](https://github.com/anthropics/skills/tree/719bc4d770751e89b8937629f83a2f87bcdef070/skills/pptx)，随附 [Apache 2.0 许可证](../skills/pptx/LICENSE.txt)。旧版受限快照未收录。安装器只复制技能文件，所需的 Python 包、npm 包和桌面程序需另行准备。

`humanizer-zh`、`presentation-design` 和 `caveman` 的内容指导可独立使用。仓库未附带 Caveman CLI 和运行时。`life-decision-guide` 还需本地或联网读取 [HowToLiveBetter](https://github.com/eternity4719/HowToLiveBetter) 正文。

### 浏览器、协作与审查

| 技能 | 运行前准备 |
|---|---|
| [agent-browser](../skills/agent-browser/SKILL.md) | 准备 Node.js 24+，运行 `npm install -g agent-browser`。已有可识别的 Chrome 时可直接使用，否则运行 `agent-browser install`。用 `agent-browser skills get core` 读取与本机版本匹配的操作说明。 |
| [playwright](../skills/playwright/SKILL.md) | 准备 Node.js、npm 和 npx。默认包装脚本需要 Bash，Windows 可用 Git Bash 或 WSL，自定义安装位置时调整 `PWCLI`。已全局安装 `playwright-cli` 时也可直接运行，无需包装脚本。 |
| GitHub / GitLab 工作流 | 按平台准备 `gh` 或 `glab`，并确认账号具备目标仓库权限。 |
| [long-task-review](../skills/long-task-review/references/usage.md) | 可用 `--local-result` 导入本地审查结论。外部审查需要任务授权、Claude Code 和自行配置的 DeepSeek 接口。只记录任务可单独安装 `long-task-control`。 |
| [ocra-review](../skills/ocra-review/SKILL.md) | 需 Windows x64、Python 3.12、Git 和 Node.js 22.19 或更高版本。默认使用 `%ProgramFiles%\nodejs\node.exe`，也可将 `OCRA_NODE` 设为可信的绝对路径。运行时配置见下方。 |

<details>
<summary>Ocra 的固定版本与运行环境检查</summary>

在 `%LOCALAPPDATA%\Programs\Ocra\0.33.1` 下单独准备运行环境。该版本使用 `@open-cr-agent/cli@0.33.1`、`@modelcontextprotocol/sdk@1.32.2` 和 `zod`（本次核对为 4.6.7）。独立的 Codex CLI 0.180.0 使用 npm 别名 `@openai/codex-win32-x64@npm:@openai/codex@0.180.0-win32-x64`。请确认这些包可以从该目录的 `node_modules` 加载。

登录后，先在同一个 `CODEX_HOME`（默认 `~/.codex`）下启动 Codex 并刷新模型列表。检查环境时，脚本会读取该目录的 `models_cache.json`，其中至少要有一个 `visibility` 为 `list` 的模型。确认后在仓库根目录执行检查。

```sh
python -I -B -X utf8 skills/ocra-review/scripts/review.py doctor
```

实际审查会将选定的材料交给模型。请先确认材料允许送审。

</details>

<details>
<summary>原笔记中的 10 项技能与 3 项共享依赖</summary>

| 来源 | 技能 | 用途 |
|---|---|---|
| [Vercel](https://github.com/vercel-labs/skills) | [find-skills](../skills/find-skills/SKILL.md) | 查找和安装技能 |
| [Matt Pocock](https://github.com/mattpocock/skills) | [grill-me](../skills/grill-me/SKILL.md) | 追问并澄清需求 |
| Matt Pocock | [grill-with-docs](../skills/grill-with-docs/SKILL.md) | 梳理方案并生成设计文档 |
| Matt Pocock | [improve-codebase-architecture](../skills/improve-codebase-architecture/SKILL.md) | 检查架构并提出改进建议 |
| Matt Pocock | [tdd](../skills/tdd/SKILL.md) | 测试驱动开发 |
| [Anthropic](https://github.com/anthropics/skills) | [frontend-design](../skills/frontend-design/SKILL.md) | 设计前端界面 |
| [Vercel](https://github.com/vercel-labs/agent-browser) | [agent-browser](../skills/agent-browser/SKILL.md) | 自动化浏览器操作 |
| Matt Pocock | [setup-matt-pocock-skills](../skills/setup-matt-pocock-skills/SKILL.md) | 配置项目工程工作流 |
| Matt Pocock | [handoff](../skills/handoff/SKILL.md) | 生成交接文档 |
| Matt Pocock | [triage](../skills/triage/SKILL.md) | 分类并核实 Issue 和 PR |

安装器按需递归补齐 [grilling](../skills/grilling/SKILL.md)、[domain-modeling](../skills/domain-modeling/SKILL.md) 和 [codebase-design](../skills/codebase-design/SKILL.md)。

</details>
