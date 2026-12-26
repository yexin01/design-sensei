"""Loading a project and parsing each file once (lazily)."""

from __future__ import annotations

import functools
import itertools
import os
import posixpath
import re
import stat
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Dict, Iterator, List, NamedTuple, Optional, Sequence, Tuple

from .. import cssscan, htmlscan

SKIP_DIRS = {".git", "node_modules", "dist", "build", ".next", ".turbo", "coverage", "__pycache__", ".venv", ".cache", "out", ".vercel", ".nuxt", ".svelte-kit",
             ".astro", ".output", "vendor"}
# those of them that can also be an address of the site, as in app/vendor/page.tsx, or a part of its source, as in src/features/build
_ALSO_SOURCE = {"dist", "build", "coverage", "out", "vendor"}
_ROUTE_PARENTS = {"app", "pages", "routes"}
_COMPONENT = re.compile(r"\.(?:tsx|jsx|vue|svelte|astro)$|^page\.js$", re.IGNORECASE)  # what is written, not what a build writes
DIALECTS = {".html": "html", ".htm": "html", ".vue": "vue", ".svelte": "svelte", ".astro": "astro", ".jsx": "jsx", ".tsx": "jsx", ".js": "jsx",
            ".mjs": "jsx", ".cjs": "jsx", ".ts": "js"}
STYLE_EXTS = {".css", ".scss", ".less"}
READ_FIRST = STYLE_EXTS | {".html", ".htm"}  # what other files are judged against is never the part cut off
EXTS = set(DIALECTS) | STYLE_EXTS
MAX_FILES = 5000
MAX_BYTES = 600_000
# The per-file complexity budget: far above what people write, low enough that every check finishes in seconds
MAX_ELEMENTS = 20_000  # opening tags in a markup or script file
MAX_BLOCKS = 20_000  # "{" in a stylesheet, or in the <style> elements of a page
# left out of a directory scan (a file named on the command line is always read)
_NOT_PRODUCT = re.compile(r"(?:^|/)(?:__tests__|__mocks__|__fixtures__|__generated__|tests?|e2e|cypress|playwright|fixtures|mocks|generated)/"
                          r"|\.(?:test|spec|stories|story|cy|e2e|mock|fixture|generated|gen|min)\.[A-Za-z]+$", re.IGNORECASE)
_GENERATED_MARK = re.compile(r"@generated\b|\bDO NOT EDIT\b|\bCode generated\b")


# a string (so that "/*" inside one opens nothing), a block comment, or a line comment as SCSS and Less have them
_CSS_COMMENT = re.compile(r""""(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?|/\*(.*?)(?:\*/|\Z)|(?<![:\w])//([^\n]*)""", re.DOTALL)


def _css_comments(text: str, first: int, line_comments: bool) -> Iterator[Tuple[int, str]]:
    lines = cssscan.Lines(text, first)
    for m in _CSS_COMMENT.finditer(text):
        body = m.group(1) if m.group(1) is not None else m.group(2) if line_comments else None
        if body is not None:
            yield lines.at(m.start()), body


_INCLUDE = re.compile(r"\{%|<%|<\?(?:php|=)|\{\{[>{]")
# CSS-in-JS: ${media.wide} { ... } is a query, ${Icon} { ... } a component
_QUERY_IN_CODE = re.compile(r"(^|[;{}])([ \t]*)(?=var\(--js-expr-[a-z_$][\w$-]*\)[ \t]*\{)", re.MULTILINE)


class Sheet(NamedTuple):
    source: "SourceFile"
    root: cssscan.Block
    rules: List[cssscan.StyleRule]
    scoped: bool  # component-scoped styles cannot reset or cover other files
    origin: str  # "file", "style" (a <style> element) or "styled" (CSS-in-JS)


