"""Relevance of `recommend` on the real catalog: the golden briefs, the metadata behind them, intent, dials and explanations."""

import json
import time
import unittest
from pathlib import Path

from tests import helpers
import recommend as rc
from dslib import brief as reading, brief_text, brief_words
from dslib import catalog, frameworks, retrieval, textutil
from dslib.paths import Layout
from dslib.recommendation.patterns import pattern_surfaces
from dslib.recommendation.styles import style_slug

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = json.loads((ROOT / "tests" / "fixtures" / "relevance_briefs.json").read_text(encoding="utf-8"))


class RealCatalog(helpers.TempDirTest):
    """The real catalog with nothing downloaded and an empty project (no configuration, no package.json)."""

    def setUp(self):
        super().setUp()
        self.layout = Layout(ROOT, self.tmp / "library home", "test")
        self.project = self.tmp / "project"
        self.project.mkdir()
        self.patterns = catalog.by_id(catalog.load_patterns(self.layout))

    def recommend(self, brief, config=None, **options):
        path = self.project / ".design-sensei.yaml"
        if config is None:
            if path.exists():
                path.unlink()
        else:
            path.write_text(config, encoding="utf-8")
        return rc.recommend(self.layout, brief, rc.Options(project=self.project, **options))

    def primary(self, brief, config=None):
        style = self.recommend(brief, config)["style"]["primary"]
        return style["slug"] if style else None

    def ids(self, rec):
        return [p["id"] for p in rec["patterns"]]


class GoldenBriefTests(RealCatalog):
    def test_the_set_is_large_and_names_real_styles(self):
        self.assertGreaterEqual(len(GOLDEN["briefs"]), 30)
        slugs = {style_slug(p) for p in self.patterns.values() if p["category"] == "design-style"}
        for case in GOLDEN["briefs"]:
            primary = case["primary"] or []
            for slug in primary + case["forbidden"]:
                self.assertIn(slug, slugs, case["brief"])
            self.assertFalse(set(primary) & set(case["forbidden"]), case["brief"])
            named = [p for key in ("first_any", "ids", "forbidden_ids") for p in case["patterns"].get(key, [])]
            for pid in named + [p for group in case["patterns"].get("groups", []) for p in group]:
                self.assertIn(pid, self.patterns, case["brief"])

    def test_golden_briefs(self):
        for case in GOLDEN["briefs"]:
            with self.subTest(brief=case["brief"]):
                if case.get("known_miss"):
                    with self.assertRaises(AssertionError, msg="now passes: remove known_miss"):
                        self.check(case)
                else:
                    self.check(case)

    def test_blind_briefs_are_recorded_and_known_misses_stay_rare(self):
        blind = [c for c in GOLDEN["briefs"] if c.get("blind")]
        self.assertGreaterEqual(len(blind), 20)
        self.assertLessEqual(sum(1 for c in GOLDEN["briefs"] if c.get("known_miss")), 0.05 * len(GOLDEN["briefs"]))

    def check(self, case):
        """``primary`` lists the acceptable primary styles ([] = no confident match expected, null = not judged)."""
        options = dict(case.get("options") or {})
        rec = self.recommend(case["brief"], **options)
        primary, supporting = rec["style"]["primary"], rec["style"]["supporting"]
        if case["primary"]:
            self.assertIsNotNone(primary, "no primary style (closest: %s)" % rec["style"]["closest"])
            self.assertIn(primary["slug"], case["primary"])
        elif case["primary"] is not None:
            self.assertIsNone(primary)
            self.assertEqual(rec["style"]["confidence"], "none")
        for style in (primary, supporting):
            if style:
                self.assertNotIn(style["slug"], case["forbidden"])
        self.check_patterns(case["patterns"], rec)

    def check_patterns(self, rules, rec):
        shown = rec["patterns"]
        ids = self.ids(rec)
        entries = [self.patterns[i] for i in ids]
        surfaces = [pattern_surfaces(p) for p in entries]
        self.assertGreaterEqual(len(shown), rules.get("min", 0), ids)
        self.assertLessEqual(len(shown), rules.get("max", 3), ids)
        for pid in GOLDEN["defaults"]["forbidden_pattern_ids"] + rules.get("forbidden_ids", []):
            self.assertNotIn(pid, ids)
        for p in shown:
            self.assertNotIn(p["gpu_intensity"], rules.get("no_gpu", []), p["id"])
            self.assertNotIn(p["motion"], rules.get("no_motion", []), p["id"])
            self.assertNotIn(p["category"], rules.get("no_categories", []) + ["design-style"], p["id"])
        for category in rules.get("categories", []):
            self.assertIn(category, [p["category"] for p in shown], ids)
        for pid in rules.get("ids", []):
            self.assertIn(pid, ids)
        if "surface" in rules:
            self.assertTrue(any(rules["surface"] in s for s in surfaces), "no %s pattern in %s" % (rules["surface"], ids))
        if "first_surface_in" in rules:
            self.assertTrue(set(surfaces[0]) & set(rules["first_surface_in"]), ids)
        if "first_any" in rules:
            self.assertIn(ids[0] if ids else None, rules["first_any"], ids)
        for group in rules.get("groups", []):
            self.assertTrue(set(group) & set(ids), "none of %s in %s" % (group, ids))
        if "frameworks" in rules:
            for p in entries:
                self.assertTrue(frameworks.fit(p.get("frameworks") or [], rules["frameworks"])[0], "%s is not usable with %s" % (p["id"], rules["frameworks"]))
        if rules.get("no_webgl"):
            for p in entries:
                self.assertFalse(retrieval.uses_webgl(p), p["id"])
        if "max_per_source" in rules:
            counts = {}
            for p in entries:
                for source in p.get("source_ids") or []:
                    counts[source] = counts.get(source, 0) + 1
            self.assertLessEqual(max(counts.values(), default=0), rules["max_per_source"], ids)

    def test_ranking_is_deterministic(self):
        for brief in ("music festival, loud psychedelic", "kids learning app", "crypto trading"):
            self.assertEqual(self.recommend(brief), self.recommend(brief))


