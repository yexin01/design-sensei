"""Technical hygiene (TECH-*)."""

from __future__ import annotations

import re

from .. import cssscan
from .common import LINK_COMPONENTS, is_dom, visible_text_nodes
from .context import Context
from .project import MAX_BLOCKS, MAX_BYTES, MAX_ELEMENTS, MAX_FILES

_TO_TOP = re.compile(r"\b(?:back|return|scroll|go|jump|to)\b.{0,80}\btop\b|^\W*top\W*$|\u2191", re.IGNORECASE)  # "#" is the address of the page's top
_LINK_KEY = re.compile(r"(?:[{,\n]|\*/)[ \t]*[\"']?(?:href|to|url|link)[\"']?\s*:\s*$")  # in a list of links that markup is built from
_PART_OF_MORE = re.compile(r"\s*[+|]")  # "#" + id, or a type: "#" | string
_TOGGLE = re.compile(r"^data-(?:bs-)?(?:toggle|dismiss|slide)$")  # Bootstrap makes a button of such a link
_LOREM = re.compile(r"lorem\s+ipsum", re.IGNORECASE)


def _leads_nowhere(text: str, at: int) -> bool:
    """Is the "#" at this offset all that a link in a list has for an address?"""
    return bool(_LINK_KEY.search(text[max(0, at - 80):at])) and not _PART_OF_MORE.match(text[at + 3:at + 80])


NAMED_SKIPS = 5


def _names(ctx_project, reason: str) -> str:
    paths = [item["path"] for item in ctx_project.skipped_files if item["reason"] == reason]
    more = ", and %d more" % (len(paths) - NAMED_SKIPS) if len(paths) > NAMED_SKIPS else ""
    return ": " + ", ".join(paths[:NAMED_SKIPS]) + more


def skipped_summary(ctx_project) -> str:
    skipped = ctx_project.skipped
    parts = []
    if skipped["over_file_limit"]:
        parts.append("scanned %d of %d supported files (limit %d)" % (len(ctx_project.files), ctx_project.total, MAX_FILES))
    if skipped["too_large"]:
        parts.append("%d file(s) larger than %d kB skipped%s" % (skipped["too_large"], MAX_BYTES // 1000, _names(ctx_project, "too_large")))
    if skipped["too_complex"]:
        parts.append("%d file(s) with more than %d elements or %d style blocks skipped%s"
                     % (skipped["too_complex"], MAX_ELEMENTS, MAX_BLOCKS, _names(ctx_project, "too_complex")))
    if skipped["unreadable"]:
        parts.append("%d unreadable file(s) skipped%s" % (skipped["unreadable"], _names(ctx_project, "unreadable")))
    if skipped["failed"]:
        failed = ["%s (%s)" % (item["path"], item["reason"]) for item in ctx_project.skipped_files if item["reason"] not in skipped]
        parts.append("could not be analysed: " + "; ".join(failed[:NAMED_SKIPS]) + (", and %d more" % (len(failed) - NAMED_SKIPS) if len(failed) > NAMED_SKIPS else ""))
    if parts:
        parts.append("rules that need every file were not run")
    return "; ".join(parts)


def check(ctx: Context) -> None:
    for source in ctx.scripted():
        scan = source.scan
        for first, block in scan.code_blocks:
            lines = cssscan.Lines(block, first)
            for m in re.finditer(r"(?:^|(?<=[;{})]))[ \t]*(debugger)\b[ \t]*(?=;|$|\})", block, re.MULTILINE):
                ctx.add("TECH-001", source.rel, lines.at(m.start(1)))
        hits = [line + text[:m.start()].count("\n") for _, text, line in visible_text_nodes(source) for m in [_LOREM.search(text)] if m]
        hits += [line for _, line, value in scan.strings if _LOREM.search(value)]
        if hits:
            ctx.add("TECH-002", source.rel, min(hits))
        dead = [n.line for n in scan.nodes if (n.lname == "a" and is_dom(n, source.dialect) or n.name in LINK_COMPONENTS)
                and n.static("href", "to") == "#" and not _TO_TOP.search(n.text() + " " + (n.static("aria-label") or "")) and not any(_TOGGLE.match(a.name) for a in n.attrs)]
        dead += [line for offset, line, value in scan.strings if value == "#" and _leads_nowhere(source.text, offset)]
        if dead:
            ctx.add("TECH-003", source.rel, min(dead), "%d link%s to \"#\"" % (len(dead), "" if len(dead) == 1 else "s"))
