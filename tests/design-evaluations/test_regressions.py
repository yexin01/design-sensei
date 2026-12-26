"""Regression tests for defects found by an audit of the static evaluator (B9-B13, B16)."""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from tests import helpers
from tests.helpers import ROOT, make_source
import design_eval as de
from dslib.evaluation import colors, performance
from dslib.evaluation import project as project_module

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
        self.base = ["--home", str(self.layout.home)]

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
        return helpers.call_main(de.main, list(argv) + self.base, root=self.layout.root)


class ScanTests(Base):
    @unittest.skipUnless(os.name == "posix", "needs symbolic links")
    def test_links_in_a_project_are_not_followed(self):
        site = self.site({"index.html": "<p>hello</p>"})
        outside = self.site({"private.html": "<img src=x>", "deep/more.html": "<img src=x>", "LICENSE": "alpha"}, name="outside")
        os.symlink(str(outside / "private.html"), str(site / "linked.html"))
        os.symlink(str(outside / "deep"), str(site / "folder"))
        self.assertEqual([s.rel for s in de.load_project(site).sources], ["index.html"])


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


class SmallMisses(Base):
    """Cheap ways a finding was missed or invented."""

    def test_prose_that_mentions_the_preference_is_not_handling_it(self):
        script = 'gsap.to(".a", { x: 100 })\n'
        self.assertIn("MOT-001", self.codes(self.site({"a.js": 'const msg = "we ignore prefers-reduced-motion here"\n' + script}, "prose")))
        self.assertNotIn("MOT-001", self.codes(self.site({"a.js": 'const calm = window.matchMedia("(prefers-reduced-motion: reduce)")\n' + script}, "query")))

    def test_a_label_in_one_page_does_not_name_a_field_in_another(self):
        head = "<!doctype html><html lang=en><head><title>t</title></head><body>"
        root = self.site({"a.html": head + '<label for="email">E</label><input id="email"></body></html>', "b.html": head + '<input id="email"></body></html>'})
        self.assertEqual([f.path for f in self.findings(root) if f.code == "A11Y-011"], ["b.html"])
        split = self.site({"Label.jsx": 'export default () => <label htmlFor="email">E</label>\n', "Field.jsx": 'export default () => <input id="email" />\n'}, "split")
        self.assertNotIn("A11Y-011", self.codes(split))  # components are assembled into one page

    def test_a_focus_ring_drawn_by_a_wrapper_with_has_is_a_replacement(self):
        for number, css in enumerate((".field input { outline: none } .field:has(input:focus-visible) { outline: 2px solid blue }",
                                      "label > input { outline: none } label:has(> input:focus) { box-shadow: 0 0 0 2px blue }")):
            with self.subTest(css):
                self.assertNotIn("A11Y-002", self.codes(self.site({"a.css": css}, "has%d" % number)))
        other = self.site({"a.css": ".field input { outline: none } .menu:has(a:focus-visible) { outline: 2px solid blue }"}, "other")
        self.assertIn("A11Y-002", self.codes(other))

    def test_a_utf16_file_is_read_and_one_that_is_not_text_is_reported(self):
        root = self.site({"keep.css": "a { color: red }\n"}, "enc")
        (root / "a.html").write_bytes("<!doctype html><html lang=en><head><title>t</title></head><body><img src=a></body></html>".encode("utf-16"))
        (root / "b.css").write_bytes("a { outline: none }".encode("utf-16-le"))  # no byte order mark: not readable as text
        project = de.load_project(root)
        self.assertEqual(project.skipped_files, [{"path": "b.css", "reason": "unreadable"}])
        self.assertIn("A11Y-001", {f.code for f in de.evaluate(project, dict(BASE_CONFIG), self.sources)})

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs named pipes")
    def test_a_named_pipe_is_skipped_instead_of_waited_on(self):
        root = self.site({"keep.css": "a { color: red }\n"}, "pipe")
        os.mkfifo(str(root / "hang.css"))
        done = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "design_sensei.py"), "eval", str(root), "--json"],
                              capture_output=True, text=True, timeout=60, cwd=str(ROOT))
        self.assertEqual(json.loads(done.stdout)["skipped_files"], [{"path": "hang.css", "reason": "unreadable"}], done.stderr)


