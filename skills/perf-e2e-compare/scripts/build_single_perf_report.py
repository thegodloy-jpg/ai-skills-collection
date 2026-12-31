"""Format the fresh, two-sheet output of the native single-run benchmark generator."""

import argparse
import ipaddress
import json
import math
import os
from pathlib import Path, PureWindowsPath
import posixpath
import re
import sys
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from openpyxl import load_workbook
from openpyxl.cell.cell import MergedCell
from openpyxl.styles import Alignment, Font, PatternFill

from perf_feature_names import render_features


HEADERS = (
    "模型", "模型参数&\n量化", "机型+卡数&\n互联", "硬件环境", "软件环境&\n推理引擎",
    "并行策略", "场景", "SLA", "实际加速特性", "并发", "输入长度", "输出长度",
    "Mean TTFT (s)", "TTFT P90 (s)", "Mean TPOT (ms)", "TPOT P90", "单路输出吞吐 (tps)",
    "总输出吞吐 (tps)", "单路 E2E 吞吐 (tps)", "总 E2E 吞吐 (tps)", "QPS",
)
SCENARIO_NAMES = {
    "对话": ("中短对话", "对话(2K/2K) - 中短对话"),
    "通用复杂任务": ("复杂任务", "通用复杂任务(8K/1K) - 较长输入"),
    "合同分析": ("合同分析(16K/4K)  - 长输入，中等输出",),
    "Agent应用": ("AI Coding/Agent（64K/1K）- 长输入，90% Prefix Cache命中率",),
    "AI Coding": ("AI Coding/Agent (128K/1K)  - 超长输入，90% Prefix Cache命中率",),
    "特长下行文": (),
    "特长上下文": ("特长上下文（1M/1K）99% Prefix Cache命中率",),
}
WHITE = "FFFFFFFF"
HEADER = "FFF2E1D9"
GREEN = "FF92D050"
FILLS = {rgb: PatternFill("solid", fgColor=rgb) for rgb in (WHITE, HEADER, GREEN)}
HARDWARE_LABELS = {"cpu": "CPU: ", "npu": "NPU: ", "memory": "内存：",
                   "storage": "存储：", "network": "网络："}
SHEET_KEYS = {"sheet", "model_name", "model_parameters", "card_machine", "hardware",
              "software_text", "parallelism_text", "sources", "scenarios"}
SCENE_KEYS = {"name", "display_name", "sla_text", "tpot_limit_ms", "ttft_limit_s",
              "eligible_concurrency", "features"}


def canonical_scenario(name):
    for canonical, aliases in SCENARIO_NAMES.items():
        if name == canonical or name in aliases:
            return canonical
    raise ValueError(f"Unknown native scenario: {name!r}")


def check_keys(obj, allowed, label):
    if not isinstance(obj, dict) or set(obj) - allowed:
        raise ValueError(f"Unexpected fields or invalid object at {label}")


def check_text(value, label, *, multiline=False):
    if not isinstance(value, str) or not value.strip() or len(value) > 32767:
        raise ValueError(f"Expected nonempty Excel text at {label}")
    if not multiline and any(c in value for c in "\r\n"):
        raise ValueError(f"Expected a single line at {label}")
    # Accept shell variable references in commands, reject embedded credential values.
    sensitive_key = (r"(?:[\w-]*(?:password|passwd|api[_-]?key|access[_-]?key|secret[_-]?key|"
                     r"access[_-]?token|hf[_-]?token|auth[_-]?token)|token|secret)")
    secret = re.search(
        rf"""(?ix)(?:\b{sensitive_key}\b["']?\s*[:=]\s*|--{sensitive_key}\b[ \t]+)"""
        r"""["']?(?![\s"'$%<])[^\s"'\\,;]+""", value)
    if secret or re.search(r"-----BEGIN [^-]*PRIVATE KEY-----|://[^/@\s]+:[^/@\s]+@", value):
        raise ValueError(f"Credential-like text in {label}; supply a variable reference")
    return value


def optional_text(obj, key, *, multiline=False):
    if key not in obj or obj[key] in ("", None):
        return ""
    return check_text(obj[key], key, multiline=multiline)


