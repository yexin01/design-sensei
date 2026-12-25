"""Loading a project and parsing each file once (lazily)."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional

from .. import cssscan, htmlscan

SKIP_DIRS = {".git", "node_modules", "dist", "build", ".next", ".turbo", "coverage", "__pycache__", ".venv", ".cache", "out", ".vercel", ".nuxt", ".svelte-kit",
             ".astro", ".output", "vendor"}
DIALECTS = {".html": "html", ".htm": "html", ".vue": "vue", ".svelte": "svelte", ".astro": "astro", ".jsx": "jsx", ".tsx": "jsx", ".js": "jsx",
            ".mjs": "jsx", ".cjs": "jsx", ".ts": "js"}
STYLE_EXTS = {".css", ".scss", ".less"}
EXTS = set(DIALECTS) | STYLE_EXTS
MAX_FILES = 600
MAX_BYTES = 600_000
_MINIFIED = re.compile(r"\.min\.(?:js|css|mjs|cjs)$", re.IGNORECASE)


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
    def is_document(self) -> bool:
        """A whole page, as opposed to a partial, fragment or component."""
        if self.dialect not in ("html", "astro"):
            return False
        has = any(True for _ in self.scan.find("head"))
        if self.dialect == "astro":
            return has
        return has or self.scan.has_doctype or any(True for _ in self.scan.find("html"))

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
        for line, tag, content in self.scan.templates:
            if not tag:
                continue
            if tag.startswith("keyframes"):
                text = "@keyframes __keyframes {%s}" % content
            elif tag.startswith(("createGlobalStyle", "injectGlobal")):
                text = content
            else:
                text = ".__styled_%d {%s}" % (line, content)
            yield self._sheet(text, line, True, not tag.startswith(("createGlobalStyle", "injectGlobal")), "styled")


class Project(object):
    def __init__(self, root: Path, sources: List[SourceFile], skipped: Dict[str, int], total: int):
        self.root = root
        self.sources = sources
        self.files = [s.path for s in sources]
        self.texts = {s.path: s.text for s in sources}
        self.skipped = skipped  # over_file_limit, too_large, unreadable
        self.total = total  # supported files found, scanned or not
        self.suppressed = 0
        self.unverified_contrast = 0  # text elements whose colours could not be resolved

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


def load_project(target: Path) -> Project:
    """Read up to MAX_FILES supported files below ``target`` (or ``target`` itself). Unsupported files are ignored."""
    paths = []  # type: List[Path]
    if target.is_file():
        paths = [target] if is_supported(target) else []
    else:
        for dirpath, dirnames, filenames in os.walk(str(target), followlinks=False):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for name in sorted(filenames):
                p = Path(dirpath) / name
                if is_supported(p) and not _MINIFIED.search(name) and not p.is_symlink():
                    paths.append(p)
    skipped = {"over_file_limit": max(0, len(paths) - MAX_FILES), "too_large": 0, "unreadable": 0}
    base = target if target.is_dir() else target.parent
    sources = []  # type: List[SourceFile]
    for p in paths[:MAX_FILES]:
        try:
            if p.stat().st_size > MAX_BYTES:
                skipped["too_large"] += 1
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            skipped["unreadable"] += 1
            continue
        sources.append(SourceFile(p, p.relative_to(base).as_posix(), text.lstrip("\ufeff")))
    return Project(target, sources, skipped, len(paths))