class UnknownBackgrounds(Base):
    """A background or colour that cannot be resolved means "not verified", never a guess from further out."""

    @staticmethod
    def jsx(body):
        return {"a.tsx": "export default ({ on, color, style }) => (\n%s\n)\n" % body}

    @staticmethod
    def page(body, css=""):
        return {"index.html": "<!doctype html><html lang=en><head><title>t</title><style>%s</style></head><body>%s</body></html>" % (css, body)}

    def contrast_of(self, files, name):
        root = self.site(files, name=name)
        project = de.load_project(root)
        messages = [f.message for f in de.evaluate(project, dict(BASE_CONFIG), self.sources) if f.code == "A11Y-016"]
        return messages, project.unverified_contrast

    CASES = {
        "theme colour": jsx.__func__('<div className="bg-white"><button className="bg-primary text-white">Buy</button></div>'),
        "family outside the palette": jsx.__func__('<div className="bg-white"><button className="bg-red-600 text-white">Buy</button></div>'),
        "light fill inside dark": jsx.__func__('<div className="bg-slate-900"><span className="bg-emerald-300 text-slate-900">New</span></div>'),
        "tailwind v4 theme": dict(jsx.__func__('<div className="bg-white"><a className="bg-brand text-white">Go</a></div>'),
                                  **{"app.css": '@import "tailwindcss";\n@theme { --color-brand: #1d4ed8; }\n'}),
        "css class on an ancestor": dict(jsx.__func__('<div className="bg-white"><section className="hero"><h1 className="text-white">Hi</h1></section></div>'),
                                         **{"a.css": ".hero { background: #111111; }"}),
        "type selector on an ancestor": dict(jsx.__func__('<div className="bg-white"><section><p className="text-white">Hi</p></section></div>'),
                                             **{"a.css": "section { background: #111111; }"}),
        "svelte dynamic style": {"a.svelte": '<script>let c = "#111";</script><div class="bg-white"><div style="background: {c}"><p class="text-white">Hi</p></div></div>'},
        "dynamic style object": jsx.__func__('<div className="bg-white"><div style={{ background: color }}><p className="text-white">Hi</p></div></div>'),
        "opaque style": jsx.__func__('<div className="bg-white"><div style={style}><p className="text-white">Hi</p></div></div>'),
        "conditional branches": jsx.__func__('<div className="bg-white"><p className={cn(on ? "bg-slate-900 text-white" : "text-slate-900")}>Hi</p></div>'),
        "ternary string": jsx.__func__('<p className={on ? "bg-slate-900 text-white" : "bg-white text-slate-900"}>Hi</p>'),
        "svelte class directive": {"a.svelte": '<div class="bg-white"><p class="text-slate-900" class:bg-slate-900={on} class:text-white={on}>Hi</p></div>'},
        "vue class object": {"a.vue": '<template><div class="bg-white"><p class="text-white" :class="{ \'bg-black\': on }">Hi</p></div></template>'},
        "component with its own fill": jsx.__func__('<div className="bg-white"><Button className="text-white">Buy</Button></div>'),
        "inside a component": jsx.__func__('<div className="bg-white"><DarkCard><p className="text-white">Hi</p></DarkCard></div>'),
        "unknown text colour": page.__func__('<div class="bg-white"><p class="text-red-600">Sale</p></div>', "body { background: #0f172a; color: #ffffff; }"),
        "unknown fill in a document": page.__func__('<div class="bg-primary"><p class="text-white">Hi</p></div>'),
        "unlayered beats layered": page.__func__('<div class="card"><p>Hi</p></div>', "@layer components { .card p { color: #cccccc; } } p { color: #111111; }"),
        "where selector": page.__func__('<div class="card"><p>Hi</p></div>', "body { background: #111; color: #eee } .card { background: #fff } .card :where(p) { color: #111 }"),
        "structural selector": page.__func__('<ul><li>One</li></ul>', "ul { background: #111 } li { color: #222 } li:first-child { color: #fff }"),
        "has selector": page.__func__('<div class="card"><p>Hi</p></div>', ".card { color: #111 } .card:has(p) { background: #111; color: #fff }"),
    }

    def test_nothing_is_reported_from_a_guessed_background(self):
        for number, (name, files) in enumerate(sorted(self.CASES.items())):
            with self.subTest(name):
                messages, _ = self.contrast_of(files, "case%d" % number)
                self.assertEqual(messages, [])

    def test_the_skipped_elements_are_counted_and_reported(self):
        files = self.CASES["theme colour"]
        self.assertEqual(self.contrast_of(files, "count")[1], 1)
        root = self.tmp / "count"
        code, out, _ = self.cli(str(root), "--json")
        self.assertEqual(json.loads(out)["unverified"], {"contrast": 1})
        code, out, _ = self.cli(str(root))
        self.assertIn("contrast not verified for 1 text element(s)", out)

    def test_resolvable_failures_are_still_reported(self):
        cases = {
            "utilities": self.jsx('<div className="bg-white"><p className="text-slate-300">Hi</p></div>'),
            "joined literals": self.jsx('<p className={cn("bg-white", "text-slate-300")}>Hi</p>'),
            "literal with a passed class": self.jsx('<p className={cn("bg-white text-slate-300", on)}>Hi</p>'),
            "template literal": self.jsx('<p className={`bg-white text-slate-300 ${on}`}>Hi</p>'),
            "conditional layout only": self.jsx('<p className={cn("bg-white text-slate-300", on && "font-bold")}>Hi</p>'),
            "through plain wrappers": self.jsx('<section className="bg-white"><><motion.div><Link href="/"><p className="text-slate-300">Hi</p></Link></motion.div></></section>'),
            "literal inline style": self.jsx('<div style={{ background: "#fff" }}><p style={{ color: "#ccc" }}>Hi</p></div>'),
            "document": self.page('<div class="bg-white"><p class="text-slate-300">Hi</p></div>'),
            "vue template": {"a.vue": '<template><div class="bg-white"><p class="text-slate-300">Hi</p></div></template>'},
            "a css class named like a utility": self.page('<p class="text-muted">Hi</p>', ".text-muted { color: #cccccc }"),
            "where selector": self.page('<div class="card"><p>Hi</p></div>', ".card :where(p) { color: #ccc }"),
            "layered alone": self.page('<div class="card"><p>Hi</p></div>', "@layer components { .card p { color: #ccc } }"),
            "later layer wins": self.page('<p class="a">Hi</p>', "@layer one, two; @layer two { p { color: #ccc } } @layer one { .a { color: #111 } }"),
        }
        for number, (name, files) in enumerate(sorted(cases.items())):
            with self.subTest(name):
                messages, _ = self.contrast_of(files, "control%d" % number)
                self.assertEqual(len(messages), 1, messages)


    def test_the_dark_value_of_light_dark_is_checked_where_the_page_allows_dark(self):
        scheme = ":root { color-scheme: light dark } "
        rule = "p { color: light-dark(#000000, #222222); background: light-dark(#ffffff, #000000) }"
        messages, _ = self.contrast_of(self.page("<p>Hi</p>", scheme + rule), "both")
        self.assertEqual(len(messages), 1, messages)
        self.assertIn("in the dark scheme", messages[0])
        messages, _ = self.contrast_of({"a.css": scheme + rule}, "rules")
        self.assertEqual(len(messages), 1, messages)
        for number, css in enumerate((rule,  # no color-scheme: light-dark() always takes the light value
                                      scheme + "p { color: light-dark(#222222, #eeeeee) }",  # on the browser's dark canvas
                                      scheme + "p { color: #222222 } .x { background: rgba(0,0,0,.05) }",  # no light-dark() at all
                                      ":root { color-scheme: dark } p { color: light-dark(#111111, #eeeeee); background: #000000 }")):
            with self.subTest(css):
                messages, _ = self.contrast_of(self.page('<p class="x">Hi</p>', css), "fine%d" % number)
                self.assertEqual(messages, [])

    def test_text_over_an_image_or_scrim_stretched_behind_it_is_not_judged(self):
        hero = ".hero { position: relative } .media { position: absolute; inset: 0 } h1 { position: relative; color: #fff }"
        cases = {
            "image": self.page('<section class="hero"><img class="media" src="a.jpg" alt=""><h1>Hi</h1></section>', hero),
            "scrim around a wrapper": self.page('<section class="hero"><div class="media"></div><div><h1>Hi</h1></div></section>', hero + " .media { background: #000 }"),
            "pseudo-element": self.page('<section class="hero"><h1>Hi</h1></section>', hero + '.hero::before { content: ""; position: absolute; inset: 0; background: url(a.jpg) }'),
            "utilities": self.jsx('<div className="bg-white"><section className="relative"><img className="absolute inset-0 h-full w-full" alt="" />'
                                  '<h1 className="relative text-white">Hi</h1></section></div>'),
            "next image": self.jsx('<div className="bg-white"><Image fill src={src} alt="" /><p className="text-white">Hi</p></div>'),
        }
        for number, (name, files) in enumerate(sorted(cases.items())):
            with self.subTest(name):
                messages, unverified = self.contrast_of(files, "over%d" % number)
                self.assertEqual(messages, [])
                self.assertEqual(unverified, 1)
        faint = ".grain { position: fixed; inset: 0; background: url(noise.png); opacity: .04 } p { color: #ccc }"
        controls = {
            "a fixed header is not behind the page": self.jsx('<div className="bg-white"><header className="fixed top-0 left-0 right-0 bg-black" />'
                                                              '<p className="text-slate-300">Hi</p></div>'),
            "a link overlay paints nothing": self.jsx('<div className="relative bg-white"><a className="absolute inset-0" href="/x" /><p className="text-slate-300">Hi</p></div>'),
            "grain": self.page('<div class="grain"></div><p>Hi</p>', faint),
            "a card with its own fill": self.page('<section class="hero"><img class="media" src="a.jpg" alt=""><div class="card"><p>Hi</p></div></section>',
                                                  hero + ".card { background: #fff } p { color: #ccc }"),
        }
        for number, (name, files) in enumerate(sorted(controls.items())):
            with self.subTest(name):
                messages, _ = self.contrast_of(files, "beside%d" % number)
                self.assertEqual(len(messages), 1, messages)

    def test_a_layer_that_is_not_shown_or_only_dims_the_page_hides_no_text_from_the_check(self):
        text = '<p className="text-slate-300">Hi</p></div>'
        beside = {
            "hidden utility": '<div className="absolute inset-0 hidden bg-black" />',
            "invisible utility": '<div className="absolute inset-0 invisible bg-black" />',
            "hidden attribute": '<div hidden className="absolute inset-0 bg-black" />',
            "modal backdrop": '{open && <div className="fixed inset-0 bg-black/40" />}',
            "older backdrop utilities": '<div className="fixed inset-0 bg-gray-900 bg-opacity-50" />',
            "inline backdrop": "<div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,.4)' }} />",
        }
        for number, (name, layer) in enumerate(sorted(beside.items())):
            with self.subTest(name):
                messages, unverified = self.contrast_of(self.jsx('<div className="bg-white">' + layer + text), "shown%d" % number)
                self.assertEqual((len(messages), unverified), (1, 0), messages)
        behind = {
            "hidden only on small screens": '<img className="absolute inset-0 hidden md:block" alt="" />',
            "invisible until a state": '<div className="absolute inset-0 invisible group-hover:visible bg-black" />',
            "conditional picture": '{src && <img className="absolute inset-0" alt="" />}',
            "fixed picture": '<img className="fixed inset-0" alt="" />',
            "translucent scrim in the section": '<div className="absolute inset-0 bg-black/40" />',
        }
        for number, (name, layer) in enumerate(sorted(behind.items())):
            with self.subTest(name):
                self.assertEqual(self.contrast_of(self.jsx('<div className="bg-white">' + layer + text), "behind%d" % number), ([], 1))

    def test_a_colour_only_a_browser_can_compute_is_counted_in_a_lone_stylesheet_too(self):
        _, unverified = self.contrast_of({"a.css": "p { color: color-mix(in srgb, #fff 90%, #000); background: #fff }\n"
                                                   "q { color: rgb(from #fff r g b) } s { color: inherit }"}, "mix")
        self.assertEqual(unverified, 2)


