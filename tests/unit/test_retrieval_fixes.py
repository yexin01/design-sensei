"""Regression tests for `recommend` and `search`: each case is a brief or command that once went wrong (the reading of a brief: test_brief)."""

import json
import re
import time
import unittest

from tests import helpers
from tests.unit.test_read_doc import fixture
from tests.unit.test_relevance import ROOT, RealCatalog
import read_doc as rd
import recommend as rc
import search_patterns as sp
from dslib import retrieval


class Briefs(RealCatalog):
    def styles(self, rec):
        return [s["slug"] for s in (rec["style"]["primary"], rec["style"]["supporting"]) if s]

    def webgl(self, rec):
        return [i for i in self.ids(rec) if retrieval.uses_webgl(self.patterns[i])]


class StyleNameTests(Briefs):
    def test_an_ordinary_word_does_not_name_a_style(self):
        cases = [
            ("apartment rental: find a flat in London", "flat-design"), ("Chrome extension landing page", "liquid-materials"),
            ("law firm in Memphis, Tennessee", "memphis"), ("airport terminal wayfinding", "dark-technical-developer-tools"),
            ("glass vases", "glassmorphism"), ("clay mugs", "claymorphism"), ("organic grain farm", "grain-and-texture"),
            ("outline of services", "line-art-outline"), ("Gatsby site for a dentist", "art-deco"), ("pixel perfect design", "pixel-art-8bit"),
        ]
        for brief, style in cases:
            with self.subTest(brief=brief):
                rec = self.recommend(brief)
                self.assertNotIn(style, self.styles(rec))
                self.assertNotIn("asked for by name", " ".join(rec["notes"]))

    def test_a_style_taken_from_the_brief_is_said_back(self):
        self.assertIn("style brutalist, named in the brief", self.recommend("a brutalist site for a bakery")["understood"])
        rec = self.recommend("our current site is brutalist and we want something warmer, bakery")  # what there is, not what is wanted
        self.assertEqual((rec["understood"], "brutalism" in self.styles(rec)), (["for food (brief)", "mood warm (brief)"], False))
        self.assertIn("the brief mentions brutalist without clearly asking for it", " ".join(rec["notes"]))
        self.assertNotIn("named in the brief", " ".join(self.recommend("a flat in London, bakery")["understood"]))

    def test_the_same_word_next_to_style_does(self):
        self.assertEqual(self.primary("poster site in a memphis style"), "memphis")
        self.assertEqual(self.primary("a glass style dashboard"), "glassmorphism")

    def test_a_refused_style_never_wins(self):
        cases = [
            ("cozy farming game website, nothing neon, nothing cyberpunk", "cyberpunk"), ("a law firm; brutalism is out", "brutalism"),
            ("we hate brutalism", "brutalism"), ("neo-brutalism? absolutely not", "neo-brutalism"), ("nothing brutalist please", "brutalism"),
            ("glassmorphism is out. analytics dashboard", "glassmorphism"), ("anything but brutalism, we are a law firm", "brutalism"),
            ("less glassmorphism, more editorial. magazine site", "glassmorphism"), ("glassmorphism is overdone, use something else for our dashboard", "glassmorphism"),
            ("move away from brutalism to something calmer, museum site", "brutalism"), ("please avoid: gradients, glass, neon. dental clinic", "glassmorphism"),
        ]
        for brief, style in cases:
            with self.subTest(brief=brief):
                self.assertNotIn(style, self.styles(self.recommend(brief)))


