# -*- coding: utf-8 -*-
"""pptx_kit.py — 16:9 可编辑汇报 PPT 的最小工具集，附 4 页示例。

用法：
    from pptx_kit import *
    prs = new_deck()
    s = add_slide(prs, name="总览")
    slide_header(s, "示例 / 总览", "标题=结论", "副标题一句话论据", 2, 4)
    kpi_row(s, [{"n": "17.5 笔", "t": "高峰时 P1 平均等待"}, ...])
    column_chart(s, ["P1","P2","P3"], [("高峰前",[2,20,1]),("高峰时",[17,15,18])], .65, 3.5, 6, 2.5)
    table(s, rows, .65, 3.5, 6, 2.2)
    callout(s, "结论：……")
    footnote(s, "来源 / 口径：……")
    add_notes(s, "演讲者备注：完整数字、算法、边界条件、命令。")
    # 所有页建完后连章节导航
    wire_nav(prs, [(label, idx), ...])
    prs.save("deck.pptx")

命令行：python pptx_kit.py out.pptx   # 生成 4 页示例，可直接用 check_deck.py 校验
"""
from __future__ import annotations

import argparse
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

SLIDE_W, SLIDE_H = 13.333, 7.5
FONT = "Microsoft YaHei"
MONO = "Consolas"
PALETTE = {
    "navy": "102949", "ink": "132C47", "blue": "145BC6", "teal": "007967",
    "gold": "AA4B12", "muted": "526883", "line": "D6E1EF", "paper": "FFFFFF",
    "bg": "F2F6FB", "night": "102946", "tint": "EDF4FF", "good": "EAF7F3",
    "warn": "FFF6EB", "on_dark": "D4E6F5", "on_dark_mut": "C8D9E7",
    "mint": "5CE0C2", "soft_panel": "1B3A5A", "zebra": "F6F9FD",
    "head_text": "38516B",
}
_ALIGN = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}
_VALIGN = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}


def rgb(value: str) -> RGBColor:
    return RGBColor.from_string(PALETTE.get(value, value).lstrip("#").upper())


def new_deck() -> Presentation:
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    return prs


def add_slide(prs: Presentation, name: str | None = None, bg: str | None = None):
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank layout
    if name:
        slide._element.cSld.set("name", name)
    if bg:
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = rgb(bg)
    return slide


def _style_run(run, size: float, color: str, bold: bool, font: str) -> None:
    f = run.font
    f.size = Pt(size)
    f.bold = bold
    f.name = font
    f.color.rgb = rgb(color)
    rPr = run._r.get_or_add_rPr()
    rPr.set("lang", "zh-CN")
    ea = rPr.find(qn("a:ea"))
    if ea is None:
        ea = OxmlElement("a:ea")
        rPr.append(ea)
    ea.set("typeface", font)


