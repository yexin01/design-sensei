"""The static design evaluator behind ``design-sensei eval``."""

from __future__ import annotations

import re
from typing import Any, Dict, List

from . import a11y, colors, layout, motion, performance, provenance, slop, technical
from .context import Context
from .project import MAX_BYTES, MAX_FILES, Project, load_project
from .rules import CATEGORIES, RULES, SEVERITIES, Finding

_IGNORE = re.compile(r"design-sensei-ignore[ \t:]+([A-Z][A-Z0-9]*-\d{3}(?:[ \t,]+[A-Z][A-Z0-9]*-\d{3})*)")


def _suppress(project: Project, findings: List[Finding]) -> List[Finding]:
    """Drop findings named by a ``design-sensei-ignore RULE-ID`` comment on the same or the previous line."""
    ignored = set()  # type: set
    for source in project.sources:
        if "design-sensei-ignore" not in source.text:
            continue
        for number, line in enumerate(source.text.split("\n"), 1):
            m = _IGNORE.search(line)
            if m:
                for rule_id in re.split(r"[ \t,]+", m.group(1)):
                    ignored.add((source.rel, number, rule_id))
                    ignored.add((source.rel, number + 1, rule_id))
    kept = [f for f in findings if (f.path, f.line, f.code) not in ignored]
    project.suppressed = len(findings) - len(kept)
    return kept


def evaluate(project: Project, config: Dict[str, Any], catalog_sources: Dict[str, Dict[str, Any]]) -> List[Finding]:
    ctx = Context(project, config, catalog_sources)
    for check in (a11y, colors, motion, performance, layout, slop, provenance, technical):
        check.check(ctx)
    findings = _suppress(project, ctx.findings)
    return sorted(findings, key=lambda f: (CATEGORIES.index(f.category), f.path, f.line, f.code, f.message))


__all__ = ["CATEGORIES", "MAX_BYTES", "MAX_FILES", "RULES", "SEVERITIES", "Finding", "Project", "evaluate", "load_project"]
