"""Colour parsing and contrast maths against published reference values, and the `contrast` command."""

import json
import re
import unittest
from unittest import mock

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


class OutOfGamutTests(unittest.TestCase):
    """An OKLCH colour outside sRGB renders two ways: browsers clip each channel, CSS Color 4 reduces chroma."""

    # Read from screenshots of solid boxes in Chromium 159 (tests/design-evaluations/test_color_rendering.py re-measures).
    PAINTED = (("oklch(0.52 0.2 195)", "#00878c"), ("oklch(0.55 0.133 215)", "#0083a1"), ("oklch(0.7 0.4 150)", "#00d600"))

    def test_clipped_rendering_is_what_chromium_paints(self):
        for text, painted in self.PAINTED:
            mapped, clipped = color.renderings(color.parse_color(text))
            self.assertEqual(color.to_hex(clipped), painted, text)
            self.assertNotEqual(mapped, clipped, text)
            self.assertTrue(color.out_of_srgb(color.parse_color(text)), text)

    def test_ratio_is_the_worse_rendering(self):
        # gamut mapped this is about 5.3:1 (a false AA pass); the pixel Chromium paints is 4.34:1
        self.assertAlmostEqual(ratio("oklch(0.52 0.2 195)", "#fff"), 4.34, 2)
        self.assertAlmostEqual(ratio("#fff", "oklch(0.52 0.2 195)"), 4.34, 2)

    def test_either_rendering_can_be_the_worse_one(self):
        # clipped 4.97:1, gamut mapped 3.98:1
        self.assertAlmostEqual(ratio("oklch(0.61 0.3 270)", "#fff"), 3.98, 2)

    def test_in_gamut_colours_and_overshoots_below_one_8_bit_step_are_not_flagged(self):
        for text in ("#00697b", "oklch(0.5 0.08 200)", "oklch(0.48 0.085 215)", "oklch(1 0 0)", "hsl(200 100% 50%)"):
            parsed = color.parse_color(text)
            self.assertFalse(color.out_of_srgb(parsed), text)
            self.assertEqual(*color.renderings(parsed))

    def test_translucent_colours_keep_both_renderings(self):
        over = color.composite(color.parse_color("oklch(0.52 0.2 195 / 0.99)"), WHITE)
        self.assertTrue(color.out_of_srgb(over))
        self.assertLess(color.contrast_ratio(over, WHITE), 4.5)
        under = color.composite(color.parse_color("rgb(0 0 0 / 10%)"), color.parse_color("oklch(0.7 0.4 150)"))
        self.assertTrue(color.out_of_srgb(under))
        self.assertFalse(color.out_of_srgb(color.composite(color.parse_color("#000"), color.parse_color("oklch(0.7 0.4 150)"))))

    def test_suggestion_passes_under_both_renderings_of_the_background(self):
        fg, bg = color.parse_color("#777"), color.parse_color("oklch(0.9 0.3 150)")
        self.assertTrue(color.out_of_srgb(bg))
        better = color.suggest_foreground(fg, bg, 4.5)
        self.assertFalse(color.out_of_srgb(better))
        for background in color.renderings(bg):
            self.assertGreaterEqual(color.contrast_ratio(better, background), 4.5)


class ColourSystemsReferenceTests(unittest.TestCase):
    """The numbers references/color-systems.md states about its OKLCH ramp are recomputed here."""

    def setUp(self):
        self.text = (helpers.ROOT / "skills" / "design-sensei" / "references" / "color-systems.md").read_text(encoding="utf-8")
        rows = {m.group(1): [float(v) for v in m.group(2).split("|")] for m in re.finditer(r"^\| (Step|L|C ×) \|(.+)\|$", self.text, re.M)}
        self.anchor = float(re.search(r"the anchor chroma \(try ([0-9.]+)\)", self.text).group(1))
        self.ramp = {int(step): (light, self.anchor * factor) for step, light, factor in zip(rows["Step"], rows["L"], rows["C ×"])}
        self.assertEqual(len(self.ramp), 11)

    def step(self, number, hue):
        lightness, chroma = self.ramp[number]
        return color.oklch_to_color(lightness, chroma, hue)

    def test_the_recommended_ramp_is_inside_srgb_at_every_hue(self):
        self.assertEqual([(s, h) for s in self.ramp for h in range(360) if color.out_of_srgb(self.step(s, h))], [])

    def test_stated_ratios_on_white(self):
        stated = re.search(r"600 on white is ([0-9.]+) to ([0-9.]+):1 and 500 is ([0-9.]+) to ([0-9.]+):1", self.text)
        found = []
        for number in (600, 500):
            ratios = [color.contrast_ratio(self.step(number, hue), WHITE) for hue in range(360)]
            found += [round(min(ratios), 2), round(max(ratios), 2)]
        self.assertEqual([float(v) for v in stated.groups()], found)
        self.assertGreaterEqual(found[0], 4.5)  # 600 carries body text on white at any hue


