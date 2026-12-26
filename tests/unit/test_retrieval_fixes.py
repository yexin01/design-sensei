"""Regression tests for `recommend` and `search`: each case is a brief or command that once went wrong (the reading of a brief: test_brief)."""

import json
import re
import time
import unittest

from tests import helpers
from tests.unit.test_read_doc import fixture
from tests.unit.test_relevance import ROOT
import read_doc as rd
import search_patterns as sp

class SearchCommandTests(helpers.TempDirTest):
    """The real catalog with nothing downloaded."""

    def run_search(self, *argv):
        code, out, err = helpers.call_main(sp.main, list(argv) + ["--root", str(ROOT), "--home", str(self.tmp / "h")])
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
        code, _, err = helpers.call_main(sp.main, ["   ", "--root", str(ROOT), "--home", str(self.tmp / "h")])
        self.assertEqual(code, 2)
        self.assertIn("give a query", err)

    def test_facets_follow_the_filters_and_say_what_is_cut(self):
        everything, vue = self.run_search("--facets"), self.run_search("--facets", "--framework", "vue")
        self.assertRegex(everything, r"tags \(\d+\): .* \+\d+ more")
        self.assertNotEqual(everything, vue)


class ContentSearchTests(helpers.TempDirTest):
    def test_one_result_is_the_ranked_one_not_a_grep_hit(self):
        layout = fixture(self.tmp)
        (layout.sources_dir / "alpha" / "src" / "a.js").write_text("// cool effect\n", encoding="utf-8")
        code, out, err = helpers.call_main(sp.main, ["cool effect", "--content", "--limit", "1", "--json", "--root", str(layout.root), "--home", str(layout.home)])
        self.assertEqual(code, 0, err)
        self.assertEqual([r["id"] for r in json.loads(out)["results"]], ["cool-effect"])


if __name__ == "__main__":
    unittest.main()
