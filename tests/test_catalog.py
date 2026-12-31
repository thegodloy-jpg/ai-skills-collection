"""Check discovery metadata and repository links without installing anything."""

import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["README.md", "external/README.md", "docs/skills.md", "docs/setup.md", "docs/maintenance.md"]


class CatalogTests(unittest.TestCase):
    def test_generated_navigation_is_current(self):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/build_catalog.py"), "--check"],
            capture_output=True, encoding="utf-8", errors="replace",
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_entries_keep_one_location_and_installable_dependencies(self):
        catalog = json.loads((ROOT / "catalog.json").read_bytes())
        skills = catalog["skills"]
        bundled = {e["id"] for e in skills if e["distribution"] == "bundled"}
        self.assertEqual(len(skills), len({e["id"].casefold() for e in skills}))
        self.assertEqual(set(catalog["categories"]), {e["category"] for e in skills})
        for entry in skills:
            with self.subTest(skill=entry["id"]):
                self.assertTrue(set(entry["dependencies"]) <= bundled)
                if entry["id"] in bundled:
                    self.assertEqual(entry["path"], "skills/" + entry["name"])
                    self.assertTrue((ROOT / entry["path"] / "SKILL.md").is_file())
                else:
                    self.assertEqual(entry["distribution"], "official-install")
                    self.assertIsNone(entry["path"])

    def test_navigation_links(self):
        # These guides use inline links, simple Chinese headings and explicit ASCII anchors.
        for name in PAGES:
            page = ROOT / name
            text = page.read_text(encoding="utf-8")
            for link in re.findall(r"\]\(([^)]+)\)", text):
                if link.startswith(("https://", "http://")):
                    continue
                with self.subTest(page=name, link=link):
                    path, _, anchor = link.partition("#")
                    target = (page.parent / path).resolve() if path else page
                    self.assertTrue(target.is_relative_to(ROOT))
                    self.assertTrue(target.exists())
                    if anchor:
                        body = target.read_text(encoding="utf-8")
                        names = re.findall(r'<a name="([^"]+)"', body)
                        headings = re.findall(r"^#+ (.+)$", body, re.MULTILINE)
                        self.assertIn(anchor, names + headings)


if __name__ == "__main__":
    unittest.main()
