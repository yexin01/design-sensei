"""Colour parsing and contrast maths against published reference values, and the `contrast` command."""

import json
import unittest

from tests import helpers
import contrast
from dslib import color

WHITE = color.Color(1.0, 1.0, 1.0)
BLACK = color.Color(0.0, 0.0, 0.0)


def ratio(a, b):
    return color.contrast_ratio(color.parse_color(a), color.parse_color(b))


class ParseTests(unittest.TestCase):
    def assertHex(self, text, expected):
        parsed = color.parse_color(text)
        self.assertIsNotNone(parsed, text)
        self.assertEqual(color.to_hex(parsed), expected, text)

    def test_hex_named_and_functional_forms(self):
        for text in ("#f00", "#ff0000", "#FF0000", "red", "rgb(255, 0, 0)", "rgb(255 0 0)", "rgb(100% 0% 0%)",
                     "hsl(0, 100%, 50%)", "hsl(0deg 100% 50%)", "hsl(1turn 100% 50%)", "color(srgb 1 0 0)", "light-dark(red, blue)"):
            self.assertHex(text, "#ff0000")
        self.assertHex("rebeccapurple", "#663399")
        self.assertHex("hsl(120 100% 25%)", "#008000")
        self.assertHex("hwb(0 0% 0%)", "#ff0000")

    def test_alpha(self):
        for text in ("#0008", "rgba(0,0,0,0.5)", "rgb(0 0 0 / 50%)", "oklch(0 0 0 / 0.5)"):
            self.assertAlmostEqual(color.parse_color(text).a, 0.53 if text == "#0008" else 0.5, 2, text)
        self.assertEqual(color.parse_color("transparent").a, 0.0)

    def test_unresolvable_values_are_not_guessed(self):
        for text in ("var(--x)", "currentColor", "inherit", "color-mix(in srgb, red 50%, blue)", "oklch(from red l c h)",
                     "rgb(var(--a) / 1)", "#12", "banana", "", "color(display-p3 1 0 0)", "linear-gradient(red, blue)"):
            self.assertIsNone(color.parse_color(text), text)

    def test_oklch_reference_values(self):
        # sRGB primaries in OKLCH as published by Bjorn Ottosson and used by CSS Color 4 tooling.
        for hex_value, expected in (("#ff0000", (0.62796, 0.25768, 29.23)), ("#00ff00", (0.86644, 0.29483, 142.50)),
                                    ("#0000ff", (0.45201, 0.31321, 264.05)), ("#ffff00", (0.96798, 0.21101, 109.77))):
            lightness, chroma, hue = color.color_to_oklch(color.parse_color(hex_value))
            self.assertAlmostEqual(lightness, expected[0], 4, hex_value)
            self.assertAlmostEqual(chroma, expected[1], 4, hex_value)
            self.assertAlmostEqual(hue, expected[2], 1, hex_value)
        self.assertAlmostEqual(color.color_to_oklch(WHITE)[0], 1.0, 4)
        self.assertEqual(color.color_to_oklch(BLACK), (0.0, 0.0, 0.0))

    def test_oklch_and_oklab_to_srgb(self):
        self.assertHex("oklch(0.62796 0.25768 29.2339)", "#ff0000")
        self.assertHex("oklch(62.796% 0.25768 29.2339deg)", "#ff0000")
        self.assertHex("oklab(0.62796 0.22486 0.12585)", "#ff0000")
        self.assertHex("oklch(1 0 0)", "#ffffff")
        self.assertHex("oklch(0.45201 0.31321 264.052)", "#0000ff")

    def test_out_of_gamut_oklch_keeps_lightness(self):
        mapped = color.parse_color("oklch(0.7 0.4 150)")
        self.assertTrue(all(0.0 <= c <= 1.0 for c in mapped[:3]))
        self.assertAlmostEqual(color.color_to_oklch(mapped)[0], 0.7, 2)


class ContrastTests(unittest.TestCase):
    def test_known_ratios(self):
        self.assertAlmostEqual(ratio("#000", "#fff"), 21.0, 6)
        self.assertAlmostEqual(ratio("#fff", "#fff"), 1.0, 6)
        for fg, expected in (("#777", 4.48), ("#767676", 4.54), ("#595959", 7.0), ("#ff0000", 4.0), ("#0000ff", 8.59), ("#bbb", 1.92)):
            self.assertAlmostEqual(round(ratio(fg, "#fff"), 2), expected, 2, fg)

    def test_display_never_rounds_across_a_threshold(self):
        self.assertEqual(color.display_ratio(4.4999), 4.49)
        self.assertEqual(color.display_ratio(4.5001), 4.5)
        self.assertEqual(color.display_ratio(4.478), 4.48)

    def test_suggestion_passes_and_keeps_the_hue(self):
        for fg, bg in (("#bbbbbb", "#ffffff"), ("#3b82f6", "#ffffff"), ("#444444", "#000000"), ("oklch(0.7 0.15 30)", "#fafafa"), ("#ffd700", "#fff")):
            f, b = color.parse_color(fg), color.parse_color(bg)
            better = color.suggest_foreground(f, b, 4.5)
            self.assertIsNotNone(better, fg)
            self.assertGreaterEqual(color.contrast_ratio(better, b), 4.5, fg)
            if color.color_to_oklch(f)[1] > 0.05:
                self.assertLess(abs(color.color_to_oklch(f)[2] - color.color_to_oklch(better)[2]), 6, fg)

    def test_suggestion_is_the_nearest_lightness(self):
        better = color.suggest_foreground(color.parse_color("#777"), WHITE, 4.5)
        self.assertEqual(color.to_hex(better), "#767676")

    def test_unreachable_target(self):
        self.assertIsNone(color.suggest_foreground(color.parse_color("#888"), color.parse_color("#777"), 7.0))


class ContrastCommandTests(unittest.TestCase):
    def test_failing_pair(self):
        code, out, _ = helpers.call_main(contrast.main, ["#777", "#fff"])
        self.assertEqual(code, 1)
        for needle in ("4.48:1", "AA fail", "#767676", "UI components and graphics  pass"):
            self.assertIn(needle, out)

    def test_passing_pair_json(self):
        code, out, _ = helpers.call_main(contrast.main, ["black", "white", "--json"])
        data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(data["ratio"], 21.0)
        self.assertIsNone(data["suggestion"])
        self.assertTrue(all(data["passes"].values()))

    def test_target_translucency_and_bad_input(self):
        self.assertEqual(helpers.call_main(contrast.main, ["#777", "#fff", "--target", "3"])[0], 0)
        _, out, _ = helpers.call_main(contrast.main, ["rgb(0 0 0 / 50%)", "#fff"])
        self.assertIn("composited", out)
        code, _, err = helpers.call_main(contrast.main, ["var(--ink)", "#fff"])
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)
        self.assertEqual(helpers.call_main(contrast.main, ["#000", "#fff", "--target", "99"])[0], 2)

    def test_wired_into_the_main_command_line(self):
        code, out, err = helpers.run_cli(["contrast", "oklch(0.55 0.2 290)", "white"])
        self.assertIn("contrast ratio", out, err)
        self.assertIn(code, (0, 1))


if __name__ == "__main__":
    unittest.main()
