"""`design-sensei eval` options and output formats, and the whole-page fixtures."""

import json
import re
import shutil
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import ROOT, TempDirTest, call_main, run_cli

import design_eval as de
from dslib import evaluation
from dslib.evaluation import colors, report

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class FixtureTests(unittest.TestCase):
    def codes(self, path, levels=None):
        project = de.load_project(path)
        config = {"reduced_motion": "respect", "webgl_enabled": True, "allowed_dependencies": "minimal", "motion_intensity": 5,
                  "performance_budget": {"max_webgl_canvases": 1}}
        return [f for f in de.evaluate(project, config, {}) if levels is None or f.level in levels]

    def assert_clean(self, path):
        self.assertEqual([(f.code, f.path, f.line, f.message) for f in self.codes(path)], [])

    def test_false_positive_corpus_is_completely_clean(self):
        # JSX arrows and generics, SVG <image>, commented-out code, a partial, prose naming
        # libraries, Tailwind, Vue, Svelte, guarded motion
        self.assert_clean(FIXTURES / "false-positives")

    def test_well_designed_page_has_no_findings_including_style_tells(self):
        self.assert_clean(FIXTURES / "well-designed")

    def test_generic_page_collects_style_tells_but_cannot_fail_a_run(self):
        findings = self.codes(FIXTURES / "slop-page")
        tells = {f.code for f in findings if f.code.startswith("SLOP")}
        self.assertEqual(tells, {"SLOP-001", "SLOP-002", "SLOP-003", "SLOP-004", "SLOP-005", "SLOP-006", "SLOP-007", "SLOP-008",
                                 "SLOP-009", "SLOP-010", "SLOP-011", "SLOP-012", "SLOP-013"})
        self.assertTrue(all(f.level == "advisory" and f.message.startswith("heuristic:") for f in findings if f.code.startswith("SLOP")))
        self.assertEqual([f for f in findings if f.level in ("error", "warning")], [])

    def test_adversarial_page(self):
        codes = {f.code for f in self.codes(FIXTURES / "adversarial")}
        for code in ("A11Y-002", "A11Y-004", "A11Y-009", "A11Y-011", "A11Y-012", "A11Y-016", "MOT-001", "MOT-007", "TYPO-004", "SLOP-001"):
            self.assertIn(code, codes)

    def test_glass_hero_example_has_no_errors_or_warnings(self):
        self.assertEqual([f.as_dict() for f in self.codes(ROOT / "examples" / "glass-hero", ("error", "warning"))], [])


