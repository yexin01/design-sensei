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
PAGES = ("browser-audit", "bad-site", "good-site", "well-designed", "audit-cases", "app-shell", "many-elements", "huge-page")
PAGES += ("audit-forms", "audit-broken", "audit-dark", "audit-rtl", "audit-findings", "audit-focus", "audit-csp", "audit-busy")
PAGES += ("audit-dialogs", "audit-modal", "audit-forced", "audit-scripts", "audit-quick", "audit-hurried")
CHANGE_BY_THEMSELVES = ("audit-busy", "audit-dialogs", "audit-modal", "audit-hurried")
OTHER_PAGES = (("svg-page", "index.svg"),)
UNAVAILABLE = 77


class BrowserAuditTests(unittest.TestCase):
    reports = {}  # type: dict

    @classmethod
    def setUpClass(cls):
        node = shutil.which("node")
        if node is None:
            raise unittest.SkipTest("node is not installed")
        command = [node, str(HERE / "browser_audit.test.js"), str(AUDIT)] + [str(HERE / "fixtures" / p / "index.html") for p in PAGES]
        command += [str(HERE / "fixtures" / folder / name) for folder, name in OTHER_PAGES]
        result = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace", timeout=180)
        if result.returncode == UNAVAILABLE:
            raise unittest.SkipTest("playwright or its browser is not available: " + " ".join(result.stderr.split())[:300])
        if result.returncode:
            raise AssertionError(result.stderr)
        cls.reports = json.loads(result.stdout)

    def report(self, page, motion="no-preference"):
        return self.reports["%s:%s" % (page, motion)]

    def selectors(self, items):
        return " ".join(re.sub(r":nth-of-type\(\d+\)", "", i["selector"]) for i in items)

    def test_page_is_left_as_it_was(self):
        for name, report in self.reports.items():
            if name.split(":")[0] not in CHANGE_BY_THEMSELVES:
                self.assertTrue(report["pageUnchanged"], name)
            self.assertEqual(report["sheetsLeft"], 0, name)

    def ids(self, items):
        return sorted(i["selector"].rsplit(" ", 1)[-1].split("#")[-1] for i in items)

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

    def low_contrast(self):
        contrast = self.report("audit-cases")["contrast"]
        return {f["selector"].rsplit(" ", 1)[-1].split("#")[-1]: f["ratio"] for f in contrast["failures"]}

    def test_text_over_something_else_is_unverified_not_failed(self):
        found = self.low_contrast()
        for name in ("over-sibling", "over-child", "outside-parent", "over-far-image"):
            self.assertNotIn(name, found)
        self.assertGreaterEqual(self.report("audit-cases")["contrast"]["unverified"], 4)

    def test_a_card_over_a_picture_is_still_measured(self):
        self.assertIn("on-card", self.low_contrast())

    def test_svg_text_is_judged_by_its_fill(self):
        found = self.low_contrast()
        self.assertNotIn("svg-dark", found)
        self.assertIn("svg-pale", found)

    def test_group_opacity_fades_the_background_as_well(self):
        self.assertAlmostEqual(self.low_contrast()["group-faded"], 3.97, delta=0.1)

    def test_shadow_roots_and_contents_wrappers_are_read_and_hidden_text_is_not(self):
        found = self.low_contrast()
        self.assertIn("in-shadow", found)
        self.assertIn("in-contents", found)
        self.assertEqual(found["in-contents"], 1.35)  # against white: a contents box paints no background
        self.assertNotIn("closed", found)
        self.assertNotIn("skipped-content", found)
        self.assertNotIn("collapsed", found)

    def test_frames_are_counted_as_not_inspected(self):
        report = self.report("audit-cases")
        self.assertEqual(report["notInspected"], {"frames": 1, "elements": 0})

    def test_overflow_respects_containing_blocks(self):
        overflow = self.report("audit-cases")["overflow"]
        self.assertTrue(overflow["overflows"])
        self.assertIn("div.escapes", self.selectors(overflow["offenders"]))
        self.assertNotIn("held", self.selectors(overflow["offenders"]))

    def test_a_button_named_through_a_slot_is_not_empty(self):
        self.assertEqual(self.report("audit-cases")["names"]["emptyButtonsOrLinks"], [])

    def test_an_svg_document_is_audited(self):
        self.assertEqual(self.report("svg-page")["contrast"]["total"], 0)

    def test_an_empty_body_that_hides_overflow_does_not_hide_the_app_inside_it(self):
        report = self.report("app-shell")
        found = {f["selector"].rsplit(" ", 1)[-1].split("#")[-1] for f in report["contrast"]["failures"]}
        self.assertEqual(found, {"shell", "escapes"})  # not what a containing block really clips
        self.assertEqual(len(report["names"]["controlsWithoutLabel"]), 1)
        self.assertGreaterEqual(report["tapTargets"]["checked"], 1)

    def test_elements_after_the_first_thousands_are_still_audited(self):
        report = self.report("many-elements")
        self.assertIn("late", self.selectors(report["contrast"]["failures"]))
        self.assertEqual(len(report["names"]["controlsWithoutLabel"]), 1)
        self.assertEqual(report["notInspected"]["elements"], 0)

    def test_what_a_limit_leaves_out_is_counted(self):
        report = self.report("huge-page")
        contrast = report["contrast"]
        self.assertEqual(contrast["checked"], 3000)
        self.assertGreaterEqual(contrast["unverified"], 100)
        self.assertGreater(report["notInspected"]["elements"], 3000)
        self.assertEqual(report["summary"]["notInspected"], report["notInspected"]["elements"])

    def test_a_dark_canvas_is_not_taken_for_white(self):
        contrast = self.report("audit-dark")["contrast"]
        self.assertEqual(self.selectors(contrast["failures"]), "p.dim")
        self.assertNotEqual(contrast["failures"][0]["bg"], "#ffffff")

    def test_form_fields_named_like_dom_properties_break_nothing(self):
        report = self.report("audit-forms")
        self.assertEqual([f["selector"] for f in report["contrast"]["failures"]], ["form > p.faint"])
        self.assertEqual([h["text"] for h in report["headings"]["outline"]], ["Booking"])
        self.assertEqual(report["names"]["controlsWithoutLabel"], [])
        self.assertGreaterEqual(report["focus"]["checked"], 17)

    def test_a_section_that_fails_says_so_and_the_others_still_report(self):
        report = self.report("audit-forms")
        self.assertIn("broken by the page", report["motion"]["error"])
        self.assertIsNone(report["summary"]["movingAnimations"])
        self.assertEqual(report["summary"]["failedSections"], ["motion"])
        self.assertEqual(report["summary"]["lowContrast"], 1)
        broken = self.report("audit-broken")  # the page is compared before and after by the test above
        self.assertEqual(broken["summary"]["failedSections"], ["focus"])
        self.assertIsNone(broken["summary"]["noFocusStyle"])
        self.assertEqual(broken["summary"]["headingIssues"], 0)

    def test_images_that_reserve_their_space_are_not_reported(self):
        images = self.report("audit-findings")["images"]
        self.assertEqual(self.ids(images["noReservedSpace"]), ["unsized"])
        self.assertEqual(images["missingAlt"], [])

    def test_focus_styles_of_every_kind_and_hidden_checkboxes(self):
        focus = self.report("audit-findings")["focus"]
        self.assertEqual(self.ids(focus["noVisibleStyle"]), ["bare", "custom-bare", "deferred"])

    def assert_focus(self, page, reasons, motion="no-preference"):
        """That the audit reports the controls whose id says "no-", and has checked those with "yes-" as well."""
        focus = self.report(page, motion)["focus"]
        text = (HERE / "fixtures" / page / "index.html").read_text(encoding="utf-8")
        self.assertEqual(self.ids(focus["noVisibleStyle"]), sorted(re.findall(r' id="(no-[\w-]+)"', text)))
        self.assertEqual(focus.get("reasons", {}), reasons)
        self.assertEqual(focus["checked"], len(re.findall(r' id="(?:no|yes)-', text)))

    def test_a_focus_style_counts_only_when_it_can_be_seen(self):
        self.assert_focus("audit-focus", {"a part that the browser draws may show it": 2})
        self.assertEqual(self.report("audit-focus")["nextTab"], "yes-ring")

    def test_a_page_that_is_never_still_hides_no_missing_focus_style(self):
        for motion in ("no-preference", "reduce"):  # the dialog was closed again: the rest could be checked
            self.assert_focus("audit-busy", {"a dialog opens when it gets the focus": 1, "something around it keeps changing": 1}, motion)
            self.assertNotIn("somebody", self.report("audit-busy", motion)["title"])

    def test_dialogs_that_the_focus_opens_are_closed_and_those_of_the_page_stay(self):
        for motion in ("no-preference", "reduce"):
            self.assert_focus("audit-dialogs", {"a dialog opens when it gets the focus": 3}, motion)
            report = self.report("audit-dialogs", motion)
            self.assertEqual((report["openDialogs"], report["stillLit"]), (["news"], []))
            self.assertEqual(sorted(report["focus"]["closedDialogs"]), ["dialog#days", "dialog#hints", "dialog#palette", "dialog#places"])
            self.assertNotIn("somebody", report["title"])

    def test_what_a_dialog_of_the_page_locks_is_unverified(self):
        for motion in ("no-preference", "reduce"):
            self.assert_focus("audit-modal", {"behind an open dialog": 2, "could not be focused": 1}, motion)
            report = self.report("audit-modal", motion)
            self.assertEqual(report["openDialogs"], ["hint", "question"])
            self.assertNotIn("somebody", report["title"])

    def test_what_scripts_do_about_the_focus_is_seen_and_ended(self):
        for motion in ("no-preference", "reduce"):  # that nothing of it stays is part of the first test
            for page in ("audit-scripts", "audit-quick"):
                self.assert_focus(page, {"a dialog opens when it gets the focus": 1}, motion)
                self.assertEqual(self.report(page, motion)["openDialogs"], [])

    def test_the_time_for_second_looks_is_limited(self):
        for motion in ("no-preference", "reduce"):
            self.assert_focus("audit-hurried", {"no time was left for a second look": 2}, motion)
            self.assertNotIn("somebody", self.report("audit-hurried", motion)["title"])

    def test_forced_colours_draw_no_shadows_and_no_colours_of_the_page(self):
        self.assert_focus("audit-forced", {}, "forced-colors")

    def test_what_moves_inside_a_component_is_found(self):
        self.assertEqual([m["selector"] for m in self.report("audit-focus")["motion"]["moving"]], ["x-card >>> p"])

    def test_forced_colours_replace_those_of_the_page(self):
        for page in ("good-site", "well-designed", "audit-dark"):
            self.assertEqual(self.report(page, "forced-colors")["contrast"]["failures"], [], page)

    def test_text_that_has_not_faded_in_is_unverified_and_a_closed_drawer_is_no_layer(self):
        report = self.report("audit-focus")
        self.assertEqual(report["contrast"]["reasons"], {"transparent for now": 1})
        self.assertEqual([(e["selector"], e["viewportWidthShare"]) for e in report["fixed"]["elements"]], [("div#peek", 0.25)])

    def test_a_transitioned_outline_is_seen_under_a_strict_policy(self):
        report = self.report("audit-csp")
        self.assertEqual((report["focus"]["checked"], report["focus"]["total"]), (1, 0))
        self.assertEqual(report["contrast"]["total"], 0)  # and the dark canvas is still read

    def test_what_is_hidden_is_neither_a_heading_nor_a_name(self):
        report = self.report("audit-findings")
        self.assertEqual([h["text"] for h in report["headings"]["outline"]], ["Reviewed cases"])
        self.assertEqual(report["headings"]["issues"], [])
        self.assertEqual(self.ids(report["names"]["emptyButtonsOrLinks"]), ["hidden-from-at", "hidden-text", "hidden-title"])

    def test_blended_text_is_unverified_and_form_text_is_judged(self):
        contrast = self.report("audit-findings")["contrast"]
        self.assertEqual(self.ids(contrast["failures"])[-4:], ["pale-area", "pale-placeholder", "pale-select", "pale-value"], contrast)
        self.assertNotIn("blended", self.ids(contrast["failures"]))
        self.assertNotIn("fine", self.ids(contrast["failures"]))
        self.assertEqual(contrast["reasons"].get("blend mode"), 1)
        self.assertEqual(contrast["reasons"].get("inset shadow"), 1)
        self.assertEqual(contrast["reasons"].get("list box highlight"), 1)  # the browser draws it in its own colours
        self.assertNotIn("hunter2", json.dumps(self.report("audit-findings")))

    def test_an_enlarged_hit_area_counts(self):
        found = self.ids(self.report("audit-findings")["tapTargets"]["undersized"])
        self.assertIn("decorated", found)  # an underline below the button adds no hit area
        self.assertIn("made-small", found)
        for name in ("by-child", "by-pseudo", "by-offset", "a.logo", "as-given"):  # the last has the size that the browser gives it
            self.assertNotIn(name, found)

    def test_overflow_to_the_left_of_a_right_to_left_page(self):
        overflow = self.report("audit-rtl")["overflow"]
        self.assertTrue(overflow["overflows"])
        self.assertEqual(self.selectors(overflow["offenders"]), "div.wide")
        self.assertFalse(overflow["unexplained"])

    def test_good_sites_have_nothing_to_report(self):
        for page in ("good-site", "well-designed"):
            summary = self.report(page)["summary"]
            self.assertEqual({k: v for k, v in summary.items() if v}, {}, "%s: %s" % (page, json.dumps(self.report(page))[:3000]))


if __name__ == "__main__":
    unittest.main()
