"""Regression tests for the reading of a brief (scripts/dslib/brief.py): each case is a brief that was once misread."""

import json
import time
import unittest

from tests import helpers
from dslib import brief as reading
from dslib import catalog, textutil
from dslib.paths import Layout
from dslib.recommendation import MAX_BRIEF_CHARS
from dslib.recommendation.styles import named_styles, style_names
from dslib.recommendation.words import package_names

PATTERNS = catalog.load_patterns(Layout(helpers.ROOT, helpers.ROOT, "test"))
STYLES = [p for p in PATTERNS if p["category"] == "design-style"]
PACKAGES = package_names(PATTERNS)
STYLE_NAMES = {name: everyday for style in STYLES for name, everyday in style_names(style)}
PHRASINGS = json.loads((helpers.ROOT / "tests" / "fixtures" / "brief_phrasings.json").read_text(encoding="utf-8"))


def read(brief, avoid=()):
    return reading.extract_intent(brief, STYLE_NAMES, avoid, PACKAGES)


def styles_in(intent):
    return sorted(style_id[len("style-"):] for style_id in named_styles(STYLES, intent.stream))


class PhrasingTests(unittest.TestCase):
    """Every way of saying it, with a style, an effect and motion."""

    THINGS = (("brutalism", "brutalism"), ("glassmorphism", "glassmorphism"), ("gradients", "gradient"), ("parallax", "parallax"), ("animations", None), ("motion", None))

    def readings(self, phrasings):
        for phrasing in phrasings:
            for thing, word in self.THINGS:
                brief = "a portfolio site, " + phrasing.replace("X", thing)
                intent = read(brief)
                still = intent.motion in ("none", "low")
                asked = not still if word is None else bool(styles_in(intent)) if word in ("brutalism", "glassmorphism") else word in intent.tokens
                yield brief, asked, still if word is None else word in intent.negated

    def test_a_refusal_is_not_taken_for_a_wish(self):
        self.assertGreater(len(PHRASINGS["refuse"]), 150)
        self.assertEqual([brief for brief, asked, _ in self.readings(PHRASINGS["refuse"]) if asked], [])

    def test_a_welcome_is_not_taken_for_a_refusal(self):
        self.assertGreater(len(PHRASINGS["welcome"]), 60)
        self.assertEqual([brief for brief, asked, refused in self.readings(PHRASINGS["welcome"]) if refused or not asked], [])


