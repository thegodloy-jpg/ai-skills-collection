"""Feature names shown in column I of a performance workbook."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from perf_feature_names import render_features

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "perf_feature_names.py"


def runtime(name):
    return {"name": name, "basis": "runtime", "source": "fixture: archived run config"}


class FeatureNamesTests(unittest.TestCase):
    def test_missing_and_empty(self):
        self.assertEqual(render_features({}), "")
        self.assertEqual(render_features({"features": []}), "")

    def test_qwen4_user_label(self):
        item = {"name": "SmartDecoding", "basis": "user", "source": "本次用户指定 I 列显示 SmartDecoding"}
        self.assertEqual(render_features({"features": [item]}), "SmartDecoding")

    def test_glm_report_and_three_product_names(self):
        data = [runtime("SmartDecoding"), runtime("SmartKVSparse")]
        self.assertEqual(render_features({"features": data}), "SmartDecoding+SmartKVSparse")
        data.insert(1, runtime("SmartKVCache"))
        self.assertEqual(render_features({"features": data}), "SmartDecoding+SmartKVCache+SmartKVSparse")

    def test_deepseek_report_technology_names(self):
        labels = ["Engram INT8", "DSpark投机推理(5 tokens)", "MC2层次通信", "CPU绑定"]
        self.assertEqual(render_features({"features": list(map(runtime, labels))}), "\n".join(labels))

    def test_technical_labels_do_not_imply_product_mapping(self):
        for label in ("MTP3", "IndexCache8", "--enable-prefix-caching", "SmartNIC 卸载"):
            with self.subTest(label=label):
                self.assertEqual(render_features({"features": [runtime(label)]}), label)

    def test_mixed_labels_group_wings_at_first_occurrence(self):
        labels = ["MC2层次通信", "SmartKVSparse", "CPU绑定", "SmartDecoding"]
        text = render_features({"features": list(map(runtime, labels))})
        self.assertEqual(text, "MC2层次通信\nSmartKVSparse+SmartDecoding\nCPU绑定")

    def test_reject_alias_wrong_case_or_multiple_products_in_one_entry(self):
        for label in ("SmartSparse", "smartSpec", "Smart spec", "SmartKVcache", "Smart-KV Sparse",
                      "SmartDecording", "SmartDecoding+SmartKVSparse", "MTP/SmartDecoding"):
            with self.subTest(label=label), self.assertRaises(ValueError):
                render_features({"features": [runtime(label)]})

    def test_requires_traceable_basis_and_source(self):
        for bad in ({"name": "SmartKVCache", "basis": "runtime"},
                    {"name": "SmartKVCache", "basis": "runtime", "source": "  "},
                    {"name": "SmartKVCache", "basis": "template", "source": "sample.xlsx"},
                    {"name": "SmartKVCache", "basis": "user", "source": 123}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                render_features({"features": [bad]})

    def test_duplicate_with_conflicting_source_fails(self):
        both = [runtime("IndexCache8"), {"name": "indexcache8", "basis": "user", "source": "user comment"}]
        with self.assertRaisesRegex(ValueError, "duplicates"):
            render_features({"features": both})

    def test_reject_invalid_shapes_and_excel_unsafe_labels(self):
        for bad in (None, {}, "SmartDecoding", ["MTP3"], [runtime(None)], [runtime("")],
                    [runtime("A\nB")], [runtime("A\x01B")], [runtime("=1+2")],
                    [runtime("a" * 32768)]):
            with self.subTest(value_type=type(bad).__name__), self.assertRaises(ValueError):
                render_features({"features": bad})

    def test_cli_normalizes_only_structured_fields_and_preserves_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.json"
            output = Path(tmp) / "output.json"
            legacy = {"name": "历史场景", "feature_text": "MTP", "eligible_concurrency": [1, 4]}
            manifest = {"sheets": [{"sheet": "单组实测", "scenarios": [
                {"name": "qwen", "features": [runtime("SmartDecoding")]}, legacy,
                {"name": "明确留空", "features": []}, {"name": "本次只改硬件"}]}]}
            source.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8-sig")
            original = source.read_bytes()
            args = [sys.executable, "-X", "utf8", str(SCRIPT), "--presentation", str(source), "--output", str(output)]
            subprocess.run(args, check=True, capture_output=True)
            result = json.loads(output.read_text(encoding="utf-8-sig"))
            self.assertEqual(result["sheets"][0]["scenarios"], [
                {"name": "qwen", "feature_text": "SmartDecoding"}, legacy,
                {"name": "明确留空", "feature_text": ""}, {"name": "本次只改硬件"}])
            self.assertEqual(source.read_bytes(), original)
            before = output.read_bytes()
            self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
            self.assertEqual(output.read_bytes(), before)

    def test_cli_rejects_conflicting_fields_without_creating_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.json"
            output = Path(tmp) / "output.json"
            source.write_text(json.dumps({"sheets": [{"scenarios": [
                {"name": "ambiguous", "feature_text": "MTP", "features": [runtime("SmartDecoding")]}]}]}),
                encoding="utf-8")
            run = subprocess.run([sys.executable, str(SCRIPT), "--presentation", str(source), "--output", str(output)],
                                 capture_output=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn(b"supply either features or feature_text", run.stderr)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
