"""End-to-end Mode C checks against temporary native benchmark CSV files.

Requires Windows PowerShell 5.1, Excel, openpyxl and the perf-benchmark skill.
Test the installed public entry point to exercise both generation and validation.
"""

import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from openpyxl import load_workbook


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "build_single_perf_xlsx.py"
GREEN = "92D050"


def point(name="对话", concurrency=1, **updates):
    result = {
        "scenario_name": name, "input_length": 2048, "output_length": 2048, "max_concurrency": concurrency,
        "num_prompts": 5, "failed_requests": 0, "request_throughput": 0.25, "output_token_throughput": 120,
        "total_token_throughput": 260, "mean_ttft": 750, "p90_ttft": 900, "mean_tpot": 25, "p90_tpot": 30,
    }
    result.update(updates)
    return result


def fill_rgb(cell):
    if cell.fill.patternType != "solid" or cell.fill.fgColor.type != "rgb":
        return None
    return cell.fill.fgColor.rgb[-6:].upper()


def feature(name):
    return {"name": name, "basis": "runtime", "source": "synthetic archived service arguments"}


def manifest(*scenarios):
    return {
        "sheet": "单组实测", "model_name": "fixture-model", "model_parameters": "35B W4A8",
        "card_machine": "910B3 2卡", "hardware": {"cpu": "Kunpeng", "npu": "910B3 2×64G",
                                              "memory": "64GB×16", "storage": "NVMe", "network": "RoCE"},
        "software_text": "Engine 1.2\n测试执行命令\nvllm serve fixture-model --dtype auto",
        "parallelism_text": "TP2", "sources": ["core.csv"], "scenarios": list(scenarios),
    }


