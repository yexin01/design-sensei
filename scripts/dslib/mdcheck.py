"""Reading the toolkit's Markdown for `catalog validate`: which files, their links and heading anchors."""

from __future__ import annotations

import difflib
import os
import re
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional, Set, Tuple
from urllib.parse import unquote

from .paths import Layout

FOLDERS = ("knowledge", "skills", "commands", "agents", "docs", "examples")
ROOT_FILES = ("README.md", "CONTRIBUTING.md", "SECURITY.md")
_SKIP_DIRS = {"node_modules", "dist", "build"}

_FENCE_RE = re.compile(r"^[ \t>]*(`{3,}|~{3,})(.*)$")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_CODE_SPAN_RE = re.compile(r"(?<!`)(`+)(?!`)((?:(?!\n[ \t]*\n).)*?)(?<!`)\1(?!`)", re.S)
_REFERENCE_RE = re.compile(r"^[ \t]{0,3}\[(?!\^)[^\]\n]+\]:[ \t]*(<[^>\n]*>|\S+)", re.M)
_HTML_LINK_RE = re.compile(r"<[A-Za-z][^<>]*?\s(?:href|src)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')")
_HTML_ANCHOR_RE = re.compile(r"<[A-Za-z][^<>]*?\s(?:id|name)\s*=\s*[\"']([^\"']+)[\"']")
_HEADING_RE = re.compile(
    r"^ {0,3}#{1,6}[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$"  # ATX
    r"|^ {0,3}(?![-*+>#|=]|\d+[.)])(\S.*)\n {0,3}(?:=+|-+)[ \t]*$",  # setext
    re.M,
)
_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
_LINE_ANCHOR_RE = re.compile(r"^L\d+(-L?\d+)?$")
_FILE_NAME_RE = re.compile(r"\.(md|mdx|tsx?|jsx?|mjs|cjs|json|css|scss|html|vue|svelte|astro|glsl|frag|vert|wgsl|py|ya?ml|toml|svg|txt|sh|rs|go)$", re.I)
_PLACEHOLDER_IDS = {"source-id", "sid"}


def markdown_files(layout: Layout) -> Iterator[Tuple[Path, str]]:
    """(path, name shown in reports) of every hand-written or generated Markdown file of the toolkit.
    Not CHANGELOG.md or ATTRIBUTION.md: history, and text generated from the catalog."""
    if layout.is_bundle():  # docs/ there may point at files a bundle leaves out; the bundle build checks those
        skill = layout.skill_dir
        folders = [(layout.knowledge_dir, layout.root), (skill / "references", skill), (skill / "patterns", skill)]
        singles = [(skill / "SKILL.md", skill)]
    else:
        folders = [(layout.root / name, layout.root) for name in FOLDERS]
        singles = [(layout.root / name, layout.root) for name in ROOT_FILES]
    found = list(singles)
    for folder, base in folders:
        for current, dirs, files in os.walk(str(folder)):
            dirs[:] = sorted(d for d in dirs if d not in _SKIP_DIRS and not d.startswith("."))
            found.extend((Path(current) / name, base) for name in sorted(files) if name.endswith(".md"))
    for path, base in found:
        if path.is_file() and not layout.leaves_toolkit(path):
            yield path, path.relative_to(base).as_posix()


def strip_fences(text: str) -> str:
    """The text with fenced code blocks blanked (line numbers stay)."""
    out = []  # type: List[str]
    fence: Optional[str] = None
    for line in text.split("\n"):
        match = _FENCE_RE.match(line)
        if fence is None:
            if match and not (match.group(1)[0] == "`" and "`" in match.group(2)):
                fence = match.group(1)
                out.append("")
            else:
                out.append(line)
            continue
        if match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence) and not match.group(2).strip():
            fence = None
        out.append("")
    return "\n".join(out)


def prose(text: str) -> str:
    """What renders as prose: no code blocks, no code spans, no comments."""
    return _COMMENT_RE.sub("", _CODE_SPAN_RE.sub("", strip_fences(text)))