class NegationTests(Briefs):
    def test_ways_of_refusing_webgl(self):
        for brief in ("3d product viewer. webgl is not allowed", "3d hero for a startup, webgl is forbidden", "no gradients, animations or 3d",
                      "landing page for our 3d printer, skip the 3d", "WebGL: no. product page"):
            with self.subTest(brief=brief):
                rec = self.recommend(brief)
                self.assertTrue(rec["filters"]["no_webgl"])
                self.assertEqual(self.webgl(rec), [])
                self.assertNotIn("experimental-3d", self.styles(rec))
                self.assertIn("no WebGL (brief)", rec["understood"])

    def test_the_understood_line_says_how_motion_was_read(self):
        both = self.recommend("no animation please, but add a scroll driven story with lots of motion")
        self.assertIn("motion none (brief, which also asks for motion)", both["understood"])
        rec = self.recommend("portfolio, nothing that moves")
        self.assertEqual([p["id"] for p in rec["patterns"] if p["motion"] in ("moderate", "intense")], [])

    def test_asking_for_little_motion_leaves_out_moving_pieces(self):
        rec = self.recommend("no animations except a gentle fade on the hero, for a dental clinic")
        self.assertEqual([p["id"] for p in rec["patterns"] if p["motion"] in ("moderate", "intense")], [])

    def test_no_stock_photos_does_not_refuse_galleries(self):
        rec = self.recommend("photographer portfolio with image galleries, no stock photos")
        self.assertIn("photography", rec["intent"]["domains"])
        self.assertTrue([i for i in self.ids(rec) if "galler" in i or "carousel" in i], self.ids(rec))

    def test_mentioning_reduced_motion_keeps_motion(self):
        rec = self.recommend("scroll-driven product story with rich animation that respects prefers-reduced-motion")
        self.assertIn("motion high (brief)", rec["understood"])
        self.assertTrue(rec["filters"]["reduced_motion_safe"])
        self.assertIn("motion-scroll-linked-progress", self.ids(rec))
        self.assertEqual(rec["style"]["primary"]["slug"], "motion-led-storytelling")



class ReadingTests(Briefs):
    def test_capitals_change_nothing(self):
        self.assertEqual(self.primary("3D product viewer"), self.primary("3d product viewer"))

    def test_the_number_three_is_not_the_library(self):
        for brief in ("we have three pricing plans", "a dental practice with three dentists"):
            with self.subTest(brief=brief):
                rec = self.recommend(brief)
                self.assertEqual(self.webgl(rec), [])
                self.assertNotIn("experimental-3d", self.styles(rec))

    def test_health_and_age_needs_shape_the_ranking(self):
        rec = self.recommend("3d hero for people with vestibular disorders, motion makes them sick")
        self.assertNotIn("experimental-3d", self.styles(rec))
        self.assertEqual([p["id"] for p in rec["patterns"] if p["gpu_intensity"] == "high"], [])
        self.assertEqual(self.primary("app for pensioners"), "swiss-international-typographic")

    def test_an_incidental_domain_word_does_not_take_over(self):
        for brief, style in (("dental practice website, simple enough that we can maintain it without an expensive developer", "dark-technical-developer-tools"),
                             ("dentist website. we have a car park and a blog", "editorial"),
                             ("bakery website, our developer friend will set it up", "pixel-art-8bit")):
            with self.subTest(brief=brief):
                self.assertNotIn(style, self.styles(self.recommend(brief)))

    def test_the_site_named_in_the_brief_is_what_the_thing_is(self):
        rec = self.recommend("documentation site for an open source library")
        self.assertEqual(rec["style"]["primary"]["slug"], "swiss-international-typographic")

    def test_how_a_brief_is_phrased_earns_no_pattern(self):
        rec = self.recommend("fade in sections as the visitor scrolls, plain css")
        self.assertNotIn("liquid-glass-css-fallback", [p["id"] for p in rec["patterns"]])

    def test_scroll_storytelling_names_the_motion_led_style(self):
        self.assertEqual(self.recommend("editorial scroll storytelling")["style"]["primary"]["slug"], "motion-led-storytelling")

    def test_refused_things_are_said_back(self):
        self.assertIn("not popup (brief)", self.recommend("shop page, no pop-ups")["understood"])

    def test_an_animation_studio_gets_patterns(self):
        self.assertTrue(self.recommend("stop-motion animation studio")["patterns"])

    def test_a_compound_with_a_cue_still_gets_a_recommendation(self):
        rec = self.recommend("no-nonsense accounting firm")
        self.assertTrue(rec["style"]["primary"] and rec["patterns"])
        self.assertIsNotNone(self.recommend("restaurant site, no food photography")["style"]["primary"])

    def test_an_everyday_word_earns_no_visual_treatment(self):
        rec = self.recommend("a shop for glass vases, warm and handmade")
        self.assertEqual([i for i in self.ids(rec) if "glass" in i or "blur" in i], [])
        self.assertIn("cjk-typography-basics", self.ids(self.recommend("japanese localisation of our landing page")))

    def test_refusing_libraries_limits_the_dependencies(self):
        rec = self.recommend("SaaS pricing page, don't use any libraries")
        self.assertIn("dependencies none (brief)", rec["understood"])
        self.assertEqual(rec["patterns"][0]["dependencies"], [])

    def test_platforms_the_toolkit_cannot_build_for_are_said(self):
        for brief in ("email template for Outlook", "physical business card for print", "Flutter gym app", "PDF template for invoices"):
            with self.subTest(brief=brief):
                rec = self.recommend(brief)
                self.assertEqual(rec["patterns"], [])
                self.assertIn("out of scope", " ".join(rec["notes"]))

    def test_one_everyday_word_earns_no_pattern(self):
        for brief in ("website for a family dentist", "school groups visit our museum",
                      "website for a family dentist, calm and reassuring, patients book appointments online"):
            with self.subTest(brief=brief):
                self.assertNotEqual(self.ids(self.recommend(brief))[0], "astryx-button-family")
        for brief in ("during", "something", "up"):
            with self.subTest(brief=brief):
                self.assertEqual(self.recommend(brief)["patterns"], [])

    def test_a_generic_surface_alone_asks_for_one_detail(self):
        rec = self.recommend("landing page")
        self.assertEqual(rec["patterns"], [])
        self.assertIn("Add one detail", " ".join(rec["notes"]))


