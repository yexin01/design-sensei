"""Source provenance (PROV-*), from evidence only.

A bare word is never evidence. What counts:

* a comment that *credits* a catalog source ("adapted from react-bits", "ported from
  darkroomengineering/lenis", ...);
* a script, stylesheet or import that loads code from a source's repository or site;
* for licence reminders, an import or package.json dependency of the source's npm package.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, Iterator, List, Tuple

from .. import catalog, cssscan
from .context import Context
from .performance import read_dependencies
from .project import SourceFile

# npm packages published by catalog sources
NPM_PACKAGES = {
    "lenis": r"lenis(?:/.*)?|@studio-freight/(?:react-)?lenis",
    "gsap": r"gsap(?:/.*)?|@gsap/react",
    "react-three-fiber": r"@react-three/fiber(?:/.*)?",
    "shadergradient": r"shadergradient|@shadergradient/react",
}
_WORD_IDS = {"fancy"}  # ids that are also ordinary English words
_RESTRICTED = ("reference_only", "reimplement_only", "license_review_required", "verify_first")
_CREDIT = r"\b(?:adapted|copied|ported|taken|derived|forked|lifted|borrowed|based)\s+(?:(?:code|component|source|effect|shader)\s+)?(?:from|on|of)\s+"
_NEGATION = re.compile(r"\b(?:not|no|nothing|never|neither|without)\b[^.;:\n]{0,40}$", re.IGNORECASE)
_BLOCK_COMMENT = re.compile(r"/\*(.*?)\*/", re.DOTALL)
_NOTICE_FILE = re.compile(r"^(third[-_ ]?party|attribution|notice)", re.IGNORECASE)
# a project's own licence is not attribution: these count for a source only when they name it
_LICENCE_FILE = re.compile(r"^(licen[cs]es?|copying)(?![a-z])", re.IGNORECASE)
MAX_LICENCE_FILES = 40
MAX_LICENCE_BYTES = 200_000


def _comments(source: SourceFile) -> Iterator[Tuple[int, str]]:
    if source.is_style:
        lines = cssscan.Lines(source.text)  # counting from the start for every comment is quadratic
        for m in _BLOCK_COMMENT.finditer(source.text):
            yield lines.at(m.start()), m.group(1)
        if source.ext != ".css":
            for m in re.finditer(r"(?<![:\w])//([^\n]*)", source.text):
                yield lines.at(m.start()), m.group(1)
        return
    for item in source.scan.comments:
        yield item
    for line, content, _ in source.scan.styles:
        lines = cssscan.Lines(content, line)
        for m in _BLOCK_COMMENT.finditer(content):
            yield lines.at(m.start()), m.group(1)


def _repository(url: str) -> str:
    m = re.match(r"^https?://(?:www\.)?github\.com/([\w.-]+/[\w.-]+?)(?:\.git)?/?$", url)
    return m.group(1) if m else ""


def _credit_pattern(sid: str, src: Dict[str, Any]) -> "re.Pattern[str]":
    repo = _repository(str(src.get("url", "")))
    names = []
    if repo:
        names.append(re.escape(repo))
    elif src.get("url"):
        names.append(re.escape(re.sub(r"^https?://(?:www\.)?", "", str(src["url"])).split("/")[0]))
    # "fancy" alone must read as a name: followed by punctuation, the end, or "components"/"by"
    tail = r"(?=$|[\s]*[:(/,.\])`'\"]|\s+(?:components?\b|by\b|library\b|repo(?:sitory)?\b))" if sid in _WORD_IDS else r"(?![\w-])"
    names.append(re.escape(sid) + tail)
    label = str(src.get("name", "")).strip()
    if label and label.lower() != sid and sid not in _WORD_IDS and len(label) > 4:
        names.append(re.escape(label) + r"(?![\w-])")
    return re.compile(_CREDIT + r"(?:the\s+)?[`'\"@(\[<]*(?:https?://)?(?:www\.)?(?:github\.com/)?(?:%s)" % "|".join(names), re.IGNORECASE)


def _load_urls(source: SourceFile) -> Iterator[Tuple[str, int]]:
    """URLs and module paths the file actually loads code or styles from."""
    if source.dialect is not None:
        for spec, line in source.scan.imports:
            yield spec, line
        for node in source.scan.nodes:
            if node.lname == "script" and node.static("src"):
                yield node.static("src"), node.line  # type: ignore[misc]
            elif node.lname == "link" and "stylesheet" in (node.static("rel") or "") and node.static("href"):
                yield node.static("href"), node.line  # type: ignore[misc]
    for sheet in source.sheets:
        for name, params, line in sheet.root.statements:
            if name in ("import", "use", "forward"):
                yield params, line


def _loads_from(sid: str, src: Dict[str, Any], reuse: str, url: str) -> bool:
    repo = _repository(str(src.get("url", "")))
    if repo and re.search(r"(?:github\.com|githubusercontent\.com|jsdelivr\.net/gh)/%s(?![\w.-])" % re.escape(repo), url, re.IGNORECASE):
        return True
    if not repo and reuse in _RESTRICTED:
        host = re.sub(r"^https?://(?:www\.)?", "", str(src.get("url", ""))).split("/")[0]
        if host and re.search(r"//(?:[\w-]+\.)?%s(?=[/:]|$)" % re.escape(host), url):
            return True
    # components installed by copying, recognisable by their folder name
    return reuse in ("reimplement_only", "reference_only") and bool(re.search(r"(?:^|/)%s/" % re.escape(sid), url))


def _licence_texts(base: Path) -> str:
    """Names and contents of the licence files and folders at the top of the project (links are not followed)."""
    found = []  # type: List[Path]
    for entry in sorted(base.iterdir()):
        if _LICENCE_FILE.match(entry.name) and not entry.is_symlink():
            found.extend(sorted(entry.iterdir()) if entry.is_dir() else [entry])
    parts = []  # type: List[str]
    for path in found[:MAX_LICENCE_FILES]:
        if path.is_file() and not path.is_symlink():
            with path.open("r", encoding="utf-8", errors="replace") as handle:
                parts.append(path.name + "\n" + handle.read(MAX_LICENCE_BYTES))
    return "\n".join(parts)


def _names_source(text: str, sid: str, src: Dict[str, Any]) -> bool:
    names = [sid, _repository(str(src.get("url", ""))), str(src.get("name", "")).strip()]
    return any(name and re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(name), text, re.IGNORECASE) for name in names)


def check(ctx: Context) -> None:
    base = ctx.project.base
    try:
        notice = any(_NOTICE_FILE.match(entry.name) for entry in base.iterdir())
        licences = _licence_texts(base)
    except OSError:
        notice, licences = False, ""
    dependencies = read_dependencies(ctx)
    comments = [(source, line, text) for source in ctx.sources for line, text in _comments(source) if re.search(_CREDIT, text, re.IGNORECASE)]
    loads = [(source, line, url) for source in ctx.sources for url, line in _load_urls(source)]
    for sid, src in sorted(ctx.catalog.items()):
        reuse, guidance = catalog.reuse_for(str(src["redistribution_status"]))
        found: List[Tuple[str, int, str]] = []
        if comments:
            pattern = _credit_pattern(sid, src)
            for source, line, text in comments:
                m = pattern.search(text)
                if m and not _NEGATION.search(text[:m.start()]):
                    found.append((source.rel, line + text.count("\n", 0, m.start()), "comment credits"))
                    break
        if not found:
            found.extend((source.rel, line, "code is loaded from") for source, line, url in loads if _loads_from(sid, src, reuse, url))
        if found:
            path, line, how = found[0]
            if reuse in _RESTRICTED:
                ctx.add("PROV-002", path, line, "%s source '%s' whose reuse class is %s" % (how, sid, reuse), guidance)
            elif not (notice or _names_source(licences, sid, src)):
                ctx.add("PROV-001", path, line, "%s '%s' but no notice, attribution or licence file covers it" % (how, sid))
        package = NPM_PACKAGES.get(sid)
        if package and reuse == "license_review_required":
            wanted = re.compile("^(?:%s)$" % package)
            used = next(((source.rel, line) for source, line, url in loads if wanted.match(url)), None)
            if used is None and any(wanted.match(d) for d in dependencies):
                used = ("package.json", 1)
            if used:
                ctx.add("PROV-003", used[0], used[1], "dependency on '%s', which has special licence terms" % sid)
