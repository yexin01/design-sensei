"""What the static checks conclude from what styles do, not from how they are written.

Each table lists samples that must stay quiet and samples that must be reported, as in the reviews they come from.
"""

import json
import unittest
from importlib import import_module
from unittest import mock

from tests import helpers  # noqa: F401  # makes scripts/ importable
import design_eval as de
from dslib.evaluation import project as project_module

regressions = import_module("tests.design-evaluations.test_regressions")

BUTTON = 'const A = () => <button type="button" className="%s">Go</button>;\n'
SLIDE = "@keyframes slide { to { transform: translateX(10px) } }\n"
ICONS = "import { X, Sun, Moon } from 'lucide-react';\n"


class Samples(regressions.Cases):
    def compare(self, rule, name, quiet, loud, wrap="%s"):
        self.check(rule, [(name, wrap.replace("%s", text)) for text in quiet], [(name, wrap.replace("%s", text)) for text in loud])


class FocusStylesThatDrawNothing(Samples):
    def test_utilities(self):
        self.compare("A11Y-002", "a.jsx",
                     ["outline-none focus:ring-2", "outline-none focus:ring-blue-500", "border outline-none focus:ring-0 focus:border-blue-600",
                      "outline-none focus:[box-shadow:0_0_0_3px_blue]", "outline-none focus:inset-ring-2", "outline-none focus:shadow-[0_0_0_3px_blue]",
                      "outline-none focus:bg-blue-50"],
                     ["outline-none focus:ring-0", "outline-none focus:ring-transparent", "outline-none focus:shadow-none", "outline-none focus:border-transparent",
                      "outline-none focus:ring-offset-2", "outline-none focus:outline-offset-2", "outline-none focus:outline-0"], BUTTON)

    def test_declarations(self):
        self.compare("A11Y-002", "a.scss",
                     ["box-shadow: var(--ring)", "box-shadow: 0 0 0 var(--w) blue", "box-shadow: 0 0 0 0 transparent, 0 0 0 3px blue", "box-shadow: inset 0 0 4px #00f",
                      "box-shadow: 0 0 0 rem(3) $blue", "border-color: transparent transparent blue", "background: #eee 0 0 no-repeat"],
                     ["box-shadow: 0 0 0 0 transparent", "box-shadow: 0 0 0 0px blue", "box-shadow: 0 0 0 3px rgba(0,0,0,0)", "border: 1px solid transparent",
                      "background: transparent", "background: rgb(0 0 0 / 0)"], "button:focus { outline: none; %s }\n")
        self.compare("A11Y-002", "a.css",
                     ["outline-style: solid; outline-width: 2px", "outline-style: auto", "outline: thick solid blue", "text-decoration: underline"],
                     ["outline-width: 0", "outline: 2px solid rgba(0,0,0,0)"], "button { outline: none }\nbutton:focus-visible { %s }\n")
        self.compare("A11Y-002", "b.css", ["focus:ring-2"], ["focus:ring-0"], ".btn { @apply px-2 outline-none %s; }\n")


class NamesOfComponents(Samples):
    def test_buttons_and_links_that_show_only_an_icon(self):
        self.compare("A11Y-012", "a.tsx",
                     ['<Button size="icon"><X /><span className="sr-only">Close</span></Button>', '<Button size="icon" aria-label="Close"><X /></Button>',
                      '<Button size="icon" {...props}><X /></Button>', '<Button size="icon">{icon}</Button>', '<Tooltip title="Close"><IconButton><X /></IconButton></Tooltip>',
                      "<CloseButton><X /></CloseButton>", "<Item render={<Button><X /></Button>}>Close</Item>", '<Button aria-hidden="true"><X /></Button>'],
                     ['<Button size="icon"><X className="h-4" /></Button>', '<Button size="icon">{dark ? <Sun /> : <Moon />}</Button>', "<IconButton onClick={close}><X /></IconButton>"],
                     ICONS + "export default () => %s;\n")
        self.compare("A11Y-013", "a.tsx",
                     ['<Link href="/x" aria-label="GitHub"><X /></Link>', '<Link href="/x"><X /> GitHub</Link>', '<Link href="/"><Logo /></Link>'],
                     ['<Link href="/x"><X /></Link>', "<Button asChild><Link href='/x'><X /></Link></Button>"], ICONS + "export default () => %s;\n")

    def test_fields_named_only_by_a_placeholder(self):
        self.compare("A11Y-011", "a.tsx",
                     ['<TextField placeholder="Email" label="Email" />', '<Input aria-label="Email" placeholder="a@b.c" />',
                      '<Label htmlFor="e">Email</Label><Input id="e" placeholder="a@b.c" />', '<FormControl><Input placeholder="a@b.c" /></FormControl>',
                      '<Form.Item label="Email"><Input placeholder="a@b.c" /></Form.Item>', '<Input type="email" name="email" />', '<Row label="Email"><input type="email" /></Row>',
                      '<Input placeholder="a@b.c" {...props} />'],
                     ['<TextField placeholder="Email" />', '<Input name="email" placeholder="a@b.c" />', '<Label>Email</Label><Input placeholder="a@b.c" />',
                      '<Form.Item name="email"><Input placeholder="a@b.c" /></Form.Item>'],
                     "export default () => <form>%s</form>;\n")

    def test_the_tab_order_of_a_control_that_has_a_name(self):
        self.compare("A11Y-015", "a.jsx", ["<input aria-label='a' tabIndex={0} />", "<input aria-label='a' tabIndex={-1} />", "<input aria-label='a' tabIndex={open ? 2 : 0} />", "<Foo tabIndex={2} />"],
                     ["<input aria-label='a' tabIndex={2} />"], "export default () => %s;\n")
        self.check("A11Y-015", [], [("a.html", "<label>x <select tabindex=4><option>a</option></select></label>"), ("a.vue", "<template><input aria-label=a :tabindex=\"3\" /></template>")])


