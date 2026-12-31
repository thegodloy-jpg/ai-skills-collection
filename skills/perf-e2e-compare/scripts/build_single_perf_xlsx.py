"""Build and publish the Mode C two-sheet report from one native benchmark CSV."""

import argparse
import csv
import gc
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from normalize_scattered_perf import CANONICAL_FIELDS, SCENARIO_ORDER, read_csv_rows


SCRIPTS = Path(__file__).resolve().parent
NATIVE_NAMES = {name: name for name in SCENARIO_ORDER}
NATIVE_NAMES.update({"中短对话": "对话", "复杂任务": "通用复杂任务"})


def native_points(path):
    rows, _ = read_csv_rows(path)
    if not rows:
        raise ValueError("empty CSV")
    header = rows[0]
    if len(header) != len(set(header)) or not set(CANONICAL_FIELDS) <= set(header):
        raise ValueError("expected unique native CSV headers including " + ", ".join(CANONICAL_FIELDS))
    points = {}
    for line, cells in enumerate(rows[1:], 2):
        if not any(value.strip() for value in cells):
            continue
        if len(cells) != len(header):
            raise ValueError(f"CSV row {line}: wrong field count")
        record = dict(zip(header, cells))
        scenario = NATIVE_NAMES.get(record["scenario_name"].strip())
        if scenario is None:
            raise ValueError(f"CSV row {line}: unknown scenario {record['scenario_name']!r}")
        values = {"scenario_name": scenario}
        fields = [f for f in CANONICAL_FIELDS if f != "scenario_name"]
        fields.extend(f for f in ("failed_requests", "num_prompts") if f in record)
        for field in fields:
            try:
                number = float(record[field])
            except ValueError:
                raise ValueError(f"CSV row {line}: invalid {field}") from None
            if not math.isfinite(number) or number < 0:
                raise ValueError(f"CSV row {line}: invalid {field}")
            if field in ("max_concurrency", "input_length", "output_length", "failed_requests", "num_prompts"):
                if not number.is_integer() or (field == "max_concurrency" and number == 0):
                    raise ValueError(f"CSV row {line}: invalid {field}")
                number = int(number)
            values[field] = number
        key = (scenario, values["max_concurrency"])
        if key in points:
            raise ValueError(f"CSV row {line}: duplicate scenario/concurrency {key}")
        points[key] = values
    if not points:
        raise ValueError("CSV contains no measurement points")
    return points


def prepare_manifest(config, points, source):
    from build_single_perf_report import (SCENE_KEYS, canonical_scenario, check_keys,
                                         optional_text, render_features, sla_for)

    if not isinstance(config, dict):
        raise ValueError("presentation must be an object")
    names = sorted({name for name, _ in points}, key=SCENARIO_ORDER.__getitem__)
    config.setdefault("sheet", "实测")
    config.setdefault("sources", [source])
    config.setdefault("scenarios", [{"name": name} for name in names])
    sheet = config["sheet"]
    if (not isinstance(sheet, str) or not sheet.strip() or len(sheet) > 31 or
            sheet == "说明" or any(c in sheet for c in r"\/?*[]:") or sheet.startswith("'") or sheet.endswith("'")):
        raise ValueError("invalid detail sheet name")
    if not isinstance(config["scenarios"], list):
        raise ValueError("scenarios must be a list")
    display = {}
    by_scenario = {name: {} for name in names}
    for (name, conc), point in points.items():
        by_scenario[name][conc] = (conc, point["mean_tpot"], point["mean_ttft"] / 1000)
    for item in config["scenarios"]:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            raise ValueError("each scenario needs a name")
        name = canonical_scenario(item["name"])
        if name not in names or name in display:
            raise ValueError(f"unrecognized or duplicate configured scenario {name!r}")
        check_keys(item, SCENE_KEYS, name)
        display[name] = optional_text(item, "display_name") or name
        render_features(item)
        sla_for(item, by_scenario[name])
        for conc in item.get("eligible_concurrency", []):
            point = points.get((name, conc))
            if not point or point.get("failed_requests", 0) or point.get("num_prompts") == 0:
                raise ValueError(f"ineligible or absent source point: {name} / {conc}")
    if set(display) != set(names) or len(set(display.values())) != len(names):
        raise ValueError("scenario coverage or display names are ambiguous")
    return display


def expected_metrics(p):
    conc = p["max_concurrency"]
    out = p["output_token_throughput"]
    total = p["total_token_throughput"]
    return (conc, p["input_length"], p["output_length"], p["mean_ttft"] / 1000,
            p["p90_ttft"] / 1000, p["mean_tpot"], p["p90_tpot"], out / conc,
            out, total / conc, total, p["request_throughput"])