def textbox(slide, text, x, y, w, h, size=14, color="ink", bold=False,
            align="l", valign="m", font=FONT, line_spacing=None,
            space_after=0, name=None, wrap=True):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = wrap
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = _VALIGN[valign]
    for i, line in enumerate(str(text).split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = _ALIGN[align]
        p.space_before = Pt(0)
        p.space_after = Pt(space_after)
        if line_spacing:
            p.line_spacing = line_spacing
        run = p.add_run()
        run.text = line
        _style_run(run, size, color, bold, font)
    if name:
        box.name = name
    return box


def rect(slide, x, y, w, h, fill=None, line=None, radius=None, name=None,
         line_width=1.0):
    kind = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius:
        try:
            sh.adjustments[0] = min(0.5, radius / min(w, h))
        except Exception:
            pass
    if fill:
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(fill)
    else:
        sh.fill.background()
    if line:
        sh.line.color.rgb = rgb(line)
        sh.line.width = Pt(line_width)
    else:
        sh.line.fill.background()
    try:
        sh.shadow.inherit = False
    except Exception:
        pass
    if name:
        sh.name = name
    return sh


def add_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text.strip()


def slide_header(slide, eyebrow, title, lead=None, idx=None, total=None,
                 dark=False, title_size=29.0, lead_size=15.0):
    """顶部：章节标签 + 页码 + 标题 + 副标题。"""
    c_mut = "on_dark_mut" if dark else "muted"
    c_main = "paper" if dark else "navy"
    c_lead = "on_dark" if dark else "muted"
    if eyebrow:
        textbox(slide, eyebrow, .65, .238, 3.15, .36, 11.8, c_mut, True,
                name="章节标签")
    if idx is not None and total is not None:
        textbox(slide, f"{idx:02d}  /  {total:02d}", 10.95, .21, 1.73, .30,
                11.5, c_mut, True, "r", name="页码")
    textbox(slide, title, .65, .82, 12.1, .80, title_size, c_main, True,
            name="标题")
    if lead:
        textbox(slide, lead, .65, 1.66, 12.08, .50, lead_size, c_lead, False,
                name="副标题")


def nav_bar(slide, items, active=None, dark=False, x0=3.86, y=.21, h=.415,
            width=.96, gap=.048):
    """章节导航。items: [(label, slide_index), ...]；active: 标签或 None。"""
    x = x0
    for label, _ in items:
        on = (label == active)
        fc = ("navy" if dark else "paper") if on else ("on_dark_mut" if dark else "muted")
        box = textbox(slide, label, x, y, width, h, 12, fc, on, "c", "m",
                      name="章节目录 · " + label)
        if on:
            box.fill.solid()
            box.fill.fore_color.rgb = rgb("mint" if dark else "blue")
            box.line.fill.background()
        x += width + gap


def wire_nav(prs: Presentation, items, dark=False, active_map=None,
             x0=3.86, width=.96):
    """所有页建完后调用：给每页画章节导航并连内链。
    items = [(label, target_slide_idx), ...]；active_map: {slide_idx: label} 或 None。
    """
    n = len(prs.slides)
    for i in range(n):
        slide = prs.slides[i]
        active = None
        if active_map:
            active = active_map.get(i)
            if active is None:
                for lbl, t in items:
                    if t == i:
                        active = lbl
        nav_bar(slide, items, active=active, dark=dark and i == 0, x0=x0, width=width)
    # 连接内链（所有页已存在，可安全前向引用）
    for slide in prs.slides:
        for sh in slide.shapes:
            if not sh.name.startswith("章节目录 · "):
                continue
            label = sh.name.split(" · ", 1)[1]
            for lbl, target in items:
                if lbl == label and 0 <= target < n:
                    sh.click_action.target_slide = prs.slides[target]
                    break


def footnote(slide, text, y=6.98, color="muted", size=9.5, x=.65, w=12.03):
    return textbox(slide, text, x, y, w, .30, size, color, False, name="脚注")


def kpi_row(slide, items, x=.65, y=2.2, w=12.03, h=1.12, gap=.2,
            number_size=29.0, label_size=11.5):
    """items: [{"n": "17.5 笔", "t": "说明", "color": "blue"}, ...]"""
    n = len(items)
    cw = (w - gap * (n - 1)) / n
    for i, it in enumerate(items):
        cx = x + i * (cw + gap)
        rect(slide, cx, y, cw, h, fill="paper", line="line", radius=.08,
             name="KPI 卡")
        textbox(slide, it["n"], cx + .22, y + .10, cw - .44, .58,
                it.get("size", number_size), it.get("color", "blue"), True,
                name="KPI 数字")
        textbox(slide, it["t"], cx + .22, y + .68, cw - .44, .32,
                label_size, "muted", False, name="KPI 标签")


def callout(slide, text, x=.65, y=6.02, w=12.03, h=.66, tone="teal",
            label=None, size=14.2):
    """横幅结论文本。tone: teal（正向）/ blue（信息）/ gold（风险）。"""
    bg = {"teal": "good", "blue": "tint", "gold": "warn"}[tone]
    fg = {"teal": "teal", "blue": "blue", "gold": "gold"}[tone]
    rect(slide, x, y, w, h, fill=bg, line=None, radius=.06, name="结论底色")
    tx = x + .22
    tw = w - .44
    if label:
        textbox(slide, label, x + .22, y, 1.2, h, size, fg, True,
                name="结论标签")
        tx = x + 1.5
        tw = w - 1.72
    textbox(slide, text, tx, y, tw, h, size, "ink", False, name="结论正文")


def table(slide, rows, x, y, w, h, col_widths=None, row_heights=None,
          font_size=12.5, header_size=13.0, header_fill="EDF3FA",
          header_color="head_text", body_color="ink", zebra=True,
          first_col_bold=True, name=None):
    """原生可编辑表格。rows[0] 为表头。col_widths 为相对权重。"""
    nrows, ncols = len(rows), len(rows[0])
    gf = slide.shapes.add_table(nrows, ncols, Inches(x), Inches(y),
                                Inches(w), Inches(h))
    if name:
        gf.name = name
    tbl = gf.table
    tbl.first_row = False
    tbl.horz_banding = False
    if col_widths:
        total = float(sum(col_widths))
        for col, cw in zip(tbl.columns, col_widths):
            col.width = Inches(w * cw / total)
    if row_heights:
        total = float(sum(row_heights))
        for row, rh in zip(tbl.rows, row_heights):
            row.height = Inches(h * rh / total)
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            cell = tbl.cell(ri, ci)
            cell.margin_left = cell.margin_right = Inches(.10)
            cell.margin_top = cell.margin_bottom = Inches(.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if ri == 0:
                cell.fill.fore_color.rgb = rgb(header_fill)
            elif zebra and ri % 2 == 0:
                cell.fill.fore_color.rgb = rgb("zebra")
            else:
                cell.fill.fore_color.rgb = rgb("paper")
            tf = cell.text_frame
            tf.clear()
            tf.word_wrap = True
            for pi, line in enumerate(str(val).split("\n")):
                p = tf.paragraphs[0] if pi == 0 else tf.add_paragraph()
                p.alignment = PP_ALIGN.LEFT
                p.space_before = Pt(0)
                p.space_after = Pt(0)
                run = p.add_run()
                run.text = line
                if ri == 0:
                    _style_run(run, header_size, header_color, True, FONT)
                else:
                    _style_run(run, font_size, body_color,
                               first_col_bold and ci == 0, FONT)
    return gf


def _chart_common(chart, cats, series_count, number_format, label_size,
                  colors, legend):
    chart.has_title = False
    chart.has_legend = bool(legend and series_count > 1)
    if chart.has_legend:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(10)
        chart.legend.font.name = FONT
    plot = chart.plots[0]
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.show_value = True
    dl.number_format = number_format
    dl.number_format_is_linked = False
    dl.font.size = Pt(label_size)
    dl.font.name = FONT
    dl.font.color.rgb = rgb("ink")
    for i, srs in enumerate(chart.series):
        col = colors[i % len(colors)]
        srs.format.fill.solid()
        srs.format.fill.fore_color.rgb = rgb(col)
        srs.format.line.fill.background()
    ca = chart.category_axis
    ca.tick_labels.font.size = Pt(11)
    ca.tick_labels.font.name = FONT
    ca.tick_labels.font.color.rgb = rgb("muted")
    ca.format.line.color.rgb = rgb("line")
    va = chart.value_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = rgb("line")
    va.tick_labels.font.size = Pt(10.5)
    va.tick_labels.font.name = FONT
    va.tick_labels.font.color.rgb = rgb("muted")
    va.minimum_scale = 0
    return plot


def column_chart(slide, cats, series, x, y, w, h, colors=("blue", "teal"),
                 number_format="0", label_size=10.0, gap_width=70,
                 max_scale=None, legend=True, name=None):
    """原生簇状柱图。series = [(名称, 数值列表), ...]"""
    cd = CategoryChartData()
    cd.categories = cats
    for nm, vals in series:
        cd.add_series(nm, vals, number_format=number_format)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(x),
                                Inches(y), Inches(w), Inches(h), cd)
    if name:
        gf.name = name
    ch = gf.chart
    plot = _chart_common(ch, cats, len(series), number_format, label_size,
                         colors, legend)
    plot.gap_width = gap_width
    plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    if max_scale is not None:
        ch.value_axis.maximum_scale = max_scale
    return ch


def line_chart(slide, cats, series, x, y, w, h, colors=("blue", "teal"),
               number_format="0.0", label_size=10.0, max_scale=None,
               legend=True, name=None):
    """原生折线图（带数据点）。series = [(名称, 数值列表), ...]"""
    cd = CategoryChartData()
    cd.categories = cats
    for nm, vals in series:
        cd.add_series(nm, vals, number_format=number_format)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(x),
                                Inches(y), Inches(w), Inches(h), cd)
    if name:
        gf.name = name
    ch = gf.chart
    plot = _chart_common(ch, cats, len(series), number_format, label_size,
                         colors, legend)
    plot.has_data_labels = False  # 折线默认不标每点，避免拥挤
    for i, srs in enumerate(ch.series):
        srs.format.fill.background()
        srs.format.line.color.rgb = rgb(colors[i % len(colors)])
        srs.format.line.width = Pt(2.25)
        srs.smooth = False
    if max_scale is not None:
        ch.value_axis.maximum_scale = max_scale
    return ch