class MotionBehindNames(Samples):
    def test_keyframes_of_styled_components(self):
        self.compare("MOT-001", "a.ts",
                     ["const s = keyframes`from { opacity: 0 }`;\nconst P = styled.div`animation: ${s} 1s;`;",
                      "const s = keyframes`from { left: 9px }`;\nconst P = styled.div`animation: ${s} 1s; @media (prefers-reduced-motion: reduce) { animation: none; }`;",
                      "const P = styled.div`animation: ${unknown} 1s;`;", "const P = styled.div`animation: ${(p) => p.anim} 1s;`;"],
                     ["const s = keyframes`from { left: 9px }`;\nconst P = styled.div`animation: ${s} 1s;`;",
                      "export const s: Keyframes = keyframes`from { left: 9px }`;\nconst x = css`animation: ${s} ${time} ease;`;",
                      "const s = keyframes`from { left: 9px }`;\nconst P = styled.div`animation-name: ${s}; animation-duration: 1s;`;"])

    def test_named_queries_and_mixins(self):
        self.compare("MOT-001", "a.css",
                     ["@custom-media --ok (prefers-reduced-motion: no-preference);\n@media (--ok) { .a { animation: slide 1s } }",
                      "@custom-media --ok (prefers-reduced-motion: no-preference);\n@custom-media --fancy (--ok);\n@media (--fancy) { .a { animation: slide 1s } }",
                      "@custom-media --calm (prefers-reduced-motion: reduce);\n@media not (--calm) { .a { animation: slide 1s } }",
                      "@media (--motionOK) { .a { animation: slide 1s } }", ".a { animation: slide 1s }\n@media (--motionNotOK) { .a { animation: none } }"],
                     ["@custom-media --md (width >= 48rem);\n@media (--md) { .a { animation: slide 1s } }"], SLIDE + "%s\n")
        ok = "@mixin motion-ok { @media (prefers-reduced-motion: no-preference) { @content; } }\n"
        self.compare("MOT-001", "a.scss",
                     [ok + ".a { @include motion-ok { animation: slide 1s; } }", ok + ".a { @include m.motion-ok() { animation: slide 1s; } }",
                      "@mixin calm { @media (prefers-reduced-motion: reduce) { @content; } }\n.a { animation: slide 1s; @include calm { animation: none; } }",
                      "@mixin calm { @media (prefers-reduced-motion: reduce) { @content; } }\n.a { animation: slide 1s; @include tools.calm { animation: none; } }",
                      ".a { animation: slide 1s; @include reduced-motion { animation: none; } }"],
                     ["@mixin wide { @media (min-width: 60em) { @content; } }\n.a { @include wide { animation: slide 1s; } }", ".a { @include tablet { animation: slide 1s; } }",
                      "@mixin motion-wide { @media (min-width: 60em) { @content; } }\n.a { @include motion-wide { animation: slide 1s; } }",
                      "@mixin motion-hover { &:hover { @content; } }\n.a { @include motion-hover { animation: slide 1s; } }"], SLIDE + "%s\n")