@unittest.skipUnless(sys.platform == "win32", "the public entry point requires Windows Excel COM")
class SingleReportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.csv = self.directory / "core.csv"
        self.spec = self.directory / "manifest.json"
        self.output = self.directory / "单组报告.xlsx"

    def write_csv(self, rows):
        with self.csv.open("w", encoding="utf-8-sig", newline="") as dst:
            writer = csv.DictWriter(dst, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    def run_cli(self, rows, spec=None, *, expected_ok):
        self.write_csv(rows)
        args = [sys.executable, "-B", "-X", "utf8", str(SCRIPT), "--csv", str(self.csv),
                "--output", str(self.output)]
        if spec is not None:
            self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8-sig")
            args += ["--presentation", str(self.spec)]
        result = subprocess.run(args, cwd=self.directory, capture_output=True, timeout=180,
                                text=True, encoding="utf-8", errors="replace")
        output = result.stdout + result.stderr
        if expected_ok:
            self.assertEqual(result.returncode, 0, output)
            self.assertTrue(self.output.is_file(), output)
            self.assertIn("SINGLE_REPORT_VALIDATION=PASS", output)
        else:
            self.assertNotEqual(result.returncode, 0, output)
        return output

    def open_report(self):
        with self.output.open("rb") as source:
            workbook = load_workbook(source, data_only=True)
        self.addCleanup(workbook.close)
        return workbook, workbook.worksheets[1]

    def test_one_csv_row_without_presentation_has_no_invented_metadata(self):
        self.run_cli([point(concurrency=4)], expected_ok=True)
        workbook, ws = self.open_report()
        self.assertEqual(workbook.sheetnames, ["说明", "实测"])
        self.assertEqual(ws.max_row, 2)
        self.assertEqual(ws.max_column, 21)
        self.assertEqual(ws["I1"].value, "实际加速特性")
        self.assertEqual(ws["U1"].value, "QPS")
        self.assertEqual([ws.cell(2, i).value for i in (4, 5, 6, 8, 9)], [None] * 5)
        expected = [4, 2048, 2048, .75, .9, 25, 30, 30, 120, 65, 260, .25]
        for col, number in enumerate(expected, 10):
            self.assertAlmostEqual(ws.cell(2, col).value, number)
            self.assertNotEqual(fill_rgb(ws.cell(2, col)), GREEN)

    def test_mixed_features_hardware_layout_and_sla(self):
        rows = [point(concurrency=8), point(concurrency=1), point(concurrency=4),
                point("合同分析", input_length=16384, output_length=4096, mean_ttft=9000),
                point("通用复杂任务", input_length=8192, output_length=1024, failed_requests=1)]
        mixed = [feature("SmartDecoding"), feature("SmartKVSparse"), feature("DSpark投机推理(5 tokens)")]
        spec = manifest(
            {"name": "对话", "display_name": "对话实测", "features": mixed, "sla_text": "TPOT≤50ms\nTTFT≤8秒",
             "tpot_limit_ms": 50, "ttft_limit_s": 8, "eligible_concurrency": [1, 4]},
            {"name": "通用复杂任务", "tpot_limit_ms": 50, "ttft_limit_s": 8, "eligible_concurrency": [],
             "sla_text": "TPOT≤50ms\nTTFT≤8秒"},
            {"name": "合同分析", "tpot_limit_ms": 50, "ttft_limit_s": 8, "eligible_concurrency": [1],
             "sla_text": "TPOT≤50ms\nTTFT≤8秒"})
        self.run_cli(rows, spec, expected_ok=True)
        workbook, ws = self.open_report()
        self.assertEqual(workbook.sheetnames, ["说明", "单组实测"])
        self.assertEqual(workbook.active.title, "单组实测")
        self.assertEqual((ws.max_row, ws.max_column), (6, 21))
        self.assertEqual(fill_rgb(ws["A1"]), "F2E1D9")
        self.assertEqual(ws["A2"].value, spec["model_name"])
        self.assertEqual(len(ws["D2"].value.splitlines()), 5)
        for value in spec["hardware"].values():
            self.assertIn(value, ws["D2"].value)
        self.assertEqual(ws["E2"].value, spec["software_text"])
        self.assertEqual(ws["F2"].value, "TP2")
        self.assertEqual(ws["G2"].value, "对话实测")
        self.assertEqual(ws["I2"].value, "SmartDecoding+SmartKVSparse\nDSpark投机推理(5 tokens)")
        self.assertIsNone(ws["I5"].value)
        self.assertIsNone(ws["I6"].value)
        self.assertIn("I2:I4", {str(a) for a in ws.merged_cells.ranges})
        readme = "\n".join(str(v) for row in workbook.worksheets[0].values for v in row if v is not None)
        self.assertIn("core.csv", readme)
        self.assertNotIn("vllm serve", readme)
        self.assertEqual([ws.cell(r, 10).value for r in range(2, 5)], [1, 4, 8])
        for row in range(2, 7):
            for col in range(10, 21):
                self.assertEqual(fill_rgb(ws.cell(row, col)) == GREEN, row == 3, f"row {row} column {col}")
            self.assertNotEqual(fill_rgb(ws.cell(row, 21)), GREEN)

    def test_one_point_preserves_long_multiline_launch_command(self):
        spec = manifest({"name": "对话"})
        arguments = [
            "vllm serve /models/fixture-model", "--served-model-name fixture-model",
            "--dtype bfloat16", "--tensor-parallel-size 2", "--max-model-len 131072",
            "--max-num-batched-tokens 8192", "--max-num-seqs 32", "--enable-prefix-caching",
            """--speculative-config '{"method":"mtp","num_speculative_tokens":3}'""",
            "--host 0.0.0.0 --port 8000",
        ]
        command = " \\\n  ".join(arguments)
        spec["software_text"] = "容器系统 Ubuntu 22.04\n推理引擎 vLLM\n启动命令\n" + command
        self.run_cli([point()], spec, expected_ok=True)
        workbook, ws = self.open_report()
        self.assertEqual(ws["E2"].value, spec["software_text"])
        self.assertTrue(ws["E2"].alignment.wrap_text)
        self.assertGreaterEqual(ws.row_dimensions[2].height or 0, 12 * len(spec["software_text"].splitlines()))
        readme = "\n".join(str(v) for row in workbook.worksheets[0].values for v in row if v is not None)
        self.assertNotIn("--speculative-config", readme)
        self.assertIsNone(ws["I2"].value)

    def test_rejects_invalid_input_without_publishing(self):
        cases = [
            ("duplicate scenario/concurrency", [point(), point()], None),
            ("unknown scenario", [point("未知场景")], None),
            ("invalid mean_ttft", [point(mean_ttft="nan")], None),
            ("unknown native scenario", [point()], manifest({"name": "未知场景"})),
            ("source must identify", [point()], manifest({"name": "对话", "features": [
                {"name": "SmartDecoding", "basis": "runtime", "source": ""}]})),
            ("ineligible", [point(failed_requests=1)],
             manifest({"name": "对话", "eligible_concurrency": [1], "tpot_limit_ms": 50, "ttft_limit_s": 8})),
            ("positive", [point()], manifest({"name": "对话", "sla_text": "TPOT≤0ms\nTTFT≤8秒",
                "tpot_limit_ms": 0, "ttft_limit_s": 8, "eligible_concurrency": [1]})),
            ("numeric sla threshold differ", [point()],
             manifest({"name": "对话", "sla_text": "TPOT≤60ms\nTTFT≤8秒",
                       "tpot_limit_ms": 40, "ttft_limit_s": 8, "eligible_concurrency": [1]})),
        ]
        for label, rows, spec in cases:
            with self.subTest(label=label):
                message = self.run_cli(rows, spec, expected_ok=False)
                self.assertIn(label, message.lower())
                self.assertFalse(self.output.exists())

    def test_existing_output_is_preserved(self):
        original = b"existing unrelated artifact"
        self.output.write_bytes(original)
        self.assertIn("exists", self.run_cli([point()], expected_ok=False))
        self.assertEqual(self.output.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