def verify_in_excel(path, config, points, display):
    from win32com.client import DispatchEx
    from win32process import EnumProcesses, GetWindowThreadProcessId

    previous_processes = set(EnumProcesses())
    excel = DispatchEx("Excel.Application")
    book = detail = None
    owned = False
    try:
        _, pid = GetWindowThreadProcessId(excel.Hwnd)
        if not pid or pid in previous_processes:
            raise RuntimeError("unable to verify independent Excel instance")
        owned = True
        excel.Visible = False
        excel.DisplayAlerts = False
        excel.AutomationSecurity = 3
        book = excel.Workbooks.Open(str(path), UpdateLinks=0, ReadOnly=True)
        if book.Sheets.Count != 2 or book.Sheets(1).Name != "说明" or book.Sheets(2).Name != config["sheet"]:
            raise ValueError("Excel sheet names/order differ from presentation")
        detail = book.Worksheets(2)
        used = detail.UsedRange
        if (used.Row, used.Column, used.Rows.Count, used.Columns.Count) != (1, 1, 1 + len(points), 21):
            raise ValueError("unexpected detail sheet bounds in Excel")
        values = used.Value2
        del used
        if values[0][8] != "实际加速特性" or values[0][20] != "QPS":
            raise ValueError("unexpected I/U headers in Excel")
        reverse = {text: name for name, text in display.items()}
        seen = set()
        scenario = None
        for row in values[1:]:
            if row[6] is not None:
                scenario = reverse.get(row[6])
            key = (scenario, row[9])
            if key in seen or key not in points:
                raise ValueError(f"unexpected or duplicate Excel point {key}")
            seen.add(key)
            for col, (actual, expected) in enumerate(zip(row[9:21], expected_metrics(points[key])), 10):
                if (type(actual) not in (int, float) or
                        not math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12)):
                    raise ValueError(f"CSV/Excel mismatch at {key}, column {col}")
            if not math.isclose(row[19], row[18] * row[9], rel_tol=1e-12, abs_tol=1e-12):
                raise ValueError(f"E2E mismatch at {key}")
        if seen != set(points):
            raise ValueError("source points missing in Excel")
    finally:
        detail = None
        try:
            if book is not None:
                book.Close(False)
        finally:
            book = None
            if owned:
                excel.Quit()
            del excel
            gc.collect()


def build(args):
    if os.name != "nt":
        raise ValueError("Windows desktop Excel is required")
    output = args.output.resolve()
    if output.suffix.lower() != ".xlsx" or not output.parent.is_dir():
        raise ValueError("choose an .xlsx in an existing output directory")
    lock = output.with_name("~$" + output.name)
    if output.exists() or lock.exists():
        raise FileExistsError(f"output exists or is locked: {output}")
    if output in {args.csv.resolve(), args.presentation and args.presentation.resolve()}:
        raise ValueError("output conflicts with input")
    generator = SCRIPTS.parents[1] / "perf-benchmark/scripts/build_perf_xlsx.ps1"
    with tempfile.TemporaryDirectory(prefix=".single-perf-", dir=output.parent) as tmp:
        stage = Path(tmp)
        raw = stage / "source.csv"
        shutil.copyfile(args.csv, raw)
        points = native_points(raw)
        config = json.loads(args.presentation.read_text(encoding="utf-8-sig")) if args.presentation else {}
        display = prepare_manifest(config, points, args.csv.name)
        presentation = stage / "presentation.json"
        presentation.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
        native = stage / "native.csv"
        with native.open("w", newline="", encoding="utf-8-sig") as out:
            writer = csv.DictWriter(out, fieldnames=CANONICAL_FIELDS, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(points.values())
        base = stage / "base.xlsx"
        shell = shutil.which("pwsh.exe") or "powershell.exe"
        result = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                                 "-File", str(generator), "-OutputPath", str(base),
                                 "-BaseCsv", str(native), "-SheetBaselineName", config["sheet"]],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log = result.stdout.decode("utf-8", errors="replace")
        if result.returncode or not any(line.startswith("OK:") for line in log.splitlines()):
            raise RuntimeError(f"perf-benchmark generation failed: {log[-2000:]}")
        print("OK: perf-benchmark intermediate workbook")
        final = stage / "checked.xlsx"
        subprocess.run([sys.executable, "-X", "utf8", str(SCRIPTS / "build_single_perf_report.py"),
                        "--workbook", str(base), "--presentation", str(presentation),
                        "--output", str(final)], check=True)
        verify_in_excel(final, config, points, display)
        digest = hashlib.sha256(final.read_bytes()).hexdigest()
        if lock.exists():
            raise FileExistsError(f"output locked during validation: {output}")
        final.rename(output)  # Windows MoveFile refuses an existing destination.
    print(f"SCENARIOS={len(display)}\nPOINTS={len(points)}\nCSV_METRICS_CHECKED={len(points) * 12}")
    print(f"OUTPUT={output}\nOUTPUT_SHA256={digest}\nSINGLE_REPORT_VALIDATION=PASS")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", required=True, type=Path)
    parser.add_argument("--presentation", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    try:
        build(parser.parse_args())
    except Exception as error:
        sys.exit(f"Single report failed: {error}")