class MetadataTests(RealCatalog):
    def styles(self):
        return [p for p in self.patterns.values() if p["category"] == "design-style"]

    def test_every_style_states_where_it_fits_and_where_it_does_not(self):
        for p in self.styles():
            with self.subTest(style=p["id"]):
                fit = p.get("fit") or {}
                self.assertTrue(fit.get("avoid_for"), "no avoid_for")
                self.assertTrue(fit.get("domains") or fit.get("moods"), "no domains or moods")
                for key in ("variance", "density", "motion"):
                    low, high = fit[key]
                    self.assertLessEqual(low, high, key)
                for key in ("domains", "moods", "audiences", "surfaces"):
                    self.assertFalse(set(fit.get(key, [])) & set(fit["avoid_for"]), "%s both wanted and avoided" % key)

    def test_stated_motion_range_agrees_with_the_accessibility_level(self):
        for p in self.styles():
            level = p["accessibility"]["motion"]
            low, high = p["fit"]["motion"]
            if level in ("none", "subtle"):
                self.assertLessEqual(low, 3, p["id"])
            if level == "intense":
                self.assertGreaterEqual(high, 8, p["id"])

    def test_every_implementation_pattern_states_its_surfaces(self):
        for p in self.patterns.values():
            if p["category"] != "design-style":
                self.assertTrue((p.get("fit") or {}).get("surfaces"), p["id"])

    def test_every_kind_of_site_has_something_typical_to_offer(self):
        for domain, words in brief_words.DOMAIN_WORDS.items():
            with self.subTest(domain=domain):
                rec = self.recommend("website, %s" % words.split("|")[0])
                self.assertIn(domain, rec["intent"]["domains"])
                self.assertTrue(rec["patterns"])

    def test_design_style_category_holds_only_styles(self):
        for p in self.styles():
            self.assertTrue(p["id"].startswith("style-"), "%s is listed as a design style" % p["id"])
        self.assertEqual(self.patterns["astryx-theme-presets"]["category"], "design-system")

    def test_schema_terms_and_vocabulary_are_the_same_lists(self):
        schema = json.loads((ROOT / "catalog" / "schemas" / "patterns.schema.json").read_text(encoding="utf-8"))["definitions"]
        terms = lambda name: set(schema[name]["items"]["enum"])  # noqa: E731
        self.assertEqual(terms("domain_terms"), set(brief_words.DOMAIN_WORDS))
        self.assertEqual(terms("mood_terms"), set(brief_words.MOOD_WORDS))
        self.assertEqual(terms("audience_terms"), set(brief_words.AUDIENCE_WORDS))
        self.assertEqual(terms("surface_terms"), set(brief_words.SURFACE_WORDS))
        self.assertEqual(terms("avoid_terms"), set(brief_words.DOMAIN_WORDS) | set(brief_words.MOOD_WORDS) | set(brief_words.AUDIENCE_WORDS) | set(brief_words.SURFACE_WORDS) | {"accessible"})
        for surfaces in brief_words.DOMAIN_SURFACES.values():
            self.assertTrue(set(surfaces) <= set(brief_words.SURFACE_WORDS))
        self.assertEqual(set(brief_words.DOMAIN_SURFACES), set(brief_words.DOMAIN_WORDS))


