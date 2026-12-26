"""A file whose own header states other terms than its source: every command that states a licence must state those."""

from __future__ import annotations

import unittest

from tests import helpers
from tests.helpers import make_pattern, make_source

import build_index
from dslib import catalog

PARTS = [
    {"path": "src/ported.js", "license": "NOASSERTION", "note": "Ported from a demo; no licence is stated."},
    {"path": "icons", "license": "ISC", "note": "Icons keep their own notice."},
    {"path": "icons/logo.js", "license": "CC-BY-3.0", "note": "The logo needs a credit."},
    {"path": "lab", "license": "Apache-2.0", "note": "Some effects."},
    {"path": "lab", "license": "MIT", "note": "Other effects."},
]


class OtherTermsTests(helpers.TempDirTest):
    def setUp(self):
        super().setUp()
        self.layout = helpers.make_toolkit(
            self.tmp, sources=[make_source("alpha", license_exceptions=PARTS)],
            patterns=[make_pattern("mixed", title="Glowing carousel", source_paths=["alpha:src/ported.js", "alpha:src/own.js", "alpha:lab"]),
                      make_pattern("clean", title="Glowing gallery", source_paths=["alpha:src/own.js", "alpha:lab"])])
        for rel in ("src/ported.js", "src/own.js", "icons/a.js", "icons/logo.js", "lab/a.js"):
            path = self.layout.sources_dir / "alpha" / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("const marker = 'zebracrossing'\n", encoding="utf-8")

    def run_cli(self, *argv):
        code, out, err = helpers.run_cli(argv, {"DESIGN_SENSEI_ROOT": str(self.layout.root), "DESIGN_SENSEI_HOME": str(self.layout.home)})
        self.assertEqual(code, 0, err)
        return out

    def test_the_closest_part_speaks_for_a_file_and_a_folder_lists_what_it_holds(self):
        find = catalog.part_finder(self.layout, {"alpha": make_source("alpha", license_exceptions=PARTS)})
        for rel, expected in (("src/ported.js", ["NOASSERTION"]), ("src/ported.js.map", []), ("src/own.js", []), ("icons/a.js", ["ISC"]),
                              ("icons/logo.js", ["CC-BY-3.0"]), ("icons", ["ISC", "CC-BY-3.0"]), ("src", ["NOASSERTION"]), ("lab/a.js", ["Apache-2.0", "MIT"]), ("iconset/a.js", [])):
            with self.subTest(rel):
                self.assertEqual([p.license for p in find("alpha", rel)], expected)
        self.assertEqual(find("beta", "src/ported.js"), [])

    def test_only_a_licence_known_to_be_permissive_reads_as_copyable(self):
        find = catalog.part_finder(self.layout, {"alpha": make_source("alpha", license_exceptions=PARTS + [dict(PARTS[0], path="x", license="LicenseRef-Custom-Terms")])})
        self.assertEqual({p.path: p.redistribution_status for rel in ("src", "icons", "lab", "x") for p in find("alpha", rel)},
                         {"src/ported.js": "pending_verification", "icons": "pending_verification", "icons/logo.js": "pending_verification",  # ISC and CC are not in this policy
                          "lab": "redistributable_with_notice", "x": "license_specific"})

    def test_of_several_terms_for_one_file_the_strictest_counts(self):
        free, open_question = catalog.Part("x", "MIT", "a", "redistributable_with_notice"), catalog.Part("x", "NOASSERTION", "b", "pending_verification")
        for parts in ([free, open_question], [open_question, free]):
            self.assertEqual(catalog.combined_terms(parts).redistribution_status, "pending_verification")

    def test_read_states_the_terms_of_the_file(self):
        ported = self.run_cli("read", "alpha:src/ported.js")
        self.assertIn("licence of this file: NOASSERTION (the rest of alpha: MIT) | Ported from a demo; no licence is stated. | reuse: verify_first", ported)
        self.assertIn("licence of this file: Apache-2.0 and MIT", self.run_cli("read", "alpha:lab/a.js"))
        self.assertIn("licence: MIT (verified) | reuse: copy_with_attribution", self.run_cli("read", "alpha:src/own.js"))

    def test_search_states_and_filters_by_the_terms_of_the_file(self):
        out = self.run_cli("search", "zebracrossing", "--content", "--limit", "9")
        ported = out.split("alpha:src/ported.js", 1)[1].split("\n")[1]
        self.assertIn("licence NOASSERTION, this file only: Ported from a demo; no licence is stated. | reuse verify_first", ported)
        self.assertIn("licence status verified | reuse copy_with_attribution", out.split("alpha:src/own.js", 1)[1].split("\n")[1])
        free = self.run_cli("search", "zebracrossing", "--content", "--limit", "9", "--redistribution", "redistributable_with_notice")
        self.assertIn("alpha:src/own.js", free)
        self.assertNotIn("alpha:src/ported.js", free)
        unchecked = self.run_cli("search", "zebracrossing", "--content", "--limit", "9", "--redistribution", "pending_verification")
        self.assertIn("alpha:src/ported.js", unchecked)  # although its source is not
        self.assertNotIn("alpha:src/own.js", unchecked)

    def test_a_pattern_names_only_the_files_with_stricter_terms(self):
        for command in (["search", "glowing"], ["search", "glowing", "--detail", "full"], ["recommend", "glowing carousel gallery", "--project", str(self.tmp)]):
            with self.subTest(command[0]):
                out = self.run_cli(*command)
                self.assertEqual(out.count("stricter terms"), 1 if command[0] == "search" else 2, out)  # recommend: the pattern and the licence gate
        self.assertIn("alpha:src/ported.js (NOASSERTION): Ported from a demo", out)
        self.assertNotIn("alpha:lab (", out)

    def test_the_source_and_the_generated_index_list_them(self):
        shown = self.run_cli("sources", "show", "alpha")
        self.assertEqual(shown.count("other terms:"), len(PARTS))
        table = build_index.generate_docs(self.layout)["by-category.md"]
        self.assertEqual([line.split("|")[1].strip() for line in table.splitlines() if "(stricter for some files)" in line], ["`mixed`"])


if __name__ == "__main__":
    unittest.main()
