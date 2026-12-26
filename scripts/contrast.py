#!/usr/bin/env python3
"""WCAG contrast of CSS colour pairs, with a passing alternative when one fails.

``design-sensei contrast <foreground> <background>`` accepts hex, rgb(), hsl(), oklch(),
oklab() and named colours. It prints the WCAG 2.x contrast ratio, AA/AAA results for
normal text, large text (at least 24px, or 18.66px bold) and UI components, and, when the
target is missed, the nearest foreground lightness in OKLCH (same hue and chroma) that
reaches it. A translucent foreground is composited over the background first.

More pairs may follow (``contrast '#111' '#fff' '#555' '#eee'``): one line each, all held to
the same target. With ``--json`` they come as a list under "pairs".

``light-dark()`` colours are judged in both colour schemes and the worse one is reported.

A colour outside sRGB is flagged "out of sRGB". Browsers may clip it (Chromium does) or
gamut map it, so both renderings are measured and the lower ratio is the verdict.

Exit codes: 0 every pair meets the target ratio, 1 one does not, 2 a colour could not be read.
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import Any, Dict, List, Optional, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dslib import EXIT_FAILURE, EXIT_OK, EXIT_USAGE, color
from dslib.cli import add_global_options, fail, print_json

LEVELS = (("aa_normal", 4.5), ("aa_large", 3.0), ("aaa_normal", 7.0), ("aaa_large", 4.5), ("ui_components", 3.0))


def _describe(raw: str, value: "color.Color", worse: int = 0) -> Dict[str, Any]:
    """``worse`` picks the rendering (0 gamut mapped, 1 clipped) that an out-of-sRGB colour is reported as."""
    outside = color.out_of_srgb(value)
    shown = color.renderings(value)[worse] if outside else value
    lightness, chroma, hue = color.color_to_oklch(shown)
    out = {"input": raw, "hex": color.to_hex(shown), "oklch": "oklch(%.4f %.4f %.2f)" % (lightness, chroma, hue), "out_of_srgb": outside}
    if outside:
        mapped, clipped = color.renderings(value)
        out["renderings"] = {"clipped": color.to_hex(clipped), "gamut_mapped": color.to_hex(mapped)}
    return out


def analyse(foreground: str, background: str, target: float = 4.5) -> Dict[str, Any]:
    """Report for one colour pair. Raises ValueError when a colour cannot be read."""
    fg, bg = color.parse_color(foreground), color.parse_color(background)
    for raw, value in ((foreground, fg), (background, bg)):
        if value is None:
            raise ValueError("cannot read colour %r (var(), currentColor and color-mix() cannot be resolved here)" % raw)
    assert fg is not None and bg is not None
    notes: List[str] = []
    schemes = None  # type: Optional[Dict[str, float]]
    if fg.dark is not None or bg.dark is not None:
        pairs = {"light": (fg._replace(dark=None), bg._replace(dark=None)), "dark": (fg.dark or fg, bg.dark or bg)}
        canvas = {"light": color.Color(1.0, 1.0, 1.0), "dark": color.Color(0.0, 0.0, 0.0)}
        ratios_by_scheme = {}
        for name, (one, two) in pairs.items():
            two = color.composite(two, canvas[name]) if two.a < 1 else two
            ratios_by_scheme[name] = color.contrast_ratio(color.composite(one, two) if one.a < 1 else one, two)
        schemes = {name: color.display_ratio(value) for name, value in ratios_by_scheme.items()}
        fg, bg = pairs[min(ratios_by_scheme, key=ratios_by_scheme.__getitem__)]
        notes.append("light-dark(): light scheme %.2f:1, dark scheme %.2f:1; the verdict uses the lower ratio" % (schemes["light"], schemes["dark"]))
    if bg.a < 1:
        bg = color.composite(bg, color.Color(1.0, 1.0, 1.0))
        notes.append("background is translucent: composited over white")
    shown_fg = fg
    translucent = fg.a < 1
    if translucent:
        fg = color.composite(fg, bg)
    mapped_ratio, clipped_ratio = color.rendering_ratios(fg, bg)
    ratio = min(mapped_ratio, clipped_ratio)
    worse = 1 if clipped_ratio < mapped_ratio else 0
    if translucent:
        notes.append("foreground is translucent: composited over the background as %s" % color.to_hex(color.renderings(fg)[worse]))
    ratios = None  # type: Optional[Dict[str, float]]
    if color.out_of_srgb(fg) or color.out_of_srgb(bg):
        ratios = {"clipped": color.display_ratio(clipped_ratio), "gamut_mapped": color.display_ratio(mapped_ratio)}
        notes.append("out of sRGB: clipped channels (Chromium) give %.2f:1, gamut mapping gives %.2f:1; the verdict uses the lower ratio"
                     % (ratios["clipped"], ratios["gamut_mapped"]))
    suggestion = None  # type: Optional[Dict[str, Any]]
    if ratio < target:
        better = color.suggest_foreground(fg, bg, target)
        if better is None:
            hint = ", or give it an in-sRGB value" if color.out_of_srgb(bg) else ""
            notes.append("no foreground lightness reaches %g:1 on this background; change the background%s" % (target, hint))
        else:
            suggestion = _describe("", better)
            del suggestion["input"]
            suggestion["ratio"] = color.display_ratio(color.contrast_ratio(better, bg))
    return {"schemes": schemes, "foreground": _describe(foreground, shown_fg, worse), "background": _describe(background, bg, worse),
            "ratio": color.display_ratio(ratio), "ratios": ratios, "out_of_srgb": ratios is not None,
            "target": target, "meets_target": ratio >= target, "passes": {name: ratio >= need for name, need in LEVELS},
            "suggestion": suggestion, "notes": notes}


def render(report: Dict[str, Any]) -> str:
    passes = report["passes"]

    def word(key: str) -> str:
        return "pass" if passes[key] else "fail"

    def named(side: str) -> str:
        return report[side]["hex"] + (" (out of sRGB)" if report[side]["out_of_srgb"] else "")

    lines = [
        "foreground %s on background %s" % (named("foreground"), named("background")),
        "contrast ratio %.2f:1" % report["ratio"],
        "  normal text                 AA %s (4.5)   AAA %s (7)" % (word("aa_normal"), word("aaa_normal")),
        "  large text                  AA %s (3)     AAA %s (4.5)" % (word("aa_large"), word("aaa_large")),
        "  UI components and graphics  %s (3)" % word("ui_components"),
    ]
    if report["suggestion"]:
        s = report["suggestion"]
        lines.append("suggested foreground for %g:1: %s  %s  (ratio %.2f:1)" % (report["target"], s["hex"], s["oklch"], s["ratio"]))
    lines.extend("note: " + n for n in report["notes"])
    return "\n".join(lines)


def render_pairs(reports: Sequence[Dict[str, Any]], target: float) -> str:
    """One line per pair, as they were given."""
    lines = []
    for report in reports:
        line = "%6.2f:1  %s  %s on %s" % (report["ratio"], "pass" if report["meets_target"] else "FAIL",
                                          report["foreground"]["input"], report["background"]["input"])
        if report["suggestion"]:
            line += "  (try %s, %.2f:1)" % (report["suggestion"]["hex"], report["suggestion"]["ratio"])
        lines.append(line)
        lines.extend("          note: " + n for n in report["notes"])
    lines.append("%d of %d pairs reach %g:1" % (sum(r["meets_target"] for r in reports), len(reports), target))
    return "\n".join(lines)


def cmd_contrast(args: argparse.Namespace) -> int:
    if not 1.0 <= args.target <= 21.0:
        return fail("--target must be between 1 and 21", EXIT_USAGE)
    if len(args.colours) % 2:
        return fail("colours come in pairs, foreground then background, each one quoted (a shell drops what follows an unquoted #)", EXIT_USAGE)
    try:
        reports = [analyse(fg, bg, args.target) for fg, bg in zip(args.colours[::2], args.colours[1::2])]
    except ValueError as exc:
        return fail(str(exc), EXIT_USAGE)
    met = all(r["meets_target"] for r in reports)
    if args.json:
        print_json(reports[0] if len(reports) == 1 else {"target": args.target, "meets_target": met, "pairs": reports})
    else:
        print(render(reports[0]) if len(reports) == 1 else render_pairs(reports, args.target))
    return EXIT_OK if met else EXIT_FAILURE


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("colours", nargs="+", metavar="FOREGROUND BACKGROUND",
                        help="text or icon colour, then the colour behind it, for example '#777' 'oklch(0.98 0.01 90)'; more pairs may follow")
    parser.add_argument("--target", type=float, default=4.5, metavar="RATIO", help="ratio to meet (default 4.5; use 3 for large text and UI components, 7 for AAA)")
    parser.add_argument("--json", action="store_true")
    add_global_options(parser)
    parser.set_defaults(func=cmd_contrast)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="contrast.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_arguments(parser)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
