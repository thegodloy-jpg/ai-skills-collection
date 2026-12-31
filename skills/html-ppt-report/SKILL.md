---
name: html-ppt-report
description: 把一组数据与结论做成离线多页 HTML 汇报（16:9 分页、键盘翻页、可打印为 PDF），并生成同版式的可编辑 PPTX（16:9、原生图表/表格、可点击章节导航、演讲者备注），最后做双端校验。用于“做一个 HTML 汇报/报告并配 PPT”“把这套汇报整理成模板”“HTML 转 PPT”“统一样式/格式化汇报页与幻灯片”“项目复盘/方案/调优/故障分析汇报”等任务。触发词：HTML 报告、汇报页、配套 PPT、PPT 模板、html 转 ppt、模板格式化、幻灯片美化。
---

# HTML 汇报页 + 配套 PPT

把同一份内容做成两份交付物：一份浏览器直接打开、可打印成 PDF 的离线 HTML 汇报，一份可继续编辑的 16:9 PPTX。两份**同页序、同标题、同数字、同配色**。

## 何时使用

- 用户要 HTML 报告/汇报页，同时要配套 PPT（或“转成 PPT”“做成模板复用”）。
- 把一组分析结论做成逐页演示材料：项目复盘、配比/调优方案、故障定位、评审、汇报。
- 只做 PPT 不做 HTML 时，可只用 §4–§5 和 references/pptx-playbook.md。
- 只要 Markdown/Word 文档时不要用本技能（用文档类技能）。

## 硬性规则

1. **单一内容源**。先定 `页面计划表` 和 `facts.json`（数字、口径、出处），HTML 内联 SVG 与 PPT 原生图表都从它取数。禁止两边各写一套数字。
2. **一页一个结论**。主标题写结论或问题，副标题（lead）一句话给论据；不要把章节名当标题。
3. **正文短，备注长**。页面正文 3–6 个信息块；详细数字、公式、边界条件、日志命令放 PPT 演讲者备注（HTML 用 `<details>` 放同一段）。
4. **原生可编辑**。PPT 图表用原生 chart、表格用原生 table、文字用文本框；不拿截图冒充图表或整页贴图。
5. **离线自包含**。HTML 不引用 CDN、外链字体或本地资源；PPT 不依赖外部字体/链接图片。
6. **脱敏**。默认不出现内部实例编号、账号、水印、精确时间/IP；时间按需模糊为“高峰前 / 高峰期 / 调整后”。
7. **证据分层**。页面和备注都要区分：实测值 / 推算值 / 估计值 / 建议；每个图表标注口径与来源。
8. **双端校验通过才算完成**；没做的验证要明确说没做（例如“未现场渲染”）。

## 改造模板

- 换主题：同时改 `assets/report-template.html` 的 `:root` token 与 `assets/pptx_kit.py` 的 `PALETTE` / `FONT`；改完重跑两个校验脚本。组件结构与色名（blue=第一对象、teal=正向、gold=提醒）保持不变。
- 加页：HTML 复制一个 `<section class="sheet">` 改 `id`/`data-nav`；PPT 按同类原型加页（见 design-system 的页面原型）；两边页数必须一致。
- 删示例：把模板里的示例标题、KPI、图表、备注全部替换成真实数据与结论；不要保留“示例数据”字样。
- 改尺寸：PPT 一律 16:9（13.333×7.5in）；如需其他比例，先改 `SLIDE_W/H` 并重排坐标，不能只拉伸。

## 工作流

### 0. 页面计划（先做表）

输出并确认一张表，再动手：

| 页 | HTML id | data-nav（章节名） | 标题（结论/问题） | 论据 / 图表 | 备注要点 |
|---|---|---|---|---|---|

页数由内容定（常见 6–12 页）。同时定：配色（默认用 references/design-system.md）、每页 archetype（封面 / 总览 / 分析 / 时间线 / 结论）。

### 1. 写 facts.json

```json
{
  "title": "报告名",
  "pages": [{"id": "overview", "nav": "总览", "title": "…", "lead": "…"}],
  "kpis": [{"n": "17.5", "unit": "笔", "t": "高峰均值"}],
  "charts": {"p_wait": {"cats": ["P1", "P2", "P3"], "series": [["高峰前", [2, 20, 1]], ["高峰时", [17, 15, 18]]], "unit": "笔", "source": "…"}},
  "notes": {"overview": "完整备注文字…"}
}
```

没有的数据标“待补”，不补造。

### 2. 做 HTML

