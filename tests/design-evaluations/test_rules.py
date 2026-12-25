"""One positive and one negative case for every `design-sensei eval` rule.

``CASES[rule] = (positive, negative, config)``: each side maps file names to contents. The
rule must be reported for the positive project and not for the negative one, and every
rule must have a case (so a new rule cannot be added without tests).
"""

import unittest
from unittest import mock

from tests.helpers import TempDirTest, make_source

import design_eval as de
from dslib.evaluation import project as project_module

CONFIG = {"reduced_motion": "respect", "webgl_enabled": True, "allowed_dependencies": "any", "motion_intensity": 5,
          "performance_budget": {"max_webgl_canvases": 1}}
SOURCES = {s["id"]: s for s in (
    make_source("alpha"),
    make_source("react-bits", redistribution_status="license_specific"),
    make_source("gsap", redistribution_status="license_specific"),
)}


def doc(body, head="", css="", html_attrs=' lang="en"', title="<title>Fixture</title>",
        viewport='<meta name="viewport" content="width=device-width, initial-scale=1">'):
    style = "<style>%s</style>" % css if css else ""
    return "<!doctype html>\n<html%s>\n<head>%s%s%s%s</head>\n<body>\n%s\n</body>\n</html>\n" % (html_attrs, title, viewport, head, style, body)


def page(body, **kw):
    return {"index.html": doc("<main><h1>Title</h1>%s</main>" % body, **kw)}


def css(text):
    return {"styles.css": text}


def jsx(markup, prelude=""):
    return {"App.jsx": "%s\nexport default function App() {\n  return (%s);\n}\n" % (prelude, markup)}


def js(code):
    return {"app.js": code}


def card(title, extra=""):
    return '<div class="card%s"><svg aria-hidden="true"></svg><h3>%s</h3><p>Text.</p></div>' % (extra, title)


SPIN = "@keyframes spin { to { transform: rotate(360deg); } }\n.a { animation: spin 2s linear infinite; }\n"
GOOGLE = '<link href="https://fonts.googleapis.com/css2?family=Lora{extra}" rel="stylesheet">'
PRECONNECT = '<link rel="preconnect" href="https://fonts.googleapis.com">'
LOOP = "function frame() {\n  requestAnimationFrame(frame);\n}\nrequestAnimationFrame(frame);\n"
HERO = '<img class="hero" src="a.jpg" alt="Quay" width="1200" height="600"%s>'
CARD_CSS = ".%s { border-radius: 12px; box-shadow: 0 2px 8px #0003; border: 1px solid #ddd; }\n"
ROOT_TOKENS = ":root { --ink: #111111; --paper: #fafafa; --accent: #0a5c36; }\n"