def hardware_text(values):
    check_keys(values, set(HARDWARE_LABELS), "hardware")
    if not values:
        return ""
    lines = []
    for key, label in HARDWARE_LABELS.items():
        value = optional_text(values, key)
        dated = re.search(r"(?<!\d)(?:19|20)\d{2}(?:[-/.年]\d{1,2}[-/.月]\d{1,2}|\d{4})(?!\d)|(?<!\d)\d{1,2}:\d{2}(?::\d{2})?(?!\d)", value)
        addresses = re.findall(r"(?<![\da-f:.])[\da-f:.]*[.:][\da-f:.]+(?![\da-f:.])", value, re.I)
        for candidate in addresses:
            try:
                ipaddress.ip_address(candidate)
            except ValueError:
                continue
            raise ValueError(f"IP address in hardware.{key}")
        if dated:
            raise ValueError(f"Date or time in hardware.{key}")
        lines.append(label + value)
    return "\n".join(lines)


def set_text(cell, value):
    cell.value = value or None
    if value:
        cell.data_type = "s"  # A command or a label that begins with '=' is literal.


def valid_number(value):
    return type(value) in (float, int) and math.isfinite(value)


def validate_display_limits(text, tpot, ttft):
    # Historic reports may show a range. Its upper bound is the only threshold
    # checked here; highlighting always uses the explicit numeric manifest.
    number = r"(\d+(?:\.\d+)?)"
    for metric, limit in (("TPOT", tpot), ("TTFT", ttft)):
        match = re.search(
            rf"\b{metric}\s*(?:<=|≤|≈|~|=)\s*{number}\s*(?:[~～–—-]\s*{number}\s*)?"
            r"(毫秒|ms|秒|s)\b", text, re.I)
        if match:
            high = float(match.group(2) or match.group(1))
            milliseconds = match.group(3).lower() in ("毫秒", "ms")
            if milliseconds and metric == "TTFT":
                high /= 1000
            elif not milliseconds and metric == "TPOT":
                high *= 1000
            if not math.isclose(limit, high, rel_tol=1e-12, abs_tol=1e-12):
                raise ValueError(f"{metric} display text and numeric SLA threshold differ")


def sla_for(scene, points):
    keys = {"tpot_limit_ms", "ttft_limit_s", "eligible_concurrency"}
    supplied = keys.intersection(scene)
    text = optional_text(scene, "sla_text", multiline=True)
    if not supplied:
        return text, None
    if supplied != keys:
        raise ValueError(f"Incomplete SLA eligibility or thresholds for {scene['name']}")
    tpot, ttft = scene["tpot_limit_ms"], scene["ttft_limit_s"]
    if not all(valid_number(n) and n > 0 for n in (tpot, ttft)):
        raise ValueError("SLA thresholds must be finite positive numbers")
    validate_display_limits(text, tpot, ttft)
    eligible = scene["eligible_concurrency"]
    if not isinstance(eligible, list) or any(type(n) is not int or n < 1 for n in eligible):
        raise ValueError("eligible_concurrency must be an array of positive integers")
    if len(set(eligible)) != len(eligible) or not set(eligible).issubset(points):
        raise ValueError(f"Unknown or repeated eligible concurrency for {scene['name']}")
    best = None
    for n in sorted(eligible):
        row, measured_tpot, measured_ttft = points[n]
        if not all(valid_number(v) and v >= 0 for v in (measured_tpot, measured_ttft)):
            raise ValueError(f"Missing measured latency for {scene['name']} concurrency {n}")
        if measured_tpot <= tpot and measured_ttft <= ttft:
            best = row
    if not text:
        text = f"TPOT≤{tpot:g}ms\nTTFT≤{ttft:g}秒"
    return text, best


def readme_lines(sheet_name, sources):
    if not isinstance(sources, list) or not sources:
        raise ValueError("Provide at least one source filename in sources")
    names = [PureWindowsPath(check_text(s, "sources")).name for s in sources]
    if any(not s for s in names):
        raise ValueError("Empty source filename")
    source_line = check_text("数据来源：" + "、".join(names), "sources")
    return {
        1: "性能 Benchmark 汇总报告", 3: source_line, 5: "工作表：",
        6: f"  - {sheet_name}：单组实测数据", 8: "数据列说明：",
        9: "  J 并发 | K 输入长度 (token) | L 输出长度 (token) | M TTFT 均值 (s) | N TTFT P90 (s)",
        10: "  O TPOT 均值 (ms) | P TPOT P90 (ms) | Q 单路输出吞吐 (tps) | R 总输出吞吐 (tps)",
        11: "  S 单路 E2E 吞吐 (tps) | T 总 E2E 吞吐 (tps) | U 请求吞吐 (QPS)",
        13: "SLA 高亮：浅绿标出具备判定资格且同时满足 TTFT、TPOT 上限的最高并发。无达标点时留白。",
    }


