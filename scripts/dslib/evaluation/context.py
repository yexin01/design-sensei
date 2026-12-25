"""State shared by the checks: the parsed project, the configuration and the findings."""

from __future__ import annotations

import re
from typing import Any, Dict, Iterator, List, NamedTuple, Optional, Set, Tuple

from .. import cssscan
from ..htmlscan import Node
from .common import class_tokens
from .project import Project, Sheet, SourceFile
from .rules import RULES, Finding, make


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
            elif name not in ("layer", "supports", "scope"):
                return False
        return True


class Context(object):
    def __init__(self, project: Project, config: Dict[str, Any], catalog_sources: Dict[str, Dict[str, Any]]):
        self.project = project
        self.config = config
        self.catalog = catalog_sources
        self.findings = []  # type: List[Finding]
        self._seen = set()  # type: Set[Tuple[str, str, int, str]]
        self.entries = [StyleEntry(s, sheet, rule) for s in project.sources for sheet in s.sheets for rule in sheet.rules]
        self.keyframes = {}  # type: Dict[str, List[StyleEntry]]
        for entry in self.entries:
            name = entry.keyframes()
            if name:
                self.keyframes.setdefault(name, []).append(entry)
        self._tokens = {}  # type: Dict[int, List[str]]
        self._all_tokens = None  # type: Optional[List[str]]

    # -- findings ----------------------------------------------------------------
    def add(self, rule_id: str, path: str, line: int, message: Optional[str] = None, hint: Optional[str] = None, severity: Optional[str] = None) -> None:
        if rule_id not in RULES:
            raise KeyError(rule_id)
        finding = make(rule_id, path, line, message, hint, severity)
        key = (finding.code, finding.path, finding.line, finding.message)
        if key not in self._seen:
            self._seen.add(key)
            self.findings.append(finding)

    # -- views of the project ------------------------------------------------------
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
