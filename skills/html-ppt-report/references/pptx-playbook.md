# PPTX 手册（python-pptx）

生成器：`assets/pptx_kit.py`（python-pptx 1.0+）。样式参数见 `design-system.md`。

## 1. 最小骨架

```python
from pptx_kit import *
prs = new_deck()                                   # 13.333 × 7.5 in
s = add_slide(prs, name="总览", bg="paper")         # name = HTML data-nav
slide_header(s, "示例报告 / 总览", "标题写结论", "副标题一句话论据", 2, 4)
kpi_row(s, [{"n": "17.5 笔", "t": "高峰时 P1 平均等待"}, ...])
column_chart(s, ["P1","P2","P3"], [("高峰前",[2,20,1]),("高峰时",[17,15,18])], .65, 3.8, 6.0, 2.1)
table(s, rows, .65, 3.5, 6.7, 2.4)
callout(s, "结论：……", label="判断", tone="teal")
footnote(s, "来源 / 口径：……")
add_notes(s, "演讲者备注：数字、算法、边界条件、命令。")
wire_nav(prs, [("总览", 1), ("方法", 2), ("结论", 3)],
         active_map={1: "总览", 2: "方法", 3: "结论"})
prs.save("deck.pptx")
```

运行示例：`python assets/pptx_kit.py out.pptx`。

## 2. HTML → PPT 对照

| HTML | PPT（pptx_kit） |
|---|---|
| `<section class="sheet" id data-nav>` | `add_slide(prs, name=data-nav)`，顺序一致 |
| `<h1>` | `slide_header(..., title)` / `textbox(name="标题")` |
| `.lead` | `slide_header(..., lead)` |
| `.kpis/.kpi` | `kpi_row` |
| `.hint` | `callout(label, tone)`；`tone` = teal/blue/gold |
| `.term` | `dark_panel`；完整命令同时写进备注 |
| `.tablewrap table` / `.decision` | `table(...)`（原生表格） |
| SVG 图 | `column_chart` / `line_chart`（原生图表，同数据） |
| `<details>` / 口径说明 | 演讲者备注 `add_notes` |
| 页末 `.sm` 来源 | `footnote` |
| 顶部导航/TOC | `wire_nav` + 可点击内链；封面章节卡 `click_action` |

一页 HTML = 一页 PPT，不增不减；只把交互元素（tabs、复制按钮、筛选器）改成静态展示或放进备注。

## 3. 常用 helper 速查（pptx_kit.py）

| 函数 | 要点 |
|---|---|
| `new_deck()` / `add_slide(prs, name, bg)` | 16:9；blank 布局；设置 cSld name |
| `textbox(slide, text, x,y,w,h, size,color,bold, align,valign, font, line_spacing, name)` | `\n` 分段；margin=0；`word_wrap=True`、`auto_size=NONE` |
| `rect(slide, x,y,w,h, fill,line,radius,name)` | 圆角、无阴影；可当卡片/底色 |
| `slide_header(...)` | 章节标签 + 页码 + 标题 + 副标题 |
| `wire_nav(prs, items, active_map=...)` | 所有页建完后调用；画导航并连内链 |
| `kpi_row(slide, items, ...)` | 3–4 个数字卡；`n` 含单位 |
| `callout(slide, text, label=None, tone="teal")` | 底部结论条（青绿/蓝/橙） |
| `table(slide, rows, ...)` | 原生表格；`rows[0]` 表头；`col_widths` 为相对权重 |
| `column_chart` / `line_chart` | 原生图表；数据标签、图例、颜色、字号已设好 |
| `dark_panel(slide, title, code, ...)` | 深底等宽命令块 |
| `embed_xlsx(slide, xlsx, preview_png, x,y,w,h, name)` | 嵌入 Excel（单击打开） |
| `footnote` / `add_notes` | 数据口径脚注 / 演讲者备注 |

## 4. 字体与中文

- 中文字体要**同时设 `a:latin` 与 `a:ea`**；`run.font.name` 只写 latin。`_style_run()` 已处理，自己写时照抄 `a:ea` 那段。
- `rPr.set('lang','zh-CN')`。
- 正文不小于 12pt，脚注不小于 9pt；放不下先删字，不缩字号。
- 文本框 `margin_*=0`、`word_wrap=True`、`auto_size=MSO_AUTO_SIZE.NONE`，否则文字会从框里挤出去或自动缩放。