class OptionTests(Briefs):
    def test_every_pattern_that_needs_a_renderer_counts_as_webgl(self):
        renderers = {"three", "ogl", "cobe", "vgpu", "shaders", "@react-three/fiber", "@react-three/drei", "@react-three/postprocessing", "@react-three/uikit",
                     "@google/model-viewer", "@shadergradient/react", "@shadergradient/vue", "@paper-design/shaders-react", "@sparkjsdev/spark",
                     "@tresjs/core", "@threlte/core"}
        for pid, p in self.patterns.items():
            if renderers & set(p.get("dependencies") or []):
                self.assertTrue(retrieval.uses_webgl(p), pid)
        rec = self.recommend("3d product viewer", no_webgl=True)
        self.assertEqual(self.webgl(rec), [])
        self.assertIn("no WebGL (flag)", rec["understood"])

    def test_dependency_limits(self):
        rec = self.recommend("animated hero headline", allowed_deps=["none"])
        self.assertEqual(rec["patterns"][0]["dependencies"], [])
        self.assertIn('did you mean "none"?', " ".join(self.recommend("animated hero headline", allowed_deps=["nonee"])["notes"]))

    def test_the_framework_is_read_from_package_json(self):
        (self.project / "package.json").write_text('{"dependencies": {"vue": "^3", "nuxt": "^3"}}', encoding="utf-8")
        rec = self.recommend("product page with signup form and animated hero")
        self.assertIn("framework vue (package.json)", rec["understood"])
        for p in rec["patterns"]:
            self.assertNotIn("react", p["frameworks"], p["id"])

    def test_a_style_above_the_gpu_limit_says_so(self):
        rec = self.recommend("cyberpunk game studio site", max_gpu="none")
        self.assertIn("CSS route", " ".join(rec["notes"]))

    def test_a_pasted_document_is_read_only_at_its_start(self):
        brief = "dentist website. " + "no motion, no 3d and nothing flashy. " * 3000
        start = time.time()
        rec = self.recommend(brief)
        self.assertLess(time.time() - start, 3)
        self.assertIn("only the first 10000 characters", " ".join(rec["notes"]))

    def test_a_long_brief_is_clipped_in_the_echo(self):
        rec = self.recommend("A very long brief about a dentist site. " * 2000)
        first = rc.render_text(rec, "normal", self.layout.root, self.layout.home).split("\n")[1]
        self.assertLess(len(first), 200)


