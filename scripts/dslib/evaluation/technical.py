"""Technical hygiene (TECH-*)."""

from __future__ import annotations

import re

from .common import is_dom, visible_text_nodes
from .context import Context
from .project import MAX_BYTES, MAX_FILES

_LOREM = re.compile(r"lorem\s+ipsum", re.IGNORECASE)


def skipped_summary(ctx_project) -> str:
    skipped = ctx_project.skipped
    parts = []
    if skipped["over_file_limit"]:
        parts.append("scanned %d of %d supported files (limit %d)" % (len(ctx_project.files), ctx_project.total, MAX_FILES))
    if skipped["too_large"]:
        parts.append("%d file(s) larger than %d kB skipped" % (skipped["too_large"], MAX_BYTES // 1000))
    if skipped["unreadable"]:
        parts.append("%d unreadable file(s) skipped" % skipped["unreadable"])
    return "; ".join(parts)


def check(ctx: Context) -> None:
    for source in ctx.scripted():
        scan = source.scan
        for first, block in scan.code_blocks:
            for m in re.finditer(r"(?:^|(?<=[;{}]))[ \t]*(debugger)\b[ \t]*(?=;|$|\})", block, re.MULTILINE):
                ctx.add("TECH-001", source.rel, first + block.count("\n", 0, m.start(1)))
        hits = [line + text[:m.start()].count("\n") for _, text, line in visible_text_nodes(source) for m in [_LOREM.search(text)] if m]
        hits += [line for _, line, value in scan.strings if _LOREM.search(value)]
        if hits:
            ctx.add("TECH-002", source.rel, min(hits))
        placeholders = [n for n in scan.nodes if n.lname == "a" and is_dom(n, source.dialect) and n.static("href") == "#"]
        if len(placeholders) > 3:
            ctx.add("TECH-003", source.rel, placeholders[3].line, "%d links with href=\"#\"" % len(placeholders))
    message = skipped_summary(ctx.project)
    if message:
        ctx.add("TECH-006", ".", 1, message)