class UnseenStyling(Base):
    """Styling that cannot be read here (a binding, another library's class, a mixin) is unknown, never skipped over."""

    jsx = staticmethod(UnknownBackgrounds.jsx)
    page = staticmethod(UnknownBackgrounds.page)
    contrast_of = UnknownBackgrounds.contrast_of

    @staticmethod
    def inside(attributes):
        """White text in a box that may or may not be dark, inside a white one."""
        return UnknownBackgrounds.jsx('<div className="bg-white"><div %s><p className="text-white">Hi</p></div></div>' % attributes)

    @staticmethod
    def bound(attributes, name="a.component.html"):
        return {name: '<div class="bg-white"><div %s><p class="text-white">Hi</p></div></div>\n' % attributes}

    def with_sheet(self, name, css):
        files = self.inside('className="hero"')
        return {"a.tsx": 'import "./%s";\n' % name + files["a.tsx"], name: css}

    def test_unseen_styling_is_counted_and_never_guessed_past(self):
        cases = {
            "alpine class binding": self.page('<div class="bg-white"><div x-bind:class="open ? \'bg-black\' : \'bg-slate-900\'"><p class="text-white">Hi</p></div></div>'),
            "alpine style binding": self.page('<div class="bg-white"><div x-bind:style="look"><p class="text-white">Hi</p></div></div>'),
            "angular ngClass variable": self.bound('[ngClass]="classes"'),
            "angular class binding": self.bound('[class.bg-black]="on"'),
            "angular style binding": self.bound('[style.background]="colour"'),
            "angular backgroundColor binding": self.bound('[style.backgroundColor]="colour"'),
            "angular style object": self.bound('[ngStyle]="look"'),
            "a component library class": self.jsx('<div className="bg-white"><button className="btn btn-primary text-white">Buy</button></div>'),
            "a library class around the text": self.inside('className="card"'),
            "sass include": self.with_sheet("a.scss", "@mixin darkbg { background: #000 }\n.hero { @include darkbg; }\n"),
            "sass include with a block": self.with_sheet("a.scss", ".hero { @include dark { color: white; } }\n"),
            "sass extend": self.with_sheet("a.scss", ".d { background: #000 }\n.hero { @extend .d; }\n"),
            "less mixin call": self.with_sheet("a.less", ".darkbg() { background: #000 }\n.hero { .darkbg(); padding: 1rem }\n"),
            "less mixin call in a namespace": self.with_sheet("a.less", ".hero { #theme.dark(); padding: 1rem }\n"),
            "less mixin call without brackets": self.with_sheet("a.less", ".d { background: #000 }\n.hero { .d; padding: 1rem }\n"),
            "less extend": self.with_sheet("a.less", ".d { background: #000 }\n.hero { &:extend(.d all); padding: 1rem }\n"),
            "apply of a custom class": self.with_sheet("a.css", ".hero { @apply dark-surface; }\n"),
            "an imported library": self.with_sheet("a.css", "@import 'some-lib/styles.css';\n"),
            "css prop": self.inside("css={dark}"),
            "linked library in a page": {"index.html": '<!doctype html><html lang=en><head><title>t</title><link rel="stylesheet" '
                                                       'href="https://cdn.example.invalid/lib.min.css"></head><body class="bg-white">'
                                                       '<nav class="navbar-dark"><span class="text-white">Hi</span></nav></body></html>'},
            "apply of a custom class in a page": self.page('<div class="bg-white"><div class="hero"><p class="text-white">Hi</p></div></div>',
                                                           ".hero { @apply dark-surface; }"),
        }
        for number, (name, files) in enumerate(sorted(cases.items())):
            with self.subTest(name):
                self.assertEqual(self.contrast_of(files, "unseen%d" % number), ([], 1))

    def test_styling_that_can_be_read_is_still_judged(self):
        cases = {
            "arbitrary property": (self.inside('className="[background:#000]"'), 0),
            "arbitrary property, light": (self.inside('className="[background-color:#fafafa]"'), 1),
            "apply of a utility in a page": (self.page('<div class="hero"><p class="text-white">Hi</p></div>', ".hero { @apply bg-slate-900; }"), 0),
            "apply of a light utility in a page": (self.page('<div class="hero"><p class="text-white">Hi</p></div>', ".hero { @apply bg-white p-4; }"), 1),
            "ngClass object": (self.bound('[ngClass]="{\'bg-black\': true}"'), 0),
            "ordinary utilities": (self.jsx('<div className="bg-white p-4 flex items-center gap-2 rounded-lg shadow-md max-w-3xl mx-auto -mt-2 sm:px-6">'
                                            '<p className="text-slate-300 text-sm font-medium leading-6 tracking-tight truncate underline-offset-4 '
                                            'group-hover:opacity-90 line-clamp-2 min-h-screen antialiased">Hi</p></div>'), 1),
            "a project class without a background": (dict(self.jsx('<div className="bg-white"><div className="hero"><p className="text-slate-300">Hi</p></div></div>'),
                                                          **{"a.css": ".hero { max-width: 40rem }"}), 1),
            "a hook class on a plain page": (self.page('<div class="wrapper js-x"><p>Hi</p></div>', "p { color: #ccc }"), 1),
            "an unrelated mixin": (dict(self.jsx('<div className="bg-white"><p className="text-slate-300">Hi</p></div>'),
                                        **{"a.scss": ".other { @include x; }"}), 1),
            "an attribute selector elsewhere": (dict(self.jsx('<div className="bg-white"><p className="text-gray-300">Hi</p></div>'),
                                                     **{"a.css": "[data-state=active] { background: #111 }"}), 1),
            "an attribute selector under a class": (dict(self.jsx('<div className="bg-white"><p className="text-gray-300">Hi</p></div>'),
                                                         **{"a.css": ".tabs [role=tab] { background: #111 }"}), 1),
        }
        for number, (name, (files, expected)) in enumerate(sorted(cases.items())):
            with self.subTest(name):
                messages, unverified = self.contrast_of(files, "seen%d" % number)
                self.assertEqual((len(messages), unverified), (expected, 0), messages)
        page_only = "body { background: #ffffff } .muted { color: #cccccc }"
        for number, files in enumerate(({"a.css": page_only, "main.js": 'import "@fontsource/inter/400.css";\nimport "normalize.css";\n'},
                                        {"src/a.css": '@import "@/styles/tokens.css";\n' + page_only, "src/styles/tokens.css": ":root { --x: 1 }"},
                                        {"a.scss": '@use "sass:math";\n@import "./tokens";\n' + page_only, "_tokens.scss": "$x: 1;"})):
            with self.subTest(files):
                self.assertEqual(len(self.contrast_of(files, "local%d" % number)[0]), 1)
        matching = dict(self.jsx('<div className="bg-white"><p role="tab" className="text-gray-300">Hi</p></div>'), **{"a.css": ".tabs [role=tab] { background: #111 }"})
        self.assertEqual(self.contrast_of(matching, "matching"), ([], 1))

    def test_a_colour_only_rule_is_judged_or_counted_whatever_utilities_exist(self):
        css = "body { background: #ffffff } .muted { color: #cccccc }"
        messages, unverified = self.contrast_of({"a.css": css, "a.tsx": 'export default () => <div className="bg-blue-50" />'}, "tint")
        self.assertEqual((len(messages), unverified), (1, 0), messages)
        for number, files in enumerate(({"a.css": css, "a.tsx": 'export default () => <div className="bg-slate-900" />'},
                                        {"a.css": css, "a.tsx": 'export default () => <div className="bg-primary" />'},
                                        {"a.css": css + " .dark { background: #111111 }"},
                                        {"a.css": css + " .hero { background: url(a.jpg) }"},
                                        {"a.css": "body { background: #ffffff } .muted { color: #cccccc; @apply bg-primary; }"},
                                        {"a.css": "body { background: #ffffff } .muted { color: #cccccc; @include surface; }"},
                                        {"a.css": "body { background: #ffffff } .muted { color: #cccccc; background: url(a.jpg) }"},
                                        {"a.css": "body { background: #ffffff } .muted { color: #cccccc; opacity: .9 }"})):
            with self.subTest(files):
                self.assertEqual(self.contrast_of(files, "only%d" % number), ([], 1))

    def test_a_colour_scheme_for_part_of_a_page_does_not_replace_the_pages(self):
        faint = "p { color: light-dark(#cccccc, #eeeeee); background: light-dark(#ffffff, #111111) }"
        dim = "p { color: light-dark(#000000, #222222); background: light-dark(#ffffff, #000000) }"
        for number, (css, dark) in enumerate(((".code { color-scheme: dark } " + faint, False),
                                              ("@media (prefers-color-scheme: dark) { :root { color-scheme: dark } } " + faint, False),
                                              ("@media (prefers-color-scheme: dark) { :root { color-scheme: dark } } " + dim, True),
                                              ("html.dark { color-scheme: dark } " + dim, True),
                                              ('[data-theme="dark"] { color-scheme: dark } ' + dim, True))):
            for kind, files in (("page", self.page("<p>Hi</p>", css)), ("sheet", {"a.css": css})):
                with self.subTest(css=css, kind=kind):
                    messages, _ = self.contrast_of(files, "%s%d" % (kind, number))
                    self.assertEqual(len(messages), 1, messages)
                    self.assertEqual("in the dark scheme" in messages[0], dark, messages)
        # an element of its own scheme
        css = ".code { color-scheme: dark } .code p { color: light-dark(#000000, #222222); background: light-dark(#ffffff, #000000) }"
        messages, _ = self.contrast_of(self.page('<div class="code"><p>Hi</p></div><p>Ho</p>', css), "scoped")
        self.assertEqual(len(messages), 1, messages)
        self.assertIn("in the dark scheme", messages[0])
        outside = ".code { color-scheme: dark } " + dim
        self.assertEqual(self.contrast_of(self.page("<p>Hi</p>", outside), "outside")[0], [])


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

    CREDIT = "// adapted from alpha\nexport const x = 1;\n"
    OWN = "MIT License\n\nCopyright (c) 2026 Somebody Else\n\nPermission is hereby granted, free of charge...\n"

    def test_the_projects_own_licence_file_is_not_attribution(self):
        for number, name in enumerate(("LICENSE", "LICENSE.md", "licenses.txt", "LICENSES/MIT.txt")):
            with self.subTest(name):
                site = self.site({"a.js": self.CREDIT, name: self.OWN}, name="own%d" % number)
                self.assertIn("PROV-001", self.codes(site))

    def test_a_notice_file_or_a_licence_that_names_the_source_counts(self):
        cases = [{"THIRD_PARTY_NOTICES.md": "x"}, {"ATTRIBUTION.md": "x"}, {"NOTICE": "x"}, {"third-party-licenses.txt": "x"},
                 {"LICENSE": self.OWN + "\nPortions copyright the Alpha authors (MIT).\n"}, {"LICENSES/alpha.txt": self.OWN},
                 {"LICENSES/MIT.txt": "used for: alpha\n" + self.OWN}]
        for number, files in enumerate(cases):
            with self.subTest(files=sorted(files)):
                site = self.site(dict(files, **{"a.js": self.CREDIT}), name="named%d" % number)
                self.assertNotIn("PROV-001", self.codes(site))

    def test_a_notice_and_a_package_file_at_the_project_root_count_for_what_is_below(self):
        root = self.site({"THIRD_PARTY_NOTICES.md": "alpha", "src/a.js": self.CREDIT, "package.json": '{"dependencies": {"gsap": "3"}}',
                          "src/b.js": "export const b = 1\n"}, name="repo")
        (root / ".git").mkdir()
        for target in (root / "src", root / "src" / "a.js"):
            with self.subTest(target.name):
                self.assertEqual(self.codes(target) & {"PROV-001", "PROV-003"}, {"PROV-003"})

    def test_an_id_that_is_an_ordinary_word_needs_the_repository_or_the_full_name(self):
        self.sources = {"motion": make_source("motion", name="Motion"), "fancy": make_source("fancy", name="Fancy Components")}
        words = "// colours based on motion preferences\n// Copied from fancy lighting\n// derived from motion output\n"
        self.assertNotIn("PROV-001", self.codes(self.site({"a.js": words}, name="w")))
        for n, credit in enumerate(("// adapted from example/motion", "// adapted from Fancy Components", "// ported from https://github.com/example/fancy")):
            with self.subTest(credit):
                self.assertIn("PROV-001", self.codes(self.site({"a.js": credit + "\n"}, name="c%d" % n)))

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
        self.assertEqual(project_module.MAX_FILES, 5000)
        site = self.site({"f%03d.css" % i: "a{}" for i in range(25)})
        with mock.patch.object(project_module, "MAX_FILES", 20):
            code, out, _ = self.cli(str(site), "--json")
            text = self.cli(str(site))[1]
        self.assertEqual(code, 3)
        data = json.loads(out)
        self.assertEqual(data["scanned_files"], 20)
        self.assertEqual(data["skipped"]["over_file_limit"], 5)
        self.assertIn("TECH-006", [f["code"] for f in data["findings"]])
        self.assertIn("20 of 25", text)


