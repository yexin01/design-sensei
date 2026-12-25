"""Summaries, scores and output formats."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Sequence
from urllib.parse import quote

from .project import Project
from .rules import ADVISORY, CATEGORIES, ERROR, INFO, RULES, SEVERITIES, WARNING, Finding
from .technical import skipped_summary

# score = 100 - sum over rules of min(cap, weight * number of findings of that rule), never below 0
SCORE_WEIGHTS = {ERROR: (15, 45), WARNING: (6, 24), INFO: (2, 6), ADVISORY: (4, 8)}
MAX_PER_RULE_AND_FILE = 8  # text output only; JSON, SARIF and annotations list everything
_LABEL = {ERROR: "ERROR", WARNING: "WARNING", INFO: "INFO", ADVISORY: "ADVICE"}
FOOTER = ("Static heuristics only: they cannot judge rendered layout, taste, or text over images and gradients. "
          "Inspect the running page in a browser before declaring the work done.")


def summarize(findings: Sequence[Finding]) -> Dict[str, Dict[str, int]]:
    out = {c: {s: 0 for s in SEVERITIES} for c in CATEGORIES}
    for f in findings:
        out[f.category][f.level] += 1
    return out


def scores(findings: Sequence[Finding]) -> Dict[str, int]:
    """Heuristic 0-100 per category from the number and severity of findings. It cannot judge taste."""
    per_rule = {}  # type: Dict[tuple, int]
    for f in findings:
        per_rule[(f.category, f.code, f.level)] = per_rule.get((f.category, f.code, f.level), 0) + 1
    out = {c: 100 for c in CATEGORIES}
    for (category, _, level), count in per_rule.items():
        weight, cap = SCORE_WEIGHTS[level]
        out[category] -= min(cap, weight * count)
    return {c: max(0, v) for c, v in out.items()}


def not_statically_checkable(config: Dict[str, Any]) -> List[str]:
    """Configured limits that source text cannot prove either way."""
    budget = config.get("performance_budget") or {}
    out = sorted("performance_budget.%s" % key for key in budget if key != "max_webgl_canvases")
    if config.get("allowed_dependencies") == "existing":
        out.append("allowed_dependencies: existing")
    return out


def as_json(target: str, project: Project, findings: Sequence[Finding], config: Dict[str, Any]) -> Dict[str, Any]:
    return {"schema_version": 2, "target": target, "scanned_files": len(project.files), "skipped": project.skipped,
            "skipped_files": project.skipped_files, "suppressed": project.suppressed,
            "unverified": {"contrast": project.unverified_contrast},
            "summary": summarize(findings), "scores": scores(findings), "not_statically_checkable": not_statically_checkable(config),
            "findings": [f.as_dict() for f in findings]}


def as_text(target: str, project: Project, findings: Sequence[Finding], config: Dict[str, Any], verbose: bool) -> str:
    lines = ["scanned %d file(s) in %s" % (len(project.files), target)]
    if skipped_summary(project):
        lines.append("INCOMPLETE: " + skipped_summary(project))
    if project.skipped["excluded"]:
        lines.append("not read: %d test, story, fixture, mock, generated, minified or excluded file(s); name a file to read it" % project.skipped["excluded"])
    summary = summarize(findings)
    hidden = 0
    current = None
    shown = {}  # type: Dict[tuple, int]
    totals = {}  # type: Dict[tuple, int]
    for f in findings:
        totals[(f.code, f.path)] = totals.get((f.code, f.path), 0) + 1
    for f in findings:
        if f.level == INFO and not verbose:
            hidden += 1
            continue
        key = (f.code, f.path)
        shown[key] = shown.get(key, 0) + 1
        if shown[key] > MAX_PER_RULE_AND_FILE and not verbose:
            if shown[key] == MAX_PER_RULE_AND_FILE + 1:
                lines.append("          ... %d more %s in %s (--verbose or --json lists all)" % (totals[key] - MAX_PER_RULE_AND_FILE, f.code, f.path))
            continue
        if f.category != current:
            current = f.category
            lines.append("\n== %s ==%s" % (current, "  (heuristic style tells; advisory, never fails a run)" if current == "ai-slop" else ""))
        lines.append("  %-7s %s:%d  [%s] %s" % (_LABEL[f.level], f.path, f.line, f.code, f.message))
        if f.hint:
            lines.append("          fix: %s" % f.hint)
    if hidden:
        lines.append("\n%d info finding(s) hidden; --verbose shows them" % hidden)
    lines.append("\nscores 0-100 (heuristic; cannot judge taste): " + ", ".join("%s %d" % (c, v) for c, v in scores(findings).items()))
    lines.append("summary (errors/warnings/info/advisory): " + "; ".join(
        "%s %d/%d/%d/%d" % (c, v[ERROR], v[WARNING], v[INFO], v[ADVISORY]) for c, v in summary.items()))
    if project.unverified_contrast:
        lines.append("contrast not verified for %d text element(s): a colour or background cannot be resolved from source; "
                     "check them in a browser" % project.unverified_contrast)
    unchecked = not_statically_checkable(config)
    if unchecked:
        lines.append("not statically checkable (measure in a browser): " + ", ".join(unchecked))
    if project.suppressed:
        lines.append("suppressed by design-sensei-ignore comments: %d" % project.suppressed)
    lines.append(FOOTER)
    return "\n".join(lines)


def _relative(project: Project, path: str) -> str:
    """Paths in annotations are relative to the working directory (the repository in CI)."""
    full = project.base if path == "." else project.base / path
    try:
        rel = os.path.relpath(str(full), str(Path.cwd().resolve()))
    except ValueError:  # another drive on Windows
        return path
    return path if rel.startswith("..") else rel.replace(os.sep, "/")


def _escape(text: str, prop: bool = False) -> str:
    text = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return text.replace(":", "%3A").replace(",", "%2C") if prop else text


def as_github(project: Project, findings: Sequence[Finding]) -> str:
    """GitHub Actions workflow commands."""
    kinds = {ERROR: "error", WARNING: "warning", INFO: "notice", ADVISORY: "notice"}
    return "\n".join("::%s file=%s,line=%d,title=%s::%s" % (kinds[f.level], _escape(_relative(project, f.path), True), f.line, f.code,
                                                            _escape("%s (fix: %s)" % (f.message, f.hint) if f.hint else f.message)) for f in findings)


def as_sarif(project: Project, findings: Sequence[Finding], version: str) -> Dict[str, Any]:
    levels = {ERROR: "error", WARNING: "warning", INFO: "note", ADVISORY: "note"}
    used = sorted({f.code for f in findings})
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json", "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {"name": "design-sensei eval", "version": version, "rules": [
                {"id": rid, "shortDescription": {"text": RULES[rid].description}, "help": {"text": RULES[rid].hint},
                 "properties": {"category": RULES[rid].category}} for rid in used]}},
            "results": [{"ruleId": f.code, "ruleIndex": used.index(f.code), "level": levels[f.level], "message": {"text": f.message},
                         "locations": [{"physicalLocation": {"artifactLocation": {"uri": quote(_relative(project, f.path))}, "region": {"startLine": f.line}}}]}
                        for f in findings],
        }],
    }


def as_rules() -> List[Dict[str, str]]:
    return [{"id": r.id, "severity": r.severity, "category": r.category, "description": r.description, "hint": r.hint}
            for r in sorted(RULES.values(), key=lambda r: (CATEGORIES.index(r.category), r.id))]
