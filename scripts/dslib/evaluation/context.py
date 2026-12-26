"""State shared by the checks: the parsed project, the configuration and the findings."""

from __future__ import annotations

import functools
import posixpath
import re
from typing import Any, Dict, Iterable, Iterator, List, NamedTuple, Optional, Set, Tuple

from .. import cssscan
from ..htmlscan import Node
from .common import class_tokens
from .project import Project, Sheet, SourceFile
from .rules import RULES, Finding, make


Conditions = Tuple[Tuple[str, str], ...]  # at-rules around a rule as (name, params), outermost first
MAX_QUERY = 1000  # characters of a media query while names in it are replaced by what they stand for


def _around_content(mixin: cssscan.Block) -> Optional[Conditions]:
    """The at-rules an SCSS mixin puts around its ``@content``; None when a selector, or more than one way, is around it."""
    found = set()  # type: Set[Optional[Conditions]]
    stack = [(mixin, ())]  # type: List[Tuple[cssscan.Block, Optional[Conditions]]]
    while stack:
        block, around = stack.pop()
        if any(name == "content" for name, _, _ in block.statements):
            found.add(around)
        for child in block.children:
            inner = None if child.kind == "rule" or around is None else around
            if inner is not None and child.name in ("media", "container", "supports", "layer"):
                inner += ((child.name, " ".join(child.prelude.split())),)
            stack.append((child, inner))
    return found.pop() if len(found) == 1 else None


def _motion_query(name: str) -> str:
    """What a query or mixin that is defined out of sight says about motion, by its name; "" when it is about something else."""
    if "motion" not in name.lower():
        return ""
    return "(prefers-reduced-motion: %s)" % ("reduce" if re.search(r"reduc|not|less|(?<![a-z])(?:no|off)(?![a-z])", name, re.IGNORECASE) else "no-preference")


class _Names(object):
    """The conditions a project gives a name: ``@custom-media --wide (...)`` and SCSS mixins that wrap ``@content``."""

    def __init__(self, sheets: Iterable[Sheet]):
        self.queries = {}  # type: Dict[str, str]
        self.mixins = {}  # type: Dict[str, Optional[Conditions]]
        for sheet in sheets:
            stack = [sheet.root]
            while stack:
                block = stack.pop()
                if block.kind == "at" and block.name == "mixin":
                    self.mixins[re.split(r"[\s(]", block.prelude, maxsplit=1)[0]] = _around_content(block)
                    continue
                stack.extend(block.children)
                for name, params, _ in block.statements:
                    if name == "custom-media" and params.startswith("--") and len(params) <= MAX_QUERY:
                        custom, _, query = params.partition(" ")
                        self.queries[custom] = query.strip()

    def spelled_out(self, context: Conditions) -> Conditions:
        """The same conditions with each name replaced by what it stands for."""
        out = []  # type: List[Tuple[str, str]]
        for name, params in context:
            if name == "include":
                mixin = re.split(r"[\s(]", params, maxsplit=1)[0].split(".")[-1]
                around, guess = self.mixins.get(mixin), _motion_query(mixin)
                if around is not None:
                    out.extend(around)
                    continue
                if mixin not in self.mixins and guess:
                    name, params = "media", guess
            elif name == "media" and "--" in params:
                for _ in range(3):  # one may be defined by another
                    if len(params) > MAX_QUERY:
                        break
                    params = re.sub(r"\(\s*(--[\w-]+)\s*\)", lambda m: self.queries.get(m.group(1)) or _motion_query(m.group(1)) or m.group(0), params)
            out.append((name, params))
        return tuple(out)


class StyleEntry(NamedTuple):
    source: SourceFile
    sheet: Sheet
    rule: cssscan.StyleRule

    def keyframes(self) -> Optional[str]:
        for name, params in self.rule.context:
            if name.endswith("keyframes"):
                return params.strip("\"'")
        return None

    def media(self) -> List[str]:
        return [params.lower() for name, params in self.rule.context if name == "media"]

    def motion_query(self) -> str:
        """"reduce", "no-preference" or "" for the prefers-reduced-motion context of this rule."""
        for params in self.media():
            if "prefers-reduced-motion" in params:
                negated = bool(re.search(r"\bnot\b", params))
                if "no-preference" in params:
                    return "reduce" if negated else "no-preference"
                return "no-preference" if negated else "reduce"
        return ""

    def is_base(self) -> bool:
        """Applies on an ordinary screen: no conditional media, container or keyframes around it."""
        for name, params in self.rule.context:
            if name == "media":
                if params.lower().replace("only ", "").strip() not in ("screen", "all"):
                    return False
            elif name not in ("layer", "supports", "scope", "theme"):  # Tailwind's @theme declares root variables
                return False
        return True