class TruncatedScans(Base):
    """A scan that is cut short must not report as missing what it did not read."""

    FILES = dict({"src/C%02d.jsx" % i: 'export const C = () => <img className="logo" src="a.png" alt="" />\n' for i in range(20)},
                 **{"z/last.css": ".logo { height: 32px }\n@media (prefers-reduced-motion: reduce) { * { animation: none !important } }",
                    "a.jsx": "export const A = () => <b className='animate-spin'>x</b>\n", "pages/index.html": "<p>x</p>"})

    def test_stylesheets_and_documents_are_read_before_the_cap_applies(self):
        with mock.patch.object(project_module, "MAX_FILES", 5):
            project = de.load_project(self.site(self.FILES))
        self.assertEqual({s.rel for s in project.sources} & {"z/last.css", "pages/index.html"}, {"z/last.css", "pages/index.html"})
        self.assertTrue(project.partial)
        self.assertFalse(project.partial_styles)

    def test_nothing_is_reported_as_missing_from_a_cut_off_project(self):
        css = "".join(".c%d { width: 300px; }\n" % i for i in range(6))
        site = self.site({"a.css": css, "page.html": "<!doctype html><html lang=en><head><title>t</title><meta name=viewport content=x></head></html>",
                          "b.jsx": "export default () => <div className='md:flex' />"})
        self.assertNotIn("RESP-002", self.codes(site))
        with mock.patch.object(project_module, "MAX_FILES", 2):
            self.assertEqual(self.codes(site) - {"TECH-006", "A11Y-009"}, set())
            self.assertIn("rules that need every file were not run", self.cli(str(site))[1])

    def test_a_stylesheet_that_was_not_read_leaves_coverage_unknown(self):
        site = self.site({"a.css": ".a{animation: spin 1s infinite}", "big.css": "/*" + "x" * 700000 + "*/"})
        self.assertEqual(self.codes(site), {"TECH-006"})

    def test_the_unread_stylesheet_flag_follows_a_file_given_up_later(self):
        project = de.load_project(self.site({"a.css": ".a { color: red }"}))
        self.assertFalse(project.partial_styles)
        project.give_up("a.css", "boom")
        self.assertTrue(project.partial_styles)


