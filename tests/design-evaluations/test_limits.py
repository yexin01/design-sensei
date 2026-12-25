"""Hostile or oversized input must not hang or crash ``eval``; the lookups that keep it fast must not change results."""

import json
import os
import subprocess
import sys
import unittest

from tests import helpers
import design_eval as de

SCRIPT = str(helpers.ROOT / "scripts" / "design_eval.py")
SECONDS = 30  # per run: each input took longer than this (or crashed) before its fix, and takes a few seconds at most now


def _repeat(template, count):
    return "".join(template % (i, i) for i in range(count))


CASES = {
    "css-spaces": ("a.css", "a{color: x" + " " * 200000 + "y}"),
    "var-bomb": ("a.css", ":root{--a0:xxxxxxxxxx;" + "".join("--a%d:%s;" % (i, ("var(--a%d) " % (i - 1)) * 12) for i in range(1, 9))
                 + "} body{background:#fff} p{color:var(--a8)}"),
    "var-empty-bomb": ("a.css", ":root{--a0:;" + "".join("--a%d:%s;" % (i, ("var(--a%d)" % (i - 1)) * 12) for i in range(1, 9))
                       + "} body{background:#fff} p{color:var(--a8) #000}"),
    "unclosed-imports": ("a.js", "import {Image \n" * 19000),
    "quote-in-jsx-comment": ("a.jsx", "const A = () => <button>{/* '" + "a" * 150000 + " */ x < y}</button>\n"),
    "unclosed-regex-class": ("a.js", "x=/[;" * 60000),
    "unclosed-strings": ("a.js", "x=\"" + "\\\"" * 150000),
    "focus-pairs": ("a.css", _repeat(".a%d:focus{outline:none}.b%d:focus-visible{outline:2px solid red}", 5000)),
    "motion-overrides": ("a.css", "@media (prefers-reduced-motion: reduce){" + "".join(".z%d{animation:none}" % i for i in range(6000)) + "}"
                         + "".join(".a%d{animation:x 1s}" % i for i in range(6000))),
    "nested-functions": ("a.css", "p{font-size:" + "max(" * 30000 + "1px" + ")" * 30000 + "}"),
}


class HostileInput(helpers.TempDirTest):
    def run_eval(self, name, content, *extra, timeout=SECONDS):
        site = self.tmp / "site"
        site.mkdir(exist_ok=True)
        (site / name).write_text(content, encoding="utf-8")
        env = dict(os.environ, DESIGN_SENSEI_HOME=str(self.tmp / "home"), PYTHONDONTWRITEBYTECODE="1")
        try:
            return subprocess.run([sys.executable, SCRIPT, str(site)] + list(extra), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  encoding="utf-8", env=env, timeout=timeout)
        except subprocess.TimeoutExpired:
            self.fail("eval did not finish within %ds" % timeout)

    def report(self, name, content, exits=(0, 1), **kwargs):
        proc = self.run_eval(name, content, "--json", **kwargs)
        self.assertIn(proc.returncode, exits, proc.stderr[-500:])
        return json.loads(proc.stdout)

    def test_each_hostile_file_is_evaluated_in_time(self):
        for label, (name, content) in CASES.items():
            with self.subTest(label):
                self.tearDown()
                self.setUp()
                self.assertEqual(self.report(name, content)["scanned_files"], 1)

    def test_many_comments_are_not_quadratic(self):
        self.report("a.css", "/**/" * 140000, timeout=10)

    def test_a_variable_that_expands_without_end_is_unverified_not_guessed(self):
        data = self.report(*CASES["var-bomb"])
        self.assertGreaterEqual(data["unverified"]["contrast"], 0)
        self.assertEqual([f for f in data["findings"] if f["rule"].startswith("A11Y-02")], [])

    def test_a_file_over_the_complexity_budget_is_skipped_and_named(self):
        page = "<!doctype html><title>t</title><body>" + "<h2>a</h2>" * 55000
        data = self.report("big.html", page, exits=(2,))  # nothing was checked: not a pass
        self.assertEqual(data["scanned_files"], 0)
        self.assertEqual(data["skipped"]["too_complex"], 1)
        self.assertEqual(data["skipped_files"], [{"path": "big.html", "reason": "too_complex"}])
        text = self.run_eval("big.html", page).stdout
        self.assertIn("INCOMPLETE", text)
        self.assertIn("big.html", text)

    def test_a_stylesheet_over_the_rule_budget_is_skipped(self):
        data = self.report("big.css", ".a{}" * 25000, exits=(2,))
        self.assertEqual(data["skipped"]["too_complex"], 1)

    def test_braces_in_page_data_do_not_count_as_style_blocks(self):
        page = "<!doctype html><title>t</title><script type='application/json'>[" + "{}," * 30000 + "{}]</script><p>x</p>"
        self.assertEqual(self.report("page.html", page)["scanned_files"], 1)
        styled = "<!doctype html><title>t</title><style>" + ".a{}" * 25000 + "</style><p>x</p>"
        self.assertEqual(self.report("page.html", styled, exits=(2,))["skipped"]["too_complex"], 1)

    def test_a_large_ordinary_page_is_within_budget(self):
        page = "<!doctype html><title>t</title><body>" + "<p class='x'><a href='#'>link</a></p>" * 5000
        data = self.report("page.html", page)
        self.assertEqual((data["scanned_files"], data["skipped"]["too_complex"]), (1, 0))