class PrecedenceTests(Briefs):
    def test_flags_win_over_the_brief_and_the_brief_over_the_config(self):
        config = "preferred_frameworks: [vue]\nwebgl_enabled: false\n"
        brief = "settings page built with react, with a webgl preview"
        rec = self.recommend(brief, config)
        self.assertIn("framework react (brief)", rec["understood"])
        self.assertFalse(rec["filters"]["no_webgl"])
        rec = self.recommend(brief, config, frameworks=["svelte"], no_webgl=True)
        self.assertIn("framework svelte (flag)", rec["understood"])
        self.assertIn("no WebGL (flag)", rec["understood"])
        self.assertIn("no WebGL (config)", self.recommend("settings page", config)["understood"])

    def test_an_option_wins_and_the_understood_line_shows_the_result(self):
        brief = "settings page, no react, no JavaScript, keep it light on weak hardware"
        read = " ".join(self.recommend(brief)["understood"])
        for part in ("not react (brief)", "no JavaScript (brief)", "light on the GPU (brief)"):
            self.assertIn(part, read)
        rec = self.recommend(brief, frameworks=["react"], max_gpu="high")
        self.assertIn("framework react (flag)", rec["understood"])
        self.assertIn("max GPU high (flag)", rec["understood"])
        for gone in ("not react", "no JavaScript", "light on the GPU"):
            self.assertNotIn(gone, " ".join(rec["understood"]))
        self.assertTrue([p for p in rec["patterns"] if "react" in p["frameworks"]], self.ids(rec))


class DialTests(Briefs):
    DEFAULTS = (ROOT / "skills" / "design-sensei" / "config" / "defaults.yaml").read_text(encoding="utf-8")

    def picks(self, brief, config=None):
        rec = self.recommend(brief, config)
        return self.styles(rec), self.ids(rec)

    def test_a_file_that_repeats_the_defaults_changes_nothing(self):
        for brief in ("documentation site for an open source library", "quiet meditation app, no animation", "playful 3d product showcase",
                      "ceramics studio, handmade"):
            with self.subTest(brief=brief):
                self.assertEqual(self.picks(brief, self.DEFAULTS), self.picks(brief))

    def test_one_step_from_the_default_keeps_a_clear_match(self):
        for name, value, brief in (("visual_density", 6, "ceramics studio, handmade"), ("motion_intensity", 4, "playful 3d product showcase"),
                                   ("design_variance", 5, "playful 3d product showcase")):
            with self.subTest(dial=name, brief=brief):
                self.assertEqual(self.picks(brief, "%s: %d\n" % (name, value))[0][:1], self.picks(brief)[0][:1])

    def test_one_step_of_variance_does_not_beat_a_clear_match(self):
        edited = self.DEFAULTS.replace("design_variance: 6", "design_variance: 7")  # a file from `config init`, one value changed
        self.assertNotEqual(edited, self.DEFAULTS)
        self.assertNotIn("isometric-illustration", self.picks("documentation site for an open source library", edited)[0][:1])

    def test_the_brief_overrides_the_motion_dial(self):
        rec = self.recommend("static analysis tool landing page, lots of motion", "motion_intensity: 2\n")
        self.assertFalse(rec["filters"]["dials"]["motion_intensity"]["applied"])