class IntentTests(unittest.TestCase):
    def test_industry_audience_and_mood_words(self):
        intent = reading.extract_intent("Attorneys wanting a serene, trustworthy website for senior clients")
        self.assertEqual(intent.domains, ["law"])
        self.assertEqual(intent.moods, ["calm", "trustworthy"])
        self.assertEqual(intent.audiences, ["older-adults"])
        self.assertIn("accessible", intent.constraints)
        self.assertTrue(intent.restrained)

    def test_phrases_and_compounds(self):
        self.assertEqual(reading.extract_intent("long-form reading").surfaces, [])  # not a form
        self.assertNotIn("culture", reading.extract_intent("art deco bar").domains)
        self.assertEqual(reading.extract_intent("public sector e-commerce").domains, ["government", "ecommerce"])

    def test_negation(self):
        intent = reading.extract_intent("minimal shop, no 3d or animation, not playful")
        self.assertNotIn("3d", intent.surfaces)
        self.assertNotIn("motion", intent.surfaces)
        self.assertNotIn("playful", intent.moods)
        self.assertIn("playful", intent.negated_terms)
        self.assertTrue({"no-webgl", "no-motion"} <= set(intent.constraints))
        self.assertNotIn("playful", intent.tokens)

    def test_contractions_and_verbs_between_the_negator_and_the_thing(self):
        for brief, word in (("saas landing, don't use glassmorphism", "glassmorphism"), ("we don\u2019t want animation", "animation"),
                            ("it doesnt need any 3d", "3d"), ("we do not want to add parallax", "parallax"), ("a site that isn't playful", "playful"),
                            ("never include gradients", "gradient"), ("you shouldn't be using a cursor effect", "cursor")):
            with self.subTest(brief=brief):
                intent = reading.extract_intent(brief)
                self.assertIn(word, intent.negated)
                self.assertNotIn(word, intent.tokens)
        self.assertIn("no-motion", reading.extract_intent("we don't want animation on our law firm site").constraints)
        self.assertEqual(reading.extract_intent("don't use react").frameworks, ["javascript"])
        self.assertIn("software", reading.extract_intent("no-code saas").domains)
        self.assertEqual(reading.extract_intent("no-code saas").negated, [])

    def test_a_negated_phrase_is_negated_whole(self):
        for brief, words in (("portfolio without liquid glass", ("liquid", "glass")), ("no scroll jacking", ("scroll", "jacking")),
                             ("don't want dark mode", ("dark",))):
            with self.subTest(brief=brief):
                intent = reading.extract_intent(brief)
                self.assertIn(words, intent.negated_phrases)
                self.assertFalse(set(words) & set(intent.tokens))

    def test_a_question_or_a_complaint_rules_nothing_out(self):
        for brief, wanted in (("can't the toast stay longer?", "toast"), ("why won't the drawer open on mobile", "drawer"),
                              ("why aren't the cards stacking on scroll", "stacking"), ("why isn't the view transition firing?", "transition"),
                              ("the cards aren't stacking on scroll", "stacking"), ("isn't the drawer supposed to close?", "drawer"),
                              ("how come the carousel doesn't snap", "carousel"), ("why not use glassmorphism", "glassmorphism"),
                              ("my page transition won't fire", "transition"), ("why is there no animation on my cards", "animation"),
                              ("the logo won't animate", "animate")):
            with self.subTest(brief=brief):
                intent = reading.extract_intent(brief)
                self.assertEqual((intent.negated, intent.constraints), ([], []))
                self.assertIn(wanted, intent.tokens)
        for brief in ("why isn't react rendering my drawer", "why can't react animate this list", "can't react handle this?"):
            with self.subTest(brief=brief):
                self.assertEqual(reading.extract_intent(brief).frameworks, ["react"])

    def test_something_missing_that_is_asked_for_is_not_ruled_out(self):
        for brief, wanted in (("we don't have a dark mode yet, add one", "dark"), ("our app doesn't have page transitions, add them", "transition"),
                              ("there's no loading skeleton, add it", "skeleton"), ("the site does not have a command palette and users want it", "palette"),
                              ("our docs have no search, we need one", "search")):
            with self.subTest(brief=brief):
                intent = reading.extract_intent(brief)
                self.assertEqual(intent.negated, [])
                self.assertIn(wanted, intent.tokens)

    def test_contractions_leave_no_stray_words(self):
        for brief in ("can't the toast stay longer?", "why won't the drawer open", "cant the toast stay longer", "isnt the drawer supposed to close?"):
            with self.subTest(brief=brief):
                intent = reading.extract_intent(brief)
                self.assertFalse({"ca", "wo", "not", "cant", "isnt"} & set(intent.tokens))
                self.assertEqual(intent.negated, [])

    def test_preferences_still_rule_out_in_questions_and_next_to_requests(self):
        for brief, word in (("there is no need for animation, build it with css", "animation"), ("can you build a landing page that doesn't use 3d?", "3d"),
                            ("why is it slow? don't add parallax to it", "parallax"), ("can't we avoid gradients?", "gradient"),
                            ("we don't have any 3d assets", "3d"), ("don't scroll-jack, add it below", "scroll"),
                            ("we won't animate anything", "animate"), ("a site with no 3d, build it with css", "3d"),
                            ("we don't have animation skills, build it with css", "animation"), ("we have no parallax and don't include it", "parallax"),

                            ("do not add a modal, we want a page", "modal"), ("we do not use 3d", "3d")):
            with self.subTest(brief=brief):
                self.assertIn(word, reading.extract_intent(brief).negated)

    def test_stopwords_only_means_nothing(self):
        intent = reading.extract_intent("the a of")
        self.assertEqual((intent.tokens, intent.domains, intent.moods, intent.surfaces), ([], [], [], []))

    def test_a_fixed_phrase_does_not_hide_the_mood_it_names(self):
        intent = reading.extract_intent("old school barbershop")
        self.assertEqual((intent.moods, intent.domains), (["retro"], ["craft"]))
        self.assertIn("publishing", reading.extract_intent("long-form essays").domains)

    def test_eight_bit_and_accents(self):
        self.assertIn("8bit", textutil.tokenize("8-bit sprites"))
        self.assertEqual(textutil.tokenize("Café déco"), ["cafe", "deco"])


    def test_a_long_repetitive_brief_is_read_in_linear_time(self):
        brief = "why " * 25000 + "we have no " * 10000
        start = time.perf_counter()
        brief_text.ruling_text(brief)
        self.assertLess(time.perf_counter() - start, 5)