class CliTests(TempDirTest):
    def project(self, **files):
        root = self.tmp / "site"
        shutil.rmtree(root, ignore_errors=True)
        root.mkdir(parents=True)
        for name, text in files.items():
            (root / name.replace("__", ".")).write_text(text, encoding="utf-8")
        return root

    def run_eval(self, *argv):
        return call_main(de.main, [str(a) for a in argv] + ["--home", str(self.tmp / "home")])

    def report(self, root, *argv):
        code, out, err = self.run_eval(root, "--json", *argv)
        return code, json.loads(out)

    WARN_ONLY = ".a { transition: all 0.2s; }\n"

    def test_colour_values_that_overflow_or_recurse_are_left_alone(self):
        root = self.project(a__css=".a{color:oklch(0.5 1e999 30);background:#fff}\n.b{color:oklab(0.5 1e200 0);background:#fff}\n.c{color:"
                                   + "light-dark(" * 1200 + "#fff" + ",#000)" * 1200 + ";background:#fff}\n")
        code, data = self.report(root / "a.css", "--select", "A11Y-016")
        self.assertEqual((code, data["findings"], data["skipped"]["failed"]), (0, [], 0))

    def test_one_file_that_cannot_be_analysed_is_named_and_the_rest_still_checked(self):
        original = colors.check

        def breaks_on_b(ctx):
            if any(s.rel == "b.css" for s in ctx.sources):
                raise ZeroDivisionError("boom")
            original(ctx)

        root = self.project(a__css="p { color: #999999; background: #ffffff; }", b__css=".b { transition: all 1s }")
        with mock.patch.object(evaluation, "CHECKS", tuple(breaks_on_b if c is original else c for c in evaluation.CHECKS)):
            code, data = self.report(root)
            self.assertEqual(code, 3)
            self.assertEqual(data["skipped_files"], [{"path": "b.css", "reason": "ZeroDivisionError: boom"}])
            self.assertIn("A11Y-016", [f["rule"] for f in data["findings"]])
            self.assertEqual(self.report(root, "--strict")[0], 1)
            self.assertIn("could not be analysed: b.css (ZeroDivisionError: boom)", self.run_eval(root)[1])

    def test_a_check_that_no_single_file_breaks_is_named_and_dropped(self):
        def breaks_together(ctx):
            if len(ctx.sources) > 1:
                raise RecursionError("deep")

        root = self.project(a__css="a{}", b__css="b{}")
        with mock.patch.object(evaluation, "CHECKS", (breaks_together,) + evaluation.CHECKS):
            code, data = self.report(root)
        self.assertEqual((code, data["skipped_files"][0]["reason"], data["scanned_files"]), (3, "RecursionError: deep", 2))

    def test_a_directory_scan_leaves_out_what_is_not_product_code(self):
        bad = "<img src=x.png>"
        root = self.tmp / "site"
        names = ("a.html", "tests/t.html", "src/__tests__/t.jsx", "src/Card.test.jsx", "Card.stories.tsx", "fixtures/f.html", "__mocks__/m.js",
                 "x.min.js", "api.generated.ts", "legacy/old.html", "deep/er/mail.email.html")
        for name in names:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(bad, encoding="utf-8")
        (root / "gen.html").write_text("<!-- @generated -->\n" + bad, encoding="utf-8")
        (root / "bundle.js").write_text("var a=1;" * 2000, encoding="utf-8")
        data = self.report(root)[1]
        self.assertEqual((data["scanned_files"], data["skipped"]["excluded"]), (3, 10))
        data = self.report(root, "--exclude", "legacy/", "--exclude", "*.email.html")[1]
        self.assertEqual((data["scanned_files"], data["skipped"]["excluded"]), (1, 12))
        (root / ".design-sensei.yaml").write_text('eval_exclude: ["**/*.html"]\n', encoding="utf-8")
        code, _, err = self.run_eval(root)  # the project's own globs now match every page
        self.assertEqual(code, 2)
        self.assertIn("13 excluded", err)
        self.assertEqual(self.report(root / "tests" / "t.html")[1]["scanned_files"], 1)  # named: always read

    def test_fail_on_and_strict(self):
        root = self.project(a__css=self.WARN_ONLY)
        self.assertEqual(self.run_eval(root)[0], 0)
        self.assertEqual(self.run_eval(root, "--strict")[0], 1)
        self.assertEqual(self.run_eval(root, "--fail-on", "warning")[0], 1)
        self.assertEqual(self.run_eval(root, "--fail-on", "error")[0], 0)
        broken = self.project(a__html="<img src=x.png>")
        self.assertEqual(self.run_eval(broken)[0], 1)
        self.assertEqual(self.run_eval(broken, "--fail-on", "never")[0], 0)

    def test_advisory_findings_never_fail(self):
        root = self.project(a__css=".hero { background: linear-gradient(90deg, #6366f1, #a855f7); }")
        code, data = self.report(root, "--strict")
        self.assertEqual((code, [f["rule"] for f in data["findings"]]), (0, ["SLOP-001"]))
        self.assertTrue(data["findings"][0]["heuristic"])

    def test_select_and_ignore_accept_ids_and_prefixes(self):
        root = self.project(a__css=".a { transition: all 0.2s; }\n.b { transition: width 0.2s; }\nsmall { font-size: 9px; }\n")

        def rules(*argv):
            return sorted({f["rule"] for f in self.report(root, *argv)[1]["findings"]})

        self.assertEqual(rules("--select", "MOT"), ["MOT-004", "MOT-005"])
        self.assertEqual(rules("--select", "mot-005,TYPO-004"), ["MOT-005", "TYPO-004"])
        self.assertEqual(rules("--select", "MOT", "--ignore", "MOT-004"), ["MOT-005"])
        self.assertEqual(rules("--ignore", "MOT,ART"), ["TYPO-004"])
        code, _, err = self.run_eval(root, "--select", "NOPE-1")
        self.assertEqual(code, 2)
        self.assertIn("unknown rule id", err)
        self.assertEqual(self.run_eval(root, "--ignore", "MOT-999")[0], 2)

    def test_suppression_comment_covers_its_line_and_the_next_only(self):
        root = self.project(a__css="""/* design-sensei-ignore MOT-005 */
.a { transition: all 0.2s; }
.b { transition: all 0.2s; } /* design-sensei-ignore MOT-005 */

.c { transition: all 0.2s; }
/* design-sensei-ignore MOT-004 */
.d { transition: all 0.2s; }
""", b__html="<!-- design-sensei-ignore A11Y-001, PERF-001 -->\n<img src=x.png>\n")
        data = self.report(root, "--ignore", "ART")[1]
        # line 4 follows a comment that trails code, so it is not covered
        self.assertEqual([(f["rule"], f["line"]) for f in data["findings"]], [("MOT-005", 5), ("MOT-005", 7)])
        self.assertEqual(data["suppressed"], 4)

    def test_only_a_real_comment_suppresses_and_only_a_lone_one_reaches_the_next_line(self):
        root = self.project(a__css='.a { content: "/* design-sensei-ignore MOT-005 */"; transition: all 1s; }\n'
                                   ".b { color: red } /* design-sensei-ignore MOT-005 */\n.c { transition: all 1s; }\n",
                            b__html="<p>design-sensei-ignore A11Y-001</p>\n<img src=x.png width=1 height=1>\n"
                                    "<!-- design-sensei-ignore A11Y-001:\n  a tracking pixel -->\n<img src=y.png width=1 height=1>\n",
                            c__jsx='const a = "// design-sensei-ignore A11Y-001";\n<img src={a} width="1" height="1" />\n'
                                   'export default () => <>\n  {/* design-sensei-ignore A11Y-001 */}\n  <img src="z" width="1" height="1" />\n</>\n')
        data = self.report(root, "--ignore", "ART,RESP,MOT-001")[1]
        self.assertEqual(sorted((f["rule"], f["file"], f["line"]) for f in data["findings"]),
                         [("A11Y-001", "b.html", 2), ("A11Y-001", "c.jsx", 2), ("MOT-005", "a.css", 1), ("MOT-005", "a.css", 3)])
        self.assertEqual(data["suppressed"], 2)

    def test_options_that_would_check_nothing_or_clash_are_usage_errors(self):
        root = self.project(a__html="<img src=x.png>")
        for argv in (("--select", ","), ("--select", ""), ("--ignore", " , "), ("--select", "SL"), ("--json", "--format", "sarif")):
            with self.subTest(argv):
                code, out, err = self.run_eval(root, *argv)
                self.assertEqual((code, out), (2, ""), err)
        for argv in (("--json", "--format", "json"), ("--format", "json")):
            code, out, err = self.run_eval(root, *argv)
            self.assertEqual((code, json.loads(out)["scanned_files"]), (1, 1), err)
        self.assertEqual({f["rule"] for f in self.report(root, "--select", "A11Y-00")[1]["findings"]} - {"A11Y-001", "A11Y-003", "A11Y-006", "A11Y-009"}, set())

    def test_a_line_break_in_a_file_name_does_not_start_a_report_line(self):
        root = self.project()
        try:
            (root / "a\nERROR evil.html").write_text("<img src=x.png>", encoding="utf-8")
        except OSError:
            self.skipTest("this file system refuses line breaks in names")
        out = self.run_eval(root)[1]
        self.assertIn("a\\nERROR evil.html", out)
        self.assertEqual([line for line in out.split("\n") if line.startswith("ERROR")], [])

    def test_json_schema(self):
        code, data = self.report(self.project(a__html="<img src=x.png>"))
        self.assertEqual(code, 1)
        self.assertEqual(data["schema_version"], 3)
        for key in ("target", "scanned_files", "skipped", "suppressed", "summary", "findings", "not_statically_checkable"):
            self.assertIn(key, data)
        finding = data["findings"][0]
        for key in ("rule", "severity", "category", "file", "line", "message", "hint", "code", "level", "path"):
            self.assertIn(key, finding)
        self.assertEqual(sorted(data["summary"]), sorted(de.CATEGORIES))

    def test_text_output_groups_by_category_and_caps_repeats(self):
        root = self.project(a__css="".join(".a%d { transition: all 0.2s; }\n" % i for i in range(20)))
        out = self.run_eval(root)[1]
        self.assertIn("== motion ==", out)
        self.assertEqual(len(re.findall(r"WARNING a\.css", out)), report.MAX_PER_RULE_AND_FILE)
        self.assertIn("12 more MOT-005", out)
        self.assertEqual(len(re.findall(r"WARNING a\.css", self.run_eval(root, "--verbose")[1])), 20)

    def test_sarif(self):
        root = self.project(a__html="<img src=x.png>")
        code, out, _ = self.run_eval(root, "--format", "sarif")
        data = json.loads(out)
        self.assertEqual((code, data["version"]), (1, "2.1.0"))
        run = data["runs"][0]
        ids = [r["id"] for r in run["tool"]["driver"]["rules"]]
        for result in run["results"]:
            self.assertEqual(ids[result["ruleIndex"]], result["ruleId"])
            self.assertGreaterEqual(result["locations"][0]["physicalLocation"]["region"]["startLine"], 1)
        self.assertIn("A11Y-001", ids)

    def test_sarif_locations_are_uri_references(self):
        root = self.tmp / "odd names"
        root.mkdir()
        (root / "my page #1.html").write_text("<img src=x.png>", encoding="utf-8")
        run = json.loads(self.run_eval(root, "--format", "sarif")[1])["runs"][0]
        uris = {r["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] for r in run["results"]}
        self.assertEqual({u.rsplit("/", 1)[-1] for u in uris}, {"my%20page%20%231.html"})

    def test_github_annotations_escape_their_fields(self):
        root = self.project(a__html="<img src=x.png>")
        code, out, _ = self.run_eval(root, "--format", "github")
        self.assertEqual(code, 1)
        line = next(row for row in out.splitlines() if "A11Y-001" in row)
        self.assertTrue(line.startswith("::error file="), line)
        self.assertIn(",line=1,title=A11Y-001::", line)
        self.assertEqual(report._escape("a%b\nc"), "a%25b%0Ac")
        self.assertEqual(report._escape("C:,x", True), "C%3A%2Cx")

    def test_rules_listing_is_complete_and_needs_no_path(self):
        code, out, _ = self.run_eval("--rules")
        self.assertEqual(code, 0)
        for rule in de.RULES:
            self.assertIn(rule, out)
        listed = json.loads(self.run_eval("--rules", "--json")[1])["rules"]
        self.assertEqual(sorted(r["id"] for r in listed), sorted(de.RULES))
        self.assertEqual(self.run_eval()[0], 2)

    def test_through_the_design_sensei_command(self):
        root = self.project(a__css=self.WARN_ONLY)
        code, out, err = run_cli(["eval", str(root), "--home", str(self.tmp / "home"), "--fail-on", "warning"])
        self.assertEqual(code, 1, err)
        self.assertIn("MOT-005", out)

    def test_unsupported_and_empty_targets_are_usage_errors(self):
        root = self.project(notes__txt="hello")
        self.assertEqual(self.run_eval(root)[0], 2)
        code, _, err = self.run_eval(root / "notes.txt")
        self.assertEqual(code, 2)
        self.assertIn("unsupported", err)


if __name__ == "__main__":
    unittest.main()