class ContrastCommandTests(unittest.TestCase):
    def test_out_of_srgb_is_flagged_and_judged_by_the_worse_rendering(self):
        code, out, _ = helpers.call_main(contrast.main, ["oklch(0.52 0.2 195)", "#fff"])
        self.assertEqual(code, 1, out)
        for needle in ("#00878c", "4.34:1", "AA fail", "out of sRGB", "5.30:1", "suggested foreground"):
            self.assertIn(needle, out)
        code, out, _ = helpers.call_main(contrast.main, ["oklch(0.52 0.2 195)", "#fff", "--json"])
        data = json.loads(out)
        self.assertEqual((code, data["ratio"], data["meets_target"], data["out_of_srgb"]), (1, 4.34, False, True))
        self.assertEqual(data["foreground"]["hex"], "#00878c")
        self.assertTrue(data["foreground"]["out_of_srgb"])
        self.assertFalse(data["background"]["out_of_srgb"])
        self.assertEqual(data["foreground"]["renderings"], {"clipped": "#00878c", "gamut_mapped": "#007879"})
        self.assertEqual(data["ratios"], {"clipped": 4.34, "gamut_mapped": 5.3})

    def test_out_of_srgb_background_and_in_gamut_pair(self):
        code, out, _ = helpers.call_main(contrast.main, ["white", "oklch(0.52 0.2 195)", "--json"])
        self.assertEqual((code, json.loads(out)["ratio"]), (1, 4.34))
        _, out, _ = helpers.call_main(contrast.main, ["#000", "#fff", "--json"])
        self.assertFalse(json.loads(out)["out_of_srgb"])
        _, out, _ = helpers.call_main(contrast.main, ["#000", "#fff"])
        self.assertNotIn("out of sRGB", out)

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
        self.assertEqual(helpers.call_main(contrast.main, ["#000", "#fff", "--target", "21"])[0], 0)  # exactly the target is enough
        with mock.patch.object(contrast, "LEVELS", (("aa_normal", 21.0),)):
            self.assertEqual(contrast.analyse("#000", "#fff")["passes"], {"aa_normal": True})
        report = contrast.analyse("#000", "rgb(0 0 0 / 50%)")  # over white this is mid grey, not black
        self.assertEqual((report["ratio"], report["background"]["hex"]), (5.32, "#808080"))
        _, out, _ = helpers.call_main(contrast.main, ["rgb(0 0 0 / 50%)", "#fff"])
        self.assertIn("composited", out)
        code, _, err = helpers.call_main(contrast.main, ["var(--ink)", "#fff"])
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)
        self.assertEqual(helpers.call_main(contrast.main, ["#000", "#fff", "--target", "99"])[0], 2)

    def test_light_dark_pairs_are_judged_in_both_schemes(self):
        code, out, _ = helpers.call_main(contrast.main, ["light-dark(#000, #111)", "light-dark(#fff, #000)"])
        self.assertEqual(code, 1, out)
        self.assertIn("light scheme 21.00:1, dark scheme 1.11:1", out)
        self.assertIn("foreground #111111 on background #000000", out)
        code, out, _ = helpers.call_main(contrast.main, ["light-dark(#000, #fff)", "light-dark(#fff, #000)", "--json"])
        self.assertEqual((code, json.loads(out)["schemes"]), (0, {"light": 21.0, "dark": 21.0}))
        self.assertIsNone(json.loads(helpers.call_main(contrast.main, ["#000", "#fff", "--json"])[1])["schemes"])
        code, _, err = helpers.call_main(contrast.main, ["light-dark(#000, var(--x))", "#fff"])
        self.assertEqual(code, 2, err)

    def test_several_pairs_in_one_call(self):
        code, out, _ = helpers.call_main(contrast.main, ["#000", "#fff", "#777", "#fff", "rgb(0 0 0 / 50%)", "#fff"])
        self.assertEqual(code, 1)
        lines = out.splitlines()
        self.assertEqual([line.split()[:2] for line in lines[:3]], [["21.00:1", "pass"], ["4.48:1", "FAIL"], ["3.95:1", "FAIL"]])
        self.assertIn("#777 on #fff  (try #", lines[1])
        self.assertIn("composited", lines[3])
        self.assertEqual(lines[-1], "1 of 3 pairs reach 4.5:1")
        code, out, _ = helpers.call_main(contrast.main, ["#000", "#fff", "#777", "#fff", "--target", "3", "--json"])
        data = json.loads(out)
        self.assertEqual((code, data["meets_target"], [p["ratio"] for p in data["pairs"]]), (0, True, [21.0, 4.48]))
        for colours in (["#fff"], ["#fff", "#000", "#777"]):  # what a shell leaves of an unquoted #
            code, _, err = helpers.call_main(contrast.main, colours)
            self.assertEqual(code, 2)
            self.assertIn("in pairs", err)
        self.assertEqual(helpers.call_main(contrast.main, ["#000", "#fff", "nocolour", "#fff"])[0], 2)

    def test_wired_into_the_main_command_line(self):
        code, out, err = helpers.run_cli(["contrast", "oklch(0.55 0.2 290)", "white"])
        self.assertIn("contrast ratio", out, err)
        self.assertIn(code, (0, 1))


if __name__ == "__main__":
    unittest.main()