def embed_xlsx(slide, xlsx_path, preview_png, x, y, w, h,
               name="Excel 附件", alt=None):
    """把 .xlsx 嵌入幻灯片（放映时单击预览图打开 Excel）。preview_png 是按钮外观图。"""
    from pptx.enum.shapes import PROG_ID
    gf = slide.shapes.add_ole_object(
        str(xlsx_path), PROG_ID.XLSX, Inches(x), Inches(y), Inches(w), Inches(h),
        str(preview_png), Inches(w), Inches(h))
    gf.name = name
    c = gf._element.xpath("p:nvGraphicFramePr/p:cNvPr")[0]
    c.set("descr", alt or name)
    action = OxmlElement("a:hlinkClick")
    action.set(qn("r:id"), "")
    action.set("action", "ppaction://ole?verb=1")
    action.set("tooltip", "打开 Excel · " + (alt or name))
    c.insert(0, action)
    obj = gf._element.xpath(".//p:oleObj")[0]
    obj.set("name", "Worksheet")
    return gf


def dark_panel(slide, title, code, x, y, w, h, name="终端块"):
    """深底等宽命令/日志块（PPT 内不可复制，正式命令全文放备注）。"""
    rect(slide, x, y, w, h, fill="night", line=None, radius=.06, name=name)
    textbox(slide, title, x + .22, y + .12, w - .44, .30, 11, "on_dark",
            True, name="终端标题")
    textbox(slide, code, x + .22, y + .5, w - .44, h - .62, 11.5,
            "F3F8FF", False, font=MONO, valign="t", name="终端正文")


