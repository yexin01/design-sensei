"""Regression tests for the reading of a brief (scripts/dslib/brief.py): each case is a brief that was once misread."""

import unittest

from tests import helpers  # noqa: F401  (puts scripts/ on the path)
from dslib import brief as reading
from dslib import textutil


def read(brief):
    return reading.extract_intent(brief, [])


class NegationTests(unittest.TestCase):
    def test_ways_of_refusing_or_lowering_motion(self):
        cases = {
            "none": ("portfolio, nothing that moves", "no gradients, animations or 3d", "I hate animations. restaurant site",
                     "animations are not wanted on our shop", "zero motion portfolio", "animations disabled, bank dashboard", "motion: off. news site"),
            "low": ("no flashy animations, dental clinic", "no unnecessary animation on a dashboard", "minimal motion for a law firm",
                    "reduce motion on the pricing page", "no animations except a gentle fade"),
        }
        for level, briefs in cases.items():
            for brief in briefs:
                with self.subTest(brief=brief):
                    self.assertEqual(read(brief).motion, level)

    def test_wording_about_motion_is_not_a_look(self):
        for brief in ("minimal motion for a law firm", "no animations except a gentle fade, dental clinic"):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual(intent.motion, "low")
                self.assertNotIn("minimal", intent.moods)
                self.assertNotIn("only", intent.tokens)

    def test_naming_a_defect_to_avoid_refuses_nothing(self):
        for brief in ("audit our dashboard, we want no accessibility problems", "no layout shift on the hero image",
                      "users should not lose form input when they go back", "no flash of dark mode", "no jank when scrolling"):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual(intent.ruled_out, [])
                self.assertEqual(intent.negated_terms, [])

    def test_everyday_ways_of_refusing(self):
        cases = {
            "carousel": ("anything but a carousel, wedding photos", "everything except carousels", "please avoid: carousels, popups", "not allowed: carousels",
                         "tired of carousels", "sick of the carousel", "carousels are overdone, use a grid", "the carousel looks dated", "get rid of the carousel",
                         "move away from carousels to a grid", "carousels are not what we want"),
            "webgl": ("Do we need WebGL? no: just css", "webgl: no"),
        }
        for thing, briefs in cases.items():
            for brief in briefs:
                with self.subTest(brief=brief):
                    self.assertIn(thing, read(brief).negated)
        self.assertEqual(read("less minimal, more colourful").moods, ["bold"])

    def test_the_same_words_elsewhere_refuse_no_part_of_the_page(self):
        for brief in ("can we have less boring cards", "our dashboard looks dated", "dated entries in a table", "less is more, a gallery", "everything but the kitchen sink store"):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.negated_terms, intent.ruled_out), ([], []))
                self.assertTrue(intent.surfaces or intent.domains)

    def test_a_word_of_a_fixed_expression_refuses_nothing(self):
        intent = read("stop-motion animation studio")
        self.assertEqual((intent.constraints, intent.negated), ([], []))

    def test_a_hyphenated_no_compound_keeps_the_noun_after_it(self):
        for brief, domain, refused in (("no-nonsense accounting firm", "finance", ["nonsense"]), ("no-frills hotel", "hospitality", ["frill"]),
                                       ("a no-3d product page", "ecommerce", ["3d"]), ("a not-for-profit animal shelter site", "nonprofit", []),
                                       ("a motion-free hotel site", "hospitality", ["motion"])):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertIn(domain, intent.domains)
                self.assertEqual(intent.negated, refused)

    def test_a_cue_inside_a_compound_keeps_what_the_site_is_about(self):
        for brief, domain in (("zero-waste grocery store site", "ecommerce"), ("a zero trust security dashboard", "security"),
                              ("without borders charity site", "nonprofit"), ("a hate crime reporting nonprofit", "nonprofit"),
                              ("ban the bomb museum", "culture")):
            with self.subTest(brief=brief):
                self.assertIn(domain, read(brief).domains)


class ReadingTests(unittest.TestCase):
    def test_capitals_keep_3d_and_compounds_whole(self):
        self.assertEqual(textutil.tokenize("3D FinTech SaaS R3F"), ["3d", "fintech", "saas", "r3f"])

    def test_health_and_age_needs_are_recognised(self):
        for brief, motion, audience in (
            ("3d hero for people with vestibular disorders, motion makes them sick", "none", None), ("epilepsy charity site, no flashing", "none", None),
            ("seizure safe game site", "none", None), ("app for pensioners", None, "older-adults"), ("site for the over 70s", None, "older-adults"),
            ("dementia care home website", "low", "older-adults"), ("shop for people with low vision", None, None),
            ("learning app for kids aged 8 to 12", None, "children"),
        ):
            with self.subTest(brief=brief):
                intent = read(brief)
                if motion:
                    self.assertEqual(intent.motion, motion)
                if audience:
                    self.assertIn(audience, intent.audiences)
                else:
                    self.assertIn("accessible", intent.constraints)

    def test_a_harm_from_motion_is_not_a_request_for_it(self):
        intent = read("our audience has motion sickness, so keep everything still")
        self.assertEqual((intent.motion, intent.surfaces), ("none", []))

    def test_mentioning_static_keeps_the_motion_asked_for(self):
        self.assertEqual(read("static analysis tool landing page, lots of motion").motion, "high")

    def test_frameworks_need_a_technical_reading(self):
        for brief, wanted in (("our customers react quickly", []), ("vanilla ice cream shop", []), ("a svelte, elegant fashion lookbook", []),
                              ("instead of react use svelte", ["svelte"]), ("settings page built with react", ["react"]),
                              ("migrate from Vue to Svelte", ["svelte"]), ("switch the dashboard from Angular to React", ["react"]),
                              ("migrate our old Vue app to React", ["react"])):
            with self.subTest(brief=brief):
                self.assertEqual(reading.frameworks_in(brief), wanted)
        self.assertNotIn("react", reading.frameworks_in("I don't want to use React, settings page with a form"))

    def test_no_javascript_framework_still_allows_javascript(self):
        intent = read("conference schedule page with filters, no JavaScript framework")
        self.assertNotIn("no-js", intent.constraints)
        self.assertEqual(intent.frameworks, ["javascript"])
        self.assertIn("no-js", read("faq page, no javascript").constraints)

    def test_phrasings_found_after_the_review(self):
        self.assertIn("music", read("website for our vinyl record store").domains)
        self.assertIn("low-power", read("must run on old computers, keep a small bundle").constraints)
        self.assertNotIn(read("landing page, keep reduced motion users happy").motion, ("none", "low"))

    def test_an_incidental_word_is_not_an_audience_or_a_domain(self):
        self.assertNotIn("developers", read("a site for non-technical users of a florist").audiences)
        self.assertEqual(read("website for a law clinic").domains, ["law"])

    def test_web_work_about_flutter_is_in_scope(self):
        for brief in ("flutter-inspired butterfly animation for a garden site", "a marketing site for our Flutter app"):
            with self.subTest(brief=brief):
                self.assertIsNone(read(brief).out_of_scope)


if __name__ == "__main__":
    unittest.main()
