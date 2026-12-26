"""Hostile or oversized input must not hang or crash ``eval``; the lookups that keep it fast must not change results."""

import json
import os
import subprocess
import sys
import tracemalloc
import unittest
from unittest import mock

from tests import helpers
import design_eval as de
from dslib import htmlscan
from dslib.evaluation import colors, jsexpr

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
    # an opening quote that no other closes must not be tried again from every later quote
    "unclosed-bound-class": ("a.vue", "<template><p :class=\"'" + "\\'" * 200000 + "\">x</p></template>"),
    "unclosed-bound-styles": ("a.vue", "<template>" + ("<p :style=\"{'" + "\\'" * 9000 + "}\">x</p>") * 25 + "</template>"),
    "almost-a-mixin-call": ("a.less", "p{.a" + " " * 200000 + "x;.b" + " > .c" * 40000 + " d;color:red}"),
    "unclosed-svelte-block": ("a.svelte", "{#if '" + "\\'" * 200000 + "}<p>x</p>{/if}"),
    # each level of nesting once repeated the selectors of all the levels above it
    "wide-elements": ("a.html", "<!doctype html><title>t</title>" + '<div style="width: 624px">x</div>' * 15000),
    "wide-elements-nested": ("a.html", "<!doctype html><title>t</title>" + '<div style="width: 624px">' * 15000),
    "siblings-without-outline": ("a.jsx", "export const A = () => <div>" + '<button className="outline-none">x</button>' * 6000 + "</div>;\n"),
    # patterns that began again at each repetition of what they look for
    "row-of-digits": ("a.jsx", '<button className="max-sm:p-[' + "1" * 120000 + 'x]">a</button>;\n'),
    "row-of-icons": ("a.jsx", 'import { X } from "' + "-icons-a" * 25000 + '.";\n'),
    "row-of-names": ("a.scss", "@keyframes a { to { left: 1px } }\n.x{@include " + "respect" * 23000 + ";animation:a 1s}"),
    "row-of-brackets": ("a.css", "[" * 50000 + "{outline:none}"),
    "row-of-letters": ("a.jsx", "const s = { width: 1 };\nconst " + "a" * 120000 + " = 1;\nexport const A = () => <img src='a.png' alt='' style={s} />;\n"),
    "durations-of-others": ("a.css", "@keyframes a { to { left: 1px } }\n" + "".join(".l%d .card{animation-name:a}.m%d .card{animation-duration:1s}" % (i, i) for i in range(4000))
                            + "@media (prefers-reduced-motion: reduce){.card{animation:none}}"),
    "row-of-utilities": ("a.jsx", '<button className="outline-none ' + "focus:top-0 " * 40000 + '">a</button>;\n'),
    "row-of-declarations": ("a.css", "*{opacity:1}" * 200 + ",".join(".a%d:focus" % i for i in range(48)) + "{outline:none;" + "opacity:1;" * 30000 + "}"),
    # a name that stands for a hundred others, each of them for a hundred more
    "query-bomb": ("a.css", "@custom-media --a %s;\n" % ("(--a) " * 160) + "@media (--a) { .a { color: red } }\n" * 400),
}

CONFIG = {"reduced_motion": "respect", "webgl_enabled": True, "allowed_dependencies": "minimal", "motion_intensity": 5,
          "performance_budget": {"max_webgl_canvases": 1}}


class HostileInput(helpers.TempDirTest):
    def run_eval(self, name, content, *extra, timeout=SECONDS):
        site = self.tmp / "site"
        site.mkdir(exist_ok=True)
        (site / name).write_text(content, encoding="utf-8")
        env = dict(os.environ, DESIGN_SENSEI_HOME=str(self.tmp / "home"), PYTHONDONTWRITEBYTECODE="1")
        try:
            # the file is named: a directory scan would leave out the one-line inputs as minified
            return subprocess.run([sys.executable, SCRIPT, str(site / name)] + list(extra), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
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

    def test_a_stylesheet_nested_without_end_is_left_out_by_name(self):
        nested = "@media (min-width: 1px) { .a { outline: none }\n"  # each level once repeated the conditions of all above it
        self.assertEqual(self.report("a.css", nested * 60 + "}" * 60)["scanned_files"], 1)
        data = self.report("a.css", nested * 9500 + "}" * 9500, exits=(3,), timeout=10)
        self.assertEqual(data["skipped_files"], [{"path": "a.css", "reason": "ValueError: blocks nested deeper than 64 levels"}])

    def test_braces_that_never_close_are_read_in_linear_memory(self):
        # once quadratic: 6 kB of the first input took 500 MB
        for dialect, text in (("svelte", "{a " * 2000), ("astro", "<div>{x && (" * 600), ("astro", "<p a={<b c={" * 600),
                              ("svelte", '{"{" ' * 1500), ("jsx", "<a>{x && " * 800)):
            with self.subTest(text[:12]):
                tracemalloc.start()
                try:
                    htmlscan.scan(text, dialect)
                    peak = tracemalloc.get_traced_memory()[1]
                finally:
                    tracemalloc.stop()
                self.assertLess(peak, 400 * len(text))

    def test_many_comments_are_not_quadratic(self):
        self.report("a.css", "/**/" * 140000, timeout=10)

    def test_many_blank_lines_are_not_quadratic(self):
        self.report("a.jsx", "const A = () => <div style={{" + "\n" * 200000 + "}}>x</div>\n", timeout=10)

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


class Memory(helpers.TempDirTest):
    def test_it_does_not_grow_with_classes_or_variables_times_elements(self):
        names = " ".join("c%d" % i for i in range(3000))
        variables = "".join("--v%d:#000;" % i for i in range(3000))
        pages = {"classes": '<body class="%s">%s</body>' % (names, "<b class=z>x</b>" * 4000),
                 "variables": "<style>:root{%s}</style><body>%s</body>" % (variables, '<b style="--x:1">x</b>' * 4000)}
        for label, body in pages.items():
            with self.subTest(label):
                site = self.tmp / label
                site.mkdir()
                (site / "index.html").write_text("<!doctype html><html lang=en>%s</html>" % body, encoding="utf-8")
                project = de.load_project(site)
                tracemalloc.start()
                try:
                    de.evaluate(project, dict(CONFIG), {})
                    peak = tracemalloc.get_traced_memory()[1]
                finally:
                    tracemalloc.stop()
                self.assertLess(peak, 200_000_000)


class Budgets(helpers.TempDirTest):
    def test_what_the_matching_budget_leaves_out_is_counted(self):
        for name in ("a.html", "b.html"):
            (self.tmp / name).write_text("<!doctype html><html lang=en><style>p.a { color: #000 }</style><body>%s</body></html>" % ('<p class="a">x</p>' * 5),
                                         encoding="utf-8")
        project = de.load_project(self.tmp)
        with mock.patch.object(colors, "MAX_MATCH_ATTEMPTS", 2):
            de.evaluate(project, dict(CONFIG), {})
        self.assertEqual(project.unverified_contrast, 8)


class Strings(unittest.TestCase):
    def test_an_unterminated_quote_does_not_change_what_is_read_after_the_line(self):
        found = [m.group() for m in jsexpr.strings_in("x('a', \"it's\", 'open\\' \n 'b', `c\nd`, 'e)")]
        self.assertEqual(found, ["'a'", '"it\'s"', "'b'", "`c\nd`"])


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