CASES = {
    "A11Y-001": (page('<img src="a.png" width="1" height="1">'), page('<img src="a.png" alt="" width="1" height="1">'), {}),
    "A11Y-002": (css("button:focus { outline: none; }"), css("button:focus { outline: none; }\nbutton:focus-visible { outline: 2px solid; }"), {}),
    "A11Y-003": (page("", html_attrs=""), page(""), {}),
    "A11Y-004": (jsx("<div onClick={go}>Go</div>"), jsx('<div role="button" tabIndex={0} onClick={go} onKeyDown={go}>Go</div>'), {}),
    "A11Y-005": (page("", viewport='<meta name="viewport" content="width=device-width, maximum-scale=1">'), page(""), {}),
    "A11Y-006": (page("", title=""), page(""), {}),
    "A11Y-007": (page('<video autoplay src="a.mp4"></video>'), page('<video autoplay muted controls src="a.mp4"></video>'), {}),
    "A11Y-008": (page("<h1>Again</h1>"), page("<h2>Next</h2>"), {}),
    "A11Y-009": ({"index.html": doc("<main><p>Text.</p></main>")}, {"index.html": doc('<div id="root"></div><script src="/app.js"></script>')}, {}),
    "A11Y-010": (page("<h3>Deep</h3>"), page("<h2>Next</h2><h3>Deeper</h3>"), {}),
    "A11Y-011": (page('<input type="text" placeholder="Name">'), page('<label>Name <input type="text"></label>'), {}),
    "A11Y-012": (page('<button type="button"></button>'), page('<button type="button" aria-label="Close"></button>'), {}),
    "A11Y-013": (page('<a href="/x"><svg></svg></a>'), page('<a href="/x">Read the method</a>'), {}),
    "A11Y-014": (page('<iframe src="map.html"></iframe>'), page('<iframe src="map.html" title="Map"></iframe>'), {}),
    "A11Y-015": (page('<div tabindex="3">x</div>'), page('<div tabindex="0">x</div>'), {}),
    "A11Y-016": (css("p { color: #999999; background: #ffffff; }"), css("p { color: #333333; background: #ffffff; }"), {}),
    "A11Y-017": (page('<video autoplay muted loop src="a.mp4"></video>'), page('<video autoplay muted loop controls src="a.mp4"></video>'), {}),
    "MOT-001": (css(SPIN), css(SPIN + "@media (prefers-reduced-motion: reduce) { .a { animation: none; } }"), {}),
    "MOT-004": (css(".a { transition: width 0.2s; }"), css(".a { transition: transform 0.2s, opacity 0.2s; }"), {}),
    "MOT-005": (css(".a { transition: all 0.2s; }"), css(".a { transition: color 0.2s; }"), {}),
    "MOT-006": (js(LOOP), js("let id = 0;\nfunction frame() {\n  id = requestAnimationFrame(frame);\n}\nframe();\nexport const stop = () => cancelAnimationFrame(id);\n"), {}),
    "MOT-007": (css("html { scroll-behavior: smooth; }"), css("@media (prefers-reduced-motion: no-preference) { html { scroll-behavior: smooth; } }"), {}),
    "MOT-008": (css(SPIN), css(".a { transition: color 0.2s; }"), {"motion_intensity": 2}),
    "PERF-001": (page('<img src="a.png" alt="">'), page('<img src="a.png" alt="" width="10" height="10">'), {}),
    "PERF-003": (css("".join(".w%d { will-change: transform; }\n" % i for i in range(4))), css("".join(".w%d { will-change: transform; }\n" % i for i in range(3))), {}),
    "PERF-004": (js('const a = one.getContext("webgl");\nconst b = two.getContext("webgl2");\n'), js('const a = one.getContext("webgl");\n'), {}),
    "PERF-005": (js('const gl = canvas.getContext("webgl");\n'), js('const ctx = canvas.getContext("2d");\n'), {"webgl_enabled": False}),
    "PERF-006": (js("renderer.setPixelRatio(window.devicePixelRatio);\n"), js("renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));\n"), {}),
    "PERF-007": (dict(js(""), **{"package.json": '{"dependencies": {"gsap": "3"}}'}), dict(js(""), **{"package.json": '{"dependencies": {"react": "18"}}'}),
                 {"allowed_dependencies": "none"}),
    "PERF-008": (page("", head=GOOGLE.format(extra="")), page("", head=GOOGLE.format(extra="&display=swap")), {}),
    "PERF-009": (page(HERO % ' loading="lazy"'), page(HERO % ' fetchpriority="high"'), {}),
    "PERF-010": (page(HERO % ""), page(HERO % ' fetchpriority="high"'), {}),
    "PERF-011": (page("", head=GOOGLE.format(extra="&display=swap")), page("", head=PRECONNECT + GOOGLE.format(extra="&display=swap")), {}),
    "PERF-012": (page("", head=GOOGLE.format(extra="&family=Inter&family=Oswald&display=swap")), page("", head=GOOGLE.format(extra="&display=swap")), {}),
    "RESP-001": (page("", viewport=""), page(""), {}),
    "RESP-002": (css("".join(".c%d { width: 300px; }\n" % i for i in range(6))),
                 css("".join(".c%d { width: 300px; }\n" % i for i in range(6)) + "@media (max-width: 30rem) { .c0 { width: auto; } }"), {}),
    "RESP-003": (css(".a { height: 100vh; }"), css(".a { height: 100vh; height: 100dvh; }"), {}),
    "RESP-004": (css("input { font-size: 14px; }"), css("input { font-size: 16px; }\ninput[type=checkbox] { font-size: 12px; }"), {}),
    "RESP-005": (css(".icon-btn { width: 16px; height: 16px; }"), css(".icon-btn { width: 44px; height: 44px; }\n.btn-dot { width: 16px; height: 16px; padding: 8px; }"), {}),
    "RESP-006": (css(".wrap { width: 900px; }"), css(".wrap { width: 100%; max-width: 900px; }"), {}),
    "TYPO-001": (css(".a{font-family:Lora}.b{font-family:Oswald}.c{font-family:Poppins}.d{font-family:Karla}"), css(".a{font-family:Lora}.b{font-family:Karla}"), {}),
    "TYPO-002": (css("".join(".t%d { font-size: %dpx; }\n" % (i, 14 + i) for i in range(11))), css("".join(".t%d { font-size: 1rem; }\n" % i for i in range(11))), {}),
    "TYPO-003": (css('@font-face { font-family: "A"; src: url(a.woff2); }'), css('@font-face { font-family: "A"; src: url(a.woff2); font-display: swap; }'), {}),
    "TYPO-004": (css("small { font-size: 10px; }"), css("small { font-size: 0.75rem; }\n.sr-only { font-size: 0; }"), {}),
    "TYPO-005": (css("body { font-family: Inter, sans-serif; }"), css('body { font-family: "Source Serif 4", serif; }'), {}),
    "ART-001": (css(".a{color:#6366f1}.b{color:#8b5cf6}.c{color:#a855f7}.d{color:#4f46e5}"), css(".a{color:#0a5c36}.b{color:#8a3b12}"), {}),
    "ART-002": (css(".a{color:#123456}.b{margin:0}.c{padding:0}"), css(":root{--ink:#123456}.a{color:var(--ink)}.b{margin:0}.c{padding:0}"), {}),
    "ART-003": (css(ROOT_TOKENS + "".join(".c%d { color: #13579%x; }\n" % (i, i) for i in range(8))),
                css(ROOT_TOKENS + "".join(".c%d { color: var(--ink); }\n" % i for i in range(8))), {}),
    "ART-004": (css("".join(".z%d { z-index: %d; }\n" % (i, v) for i, v in enumerate((100, 500, 999, 9999)))), css(".a{z-index:1}.b{z-index:10}.c{z-index:100}"), {}),
    "PROV-001": (js("// adapted from alpha\nexport const x = 1;\n"), dict(js("// adapted from alpha\n"), **{"THIRD_PARTY_NOTICES.md": "alpha, MIT"}), {}),
    "PROV-002": (js("// ported from react-bits\n"), js("// not ported from react-bits; written from scratch\n// react-bits has a similar effect\n"), {}),
    "PROV-003": (js('import gsap from "gsap";\n'), js('import Lenis from "lenis";\n// gsap would also work\n'), {}),
    "TECH-001": (js("function f() {\n  debugger;\n}\n"), js('// debugger;\nconst label = "debugger;";\n'), {}),
    "TECH-002": (page("<p>Lorem ipsum dolor sit amet.</p>"), page("<!-- lorem ipsum --><p>Tide tables.</p>"), {}),
    "TECH-003": (page('<a href="#">a</a>' * 4), page('<a href="#">a</a><a href="#main">b</a>'), {}),
    "TECH-004": ({"package.json": "[1, 2]", "app.js": ""}, {"package.json": "{}", "app.js": ""}, {}),
    "TECH-005": (page("", css="body { background: #ffffff; }"), page("", css=":root { color-scheme: light; }\nbody { background: #ffffff; }"), {}),
    "SLOP-001": (css(".hero { background: linear-gradient(135deg, #6366f1, #a855f7); }"), css(".hero { background: linear-gradient(135deg, #0a5c36, #123c4a); }"), {}),
    "SLOP-002": (css("h1 { background: linear-gradient(90deg, #f00, #00f); -webkit-background-clip: text; color: transparent; }"),
                 css("h1 { color: #111; }\n.photo-fill { background: linear-gradient(90deg, #f00, #00f); }"), {}),
    "SLOP-003": (css("".join(".g%d { backdrop-filter: blur(12px); }\n" % i for i in range(4))), css(".g { backdrop-filter: blur(12px); }\n.s { box-shadow: 0 8px 24px #0002; }"), {}),
    "SLOP-004": ({"index.html": doc('<header style="text-align:center"><h1>T</h1></header><section>%s</section>' % (card("A") + card("B") + card("C")))},
                 {"index.html": doc('<header style="text-align:center"><h1>T</h1></header><section>%s</section>' % (card("A") + card("B")))}, {}),
    "SLOP-005": (page('<div class="card"><div class="card">x</div></div>'), page('<div class="card">x</div><div class="card">y</div>'), {}),
    "SLOP-006": (page("".join('<div><span>%s</span><h3>Point</h3></div>' % e for e in ("\U0001F680", "\U0001F512", "\U0001F525"))),
                 page('<div><span>\U0001F680</span><h3>Point</h3></div><p>Shipped \U0001F512</p>'), {}),
    "SLOP-007": (page('<p class="eyebrow">One</p><h2>A</h2><p class="eyebrow">Two</p><h2>B</h2><p class="eyebrow">Three</p><h2>C</h2>'),
                 page('<p class="eyebrow">One</p><h2>A</h2><h2>B</h2><h2>C</h2><h2>D</h2>'), {}),
    "SLOP-008": (page('<h2>Ship <span class="a">faster</span></h2><h2>Built <em>better</em></h2><h2>Stay <span class="a">safe</span></h2>'),
                 page('<h2>Ship <span class="a">faster</span></h2><h2>Built better</h2>'), {}),
    "SLOP-009": (css(".card { border-left: 4px solid #6366f1; }"), css("blockquote { border-left: 4px solid #6366f1; }\n.card { border-left: 1px solid #ccc; }"), {}),
    "SLOP-010": (css("".join(".r%d { gap: 16px; padding: 16px; }\n" % i for i in range(6))),
                 css("".join(".r%d { gap: %dpx; padding: 16px; }\n" % (i, 4 * (i + 1)) for i in range(6))), {}),
    "SLOP-011": (page("<p>Jane Doe, Acme.</p>"), page("<p>Morwenna Penrose, Newlyn Boatyard.</p>"), {}),
    "SLOP-012": (page('<a href="/a">One \u2192</a><a href="/b">Two \u2192</a><a href="/c">Three \u2192</a>'),
                 page('<a href="/a">One \u2192</a><a href="/b">Two</a><a href="/c">Three</a>'), {}),
    "SLOP-013": (css(".btn { padding: 8px; }\n.btn:hover { padding: 12px; }"), css(".btn { padding: 8px; }\n.btn:hover { background: #eee; transform: translateY(-1px); }"), {}),
    "SLOP-014": (css("body { background: #f4efe6; font-family: Fraunces, serif; }\na { color: #b4532a; }"),
                 css("body { background: #f4efe6; font-family: Karla, sans-serif; }\na { color: #b4532a; }"), {}),
    "SLOP-015": (css("body { background: #0a0a0a; }\na { color: #c6ff00; }"), css("body { background: #0a0a0a; }\na { color: #7aa2c8; }"), {}),
}


