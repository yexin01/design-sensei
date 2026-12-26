import json
import os
import re
import shutil
import time
import unittest
from pathlib import Path

from tests import helpers
from tests.helpers import make_source
import check_licenses as cl
from dslib import catalog

FIXTURES = helpers.ROOT / "tests" / "fixtures" / "licenses"


def fixture(spdx):
    return (FIXTURES / (spdx + ".txt")).read_text(encoding="utf-8")


# The detector accepts a text only when all of it is there, so these are the complete standard texts.
MIT_TEXT = """MIT License

Copyright (c) 2024 Jane Doe

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""
CURLY_MIT = MIT_TEXT.replace('"Software"', "\u201cSoftware\u201d").replace('"AS IS"', "\u201cAS IS\u201d")
APACHE = fixture("Apache-2.0")
CC_ZERO = fixture("CC0-1.0")
COMMONS = MIT_TEXT + "\nCommons Clause License Condition v1.0\nThe Software may not be sold.\n"
BSD3 = """Copyright (c) 2020, Foo

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this
   list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.

3. Neither the name of the copyright holder nor the names of its
   contributors may be used to endorse or promote products derived from
   this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
"""
ISC = """ISC License

Copyright (c) 2019 Bar

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH
REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY
AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT,
INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM
LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR
OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR
PERFORMANCE OF THIS SOFTWARE.
"""
ZLIB = """Copyright (c) 2015 Foo

This software is provided 'as-is', without any express or implied
warranty. In no event will the authors be held liable for any damages
arising from the use of this software.

Permission is granted to anyone to use this software for any purpose,
including commercial applications, and to alter it and redistribute it
freely, subject to the following restrictions:

1. The origin of this software must not be misrepresented; you must not
   claim that you wrote the original software. If you use this software
   in a product, an acknowledgment in the product documentation would be
   appreciated but is not required.
2. Altered source versions must be plainly marked as such, and must not be
   misrepresented as being the original software.
