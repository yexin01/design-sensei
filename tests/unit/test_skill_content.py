"""Rules in the guidance that a machine can hold the guidance and the examples to.

Each check here pins a value or a construct that once disagreed between two files or broke when rendered.
It reads skills/, knowledge/ and examples/ only; it cannot judge whether the advice is good.
"""

import re
import unittest

from tests import helpers

ROOT = helpers.ROOT
SKILL = ROOT / "skills" / "design-sensei"
STYLES = ROOT / "knowledge" / "design-styles"
TEXT_SUFFIXES = {".md", ".css", ".html", ".js", ".jsx", ".ts", ".tsx"}

VIEWPORT_UNIT = re.compile(r"\d(?:vw|vh|vi|vb|vmin|vmax|svw|svh|lvw|lvh|dvw|dvh|cqw|cqh|cqi|cqb|cqmin|cqmax)\b")
FONT_RELATIVE_UNIT = re.compile(r"\d(?:rem|em|ch|ex|cap|ic|lh|rlh)\b")
PROPERTY_BEFORE = re.compile(r"([A-Za-z_-][\w-]*)\s*:\s*[\"'`]?[^;{}:\"'`]*$")
# A viewport-only clamp() is harmless on these: they size boxes and space, not text.
SPACE_PROPERTY = re.compile(r"^(?:(?:padding|margin|inset|--space|--gap|--section)[\w-]*|gap|row-gap|column-gap|width|height|"
                            r"(?:min|max)-(?:width|height)|top|right|bottom|left|flex-basis|--ma|sectionPad)$")


def read_all(*folders):
    for folder in folders:
        for path in sorted(folder.rglob("*")):
            if path.is_file() and path.suffix in TEXT_SUFFIXES:
                yield path.relative_to(ROOT).as_posix(), path.read_text(encoding="utf-8")


def clamp_arguments(text, start):
    """The top-level arguments of a clamp( whose first argument begins at ``start``."""
    depth, args, current = 1, [], ""
    for char in text[start:]:
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if not depth:
                return args + [current]
        if char == "," and depth == 1:
            args.append(current)
            current = ""
        else:
            current += char
    return []


def viewport_only_text_sizes(text):
    """Lines whose text size follows the viewport alone, so browser zoom barely changes it."""
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        outside = line
        bad = False
        for match in re.finditer(r"clamp\(", line):
            args = clamp_arguments(line, match.end())
            if len(args) != 3:
                continue
            outside = outside.replace(",".join(args), "", 1)
            # A first argument without a number is a formula being explained, not a size.
            if not re.search(r"\d", args[0]) or not VIEWPORT_UNIT.search(args[1]) or FONT_RELATIVE_UNIT.search(args[1]):
                continue
            before = PROPERTY_BEFORE.search(line[:match.start()])
            bad = bad or not (before and SPACE_PROPERTY.match(before.group(1)))
        # Outside clamp(): a plain `font-size: 12vw`, or prose that sizes display type in viewport units.
        bad = bad or bool(re.search(r"(?<![\w-])font(?:-size)?\s*:\s*(?:[\w-]+\s+)*[\d.]+v(?:w|h|min|max)\b", outside))
        bad = bad or bool(re.search(r"(?i)\b(?:display|hero|heading|headline)s?\b[^.;\n]{0,30}?\b\d+(?:\s*-\s*\d+)?\s*v(?:w|h|min|max)\b", outside))
        if bad:
            found.append(number)
    return found