- 复制 `assets/report-template.html` 到交付目录，改名，替换示例内容。
- 每页一个 `<section class="sheet" id="…" data-nav="…">`；JS 自动生成顶部导航与 TOC，并管理显示/隐藏（第一页之外可保留 `hidden`）。
- 组件、CSS 约定见 `references/html-playbook.md`；配色/字号见 `references/design-system.md`。
- 内联 SVG 画图（模板含柱状图起手式）；交互用 `.tabs`、`<details>`、复制按钮，确保打印不受影响。
- 打印：`@page { size: A4 landscape }`；打印时全部 section 顺序展开、一页一张、块不跨页。

### 3. 验证 HTML

```bash
python scripts/verify_html.py report.html --out _check/html
```

检查：section 数 = 导航数；退出/进入翻页与键盘导航；无外部请求；打印 PDF 页数 = section 数；生成 1366×768 与 390 宽截图。**必须看截图**：遮挡、溢出、标题挤出。有问题改完重验。

### 4. 做 PPT

- 用 `assets/pptx_kit.py` 的 helper（python-pptx 1.0+），或按 `references/pptx-playbook.md` 手写。
- 尺寸 `13.333 × 7.5 in`；色板与 HTML 相同；中文字体 `Microsoft YaHei`（同时设 `a:latin` 与 `a:ea`）。
- 每页 = 一个 section：顶部章节标签 + 可点击章节导航 + 标题 + 副标题（claim）+ 正文块 + 脚注（口径/来源）+ 页码 `0N / 0M`；页面名称 = data-nav。
- 图表用原生 chart，数值来自 facts；表格用原生 table。需要客户复核数据时嵌入 Excel（见 playbook 的 OLE 章节）。
- 所有页建完后再连章节导航（`shape.click_action.target_slide = prs.slides[i]`），避免前向引用失败。

### 5. 验证 PPT

```bash
python scripts/check_deck.py deck.pptx --html report.html --privacy
# 命令/示例参数里含 HH:MM 等可豁免：
python scripts/check_deck.py deck.pptx --html report.html --privacy --allow "awk -v"
```

- 有渲染条件时先转 PDF：PowerPoint COM（Windows，用 PowerShell 7）或 `soffice --headless --convert-to pdf deck.pptx`；再 `--pdf deck.pdf` 做文本对齐检查。导出脚本见 references/pptx-playbook.md §11。
- 必查：页数与 HTML 一致、备注非空、内链有效、形状不越界、渲染文本包含页面文字、隐私正则通过。
- 有渲染条件就逐页看图；没有要说明“未做渲染核对”。

### 6. 交付

- 同目录交付：`<name>.html`、`<name>.pptx`、可选 PDF、`README.md`（打开方式、页对应、修改入口）。
- 打包 zip + `sha256`；保留原稿/旧版；文件名带版本或日期。
- 最终回复：路径 + 页数 + 已验证项 + 未验证项。

## 文案与格式要点（详见 references/content-formatting.md）

- 标题句式：`对象｜结论或问题`（如“P 端负载分析｜排队集中在一台，还是多台都在等？”）；副标题一句话 claim。
- 小标签直白：`读图 / 读数 / 统计方法 / 口径`；需要时直接写 `现象 / 原因 / 判断 / 结论 / 下一步`。
- 颜色语义固定且 ≤4 个主色：蓝 = 第一对象/正常，青绿 = 第二对象/正向/结论，橙 = 风险/注意，灰 = 辅助。
- 去 AI 味：短句、动词、具体数字；不堆 bullet；不用“赋能/闭环/深度洞察”等空词。
- 数字带单位、口径、时间窗；比较要同口径；分清“约”和精确。
- 每页脚注写来源与统计窗口；无来源不放图表。
- 备注模板：结论（1 句）+ 关键数字与算法 + 边界/反例 + 复现命令（如有）。

## 文件索引

| 文件 | 用途 |
|---|---|
| `assets/report-template.html` | 可运行 HTML 起手模板（4 页，含导航/打印/图表/表格/终端框/时间线/折叠区） |
| `assets/pptx_kit.py` | python-pptx 工具集 + 4 页示例 PPT 生成器（`python pptx_kit.py out.pptx`） |
| `scripts/verify_html.py` | Playwright 校验 HTML：翻页、无外链、打印页数、截图 |
| `scripts/check_deck.py` | PPTX 结构与文本校验：页数/备注/内链/越界/PDF 文本/隐私正则 |
| `references/design-system.md` | 色板、字号、网格、页面原型、组件尺寸 |
| `references/html-playbook.md` | HTML 模板结构、CSS/JS 约定、SVG 图做法、打印与适配 |
| `references/pptx-playbook.md` | python-pptx 用法、图表/表格/备注/OLE 嵌入 Excel、渲染与排查 |
| `references/content-formatting.md` | 标题/论据/去 AI 味/脱敏/口径/备注写法 |
