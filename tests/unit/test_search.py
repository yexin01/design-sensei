import json
import os
import unittest

from tests import helpers
from tests.helpers import make_pattern, make_source
import search_patterns as sp
import index_sources as ix


def patterns():
    return [
        make_pattern("liquid-glass-button", title="Liquid glass button", category="liquid-glass", summary="A frosted glass button with a refractive liquid edge and hover response.",
                     tags=["glass", "liquid", "button"], source_ids=["alpha"], frameworks=["javascript", "webgl"], dependencies=["glassy"],
                     use_cases=["call to action", "hero button"], performance={"gpu_intensity": "medium", "fallback_required": True},
                     accessibility={"motion": "subtle", "reduced_motion_alternative": True}, source_paths=["alpha:src/glass.js"]),
        make_pattern("smooth-scroll", title="Smooth scroll", category="scroll", summary="Inertia based smooth scrolling that keeps native scroll semantics intact.",
                     tags=["scroll", "inertia"], source_ids=["beta"], frameworks=["react", "javascript"], dependencies=["lenis"], use_cases=["marketing site"],
                     accessibility={"motion": "moderate", "reduced_motion_alternative": False}),
        make_pattern("shader-background", title="Shader gradient background", category="background-shader", summary="Animated gradient background rendered by a fragment shader on a canvas.",
                     tags=["gradient", "shader"], source_ids=["alpha"], frameworks=["webgl", "glsl"], performance={"gpu_intensity": "high", "fallback_required": True},
                     accessibility={"motion": "moderate", "reduced_motion_alternative": True}),
        make_pattern("style-brutalism", title="Brutalism", category="design-style", summary="Raw, high contrast, grid-breaking visual style with heavy type and hard shadows.",
                     provenance="original", source_ids=[], tags=["brutalism", "raw"], frameworks=["css"]),
        make_pattern("unlicensed-effect", title="Unlicensed effect", category="cursor", summary="A cursor trail effect found in a repository that carries no license at all.",
                     tags=["cursor", "trail"], source_ids=["gamma"], frameworks=["react"]),
    ]