class SearchCommandTests(helpers.TempDirTest):
    """The real catalog with nothing downloaded."""

    def run_search(self, *argv):
        code, out, err = helpers.call_main(sp.main, list(argv) + ["--home", str(self.tmp / "h")])
        self.assertEqual(code, 0, err)
        return out

    def results(self, *argv):
        return json.loads(self.run_search(*(argv + ("--json",))))

    def ids(self, *argv):
        return [r["id"] for r in self.results(*argv)["results"]]

    def test_no_webgl_keeps_css_patterns(self):
        self.assertIn("same-document-view-transition", self.ids("view transition", "--no-webgl"))

    def test_filters_that_cannot_apply_are_named(self):
        notes = " ".join(self.results("shader", "--scope", "all", "--category", "navigation", "--framework", "vue", "--no-webgl")["notes"])
        self.assertIn("patterns only", notes)

    def test_the_next_hint_for_a_note_can_be_read(self):
        for query in ("scroll storytelling pacing beats", "letter swap recipe"):
            with self.subTest(query=query):
                target = re.search(r"NEXT: read cheaply: `design-sensei read (\S+) --toc`", self.run_search(query, "--scope", "docs"))
                self.assertIsNotNone(target)
                code, _, err = helpers.call_main(rd.main, [target.group(1), "--toc"])
                self.assertEqual(code, 0, err)

    def test_an_exact_id_or_title_comes_first(self):
        for wanted in ("style-minimalism", "gsap-split-text-reveal", "shader-gradient-react"):
            self.assertEqual(self.ids(wanted, "--limit", "1"), [wanted])
        self.assertEqual(self.ids("Minimalism", "--limit", "1"), ["style-minimalism"])

    def test_repeated_words_neither_score_twice_nor_stall(self):
        self.assertEqual(self.results("glass")["results"], self.results("glass " * 5)["results"])
        start = time.time()
        self.run_search("glass animation " * 7500)
        self.assertLess(time.time() - start, 5)

    def test_filters_ignore_case_and_unknown_values_are_named(self):
        self.assertEqual(self.ids("--category", "Design-Style"), self.ids("--category", "design-style"))
        self.assertIn("no pattern has --category nonsense", " ".join(self.results("glass", "--category", "nonsense")["notes"]))

    def test_a_blank_query_is_not_the_whole_catalog(self):
        code, _, err = helpers.call_main(sp.main, ["   ", "--home", str(self.tmp / "h")])
        self.assertEqual(code, 2)
        self.assertIn("give a query", err)

    def test_facets_follow_the_filters_and_say_what_is_cut(self):
        everything, vue = self.run_search("--facets"), self.run_search("--facets", "--framework", "vue")
        self.assertRegex(everything, r"tags \(\d+\): .* \+\d+ more")
        self.assertNotEqual(everything, vue)

    def test_facets_count_what_the_words_find(self):
        found = {r["category"] for r in self.results("glass", "--limit", "300")["results"]}
        facets = self.results("glass", "--facets")
        self.assertEqual(set(facets["categories"]), found)
        self.assertLess(sum(facets["categories"].values()), sum(self.results("--facets")["categories"].values()))

    def test_facets_say_what_they_leave_out(self):
        self.assertIn("note: no pattern has --category nonsense (see --facets)", self.run_search("--facets", "--category", "nonsense"))
        self.assertEqual(self.results("--facets", "--scope", "docs")["notes"], ["facets count patterns only; notes and source files are not in these numbers"])
        self.assertEqual(self.results("--facets")["notes"], [])

    def test_a_filter_value_is_looked_up_in_the_whole_catalog(self):
        for argv in (("--source", "base-ui"), ("--category", "navigation"), ("--dependency", "motion"), ("--tag", "webgl")):
            with self.subTest(argv=argv):
                self.assertFalse([n for n in self.results("typography", "--scope", "docs", *argv)["notes"] if "no pattern has" in n])
        self.assertIn("no pattern has --source nonsense (see --facets)", self.results("typography", "--scope", "docs", "--source", "nonsense")["notes"])

    def test_values_of_a_fixed_list_may_have_capitals(self):
        self.assertEqual(self.ids("glass", "--license-status", "VERIFIED", "--redistribution", "Redistributable_With_Notice"),
                         self.ids("glass", "--license-status", "verified", "--redistribution", "redistributable_with_notice"))
        self.assertEqual(helpers.call_main(sp.main, ["glass", "--status", "nonsense", "--home", str(self.tmp / "h")])[0], 2)


class ContentSearchTests(helpers.TempDirTest):
    def test_one_result_is_the_ranked_one_not_a_grep_hit(self):
        layout = fixture(self.tmp)
        (layout.sources_dir / "alpha" / "src" / "a.js").write_text("// cool effect\n", encoding="utf-8")
        code, out, err = helpers.call_main(sp.main, ["cool effect", "--content", "--limit", "1", "--json", "--home", str(layout.home)], root=layout.root)
        self.assertEqual(code, 0, err)
        self.assertEqual([r["id"] for r in json.loads(out)["results"]], ["cool-effect"])


if __name__ == "__main__":
    unittest.main()