def blocks_for(ws):
    if ws.max_column not in (21, 22) or ws.max_row < 2:
        raise ValueError("Expected a generated single-run detail table")
    for col, name in enumerate(HEADERS, 1):
        if col == 9:
            if ws.cell(1, col).value not in ("开源加速特性", "实际加速特性"):
                raise ValueError("Unexpected column I in single-run input")
        elif ws.cell(1, col).value != name:
            raise ValueError(f"Unexpected generated header in column {col}")
    if ws.max_column == 22:
        if ws["V1"].value != "备注" or any(cell.value is not None for cell in ws["V"][1:]):
            raise ValueError("Column V contains data; expected a fresh single-run staging file")
    end = max((r for r in range(2, ws.max_row + 1) if ws.cell(r, 10).value is not None), default=1)
    if end < 2 or any(c.value is not None for row in ws.iter_rows(min_row=end + 1, max_row=ws.max_row) for c in row):
        raise ValueError("Missing benchmark data or unexpected trailing data")
    if end < ws.max_row:
        ws.delete_rows(end + 1, ws.max_row - end)
    starts = [(canonical_scenario(ws.cell(r, 7).value), r) for r in range(2, end + 1)
              if ws.cell(r, 7).value is not None]
    if not starts or starts[0][1] != 2 or len({k for k, _ in starts}) != len(starts):
        raise ValueError("Invalid or duplicated generated scenario block")
    blocks = {}
    for i, (name, start) in enumerate(starts):
        blocks[name] = (start, starts[i + 1][1] - 1 if i + 1 < len(starts) else end)
    return blocks, end


def expected_merges(blocks, end):
    merges = set()
    if end > 2:
        merges.update(f"{col}2:{col}{end}" for col in "ABCDEF")
    for start, stop in blocks.values():
        if start < stop:
            merges.update(f"{col}{start}:{col}{stop}" for col in "GHI")
    return merges


def merged_ranges(ws):
    return {str(area) for area in ws.merged_cells.ranges
            if area.min_col != area.max_col or area.min_row != area.max_row}


def fit_software(ws, end, value):
    if not value:
        return
    # Merged Excel cells do not autofit. Count wide CJK characters as two units.
    widths = [sum(2 if unicodedata.east_asian_width(c) in ("F", "W") else 1
                  for c in line) for line in value.splitlines()]
    available = sum(ws.row_dimensions[r].height or 15.75 for r in range(2, end + 1))
    dim = ws.column_dimensions["E"]
    # Widen for wrapping, increase height for deliberate line breaks. Even a
    # 255-character column cannot collapse explicit newlines in a short run.
    target_height = max(available, 16 * len(widths))
    for width in (dim.width or 20.625, 40, 60, 80, 110, 150, 200, 255):
        required = 16 * sum(max(1, math.ceil(n / max(1, width - 2))) for n in widths)
        if required <= target_height:
            break
    dim.width = width
    ws["E2"].alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
    if required > available:
        extra = (required - available) / (end - 1)
        for r in range(2, end + 1):
            row = ws.row_dimensions[r]
            row.height = min(409, math.ceil((row.height or 15.75) + extra))