class EveryRuleTests(TempDirTest):
    def codes(self, name, files, config=None):
        root = self.tmp / name
        for rel, text in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        findings = de.evaluate(de.load_project(root), dict(CONFIG, **(config or {})), SOURCES)
        return {f.code for f in findings}

    def test_every_rule_has_a_case(self):
        self.assertEqual(sorted(set(de.RULES) - set(CASES) - {"TECH-006"}), [])
        self.assertEqual(sorted(set(CASES) - set(de.RULES)), [])

    def test_positive_and_negative_cases(self):
        for number, (rule, (positive, negative, config)) in enumerate(sorted(CASES.items())):
            with self.subTest(rule=rule, case="positive"):
                self.assertIn(rule, self.codes("p%d" % number, positive, config))
            with self.subTest(rule=rule, case="negative"):
                self.assertNotIn(rule, self.codes("n%d" % number, negative, config))

    def test_incomplete_scan_is_reported_only_when_files_are_skipped(self):
        files = {"a.css": "", "b.css": "", "c.css": ""}
        self.assertNotIn("TECH-006", self.codes("whole", files))
        with mock.patch.object(project_module, "MAX_FILES", 2):
            self.assertIn("TECH-006", self.codes("cut", files))


if __name__ == "__main__":
    unittest.main()