class SearchTests(helpers.TempDirTest):
    def setUp(self):
        super().setUp()
        sources = [make_source("alpha"), make_source("beta", license="Apache-2.0"),
                   make_source("gamma", license="NOASSERTION", license_status="not_found", redistribution_status="unresolved")]
        doc = '---\ntitle: "Glass notes"\nkind: guide\nsummary: "How frosted glass surfaces behave in interfaces."\nsource_ids: ["alpha"]\npattern_ids: ["liquid-glass-button"]\nupdated: "2026-10-09"\n---\n\n## Frosted glass\n\nBlur and refraction.\n'
        self.layout = helpers.make_toolkit(self.tmp, sources=sources, patterns=patterns(), docs={"knowledge/guides/glass.md": doc})

    def run_search(self, argv):
        code, out, err = helpers.call_main(sp.main, list(argv) + ["--home", str(self.layout.home), "--json"], root=self.layout.root)
        self.assertEqual(code, 0, err)
        return json.loads(out)["results"]

    def ids(self, argv):
        return [r["id"] for r in self.run_search(argv)]

    def test_ranking_prefers_title_and_tag_matches(self):
        ids = self.ids(["liquid glass button"])
        self.assertEqual(ids[0], "liquid-glass-button")

    def test_synonyms_expand_queries(self):
        self.assertIn("liquid-glass-button", self.ids(["frosted"]))
        self.assertIn("style-brutalism", self.ids(["brutal"]))
        self.assertIn("smooth-scroll", self.ids(["parallax"]))  # parallax -> scroll

    @unittest.skipUnless(os.name == "posix", "needs symbolic links")
    def test_content_search_does_not_follow_a_link_in_a_checkout(self):
        folder = self.layout.sources_dir / "alpha"
        folder.mkdir(parents=True)
        (folder / "own.js").write_text("zebracrossing\n", encoding="utf-8")
        (self.tmp / "private.js").write_text("zebracrossing\n", encoding="utf-8")
        os.symlink(str(self.tmp / "private.js"), str(folder / "link.js"))
        self.assertEqual(self.ids(["zebracrossing", "--content"]), ["alpha:own.js"])

    def test_stemming_matches_plurals(self):
        self.assertIn("shader-background", self.ids(["shaders"]))

    def test_filters(self):
        self.assertEqual(self.ids(["--category", "scroll", "--tag", "inertia"]), ["smooth-scroll"])
        # made for React first, then what works without a UI framework; "css" and "webgl" are parts of a page, so only what lists them
        self.assertEqual(self.ids(["--framework", "react"]), ["smooth-scroll", "unlicensed-effect", "liquid-glass-button", "shader-background", "style-brutalism"])
        self.assertEqual(self.ids(["--framework", "nextjs"])[:2], ["smooth-scroll", "unlicensed-effect"])
        self.assertNotIn("smooth-scroll", self.ids(["--framework", "vue"]))
        self.assertEqual(self.ids(["--framework", "css"]), ["style-brutalism"])
        self.assertEqual(self.ids(["--source", "beta"]), ["smooth-scroll"])
        self.assertEqual(self.ids(["--dependency", "lenis"]), ["smooth-scroll"])
        self.assertEqual(self.ids(["--use-case", "call to"]), ["liquid-glass-button"])
        self.assertEqual(self.ids(["--license-status", "not_found"]), ["unlicensed-effect"])
        self.assertEqual(self.ids(["--redistribution", "unresolved"]), ["unlicensed-effect"])
        self.assertEqual(self.ids(["--status", "recipe_available"]), [])

    def test_max_gpu_and_webgl_filters(self):
        self.assertNotIn("shader-background", self.ids(["background", "--max-gpu", "medium"]))
        self.assertIn("liquid-glass-button", self.ids(["glass", "--max-gpu", "medium"]))
        self.assertNotIn("liquid-glass-button", self.ids(["glass", "--max-gpu", "low"]))
        self.assertEqual(set(self.ids(["--webgl"])), {"liquid-glass-button", "shader-background"})
        self.assertNotIn("shader-background", self.ids(["--no-webgl", "gradient"]))

    def test_reduced_motion_safe(self):
        ids = self.ids(["--reduced-motion-safe", "--category", "scroll,liquid-glass,background-shader"])
        self.assertEqual(set(ids), {"liquid-glass-button", "shader-background"})  # smooth-scroll has moderate motion and no alternative

    def test_results_carry_license_and_reuse_guidance(self):
        by_id = {r["id"]: r for r in self.run_search(["effect"])}
        r = by_id["unlicensed-effect"]
        self.assertEqual((r["license_status"], r["redistribution_status"], r["reuse"]), ("not_found", "unresolved", "reimplement_only"))
        glass = {x["id"]: x for x in self.run_search(["glass"])}["liquid-glass-button"]
        self.assertEqual(glass["reuse"], "copy_with_attribution")
        brut = {x["id"]: x for x in self.run_search(["brutalism"])}["style-brutalism"]
        self.assertEqual(brut["reuse"], "original")

    def test_file_availability_and_download_hint(self):
        r = {x["id"]: x for x in self.run_search(["glass"])}["liquid-glass-button"]
        self.assertFalse(r["files"][0]["present"])
        self.assertEqual(r["missing_sources"], ["alpha"])
        (self.layout.sources_dir / "alpha" / "src").mkdir(parents=True)
        (self.layout.sources_dir / "alpha" / "src" / "glass.js").write_text("x")
        r = {x["id"]: x for x in self.run_search(["glass"])}["liquid-glass-button"]
        self.assertTrue(r["files"][0]["present"])
        self.assertEqual(r["missing_sources"], [])
        self.assertTrue(r["files"][0]["path"].endswith("glass.js"))

    def test_scope_docs_and_text_output(self):
        results = self.run_search(["frosted", "--scope", "docs"])
        self.assertEqual(results[0]["id"], "knowledge/guides/glass.md")
        code, out, _ = helpers.call_main(sp.main, ["frosted", "--scope", "all", "--home", str(self.layout.home)], root=self.layout.root)
        self.assertEqual(code, 0)
        self.assertIn("liquid-glass-button", out)
        self.assertIn("[note] Glass notes", out)
        self.assertIn("reuse: copy_with_attribution", out)
        self.assertIn("download: design-sensei sources sync alpha", out)

    def test_scope_files_uses_the_source_index(self):
        root = self.layout.sources_dir / "alpha"
        (root / "src").mkdir(parents=True)
        (root / "src" / "GlassPanel.tsx").write_text("export default function GlassPanel() { return null }\n// backdrop-filter: blur\n")
        code, out, _ = helpers.call_main(sp.main, ["glass", "--scope", "files", "--home", str(self.layout.home)], root=self.layout.root)
        self.assertIn("no source index yet", out)
        ix.write_index(self.layout, ix.build_index(self.layout))
        results = self.run_search(["glass panel", "--scope", "files"])
        self.assertEqual(results[0]["id"], "alpha:src/GlassPanel.tsx")
        self.assertTrue(results[0]["path"].endswith("GlassPanel.tsx"))

    def test_content_grep(self):
        root = self.layout.sources_dir / "alpha"
        root.mkdir(parents=True)
        (root / "a.glsl").write_text("uniform float u_time;\nvoid main() {}\n")
        (root / "b.png").write_bytes(b"u_time")
        results = self.run_search(["u_time", "--content", "--scope", "docs"])
        hits = [r for r in results if r.get("kind") == "content-match"]
        self.assertEqual([h["id"] for h in hits], ["alpha:a.glsl"])

    def test_next_step_names_a_real_target_when_only_files_or_notes_match(self):
        root = self.layout.sources_dir / "alpha"
        root.mkdir(parents=True)
        (root / "my shader.glsl").write_text("\n\nuniform float u_time;\n")
        _, out, _ = self.text(["u_time", "--content", "--scope", "files"])
        self.assertIn("(content-match, line 3)", out)
        self.assertIn("read 'alpha:my shader.glsl' --lines 1:80", out)
        self.assertNotIn("<pattern-id>", out)
        _, out, _ = self.text(["refraction", "--scope", "docs"])
        self.assertIn("design-sensei read knowledge/guides/glass.md --toc", out)

    def test_a_value_that_cannot_match_is_reported(self):
        for option, value in (("--license-status", "verfied"), ("--redistribution", "free"), ("--status", "recipe")):
            code, _, err = helpers.call_main(sp.main, ["glass", option, value], root=self.layout.root)
            self.assertEqual(code, 2, option)
            self.assertIn("invalid choice: %s (choose from " % value, err)
        _, out, _ = self.text(["glass", "--framework", "reactt,svelte"])
        self.assertIn("unknown --framework reactt (did you mean react?)", out)
        self.assertNotIn("svelte", out)  # a real framework, only without patterns of its own
        _, out, _ = self.text(["glass", "--category", "scrol"])
        self.assertIn("no pattern has --category scrol (did you mean scroll?)", out)

    def test_status_values_are_the_schema_ones(self):
        schema = json.loads((helpers.ROOT / "catalog" / "schemas" / "patterns.schema.json").read_text(encoding="utf-8"))
        self.assertIn('"enum": %s' % json.dumps(list(sp.IMPLEMENTATION_STATUSES)), json.dumps(schema))

    def test_framework_spellings_are_one_name(self):
        items = [make_pattern("utility-card", frameworks=["tailwind"], source_ids=["alpha"])]
        self.layout = helpers.make_toolkit(self.tmp, sources=[make_source("alpha")], patterns=items)
        self.assertEqual(self.ids(["--framework", "tailwindcss"]), ["utility-card"])

    def test_facets(self):
        code, out, _ = helpers.call_main(sp.main, ["--facets", "--json", "--home", str(self.layout.home)], root=self.layout.root)
        data = json.loads(out)
        self.assertEqual(data["categories"]["scroll"], 1)
        self.assertIn("webgl", data["frameworks"])

    # -- queries without searchable words (B1) ------------------------------------------------

    def text(self, argv):
        code, out, err = helpers.call_main(sp.main, list(argv) + ["--home", str(self.layout.home)], root=self.layout.root)
        return code, out, err

    def test_query_without_searchable_words_matches_nothing(self):
        for query in ("\u9ad8\u7ea7", "a", "!!!", "the of a", "   ...   "):
            with self.subTest(query=query):
                self.assertEqual(self.ids([query]), [])
                code, out, _ = self.text([query])
                self.assertEqual(code, 0)
                self.assertIn("no matches", out)
                self.assertNotIn("liquid-glass-button", out)

    def test_hint_explains_why_nothing_was_searched(self):
        _, out, _ = self.text(["\u9ad8\u7ea7"])
        self.assertIn("English", out)
        _, out, _ = self.text(["!!!"])
        self.assertIn("no searchable words", out)

    def test_filters_do_not_rescue_an_unsearchable_query(self):
        self.assertEqual(self.ids(["!!!", "--category", "scroll"]), [])
        self.assertEqual(self.ids(["", "--category", "scroll"]), ["smooth-scroll"])  # no query words at all: listing by filter is fine
        self.assertEqual(self.ids(["--category", "scroll"]), ["smooth-scroll"])

    def test_non_ascii_words_match_literally(self):
        items = patterns() + [make_pattern("style-ma", title="Ma \u9593 pause", category="design-style", summary="Designed pauses and quiet negative space for calm pages.",
                                           provenance="original", source_ids=[], tags=["japanese"], frameworks=["css"])]
        self.layout = helpers.make_toolkit(self.tmp, sources=[make_source("alpha"), make_source("beta"), make_source("gamma", license="NOASSERTION",
                                           license_status="not_found", redistribution_status="unresolved")], patterns=items)
        self.assertEqual(self.ids(["\u9593"]), ["style-ma"])
        self.assertEqual(self.ids(["\u9ad8\u7ea7"]), [])

    def test_accented_words_match_their_plain_form(self):
        self.assertIn("liquid-glass-button", self.ids(["gl\u00e1ss b\u00fctton"]))

    def test_words_need_no_quotes(self):
        self.assertEqual(self.ids(["liquid", "glass", "button"]), self.ids(["liquid glass button"]))
        self.assertEqual(self.ids(["glass", "button", "--limit", "1"]), self.ids(["glass button", "--limit", "1"]))
        code, out, err = helpers.run_cli(["search", "pin", "scroll", "--json"])
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["query"], "pin scroll")

    def test_content_search_stays_inside_the_library(self):
        """`search` runs without a permission prompt, and --home may come from an untrusted project."""
        outside = self.tmp / "private"
        outside.mkdir()
        (outside / "creds.txt").write_text("password hunter2\n")
        self.layout.sources_dir.mkdir(parents=True)
        try:
            (self.layout.sources_dir / "alpha").symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks are not available")
        results = self.run_search(["hunter2", "--content"])
        self.assertEqual([r for r in results if r.get("kind") == "content-match"], [])
        _, out, _ = self.text(["hunter2", "--content"])
        self.assertNotIn("creds.txt", out)
        self.assertIn("leaves the library: alpha", out)

    # -- content hits (B6) ----------------------------------------------------------------------

    def test_content_hits_are_not_truncated_away_by_catalog_results(self):
        items = [make_pattern("blur-%02d" % i, title="Blur thing %d" % i, tags=["blur"], source_ids=["alpha"]) for i in range(15)]
        self.layout = helpers.make_toolkit(self.tmp, sources=[make_source("alpha"), make_source("beta")], patterns=items)
        for sid in ("alpha", "beta"):
            root = self.layout.sources_dir / sid
            root.mkdir(parents=True)
            for i in range(3):
                (root / ("%s%d.css" % (sid, i))).write_text(".a { backdrop-filter: blur(4px); }\n")
        results = self.run_search(["backdrop-filter: blur", "--content"])
        hits = [r for r in results if r.get("kind") == "content-match"]
        self.assertEqual(len(results), 10)  # --limit is still the maximum
        self.assertEqual(len(hits), 5)  # half of the slots are kept for file hits
        self.assertEqual({h["source_id"] for h in hits}, {"alpha", "beta"})  # sources take turns
        _, out, _ = self.text(["backdrop-filter: blur", "--content"])
        self.assertIn("[file]", out)
        self.assertIn("more file match", out)
        everything = self.run_search(["backdrop-filter: blur", "--content", "--limit", "100"])
        self.assertEqual(len([r for r in everything if r.get("kind") == "content-match"]), 6)

    def test_content_hits_respect_filters(self):
        root = self.layout.sources_dir / "gamma"
        root.mkdir(parents=True)
        (root / "trail.js").write_text("// cursor trail effect\n")
        hits = [r for r in self.run_search(["cursor trail", "--content"]) if r.get("kind") == "content-match"]
        self.assertEqual([h["source_id"] for h in hits], ["gamma"])
        hits = [r for r in self.run_search(["cursor trail", "--content", "--license-status", "verified"]) if r.get("kind") == "content-match"]
        self.assertEqual(hits, [])

    # -- --limit (B7) ---------------------------------------------------------------------------

    def test_limit_below_one_is_a_usage_error(self):
        for value in ("0", "-1", "-100"):
            with self.subTest(limit=value):
                code, out, err = self.text(["glass", "--limit", value])
                self.assertEqual(code, 2)
                self.assertIn("--limit must be at least 1", err)
                self.assertEqual(out, "")

    def test_no_query_no_filter_is_a_usage_error(self):
        code, _, err = helpers.call_main(sp.main, ["--home", str(self.layout.home)], root=self.layout.root)
        self.assertEqual(code, 2)
        self.assertIn("give a query", err)

    def test_no_match_message(self):
        code, out, _ = helpers.call_main(sp.main, ["zzzzqqq", "--home", str(self.layout.home)], root=self.layout.root)
        self.assertEqual(code, 0)
        self.assertIn("no matches", out)

    def test_limit_and_stable_order(self):
        a = self.ids(["button scroll shader glass", "--limit", "2"])
        self.assertEqual(len(a), 2)
        self.assertEqual(a, self.ids(["button scroll shader glass", "--limit", "2"]))


if __name__ == "__main__":
    unittest.main()