class BudgetsBelongToOnePage(Base):
    PAGE = "<!doctype html><html lang=en><head><title>t</title><meta name=viewport content='width=device-width'>%s</head><body><h1>t</h1>%s</body></html>"
    FACES = ".%s{font-family:%s} .%s2{font-family:%s}"

    def test_the_parts_of_a_project_are_not_added_up(self):
        link = "<link rel=stylesheet href=%s><script src=%s></script>"
        gl = "const c = document.querySelector('canvas');\nconst gl = c.getContext('webgl2');\n"
        site = {"a.html": self.PAGE % (link % ("a.css", "a.js"), "<canvas></canvas>"), "a.css": self.FACES % ("a", "Lora", "a", "Karla"), "a.js": gl,
                "b.html": self.PAGE % (link % ("b.css", "b.js"), "<canvas></canvas>"), "b.css": self.FACES % ("b", "Manrope", "b", "Fraunces"), "b.js": gl}
        self.assertEqual(self.codes(self.site(site)) & {"TYPO-001", "PERF-004"}, set())

    def test_one_page_with_what_it_links_is_one_budget(self):
        link = "<link rel=stylesheet href=a.css><link rel=stylesheet href=b.css><script src=a.js></script><script src=b.js></script>"
        gl = "const c%d = document.querySelector('canvas');\nconst gl = c%d.getContext('webgl2');\n"
        site = {"a.html": self.PAGE % (link, "<canvas></canvas>"), "a.css": self.FACES % ("a", "Lora", "a", "Karla"), "a.js": gl % (1, 1),
                "b.css": self.FACES % ("b", "Manrope", "b", "Fraunces"), "b.js": gl % (2, 2)}
        self.assertEqual(self.codes(self.site(site, name="one")) & {"TYPO-001", "PERF-004"}, {"TYPO-001", "PERF-004"})

    def test_a_probe_a_type_import_and_a_renderer_with_its_context_are_one_canvas_at_most(self):
        js = ("import type { WebGLRendererParameters } from 'three';\nimport * as THREE from 'three';\n"
              "export const ok = !!document.createElement('canvas').getContext('webgl2');\n"
              "const context = canvas.getContext('webgl2');\nnew THREE.WebGLRenderer({ canvas, context });\n")
        self.assertNotIn("PERF-004", self.codes(self.site({"a.js": js})))

    def test_a_shared_sheet_is_reported_once(self):
        link = "<link rel=stylesheet href=s.css>"
        css = "".join(".c%d{z-index:%d}" % (i, 1000 + i) for i in range(5))
        site = self.site({"a.html": self.PAGE % (link, ""), "b.html": self.PAGE % (link, ""), "s.css": css})
        self.assertEqual([f.code for f in self.findings(site)].count("ART-004"), 1)


class FocusOutlines(Base):
    QUIET = {
        "a target only scripts focus": {"a.css": "#main:focus { outline: none } main:focus-visible { outline: 0 } h2:focus { outline: none }"},
        "a container nobody tabs to": {"a.css": ".modal { outline: none } .panel:hover { outline: 0 }"},
        "a highlighted item": {"a.css": ".menu-item { outline: none } .menu-item[data-highlighted] { background: #eee }"},
        "a mixin draws it": {"a.scss": ".btn:focus-visible { @include focus-ring; } .btn { outline: none }"},
        "a wrapper the field sits in": {"a.css": ".search button { outline: none } .search:focus-within { border-color: blue }"},
        "a component": {"a.jsx": 'const A = () => <Dialog.Content className="outline-none">x</Dialog.Content>'},
        "not focusable": {"a.jsx": 'const A = () => <div className="outline-none" tabIndex={-1}><span className="outline-none">x</span></div>'},
        "a state the library sets": {"a.jsx": 'const A = () => <button className="outline-none data-[highlighted]:bg-neutral-100">x</button>'},
        "a wrapper utility": {"a.jsx": 'const A = () => <div className="focus-within:ring-2"><input aria-label="a" className="outline-none" /></div>'},
        "a peer": {"a.jsx": 'const A = () => <label><input className="peer outline-none" /><span className="peer-focus-visible:ring-2">x</span></label>'},
        "a child": {"a.jsx": 'const A = () => <button className="group outline-none"><span className="group-focus:underline">x</span></button>'},
        "classes from a helper": {"a.jsx": 'const A = () => <button className={cn(buttonVariants({ size }), "outline-none")}>x</button>'},
    }
    LOUD = {
        "a button class": {"a.css": ".btn { outline: none }"},
        "a styled button": {"a.tsx": "const Go = styled.button`\n  outline: none;\n`;\nexport default () => <Go>go</Go>;\n"},
        "a reset": {"a.css": "*:focus { outline: none }"},
        "a native control": {"a.jsx": 'const A = () => <button className="outline-none rounded">x</button>'},
        "a motion element": {"a.jsx": 'const A = () => <motion.a href="/x" className="focus:outline-none">x</motion.a>'},
    }

    def test_only_reports_what_someone_could_tab_to_and_nothing_else_draws(self):
        for expected, cases in ((False, self.QUIET), (True, self.LOUD)):
            for number, (label, files) in enumerate(cases.items()):
                with self.subTest(label):
                    found = [f for f in self.findings(self.site(files, name="f%d%d" % (expected, number))) if f.code == "A11Y-002"]
                    self.assertEqual(bool(found), expected, [f.message for f in found])
                    self.assertNotIn("__styled", " ".join(f.message for f in found))


