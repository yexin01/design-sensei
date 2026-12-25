"""The markup and stylesheet scanners behind `design-sensei eval`."""

import random
import unittest

from tests.helpers import TempDirTest

import design_eval as de
from dslib import cssscan
from dslib.htmlscan import scan


def elements(result):
    return [n.name for n in result.nodes]


class MarkupScannerTests(unittest.TestCase):
    def test_jsx_attribute_expressions_may_contain_angle_brackets(self):
        result = scan('const a = <img onLoad={() => n > 1 && done()} alt="x" />;', "jsx")
        self.assertEqual(elements(result), ["img"])
        self.assertEqual(result.nodes[0].static("alt"), "x")
        self.assertEqual(result.nodes[0].line, 1)

    def test_tags_inside_strings_comments_templates_and_regexes_are_not_elements(self):
        code = "// <a>\n/* <b> */\nconst s = '<c>';\nconst t = `<d>`;\nconst r = /<e>/g;\nconst x = <f>{/* <g/> */}</f>;\n"
        self.assertEqual(elements(scan(code, "jsx")), ["f"])

    def test_generics_and_comparisons_are_not_elements(self):
        code = "const p = <T,>(v: T) => v;\nconst q = <T>(v: T) => v;\nif (a < b && c > d) {}\nconst [s] = useState<string>('');\n"
        self.assertEqual(elements(scan(code, "jsx")), [])

    def test_nesting_lines_and_member_names(self):
        result = scan("x = (\n  <ul>\n    <motion.li key={i}>\n      text\n    </motion.li>\n  </ul>\n);", "jsx")
        self.assertEqual(elements(result), ["ul", "motion.li"])
        self.assertEqual([n.line for n in result.nodes], [2, 3])
        self.assertIs(result.nodes[1].parent, result.nodes[0])

    def test_html_implied_end_tags_and_comments(self):
        result = scan("<!doctype html><p>one<p>two<div>three</div><!-- <img> -->", "html")
        self.assertTrue(result.has_doctype)
        self.assertEqual(elements(result), ["p", "p", "div"])
        self.assertIsNone(result.nodes[2].parent)

    def test_vue_and_svelte(self):
        vue = scan('<template><div @click="go(a > b)" :class="{on: x}"></div></template>\n<script>const n = 1 < 2</script>', "vue")
        self.assertIn("div", elements(vue))
        self.assertTrue(next(vue.find("div")).has("@click"))
        svelte = scan("<script>let c = 0;</script>\n{#if c < 2}<button on:click={() => c++}>+</button>{/if}", "svelte")
        self.assertEqual(next(svelte.find("button")).text(), "+")

    def test_imports(self):
        specs = [s for s, _ in scan('import a from "gsap";\nconst b = require("three");\n// import x from "no"\nawait import("lenis");', "js").imports]
        self.assertEqual(sorted(specs), ["gsap", "lenis", "three"])


class StylesheetScannerTests(unittest.TestCase):
    def rules(self, text, **kw):
        return list(cssscan.style_rules(cssscan.parse(text, **kw)))

    def test_comments_at_rules_and_lines(self):
        found = self.rules("/* a { x: 1 } */\n@media (prefers-reduced-motion: reduce) {\n  .a, .b:hover { color: red !important; }\n}\n")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].selectors, (".a", ".b:hover") if isinstance(found[0].selectors, tuple) else [".a", ".b:hover"])
        self.assertEqual(found[0].context[0][0], "media")
        self.assertIn("reduced-motion", found[0].context[0][1])
        self.assertTrue(found[0].decls[0].important)
        self.assertEqual(found[0].decls[0].line, 3)

    def test_strings_may_contain_braces_and_semicolons(self):
        found = self.rules('.a::after { content: "};{"; color: red; }')
        self.assertEqual([d.prop for d in found[0].decls], ["content", "color"])

    def test_nesting_resolves_selectors(self):
        selectors = [s for rule in self.rules(".card { color: red; & .title { color: blue; } &:hover { color: green; } }") for s in rule.selectors]
        self.assertEqual(sorted(selectors), [".card", ".card .title", ".card:hover"])

    def test_unbalanced_input_does_not_raise(self):
        for text in ("a {", "}", "@media {", "a { b: url(", "/*", '"', "a{}}}}{{{"):
            self.rules(text)


class RobustnessTests(TempDirTest):
    """Truncated or odd input must produce findings or nothing, never a traceback."""

    def evaluate(self, name, text):
        root = self.tmp / "p"
        root.mkdir(exist_ok=True)
        for old in root.iterdir():
            old.unlink()
        (root / name).write_text(text, encoding="utf-8")
        return de.evaluate(de.load_project(root), {"webgl_enabled": False, "motion_intensity": 2, "allowed_dependencies": "none"}, {})

    def test_regressions_found_by_fuzzing(self):
        for name, text in (("a.scss", "a { background: ; color: #000; }"), ("a.css", "a { background: var(--x, ); }"),
                           ("a.css", "h1 { font-size: clamp(1rem, 2vw, 2rem"), ("a.css", "h1 { font-size: clamp("),
                           ("a.css", "h1 { font: max(max(max( serif; }"), ("a.jsx", "const a = <div style={{"), ("a.html", "<div class='")):
            self.evaluate(name, text)

    def test_random_truncation_and_noise(self):
        seed = ('<template><div class="a" @click="x"><img src="a.png"></div></template>\n<script>const s = `t ${a ? <b/> : 1}`;</script>\n'
                "<style>:root{--a:#123}.a{color:var(--a);transition:all 1s}@media (x){.b{height:100vh}}</style>\n")
        noise = ["<", ">", "{", "}", '"', "'", "`", "/", "/*", "<!--", "${", "@", ":", ";", "(", ")", "\\", "</", "=>"]
        rng = random.Random(3)
        for _ in range(150):
            text = seed[:rng.randrange(len(seed))] + "".join(rng.choice(noise) for _ in range(rng.randrange(12))) + seed[rng.randrange(len(seed)):]
            self.evaluate("a" + rng.choice([".html", ".vue", ".svelte", ".astro", ".jsx", ".ts", ".css", ".scss"]), text)


if __name__ == "__main__":
    unittest.main()
