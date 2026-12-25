"""Regression tests for defects found by an audit of the static evaluator (B9-B13, B16)."""

import json
import unittest
from pathlib import Path

from tests import helpers
from tests.helpers import make_source
import design_eval as de

FIXTURES = Path(__file__).resolve().parent / "fixtures"

BASE_CONFIG = {"reduced_motion": "respect", "webgl_enabled": True, "allowed_dependencies": "minimal",
               "motion_intensity": 5, "performance_budget": {"max_webgl_canvases": 1}}


class Base(helpers.TempDirTest):
    def setUp(self):
        super().setUp()
        sources = [make_source(s) for s in ("alpha", "fancy", "astryx", "lenis", "react-three-fiber")]
        sources.append(make_source("gsap", license="LicenseRef-X", license_status="custom_terms", redistribution_status="license_specific"))
        sources.append(make_source("skiper-ui", license="NONE", license_status="none_found", redistribution_status="unresolved"))
        self.layout = helpers.make_toolkit(self.tmp, sources=sources)
        self.sources = {s["id"]: s for s in __import__("dslib.catalog", fromlist=["x"]).load_sources(self.layout)}
        self.base = ["--root", str(self.layout.root), "--home", str(self.layout.home)]

    def site(self, files, name="site"):
        root = self.tmp / name
        for rel, text in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return root

    def findings(self, path, **config):
        cfg = dict(BASE_CONFIG, **config)
        return de.evaluate(de.load_project(Path(path)), cfg, self.sources)

    def codes(self, path, **config):
        return {f.code for f in self.findings(path, **config)}

    def cli(self, *argv):
        return helpers.call_main(de.main, list(argv) + self.base)


class B9FalseNegatives(Base):
    """A page with many real defects must not come out clean."""

    def test_adversarial_page_is_flagged(self):
        codes = self.codes(FIXTURES / "adversarial")
        for expected in ("A11Y-002", "A11Y-004", "A11Y-009", "A11Y-011", "A11Y-012", "A11Y-016", "TYPO-004", "MOT-001", "MOT-007", "SLOP-001"):
            self.assertIn(expected, codes)

    def test_unrelated_match_media_is_not_reduced_motion_handling(self):
        site = self.site({"index.html": "<p>x</p><style>.s{animation: a 1s infinite}</style>"
                                        "<script>if (matchMedia('(min-width:600px)').matches) {}</script>"})
        self.assertIn("MOT-001", self.codes(site))

    def test_one_reduced_motion_query_does_not_silence_other_rules(self):
        css = (".a{animation: x 1s infinite} @media (prefers-reduced-motion: reduce){.a{animation:none}}"
               ".b{animation: y 2s infinite}")
        found = [f for f in self.findings(self.site({"s.css": css})) if f.code == "MOT-001"]
        self.assertEqual(len(found), 1, [f.as_dict() for f in found])
        self.assertIn(".b", found[0].message)

    def test_one_focus_visible_does_not_silence_every_outline_removal(self):
        css = "a:focus-visible{outline:2px solid #000}\nbutton{outline:0px}"
        found = [f for f in self.findings(self.site({"s.css": css})) if f.code == "A11Y-002"]
        self.assertEqual([f.line for f in found], [2], [f.as_dict() for f in found])

    def test_reduced_motion_handled_in_one_js_file_does_not_cover_another(self):
        site = self.site({
            "a.jsx": "import {motion, useReducedMotion} from 'motion/react'; export const A=()=>{const r=useReducedMotion(); return <motion.div animate={{x: r?0:10}}/>}",
            "b.jsx": "import {motion} from 'motion/react'; export const B=()=> <motion.div animate={{x: 10}}/>",
        })
        self.assertEqual({f.path for f in self.findings(site) if f.code == "MOT-001"}, {"b.jsx"})


class OutOfGamutContrast(Base):
    """oklch(0.52 0.2 195) on white is 5.27:1 gamut mapped but 4.34:1 as Chromium paints it: it must be reported."""

    RULE = ".x { color: oklch(0.52 0.2 195); background: #ffffff; }"

    def a11y(self, files, name):
        return [f.message for f in self.findings(self.site(files, name=name)) if f.code == "A11Y-016"]

    def test_document_rule_and_component_passes_use_the_worse_rendering(self):
        document = self.a11y({"index.html": "<!doctype html><html lang=en><style>%s</style><body><p class=x>Text</p></body></html>" % self.RULE}, "doc")
        rule = self.a11y({"s.css": self.RULE}, "rule")
        component = self.a11y({"A.jsx": "export default () => <p style={{color: 'oklch(0.52 0.2 195)', backgroundColor: '#ffffff'}}>Text</p>"}, "jsx")
        for found in (document, rule, component):
            self.assertEqual(len(found), 1, (document, rule, component))
            self.assertIn("4.34:1", found[0])
            self.assertIn("#00878c on #ffffff", found[0])
            self.assertIn("out of sRGB", found[0])