class SourceFile(object):
    def __init__(self, path: Path, rel: str, text: str):
        self.path, self.rel, self.text = path, rel, text
        self.ext = path.suffix.lower()
        self.dialect = DIALECTS.get(self.ext)
        self._scan: Optional[htmlscan.Scan] = None
        self._sheets: Optional[List[Sheet]] = None

    @property
    def is_style(self) -> bool:
        return self.ext in STYLE_EXTS

    @property
    def scan(self) -> htmlscan.Scan:
        if self._scan is None:
            self._scan = htmlscan.Scan() if self.dialect is None else htmlscan.scan(self.text, self.dialect)
        return self._scan

    @property
    def whole_head(self) -> bool:
        """A page whose head is all here: it has one or a doctype, and no include or component may add to it."""
        if any(re.search(r"respec(?![a-z])", n.static("src") or "") for n in self.scan.find("script")):
            return False  # ReSpec builds the head of a specification when the page opens
        head = next(self.scan.find("head"), None) if self.is_document else None
        if head is None:
            return self.is_document and self.scan.has_doctype
        below = list(head.descendants())
        return not (any(n.name != n.lname or "-" in n.name for n in below) or any(_INCLUDE.search("".join(t for t, _ in n.texts)) for n in [head] + below))

    @property
    def is_document(self) -> bool:
        """A whole page, as opposed to a partial, fragment or component."""
        if self.dialect not in ("html", "astro"):
            return False
        has = any(True for _ in self.scan.find("head"))
        if self.dialect == "astro":
            return has
        return has or self.scan.has_doctype or any(True for _ in self.scan.find("html"))

    def comments(self) -> Iterator[Tuple[int, str]]:
        """(line, text) of every comment of the file's own languages, without the delimiters."""
        if self.is_style:
            yield from _css_comments(self.text, 1, self.ext != ".css")
            return
        yield from self.scan.comments
        for line, content, attrs in self.scan.styles:
            yield from _css_comments(content, line, attrs.get("lang", "css") in ("scss", "less"))
        for template in self.scan.templates:
            if template.tag:
                yield from _css_comments(template.content, template.line, False)

    @property
    def sheets(self) -> List[Sheet]:
        if self._sheets is None:
            self._sheets = list(self._parse_sheets())
        return self._sheets

    def _sheet(self, text: str, first: int, scss: bool, scoped: bool, origin: str) -> Sheet:
        root = cssscan.parse(text, first, scss)
        return Sheet(self, root, list(cssscan.style_rules(root)), scoped, origin)

    def _parse_sheets(self):
        if self.is_style:
            yield self._sheet(self.text, 1, self.ext != ".css", ".module." in self.path.name, "file")
            return
        for line, content, attrs in self.scan.styles:
            lang = attrs.get("lang", "css").lower()
            if lang not in ("css", "scss", "less", "postcss", ""):
                continue
            if self.dialect == "vue":
                scoped = "scoped" in attrs or "module" in attrs
            else:
                scoped = self.dialect in ("svelte", "astro") and "is:global" not in attrs
            yield self._sheet(content, line, lang in ("scss", "less"), scoped, "style")
        for line, tag, content, assigned in self.scan.templates:
            if not tag:
                continue
            content = _QUERY_IN_CODE.sub(r"\1\2@media ", content)
            if tag.startswith("keyframes"):  # named as the ${name} that uses them reads
                text = "@keyframes var(--js-expr-%s) {%s}" % (assigned, content)
            elif tag.startswith(("createGlobalStyle", "injectGlobal")):
                text = content
            else:
                element = re.match(r"""styled(?:\.|\(["'])([a-z]\w*)""", tag)  # styled.button: the element is known
                text = "%s.__styled_%d {%s}" % (element.group(1) if element else "", line, content)
            yield self._sheet(text, line, True, not tag.startswith(("createGlobalStyle", "injectGlobal")), "styled")


def too_complex(path: Path, text: str) -> bool:
    ext = path.suffix.lower()
    dialect = DIALECTS.get(ext)
    if dialect is not None and text.count("<") - text.count("</") > MAX_ELEMENTS:
        return True
    if ext in STYLE_EXTS:
        return text.count("{") > MAX_BLOCKS
    return dialect in ("html", "vue", "svelte", "astro") and _style_braces(text) > MAX_BLOCKS


