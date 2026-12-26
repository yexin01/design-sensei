#!/usr/bin/env python3
"""Turn a short design brief into one actionable recommendation (offline, deterministic).

`recommend` reads the brief as intent (``dslib/brief.py``), ranks the design styles by their ``fit`` metadata and the
words they share with the brief, ranks implementation patterns by the surfaces the brief needs, applies the options, the
brief's own constraints and the project configuration, and returns: what it understood, a PRIMARY style (at most one
SUPPORTING) or an honest "no confident match", up to N patterns with licence, GPU, dependency and reduced-motion facts, a
LICENSE GATE line, a FALLBACK when the top pattern is heavy or needs disallowed packages, and the files to read next.

How ranking works (``--explain`` prints the signals for each result)
  * Constraints: an option wins over the brief, the brief over the configuration and package.json. "no X", "without X",
    "X is not allowed" rule X out; "less motion" lowers motion; naming a defect to avoid rules nothing out. A look, an
    effect or a library that is only talked about ("the last agency suggested parallax") is left out, and a note says so.
  * A style needs positive evidence: it is named, its ``fit`` domains, moods or audiences match, or a brief word is in
    its title or tags. An everyday word ("flat", "glass") names a style only next to "style", "look" and the like.
    ``fit.avoid_for`` removes a style unless the brief asks for it by name: then it stays, with a warning. What the brief
    rules out stays out, named or not. 3D-first styles need a 3D or immersive brief.
  * A pattern needs a surface the brief names, a word of its own in the brief, or a surface typical for the domain.
    "A landing page" alone gets a question instead. What only the domain suggests must work on any page as long as no
    framework is known. A review or redesign brief leads with the process guides.
    Platform beats package, light beats GPU heavy, free-to-copy beats restricted terms, and variety beats repetition.
  * Calm, accessibility, healthcare, government, children, older-adult and low-motion briefs leave out intense motion,
    high GPU load and cursor effects.
  * Project dials count only when a configuration file gives a value other than the shipped default. A style loses a
    point per step the setting moves away from its range, measured from the default, and never more than a domain or
    mood match is worth. Patterns are demoted or dropped.
  * Email, print, Flutter and native apps are out of scope: no web patterns are listed for them.

Examples
  design-sensei recommend "liquid glass hero for a fintech"
  design-sensei recommend "law firm website, trustworthy and conservative" --explain
  design-sensei recommend "dark developer tool landing" --no-webgl --allowed-deps gsap,lenis --json

Defaults come from .design-sensei.yaml (see `design-sensei config show`): the three dials,
preferred_frameworks (soft preference), webgl_enabled and performance_budget.max_webgl_canvases
(no WebGL), reduced_motion static_first (only patterns with a reduced-motion alternative) and
allowed_dependencies.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Optional, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dslib import EXIT_OK, EXIT_USAGE
from dslib import compact
from dslib.cli import add_global_options, csv_list, fail, print_json, printable, run_with_layout
from dslib.paths import Layout
from dslib.recommendation import Options, recommend, render_text


def cmd_recommend(layout: Layout, args: argparse.Namespace) -> int:
    brief = " ".join(args.brief).strip()
    if not brief:
        return fail("give a short brief in quotes, for example: design-sensei recommend \"liquid glass hero for a fintech\"", EXIT_USAGE)
    if args.limit < 1:
        return fail("--limit must be at least 1", EXIT_USAGE)
    opts = Options(frameworks=args.framework, max_gpu=args.max_gpu, reduced_motion_safe=True if args.reduced_motion_safe else None,
                   no_webgl=True if args.no_webgl else None, allowed_deps=args.allowed_deps, limit=args.limit,
                   project=Path(args.project).resolve() if args.project else None, avoid=args.avoid)
    rec = recommend(layout, brief, opts)
    if args.json:
        print_json(rec)
    else:
        detail = compact.resolve_detail(args.detail, layout, opts.project)
        sys.stdout.write(printable(render_text(rec, detail, layout.root, layout.home, args.explain)))
    return EXIT_OK


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("brief", nargs="*", metavar="BRIEF", help="mood / goal words, quoted (for example \"liquid glass hero for a fintech\")")
    parser.add_argument("--avoid", type=csv_list, default=[], metavar="LIST",
                        help="what must not come back: styles, effects or libraries, for example glassmorphism,parallax,gsap (surer than a \"no\" in the brief)")
    parser.add_argument("--framework", type=csv_list, default=[], metavar="LIST",
                        help="project framework(s), for example react, nextjs, vue; framework-agnostic patterns (css, gsap, three ...) always qualify")
    parser.add_argument("--max-gpu", choices=["none", "low", "medium", "high"], help="exclude patterns above this GPU intensity (unknown counts as medium)")
    parser.add_argument("--reduced-motion-safe", action="store_true", help="only patterns without motion or with a reduced-motion alternative")
    parser.add_argument("--no-webgl", action="store_true", help="exclude WebGL/3D patterns (CSS and SVG routes stay available)")
    parser.add_argument("--allowed-deps", type=csv_list, default=None, metavar="LIST",
                        help="comma-separated packages you may add, or one of none|existing|minimal|any")
    parser.add_argument("--limit", type=int, default=3, metavar="N", help="implementation patterns to return (default 3)")
    parser.add_argument("--project", metavar="DIR", help="project directory for .design-sensei.yaml and package.json (default: current directory)")
    parser.add_argument("--explain", action="store_true", help="show why each style and pattern was chosen (--json always has `why`)")
    compact.add_detail_option(parser)
    parser.add_argument("--json", action="store_true")
    add_global_options(parser)
    parser.set_defaults(func=lambda a: run_with_layout(a, cmd_recommend))


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="recommend.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_arguments(parser)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