## 5. 原生图表

- 所有数值来自 facts.json；**不要贴图**。
- 图表不自带标题：在图表上方放一个 `textbox` 小标题（`name="图表标题"`）。
- 系列颜色用语义色：蓝 `blue`、青绿 `teal`、橙 `gold`。
- 关键数值显示在图上：`plot.has_data_labels=True`；柱状 `position=OUTSIDE_END`。**堆叠柱/条不要用 `OUTSIDE_END`**（会写出损坏文件，只能用 `ctr`/`inEnd`/`inBase`）。
- 图例：系列 ≥2 时放底部（`legend.position=BOTTOM`，`include_in_layout=False`）；**给图例留高度**：图表框底边不要被 callout/脚注压住，否则图例被遮（示例里图表高 2.08in、callout 在 6.02in）。
- 坐标轴：`value_axis.minimum_scale=0`，网格线改色 `line`，字号 10.5；`category_axis.tick_labels` 字号 11。
- 组合图/次坐标轴、误差线等 PowerPoint 原生但 python-pptx 不暴露的，谨慎处理；不做复杂组合图，拆成两张或改用表格。
- 改已有图表：`chart.replace_data(CategoryChartData)` 会重建 series；改颜色/标签/字体的代码要重跑一遍。

## 6. 原生表格

- `table(...)` 的 `col_widths` 是相对权重，内部会按总宽折算；`row_heights` 同理。
- 表头浅蓝 `EDF3FA` + 深字 `38516B`，斑马纹 `F6F9FD`；表内字号 12–13，一页最多 12 行。
- 长文本会折行：宁可加宽/改短文案，不要用自动缩字号。
- 决策表最后一列加粗成“下一步”色（可在 `table` 生成后单独设置 cell 的 run 颜色），或直接用 `callout` 总结。

## 7. 章节导航与内链

- 页眉章节标签写“系列 / 章节”；右上角页码 `0N / 0M`。
- 导航条：`wire_nav(prs, items, active_map)`；当前页填充蓝色（深色页用 mint），文字白色/深蓝；其余 muted 无底。
- 内链是 `click_action.target_slide = prs.slides[i]`，必须在**所有页创建完成之后**连；`check_deck.py` 会统计 action=101 的链接。
- 封面章节卡整块可点（卡片 + 标题 + 说明三个 shape 都连同一页）。
- `cSld name`（页面名称）用 HTML 的 `data-nav`，`--html` 对比会用到。

## 8. 演讲者备注

- 每页必须写；建议 150–400 字，页面正文不重复。
- 结构：**结论一句 → 关键数字与算法 → 边界/反例 → 复现命令（如有）**。
- 示例：

```text
总览页。KPI：高峰时 P1 平均等待 17.5 笔，P2 15.3 笔，D 端等待峰值不超过 2 笔。
柱图对比高峰前与高峰时的等待笔数：P1 2→17.5，P2 20→15.3，P3 1→18。
依据：三台 P 同时排队，说明不是单台分流问题；D 端等待很少，说明 D 有余量。
边界：Waiting 是采样快照，不是单笔等待时长。
```

- 命令、日志片段放备注里；页面上的终端块只是示意。
- 备注同样受脱敏要求约束（除非是示例命令参数）。

## 9. 嵌入 Excel（需要客户点开复核数据时）

`python-pptx 1.0+` 自带 `add_ole_object`；`pptx_kit.embed_xlsx` 已封装：

```python
embed_xlsx(slide, "复核数据.xlsx", "button.png", 8.13, 6.0, 4.55, 0.68,
           name="Excel 附件 · 交接量复核", alt="32 段交接明细")
```

要点：

1. **预览图**：准备与按钮同尺寸的 PNG（例如 4.55×0.68 in → 328×49 px 的 72dpi 基准，2x 更清晰），用品牌色画按钮；Excel 图标可以从系统提取或用 `AddOleObject` 默认图标。
2. 嵌入后加动作，放映时单击直接打开 Excel：
   ```python
   c = gf._element.xpath("p:nvGraphicFramePr/p:cNvPr")[0]
   c.set("descr", alt)
   act = OxmlElement("a:hlinkClick"); act.set(qn("r:id"), ""); act.set("action", "ppaction://ole?verb=1")
   c.insert(0, act)
   ```