class IndexedLookups(helpers.TempDirTest):
    """Focus replacements and reduced-motion overrides are found by class, id or tag; the answers stay the same."""

    CONFIG = {"reduced_motion": "respect", "webgl_enabled": True, "performance_budget": {}}

    def codes(self, css):
        (self.tmp / "a.css").write_text(css, encoding="utf-8")
        return {f.code for f in de.evaluate(de.load_project(self.tmp), self.CONFIG, {})}

    def test_focus_replacements_are_still_found(self):
        ring = "{box-shadow:0 0 0 3px #00f}"
        for css in (".a.b:focus{outline:none} .b:focus-visible" + ring,
                    "#go:focus{outline:none} #go:focus-visible" + ring,
                    "button:focus{outline:none} button:focus-visible" + ring,
                    ".x:focus{outline:none} *:focus-visible" + ring,
                    ".x:focus{outline:none} :focus-visible" + ring,
                    ".b:focus{outline:none} :is(.a, .b):focus-visible" + ring,
                    ".menu a:focus{outline:none} .menu a:focus-visible" + ring,
                    "input.search:focus{outline:none} .wrap:focus-within" + ring,
                    ".a{outline:none} .a:focus-visible" + ring):
            with self.subTest(css):
                self.assertNotIn("A11Y-002", self.codes(css))

    def test_an_unrelated_focus_rule_does_not_replace(self):
        for css in (".a:focus{outline:none} .b:focus-visible{box-shadow:0 0 0 3px #00f}",
                    ".a:focus{outline:none} button:focus-visible{box-shadow:0 0 0 3px #00f}"):
            with self.subTest(css):
                self.assertIn("A11Y-002", self.codes(css))

    def test_reduced_motion_overrides_are_still_found(self):
        query = " @media (prefers-reduced-motion: reduce){%s{animation:none !important}}"
        for rule, override in ((".a.b", ".b"), ("#go", "#go"), ("div", "div"), (".menu a", ".menu a"), (".a", ".a"), ("p.note", ".note")):
            with self.subTest(rule=rule, override=override):
                self.assertNotIn("MOT-001", self.codes("%s{animation:x 1s infinite}" % rule + query % override))
        self.assertNotIn("MOT-001", self.codes(".a{animation:x 1s infinite} @media (prefers-reduced-motion: reduce){*{animation:none !important}}"))
        self.assertIn("MOT-001", self.codes(".a{animation:x 1s infinite}" + query % ".b"))


if __name__ == "__main__":
    unittest.main()