class SizesOfRealControls(Samples):
    def test_small_buttons(self):
        small, button = ".x { width: 16px; height: 16px } ", '</style><button class="x" type="button">x</button>'
        self.compare("RESP-005", "index.html",
                     [".b { min-width: 44px; min-height: 44px } " + small + '</style><button class="b x" type="button">x</button>',
                      ".b { padding: 12px } " + small + '</style><button class="b x" type="button">x</button>',
                      small + ".top .x { width: 44px; height: 44px }</style><div class=top><button class=x type=button>x</button></div>",
                      small + "@media (pointer: coarse) { .x { width: 44px; height: 44px } }" + button, small + '</style><button type="button"><span class="x"></span> Close</button>',
                      ".x { position: relative; width: 16px; height: 16px } .x::after { content: ''; position: absolute; inset: -14px }" + button,
                      small + '</style><a class="x" href="/">x</a>', ".x { width: 44px !important } " + small + button,
                      ".top .x { width: 44px; height: 44px } " + small + "</style><div class=top><button class=x type=button>x</button></div>"],
                     [small + button, ".x { width: 44px; height: 44px } .bar .x { width: 16px; height: 16px }</style><p class=bar><button class=x type=button>x</button></p>",
                      ".x { display: inline-flex; width: 20px; height: 20px }</style><a class=x href=/>x</a>", small + "</style><details><summary class=x>x</summary>a</details>"],
                     "<style>%s")
        self.compare("RESP-005", "a.css", [".btn-close { position: relative; width: 16px; height: 16px }\n.btn-close::before { content: ''; position: absolute; inset: -14px }"],
                     [".btn-close { width: 16px; height: 16px }", ".btn-close { width: 16px; height: 16px }\n.tip::before { content: ''; position: absolute; inset: -14px }"])
        self.compare("RESP-005", "a.jsx", ["relative h-4 w-4 before:absolute before:-inset-3", "h-4 w-4 p-3"], ["h-4 w-4"], BUTTON)
        self.check("RESP-005", [("a.jsx", "const A = () => <button type='button' className='relative h-4 w-4'><span className='absolute -inset-2.5' />x</button>;\n")],
                   [("a.vue", "<template><button v-for='i in 3' class=dot type=button>x</button></template>\n<style scoped>.dot { width: 8px; height: 8px }</style>\n")])

    def test_a_rule_is_reported_once_however_many_controls_it_makes_small(self):
        found = self.findings(self.site({"a.html": "<style>.x { width: 16px; height: 16px }</style>" + "<button class=x type=button>x</button>\n" * 3}))
        self.assertEqual([f.line for f in found if f.code == "RESP-005"], [1])

    def test_fixed_widths_in_markup(self):
        self.compare("RESP-006", "a.jsx",
                     ["<div className='w-[900px] max-w-full'>x</div>", "<div className='md:w-[900px]'>x</div>", "<div className='w-[900px] max-md:w-full'>x</div>",
                      "<div className='absolute w-[900px] blur-3xl'>x</div>", "<div className='overflow-x-auto'><p className='w-[900px]'>x</p></div>", "<div className='w-[320px]'>x</div>",
                      "<img alt='' src='a' className='w-[900px] h-auto' />", "<div style={{ width: 900, maxWidth: '100%' }}>x</div>", "new ImageResponse(<div style={{ width: 1200 }}>x</div>)"],
                     ["<div className='w-[900px]'>x</div>", "<div className='min-w-[60rem]'>x</div>", "<div style={{ width: 900 }}>x</div>", "<iframe title='m' src='a' className='w-[900px]' />"],
                     "export default () => %s;\n")
        image = '<img alt="" src=a style="width: 900px">'
        self.check("RESP-006", [("a.html", "<style>img { max-width: 100% }</style>" + image)], [("a.html", image), ("a.css", "img.hero { width: 900px }")])


class LinksAndFonts(Samples):
    def test_placeholder_links(self):
        self.compare("TECH-003", "a.jsx",
                     ['<a href="#">Back to top</a>', '<a href="#">Top</a>', '<a href="#" aria-label="Scroll to top">x</a>', '<a href="#pricing">Pricing</a>',
                      '<b data-a={"#"}>x</b>', '<svg><use href="#" /></svg>'],
                     ['<a href="#">Pricing</a>', '<a href="#">Top stories</a>', '<Link href="#">Pricing</Link>', '[{ name: "Docs", href: "#" }].map((n) => <a href={n.href}>{n.name}</a>)'],
                     "export default () => <div>{%s}</div>;\n")

    def test_icon_fonts_need_no_swap(self):
        self.compare("PERF-008", "a.html", ["css2?family=Material+Symbols+Outlined:opsz@24", "icon?family=Material+Icons|Material+Icons+Outlined", "css2?family=Lora&display=swap"],
                     ["css2?family=Lora", "css2?family=Lora&family=Material+Icons"], '<link rel=stylesheet href="https://fonts.googleapis.com/%s">')