class OutcomeTests(unittest.TestCase):
    """Briefs as people write them, with what they ask for. tests/fixtures/brief_outcomes.txt explains the format."""

    @staticmethod
    def misread(expected, brief):
        intent = read(brief)
        offered = " ".join(intent.moods + intent.wants + styles_in(intent) + (["animation"] if intent.motion in (None, "high") and "motion" in intent.surfaces else []))
        still = intent.motion in ("none", "low")
        wrong = []
        for outcome in expected.split():
            mark, terms = outcome[0], outcome[1:].split("/")
            found = any(term in offered for term in terms)
            if mark == "=" and terms[0] not in [intent.motion or "any"] + intent.constraints:
                wrong.append(outcome)
            elif mark == "+" and not found and not (terms == ["animation"] and not still) or mark == "-" and found:
                wrong.append(outcome)
        return wrong

    def test_briefs_are_read_as_they_were_meant(self):
        lines = [line for line in (helpers.ROOT / "tests" / "fixtures" / "brief_outcomes.txt").read_text(encoding="utf-8").splitlines() if line and line[0] != "#"]
        self.assertGreater(len(lines), 400)
        misses = {}
        for line in lines:
            expected, _, brief = line.partition(" | ")
            wrong = self.misread(expected.lstrip("! "), brief.replace(" / ", "\n"))
            misses[line] = (expected.startswith("!"), wrong)
        self.assertEqual({line: wrong for line, (known, wrong) in misses.items() if wrong and not known}, {})
        self.assertEqual([line for line, (known, wrong) in misses.items() if known and not wrong], [], "read rightly now: remove the \"!\"")
        self.assertLess(sum(known for known, _ in misses.values()), len(lines) // 10)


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

    def test_a_verb_with_other_uses_refuses_only_what_the_catalog_knows(self):
        for brief in ("a drop shadow generator", "cut glass shop", "stop motion studio", "remove pet hair, vacuum shop", "stop the animation when the tab is hidden",
                      "a logo done with gradients", "a course about how to kill weeds", "hold the line helpdesk", "do not miss our sale"):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.ruled_out, intent.unread_refusals, intent.motion), ([], [], None))

    def test_a_scheme_is_refused_by_its_colour(self):
        for brief in ("api docs, no dark theme", "please avoid dark backgrounds, api docs", "api docs, not a dark look"):
            with self.subTest(brief=brief):
                self.assertEqual(read(brief).ruled_out, ["dark"])

    def test_a_refused_overtone_is_less_of_it_and_no_veto(self):
        for brief, words in (("bank site, not corporate", ["corporate"]), ("law firm, less formal", ["formal"]), ("a museum, not too serious", ["serious"]),
                             ("wedding site, nothing over the top", ["flashy"]), ("law firm, not boring corporate stuff", ["corporate"])):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.lessened, intent.negated_terms, intent.ruled_out), (words, [], []))
                self.assertTrue(intent.lessened_terms)
        self.assertEqual(read("clean, but not minimal").negated_terms, ["minimal"])  # a mood by its own name is refused

    def test_what_nothing_filters_by_is_remembered_but_a_quality_is_not(self):
        for brief, unread in (("a shop, no comic sans", ["comic sans"]), ("no purple or stock icons, a shop", ["purple", "stock icon"]), ("not a hamburger menu", ["hamburger menu"]),
                              ("not boring, a shop", []), ("the hero should not be static", []), ("it must not look cheap or cluttered", [])):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual(([" ".join(p) for p in intent.unread_refusals], intent.motion), (unread, None))
                self.assertFalse({"static", "cheap"} & {w for p in intent.negated_phrases for w in p})

    def test_things_refused_outside_the_brief_win_over_it(self):
        intent = read("a portfolio with glassmorphism cards, a carousel and lots of animation", ["glassmorphism", "carousels", "animations", "comic sans"])
        self.assertEqual((styles_in(intent), intent.motion, intent.conflict), ([], "none", False))
        self.assertEqual(intent.ruled_out, ["glassmorphism", "carousels"])  # as it was typed
        self.assertEqual(intent.unread_refusals, [("comic", "sans")])
        self.assertEqual(sorted(intent.surfaces), ["cards", "gallery"])
        self.assertEqual(read("a pricing page", ["new libraries"]).dependencies, "existing")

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


