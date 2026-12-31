# 维护技能目录

[返回首页](../README.md) · [技能清单](../catalog.json) · [第三方声明](../THIRD_PARTY_NOTICES.md)

## 先选文件

| 要修改什么 | 修改位置 |
|:---|:---|
| 技能名称、用途、主分类、检索词 | [catalog.json](../catalog.json) |
| 技能正文、脚本、模板 | `skills/<name>/`，保留许可证和第三方声明 |
| 安装、预检、查询 | [install.py](../install.py) 与 [安装测试](../tests/test_install.py) |
| 运行环境和手动调用方式 | [安装指南](setup.md) |
| 首页分类表、可安装目录、仅索引目录的排版 | [目录生成脚本](../scripts/build_catalog.py) |
| 分类和目录的一致性检查 | [目录测试](../tests/test_catalog.py) |

## 新增或更新技能

1. 核对来源、固定版本、许可与分发方式。`bundled` 目录放在 `skills/<name>/` 下，`official-install` 只登记获取入口，`path` 为 `null`。不随仓库分发账号、凭据、业务日志和安装缓存。
2. 在 `catalog.json` 的 `skills` 数组中维护唯一的 `id`，保留已有的 `scope`、`distribution` 和 `source`。每项选择一个 `category`，值必须是顶层 `categories` 中的英文 ID。将常用同义词、缩写与产物格式写入 `tags`。例如 `perf-e2e-compare` 的主分类是 `inference`，也可以通过 `Excel` 和 `SLA` 找到。
3. `dependencies` 填直接依赖的可安装技能 ID。外部程序、模型账号和插件连接写入运行环境说明。安装器会递归补齐技能依赖，循环依赖会被拒绝。
4. 更新快照日期、来源、改动说明与对应校验值。`original_files_sha256` 记录打包处理前的原文件，`files_sha256` 记录公开目录内全部文件的实际字节，键为相对路径，分隔符为 `/`。只修改分类和标签时保留已有的文件校验值。
5. 更新涉及的许可说明、调用示例和运行环境。检查下方命令的输出，再查看 Git 差异，确认变更范围。

## 生成和验证

在仓库根目录运行。生成脚本只更新首页和两份目录中 `<!-- catalog:start -->` 与 `<!-- catalog:end -->` 之间的内容。标记外的示例、安装条件和许可说明需单独维护。

```sh
python scripts/build_catalog.py
python scripts/build_catalog.py --check
python -B -m unittest discover -s tests -v
python install.py --all --dry-run --dest ../skills-check
```

`--check` 不写文件，目录与清单不一致时返回非零退出码。安装测试使用临时目录。可选 Word 回归测试需要安装指南列出的文档依赖。最后一条命令要求目标下没有同名技能，用于核对文件与目标冲突，不会实际复制。

分类调整保持 `skills/<name>/` 路径不变。新增分类时使用小写英文、数字和连字符，首字符用英文。分类 ID 同时用于命令行和页面锚点，更名时请同步检查文档示例和已有链接。
