#!/usr/bin/env python3
"""WCAG contrast of two CSS colours, with a passing alternative when it fails.

``design-sensei contrast <foreground> <background>`` accepts hex, rgb(), hsl(), oklch(),
oklab() and named colours. It prints the WCAG 2.x contrast ratio, AA/AAA results for
normal text, large text (at least 24px, or 18.66px bold) and UI components, and, when the
target is missed, the nearest foreground lightness in OKLCH (same hue and chroma) that
reaches it. A translucent foreground is composited over the background first.

Exit codes: 0 the target ratio is met, 1 it is not, 2 a colour could not be read.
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


def _describe(raw: str, value: "color.Color") -> Dict[str, Any]:
    lightness, chroma, hue = color.color_to_oklch(value)
    return {"input": raw, "hex": color.to_hex(value), "oklch": "oklch(%.4f %.4f %.2f)" % (lightness, chroma, hue)}


def analyse(foreground: str, background: str, target: float = 4.5) -> Dict[str, Any]:
    """Report for one colour pair. Raises ValueError when a colour cannot be read."""
    fg, bg = color.parse_color(foreground), color.parse_color(background)
    for raw, value in ((foreground, fg), (background, bg)):
        if value is None:
            raise ValueError("cannot read colour %r (var(), currentColor and color-mix() cannot be resolved here)" % raw)
    assert fg is not None and bg is not None
    notes = []  # type: List[str]
    if bg.a < 1:
        bg = color.composite(bg, color.Color(1.0, 1.0, 1.0))
        notes.append("background is translucent: composited over white")
    shown_fg = fg
    if fg.a < 1:
        fg = color.composite(fg, bg)
        notes.append("foreground is translucent: composited over the background as %s" % color.to_hex(fg))
    ratio = color.contrast_ratio(fg, bg)
    suggestion = None  # type: Optional[Dict[str, Any]]
    if ratio < target:
        better = color.suggest_foreground(fg, bg, target)
        if better is None:
            notes.append("no foreground lightness reaches %g:1 on this background; change the background" % target)
        else:
            suggestion = _describe("", better)
            del suggestion["input"]
            suggestion["ratio"] = color.display_ratio(color.contrast_ratio(better, bg))
    return {"foreground": _describe(foreground, shown_fg), "background": _describe(background, bg), "ratio": color.display_ratio(ratio),
            "target": target, "meets_target": ratio >= target, "passes": {name: ratio >= need for name, need in LEVELS},
            "suggestion": suggestion, "notes": notes}


def render(report: Dict[str, Any]) -> str:
    passes = report["passes"]

    def word(key: str) -> str:
        return "pass" if passes[key] else "fail"

    lines = [
        "foreground %s on background %s" % (report["foreground"]["hex"], report["background"]["hex"]),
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


def cmd_contrast(args: argparse.Namespace) -> int:
    if not 1.0 <= args.target <= 21.0:
        return fail("--target must be between 1 and 21", EXIT_USAGE)
    try:
        report = analyse(args.foreground, args.background, args.target)
    except ValueError as exc:
        return fail(str(exc), EXIT_USAGE)
    if args.json:
        print_json(report)
    else:
        print(render(report))
    return EXIT_OK if report["meets_target"] else EXIT_FAILURE


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("foreground", metavar="FOREGROUND", help="text or icon colour, for example '#777' or 'oklch(0.55 0.2 290)'")
    parser.add_argument("background", metavar="BACKGROUND", help="colour behind it")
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