def _style_braces(text: str) -> int:
    """"{" inside <style> elements (not in scripts or inline data, which are read differently)."""
    low, total, at = text.lower(), 0, 0
    while True:
        start = low.find("<style", at)
        if start < 0:
            return total
        at = low.find("</style", start)
        at = len(low) if at < 0 else at
        total += low.count("{", start, at)


class Project(object):
    def __init__(self, root: Path, sources: List[SourceFile], skipped: Dict[str, int], total: int, skipped_files: List[Dict[str, str]]):
        self.root = root
        self.sources = sources
        self.files = [s.path for s in sources]
        self.skipped = skipped  # over_file_limit, too_large, too_complex, unreadable, failed
        self.skipped_files = skipped_files  # {"path", "reason"} for each file read but not (or never) evaluated
        self.total = total  # supported files found, scanned or not
        self.left_out = []  # type: List[str]  # supported files that no check has seen
        self.skipped_folders = []  # type: List[str]  # taken for build output or third-party code by their name
        self.suppressed = 0
        self.unverified_contrast = 0  # text elements whose colours could not be resolved

    def give_up(self, rel: str, why: str) -> None:
        """Leave a file (or a check) out because analysing it raised ``why``."""
        self.sources = [s for s in self.sources if s.rel != rel]
        self.files = [s.path for s in self.sources]
        self.skipped["failed"] += 1
        self.skipped_files.append({"path": rel, "reason": why})
        self.left_out.append(rel)
        self.__dict__.pop("partial_styles", None)

    def only(self, source: SourceFile) -> "Project":
        one = Project(self.root, [source], dict(self.skipped), 1, [])
        one.left_out = list(self.left_out)
        return one

    @property
    def partial(self) -> bool:
        """Something was left out, so nothing can be said to be missing from the project."""
        return bool(self.left_out)

    @functools.cached_property  # asked for every element; a large project leaves thousands of files out
    def partial_styles(self) -> bool:
        return any(os.path.splitext(rel)[1].lower() in STYLE_EXTS for rel in self.left_out)

    @property
    def base(self) -> Path:
        return self.root if self.root.is_dir() else self.root.parent

    def rel(self, path: Path) -> str:
        try:
            return path.relative_to(self.base).as_posix()
        except ValueError:
            return str(path)


def is_supported(path: Path) -> bool:
    return path.suffix.lower() in EXTS


