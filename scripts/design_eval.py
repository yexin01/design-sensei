#!/usr/bin/env python3
"""Static design evaluation of a project or file (heuristic, read-only).

``design-sensei eval <path>`` scans HTML, CSS/SCSS/Less, JS/TS, JSX/TSX, Vue, Svelte and
Astro files (at most 5,000 files of at most 600 kB, 20,000 elements and 20,000 style blocks
each; anything left out is reported by name). In a directory, tests, stories, fixtures,
mocks, generated and minified files and ``--exclude``/``eval_exclude`` matches are not
read and are counted, and folders of build output and third-party code are not entered
(dist, build, out, coverage and vendor are named in the report); a file or folder named on
the command line is always read. It lists findings for accessibility (including computed text contrast), motion,
performance, responsive behaviour, typography, art direction, source provenance,
technical hygiene and advisory "AI-slop" style tells. Every finding has a rule id, a
severity, file and line, and a fix hint; ``--rules`` lists all rules and marks the opt-in
ones, which are reported only when ``--select`` names them (``--select all``: every rule).

From the effective configuration it uses ``reduced_motion`` (static_first makes MOT-001
an error), ``motion_intensity`` (3 or lower adds stricter motion findings),
``webgl_enabled`` (false makes any WebGL or 3D library use an error),
``allowed_dependencies`` and ``performance_budget.max_webgl_canvases``. The other budget
keys (initial_js_kb, lcp_ms, cls) cannot be proven from source and are listed as "not
statically checkable". The other dials are not read.

Silence one finding with a comment on the same or the previous line:
``design-sensei-ignore A11Y-001`` (in any comment syntax).

Exit codes: 0 nothing at the failing level, 1 errors (with ``--strict`` or
``--fail-on warning`` also warnings), 2 usage error or nothing could be scanned,
3 nothing at the failing level, but the scan is incomplete: files were left out because of
their number, their size or an error (the report names them; what is left out on purpose,
as above, does not count). Advisory findings never fail a run.

This is a *linter*, not a judge: it can show that something obviously required is
missing, never that a design is good. It cannot see rendered output, layout quality or
taste, and it computes contrast only for colours it can resolve from the source. Always
follow it with real browser inspection (see
skills/design-sensei/references/design-qa.md).
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import Optional, Sequence, Set

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dslib import EXIT_FAILURE, EXIT_OK, EXIT_PARTIAL, EXIT_USAGE, __version__
from dslib import catalog
from dslib.cli import add_global_options, csv_list, fail, print_json, printable, run_with_layout
from dslib.config import effective_config
from dslib.evaluation import CATEGORIES, MAX_BYTES, MAX_FILES, RULES, Finding, evaluate, load_project
from dslib.evaluation import report
from dslib.evaluation.project import EXTS, is_supported
from dslib.evaluation.report import summarize
from dslib.evaluation.rules import OPT_IN
from dslib.paths import Layout, expand, find_project_config, repository_root

__all__ = ["CATEGORIES", "MAX_BYTES", "MAX_FILES", "RULES", "Finding", "evaluate", "load_project", "summarize", "add_arguments", "main"]


def _rule_ids(value: str) -> Set[str]:
    """Expand a comma list of rule ids and prefixes (SLOP, A11Y-01...); raise ValueError for unknown or no ids."""
    out = set()  # type: Set[str]
    for item in csv_list(value) or [value]:
        wanted = item.upper()
        matched = {rid for rid in RULES if wanted in (rid, "ALL") or rid.startswith(wanted + "-") or "-" in wanted and rid.startswith(wanted)}
        if not matched:
            raise ValueError("unknown rule id or prefix: %r (see design-sensei eval --rules)" % item)
        out |= matched
    return out


def _print_rules(as_json: bool) -> int:
    rules = report.as_rules()
    if as_json:
        print_json({"rules": rules})
        return EXIT_OK
    category = None
    for rule in rules:
        if rule["category"] != category:
            category = rule["category"]
            print("\n== %s ==" % category)
        print("  %-9s %-8s %s%s" % (rule["id"], rule["severity"], rule["description"], " (opt-in: named with --select)" if rule["opt_in"] else ""))
    return EXIT_OK


def cmd_eval(layout: Layout, args: argparse.Namespace) -> int:
    if args.json and args.format not in (None, "json"):
        return fail("--json and --format %s cannot both be used" % args.format, EXIT_USAGE)
    output = "json" if args.json else args.format or "text"
    if args.rules:
        return _print_rules(output == "json")
    if args.path is None:
        return fail("PATH is required (or use --rules)", EXIT_USAGE)
    try:
        selected = set(RULES) - OPT_IN if args.select is None else _rule_ids(args.select)
        selected -= set() if args.ignore is None else _rule_ids(args.ignore)
    except ValueError as exc:
        return fail(str(exc), EXIT_USAGE)
    target = expand(args.path)
    if not target.exists():
        return fail("path does not exist: %s" % target, EXIT_USAGE)
    if target.is_file():
        if not is_supported(target):
            return fail("unsupported file type: %s (supported: %s)" % (target, " ".join(sorted(EXTS))), EXIT_USAGE)
        if target.stat().st_size > MAX_BYTES:
            return fail("%s is larger than %d kB and is not scanned" % (target, MAX_BYTES // 1000), EXIT_USAGE)
    elif not target.is_dir():
        return fail("not a regular file or directory: %s" % target, EXIT_USAGE)
    base = (target if target.is_dir() else target.parent).resolve()
    config, _, problems = effective_config(layout, base)
    if problems:
        return fail("invalid Design Sensei configuration: %s" % problems[0])
    settings = find_project_config(base)
    project = load_project(target.resolve(), list(config.get("eval_exclude") or ()) + (args.exclude or []),
                           settings.parent if settings else repository_root(base))
    if not project.files and not project.skipped_files:
        return fail("no HTML/CSS/JS/TS/JSX/TSX/Vue/Svelte/Astro files found under %s%s"
                    % (target, " (%d excluded)" % project.skipped["excluded"] if project.skipped["excluded"] else ""), EXIT_USAGE)
    sources = catalog.by_id(catalog.load_sources(layout))
    findings = [f for f in evaluate(project, config, sources) if f.code in selected]  # type: ignore[arg-type]
    if output == "json":
        print_json(report.as_json(str(target), project, findings, config))
    elif output == "sarif":
        print_json(report.as_sarif(project, findings, __version__))
    elif output == "github":
        if findings:
            print(printable(report.as_github(project, findings)))
    else:
        print(printable(report.as_text(str(target), project, findings, config, args.verbose)))
    if not project.files and not project.skipped["failed"]:  # everything was skipped (the report says why): that is not a pass
        return EXIT_USAGE
    fail_on = args.fail_on or ("warning" if args.strict else "error")
    levels = {"error": ("error",), "warning": ("error", "warning"), "never": ()}[fail_on]
    if any(f.level in levels and f.code != "TECH-006" for f in findings):  # that one is the incomplete scan itself
        return EXIT_FAILURE
    return EXIT_PARTIAL if project.partial else EXIT_OK


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("path", metavar="PATH", nargs="?", help="project directory or single file to evaluate")
    parser.add_argument("--strict", action="store_true", help="exit 1 on warnings as well as errors (same as --fail-on warning)")
    parser.add_argument("--fail-on", choices=("error", "warning", "never"), help="lowest severity that makes the exit code 1 (default: error)")
    parser.add_argument("--verbose", action="store_true", help="also print informational findings and every repeat")
    parser.add_argument("--json", action="store_true", help="same as --format json")
    parser.add_argument("--format", choices=("text", "json", "sarif", "github"), help="output format (default: text; github: workflow annotations)")
    parser.add_argument("--exclude", action="append", metavar="GLOB", help="also leave out matching files (repeatable; config key eval_exclude)")
    parser.add_argument("--select", metavar="RULE,...",
                        help="report only these rule ids or prefixes (for example A11Y,MOT-001); 'all' includes the opt-in rules")
    parser.add_argument("--ignore", metavar="RULE,...", help="leave out these rule ids or prefixes")
    parser.add_argument("--rules", action="store_true", help="list every rule with its severity and description")
    add_global_options(parser)
    parser.set_defaults(func=lambda a: run_with_layout(a, cmd_eval))


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="design_eval.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_arguments(parser)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