class ImagesAndRenderers(Base):
    def codes_of(self, files, name):
        return self.codes(self.site(files, name=name))

    def test_an_image_whose_box_is_or_may_be_held_is_not_reported(self):
        page = "const A = () => (%s)"
        quiet = {"module class": page % "<img src=a className={styles.cover} />", "unknown class": '<img src=a class="cover">',
                 "out of flow": page % '<div className="relative aspect-video"><img src=a className="absolute inset-0 object-cover" /></div>',
                 "framed": page % "<figure style={{ aspectRatio: '4 / 3' }}><Suspense fallback={<img src=a />}><Scene /></Suspense></figure>",
                 "framing component": page % "<AspectRatio ratio={2}><img src=a /></AspectRatio>",
                 "fixed height": page % '<img src=a className="h-8" />', "from the parent": page % '<div className="[&_img]:size-10"><img src=a /></div>',
                 "rule on the box": "<style>.tile{aspect-ratio:1}</style><div class=tile><img src=a></div>",
                 "angular bindings": "<img [src]='u' [width]='w' [height]='h' [alt]='a'>", "server attributes": "<img src=a {{ image_attributes }}>",
                 "hidden": "<img src=a hidden>"}
        for number, (label, text) in enumerate(quiet.items()):
            with self.subTest(label):
                name = "a.jsx" if text.startswith("const") else "a.html"
                self.assertFalse(self.codes_of({name: text}, "q%d" % number) & {"PERF-001", "A11Y-001"} - ({"A11Y-001"} if label != "angular bindings" else set()))
        for number, text in enumerate(("<img src=a>", '<div class="rounded-lg"><img src=a class="w-full"></div>', "<style>.x{color:red}</style><p class=x><img class=x src=a></p>")):
            with self.subTest(text):
                self.assertIn("PERF-001", self.codes_of({"a.html": text}, "l%d" % number))

    def test_a_logo_is_not_the_hero(self):
        page = "<!doctype html><title>t</title><main><img src=/logo.svg class=hero-logo width=900 height=90 loading=lazy></main>"
        self.assertFalse(self.codes_of({"index.html": page}, "logo") & {"PERF-009", "PERF-010"})

    def test_the_pixel_ratio_matters_only_where_a_renderer_is_sized_by_it(self):
        quiet = ("const crisp = window.devicePixelRatio > 1;", "const c = el.getContext('2d'); c.width = w * devicePixelRatio;",
                 "renderer.setPixelRatio(Math.min(devicePixelRatio, 2));", "const s = 'renderer.setPixelRatio(devicePixelRatio)';")
        loud = ("// Math.min(devicePixelRatio, 2) would be better\nrenderer.setPixelRatio(devicePixelRatio);",
                "renderer.setPixelRatio(window.devicePixelRatio || 1);", "const dpr = window.devicePixelRatio || 1;\nrenderer.setPixelRatio(dpr);",
                "export default () => <Canvas dpr={window.devicePixelRatio} />;",
                "const gl = canvas.getContext('webgl');\ncanvas.width = innerWidth * devicePixelRatio;")
        for expected, cases in ((False, quiet), (True, loud)):
            for number, text in enumerate(cases):
                with self.subTest(text):
                    self.assertEqual("PERF-006" in self.codes_of({"a.jsx": text}, "p%d%d" % (expected, number)), expected)

    def test_a_font_url_is_judged_only_when_all_of_it_is_written(self):
        link = "<link rel=stylesheet href='https://fonts.googleapis.com/css2?family=Lora%s'>"
        for number, (tail, expected) in enumerate((("&display=block", False), ("&display=swap", False), ("&{{ extra }}", False), ("", True))):
            with self.subTest(tail):
                self.assertEqual("PERF-008" in self.codes_of({"a.html": link % tail}, "u%d" % number), expected)


class MatchingWork(Base):
    def calls(self, module, html):
        counted = []
        real = module.matches
        with mock.patch.object(module, "matches", lambda *a: counted.append(1) or real(*a)):
            self.findings(self.site({"a.html": "<!doctype html><title>t</title>" + html}, name="w%d" % len(html)))
        return len(counted)

    def test_images_times_sizing_rules_is_bounded(self):
        rules = "<style>%s</style>" % "".join(".d%d img{height:1px}" % i for i in range(1000))
        self.assertLess(self.calls(performance, rules + "<img src=a>" * 1000), 1000)

    def test_elements_times_overlay_rules_is_bounded(self):
        rules = "<style>%s</style>" % "".join(".a%d::before{content:'';position:absolute;inset:0;background:red}" % i for i in range(1000))
        self.assertLess(self.calls(colors, rules + "<div>x</div>" * 1000), 1000)


class Cases(Base):
    """Helpers for quiet/loud tables; holds no tests, so that subclasses do not repeat any."""

    PAGE = "<!doctype html><html lang=en><head><title>t</title><meta name=viewport content='width=device-width%s'></head><body>%s</body></html>"
    checked = 0  # each case gets a folder of its own: files of another one would be part of the same project

    def check(self, rule, quiet, loud):
        """A case is one file, (name, text), or several: {name: text, ...}."""
        for expected, cases in ((False, quiet), (True, loud)):
            for case in cases:
                files = case if isinstance(case, dict) else dict([case])
                self.checked += 1
                with self.subTest(rule=rule, text=files):
                    self.assertEqual(rule in self.codes(self.site(files, name="case%d" % self.checked)), expected)

    def page(self, body, viewport=""):
        return ("index.html", self.PAGE % (viewport, body))


class StructureAndFrameworkSyntax(Cases):
    def test_documents(self):
        shell = "<!doctype html><html lang=en><head><title>t</title></head><body><noscript>You need JavaScript to run this app.</noscript><div id=root></div></body></html>"
        self.check("A11Y-009", [("index.html", shell)], [self.page("<p>one two three four</p>")])
        self.check("A11Y-008", [self.page("<h1 class='md:hidden'>a</h1><h1 class='hidden md:block'>a</h1>"), self.page("<h1 v-if=x>a</h1><h1 v-else>b</h1>"),
                                self.page("<h1>a</h1><noscript><h1>b</h1></noscript>")], [self.page("<h1>a</h1><h1>b</h1>")])
        self.check("A11Y-005", [self.page("<h1>t</h1>", ", maximum-scale=5"),
                                ("layout.tsx", "export const viewport = { width: 'device-width' };\nconst map = { maximumScale: 1 };\n")],
                   [self.page("<h1>t</h1>", ", maximum-scale=1.5"), ("layout.tsx", "export const viewport = { maximumScale: 1 };\n")])
        self.check("A11Y-010", [("a.jsx", "const A = () => <><h1>a</h1><h2>b</h2></>;\nconst B = () => <div><h3>c</h3></div>;\n")],
                   [("a.jsx", "const A = () => <div><h1>a</h1><h3>b</h3></div>;\n")])

    def test_controls_and_media(self):
        self.check("A11Y-011", [self.page("<input type=file class=hidden>"), self.page("<input type=file style='display:none'>"),
                                self.page("<input type=text name=website tabindex=-1 autocomplete=off>")], [self.page("<input type=file>")])
        self.check("A11Y-007", [self.page("<audio autoplay muted src=a></audio>")], [self.page("<audio autoplay src=a></audio>")])
        video = "<video autoplay muted loop src=a></video>"
        self.check("A11Y-017", [self.page(video + "<button aria-label='Pause video'></button>")], [self.page(video + "<button>Share</button>")])
        self.check("TECH-001", [("a.js", "const debuggerOn = 1; foo(debugger_);\n")], [("a.js", "if (x) debugger;\n")])

    def test_framework_syntax(self):
        self.check("A11Y-001", [("a.jsx", "const A = () => <img src={a} aria-hidden />;\n"), ("b.jsx", "const A = () => <img src={a} aria-hidden={true} />;\n")],
                   [("a.jsx", "const A = () => <img src={a} aria-hidden={false} />;\n")])
        self.check("A11Y-004", [("a.html", '<div role=button tabindex=0 x-on:click="go()" x-on:keydown.enter="go()">x</div>'),
                                ("b.html", '<div role=button tabindex=0 (click)="go()" (keydown.enter)="go()">x</div>'),
                                ("a.jsx", "const A = () => <mesh onClick={go}><group onClick={go} /></mesh>;\n")],
                   [("a.html", '<div (click)="go()">x</div>'), ("a.jsx", "const A = () => <span onClick={go}>x</span>;\n")])
        self.check("A11Y-013", [("a.jsx", 'const A = () => <Item render={<a href="/x" />}>Title</Item>;\n')], [("a.jsx", 'const A = () => <p><a href="/x" /></p>;\n')])