class TextForScreenReaders(Samples):
    def test_it_is_not_judged_for_contrast_whatever_its_class_is_called(self):
        page = "<!doctype html><title>t</title><style>body { background: #fff } p { color: #ccc } .vh { %s }</style><p class=vh>For screen readers</p>"
        for name, wrap in (("a.html", page), ("a.css", ".vh { color: #ccc; background: #fff; %s }\n")):
            self.compare("A11Y-016", name, ["width: 1px; height: 1px; overflow: hidden", "clip-path: inset(50%)", "position: absolute; clip: rect(0 0 0 0)"],
                         ["position: absolute; overflow: hidden", "width: 1px; height: 1px", "clip: rect(0 0 0 0)"], wrap)

    def test_content_set_by_alpine_and_angular_names_a_control(self):
        self.compare("A11Y-012", "a.html", ["<button x-html='label'></button>", "<button ng-bind-html='label'></button>"], ["<button x-show='open'></button>"])


class DarkPages(Samples):
    def test_a_dark_page_or_theme_has_to_tell_the_browser(self):
        page = "<!doctype html><html lang=en><head><title>t</title>%s</head><body><p>x</p></body></html>"
        dark = "body { background: #fff } @media (prefers-color-scheme: dark) { body { background: #111 } }"
        self.compare("TECH-005", "index.html",
                     ["<style>body { background: #fff }</style>", "<style>:root { color-scheme: light dark } " + dark + "</style>",
                      "<meta name=color-scheme content='light dark'><style>" + dark + "</style>", "<style>" + dark + "</style><script>document.documentElement.style.colorScheme = 'dark'</script>",
                      "<link rel=stylesheet href=theme.css><style>" + dark + "</style>", "<style>@media (prefers-color-scheme: dark) { img { opacity: 0.8 } }</style>"],
                     ["<style>" + dark + "</style>", "<style>:root { --bg: #111 } body { background: var(--bg) }</style>", "<style>:root { --bg: #fff } .dark { --bg: #111 }</style>",
                      "<style>[data-theme='dark'] { --bg: #111 }</style>"], page)
        self.check("TECH-005", [("a.html", "<!doctype html><title>t</title><body class='bg-white dark:bg-black'>x")], [("a.html", "<!doctype html><title>t</title><body class='bg-neutral-950 text-white'>x")])


class WhatAScanCovers(regressions.Base):
    def test_a_route_is_not_taken_for_build_output(self):
        page = "export default () => <img src='a.png' />;\n"
        root = self.site({"app/vendor/page.tsx": page, "src/pages/build/index.vue": "<template><img src=a></template>", "routes/out/x.svelte": "<img src=a>",
                          "app/dist/server/app/chunk.js": page, "vendor/lib/a.jsx": page, "dist/a.jsx": page, "node_modules/x/a.jsx": page})
        project = de.load_project(root)
        self.assertEqual([s.rel for s in project.sources], ["app/vendor/page.tsx", "routes/out/x.svelte", "src/pages/build/index.vue"])
        self.assertEqual(project.skipped_folders, ["dist", "vendor", "app/dist"])
        code, out, _ = self.cli(str(root))
        self.assertIn("not read, as build output or third-party code: dist, vendor, app/dist;", out)
        self.assertEqual(json.loads(self.cli(str(root), "--json")[1])["skipped_folders"], ["dist", "vendor", "app/dist"])
        self.assertEqual([s.rel for s in de.load_project(root / "dist").sources], ["a.jsx"])  # named: read

    def test_an_incomplete_scan_is_not_a_pass(self):
        root = self.site({"f%d.css" % i: "a{}" for i in range(5)})
        with mock.patch.object(project_module, "MAX_FILES", 3):
            for argv in ((), ("--strict",), ("--fail-on", "never")):
                self.assertEqual(self.cli(str(root), *argv)[0], 3, argv)
            (root / "bad.html").write_text("<img src=a>", encoding="utf-8")
            self.assertEqual(self.cli(str(root))[0], 1)  # an error found counts for more
        self.assertEqual(self.cli(str(root), "--exclude", "bad.html", "--strict")[0], 0)  # what is left out on purpose is not missing


if __name__ == "__main__":
    unittest.main()