class DetectorTests(unittest.TestCase):
    def test_viewport_only_sizes_are_found_and_zoomable_ones_are_not(self):
        for bad in ("h1 { font-size: clamp(2.25rem, 6vw, 4.25rem); }", "display at `clamp(4rem, 12vw, 14rem)`",
                    ".t { font: 900 clamp(2.5rem, 8vw, 7rem)/1 serif; }", "h1 { font-size: 12vw; }", "Display type at 8-20vw as the visual"):
            self.assertEqual(viewport_only_text_sizes(bad), [1], bad)
        for good in ("h1 { font-size: clamp(2.25rem, 1rem + 4.5vw, 4.25rem); }", ":root { --space: clamp(1rem, 3vw, 2.5rem); }",
                     ".a { margin-top: clamp(1rem, 4vw, 2rem); gap: clamp(1rem, 3vw, 2rem); }", "width: min(17rem, calc(100vw - 2rem));"):
            self.assertEqual(viewport_only_text_sizes(good), [], good)


class GuidanceTests(unittest.TestCase):
    def assert_nowhere(self, pattern, folders, why):
        hits = ["%s:%d" % (rel, number) for rel, text in read_all(*folders) for number, line in enumerate(text.splitlines(), 1)
                if re.search(pattern, line)]
        self.assertEqual(hits, [], why)

    def test_text_sizes_keep_a_font_relative_term(self):
        hits = ["%s:%d" % (rel, number) for rel, text in read_all(SKILL, ROOT / "knowledge", ROOT / "examples")
                for number in viewport_only_text_sizes(text)]
        self.assertEqual(hits, [], "add a rem term (WCAG 1.4.4): with vw alone, zoom barely enlarges the text")

    def test_measure_in_ch_stays_within_the_stated_characters(self):
        # `ch` is the width of a 0: in common faces 55ch holds about 65-70 characters and 65ch about 80.
        wide = ["%s:%d %s" % (rel, number, value) for rel, text in read_all(SKILL, STYLES)
                for number, line in enumerate(text.splitlines(), 1) for value in re.findall(r"\b(\d{2,3})ch\b", line) if int(value) > 55]
        self.assertEqual(wide, [])

    def test_no_text_label_is_recommended_below_12px(self):
        small = []
        for rel, text in read_all(SKILL, STYLES):
            for number, line in enumerate(text.splitlines(), 1):
                if (re.search(r"(?i)\b(?:labels?|captions?|kickers?|legends?|bylines?|uppercase)\b", line)
                        and re.search(r"\b(?:[5-9]|1[01])(?:\s*-\s*\d+)?\s*px\b(?! blur)", line)
                        and not re.search(r"(?i)fail|mistake|unreadable|avoid|never|tracking[^.]*\b[5-9] px", line)):
                    small.append("%s:%d" % (rel, number))
        self.assertEqual(small, [], "eval TYPO-004 warns about text under 12 px")

    def test_at_most_two_families_plus_a_mono(self):
        self.assert_nowhere(r"(?i)two or three (?:type )?families", (SKILL, STYLES), "the typography reference allows two plus a mono")

    def test_stagger_totals_agree(self):
        over = []
        for rel, text in read_all(SKILL, STYLES, ROOT / "knowledge" / "animations"):
            for number, line in enumerate(text.splitlines(), 1):
                if "stagger" in line.lower():
                    over += ["%s:%d" % (rel, number) for value in re.findall(r"(?:total|spread)[^.;]*?\b(\d+)\s*ms", line) if int(value) > 600]
        self.assertEqual(over, [], "the motion reference keeps the whole spread near 500 ms")

    def test_live_regions_in_examples_do_not_wrap_buttons(self):
        # A live region is read out as one message; a button inside it is announced as text and may be repeated.
        wrapped = [rel for rel, text in read_all(SKILL, ROOT / "examples")
                   for match in re.finditer(r"<(\w+)\b[^>]*\brole=\"(?:status|alert)\"[^>]*>(.*?)</\1>", text, re.S)
                   if "<button" in match.group(2)]
        self.assertEqual(wrapped, [])

    def test_report_block_is_not_called_by_its_line_count(self):
        self.assert_nowhere(r"(?i)five-line (?:block|close)", (SKILL,), "the block in SKILL.md step 5 has six lines")


if __name__ == "__main__":
    unittest.main()
