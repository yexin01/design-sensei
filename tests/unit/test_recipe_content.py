"""Text checks on the fenced code of the recipes and the motion, shader and component notes.

Each check stands for a class of defect that was once reproduced in a browser and that the code shows
reliably. They read fenced blocks only, never prose."""

import re
import unittest

from tests import helpers

KNOWLEDGE = helpers.ROOT / "knowledge"
FOLDERS = ("implementation-recipes", "animations", "shaders", "components")
FENCE = re.compile(r"(?ms)^[ \t]*```([\w-]*)[ \t]*\n(.*?)^[ \t]*```[ \t]*$")
REACT = ("jsx", "tsx")
SCRIPT = ("js", "ts", "jsx", "tsx", "html")
STYLE = ("css", "html")


def blocks(*languages):
    """(file name, code of one block, code of every block in that file)."""
    for folder in FOLDERS:
        for path in sorted((KNOWLEDGE / folder).glob("*.md")):
            found = FENCE.findall(path.read_text(encoding="utf-8"))
            everything = "\n".join(code for _, code in found)
            for language, code in found:
                if language in languages:
                    yield "%s/%s" % (folder, path.name), code, everything


def arguments(code, call):
    """The text between the parentheses of every `call(...)`."""
    for match in re.finditer(r"\b%s\s*(<[^>()]*>)?\(" % call, code):
        depth, end = 1, match.end()
        while depth and end < len(code):
            depth += {"(": 1, ")": -1}.get(code[end], 0)
            end += 1
        yield code[match.end():end - 1]


def contrast_with_white(colour):
    channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 1.05 / (0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2] + 0.05)


class RecipeCode(unittest.TestCase):
    def clean(self, found, why):
        self.assertEqual(sorted(set(found)), [], why)

    def test_components_do_not_read_the_browser_while_rendering(self):
        found = []
        for name, code, _ in blocks(*REACT):
            found += [name for text in arguments(code, "useState") if re.search(r"matchMedia|window\.|document\.", text)]
            for component in re.findall(r"(?ms)^(?:export (?:default )?)?function [A-Z].*?^\}", code):
                if re.search(r"(?m)^  (const|let) .+ = (?!.*typeof).*\b(window|document)\.\w", component):
                    found.append(name)
            if re.search(r"=\{\s*(window\.)?matchMedia\(|(?m:^const \w+ = (window\.)?matchMedia\(.*\.matches)", code):
                found.append(name)  # the server has no window, and a value read once never follows a change
        self.clean(found, "use useSyncExternalStore, or state that an effect sets and keeps up to date")

    def test_only_a_discarded_canvas_loses_its_context(self):
        found = []
        for name, code, _ in blocks(*SCRIPT):
            lines = [line for line in code.splitlines() if line.strip()]
            for number, line in enumerate(lines):
                call = re.search(r"(\w+)\??\.getExtension\('WEBGL_lose_context'\)\??\.loseContext\(\)", line)
                if not call or "isConnected" in line or ".remove()" in "".join(lines[max(0, number - 2):number]):
                    continue
                source = re.search(r"\b%s = (.+?)\.getContext\(" % call.group(1), code)
                probe = source and (source.group(1).startswith("document.createElement(") or re.search(
                    r"\b%s = document\.createElement\(" % re.escape(source.group(1)), code))
                if not probe:
                    found.append(name)
        self.clean(found, "a canvas that is used again gets the dead context back")

    def test_a_lost_context_cannot_restart_the_loop(self):
        found = [name for name, code, _ in blocks(*SCRIPT)
                 if re.search(r"webglcontextlost|onDeviceLost", code) and "ResizeObserver" in code
                 and not re.search(r"!\w+\.isContextLost\(\)|if \((lost|stopped)\) return", code)]
        self.clean(found, "a resize or a tab switch after the loss must not start the loop again")

    def test_content_hidden_until_seen_is_printed(self):
        found = []
        for name, code, everything in blocks("css", "html", "js", "ts", "jsx", "tsx"):
            hides = re.search(r"opacity:\s*\[?\s*0(?![.\d])", code) and re.search(
                r"ScrollTrigger|scrollTrigger|onScroll\(|animation-timeline: view|\.is-visible\b", code)
            if hides and "@media print" not in everything and "@media screen" not in code:
                found.append(name)
        self.clean(found, "paper has no scroll position: add a print rule or hide under @media screen only")

    def test_an_opaque_canvas_is_not_printed(self):
        found = [name for name, code, everything in blocks(*SCRIPT)
                 if re.search(r"getContext\('webgl2?', \{\s*alpha: false", code) and "@media print" not in everything]
        self.clean(found, "an animating opaque WebGL canvas prints black")

    def test_no_debug_globals(self):
        self.clean([name for name, code, _ in blocks(*SCRIPT) if "window.__" in code], "remove the debug handle")

    def test_two_copies_of_a_component_do_not_share_ids_or_radio_groups(self):
        found = [name for name, code, _ in blocks(*REACT)
                 if re.search(r"export (default )?function [A-Z]", code)
                 and re.search(r"""\sid=["']|type="radio" name=["']""", code)]
        self.clean(found, "build the value from useId()")

    def test_forced_colours_keep_edges_and_highlights(self):
        found = []
        for name, code, everything in blocks(*STYLE):
            for selector, body in re.findall(r"([^{}\n]+)\{([^{}]*)\}", code):
                if re.search(r"(^|[\s,>])dialog\b|\.(popup|sheet|dialog)(?![-\w])", selector):
                    if re.search(r"\bborder:\s*(0|none)\b", body):
                        found.append(name + " (edge)")
                if ".indicator" in selector and "background" in body and "forced-colors" not in everything:
                    found.append(name + " (highlight)")
        self.clean(found, "backgrounds and shadows are dropped there: keep a transparent or Highlight border")

    def test_sideways_movement_follows_the_writing_direction(self):
        found = [name for name, code, _ in blocks(*SCRIPT)
                 if re.search(r"ArrowRight|scrollBy\(\{ left:", code) and not re.search(r"direction|rtl", code)]
        found += [name for name, code, everything in blocks(*STYLE)
                  if re.search(r"transform-origin:\s*(left|0[ ;%])", code) and not re.search(r"dir\(rtl\)|dir=.?rtl", everything)]
        self.clean(found, "mirror it under right-to-left")

    def test_joined_scripts_are_not_split_into_letters(self):
        found = [name for name, code, _ in blocks(*SCRIPT)
                 if re.search(r"""granularity: ["']grapheme""", code) and "Script=Arabic" not in code]
        self.clean(found, "a box per letter breaks Arabic letter shapes")

    def test_white_text_heroes_use_dark_enough_colours(self):
        found = []
        for name, _, everything in blocks(*REACT):
            if "color: '#fff'" in everything:
                found += ["%s %s" % (name, colour) for colour in re.findall(r"#[0-9a-f]{6}\b", everything)
                          if colour != "#ffffff" and contrast_with_white(colour) < 4.5]
        self.clean(found, "white text needs 4.5:1 on every colour it can sit on")


if __name__ == "__main__":
    unittest.main()