3. This notice may not be removed or altered from any source distribution.
"""
CUSTOM = "You may look at this code. Do not use it for anything else.\nAll rights reserved.\n"
CC_BY = "Attribution 4.0 International\n\nCreative Commons Attribution 4.0 International Public License\nYou must give appropriate credit.\n"
CC_BY_SA = "Creative Commons Attribution-ShareAlike 4.0 International Public License\nShare adaptations under the same terms.\n"
CC_BY_NC = "Creative Commons Attribution-NonCommercial 4.0 International Public License\nFor NonCommercial purposes only.\n"


class DetectionTests(unittest.TestCase):
    def test_known_licenses(self):
        cases = {"MIT": MIT_TEXT, "Apache-2.0": APACHE, "BSD-3-Clause": BSD3, "ISC": ISC, "Zlib": ZLIB, "LicenseRef-MIT-Commons-Clause": COMMONS}
        for expected, text in cases.items():
            with self.subTest(expected):
                self.assertEqual(cl.detect_spdx(text)[0], expected)

    def test_curly_quotes_do_not_break_mit_detection(self):
        self.assertEqual(cl.detect_spdx(CURLY_MIT)[0], "MIT")

    def test_custom_text_is_flagged_not_guessed(self):
        spdx, hints = cl.detect_spdx(CUSTOM)
        self.assertEqual(spdx, "LicenseRef-Custom")

    def test_restriction_hints(self):
        self.assertTrue(any("Commons Clause" in h for h in cl.detect_spdx(COMMONS)[1]))
        self.assertTrue(any("non-commercial" in h for h in cl.detect_spdx("Creative Commons NonCommercial 4.0")[1]))

    def test_creative_commons_texts_are_told_apart(self):
        for expected, text in (("CC-BY-SA-4.0", CC_BY_SA), ("CC-BY-NC-4.0", CC_BY_NC), ("CC0-1.0", CC_ZERO)):
            with self.subTest(expected):
                self.assertEqual(cl.detect_spdx(text)[0], expected)
        self.assertEqual(cl.detect_spdx(CC_BY_NC)[1], ["non-commercial restriction"])
        # a title or a one-line declaration is not the licence text: a person has to look
        for text in (CC_BY, "This dataset is released under Creative Commons CC0.", "CC0 1.0 Universal\n",
                     "Creative Commons Attribution 3.0 Unported\n"):
            with self.subTest(text=text[:40]):
                self.assertEqual(cl.detect_spdx(text)[0], "LicenseRef-Custom")

    def test_zlib_needs_the_full_grant_not_just_as_is(self):
        self.assertEqual(cl.detect_spdx("This software is provided 'as-is', for evaluation only.")[0], "LicenseRef-Custom")

    def test_copyright_lines_skip_boilerplate(self):
        self.assertEqual(cl.copyright_lines(MIT_TEXT), ["Copyright (c) 2024 Jane Doe"])
        self.assertEqual(cl.copyright_lines(APACHE), [])
        self.assertEqual(cl.copyright_lines("Copyright 2026 hoainho\nCopyright (c) 2019-2025 Poimandres"), ["Copyright 2026 hoainho", "Copyright (c) 2019-2025 Poimandres"])


class ScanTests(helpers.TempDirTest):
    def make_clone(self, layout, sid="alpha", files=None):
        root = layout.sources_dir / sid
        root.mkdir(parents=True)
        for rel, text in (files or {}).items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text, encoding="utf-8")
        return root

    def test_copyright_lines_without_a_year_are_kept_and_templates_are_not(self):
        for line in ("Copyright (c) Magic UI", "Copyright (c) Tailwind Labs, Inc.", "Copyright © Example Authors"):
            self.assertEqual(cl.copyright_lines("MIT License\n\n%s\n" % line), [line])
        for boilerplate in ("Copyright (C) <year>  <name of author>", "Copyright (c) [yyyy] [name of copyright owner]", "Copyright (c) {{year}} {{author}}",
                            "copyright notice and this permission notice shall be included", "Copyright and related rights are waived.",
                            "(c) You must retain, in the Source form of any Derivative Works", "Copyright (c)"):
            self.assertEqual(cl.copyright_lines(boilerplate), [], boilerplate)

    def test_scan_collects_files_copyright_and_manifest_license(self):
        layout = helpers.make_toolkit(self.tmp)
        self.make_clone(layout, files={"LICENSE": MIT_TEXT, "NOTICE": "notice text", "package.json": json.dumps({"name": "a", "license": "MIT"}),
                                       "packages/x/package.json": json.dumps({"name": "x", "license": "ISC"})})
        scan = cl.scan_source(layout, make_source("alpha"))
        self.assertEqual(scan["spdx_detected"], "MIT")
        self.assertEqual([f["path"] for f in scan["license_files"]], ["LICENSE", "NOTICE"])
        self.assertEqual(scan["copyright"], ["Copyright (c) 2024 Jane Doe"])
        self.assertEqual(scan["package_manifest_licenses"], ["ISC", "MIT"])

    def test_scan_returns_none_when_not_downloaded_or_reference_only(self):
        layout = helpers.make_toolkit(self.tmp)
        self.assertIsNone(cl.scan_source(layout, make_source("alpha")))
        self.make_clone(layout)
        self.assertIsNone(cl.scan_source(layout, make_source("alpha", acquisition_method="reference_only")))

    def test_nested_license_files_found_outside_dependency_dirs(self):
        layout = helpers.make_toolkit(self.tmp)
        self.make_clone(layout, files={"LICENSE": MIT_TEXT, "assets/LICENSE.txt": CUSTOM, "node_modules/dep/LICENSE": APACHE})
        scan = cl.scan_source(layout, make_source("alpha"))
        self.assertEqual([n["path"] for n in scan["nested_license_files"]], ["assets/LICENSE.txt"])

    def test_notice_files_and_nested_package_licences_give_their_copyright_lines(self):
        layout = helpers.make_toolkit(self.tmp)
        self.make_clone(layout, files={"LICENSE": APACHE, "NOTICE": "Some Shaders\nCopyright 2026 Paper\n",
                                       "packages/x/package.json": "{}", "packages/x/LICENSE.md": MIT_TEXT.replace("2024 Jane Doe", "2018 Framer B.V."),
                                       "packages/y/NOTICE": "Copyright 2026 Paper\nCopyright 2020 Other\n",
                                       "examples/thing/LICENSE": MIT_TEXT.replace("2024 Jane Doe", "2001 Vendored Author"),
                                       "node_modules/dep/NOTICE": "Copyright 1999 Nobody\n",
                                       "apps/examples/next/package.json": "{}", "apps/examples/next/LICENSE": MIT_TEXT.replace("2024 Jane Doe", "2012 Template")})
        scan = cl.scan_source(layout, make_source("alpha"))
        self.assertEqual(scan["copyright"], ["Copyright 2026 Paper", "Copyright (c) 2018 Framer B.V.", "Copyright 2020 Other"])
        self.assertEqual([f["path"] for f in scan["license_files"]], ["LICENSE", "NOTICE"])
        self.assertEqual(scan["spdx_detected"], "Apache-2.0")

    def findings(self, layout, src, scan, review=None):
        return {f.code: f for f in cl.check_source(layout, src, review, scan)}

    def test_mismatch_is_an_error(self):
        layout = helpers.make_toolkit(self.tmp)
        self.make_clone(layout, files={"LICENSE": APACHE})
        found = self.findings(layout, make_source("alpha", license="MIT"), cl.scan_source(layout, make_source("alpha")))
        self.assertEqual(found["mismatch"].level, "error")

    def test_verified_claim_without_license_file_is_an_error(self):
        layout = helpers.make_toolkit(self.tmp)
        self.make_clone(layout, files={"README.md": "x"})
        found = self.findings(layout, make_source("alpha"), cl.scan_source(layout, make_source("alpha")))
        self.assertEqual(found["claims_verified"].level, "error")
        self.assertNotIn("no_license_file", found)  # one finding for one fact

    def test_custom_and_restrictive_terms_need_human_review(self):
        layout = helpers.make_toolkit(self.tmp)
        self.make_clone(layout, files={"LICENSE.md": COMMONS})
        src = make_source("alpha", license="LicenseRef-MIT-Commons-Clause", license_status="custom_terms", redistribution_status="license_specific")
        found = self.findings(layout, src, cl.scan_source(layout, src))
        self.assertIn("needs_human_review", found)
        self.assertNotIn("mismatch", found)

    def test_changed_license_file_and_stale_review_are_detected(self):
        layout = helpers.make_toolkit(self.tmp)
        self.make_clone(layout, files={"LICENSE": MIT_TEXT})
        src = make_source("alpha")
        scan = cl.scan_source(layout, src)
        review = cl.merge_review(None, scan, src)
        self.assertNotIn("license_changed", self.findings(layout, src, scan, review))
        (layout.sources_dir / "alpha" / "LICENSE").write_text(MIT_TEXT + "\nextra")
        self.assertIn("license_changed", self.findings(layout, src, cl.scan_source(layout, src), review))

    def test_reference_only_and_not_synced_are_informational(self):
        layout = helpers.make_toolkit(self.tmp)
        site = make_source("site", type="website", acquisition_method="reference_only", pinned_commit=None, license="NOASSERTION", license_status="unknown", redistribution_status="reference_only")
        self.assertEqual({f.level for f in cl.check_source(layout, site, None, None)}, {"info"})
        self.assertEqual({f.code for f in cl.check_source(layout, make_source("alpha"), None, None)}, {"not_synced"})


class FolderLicenseTests(helpers.TempDirTest):
    def clone(self, files, **overrides):
        src = make_source("alpha", license="Apache-2.0", license_status="unknown", redistribution_status="license_specific",
                          license_file="skills/one/LICENSE.txt", **overrides)
        layout = helpers.make_toolkit(self.tmp, sources=[src])
        root = layout.sources_dir / "alpha"
        shutil.rmtree(str(root), ignore_errors=True)
        root.mkdir(parents=True)
        for rel, text in files.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text, encoding="utf-8")
        return layout, src

    def test_the_named_folder_license_is_the_one_compared(self):
        layout, src = self.clone({"skills/one/LICENSE.txt": APACHE, "skills/two/LICENSE.txt": CUSTOM})
        scan = cl.scan_source(layout, src)
        self.assertEqual([f["path"] for f in scan["license_files"]], ["skills/one/LICENSE.txt"])
        self.assertEqual((scan["spdx_detected"], [n["path"] for n in scan["nested_license_files"]]), ("Apache-2.0", ["skills/two/LICENSE.txt"]))
        found = {f.code: f for f in cl.check_source(layout, src, None, scan)}
        self.assertNotIn("no_license_file", found)
        self.assertEqual(found["candidate"].level, "info")  # reported, never changed by the tool
        self.assertEqual(found["nested_licenses"].level, "warning")
        self.assertIn("skills/two/LICENSE.txt", found["nested_licenses"].message)

    def test_a_folder_license_that_disagrees_or_is_missing_is_an_error(self):
        layout, src = self.clone({"skills/one/LICENSE.txt": MIT_TEXT})
        found = {f.code: f for f in cl.check_source(layout, src, None, cl.scan_source(layout, src))}
        self.assertEqual(found["mismatch"].level, "error")
        layout, src = self.clone({"README.md": "x"})
        found = {f.code: f for f in cl.check_source(layout, src, None, cl.scan_source(layout, src))}
        self.assertEqual(found["license_file_missing"].level, "error")

    def test_validation_wants_the_named_file_inside_the_download(self):
        import validate_catalog as vc
        layout, _ = self.clone({"skills/one/LICENSE.txt": APACHE})
        self.assertEqual([e for e in vc.run_validation(layout).errors if "license_file" in e], [])
        layout, _ = self.clone({"README.md": "x"})
        self.assertTrue([e for e in vc.run_validation(layout).errors if "license_file" in e and "does not exist" in e])
        layout, _ = self.clone({}, acquisition_method="git_sparse", sparse_paths=["docs"])
        self.assertTrue([e for e in vc.run_validation(layout).errors if "outside sparse_paths" in e])

    def test_source_code_about_licenses_is_not_a_license_file(self):
        layout, src = self.clone({"skills/one/LICENSE.txt": APACHE, "tools/copyright-header.mjs": "export default 1", "tools/license.test.ts": "x"})
        self.assertEqual(cl.scan_source(layout, src)["nested_license_files"], [])


class ReviewedSituationTests(helpers.TempDirTest):
    """Known, written-up situations become information; anything that differs from the review warns again."""

    def clone(self, files, **overrides):
        src = make_source("alpha", **overrides)
        layout = helpers.make_toolkit(self.tmp, sources=[src])
        root = layout.sources_dir / "alpha"
        shutil.rmtree(str(root), ignore_errors=True)
        for rel, text in files.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text, encoding="utf-8")
        return layout, src

    def levels(self, layout, src, review):
        return {f.code: f.level for f in cl.check_source(layout, src, review, cl.scan_source(layout, src))}

    def test_declared_without_a_file(self):
        unverified = {"license": "Unlicense", "license_status": "unknown", "redistribution_status": "license_specific"}
        layout, src = self.clone({"package.json": '{"license": "Unlicense"}'}, **unverified)
        review = cl.merge_review(None, cl.scan_source(layout, src), src)
        self.assertEqual(self.levels(layout, src, review), {"no_license_file": "warning", "declared_without_file": "warning"})  # nobody wrote it up
        review["notes"] = "Declared in the manifest only."
        self.assertEqual(self.levels(layout, src, review), {"no_license_file": "info", "declared_without_file": "info"})
        layout, src = self.clone({"package.json": '{"license": "GPL-3.0"}'}, **unverified)  # the manifest changed: real disagreement
        found = self.levels(layout, src, review)
        self.assertEqual((found["manifest_differs"], found["no_license_file"]), ("warning", "warning"))

    def test_custom_terms_and_manifest_pointers(self):
        custom = {"license": "LicenseRef-W3C", "license_status": "custom_terms", "redistribution_status": "license_specific"}
        layout, src = self.clone({"LICENSE.md": CUSTOM, "package.json": '{"license": "SEE LICENSE.md"}'}, **custom)
        review = dict(cl.merge_review(None, cl.scan_source(layout, src), src), notes="Read: custom terms.")
        self.assertEqual(self.levels(layout, src, review), {"needs_human_review": "info"})
        (layout.sources_dir / "alpha" / "LICENSE.md").write_text(CUSTOM + "New clause.\n")
        found = self.levels(layout, src, review)
        self.assertEqual((found["needs_human_review"], found["license_changed"]), ("warning", "error"))

    def test_see_license_in_points_at_the_file_that_was_read(self):
        layout, src = self.clone({"LICENSE": MIT_TEXT, "package.json": '{"license": "SEE LICENSE IN LICENSE"}'})
        self.assertNotIn("manifest_differs", self.levels(layout, src, None))
        layout, src = self.clone({"LICENSE": MIT_TEXT, "package.json": '{"license": "SEE LICENSE IN COMMERCIAL.md"}'})
        self.assertEqual(self.levels(layout, src, None)["manifest_differs"], "warning")

    def test_a_review_never_hides_a_mismatch(self):
        layout, src = self.clone({"LICENSE": APACHE}, license="MIT", license_status="custom_terms", redistribution_status="license_specific")
        review = dict(cl.merge_review(None, cl.scan_source(layout, src), src), notes="Looked at it.")
        self.assertEqual(self.levels(layout, src, review)["mismatch"], "error")


class LedgerTests(helpers.TempDirTest):
    def test_merge_keeps_human_fields_and_asks_for_a_person_on_change(self):
        layout = helpers.make_toolkit(self.tmp)
        root = layout.sources_dir / "alpha"
        root.mkdir(parents=True)
        (root / "LICENSE").write_text(MIT_TEXT)
        src = make_source("alpha")
        scan = cl.scan_source(layout, src)
        first = cl.merge_review(None, scan, src)
        self.assertEqual(first["review_status"], "auto_checked")
        reviewed = dict(first, review_status="human_reviewed", notes="Checked by a person.", restrictions=["manual note"])
        again = cl.merge_review(reviewed, scan, src)
        self.assertEqual((again["review_status"], again["notes"], again["restrictions"]), ("human_reviewed", "Checked by a person.", ["manual note"]))
        (root / "LICENSE").write_text(MIT_TEXT + "\nchanged")
        changed = cl.merge_review(reviewed, cl.scan_source(layout, src), src)
        self.assertEqual(changed["review_status"], "needs_human_review")
        self.assertEqual((changed.get("notes"), changed["previous_notes"]), (None, "Checked by a person. Restrictions recorded then: manual note."))
        self.assertNotIn("manual note", changed["restrictions"])
        self.assertEqual(cl.merge_review(changed, cl.scan_source(layout, src), src), changed)  # only a person ends it

    def test_a_copyright_line_added_by_hand_stays_until_the_checkout_changes(self):
        layout = helpers.make_toolkit(self.tmp)
        root = layout.sources_dir / "alpha"
        root.mkdir(parents=True)
        (root / "LICENSE").write_text(MIT_TEXT)
        src = make_source("alpha")
        scan = cl.scan_source(layout, src)
        reviewed = cl.merge_review(None, scan, src)
        reviewed["copyright"] = reviewed["copyright"] + ["Copyright 2000 Header Author"]
        again = cl.merge_review(reviewed, scan, src)
        self.assertEqual(again["copyright"], ["Copyright (c) 2024 Jane Doe", "Copyright 2000 Header Author"])
        self.assertEqual(cl.merge_review(again, scan, src), again)
        (root / "LICENSE").write_text(MIT_TEXT + "\nchanged")
        changed = cl.scan_source(layout, src)
        self.assertEqual(cl.merge_review(reviewed, changed, src)["copyright"], ["Copyright (c) 2024 Jane Doe"])

    def test_a_dropped_copyright_line_is_named(self):
        layout = helpers.make_toolkit(self.tmp)
        root = layout.sources_dir / "alpha"
        root.mkdir(parents=True)
        (root / "LICENSE").write_text(MIT_TEXT)
        sources = catalog.load_sources(layout)
        cl.write_ledger(layout, {"alpha": cl.scan_source(layout, sources[0])}, sources)
        (root / "LICENSE").write_text(MIT_TEXT.replace("Jane Doe", "John Roe"))
        _, _, err = helpers.call_main(lambda _: len(cl.write_ledger(layout, {"alpha": cl.scan_source(layout, sources[0])}, sources)) - 1, [])
        self.assertIn("Jane Doe", err)

    def test_control_characters_do_not_reach_the_terminal(self):
        layout = helpers.make_toolkit(self.tmp)
        root = layout.sources_dir / "alpha"
        root.mkdir(parents=True)
        (root / "LICENSE").write_text("Copyright (c) 2024 Jane \x1b]0;pwned\x07Doe\n")
        code, out, err = helpers.call_main(cl.main, ["scan", "--home", str(layout.home)], root=layout.root)
        self.assertEqual(code, 0, err)
        self.assertIn("Jane", out)
        self.assertNotIn("\x1b", out)

    def test_write_ledger_round_trips_and_validates(self):
        layout = helpers.make_toolkit(self.tmp)
        root = layout.sources_dir / "alpha"
        root.mkdir(parents=True)
        (root / "LICENSE").write_text(MIT_TEXT)
        sources = catalog.load_sources(layout)
        scans = {s["id"]: cl.scan_source(layout, s) for s in sources}
        self.assertEqual(cl.write_ledger(layout, scans, sources), ["alpha"])
        text = layout.licenses_yaml.read_text()
        self.assertTrue(text.startswith("# License policy"))
        reviews = catalog.load_licenses(layout)["reviews"]
        self.assertEqual(reviews[0]["source_id"], "alpha")
        self.assertEqual(reviews[0]["spdx_detected"], "MIT")
        self.assertEqual(cl.write_ledger(layout, scans, sources), ["alpha"])
        self.assertEqual(layout.licenses_yaml.read_text(), text)  # deterministic


class AttributionReportTests(helpers.TempDirTest):
    def test_report_lists_every_source_and_is_deterministic(self):
        sources = [make_source("alpha"), make_source("beta", license_status="custom_terms", redistribution_status="license_specific", license="LicenseRef-Custom-Terms")]
        layout = helpers.make_toolkit(self.tmp, sources=sources)
        text = cl.render_attribution(layout)
        self.assertIn("Alpha", text)
        self.assertIn("Beta", text)
        self.assertIn("not legal advice", text)
        self.assertIn("does not include or redistribute", text)
        self.assertEqual(text, cl.render_attribution(layout))

    def test_report_command_check_mode(self):
        layout = helpers.make_toolkit(self.tmp)
        out = self.tmp / "ATTRIBUTION.md"
        args = ["report", "--home", str(layout.home), "--output", str(out)]
        self.assertEqual(helpers.call_main(cl.main, args, root=layout.root)[0], 0)
        self.assertEqual(helpers.call_main(cl.main, args + ["--check"], root=layout.root)[0], 0)
        out.write_text(out.read_text() + "tampered")
        self.assertEqual(helpers.call_main(cl.main, args + ["--check"], root=layout.root)[0], 1)

    def test_committed_attribution_is_up_to_date(self):
        from dslib.paths import resolve_layout
        layout = resolve_layout(home=str(self.tmp / "h"))
        path = layout.root / "ATTRIBUTION.md"
        if not path.exists():
            self.skipTest("ATTRIBUTION.md not generated yet")
        self.assertEqual(path.read_text(encoding="utf-8"), cl.render_attribution(layout))


class CheckCommandTests(helpers.TempDirTest):
    def test_exit_codes(self):
        layout = helpers.make_toolkit(self.tmp)
        root = layout.sources_dir / "alpha"
        root.mkdir(parents=True)
        (root / "LICENSE").write_text(APACHE)
        base = ["--home", str(layout.home)]
        code, out, _ = helpers.call_main(cl.main, ["check"] + base, root=layout.root)
        self.assertEqual(code, 1)  # catalog says MIT, file says Apache
        self.assertIn("mismatch", out)
        (root / "LICENSE").write_text(MIT_TEXT)
        self.assertEqual(helpers.call_main(cl.main, ["check"] + base, root=layout.root)[0], 0)
        for argv in (["check", "ghost"], ["scan", "ghost"], ["scan", "alpha", "ghost", "--write"]):
            code, _, err = helpers.call_main(cl.main, argv + base, root=layout.root)
            self.assertEqual((code, "unknown source id(s): ghost" in err), (2, True), argv)
        self.assertEqual(catalog.load_licenses(layout).get("reviews"), [])
        self.assertEqual(helpers.call_main(cl.main, ["check", "--strict"] + base, root=layout.root)[0], 1)  # no review entry warning


class StrictDetectorTests(unittest.TestCase):
    """A changed standard text must not pass as that license."""

    def test_additions_and_removals_are_not_the_license(self):
        extra = {
            "a restriction after MIT": MIT_TEXT + "\nCommercial use is prohibited.\n",
            "a moral clause inside MIT": MIT_TEXT.replace("to deal\nin the Software", "to deal, for good and not evil,\nin the Software"),
            "a right removed": MIT_TEXT.replace("sublicense, and/or sell", "sublicense"),
            "a title that limits": "MIT License for personal, non-production purposes only\n\n" + MIT_TEXT,
            "a holder line that limits": MIT_TEXT.replace("Copyright (c) 2024 Jane Doe", "Copyright (c) 2024 Jane Doe. Commercial use requires a paid license."),
            "a holder line that grants to some": MIT_TEXT.replace("Copyright (c) 2024 Jane Doe", "Copyright (c) 2024 Jane Doe. Free for students."),
            "a holder line with one word more": MIT_TEXT.replace("Jane Doe", "Jane Doe. Noncommercial."),
            "a holder line with another license": MIT_TEXT.replace("Jane Doe", "Jane Doe, GPL-3.0"),
            "a holder line with a public license": MIT_TEXT.replace("Jane Doe", "Jane Doe (CC BY-NC 4.0)"),
            "a holder line that leaves some out": MIT_TEXT.replace("Jane Doe", "Jane Doe - excluding companies"),
            "a second license": MIT_TEXT + "\n\n" + APACHE,
            "a carve-out": MIT_TEXT + "\nThe code in pro/ is proprietary.\n",
            "a restriction after Apache": APACHE + "\nYou may not use the Work in a hosted service.\n",
            "an altered Apache clause": APACHE.replace("patent license", "limited patent license", 1),
        }
        for name, text in extra.items():
            with self.subTest(name):
                self.assertEqual(cl.detect_spdx(text)[0], "LicenseRef-Custom", cl.detect_spdx(text))

    def test_a_holder_line_is_who_and_when_and_nothing_else(self):
        holder = "Copyright (c) 2024 Jane Doe"
        for more in ("Don't resell this.", "for academic research purposes", "Keep the backlink in every page", "KEEP THE FOOTER LINK", "Leave our logo in place",
                     "nur f\u00fcr private Projekte", "pour un usage interne", "\u4ec5\u4f9b\u4e2a\u4eba\u5b66\u4e60", "\u7981\u6b62\u5546\u7528"):
            with self.subTest(more):
                self.assertEqual(cl.detect_spdx(MIT_TEXT.replace(holder, "%s %s" % (holder, more)))[0], "LicenseRef-Custom")
        for line in ("Copyright (c) 2023 shadcn", "Copyright 2010-2024 three.js authors", "Copyright (c) 2022-present, (someone) Some One and Tres contributors",
                     "Copyright (c) Facebook, Inc. and its affiliates.", "Copyright (c) 2020-present The virtualenv developers (see AUTHORS file)", "\u00a9 2024 \u5f35\u4e09",
                     "Copyright (c) 2013 Ludwig van der Berg <ludwig+open+source+code@example.com> (https://example.com)", "Copyright (c) npm, Inc. and Contributors. All rights reserved."):
            with self.subTest(line):
                self.assertEqual(cl.detect_spdx(MIT_TEXT.replace(holder, line)), ("MIT", []))

    def test_what_does_not_change_the_meaning_is_ignored(self):
        for name, spdx, text in (("rewrapped", "MIT", " ".join(MIT_TEXT.split("\n\n", 2)[2].split())),
                                 ("another holder", "BSD-3-Clause", BSD3.replace("name of the copyright holder", "name of Example Corp")),
                                 ("CRLF and a BOM", "ISC", "\ufeff" + ISC.replace("\n", "\r\n")),
                                 ("a link and an SPDX tag", "MIT", "SPDX-License-Identifier: MIT\nhttps://opensource.org/license/mit\n" + MIT_TEXT),
                                 ("the notice without the grant's last sentence", "MIT-0", MIT_TEXT.replace(", subject to the following conditions:", ".").replace(
                                     "The above copyright notice and this permission notice shall be included in all\ncopies or substantial portions of the Software.\n", ""))):
            with self.subTest(name):
                self.assertEqual(cl.detect_spdx(text), (spdx, []))

    def test_a_stray_file_path_is_noise(self):
        for name, spdx, body in (("after MIT", "MIT", MIT_TEXT), ("after Apache", "Apache-2.0", APACHE)):
            with self.subTest(name):
                self.assertEqual(cl.detect_spdx(body + "\napp/page.tsx\n"), (spdx, []))

    def test_a_single_word_can_be_a_condition(self):
        lines = ("NON-COMMERCIAL", "noncommercial-only", "evaluation-only", "noncommercial", "noncommercial_only", "NoCommercialUse",
                 "CC-BY-NC-4.0", "GPL-3.0", "UNLICENSED", "PROPRIETARY", "Confidential", "InternalUseOnly", "\u4ec5\u9650\u975e\u5546\u4e1a\u7528\u9014",
                 "docs/NONCOMMERCIAL.md", "see/LICENSE-PRO.md", "docs/commercial_terms.pdf", "legal/EULA.txt", "x/" + "a" * 90 + ".md")
        for line in lines:
            with self.subTest(line):
                self.assertEqual(cl.detect_spdx(MIT_TEXT + "\n" + line + "\n")[0], "LicenseRef-Custom")

    def test_the_apache_copy_with_one_added_article(self):
        def altered(text, before, after):
            out, count = re.subn(r"\s+".join(before.split()), after, text)
            self.assertEqual(count, 1, before)
            return out

        widespread = altered(APACHE, "submitted to Licensor for inclusion", "submitted to the Licensor for inclusion")
        self.assertEqual(cl.detect_spdx(widespread), ("Apache-2.0", []))
        # only that text: an article added anywhere else is still a change
        for text in (APACHE, widespread):
            self.assertEqual(cl.detect_spdx(altered(text, "on behalf of whom", "on behalf of the whom"))[0], "LicenseRef-Custom")

    def test_the_official_cc0_text_with_its_preamble(self):
        self.assertEqual(cl.detect_spdx(CC_ZERO), ("CC0-1.0", []))
        altered = CC_ZERO.replace("ATTORNEY-CLIENT RELATIONSHIP.", "ATTORNEY-CLIENT RELATIONSHIP. NOT FOR COMMERCIAL USE.")
        self.assertEqual(cl.detect_spdx(altered)[0], "LicenseRef-Custom")

    def test_hostile_texts_cost_little_time(self):
        start = time.time()
        cl.copyright_lines("copyright" + " " * 100000 + "x")
        cl.detect_spdx("copyright" + " " * 100000 + "x\n" + "neither the name of " + "a " * 50000)
        cl.detect_spdx("x <" + "@" * 100000)  # a holder line that is not one
        opening = "Permission is hereby granted, free of charge, to any person obtaining\n"
        cl.detect_spdx(opening * 10000 + "use or other dealings in the software\n")
        self.assertLess(time.time() - start, 5)


class ChangedLicenseTests(helpers.TempDirTest):
    """An upstream change must never end as a clean check that an old note vouches for."""

    def setUp(self):
        super().setUp()
        self.layout = helpers.make_toolkit(self.tmp)
        self.root = self.layout.sources_dir / "alpha"
        self.root.mkdir(parents=True)
        self.args = ["--home", str(self.layout.home)]

    def run_check(self):
        return helpers.call_main(cl.main, ["check"] + self.args, root=self.layout.root)

    def test_scan_write_cannot_launder_an_added_restriction(self):
        (self.root / "LICENSE").write_text(MIT_TEXT)
        helpers.call_main(cl.main, ["scan", "--write"] + self.args, root=self.layout.root)
        (self.root / "LICENSE").write_text(MIT_TEXT + "\nCommercial use of the Software is prohibited.\n")
        code, out, _ = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("license_changed", out)
        helpers.call_main(cl.main, ["scan", "--write"] + self.args, root=self.layout.root)
        review = catalog.load_licenses(self.layout)["reviews"][0]
        self.assertEqual((review["spdx_detected"], review["review_status"]), ("LicenseRef-Custom", "needs_human_review"))
        self.assertEqual(self.run_check()[0], 1)  # still a mismatch with "verified MIT"

    def test_a_changed_manifest_or_detection_is_a_change(self):
        (self.root / "LICENSE").write_text(MIT_TEXT)
        src = make_source("alpha", license_status="custom_terms", redistribution_status="license_specific")
        old = dict(cl.merge_review(None, cl.scan_source(self.layout, src), src), notes="Read: fine.")
        (self.root / "package.json").write_text('{"license": "GPL-3.0"}')
        new = cl.merge_review(old, cl.scan_source(self.layout, src), src)
        self.assertEqual((new["review_status"], new.get("notes"), new["previous_notes"]), ("needs_human_review", None, "Read: fine."))
        (self.root / "package.json").unlink()
        other = dict(old, spdx_detected="Apache-2.0")  # the files are the same, what they are read as is not
        codes = {f.code: f.level for f in cl.check_source(self.layout, src, other, cl.scan_source(self.layout, src))}
        self.assertEqual(codes["license_changed"], "error")

    def test_a_utf16_or_huge_license_file(self):
        (self.root / "LICENSE").write_bytes(MIT_TEXT.encode("utf-16"))
        scan = cl.scan_source(self.layout, make_source("alpha"))
        self.assertEqual((scan["spdx_detected"], scan["copyright"]), ("MIT", ["Copyright (c) 2024 Jane Doe"]))
        (self.root / "LICENSE").write_text(MIT_TEXT + "x\n" * cl.MAX_LICENSE_BYTES)
        scan = cl.scan_source(self.layout, make_source("alpha"))
        self.assertEqual(scan["spdx_detected"], "LicenseRef-Custom")
        self.assertIn("over 1 MB", " ".join(scan["restrictions"]))


class OtherLicenseMaterialTests(helpers.TempDirTest):
    NAMES = ("src/icons/LUCIDE_LICENSE", "fonts/figtree.LICENSE.txt", "THIRD_PARTY_NOTICES.md", "packages/a/THIRD_PARTY_LICENSES",
             "src/nodes/materialx/DISCLAIMER.md", "assets/fonts/OFL.txt", "a/b/c/d/e/f/g/LICENSE", "dist/vendor/LICENSE.txt")

    def clone(self, **overrides):
        src = make_source("alpha", **overrides)
        layout = helpers.make_toolkit(self.tmp, sources=[src])
        root = layout.sources_dir / "alpha"
        shutil.rmtree(str(root), ignore_errors=True)
        for rel, text in [("LICENSE", MIT_TEXT), ("node_modules/x/LICENSE", CUSTOM)] + [(name, CUSTOM) for name in self.NAMES]:
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text, encoding="utf-8")
        return layout, src

    @unittest.skipUnless(os.name == "posix", "needs symbolic links")
    def test_licences_are_not_read_through_links(self):
        layout, _ = self.clone()
        root = layout.sources_dir / "alpha"
        (self.tmp / "elsewhere").mkdir()
        (self.tmp / "elsewhere" / "LICENSE").write_text(MIT_TEXT, encoding="utf-8")
        os.symlink(str(self.tmp / "elsewhere"), str(root / "linked"))
        os.symlink(str(root / "LICENSE"), str(root / "copy"))
        (self.tmp / "elsewhere" / "package.json").write_text('{"license": "GPL-3.0-only"}', encoding="utf-8")
        for name in ("LICENSE-2", "NOTICE", "docs/LICENSE", "docs/package.json"):
            (root / name).parent.mkdir(exist_ok=True)
            os.symlink(str(self.tmp / "elsewhere" / Path(name).name.replace("-2", "").replace("NOTICE", "LICENSE")), str(root / name))
        for rel, found in (("LICENSE", True), ("linked/LICENSE", False), ("copy", False), ("../../elsewhere/LICENSE", False), ("missing", False)):
            with self.subTest(rel):
                self.assertEqual(cl.declared_license_file(root, {"license_file": rel}) is not None, found)
        self.assertEqual([p.name for p in cl.find_license_files(root)], ["LICENSE"])
        nested = [p.relative_to(root).as_posix() for p in cl.find_license_files(root, nested=True, notices=True) + cl.license_material(root, [])[0]]
        self.assertFalse({"docs/LICENSE", "LICENSE-2", "NOTICE"} & set(nested), nested)
        self.assertEqual(cl.manifest_licenses(root), [])

    def test_found_by_name_at_any_depth(self):
        layout, src = self.clone()
        scan = cl.scan_source(layout, src)
        self.assertEqual(sorted(n["path"] for n in scan["nested_license_files"]), sorted(self.NAMES))
        self.assertEqual(scan["spdx_detected"], "MIT")
        found = {f.code: f for f in cl.check_source(layout, src, None, scan)}
        self.assertEqual(found["nested_licenses"].level, "warning")

    def test_recorded_exceptions_cover_them(self):
        parts = [{"path": top, "license": "NOASSERTION", "note": "Other terms."}
                 for top in ("src/", "./fonts", "THIRD_PARTY_NOTICES.md", "packages/a", "assets", "a/b", "dist")]
        layout, src = self.clone(license_exceptions=parts)
        codes = {f.code for f in cl.check_source(layout, src, None, cl.scan_source(layout, src))}
        self.assertNotIn("nested_licenses", codes)
        self.assertTrue({"license_exception", "recorded_licenses"} <= codes)
        out = helpers.call_main(cl.main, ["scan", "--home", str(layout.home)], root=layout.root)[1]
        self.assertIn("alpha:assets", out)
        self.assertIn("alpha:assets` (NOASSERTION): Other terms.", cl.render_attribution(layout))

if __name__ == "__main__":
    unittest.main()