class FontShorthand(Base):
    def test_the_family_is_what_follows_the_size(self):
        css = (":root{--d:'Archivo Narrow';--w:700}.a{font:var(--w) clamp(7rem,17vw,15rem)/0.9 var(--d)}.b{font:1rem / 1.5 Inter}"
               ".c{font-family:Georgia}.e{font-family:'Inter Variable'}.f{font-family:KaTeX_Main}.g{font:var(--size) Lobster}")
        self.assertNotIn("TYPO-001", self.codes(self.site({"a.css": css}, name="three")))
        more = self.findings(self.site({"a.css": css + ".h{font:italic 12px/1 'Fira Code'}"}, name="four"))
        message = next(f.message for f in more if f.code == "TYPO-001")
        self.assertIn(": Archivo Narrow, Fira Code, Georgia, Inter", message)


class FilledByAScript(Base):
    def test_an_empty_control_a_script_writes_into_is_not_judged(self):
        page = ("<!doctype html><html lang=en><head><title>t</title><meta name=viewport content='width=device-width'></head><body><h1>t</h1>"
                '<button type=button id=past></button>\n<a href=/x id=more></a>\n<button><span id=label></span></button><script src=app.js></script></body></html>')
        js = ('const past = document.getElementById("past"); past.textContent = "Show finished";\n'
              'document.querySelector("#more").textContent = "More"; document.querySelector("#label").textContent = "Go";\n')
        self.assertFalse(self.codes(self.site({"index.html": page, "app.js": js}, name="named")) & {"A11Y-012", "A11Y-013"})
        for number, script in enumerate(("const passed = 1;\n", 'log("the past");\n')):
            found = [f.code for f in self.findings(self.site({"index.html": page, "app.js": script}, name="not%d" % number))]
            self.assertEqual([found.count("A11Y-012"), found.count("A11Y-013")], [2, 1])


class ResponsiveContext(Cases):
    def test_fields_scrollers_and_screens(self):
        self.check("RESP-004", [("a.jsx", 'const A = () => <input className="text-sm max-md:text-base" />;\n'),
                                ("a.jsx", 'const A = () => <input className="text-sm any-pointer-coarse:text-base" />;\n'),
                                ("a.css", "input { font-size: 14px } @media (max-width: 40rem) { input { font-size: 16px } }")],
                   [("a.css", "input { font-size: 14px } @media (min-width: 60rem) { input { font-size: 16px } }"), ("a.jsx", 'const A = () => <input className="text-sm" />;\n')])
        self.check("RESP-006", [("a.css", ".scroll { overflow-x: auto } .wide { width: 1000px }"), ("a.css", "table { width: 900px }")], [("a.css", ".wide { width: 1000px }")])
        self.check("RESP-003", [("a.jsx", 'const A = () => <div className="min-h-screen min-h-dvh" />;\n')], [("a.jsx", 'const A = () => <div className="min-h-screen" />;\n')])
        self.check("RESP-002", [("a.css", "".join(".c%d { width: 300px; }" % i for i in range(9)))], [self.page("<h1>t</h1><style>.a{width:300px}</style>")])

    def test_a_head_that_something_else_fills_is_not_judged(self):
        bare = "<!doctype html><html lang=en><head>%s</head><body><h1>t</h1></body></html>"
        partial = '<html lang="ar">\n<body><p>x</p></body></html>\n'
        for rule in ("RESP-001", "A11Y-006"):
            self.check(rule, [("index.astro", "<html lang=en><head><BaseHead/></head><body><h1>t</h1></body></html>"), ("a.ejs.html", bare % '<%- include("meta") %>'),
                              ("a.html", bare % '{% include "meta.html" %}'), ("a.html", partial)], [("a.html", bare % "<meta charset=utf-8>")])


class ContrastThatCannotBeKnown(Base):
    def contrast(self, files, name):
        return [f.message for f in self.findings(self.site(files, name=name)) if f.code == "A11Y-016"]

    def test_quiet(self):
        head = "<!doctype html><html lang=en><title>t</title>"
        cases = {
            "a page without a body tag": {"index.html": head + "<style>body{background:#101516;color:#edf2eb}button{background:#192122;color:inherit}</style><button>Play</button>"},
            "an icon child": {"a.jsx": 'const A = () => <button className="bg-white text-gray-300">{t.icon}</button>;\n'},
            "another package's page": {"apps/docs/package.json": "{}", "apps/docs/app.css": "body{background:#000}", "apps/web/package.json": "{}",
                                       "apps/web/card.css": "body{margin:0}.card-title{color:#222}"},
            "a size that cannot be worked out": {"a.css": ".a{color:#888;background:#fff;font-size:6vw}.b{color:#888;background:#fff;font-size:x-large}"
                                                          ".c{color:#888;background:#fff;font:700 2rem/1.1 serif}.d{color:#888;background:#fff;font-size:calc(2rem + 1vw)}"},
            "not text": {"a.css": "hr{color:#ddd;background:#fff}svg.logo{color:#ddd;background:#fff}.btn--disabled{color:#ddd;background:#fff}"
                                  "[data-disabled]{color:#ddd;background:#fff}::-moz-placeholder{color:#ddd;background:#fff}"},
            "a redefined palette": {"a.css": '@import "tailwindcss";\n@theme { --color-gray-400: #222222; }\n', "a.jsx": 'const A = () => <p className="bg-white text-gray-400">x</p>;\n'},
        }
        for number, (label, files) in enumerate(cases.items()):
            with self.subTest(label):
                self.assertEqual(self.contrast(files, "q%d" % number), [])

    def test_still_reported(self):
        cases = ({"index.html": "<!doctype html><title>t</title><style>body{background:#101516}p{color:#333}</style><p>x</p>"},
                 {"a.css": ".a{color:#ccc;background:#fff;font-size:6vw}"}, {"a.jsx": 'const A = () => <p className="bg-white text-gray-400">{label}</p>;\n'},
                 {"web/package.json": "{}", "web/app.css": "body{background:#000}", "web/card.css": ".card-title{color:#222}"})
        for number, files in enumerate(cases):
            with self.subTest(number):
                self.assertEqual(len(self.contrast(files, "l%d" % number)), 1)


class MotionInContext(Cases):
    def test_overrides_loops_effects_and_drags(self):
        spin = "@keyframes spin { to { transform: rotate(360deg) } } .tools>img { animation: spin 9s infinite }"
        self.check("MOT-001", [("a.css", spin + "@media (prefers-reduced-motion: reduce) { .grid .tools>img, .grid * { animation: none } }"),
                               ("a.js", "const measure = () => { read(); };\nconst onResize = () => requestAnimationFrame(measure);\n"
                                        "new ResizeObserver(() => requestAnimationFrame(measure)).observe(el);\n"),
                               ("a.jsx", 'import { motion } from "motion/react";\nexport default () => <motion.div drag />;\n'),
                               ("a.jsx", "useFrame((state) => {\n  if (ref.current) ready.current = true;\n});\n")],
                   [("a.css", spin + "@media (prefers-reduced-motion: reduce) { .other img { animation: none } }"),
                    ("a.js", "function tick() {\n  draw();\n  requestAnimationFrame(tick);\n}\nrequestAnimationFrame(tick);\n"),
                    ("a.js", "const tick = () => requestAnimationFrame(tick);\ntick();\ntick();\n"),
                    ("a.jsx", "useFrame((_, delta) => {\n  ref.current.rotation.y += delta;\n});\n"), ("a.jsx", "useFrame(animate);\n")])
        self.check("MOT-006", [("a.jsx", "useEffect(() => { log(); }, []);\nconst go = () => gsap.to('.x', { x: 1 });\n"),
                               ("a.jsx", "useEffect(() => { gsap.to('.x', { x: 1 }); return () => gsap.killTweensOf('.x'); }, []);\n"),
                               ("a.js", "const measure = () => {};\nconst onResize = () => requestAnimationFrame(measure);\nonResize(measure);\n")],
                   [("a.jsx", "useEffect(() => {\n  gsap.to('.x', { x: 1 });\n}, []);\n"), ("a.jsx", "useEffect(() => { const l = new Lenis(); }, []);\n")])