# ----------------------------------------------------------------------------
# 4 页示例：与 assets/report-template.html 同内容
# ----------------------------------------------------------------------------
def build_demo(out_path):
    prs = new_deck()
    nav = [("总览", 1), ("方法", 2), ("结论", 3)]

    # 1 — 封面
    s1 = add_slide(prs, name="封面", bg="navy")
    textbox(s1, "示例报告 · 模板", .65, .238, 4.0, .36, 11.8, "on_dark_mut", True,
            name="章节标签")
    textbox(s1, "01  /  04", 10.95, .21, 1.73, .30, 11.5, "on_dark_mut", True,
            "r", name="页码")
    textbox(s1, "服务配比分析｜怎样从日志判断 P/D 是否合适", .65, .95, 12.1, .95,
            35.5, "paper", True, name="标题")
    textbox(s1, "先看排队，再看缓存与交接，最后用数据核对配比。", .65, 2.0, 12.08, .5,
            19.5, "on_dark", False, name="副标题")
    cards = [
        (0.65, 3.98, "01  负载 · 先看哪里慢", "首字慢查 P 排队；\n出字慢查 D 生成。", 1),
        (4.88, 3.92, "02  方法 · 怎么算", "Waiting、TTFT、TPOT\n各自的统计口径。", 2),
        (9.04, 3.78, "03  结论 · 怎么调", "什么情况保持，\n什么情况加 P 或 D。", 3),
    ]
    cover_links = []
    for x, w, cap, body, target in cards:
        card = rect(s1, x, 3.0, w, 1.55, fill="soft_panel", line=None,
                    radius=.08, name="章节卡")
        capbox = textbox(s1, cap, x + .22, 3.17, w - .44, .36, 14.5, "mint",
                         True, name="章节标题")
        bodybox = textbox(s1, body, x + .22, 3.68, w - .44, .68, 13.5,
                          "on_dark", False, name="章节说明")
        cover_links.append((card, capbox, bodybox, target))
    footnote(s1, "模板示例 · 所有数字均为演示数据", color="on_dark_mut")

    # 2 — 总览
    s2 = add_slide(prs, name="总览", bg="paper")
    slide_header(s2, "示例报告 / 总览", "三台 P 都在排队，先别急着调配比",
                 "看排队趋势 → 比未命中输入量 → 看 D 是否有余量。", 2, 4)
    kpi_row(s2, [
        {"n": "17.5 笔", "t": "高峰时 P1 平均等待"},
        {"n": "15.3 笔", "t": "高峰时 P2 平均等待"},
        {"n": "≤2 笔", "t": "D 端等待峰值", "color": "teal"},
    ])
    textbox(s2, "各节点等待请求数", .65, 3.42, 6.0, .32, 15.0, "navy", True,
            name="图表标题")
    column_chart(s2, ["P1", "P2", "P3"],
                 [("高峰前", [2, 20, 1]), ("高峰时", [17, 15, 18])],
                 .65, 3.80, 6.0, 2.08, max_scale=24)
    textbox(s2, "读图", 6.95, 3.42, 5.73, .32, 15.0, "navy", True, name="读图标题")
    textbox(s2, "• 高峰时三台 P 都有等待，不是单台积压。\n"
                "• 高峰前 P2 已在排队，先查请求是否集中。\n"
                "• 下一步比较各台未命中的输入量，回答“为什么先不增 D”。",
            6.95, 3.86, 5.73, 1.5, 13.5, "ink", False, "l", "t",
            line_spacing=1.25, space_after=4, name="读图正文")
    callout(s2, "单台积压先查分流；多台持续排队，再看 D 的余量与出字速度。",
            label="判断", tone="teal")
    footnote(s2, "示例数据，仅用于演示模板。口径：Waiting 为每次采样时的等待笔数；来源：示例日志。")

    # 3 — 方法
    s3 = add_slide(prs, name="方法", bg="paper")
    slide_header(s3, "示例报告 / 方法", "三个指标，各自的统计口径",
                 "先对齐分母和统计窗口，再比较数值。", 3, 4)
    table(s3, [
        ["指标", "怎么读", "注意"],
        ["Waiting", "每次采样时正在等待的请求数", "瞬时值；同一请求会重复出现"],
        ["TTFT", "从发送到收到首个 Token 的时长", "要含排队时间，不能只看 P 端"],
        ["TPOT", "首字后每个输出 Token 的平均耗时", "排除失败和输出不足 2 的请求"],
    ], .65, 2.55, 6.7, 2.55, col_widths=[.85, 2.6, 2.35],
        font_size=13.0, header_size=13.0, row_heights=[.85, 1.0, 1.0, 1.0])
    dark_panel(s3, "统计命令示例", "awk -v day='12-18' -v lo='08:00' -v hi='08:30' '\n"
               "  $0 ~ day && /Waiting: *[0-9]+ reqs/ {\n"
               "    match($0, /Waiting: *[0-9]+/)\n"
               "    w = substr($0, RSTART+8, RLENGTH-8)+0\n"
               "    n++; s+=w; if (w>max) max=w }\n"
               "END { print n, s/n, max }' p.*.log",
               7.55, 2.55, 5.13, 2.55)
    textbox(s3, "口径：Waiting 是快照（采样时刻的等待笔数），不是请求级等待时长；"
                "比较时要用相同长度的时间窗，并区分高峰前 / 高峰期。",
            7.55, 5.32, 5.13, .62, 12.5, "muted", False, "l", "t", name="口径说明")
    callout(s3, "先同口径，再下结论：任何跨页比较都要写明统计窗口与过滤条件。",
            label="提醒", tone="blue")
    footnote(s3, "完整命令与边界条件放在演讲者备注。示例数字均为演示数据。")

    # 4 — 结论
    s4 = add_slide(prs, name="结论", bg="paper")
    slide_header(s4, "示例报告 / 结论", "当前 3∶1 保留：先查分流，再加 P",
                 "P 在排队而 D 有余量时，调整配比才成立。", 4, 4)
    table(s4, [
        ["判断", "KV 到齐后的队列", "出字速度", "下一步"],
        ["有余量", "短时排队，高峰后很快清空", "TPOT 与平时相近", "保持配比，继续观察"],
        ["接近上限", "排队反复出现，消退变慢", "TPOT 随并发升高", "用同类请求复测"],
        ["持续吃紧", "等待数连续增加，高峰后仍积压", "TPOT 持续高于平时", "评估增加 D 或调整配比"],
    ], .65, 2.55, 12.03, 2.6, col_widths=[1.3, 3.2, 2.5, 3.2],
        font_size=13.0, header_size=13.2, row_heights=[.8, .95, .95, .95])
    callout(s4, "P 持续排队、D 仍有余量 → 保持 3∶1，先排查分流与网关。",
            label="结论", tone="teal")
    footnote(s4, "示例数据，仅用于演示模板。来源：示例日志 12-18 高峰段。")

    for card, capbox, bodybox, target in cover_links:
        for shape in (card, capbox, bodybox):
            shape.click_action.target_slide = prs.slides[target]

    add_notes(s1, "封面。说明这份模板的用途：把同一组结论做成 HTML 汇报页和可编辑 PPT。"
                  "所有数字均为演示数据。点击三个章节卡可跳到对应页。")
    add_notes(s2, "总览页。KPI：高峰时 P1 平均等待 17.5 笔，P2 15.3 笔，D 端等待峰值不超过 2 笔。"
                  "柱图对比高峰前与高峰时的等待笔数：P1 2→17.5，P2 20→15.3，P3 1→18。"
                  "结论依据：三台 P 同时排队，说明不是单台分流问题；同时 D 端等待很少，说明 D 有余量。"
                  "边界：图中为采样均值，Waiting 是快照，不能当作单笔请求的等待时长。")
    add_notes(s3, "方法页。Waiting 为采样时刻的等待请求数，同一请求会出现在多次采样中，比较时用同一长度时间窗。"
                  "TTFT 从客户端发送到首个有效 Token，包含网络、网关与排队；TPOT = (最后一个 Token 时间 − 第一个 Token 时间) / (输出 Token 数 − 1)。"
                  "命令（同一批次日志）：\n"
                  "awk -v day='12-18' -v lo='08:00' -v hi='08:30' '\n"
                  "  $0 ~ day && /Waiting: *[0-9]+ reqs/ {\n"
                  "    match($0, /Waiting: *[0-9]+/)\n"
                  "    w = substr($0, RSTART+8, RLENGTH-8)+0\n"
                  "    n++; s+=w; if (w>max) max=w }\n"
                  "END { print n, s/n, max }' p.*.log")
    add_notes(s4, "结论页。判断表：有余量（保持）、接近上限（复测）、持续吃紧（评估增加 D/调配比）。"
                  "适用条件：请求长度、模型与并发与当前相近；若 P 排队消失而 D 开始持续积压，再重新评估配比。"
                  "局限：本页为演示数据；正式报告中把来源、时间窗与复算命令写在备注里。")

    wire_nav(prs, nav, active_map={1: "总览", 2: "方法", 3: "结论"})
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="生成 4 页示例 PPT")
    ap.add_argument("out", nargs="?", default="pptx_kit_demo.pptx")
    args = ap.parse_args()
    p = build_demo(args.out)
    print("saved", p)