3. 用 PowerPoint COM 验证（PowerShell 7）：`shape.Type -eq 7`、`OLEFormat.ProgID -eq 'Excel.Sheet.12'`、`ActionSettings(1).Action -eq 11`。
4. 已知问题：PowerPoint 打开并关闭嵌入的 Excel 后可能重写 OLE 预览，导致按钮图标消失/变窄。**修复**：把按钮外观固定成独立图片叠在 OLE 对象上（OLE 设为无填充或透明），或把预览图换成与目标一致的 PNG；改完连续做两轮“打开 Excel → 关闭 → 保存 → 重开 PPT”，检查按钮位置/尺寸/截图 hash 不变再交付。
5. 嵌入的 xlsx 里用公式时写缓存值（openpyxl `data_only=True` 能读到），避免打开即出现“重新计算/链接”提示；数据量大时用 xlsxwriter 常量内存模式。
6. 不需要客户点开 Excel 时，优先用原生 chart（其数据工作簿本身已嵌入 PPT，可右键“编辑数据”），不必额外 OLE。

## 10. 修改已有 PPT（增量改字）

- 优先从 facts 重新生成；必须改现有稿时：
  - 用 `Presentation(path)` 打开，按 `shape.name` 定位（生成时给每个关键文本框写 name）。
  - 改段落时保留第一个 run 的格式：把新文本写进 `runs[0].text`，其余 run 清空；多行则复制原 `<a:p>` 结构。
  - 同步改 notes（`slide.notes_slide.notes_text_frame`）。
- 改完做 zip 级完整性检查（`zipfile.testzip() is None`）与 `check_deck.py`；保留修改前副本。

## 11. 渲染校验

**导出 PDF**

- Windows（推荐 PowerShell 7，5.1 可能报 `TYPE_E_CANTLOADLIBRARY`）：

```powershell
$app = New-Object -ComObject PowerPoint.Application
$p = $app.Presentations.Open($src, $true, $false, $false)   # 只读、无窗口
$p.SaveAs($dst, 32)                                          # 32 = PDF
$p.Close()
```

- 跨平台：`soffice --headless --convert-to pdf deck.pptx`（需 LibreOffice）。

**转 PNG 看页面**

```python
import pymupdf
doc = pymupdf.open("deck.pdf")
for i, page in enumerate(doc):
    page.get_pixmap(dpi=110).save(f"slide{i+1}.png")
```

**自动检查**

```bash
python scripts/check_deck.py deck.pptx --html report.html --pdf deck.pdf --privacy
# 命令/示例参数里的时间（如 awk lo='08:00'）可豁免：
python scripts/check_deck.py deck.pptx --html report.html --privacy --allow "awk -v"
```

检查项：页数、页面名、备注长度、内链、越界、疑似文字溢出、HTML section 数/名称对照、PDF 页数与逐页文本、隐私正则（IP/日期/时刻/邮箱/本机路径/长编号/请求 ID）、自定义 `--forbid`。

- 有渲染条件时逐页看 PNG：遮挡、溢出、图例被盖、表格换行难看；**没有做渲染核对要在交付说明里写清楚**。

## 12. 常见坑

- 给封面卡片等前向链接设 `target_slide` 时，所有目标页必须已创建；分两段建（先建页，再连链接）。
- `slide.notes_slide` 首次访问会创建备注页，是正常行为。
- `add_textbox` 默认带内部边距（~0.1/0.05 in），必须置 0。
- `shadow.inherit=False` 去掉形状默认阴影。
- 中文换行：PowerPoint 会在任意汉字间断行，短宽框容易出现孤字；用更宽的列或更短文案。
- chart 数据标签 `OUTSIDE_END` 仅限柱状/条形等非堆叠图；使用前确认 chart type。
- 测试时不要在别人已打开 PowerPoint 时调用 `Quit()`；只关闭你自己打开/创建的 Presentation。
- 用 `zipfile.testzip()` 和重新 `Presentation()` 打开做保存后自检。