class StyleTellPrecision(Cases):
    def test_a_card_colour_and_an_unchanged_weight_are_neither(self):
        boxes = 'const A = () => <>%s</>;\n'
        card = '<div className="%s rounded-lg border shadow-sm">x</div>\n'
        self.check("SLOP-005", [("a.jsx", boxes % ('<div className="bg-card rounded-lg">x</div>\n' * 6))],
                   [("a.jsx", boxes % (card % "price-card" * 6))])
        self.check("SLOP-013", [("a.jsx", 'const A = () => <a className="font-semibold hover:font-semibold">x</a>;\n')],
                   [("a.jsx", 'const A = () => <a className="hover:font-bold">x</a>;\n')])


class SampledFalsePositives(Cases):
    """Each case was a wrong finding in the sample drawn from real projects."""

    def test_focus_indicators_that_exist(self):
        removed = ".tab { outline: none }\n"
        self.check("A11Y-002", [("a.css", removed + ".tab:focus-visible { outline: 2px solid color-mix(in srgb, red 50%, transparent) }"),
                               ("a.css", removed + ".tab:focus-visible::before { outline: 2px solid blue }"),
                               ("a.css", ":where(dialog) { outline: none }")],
                   [("a.css", removed + ".tab:focus-visible { outline: 2px solid transparent }"), ("a.css", ":where(button) { outline: none }")])
        self.check("A11Y-002", [("a.css", ".row { outline: none }\n.row[data-active] { background: #eee }"), ("a.css", ".MenuPopup { outline: 0 }"),
                               ("a.css", ".switch button:focus-visible { outline: 0; outline: 2px solid gray }"),
                               ("a.tsx", 'const v = cva("cn-button outline-none");\n'),
                               ("a.css", ".box:focus-within { outline: 2px solid blue }\n.box input:focus { outline: none }"),
                               ("a.css", ".Group:has(.Input:focus-visible) { outline: 2px solid blue }\n.Input:focus { outline: none }"),
                               ("a.css", ".dock-menu-list { outline: none }")],
                   [("a.css", ".popover-trigger { outline: none }"), ("a.css", ".a-button { outline: 2px solid red; outline: 0 }"),
                    ("a.tsx", 'const v = cva("inline-flex outline-none");\n')])

    def test_variables_that_a_theme_redefines(self):
        tokens = ":root { --ink: #fafafa }\n"
        light = ':root[data-theme="light"] { --ink: #18181b }\n:root[data-theme="light"] .cta { background: #fff; color: var(--ink) }'
        self.check("A11Y-016", [("a.css", tokens + light)], [("a.css", tokens + ".cta { background: #fff; color: var(--ink) }")])

    def test_things_that_do_not_move(self):
        spin = "@keyframes spin { to { transform: rotate(360deg) } }\n"
        self.check("MOT-001", [("a.css", spin + ".a { animation: spin 1s linear infinite paused }"),
                               ("a.css", spin + ".a { animation: spin 1s infinite; animation-play-state: paused }")],
                   [("a.css", spin + ".a { animation: spin 1s linear infinite }")])
        self.check("MOT-004", [("a.css", ".a { transition: 0s 0s height }")], [("a.css", ".a { transition: height 0.2s }")])
        self.check("MOT-005", [("a.css", ".a { transition: 100ms ease; transition-property: height }")],
                   [("a.css", ".a { transition-property: height; transition: 100ms ease }")])
        self.check("MOT-006", [("a.js", "function tick() { requestAnimationFrame(tick); }\nrequestAnimationFrame(tick);\n")],
                   [("a.svelte", "<script>\n  $effect(() => {\n    const tick = () => { requestAnimationFrame(tick); };\n    tick();\n  });\n</script>\n")])

    def test_urls_gradients_cards_and_specifications(self):
        url = "const u = `https://fonts.googleapis.com/css2?family=${name}:wght@${weight}%s`;\n"
        self.check("PERF-008", [("a.js", url % "&display=swap"), ("a.js", "const u = `https://fonts.googleapis.com/css2?${params}`;\n"), ("a.js", "const help = 'https://fonts.googleapis.com/css2?family=\u2026';\n")],
                   [("a.js", url % "")])
        self.check("SLOP-001", [("a.css", ".a { background: linear-gradient(90deg, #ff0000, #8b5cf6, #ec4899, #00ff00) }"),
                                ("a.css", ".a { background: radial-gradient(#8b5cf6, transparent), radial-gradient(#ec4899, transparent) }")],
                   [("a.css", ".a { background: linear-gradient(90deg, #6366f1, #a855f7) }")])
        head = '<!doctype html><html lang="en"><head><title>T</title>%s</head><body></body></html>'
        self.check("RESP-001", [("index.html", head % '<script src="https://www.w3.org/Tools/respec/respec-w3c" class="remove"></script>')],
                   [("index.html", head % ""), ("index.html", head % '<script src="/respect-cookies.js"></script>')])


class OptInRules(Base):
    def test_they_are_reported_only_when_named(self):
        root = self.site({"a.css": "".join(".w%d { will-change: transform }\n" % i for i in range(4))})
        for argv, expected in (((), False), (("--select", "PERF"), True), (("--select", "all"), True)):
            code, out, _ = self.cli(str(root), "--json", *argv)
            self.assertEqual("PERF-003" in {f["rule"] for f in json.loads(out)["findings"]}, expected, argv)
        rules = json.loads(self.cli("--rules", "--json")[1])["rules"]
        self.assertEqual({r["id"] for r in rules if r["opt_in"]}, {"ART-002", "PERF-003", "RESP-002", "SLOP-013"})


class OwnGuidance(Base):
    """Snippets the skill recommends must not be reported by its own tool."""

    def test_only_a_downloaded_face_needs_font_display(self):
        self.assertNotIn("TYPO-003", self.codes(self.site({"a.css": '@font-face { font-family: "F"; src: local("Arial"); size-adjust: 104%; }'})))
        self.assertIn("TYPO-003", self.codes(self.site({"a.css": '@font-face { font-family: "F"; src: local("F"), url(f.woff2); }'}, name="b")))

    def test_removing_the_element_for_reduced_motion_wins_whatever_the_specificity(self):
        css = (".g:is(:hover, :focus-visible)::before { animation: tear 260ms 1; }\n@keyframes tear { to { transform: translateX(3px); } }\n"
               "@media (prefers-reduced-motion: reduce), (forced-colors: active) { .g::before { %s } }\n")
        for n, (rule, reported) in enumerate((("display: none", False), ("content: none", False), ("animation: none", True))):
            with self.subTest(rule):
                self.assertEqual("MOT-001" in self.codes(self.site({"a.css": css % rule}, name="m%d" % n)), reported)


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