class StyleNameTests(unittest.TestCase):
    def test_a_style_that_is_only_talked_about_is_not_asked_for(self):
        for brief in ("brutalism is timeless", "our current site is brutalist and we want something warmer", "we had neumorphism before",
                      "everyone does glassmorphism these days", "nuke the glassmorphism"):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((styles_in(intent), len(intent.unclear)), ([], 1))
        self.assertEqual(read("our current site is brutalist and we want something warmer").moods, ["warm"])

    def test_a_style_that_is_asked_for_is_found(self):
        for brief, style in (("glassmorphism is what we want", "glassmorphism"), ("we had neumorphism in mind for the settings page", "neumorphism"),
                             ("the brutalism of the seventies, please", "brutalism"), ("can it be neo-brutalist?", "neo-brutalism"), ("glasmorphism cards", "glassmorphism"),
                             ("a neomorphic settings page", "neumorphism"), ("do not lose the brutalism", "brutalism")):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((styles_in(intent), intent.unclear), ([style], []))

    def test_a_company_name_does_not_steer(self):
        for brief, domain in (("website for Bold Accounting LLP", "finance"), ("the site of Neon Moon Records, a record label", "music"), ("The Raw Bar, a seafood place", "food"),
                              ("Never Say Never yoga studio", "wellness"), ("We are Vivid Dental and need a new website", "healthcare"), ("site for Motion Plumbing in Leeds", "services"),
                              ("a page for Glass House Studio, an architect", "architecture")):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertIn(domain, intent.domains)
                self.assertEqual((intent.moods, intent.negated, intent.motion, styles_in(intent)), ([], [], None, []))

    def test_capitals_that_are_no_name_still_count(self):
        for brief, moods in (("Make it Bold and Loud for our gym", ["bold"]), ("Elegant Italian restaurant site", ["elegant"]), ("Bold, Playful landing page for kids", ["bold", "playful"]),
                             ("WEBSITE FOR A BOLD GYM", ["bold"]), ("Landing Page For Bold Accounting", ["bold"])):
            with self.subTest(brief=brief):
                self.assertEqual(read(brief).moods, moods)
        self.assertEqual(styles_in(read("a site for Art Deco Hotel")), ["art-deco"])
        self.assertEqual(read("Law firm website. No Animations please.").motion, "none")

    def test_a_word_in_another_sense_is_neither_a_mood_nor_an_effect(self):
        for brief in ("neon sign shop", "3d printing service", "a course on gradient descent", "raw juice bar", "a cyber monday sale", "dark chocolate shop", "motion sensor shop"):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.moods, intent.constraints, styles_in(intent)), ([], [], []))
                self.assertFalse({"3d", "motion", "gradient", "neon"} & set(intent.tokens))
        self.assertIn("bold", read("a neon hero for a nightclub").moods)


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

    def test_still_and_less_are_levels_of_motion(self):
        for brief, level in (("everything should stay still", "none"), ("please keep it still", "none"), ("still life painter", None), ("we are still a small shop", None),
                             ("go easy on the animations", "low"), ("the fewer animations the better", "low"), ("animations make me sick", "none"), ("never enough animations", "high")):
            with self.subTest(brief=brief):
                self.assertEqual(read(brief).motion, level)
        self.assertEqual(read("a product page, go light on the 3d").constraints, ["low-power"])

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

    def test_what_is_not_a_web_page_is_out_of_scope(self):
        for label, briefs in {
            "an email": ("a welcome email", "an email for our summer sale", "a newsletter template"),
            "print": ("a flyer for a school fair", "a business card", "a poster for a concert"), "slides": ("a pitch deck", "powerpoint for the board"),
            "a social media graphic": ("an instagram post",), "a logo": ("a logo for my company", "design a logo"), "Flutter": ("a flutter app",), "a native app": ("a SwiftUI screen",),
        }.items():
            for brief in briefs:
                with self.subTest(brief=brief):
                    self.assertEqual(read(brief).out_of_scope, label)

    def test_web_pages_about_such_things_are_in_scope(self):
        for brief in ("an email client", "a page to order business cards", "a form that sends an email", "an animated logo that draws itself", "a site for our iOS app",
                      "print shop website", "a site to design posters", "sign up by email", "a landing page for our newsletter"):
            with self.subTest(brief=brief):
                self.assertIsNone(read(brief).out_of_scope)

    def test_vanilla_is_a_framework_answer_and_an_ice_cream(self):
        self.assertEqual(read("animated landing page, vanilla only").frameworks, ["javascript"])
        self.assertEqual(read("ice cream shop, vanilla only").frameworks, [])

    def test_a_long_brief_without_punctuation_is_read_quickly(self):
        for unit in ("no x or ", "hate it ", "is ", "not have ", "the last thing we want ", "For Bold Accounting ", "an email ", "gradients and glass and "):
            with self.subTest(unit=unit):
                start = time.perf_counter()
                read((unit * MAX_BRIEF_CHARS)[:MAX_BRIEF_CHARS])
                self.assertLess(time.perf_counter() - start, 5)

    def test_web_work_about_flutter_is_in_scope(self):
        for brief in ("flutter-inspired butterfly animation for a garden site", "a marketing site for our Flutter app"):
            with self.subTest(brief=brief):
                self.assertIsNone(read(brief).out_of_scope)


if __name__ == "__main__":
    unittest.main()