class Context(object):
    def __init__(self, project: Project, config: Dict[str, Any], catalog_sources: Dict[str, Dict[str, Any]]):
        self.project = project
        self.config = config
        self.catalog = catalog_sources
        self.findings: List[Finding] = []
        self._seen: Set[Tuple[str, str, int, str]] = set()
        names = _Names(sheet for s in project.sources for sheet in s.sheets)
        self.entries = [StyleEntry(s, sheet, rule._replace(context=names.spelled_out(rule.context)) if rule.context else rule)
                        for s in project.sources for sheet in s.sheets for rule in sheet.rules]
        self.keyframes = {}  # type: Dict[str, List[StyleEntry]]
        for entry in self.entries:
            name = entry.keyframes()
            if name:
                self.keyframes.setdefault(name, []).append(entry)
        self._tokens = {}  # type: Dict[int, List[str]]
        self._all_tokens = None  # type: Optional[List[str]]
        self._pages = None  # type: Optional[List[List[SourceFile]]]

    # -- findings ----------------------------------------------------------------
    def add(self, rule_id: str, path: str, line: int, message: Optional[str] = None, hint: Optional[str] = None, severity: Optional[str] = None,
            once: bool = False) -> None:
        """``once``: one finding per place, however the message counts it (a sheet shared by several pages)."""
        if rule_id not in RULES:
            raise KeyError(rule_id)
        if message:  # the names this scanner gave to what has none in the source
            message = re.sub(r"[\w-]*\.__styled_\d+", "a styled component", re.sub(r"var\(--js-expr-([\w$-]+)\)", r"\1", message))
        finding = make(rule_id, path, line, message, hint, severity)
        key = (finding.code, finding.path, finding.line, "" if once else finding.message)
        if key not in self._seen:
            self._seen.add(key)
            self.findings.append(finding)

    # -- views of the project ------------------------------------------------------
    @functools.cached_property
    def by_rel(self) -> Dict[str, SourceFile]:
        return {s.rel: s for s in self.sources}

    def linked(self, document: SourceFile) -> Tuple[List[SourceFile], bool]:
        """The document and the local files it loads; True when one of its stylesheets cannot be read."""
        used, external = [document], False
        for node in document.scan.find("link", "script"):
            sheet = node.lname == "link"
            if sheet and "stylesheet" not in (node.static("rel") or "").lower():
                continue
            href = (node.static("href" if sheet else "src") or "").split("?")[0].split("#")[0]
            if not href:
                continue
            if re.match(r"^(?:[a-z]+:)?//|^data:", href, re.IGNORECASE):
                external = external or sheet and "fonts.googleapis" not in href
                continue
            rel = href.lstrip("/") if href.startswith("/") else posixpath.normpath(posixpath.join(posixpath.dirname(document.rel), href))
            target = self.by_rel.get(rel) or self.by_rel.get("public/" + rel)
            if target is None:
                external = external or sheet  # styles we cannot see
            elif target not in used:
                used.append(target)
        return used, external

    def per_page(self, items: Iterable[Tuple]) -> Iterator[List[Tuple]]:
        """``items`` are (file, ...) tuples; yields those of each page: a document with what it links, or else one
        file. Budgets belong to a page, never to a whole project."""
        if self._pages is None:
            pages = [self.linked(s)[0] for s in self.sources if s.is_document]
            placed = {s.rel for page in pages for s in page}
            self._pages = pages + [[s] for s in self.sources if s.rel not in placed]
        by_file = {}  # type: Dict[str, List[Tuple]]
        for item in items:
            by_file.setdefault(item[0], []).append(item)
        for page in self._pages:
            found = [item for source in page for item in by_file.get(source.rel, ())]
            if found:
                yield found
    @property
    def sources(self) -> List[SourceFile]:
        return self.project.sources

    def scripted(self) -> Iterator[SourceFile]:
        """Files that can contain markup or JavaScript."""
        return (s for s in self.project.sources if s.dialect is not None)

    def nodes(self) -> Iterator[Tuple[SourceFile, Node]]:
        for source in self.scripted():
            for node in source.scan.nodes:
                yield source, node

    def tokens(self, node: Node) -> List[str]:
        found = self._tokens.get(id(node))
        if found is None:
            found = self._tokens[id(node)] = class_tokens(node)
        return found

    def all_tokens(self) -> List[str]:
        if self._all_tokens is None:
            self._all_tokens = [t for _, node in self.nodes() for t in self.tokens(node)]
        return self._all_tokens

    def uses_tailwind(self) -> bool:
        for entry in self.entries:
            if entry.rule.applies:
                return True
        for source in self.sources:
            if source.is_style and re.search(r"""@tailwind\b|@import\s+["']tailwindcss""", source.text):
                return True
        utility = re.compile(r"^(?:flex|grid|hidden|(?:p|m)[xytrbl]?-\d+|text-(?:xs|sm|base|lg|xl|\dxl)|bg-[a-z]+-\d{2,3}|(?:sm|md|lg|xl):[\w\[\]-]+)$")
        hits = 0
        for token in self.all_tokens():
            if utility.match(token):
                hits += 1
                if hits >= 6:
                    return True
        return False

    def declarations(self) -> Iterator[Tuple[StyleEntry, cssscan.Decl]]:
        for entry in self.entries:
            for decl in entry.rule.decls:
                yield entry, decl
