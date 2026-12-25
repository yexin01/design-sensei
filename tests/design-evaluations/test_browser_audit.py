"""The browser audit snippet, run for real in headless Chromium.

Skipped when node, the playwright package or a browser is not available.
"""

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from tests.helpers import ROOT

HERE = Path(__file__).resolve().parent
AUDIT = ROOT / "skills" / "design-sensei" / "scripts" / "browser-audit.js"
PAGES = ("browser-audit", "bad-site", "good-site", "well-designed")
UNAVAILABLE = 77


class BrowserAuditTests(unittest.TestCase):
    reports = {}  # type: dict

    @classmethod
    def setUpClass(cls):
        node = shutil.which("node")
        if node is None:
            raise unittest.SkipTest("node is not installed")
        command = [node, str(HERE / "browser_audit.test.js"), str(AUDIT)] + [str(HERE / "fixtures" / p / "index.html") for p in PAGES]
        result = subprocess.run(command, capture_output=True, text=True, timeout=180)
        if result.returncode == UNAVAILABLE:
            raise unittest.SkipTest("playwright or its browser is not available")
        if result.returncode:
            raise AssertionError(result.stderr)
        cls.reports = json.loads(result.stdout)

    def report(self, page, motion="no-preference"):
        return self.reports["%s:%s" % (page, motion)]

    def selectors(self, items):
        return " ".join(re.sub(r":nth-of-type\(\d+\)", "", i["selector"]) for i in items)

    def test_page_is_left_as_it_was(self):
        for name, report in self.reports.items():
            self.assertTrue(report["pageUnchanged"], name)

    def test_overflow_names_the_offender_and_not_the_scroll_container(self):
        overflow = self.report("browser-audit")["overflow"]
        self.assertTrue(overflow["overflows"])
        self.assertEqual(self.selectors(overflow["offenders"]), "div.wide")

    def test_contrast_resolves_colours_and_admits_what_it_cannot(self):
        contrast = self.report("browser-audit")["contrast"]
        self.assertEqual(self.selectors(contrast["failures"]), "p.faint")
        self.assertEqual(contrast["failures"][0]["ratio"], 1.91)
        self.assertGreaterEqual(contrast["unverified"], 1)

    def test_tap_targets_apply_the_inline_and_spacing_exceptions(self):
        targets = self.report("browser-audit")["tapTargets"]
        found = self.selectors(targets["undersized"])
        self.assertEqual(targets["total"], 2, found)  # the two crowded dots
        self.assertNotIn("lonely", found)
        self.assertNotIn("a", [u["selector"] for u in targets["undersized"]])
        self.assertGreaterEqual(targets["spacingExempt"], 1)

    def test_images_names_and_headings(self):
        report = self.report("browser-audit")
        self.assertEqual(len(report["images"]["missingAlt"]), 1)
        self.assertEqual(len(report["images"]["noReservedSpace"]), 1)
        self.assertEqual(len(report["names"]["controlsWithoutLabel"]), 1)
        self.assertEqual(len(report["names"]["emptyButtonsOrLinks"]), 1)
        self.assertIn("no h1", report["headings"]["issues"])
        self.assertTrue(any("followed by h4" in i for i in report["headings"]["issues"]))

    def test_missing_focus_style_is_found_and_the_default_ring_is_not_flagged(self):
        found = self.selectors(self.report("browser-audit")["focus"]["noVisibleStyle"])
        self.assertIn("no-ring", found)
        self.assertNotIn("with-ring", found)

    def test_motion_under_reduced_motion_emulation(self):
        moving = self.selectors(self.report("browser-audit")["motion"]["moving"])
        self.assertIn("spin", moving)
        self.assertNotIn("pulse", moving)
        reduced = self.report("browser-audit", "reduce")["motion"]
        self.assertTrue(reduced["reducedMotion"])
        self.assertEqual(reduced["moving"], [])

    def test_fixed_layer_covering_the_screen_is_reported(self):
        covering = self.selectors(self.report("browser-audit")["fixed"]["covering"])
        self.assertEqual(covering, "div.bar")  # not the decorative backdrop behind the content

    def test_bad_site(self):
        summary = self.report("bad-site")["summary"]
        self.assertEqual(summary["imagesMissingAlt"], 1)
        self.assertGreaterEqual(summary["imagesWithoutReservedSpace"], 1)
        self.assertGreaterEqual(summary["headingIssues"], 1)

    def test_good_sites_have_nothing_to_report(self):
        for page in ("good-site", "well-designed"):
            summary = self.report(page)["summary"]
            self.assertEqual({k: v for k, v in summary.items() if v}, {}, "%s: %s" % (page, json.dumps(self.report(page))[:3000]))


if __name__ == "__main__":
    unittest.main()
