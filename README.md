# AI Skills Collection

按任务挑选 Codex 技能，查看运行条件和依赖，再按需安装。使用其他客户端前，请核对它的 Agent Skills 加载方式和工具支持。

[可安装技能目录](docs/skills.md) · [安装与运行环境](docs/setup.md) · [插件与内置技能](external/README.md) · [维护指南](docs/maintenance.md)

## 按任务找技能

<!-- catalog:start -->

**87 项技能** · **38 项可安装** · **49 项仅索引** · **10 个分类**

| 使用场景 | 分类 ID | 可安装 | 仅索引 |
|:---|:---|---:|---:|
| [推理部署与性能优化](docs/skills.md#inference) | `inference` | [6](docs/skills.md#inference) | — |
| [软件工程与代码审查](docs/skills.md#engineering) | `engineering` | [10](docs/skills.md#engineering) | [1](external/README.md#engineering) |
| [长任务与协作](docs/skills.md#workflow) | `workflow` | [3](docs/skills.md#workflow) | — |
| [文档与汇报](docs/skills.md#documents) | `documents` | [4](docs/skills.md#documents) | [7](external/README.md#documents) |
| [浏览器与自动化](docs/skills.md#browser) | `browser` | [2](docs/skills.md#browser) | [2](external/README.md#browser) |
| [学习与知识管理](docs/skills.md#knowledge) | `knowledge` | [3](docs/skills.md#knowledge) | — |
| [通用辅助](docs/skills.md#general) | `general` | [4](docs/skills.md#general) | [5](external/README.md#general) |
| [技能与工具管理](docs/skills.md#tools) | `tools` | [6](docs/skills.md#tools) | [3](external/README.md#tools) |
| [在线协作](external/README.md#collaboration) | `collaboration` | — | [10](external/README.md#collaboration) |
| [产品模板](external/README.md#templates) | `templates` | — | [21](external/README.md#templates) |

<!-- catalog:end -->

点击数字查看具体条目。**可安装**的技能随仓库提供，**仅索引**的条目需从对应产品或上游获取。

## 初次使用

使用 Git 克隆仓库，建议使用 Python 3.10 或更高版本。以下命令可在 PowerShell 或 Bash 中运行。

```sh
git clone https://github.com/thegodloy-jpg/ai-skills-collection.git
cd ai-skills-collection
python install.py --list
python install.py --search Excel
```

例如，需要从性能数据制作汇报时，可先检查依赖和目标目录，再执行安装。

```sh
python install.py --skills perf-e2e-compare html-ppt-report --dry-run
python install.py --skills perf-e2e-compare html-ppt-report
```

默认写入 `$CODEX_HOME/skills`，未设置时使用 `~/.codex/skills`。安装器自动补齐技能依赖并检查 SHA-256。**有同名目录时整批停止**。已有安装的用户可先[比较新旧版本](docs/setup.md#已有技能或遇到同名冲突)。

重启 Codex 后，在对话中输入任务。使用报表或浏览器功能前请核对[运行环境](docs/setup.md#按任务准备运行环境)。

```text
$perf-e2e-compare 用这组 CSV 生成双页性能报告，区分总输出吞吐和总 E2E 吞吐。
$html-ppt-report 把已核对的性能数据整理成 HTML 汇报页和可编辑 PPT。
```

## 常用操作

| 想做什么 | 在仓库根目录执行 |
|:---|:---|
| 查看推理类的全部技能 | `python install.py --list --category inference` |
| 在文档类中搜 PPT | `python install.py --search PPT --category documents` |
| 预检两个分类的安装范围 | `python install.py --category inference documents --dry-run` |
| 安装长任务管理与审查技能 | `python install.py --category workflow` |
| 把全部可安装技能放到独立目录 | `python install.py --all --dest ../skills-preview` |

`--list` 和 `--search` 只查询。**单独使用 `--category` 会执行安装**。混合分类自动略过仅索引项。若选中纯索引分类，整批停止并提示获取方式。

## 从具体工作开始

| 任务 | 推荐入口 |
|:---|:---|
| 压测或排查推理服务 | 用 [day0-workspace](skills/day0-workspace/SKILL.md) 登记环境，用 [inference-benchmark-matrix](skills/inference-benchmark-matrix/SKILL.md) 控制变量，异常时用 [inference-root-cause](skills/inference-root-cause/SKILL.md) 整理证据。 |
| 评审需求和代码 | 用 [grill-me](skills/grill-me/SKILL.md) 澄清需求，用 [tdd](skills/tdd/SKILL.md) 写行为测试，再用 [ocra-review](skills/ocra-review/SKILL.md) 复核改动。 |
| 跟踪跨会话任务 | 用 [long-task-control](skills/long-task-control/SKILL.md) 记录检查点，用 [long-task-review](skills/long-task-review/SKILL.md) 复核，再用 [handoff](skills/handoff/SKILL.md) 交接。 |
| 编写技术文档 | 用 [technical-doc-workflow](skills/technical-doc-workflow/SKILL.md) 整理内容，用 [drawio](skills/drawio/SKILL.md) 补图，再按需生成 Word。 |

## 来源与许可

[技能清单](catalog.json) 记录分类、标签、依赖、来源与文件校验值。[第三方声明](THIRD_PARTY_NOTICES.md) 列出上游版本和改动，[许可证目录](licenses/) 保留授权文本。仓库原创整理和所有者提供的技能使用 [MIT](LICENSE)，第三方内容沿用各自许可。