def layout(workbook, cached, spec):
    check_keys(spec, SHEET_KEYS, "presentation")
    sheet = check_text(spec.get("sheet"), "sheet")
    if workbook.sheetnames != ["说明", sheet] or len(workbook.worksheets) != 2:
        raise ValueError("Expected exactly 说明 and the named, generated detail sheet")
    ws = workbook[sheet]
    blocks, end = blocks_for(ws)
    merges = expected_merges(blocks, end)
    if merged_ranges(ws) != merges:
        raise ValueError("Source column merges do not match the generated single-run layout")
    scenes = {}
    if not isinstance(spec.get("scenarios"), list):
        raise ValueError("Missing scenarios array")
    for scene in spec["scenarios"]:
        check_keys(scene, SCENE_KEYS, "scenarios")
        name = canonical_scenario(check_text(scene.get("name"), "scenario name"))
        if name in scenes:
            raise ValueError(f"Duplicate scenario: {name}")
        scenes[name] = scene
    if scenes.keys() != blocks.keys():
        raise ValueError("Scenario manifest and generated detail blocks differ")

    info = [optional_text(spec, "model_name"), optional_text(spec, "model_parameters", multiline=True),
            optional_text(spec, "card_machine", multiline=True), hardware_text(spec.get("hardware", {})),
            optional_text(spec, "software_text", multiline=True), optional_text(spec, "parallelism_text", multiline=True)]
    values = {}
    for col, value in enumerate(info, 1):
        values[ws.cell(2, col).coordinate] = value
    green_rows = set()
    display_names = set()
    for name, (start, stop) in blocks.items():
        scene = scenes[name]
        points = {}
        for row in range(start, stop + 1):
            measurements = cached[row - 2]
            if not all(valid_number(value) for value in measurements):
                raise ValueError(f"Expected twelve finite numeric benchmark values at row {row}")
            n, _, _, ttft, _, tpot = measurements[:6]
            if not valid_number(n) or not float(n).is_integer() or n < 1 or n in points:
                raise ValueError(f"Invalid or duplicate measured concurrency at row {row}")
            points[int(n)] = (row, tpot, ttft)
        label = optional_text(scene, "display_name") or name
        if label in display_names:
            raise ValueError(f"Duplicate scenario display name: {label}")
        display_names.add(label)
        sla, green = sla_for(scene, points)
        if green is not None:
            green_rows.add(green)
        values[f"G{start}"] = label
        values[f"H{start}"] = sla
        feature = render_features(scene)
        values[f"I{start}"] = check_text(feature, "features", multiline=True) if feature else ""
        if start == stop:
            ws.row_dimensions[start].height = max(60, ws.row_dimensions[start].height or 0)
    for coordinate, value in values.items():
        set_text(ws[coordinate], value)
    fit_software(ws, end, info[4])
    ws["I1"] = HEADERS[8]
    if ws.max_column == 22:
        ws.delete_cols(22)
    for name, dim in list(ws.column_dimensions.items()):
        if (dim.min or 1) > 21:
            del ws.column_dimensions[name]
        elif dim.max and dim.max > 21:
            dim.max = 21
    for row in ws.iter_rows(min_row=1, max_row=end, max_col=21):
        for cell in row:
            if isinstance(cell, MergedCell):
                continue
            color = HEADER if cell.row == 1 else WHITE
            if cell.row in green_rows and 10 <= cell.column <= 20:
                color = GREEN
            cell.fill = FILLS[color]
    workbook.remove(workbook["说明"])
    intro = workbook.create_sheet("说明", 0)
    lines = readme_lines(sheet, spec.get("sources"))
    for row, line in lines.items():
        c = intro.cell(row, 1)
        set_text(c, line)
        c.font = Font(name="微软雅黑", size=16 if row == 1 else 11, bold=(row == 1))
        c.alignment = Alignment(vertical="center", wrap_text=True)
        intro.row_dimensions[row].height = 27 if row == 1 else 30
    intro.column_dimensions["A"].width = 118
    workbook.active = 1
    ws.sheet_view.tabSelected = True
    ws.sheet_view.zoomScale = 70
    return sheet, end, merges, values, green_rows, lines


MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
TAG = "{" + MAIN + "}"


def detail_xml(archive, sheet):
    sheets = ET.fromstring(archive.read("xl/workbook.xml")).find(TAG + "sheets")
    rid = next(entry.get("{" + REL + "}id") for entry in sheets if entry.get("name") == sheet)
    rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    target = next(rel.get("Target") for rel in rels if rel.get("Id") == rid)
    return target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl", target))


def numeric_cells(xml):
    return {cell.attrib["r"]: cell for cell in ET.fromstring(xml).iter(TAG + "c")
            if re.fullmatch(r"[J-U](?:[2-9]|[1-9]\d+)", cell.get("r", ""))}


def preserve_numeric_xml(source, staging, destination, sheet, end):
    # openpyxl rounds some doubles to 16 digits and clears cached formula results.
    # The certified measurements retain their original numeric lexemes and caches.
    ET.register_namespace("", MAIN)
    ET.register_namespace("r", REL)
    with ZipFile(source) as original, ZipFile(staging) as edited, ZipFile(destination, "w") as final:
        cells = numeric_cells(original.read(detail_xml(original, sheet)))
        part = detail_xml(edited, sheet)
        xml = ET.fromstring(edited.read(part))
        count = 0
        for cell in xml.iter(TAG + "c"):
            address = cell.get("r")
            if address not in cells:
                continue
            src = cells[address]
            if src.get("t", "n") != "n" or src.find(TAG + "v") is None:
                raise ValueError(f"Missing numeric value or formula cache at {address}")
            cell.set("t", "n")
            cell[:] = list(src)
            count += 1
        if count != (end - 1) * 12:
            raise ValueError("Missing generated numeric cells in J:U")
        for entry in edited.infolist():
            payload = ET.tostring(xml, encoding="utf-8") if entry.filename == part else edited.read(entry)
            final.writestr(entry, payload)


