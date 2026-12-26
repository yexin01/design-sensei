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
        for brief, domain, refused in (("no-nonsense accounting firm", "finance", []), ("no-frills hotel", "hospitality", []), ("no-frills kennel for a farm", "nature", []),
                                       ("no cost consultation booking page for a law firm", "law", []), ("no win, no fee lawyer", "law", []), ("no code saas", "software", []),
                                       ("zero-emission taxi site", "services", ["emission"]), ("a no-3d product page", "ecommerce", ["3d"]), ("a not-for-profit animal shelter site", "nonprofit", []),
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

    def test_refusing_one_kind_of_motion_is_not_refusing_all_of_it(self):
        for brief, level in (("no animations", "none"), ("no css animations", "none"), ("animations are not necessary", "none"),
                             ("no silly animations", "low"), ("no flashy animations", "low"),
                             ("no scroll animations", None), ("no animated gifs, but smooth page transitions", None), ("playful micro animations, no page load animation", None),
                             ("lots of hover animation, no autoplay animations", "high"), ("scroll animations are not allowed", None)):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.motion, intent.conflict), (level, False))
                self.assertEqual(bool(intent.ruled_out), level in (None, "high"))  # said back when no other line says it

    def test_a_refused_combination_refuses_only_what_is_both(self):
        intent = read("a portfolio, no scroll animations but a sticky header")
        self.assertEqual((intent.negated_terms, intent.negated_mixes), ([], [[{"story"}, {"motion"}]]))
        self.assertEqual(read("no image gallery").negated_terms, ["gallery"])  # two words for one thing
        self.assertEqual(read("no page transitions").negated_terms, ["transition"])

    def test_a_refusal_needs_no_no(self):
        for brief, refused in (("a saas site, 3d would be too much", "3d"), ("a product page, 3d is not necessary", "3d"), ("video is overkill", "video"),
                               ("we don't really want charts", "chart"), ("I don't think we need a carousel", "carousel"), ("I don't think it needs 3d", "3d"),
                               ("we are not interested in 3d", "3d"), ("not keen on gradients", "gradient"), ("we don't care about parallax", "parallax"),
                               ("leave out the carousel", "carousel"), ("a shop, excluding video", "video"), ("animations would probably be too much", "animation")):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual(intent.negated, [refused])
                self.assertNotIn(refused, intent.tokens)
        self.assertNotIn("card", read("a card that does not take too much space").negated)

    def test_refused_libraries_are_packages_and_not_a_place_with_books(self):
        for brief, dependencies in (("no third-party libraries", "none"), ("without external dependencies", "none"), ("no libraries", "none"), ("no jquery plugins", "none"),
                                    ("no new libraries", "existing"), ("no extra packages", "existing"), ("without any additional dependencies", "existing")):
            with self.subTest(brief=brief):
                intent = read("a pricing page, " + brief)
                self.assertEqual((intent.dependencies, intent.domains), (dependencies, []))
        for brief in ("no-nonsense public library site", "public library, no ads"):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.dependencies, intent.domains), (None, ["culture"]))


class ReadingTests(unittest.TestCase):
    def test_capitals_keep_3d_and_compounds_whole(self):
        self.assertEqual(textutil.tokenize("3D FinTech SaaS R3F"), ["3d", "fintech", "saas", "r3f"])

    def test_health_and_age_needs_are_recognised(self):
        for brief, motion, audience in (
            ("3d hero for people with vestibular disorders, motion makes them sick", "none", None), ("epilepsy charity site, no flashing", "none", None),
            ("seizure safe game site", "none", None), ("app for pensioners", None, "older-adults"), ("site for the over 70s", None, "older-adults"),
            ("dementia care home website", "low", "older-adults"), ("shop for people with low vision", None, None),
            ("learning app for kids aged 8 to 12", None, "children"), ("portal for people over 65", None, "older-adults"), ("a site for the 65+", None, "older-adults"),
            ("a health portal for people in their 70s", None, "older-adults"), ("users aged 70 and over", None, "older-adults"), ("for grandparents", None, "older-adults"),
        ):
            with self.subTest(brief=brief):
                intent = read(brief)
                if motion:
                    self.assertEqual(intent.motion, motion)
                if audience:
                    self.assertIn(audience, intent.audiences)
                else:
                    self.assertIn("accessible", intent.constraints)

    def test_a_count_or_a_decade_is_no_age(self):
        for brief in ("over 80 recipes to browse", "a 70s look for a record shop", "more than 65 products", "founded over 70 years ago", "a museum of the 80s"):
            with self.subTest(brief=brief):
                self.assertEqual(read(brief).audiences, [])
        self.assertIn("retro", read("a 70s look for a record shop").moods)
        self.assertEqual(read("a health portal for people in their 70s").moods, [])

    def test_trades_and_everyday_things_are_not_read_as_software(self):
        for brief, domains, surfaces, audiences in (
                ("a brochure site for a structural engineer", ["architecture"], [], []), ("docs for backend engineers", ["docs"], ["docs"], ["developers"]),
                ("farm to table restaurant", ["food"], [], []), ("table tennis club website", ["sports"], [], []), ("restaurant with table reservations", ["food"], ["form"], []),
                ("price table for a restaurant", ["food"], ["dashboard", "pricing"], []), ("a cafe orders table with sorting and filters", ["food"], ["dashboard"], []),
                ("bar chart of sales", [], ["chart"], []), ("website for a maker of pumps", [], [], [])):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.domains, sorted(intent.surfaces), intent.audiences), (domains, surfaces, audiences))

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
                self.assertEqual(reading.extract_intent(brief).frameworks, wanted)
        self.assertNotIn("react", reading.extract_intent("I don't want to use React, settings page with a form").frameworks)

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
