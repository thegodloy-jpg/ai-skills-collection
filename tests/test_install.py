"""Exercise local installation in temporary directories only."""

import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[1]


class InstallTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads((REPO_ROOT / "catalog.json").read_text(encoding="utf-8-sig"))

    def run_cli(self, home, *args):
        return subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(REPO_ROOT / "install.py"), *args],
            env=dict(os.environ, CODEX_HOME=str(home)),
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )

    def run_installer(self, destination, *selection):
        return self.run_cli(destination.parent, *selection, "--dest", str(destination))

    def test_list_and_search_are_read_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            summary = self.run_cli(home, "--list")
            self.assertEqual(summary.returncode, 0, summary.stderr)
            for key, label in self.catalog["categories"].items():
                group = [e for e in self.catalog["skills"] if e["category"] == key]
                bundled = sum(e["distribution"] == "bundled" for e in group)
                line = next(line for line in summary.stdout.splitlines() if line.startswith(key + " "))
                self.assertIn(label, line)
                self.assertIn(f"可安装 {bundled}  仅索引 {len(group) - bundled}", line)
            detail = self.run_cli(home, "--list", "--category", "inference")
            self.assertEqual(detail.returncode, 0, detail.stderr)
            self.assertIn("[可安装] perf-e2e-compare", detail.stdout)
            self.assertNotIn("html-ppt-report", detail.stdout)
            result = self.run_cli(home, "--search", "PpTx")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("[可安装] pptx", result.stdout)
            filtered = self.run_cli(home, "--search", "PpTx", "--category", "inference")
            self.assertEqual(filtered.returncode, 0, filtered.stderr)
            self.assertIn("未找到", filtered.stdout)
            self.assertEqual(list(home.iterdir()), [])

    def test_redirected_output_uses_utf8_with_a_legacy_code_page(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = subprocess.run(
                [sys.executable, "-B", str(REPO_ROOT / "install.py"), "--list"],
                env=dict(os.environ, CODEX_HOME=temporary, PYTHONUTF8="0", PYTHONIOENCODING="cp1252"),
                capture_output=True, encoding="utf-8",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("可安装", result.stdout)

    def test_file_in_parent_path_blocks_preview_and_installation(self):
        with tempfile.TemporaryDirectory() as temporary:
            marker = Path(temporary) / "file"
            marker.write_text("keep", encoding="utf-8")
            for flags in (("--dry-run",), ()):
                with self.subTest(flags=flags):
                    result = self.run_installer(marker / "child" / "skills", "--skills", "grill-me", *flags)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("not a directory", result.stderr)
                    self.assertEqual(marker.read_text(encoding="utf-8"), "keep")

    def test_unwritable_ancestor_stops_preflight(self):
        # Mock the permission result so the check also runs as an administrator.
        module = runpy.run_path(str(REPO_ROOT / "install.py"))
        installer = module["_load_installer"]()
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "child" / "skills"
            with patch("os.access", return_value=False) as access:
                with self.assertRaisesRegex(installer.InstallError, "not writable"):
                    module["_preflight"]([], destination, installer)
                access.assert_called_once_with(Path(temporary).resolve(), os.W_OK | os.X_OK)
            self.assertFalse(destination.exists())

    def test_search_matches_tags_and_localized_category(self):
        entry = next(e for e in self.catalog["skills"] if any(
            t.casefold() not in " ".join((e["id"], e["name"], e["description"],
                                          e["category"], self.catalog["categories"][e["category"]])).casefold()
            for t in e["tags"]
        ))
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            for term in [*entry["tags"], self.catalog["categories"][entry["category"]]]:
                with self.subTest(term=term):
                    result = self.run_cli(home, "--search", term)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(entry["id"], result.stdout)
                    self.assertIn(entry["description"], result.stdout)
            self.assertEqual(list(home.iterdir()), [])

    def test_category_selection_skips_index_and_installs_dependencies_once(self):
        entries = {e["id"]: e for e in self.catalog["skills"]}
        categories = {"inference", "documents"}
        group = [e for e in entries.values() if e["category"] in categories]
        expected = {e["id"] for e in group if e["distribution"] == "bundled"}
        skipped = len(group) - len(expected)
        self.assertGreater(skipped, 0)
        pending = list(expected)
        while pending:
            dependencies = set(entries[pending.pop()]["dependencies"]) - expected
            pending.extend(dependencies)
            expected.update(dependencies)
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "custom"
            selection = ("--category", "inference", "documents", "inference")
            preview = self.run_installer(destination, *selection, "--dry-run")
            self.assertEqual(preview.returncode, 0, preview.stderr)
            self.assertIn(f"跳过 {skipped} 个仅索引", preview.stdout)
            self.assertIn(f"计划安装 {len(expected)} 个技能", preview.stdout)
            self.assertFalse(destination.exists())
            result = self.run_installer(destination, *selection)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual({p.name for p in destination.iterdir()}, {entries[k]["name"] for k in expected})

    def test_invalid_selections_do_not_write(self):
        cases = [
            (1, "--category", "inference", "missing"),
            (1, "--category", "templates"),
            (1, "--category", "inference", "collaboration"),
            (1, "--search", " "),
            (2, "--category", "inference", "--all"),
            (2, "--skills", "caveman", "--category", "general"),
            (2, "--list", "--dry-run"),
            (2, "--search", "browser", "--all"),
            (2, "--dry-run"),
        ]
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            for code, *args in cases:
                with self.subTest(args=args):
                    result = self.run_cli(home, *args)
                    self.assertEqual(result.returncode, code, result.stderr)
                    self.assertEqual(list(home.iterdir()), [])
            result = self.run_installer(home / "skills", "--list")
            self.assertEqual(result.returncode, 2)
            self.assertEqual(list(home.iterdir()), [])

    def test_dry_run_uses_preflight_and_never_copies(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "skills"
            preview = self.run_installer(destination, "--all", "--dry-run")
            self.assertEqual(preview.returncode, 0, preview.stderr)
            self.assertIn("html-ppt-report", preview.stdout)
            self.assertFalse(destination.exists())
            args = ("--skills", "grill-me", "--dry-run")
            preview = self.run_installer(destination, *args)
            self.assertEqual(preview.returncode, 0, preview.stderr)
            self.assertIn("grilling", preview.stdout)
            self.assertFalse(destination.exists())
            existing = destination / "grill-me"
            existing.mkdir(parents=True)
            conflict = self.run_installer(destination, *args)
            self.assertEqual(conflict.returncode, 1, conflict.stderr)
            self.assertIn("already exists", conflict.stderr)
            self.assertEqual(list(destination.iterdir()), [existing])

    def test_dependency_is_installed_once(self):
        for names in (("grill-me",), ("grill-me", "grilling")):
            with self.subTest(names=names), tempfile.TemporaryDirectory() as temporary:
                destination = Path(temporary) / "skills"
                result = self.run_installer(destination, "--skills", *names)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual({path.name for path in destination.iterdir()}, {"grill-me", "grilling"})
                self.assertTrue((destination / "grilling" / "SKILL.md").is_file())

    def test_existing_target_stops_batch_without_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "skills"
            existing = destination / "grill-me"
            existing.mkdir(parents=True)
            marker = existing / "keep.txt"
            marker.write_text("keep existing content", encoding="utf-8")
            result = self.run_installer(destination, "--skills", "grill-me")
            self.assertEqual(result.returncode, 1)
            self.assertIn("already exists", result.stderr)
            self.assertEqual(list(destination.iterdir()), [existing])
            self.assertEqual(list(existing.iterdir()), [marker])
            self.assertEqual(marker.read_text(encoding="utf-8"), "keep existing content")

    def test_official_install_entry_is_not_copied(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "skills"
            result = self.run_installer(destination, "--skills", "grill-me", "sites:sites")
            self.assertEqual(result.returncode, 1)
            self.assertIn("requires official installation", result.stderr)
            self.assertFalse(destination.exists())

    def test_all_installs_exactly_bundled_entries(self):
        expected = {entry["name"] for entry in self.catalog["skills"] if entry["distribution"] == "bundled"}
        self.assertEqual(expected, {p.name for p in (REPO_ROOT / "skills").iterdir() if p.is_dir()})
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "skills"
            result = self.run_installer(destination, "--all")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual({path.name for path in destination.iterdir()}, expected)
            self.assertTrue(all((destination / name / "SKILL.md").is_file() for name in expected))

    def test_review_installs_controller_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "skills"
            result = self.run_installer(destination, "--skills", "long-task-review")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual({p.name for p in destination.iterdir()},
                             {"long-task-review", "long-task-control"})
            self.assertTrue((destination / "long-task-control/scripts/taskctl.py").is_file())

    def test_product_template_cannot_be_installed_as_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "skills"
            result = self.run_installer(destination, "--skills", "html-ppt-report",
                                        "openai-templates:artifact-template-project-tracker")
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("requires official installation", result.stderr)
            self.assertFalse(destination.exists())

    def test_performance_skill_installs_required_siblings(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "skills"
            result = self.run_installer(destination, "--skills", "perf-e2e-compare")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                {path.name for path in destination.iterdir()},
                {"perf-e2e-compare", "perf-benchmark", "day0-workspace"},
            )
            self.assertTrue((destination / "perf-benchmark" / "scripts" / "build_perf_xlsx.ps1").is_file())

    def test_pptx_installs_pinned_apache_snapshot_with_its_tools(self):
        entry = next(e for e in self.catalog["skills"] if e["id"] == "pptx")
        self.assertEqual(entry["distribution"], "bundled")
        self.assertEqual(entry["source"]["ref"], "719bc4d770751e89b8937629f83a2f87bcdef070")
        self.assertEqual(entry["license"], "Apache-2.0")
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "skills"
            result = self.run_installer(destination, "--skills", "pptx")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual({path.name for path in destination.iterdir()}, {"pptx"})
            root = destination / "pptx"
            installed = {
                path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                for path in root.rglob("*") if path.is_file()
            }
            self.assertEqual(installed, entry["files_sha256"])
            self.assertEqual(installed["LICENSE.txt"],
                             "58d1e17ffe5109a7ae296caafcadfdbe6a7d176f0bc4ab01e12a689b0499d8bd")
            self.assertIn("scripts/slide_text.py", installed)
            self.assertIn("scripts/apply_theme.js", installed)
            self.assertIn("scripts/office/validate.py", installed)

    def test_restricted_documents_plugin_is_not_copied(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "skills"
            result = self.run_installer(destination, "--skills", "documents:documents")
            self.assertEqual(result.returncode, 1)
            self.assertIn("requires official installation", result.stderr)
            self.assertFalse(destination.exists())


if __name__ == "__main__":
    unittest.main()