def verify(path, original, expected, cached):
    sheet, end, merges, values, green_rows, lines = expected
    with ZipFile(original) as src, ZipFile(path) as dst:
        original_cells = numeric_cells(src.read(detail_xml(src, sheet)))
        output_cells = numeric_cells(dst.read(detail_xml(dst, sheet)))
        for r in range(2, end + 1):
            for c in "JKLMNOPQRSTU":
                addr = c + str(r)
                for tag in ("v", "f"):
                    original_node = original_cells[addr].find(TAG + tag)
                    output_node = output_cells[addr].find(TAG + tag)
                    if ((original_node is None) != (output_node is None) or
                        (original_node is not None and (original_node.text, original_node.attrib) !=
                         (output_node.text, output_node.attrib))):
                        raise ValueError(f"Numeric or formula XML changed at {addr}")
    with path.open("rb") as stream:
        check = load_workbook(stream, data_only=True)
    try:
        ws = check[sheet]
        intro = check["说明"]
        if (check.sheetnames != ["说明", sheet] or check.active != ws or ws.max_column != 21
                or ws.max_row != end or merged_ranges(ws) != merges
                or tuple(c.value for c in ws[1]) != HEADERS):
            raise ValueError("Single-run workbook layout did not round-trip")
        if intro.max_column != 1 or intro.max_row != 13 or {
            c[0].row: c[0].value for c in intro if c[0].value is not None} != lines:
            raise ValueError("Intro sheet did not round-trip")
        for addr, value in values.items():
            if ws[addr].value != (value or None):
                raise ValueError(f"Presentation metadata changed at {addr}")
        for r in range(1, end + 1):
            for col in range(1, 22):
                cell = ws.cell(r, col)
                if isinstance(cell, MergedCell):
                    continue
                color = HEADER if r == 1 else WHITE
                if r in green_rows and 10 <= col <= 20:
                    color = GREEN
                if cell.fill.patternType != "solid" or cell.fill.fgColor.value != color:
                    raise ValueError(f"Color differs at {cell.coordinate}")
            if r > 1 and tuple(c.value for c in ws[r][9:21]) != cached[r - 2]:
                raise ValueError(f"Cached numeric data changed at row {r}")
    finally:
        check.close()


def build(source, presentation, output):
    if source.resolve() == output.resolve() or output.exists() or output.suffix.lower() != ".xlsx":
        raise ValueError("Expected a new .xlsx output path")
    if not output.parent.is_dir():
        raise ValueError("Output directory does not exist")
    spec = json.loads(presentation.read_text(encoding="utf-8-sig"))
    check_keys(spec, SHEET_KEYS, "presentation")
    sheet = check_text(spec.get("sheet"), "sheet")
    data = load_workbook(source, data_only=True, read_only=True)
    try:
        cached = list(data[sheet].iter_rows(min_row=2, min_col=10, max_col=21, values_only=True))
    finally:
        data.close()
    with source.open("rb") as stream:
        wb = load_workbook(stream)
    try:
        with tempfile.TemporaryDirectory(dir=output.parent) as folder:
            staged = Path(folder, "layout.xlsx")
            ready = Path(folder, "verified.xlsx")
            expected = layout(wb, cached, spec)
            wb.save(staged)
            preserve_numeric_xml(source, staged, ready, sheet, expected[1])
            verify(ready, source, expected, cached)
            # Atomic creation of a new path; never replace a file created by another process.
            if os.name == "nt":
                ready.rename(output)
            else:
                os.link(ready, output)
    finally:
        wb.close()
    return expected[1] - 1


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("workbook", "presentation", "output"):
        cli.add_argument("--" + name, type=Path, required=True)
    args = cli.parse_args()
    rows = build(args.workbook, args.presentation, args.output)
    print(f"ROWS={rows}\nSINGLE_LAYOUT_VALIDATION=PASS")


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, TypeError, ValueError) as exc:
        sys.exit(f"Single report: {exc}")