def _decode(raw: bytes) -> Optional[str]:
    """The text of a source file: UTF-8, or UTF-16 when a byte order mark says so; None when it is not text."""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16", errors="replace")
    elif b"\0" in raw[:4096]:
        return None
    else:
        text = raw.decode("utf-8", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _generated(text: str) -> bool:
    """Marked as generated in its first lines, or minified."""
    return bool(_GENERATED_MARK.search("\n".join(text[:600].split("\n")[:5]))) or len(text) > 5000 and len(text) > 1000 * (text.count("\n") + 1)


def _matches(names: List[str], pattern: List[str]) -> bool:
    """A glob against the parts of a path: "**" is any number of folders, and a matched folder takes what is below it."""
    at = {0}
    for name in names + [""]:
        for j in range(len(pattern)):
            if j in at and pattern[j] == "**":
                at.add(j + 1)
        if len(pattern) in at:
            return True
        at = {j for j in at if pattern[j] == "**"} | {j + 1 for j in at if pattern[j] != "**" and fnmatchcase(name, pattern[j])}
    return False


def _names_folder(folder: List[str], pattern: List[str]) -> bool:
    """Is this glob about the folder itself, or about all that is in it: "legacy", "legacy/**"?"""
    said = len(pattern)
    while said and pattern[said - 1] in ("*", "**"):
        said -= 1
    return _matches(folder, pattern[:said])


def _is_source(parents: Sequence[str], folder: Path) -> bool:
    """A part of the site, told from build output or third-party code of the same name by where it is and the components in it."""
    where = _ROUTE_PARENTS if folder.name == "vendor" else _ROUTE_PARENTS | {"src"}
    if not where.intersection(parents):
        return False
    return any(_COMPONENT.search(name) for _, _, names in itertools.islice(os.walk(str(folder)), 200) for name in names)


def load_project(target: Path, exclude: Sequence[str] = (), root: Optional[Path] = None) -> Project:
    """Read up to MAX_FILES supported files below ``target`` (or ``target`` itself). Unsupported files are ignored.

    ``exclude`` holds globs relative to ``target`` or to ``root``, the project it belongs to if that is known; one without a "/"
    matches a name at any depth. ``target`` was asked for, so none of them leaves out all of it. Of an unknown project the name
    of ``target`` is known at least: it may be its src.
    """
    globs = [(["**"] if "/" not in p.strip("/") else []) + [part for part in p.split("/") if part not in ("", ".")] for p in exclude]
    whole = target.resolve()
    above = (whole.relative_to(root.resolve()).as_posix() if root else whole.name) + "/" if target.is_dir() else ""
    from_root = [g for g in globs if not _names_folder([part for part in above.split("/") if part not in ("", ".")], g)]
    paths = []  # type: List[Path]
    skipped_folders = []  # type: List[str]
    excluded = 0
    if target.is_file():
        paths = [target] if is_supported(target) else []
    else:
        for dirpath, dirnames, filenames in os.walk(str(target), followlinks=False):
            here = Path(dirpath).relative_to(target).as_posix()
            within = [part for part in (above + here).split("/") if part not in ("", ".")]
            source = {d for d in _ALSO_SOURCE.intersection(dirnames) if _is_source(within, Path(dirpath) / d)}
            skipped_folders.extend(posixpath.normpath(posixpath.join(here, d)) for d in sorted(_ALSO_SOURCE.intersection(dirnames) - source))
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS or d in source)
            for name in sorted(filenames):
                p = Path(dirpath) / name
                if is_supported(p) and not p.is_symlink():
                    rel = p.relative_to(target).as_posix()
                    if _NOT_PRODUCT.search(rel) or any(_matches(rel.split("/"), g) for g in globs) or any(_matches((above.replace("./", "") + rel).split("/"), g) for g in from_root):
                        excluded += 1
                    else:
                        paths.append(p)
    paths.sort(key=lambda p: p.suffix.lower() not in READ_FIRST)
    skipped = {"over_file_limit": max(0, len(paths) - MAX_FILES), "too_large": 0, "too_complex": 0, "unreadable": 0, "failed": 0, "excluded": excluded}
    base = target if target.is_dir() else target.parent
    sources = []  # type: List[SourceFile]
    skipped_files = []  # type: List[Dict[str, str]]
    for p in paths[:MAX_FILES]:
        rel = p.relative_to(base).as_posix()
        reason, text = "", ""
        try:
            info = p.stat()
            if not stat.S_ISREG(info.st_mode):  # reading a named pipe would wait forever
                reason = "unreadable"
            elif info.st_size > MAX_BYTES:
                reason = "too_large"
            else:
                found = _decode(p.read_bytes())
                text = found or ""
                reason = "unreadable" if found is None else "too_complex" if too_complex(p, text) else ""
        except OSError:
            reason = "unreadable"
        if reason:
            skipped[reason] += 1
            skipped_files.append({"path": rel, "reason": reason})
            continue
        if target.is_dir() and _generated(text or ""):
            skipped["excluded"] += 1
            continue
        sources.append(SourceFile(p, rel, (text or "").lstrip("\ufeff")))
    project = Project(target, sorted(sources, key=lambda s: s.rel.split("/")), skipped, len(paths), skipped_files)
    project.skipped_folders = skipped_folders
    project.left_out = [item["path"] for item in skipped_files] + [p.relative_to(base).as_posix() for p in paths[MAX_FILES:]]
    return project
