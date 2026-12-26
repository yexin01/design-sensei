"""Regression tests for the reading of a brief (scripts/dslib/brief.py): each case is a brief that was once misread."""

import json
import time
import unittest

from tests import helpers
from dslib import brief as reading
from dslib import catalog, textutil
from dslib.paths import Layout
from dslib.recommendation import MAX_BRIEF_CHARS
from dslib.recommendation.styles import named_styles, other_names, style_names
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
        self.assertGreater(len(PHRASINGS["refuse"]), 400)
        self.assertEqual([brief for brief, asked, _ in self.readings(PHRASINGS["refuse"]) if asked], [])

    def test_a_welcome_is_not_taken_for_a_refusal(self):
        self.assertGreater(len(PHRASINGS["welcome"]), 160)
        self.assertEqual([brief for brief, asked, refused in self.readings(PHRASINGS["welcome"]) if refused or not asked], [])

    def test_a_mention_is_neither_and_is_said_back(self):
        self.assertGreater(len(PHRASINGS["mention"]), 50)
        looks = [(brief, asked, refused) for brief, asked, refused in self.readings(PHRASINGS["mention"]) if "animations" not in brief and "motion" not in brief]
        self.assertEqual([brief for brief, asked, refused in looks if asked or refused or not read(brief).unclear], [])
        for phrasing in PHRASINGS["mention"]:  # of motion there is little then, not none
            with self.subTest(phrasing=phrasing):
                intent = read(phrasing.replace("X", "animations"))
                self.assertEqual((intent.motion, intent.wants, ("animation",) in intent.unclear), ("low", [], True))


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
        self.assertGreater(len(lines), 600)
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

    def test_an_answer_settles_its_own_thing_only(self):
        intent = read("a portfolio. hover animations yes, page transitions no")
        self.assertEqual((intent.negated_terms, intent.motion, "motion" in intent.surfaces), (["transition"], None, True))
        intent = read("a portfolio, animations on hover only, nothing on scroll")
        self.assertEqual((intent.ruled_out, intent.motion, "motion" in intent.surfaces), (["scroll animation"], None, True))

    def test_what_is_refused_once_stays_out_unless_it_is_insisted_on(self):
        self.assertEqual(read("no carousels anywhere. The shop page gets a carousel of shoes").wants, [])
        for brief in ("no carousels, but we want a carousel on the home page", "no carousels, but a carousel only on the home page"):
            with self.subTest(brief=brief):
                self.assertEqual(read(brief).wants, ["carousel"])

    def test_how_a_part_has_to_behave_is_no_refusal_of_it(self):
        for brief in ("a gallery with a popup that must not appear twice", "the popup should not be on top of the text", "use a carousel, it should not go too fast", "the video must not go on forever",
                      "cut video to ten seconds", "we want a carousel for showing off our cottages", "keep the video and leave the prices out", "a page with cut glass"):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.ruled_out, len(intent.wants)), ([], 1))

    def test_the_answer_to_a_question_is_about_the_thing_and_not_the_place(self):
        intent = read("parallax on the homepage? Not happening")
        self.assertEqual((intent.negated, "hero" in intent.surfaces), (["parallax"], True))
        self.assertEqual(read("animations? As few as possible").motion, "low")

    def test_a_list_goes_on_after_like_and_an_adjective_leaves_it_open(self):
        self.assertEqual(read("we do not want any moving things like animation or a carousel").negated, ["moving", "animation", "carousel"])
        intent = read("avoid popups and heavy shadows")
        self.assertEqual((intent.negated, intent.unclear), (["popup"], [("shadow",)]))
        self.assertEqual(read("no popups and embrace gradients").wants, ["gradient"])

    def test_a_second_no_does_not_reach_for_another_thing(self):
        intent = read("big shadows on the type. Our last designer kept pushing glassmorphism, we kept saying no, and we still say no")
        self.assertEqual((intent.wants, intent.negated), (["shadow"], ["glassmorphism"]))

    def test_where_a_sentence_ends_before_a_closing_quote(self):
        intent = read("The boss: \"One more popup and I cancel the contract.\" A hero animation would be nice")
        self.assertEqual((intent.motion, "motion" in intent.surfaces), (None, True))

    def test_a_heading_may_carry_an_aside_or_a_dash(self):
        for brief in ("Exclusions (non-negotiable): parallax", "A bakery site. To avoid - parallax, popups", "Not wanted \u2014 parallax"):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.wants, "parallax" in intent.negated), ([], True))

    def test_a_ban_with_a_condition_is_still_a_ban(self):
        for brief in ("never use gradients, without exception", "no gradients without my approval", "no gradients without written consent"):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.wants, "gradient" in intent.tokens), ([], False))

    def test_what_is_missing_is_wanted_only_when_it_is_asked_for(self):
        for brief, wanted in (("we have no carousel yet, add one", True), ("there is no carousel. Users keep asking for one", True), ("we don't have a carousel, please add it", True),
                              ("we have no carousel yet", False), ("no carousel yet", False), ("the site has no carousel, build it with css", False),
                              ("we have no carousel. There is a ticket for a page, can you build it?", False), ("we have no carousel, we can add one later", False)):
            with self.subTest(brief=brief):
                self.assertEqual("carousel" in read(brief).wants, wanted)

    def test_a_fault_is_told_from_a_verdict(self):
        for brief, wanted, unclear in (("the carousel does not open on Safari", True, False), ("why won't the carousel slide on touch?", True, False), ("the popup isn't closing", True, False),
                                       ("carousels do not work for us", False, False), ("our brand does not play with carousels", False, True), ("we aren't running popups", False, False),
                                       ("parallax does not work on mobile", False, True)):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((bool(intent.wants), bool(intent.unclear)), (wanted, unclear))

    def test_moving_on_is_no_motion(self):
        for brief in ("we are moving to dark mode", "we're moving house and need a page for our bakery", "last year's theme was retro, we're moving on", "move away from it all, a cabin rental"):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.motion, "motion" in intent.surfaces), (None, False))
        self.assertEqual(read("the cards move to the left when a new one comes in").surfaces, ["cards"])

    def test_a_wish_that_a_ruling_overrides_is_not_said_back_as_one(self):
        intent = read("a portfolio with parallax and confetti, no motion")
        self.assertEqual((intent.wants, intent.motion, intent.conflict), ([], "none", True))
        self.assertEqual(read("a portfolio with subtle animations").wants, [])  # "motion low" says it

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

    def test_a_name_is_known_by_what_introduces_it(self):
        for brief in ("our app is called Glassy, build the settings page", "company name: Vintage Motors. We need a contact page", "a page for our product \"Never Dark Neon\"",
                      "Brand: Neon Parallax Studio. A booking form"):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.moods, intent.wants, intent.ruled_out, intent.unclear, styles_in(intent)), ([], [], [], [], []))

    def test_a_look_for_somebody_is_a_noun(self):
        self.assertEqual(styles_in(read("we are after a bauhaus look for the architecture practice")), ["bauhaus"])
        self.assertEqual(read("bauhaus looks like a school project to me").unclear, [("bauhaus",)])
        self.assertEqual(read("a short video from last year's event").wants, ["video"])

    def test_a_trade_is_no_effect(self):
        for brief in ("site for a sound engineer", "website for a video production company", "glass vases shop", "a pop-up restaurant", "a page for a glass blower", "shadow puppet theatre"):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.wants, intent.unclear, styles_in(intent)), ([], [], []))
        self.assertEqual(read("a video hero for a design studio").wants, ["video"])
        for brief, wanted in (("a neon sign shop", []), ("we sell neon signs", []), ("a flickering neon sign at the top", ["neon"])):
            with self.subTest(brief=brief):
                self.assertEqual(read(brief).wants, wanted)

    def test_the_names_in_a_chat_do_not_count(self):
        self.assertEqual(read("Zen: can you build a bakery site?\nMax: sure, any wishes?\nZen: warm colours\nMax: ok").moods, ["warm"])

    def test_the_second_in_a_comparison_is_not_asked_for(self):
        for brief in ("more brutalist than glassmorphic", "closer to brutalism than to glassmorphism"):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((styles_in(intent), intent.unclear), (["brutalism"], [("glassmorphism",)]))

    def test_a_style_can_stand_after_its_label(self):
        self.assertEqual(styles_in(read("motion: none. style: swiss")), ["swiss-international-typographic"])
        self.assertEqual(styles_in(read("a bank, swiss clients")), [])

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

    def test_the_job_of_the_writer_is_not_the_subject(self):
        self.assertEqual(read("I'm a developer and my client is a bakery").domains, ["food"])
        self.assertIn("photography", read("I'm a freelance photographer and need a site").domains)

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

    def test_answers_to_what_is_not_wanted_are_refusals(self):
        for brief in ("What should we avoid? Popups and carousels.", "3. Anything you dislike?\nCarousels, popups.", "Things we're not after: popups and carousels.",
                      "What they're not having: popups and carousels", "The following are not permitted: carousels and popups.", "\u274c popups \u274c carousels"):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((sorted(intent.ruled_out), intent.wants), (["carousel", "popup"], []))

    def test_what_others_have_or_do_is_not_a_wish(self):
        for brief in ("our competitors use gradients, neon and glassmorphism", "most furniture sites have a carousel, a popup and a video", "her banking app has dark mode",
                      "The students were asked to research neon.", "Do your other clients ask for gradients?", "Out of interest, how long has neon been around?"):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.wants, intent.moods, styles_in(intent)), ([], [], []))
                self.assertTrue(intent.unclear)

    def test_what_the_brief_goes_on_to_ask_for_is_a_wish(self):
        for brief in ("we have a video, use it in the hero", "I saw a site with neon and want the same", "Our designer suggested glassmorphism. Please apply it to the cards.",
                      "Our last agency gave us parallax. Keep it.", "There is a carousel on the home page. Make it faster."):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual(intent.ruled_out, [])
                self.assertTrue(intent.wants or styles_in(intent) or "carousel" in intent.tokens or "parallax" in intent.tokens or "neon" in intent.tokens)
        self.assertEqual(read("There is a carousel on the home page. Make it go away.").ruled_out, ["carousel"])
        intent = read("Explain how the product works with a short animation.")  # not "about how it works"
        self.assertEqual((intent.wants, intent.unclear), (["animation"], []))

    def test_a_requirement_is_no_refusal_of_the_thing(self):
        for brief in ("make sure the video never blocks the text", "leave the video as it is", "don't let the video slow the page down"):
            with self.subTest(brief=brief):
                self.assertEqual(read(brief).ruled_out, [])

    def test_only_the_piece_that_was_refused_goes(self):
        intent = read("We want video testimonials, not a video background.")
        self.assertIn("video", intent.wants)
        self.assertEqual(intent.ruled_out, ["video background"])

    def test_a_refused_style_takes_its_other_names_with_it(self):
        for brief, avoid in (("frosted glass cards on the hero", "glassmorphism"), ("glass cards", "glassmorphism"), ("a brutalist portfolio", "brutalism")):
            with self.subTest(brief=brief):
                intent = reading.extract_intent(brief, STYLE_NAMES, (avoid,), PACKAGES, other_names(STYLES))
                self.assertEqual((intent.wants, named_styles(STYLES, intent.stream, intent.negated_phrases)), ([], {}))

    def test_somebody_else_is_told_from_a_part_of_the_page(self):
        for brief in ("My pottery tutor has strong views on neon.", "The estate agent downstairs has neon on the screen in the window.", "her banking app has neon"):
            with self.subTest(brief=brief):
                self.assertEqual(read(brief).unclear, [("neon",)])
        for brief in ("The top strip has a carousel and it should stay.", "The loading indicator uses neon, make it faster.", "Our product tour has a video."):
            with self.subTest(brief=brief):
                self.assertEqual(read(brief).unclear, [])

    def test_a_library_is_called_what_the_brief_calls_it(self):
        self.assertEqual(read("scroll reveal with animejs").wants, ["animejs"])

    def test_what_an_accessibility_brief_asks_to_remove_or_repair(self):
        intent = read("Accessibility audit result: the animated counters and auto-advancing carousel must be removed before we go live.")
        self.assertEqual((intent.ruled_out, intent.wants), (["carousel"], []))
        intent = read("We're a charity helpline. Nothing should flash or animate, and absolutely nothing should pop up over the phone number.")
        self.assertEqual((intent.ruled_out, intent.motion, intent.wants), (["popup"], "none", []))
        for brief, wanted in (("Our enquiry popup is not opening on mobile since Monday.", "popup"), ("Clients say the video testimonials won't play on iPhones.", "video"),
                              ("Bring back the neon.", "neon"), ("Please restore the neon we had before.", "neon")):
            with self.subTest(brief=brief):
                self.assertEqual((read(brief).wants, read(brief).ruled_out), ([wanted], []))
        self.assertEqual(read("The confetti on every button was cute for a day. Please remove it.").ruled_out, ["confetti"])

    def test_what_would_be_a_deal_breaker_to_lack_is_a_wish(self):
        for brief, wanted, refused in (("No dark mode is a deal-breaker for us.", ["dark"], []), ("Without dark mode it's a no-go.", ["dark"], []),
                                       ("Not having video is a dealbreaker.", ["video"], []), ("No popups, that's a deal-breaker for me.", [], ["popup"]),
                                       ("Neon is a no-go.", [], ["neon"]), ("Without any doubt neon is a no-go.", [], ["neon"])):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.wants, intent.ruled_out), (wanted, refused))
        for brief in ("The video keeps buffering and we want that to stop.", "We couldn't decide without seeing the neon first, please mock it up."):
            with self.subTest(brief=brief):
                self.assertEqual(read(brief).ruled_out, [])

    def test_a_condition_says_what_is_required(self):
        for brief in ("Without dark mode, it's a no-go.", "If there's no dark mode, that's a deal-breaker.", "Without dark mode, we're out.", "No dark mode, no deal.",
                      "Without a dark mode we won't use it.", "If there's no dark mode we'll walk away.", "Unless it has dark mode we will not use it.",
                      "Without dark mode, we won't approve it."):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.wants, intent.ruled_out), (["dark"], []))
        for brief, refused in (("No neon, no gradients, no deal.", ["neon", "gradient"]), ("No popups or we walk.", ["popup"]), ("Without popups we're happy.", ["popup"]),
                               ("No neon, no problem.", ["neon"])):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.wants, intent.ruled_out), ([], refused))

    def test_guards_that_no_case_above_reaches(self):
        for brief, wants, refused, motion in (
                ("We don't want you to add a carousel.", [], ["carousel"], None),
                ("no parallax and animations are welcome", ["animation"], ["parallax"], None),
                ("a zero trust dashboard with video", ["video"], [], None),
                ("we are a motion design studio", [], [], None),
                ("no gradients and without video please", [], ["gradient", "video"], None),
                ("The old site had a 3D globe. Accountancy firm redesign.", [], [], None),
                ("What we want is parallax.", ["parallax"], [], None),
                ("We have a video, use it.", ["video"], [], None),
                ("don't slow the page down when you add parallax", ["parallax"], [], None)):
            with self.subTest(brief=brief):
                intent = read(brief)
                self.assertEqual((intent.wants, intent.ruled_out, intent.motion), (wants, refused, motion))
                self.assertNotIn("no-webgl", intent.constraints)
        self.assertNotIn("parallax", read("parallax: our competitor does not do it").ruled_out)

    def test_a_long_brief_without_punctuation_is_read_quickly(self):
        for unit in ("neon, ", "gradients, neon, ", "what should we avoid? neon, ", "any ", "none of this, ", "no x or ", "hate it ", "is ", "not have ", "the last thing we want ", "For Bold Accounting ", "an email ", "gradients and glass and ",
                     "glass and gradients not, ", "we have no gradients yet ", "why is there no ", "\n, ", "gradients free ",
                     # long gaps, which the patterns would otherwise split every possible way
                     "without" + " " * 60, "no x" + "\t" * 60, "if there is no x" + "\n" * 60, "x" + " \r\n" * 60, "without x" + "\u00a0" * 60):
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