class BehaviourTests(RealCatalog):
    def test_no_confident_match_is_said_plainly(self):
        rec = self.recommend("zzz hello world")
        self.assertEqual((rec["style"]["primary"], rec["style"]["confidence"], rec["patterns"]), (None, "none", []))
        text = rc.render_text(rec, "normal", self.layout.root, self.layout.home)
        self.assertIn("no design style matched with confidence", text)
        self.assertIn("mood", text)

    def test_surface_only_brief_gets_patterns_but_no_invented_style(self):
        rec = self.recommend("signup form")
        self.assertIsNone(rec["style"]["primary"])
        self.assertTrue(rec["patterns"])
        self.assertTrue(all("form" in pattern_surfaces(self.patterns[i]) for i in self.ids(rec)[:2]))

    def test_asking_for_a_style_by_name_overrides_poor_fit_with_a_warning(self):
        rec = self.recommend("brutalist law firm")
        self.assertEqual(rec["style"]["primary"]["slug"], "brutalism")
        self.assertIn("style-brutalism was asked for by name, but it is a poor fit for law: read its cautions first", rec["notes"])

    def test_a_named_style_that_cannot_be_used_is_left_out_and_named(self):
        rec = self.recommend("memphis style music festival, no animation")
        self.assertNotIn("memphis", [s["slug"] for s in (rec["style"]["primary"], rec["style"]["supporting"]) if s])
        self.assertIn("style-memphis was asked for by name but is left out (the brief asks for no motion)", rec["notes"])
        rec = self.recommend("experimental 3d product viewer, no webgl")
        self.assertIn("style-experimental-3d was asked for by name but is left out (the brief rules out webgl)", rec["notes"])

    def test_longest_style_name_wins(self):
        self.assertEqual(self.primary("neo brutalism tool"), "neo-brutalism")

    def test_negated_things_are_left_out(self):
        rec = self.recommend("3d product viewer, no webgl")
        self.assertNotEqual((rec["style"]["primary"] or {}).get("slug"), "experimental-3d")
        for pid in self.ids(rec):
            self.assertFalse(retrieval.uses_webgl(self.patterns[pid]), pid)
        self.assertNotEqual(self.primary("music festival, not playful"), "memphis")

    def test_a_style_or_technique_ruled_out_by_name_is_not_recommended(self):
        for brief, ruled_out in (("saas landing, don't use glassmorphism", {"glassmorphism"}), ("portfolio without liquid glass", {"liquid", "glass"}),
                                 ("product landing page, no gradients please", {"gradient"}), ("we don't want animation on our law firm site", {"animation"})):
            with self.subTest(brief=brief):
                rec = self.recommend(brief)
                for style in (rec["style"]["primary"], rec["style"]["supporting"]):
                    if style:
                        self.assertFalse(ruled_out <= set(textutil.tokenize(style["slug"] + " " + " ".join(self.patterns[style["id"]]["tags"]))), style["slug"])
                self.assertTrue(rec["patterns"])
                for pid in self.ids(rec):
                    pattern = self.patterns[pid]
                    words = set(textutil.tokenize(" ".join([pid, pattern["title"], pattern["category"]] + pattern["tags"])))
                    self.assertFalse(ruled_out <= words, pid)

    def test_questions_and_requests_for_missing_things_find_their_patterns(self):
        for brief, pid in (("can't the toast stay longer?", "sonner-toast-feedback"), ("why won't the drawer open on mobile", "swipe-drawer"),
                           ("why aren't the cards stacking on scroll", "fancy-stacking-cards"), ("why isn't the view transition firing?", "view-transition"),
                           ("we don't have a dark mode yet, add one", "light-dark"), ("our app doesn't have page transitions, add them", "transition"),
                           ("the site does not have a command palette and users want it", "command")):
            with self.subTest(brief=brief):
                self.assertTrue([i for i in self.ids(self.recommend(brief)) if pid in i], self.ids(self.recommend(brief)))

    def test_what_was_ruled_out_is_said(self):
        rec = self.recommend("saas landing, don't use glassmorphism")
        self.assertIn("not glassmorphism (brief)", rec["understood"])

    def test_an_empty_answer_says_why(self):
        for brief, why in (("zzz hello world", "zzz"), ("no animation", "animation"), ("!!!", "no words")):
            with self.subTest(brief=brief):
                rec = self.recommend(brief)
                self.assertEqual((rec["style"]["primary"], rec["patterns"]), (None, []))
                notes = [n for n in rec["notes"] if n.startswith("no matches")]
                self.assertTrue(notes and why in notes[0], rec["notes"])
        rec = self.recommend("signup form", max_gpu="none", frameworks=["angular"])
        if not rec["patterns"]:
            self.assertTrue([n for n in rec["notes"] if n.startswith("no matches")], rec["notes"])

    def test_keyword_collisions_are_not_recommendations(self):
        self.assertNotIn("has-parent-state", self.ids(self.recommend("kindergarten parent portal")))  # parents, not parent elements
        food = self.ids(self.recommend("restaurant menu page for phones"))  # a list of dishes, not a navigation menu
        self.assertFalse([i for i in food if self.patterns[i]["category"] == "navigation"], food)
        game = self.ids(self.recommend("video game studio teaser site with WebGL"))
        self.assertNotIn("logo-video-export", game)  # nothing is being exported, and "video" is the game's
        self.assertIn("3d", reading.extract_intent("teaser with WebGL").surfaces)
        dating = self.recommend("dating app for seniors")
        self.assertFalse([i for i in self.ids(dating) if self.patterns[i]["category"] == "workflow"], self.ids(dating))
        # the words still count where they mean what the pattern means, and a brief of one word is a request for it
        self.assertIn("has-parent-state", self.ids(self.recommend("parent")))
        self.assertIn("popover-menu-starting-style", self.ids(self.recommend("dropdown menu for a restaurant site")))
        self.assertEqual(reading.extract_intent("restaurant site with a mobile navigation menu").surfaces[0], "navigation")

    def test_cursor_effects_appear_only_when_asked_for(self):
        self.assertTrue(any(self.patterns[i]["category"] == "cursor" for i in self.ids(self.recommend("cursor trail for a playful portfolio"))))
        for brief in ("playful portfolio", "bold agency site", "fun festival"):
            self.assertFalse([i for i in self.ids(self.recommend(brief)) if self.patterns[i]["category"] == "cursor"], brief)

    def test_fallback_is_never_a_process_checklist(self):
        for brief in ("playful 3d product showcase", "liquid glass hero for a fintech"):
            alternative = (self.recommend(brief)["fallback"] or {}).get("alternative")
            if alternative:
                self.assertNotIn("review", pattern_surfaces(self.patterns[alternative["id"]]), brief)

    def test_a_3d_first_style_needs_a_3d_or_immersive_brief(self):
        self.assertNotEqual(self.primary("hardware online store"), "experimental-3d")
        self.assertEqual(self.primary("hardware product configurator, 3d"), "experimental-3d")

    def test_without_a_mood_the_familiar_style_wins_over_the_experimental_one(self):
        rec = self.recommend("university website")
        self.assertLessEqual(sum(self.patterns[rec["style"]["primary"]["id"]]["fit"]["variance"]) / 2, 5)
        # the penalty is not applied once a mood is asked for
        self.assertNotIn("no mood stated", " ".join(self.recommend("loud university website")["style"]["primary"]["why"]))

    def test_one_word_out_of_a_title_is_not_a_reason_to_show_a_pattern(self):
        # "weekly readings" is not a reading progress bar, and a list of services is not a list animation
        for brief in ("kennel weekly readings", "kennel website with opening hours and a list of services", "a page listing our team members"):
            self.assertEqual(self.ids(self.recommend(brief)), [], brief)
        for brief in ("bookshop weekly readings", "plumber website with opening hours and a list of services"):  # only what such a site usually needs
            self.assertEqual({p["match"] for p in self.recommend(brief)["patterns"]}, {"domain"}, brief)
        # the same word beside what it describes, or a word that is one of the pattern's own keywords, still counts
        self.assertEqual(self.ids(self.recommend("reading progress bar for long blog articles"))[0], "css-scroll-progress-bar")
        self.assertIn("accordion-interpolate-size", self.ids(self.recommend("accordion")))
        self.assertIn("sonner-toast-feedback", self.ids(self.recommend("toast")))
        # "animate" asks for motion, so it is not one stray word among unknown ones
        self.assertIn("motion-presence-exit", self.ids(self.recommend("animate list items when they are added or removed")))

    def test_hero_alone_does_not_answer_a_brief_about_things_the_catalog_does_not_know(self):
        brief = ("a landing page for a neighbourhood bookshop in Lisbon: weekly readings, a hero with the next event, "
                 "a list of new arrivals, visit info")
        rec = self.recommend(brief)
        for pattern in rec["patterns"]:
            self.assertEqual(pattern["match"], "domain", pattern)  # only plain defaults for the domain, nothing on the word "hero"
            self.assertFalse([w for w in pattern["why"] if w.startswith(("words:", "surface:"))], pattern)
        self.assertTrue(any("generic word" in n for n in rec["notes"]), rec["notes"])
        short = self.recommend("plumbing company in Leeds with opening hours, testimonials and a hero")
        self.assertFalse([p for p in short["patterns"] if "surface:hero" in p["why"]], self.ids(short))

    def test_a_focused_hero_brief_still_gets_hero_patterns(self):
        for brief in ("hero for a climate tech startup", "a hero for a reusable water bottle brand", "a bookshop landing page with a hero"):
            rec = self.recommend(brief)
            self.assertGreaterEqual(len(rec["patterns"]), 2, brief)
            self.assertIn("hero", pattern_surfaces(self.patterns[self.ids(rec)[0]]), brief)

    def test_one_shared_word_is_too_weak_for_a_decorative_effect(self):
        for brief in ("university admissions portal", "portal for tenants"):
            self.assertNotIn("vengeance-ui-cursor-image-trails", self.ids(self.recommend(brief)), brief)

    def test_process_checklists_are_not_used_as_padding(self):
        for brief in ("skincare brand, clean and premium", "note taking app, focused and quiet"):
            shown = self.ids(self.recommend(brief))
            self.assertFalse([p for p in shown if "review" in pattern_surfaces(self.patterns[p])], brief)

    def test_what_nobody_asked_for_must_fit_any_page(self):
        """Without a framework, a default may need none: no React component for a bakery that said nothing about React."""
        for brief in ("bakery, warm", "small law firm, serious", "hotel by the sea, elegant", "band website, loud"):
            shown = self.ids(self.recommend(brief))
            self.assertTrue(shown, brief)
            for pattern in shown:
                self.assertTrue(frameworks.AGNOSTIC & set(self.patterns[pattern]["frameworks"]), (brief, pattern))
        named = self.ids(self.recommend("bakery, warm, built with react"))
        self.assertNotEqual(named, self.ids(self.recommend("bakery, warm")))

    def test_avoid_takes_the_names_of_libraries_and_of_single_entries(self):
        def libraries(brief, *avoid):
            rec = self.recommend(brief, avoid=avoid, limit=8)
            return {name for p in rec["patterns"] for name in self.patterns[p["id"]]["dependencies"] + self.patterns[p["id"]]["source_ids"]}, self.ids(rec)

        brief = "interactive 3d product viewer with webgl, react"
        self.assertIn("three", libraries(brief)[0])
        for name in ("three.js", "threejs", "three"):
            self.assertNotIn("three", libraries(brief, name)[0], name)
        self.assertIn("gsap", libraries("text reveal animation with gsap")[0])
        for name in ("gsap", "GSAP"):
            self.assertNotIn("gsap", libraries("text reveal animation", name)[0], name)
        self.assertNotIn("magicui", libraries("logo wall marquee, react", "magic ui")[0])
        self.assertTrue(any("react" in self.patterns[p]["frameworks"] for p in libraries("animated text in react", "react-three-fiber")[1]))
        all_of_them = libraries("logo wall marquee, react")[1]
        one_less = libraries("logo wall marquee, react", all_of_them[0])[1]
        self.assertNotIn(all_of_them[0], one_less)
        self.assertTrue(set(all_of_them[1:]) <= set(one_less))

    def test_what_is_refused_shows_up_nowhere(self):
        rec = self.recommend("portfolio of an illustrator, playful", avoid=["neo-brutalism", "animations", "carousels"])
        self.assertNotIn("neo-brutalism", rec["style"]["primary"]["pairs_well_with"])
        self.assertFalse([p for p in rec["patterns"] if p["motion"] not in ("none", "subtle")])
        self.assertIn("carousels", " ".join(rec["understood"]))

    def test_what_is_only_mentioned_is_left_out_and_said_back(self):
        rec = self.recommend("museum site, calm. The last agency suggested parallax and a custom cursor")
        self.assertFalse({"parallax", "cursor"} & {word for p in rec["patterns"] for word in p["id"].split("-")})
        note = next(n for n in rec["notes"] if "without clearly asking for it" in n)
        self.assertIn('--avoid "parallax, cursor"', note)
        self.assertNotIn("wants", " ".join(rec["understood"]))
        self.assertIn("wants parallax, cursor (brief)", self.recommend("museum site, calm, with parallax and a custom cursor")["understood"])

    def test_a_list_of_goods_is_no_product_page(self):
        shown = self.ids(self.recommend("admin dashboard for our products, orders and customers"))
        self.assertFalse([p for p in shown if "configurator" in p or "viewer" in p], shown)

    def test_why_names_the_signals(self):
        rec = self.recommend("law firm website, trustworthy and conservative")
        why = " ".join(rec["style"]["primary"]["why"])
        self.assertIn("domain:law", why)
        self.assertIn("mood:trustworthy", why)
        self.assertTrue(all(p["why"] for p in rec["patterns"]))
        self.assertEqual(rec["intent"]["domains"], ["law"])
        plain = rc.render_text(rec, "normal", self.layout.root, self.layout.home)
        explained = rc.render_text(rec, "normal", self.layout.root, self.layout.home, explain=True)
        self.assertNotIn("why:", plain)
        self.assertIn("why: ", explained)
        for detail in ("brief", "full"):
            self.assertIn("why: ", rc.render_text(rec, detail, self.layout.root, self.layout.home, explain=True))

    def test_explain_flag(self):
        code, out, err = helpers.call_main(rc.main, ["kids learning app", "--explain", "--home", str(self.tmp / "h"), "--project", str(self.project)])
        self.assertEqual(code, 0, err)
        self.assertIn("why: ", out)