def link_targets(text: str) -> Iterator[str]:
    """Targets of inline links, images, reference definitions and HTML href/src, outside code."""
    shown = prose(text)
    for match in re.finditer(r"\]\([ \t]*", shown):
        start = end = match.end()
        if shown[start:start + 1] == "<":
            close = shown.find(">", start)
            yield shown[start + 1:close] if close > 0 else ""
            continue
        depth = 0
        while end < len(shown) and not shown[end].isspace():
            if shown[end] == "(":
                depth += 1
            elif shown[end] == ")":
                if depth == 0:
                    break
                depth -= 1
            end += 1
        yield shown[start:end]
    for target in _REFERENCE_RE.findall(shown):
        yield target.strip("<>")
    for double, single in _HTML_LINK_RE.findall(shown):
        yield double or single


def _slug(heading: str) -> str:
    """The anchor GitHub gives a heading (without the suffix for repeats)."""
    heading = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    parts = re.split(r"(`[^`]*`)", heading)  # tags and emphasis are markup outside code spans only
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r"(?<!\w)_([^_]+)_(?!\w)", r"\1", re.sub(r"<[^>]+>", "", parts[i]))
    text = "".join(parts).replace("`", "")
    return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")


def anchors(text: str) -> Set[str]:
    if text.startswith("---\n"):
        end = text.find("\n---", 3)
        text = text[end + 4:] if end > 0 else text
    body = strip_fences(text)
    found = set()  # type: Set[str]
    for match in _HEADING_RE.finditer(body):
        slug = _slug(match.group(1) if match.group(1) is not None else match.group(2))
        unique, number = slug, 0
        while unique in found:
            number += 1
            unique = "%s-%d" % (slug, number)
        found.add(unique)
    found.update(_HTML_ANCHOR_RE.findall(_CODE_SPAN_RE.sub("", body)))
    return found


def broken_links(layout: Layout, path: Path, text: str, cache: Dict[str, Set[str]]) -> List[str]:
    """Relative links of ``text`` (read from ``path``) to files or headings that are not there."""
    base = os.path.normpath(str(layout.skill_dir if layout.is_bundle() else layout.root))
    problems = []  # type: List[str]
    for target in link_targets(text):
        if not target or target.startswith("//") or _SCHEME_RE.match(target):
            continue
        name, _, fragment = target.partition("#")
        name = unquote(name.split("?")[0])
        if name:
            joined = os.path.join(str(layout.root), name.lstrip("/")) if name.startswith("/") else os.path.join(str(path.parent), name)
            dest = os.path.normpath(joined)
            if not (dest == base or dest.startswith(base + os.sep)) or not os.path.exists(dest):
                problems.append("broken relative link %s" % target.partition("#")[0])
                continue
        else:
            dest = str(path)
        if not fragment or not dest.endswith(".md") or _LINE_ANCHOR_RE.match(fragment) or not os.path.isfile(dest):
            continue
        if dest not in cache:
            if layout.leaves_toolkit(Path(dest)):
                continue
            with open(dest, encoding="utf-8", errors="replace") as handle:
                cache[dest] = anchors(handle.read())
        if unquote(fragment) not in cache[dest]:
            problems.append("broken anchor %s: no heading gives #%s" % (target, fragment))
    return problems


def looks_like_citation(sid: str, rest: str, known: Iterable[str]) -> bool:
    """Whether `sid:rest`, with an id that is no source, was meant as a citation. Notes also hold `ref:name`,
    Tailwind variants and the like, so it takes a file name, or a path behind an id one typo away from a real one."""
    if rest.startswith("//") or sid in _PLACEHOLDER_IDS or "<" in rest:
        return False
    if _FILE_NAME_RE.search(rest):
        return True
    return "/" in rest and bool(difflib.get_close_matches(sid, list(known), 1, 0.8))


def has_lines(path: str, root: str, wanted: int) -> Tuple[bool, int]:
    """(whether the file at ``path`` has ``wanted`` lines, how many it has when not). True when it cannot be
    judged: not a regular file, or one that a link places outside ``root``."""
    real = os.path.realpath(path)
    if not real.startswith(os.path.realpath(root) + os.sep) or not os.path.isfile(real):
        return True, 0
    count, last = 0, b"\n"
    with open(real, "rb") as handle:
        while count < wanted:
            chunk = handle.read(1 << 16)
            if not chunk:
                break
            count += chunk.count(b"\n")
            last = chunk[-1:]
    if count < wanted and last != b"\n":
        count += 1
    return count >= wanted, count