class B10FalsePositives(Base):
    def test_valid_jsx_and_comments_are_clean(self):
        site = self.site({"A.jsx": "export default function A() {\n  return (<div>\n    <img onLoad={() => x} alt=\"ok\" src=\"a.png\" width=\"1\" height=\"1\" />\n"
                                   "    <svg><image href=\"a.png\" /></svg>\n    {/* <img src=\"b.png\"> */}\n    // <img src=c.png>\n  </div>);\n}\n",
                          "s.css": "/* transition: all is bad */\n.a { transition: border-top-color .2s; }\n@media (min-width: 10em) { .a { color: red } }\n"})
        bad = {"A11Y-001", "PERF-001", "MOT-004", "MOT-005"}
        self.assertEqual(bad & self.codes(site), set(), [f.as_dict() for f in self.findings(site)])

    def test_html_partial_is_not_a_document(self):
        site = self.site({"partials/header.html": "<header><h2>Menu</h2></header>\n"})
        self.assertEqual(self.codes(site) & {"RESP-001", "A11Y-003", "A11Y-006", "A11Y-009", "A11Y-010"}, set())
        self.assertEqual(self.cli(str(site))[0], 0)


class B11Provenance(Base):
    def test_bare_words_are_not_provenance_evidence(self):
        site = self.site({"a.js": "// a fancy little hover effect\n// see https://example.com/#astryx\n// handled by lenis, a gsap free approach\nexport const x = 1;\n"})
        self.assertEqual(self.codes(site) & {"PROV-001", "PROV-002", "PROV-003", "MOT-001"}, set())

    def test_explicit_credit_is_still_reported(self):
        site = self.site({"a.js": "// adapted from alpha\nexport const x = 1;\n"})
        self.assertIn("PROV-001", self.codes(site))

    def test_dependency_and_import_evidence(self):
        site = self.site({"a.js": "import gsap from 'gsap';\ngsap.to('.x', {x: 1});\n"})
        self.assertIn("PROV-003", self.codes(site))
        self.assertNotIn("PROV-002", self.codes(site))


class B12Inputs(Base):
    def test_unsupported_single_file_is_a_usage_error(self):
        target = self.tmp / "hostname"
        target.write_text("box\n")
        code, _, err = self.cli(str(target))
        self.assertEqual(code, 2)
        self.assertIn("unsupported", err)

    def test_file_cap_is_enforced_and_reported(self):
        site = self.site({"f%03d.css" % i: "a{}" for i in range(605)})
        code, out, _ = self.cli(str(site), "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["scanned_files"], 600)
        self.assertEqual(data["skipped"]["over_file_limit"], 5)
        self.assertIn("TECH-006", [f["code"] for f in data["findings"]])
        self.assertIn("600 of 605", self.cli(str(site))[1])


class B13PackageJson(Base):
    def test_odd_package_json_is_a_finding_not_a_crash(self):
        for i, text in enumerate(("[1,2]", '{"dependencies":"x"}', "not json", "null", '"s"')):
            site = self.site({"package.json": text, "a.css": "a{}"}, name="p%d" % i)
            self.assertIn("TECH-004", self.codes(site), text)


class B16Config(Base):
    def test_low_motion_intensity_is_stricter(self):
        site = self.site({"s.css": ".a{animation: x 1s infinite}@media (prefers-reduced-motion: reduce){.a{animation:none}}"})
        self.assertNotIn("MOT-008", self.codes(site, motion_intensity=5))
        self.assertIn("MOT-008", self.codes(site, motion_intensity=2))

    def test_webgl_disabled_flags_three_imports(self):
        site = self.site({"a.js": "import * as THREE from 'three';\n"})
        found = [f for f in self.findings(site, webgl_enabled=False) if f.code == "PERF-005"]
        self.assertEqual([f.level for f in found], ["error"])

    def test_unchecked_budget_keys_are_reported(self):
        site = self.site({"a.css": "a{}"})
        code, out, _ = self.cli(str(site), "--json")
        keys = json.loads(out)["not_statically_checkable"]
        self.assertEqual(code, 0)
        self.assertTrue({"performance_budget.lcp_ms", "performance_budget.initial_js_kb", "performance_budget.cls"} <= set(keys), keys)
        self.assertIn("not statically checkable", self.cli(str(site))[1])


if __name__ == "__main__":
    unittest.main()
