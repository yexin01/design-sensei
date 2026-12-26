"""The static design evaluator behind ``design-sensei eval``."""

from __future__ import annotations

import re
from typing import Any, Callable, Dict, List

from . import a11y, colors, layout, motion, performance, provenance, slop, technical
from .context import Context
from .project import MAX_BYTES, MAX_FILES, Project, load_project
from .rules import CATEGORIES, RULES, SEVERITIES, Finding
from .technical import skipped_summary

CHECKS = (a11y.check, colors.check, motion.check, performance.check, layout.check, slop.check, provenance.check)

_IGNORE = re.compile(r"design-sensei-ignore[ \t:]+([A-Z][A-Z0-9]*-\d{3}(?:[ \t,]+[A-Z][A-Z0-9]*-\d{3})*)")


def _suppress(project: Project, findings: List[Finding]) -> List[Finding]:
    """Drop findings named by a ``design-sensei-ignore RULE-ID`` comment: on its own lines, and on the next one when
    the comment stands alone."""
    ignored = set()  # type: set
    for source in project.sources:
        if "design-sensei-ignore" not in source.text:
            continue
        lines = source.text.split("\n")
        for first, text in source.comments():
            m = _IGNORE.search(text)
            if m:
                last = first + text.count("\n")
                head, tail = lines[first - 1].lstrip(), lines[last - 1].rstrip()
                alone = head.startswith("//") or head.startswith(("/*", "<!--", "{/*")) and tail.endswith(("*/", "-->", "*/}"))
                ignored.update((source.rel, number, rule_id) for number in range(first, last + 1 + alone) for rule_id in re.split(r"[ \t,]+", m.group(1)))
    kept = [f for f in findings if (f.path, f.line, f.code) not in ignored]
    project.suppressed = len(findings) - len(kept)
    return kept


def _failure(run: Callable[[], object]) -> str:
    """Why ``run`` raised, or "". One odd file must not end the whole run."""
    try:
        run()
    except Exception as exc:
        return "%s: %s" % (type(exc).__name__, " ".join(str(exc).split())[:200])
    return ""


def _checked(project: Project, config: Dict[str, Any], catalog_sources: Dict[str, Dict[str, Any]]) -> Context:
    """Run every check, leaving out (and naming) whatever one of them cannot get through."""
    for source in list(project.sources):
        why = _failure(lambda s=source: (s.scan, s.sheets))
        if why:
            project.give_up(source.rel, why)
    broken = set()  # type: set  # checks that fail although no single file makes them
    while True:
        ctx = Context(project, config, catalog_sources)
        for check in (c for c in CHECKS + (technical.check,) if c not in broken):
            why = _failure(lambda c=check, x=ctx: c(x))
            if why:
                break
        else:
            return ctx
        culprits = [s for s in project.sources if _failure(lambda s=s, c=check: c(Context(project.only(s), config, catalog_sources)))]
        for source in culprits:
            project.give_up(source.rel, why)
        if not culprits:
            broken.add(check)
            project.give_up(check.__module__.rsplit(".", 1)[-1] + " checks", why)


def evaluate(project: Project, config: Dict[str, Any], catalog_sources: Dict[str, Dict[str, Any]]) -> List[Finding]:
    ctx = _checked(project, config, catalog_sources)
    if skipped_summary(project):
        ctx.add("TECH-006", ".", 1, skipped_summary(project))
    findings = _suppress(project, ctx.findings)
    return sorted(findings, key=lambda f: (CATEGORIES.index(f.category), f.path, f.line, f.code, f.message))


__all__ = ["CATEGORIES", "MAX_BYTES", "MAX_FILES", "RULES", "SEVERITIES", "Finding", "Project", "evaluate", "load_project"]