class DialTests(RealCatalog):
    def dials(self, rec):
        return rec["filters"]["dials"]

    def test_built_in_defaults_do_not_count(self):
        rec = self.recommend("portfolio")
        self.assertFalse(any(d["applied"] for d in self.dials(rec).values()))
        self.assertNotIn("(config)", rc.render_text(rec, "normal", self.layout.root, self.layout.home))

    def test_configured_dials_are_reported(self):
        rec = self.recommend("portfolio", "motion_intensity: 2\n")
        self.assertEqual((self.dials(rec)["motion_intensity"]["applied"], self.dials(rec)["motion_intensity"]["origin"]), (True, "project"))
        self.assertFalse(self.dials(rec)["design_variance"]["applied"])
        for detail in ("brief", "normal", "full"):
            self.assertIn("motion_intensity=2", rc.render_text(rec, detail, self.layout.root, self.layout.home))

    def test_low_motion_intensity_removes_moving_patterns(self):
        moving = lambda rec: [p["id"] for p in rec["patterns"] if p["motion"] in ("moderate", "intense")]  # noqa: E731
        self.assertTrue(moving(self.recommend("editorial scroll storytelling")))
        self.assertEqual(moving(self.recommend("editorial scroll storytelling", "motion_intensity: 2\n")), [])
        self.assertEqual([p["id"] for p in self.recommend("editorial scroll storytelling", "motion_intensity: 3\n")["patterns"] if p["motion"] == "intense"], [])

    def test_low_motion_intensity_prefers_calmer_styles(self):
        brief = "music festival, loud psychedelic"
        before = self.patterns["style-" + self.primary(brief)]["fit"]["motion"]
        after = self.patterns["style-" + self.primary(brief, "motion_intensity: 1\n")]["fit"]["motion"]
        self.assertLess(after[0], before[0])

    def test_design_variance_moves_between_familiar_and_experimental(self):
        familiar = self.patterns["style-" + self.primary("portfolio", "design_variance: 1\n")]["fit"]["variance"]
        experimental = self.patterns["style-" + self.primary("portfolio", "design_variance: 10\n")]["fit"]["variance"]
        self.assertLess(sum(familiar), sum(experimental))

    def test_visual_density_prefers_dense_or_airy_styles(self):
        airy = self.patterns["style-" + self.primary("portfolio", "visual_density: 1\n")]["fit"]["density"]
        dense = self.patterns["style-" + self.primary("portfolio", "visual_density: 10\n")]["fit"]["density"]
        self.assertLess(sum(airy), sum(dense))

    def test_dial_changes_are_explained(self):
        rec = self.recommend("music festival, loud psychedelic", "motion_intensity: 3\n")
        styles = [s for s in (rec["style"]["primary"], rec["style"]["supporting"]) if s]
        why = " ".join(w for s in styles for w in s["why"]) + " ".join(w for p in rec["patterns"] for w in p["why"])
        self.assertIn("motion_intensity 3", why)


class SearchFitTests(RealCatalog):
    def test_search_finds_styles_by_where_they_fit_not_by_where_they_do_not(self):
        import search_patterns as sp
        code, out, err = helpers.call_main(sp.main, ["wedding", "--json", "--home", str(self.tmp / "h")])
        self.assertEqual(code, 0, err)
        ids = [r["id"] for r in json.loads(out)["results"]]
        self.assertIn("style-art-deco", ids)
        self.assertNotIn("style-product-led-saas", ids)  # lists wedding under avoid_for


if __name__ == "__main__":
    unittest.main()
