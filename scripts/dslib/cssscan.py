"""A tolerant CSS / SCSS / Less scanner (standard library only).

It is not a validator: it splits a stylesheet into blocks, at-rules and declarations
with line numbers, skips comments and strings correctly, understands nesting, and
resolves nested selectors (``&``). Anything it does not understand is kept as text.
"""

from __future__ import annotations

import bisect
import re
from typing import Iterator, List, NamedTuple, Optional, Tuple

_SIGNIFICANT = re.compile(r"""[{}();"']|/\*|//|\#\{""")
_STRING = {'"': re.compile(r'"(?:\\.|[^"\\\n])*"?', re.DOTALL), "'": re.compile(r"'(?:\\.|[^'\\\n])*'?", re.DOTALL)}
_AT = re.compile(r"^@([-\w]+)\s*(.*)$", re.DOTALL)
_IMPORTANT = re.compile(r"!\s*important$", re.IGNORECASE)  # on a stripped value
MAX_SELECTORS = 48
MAX_NESTING = 64  # blocks inside blocks: nobody writes deeper ones, and reading them would take their depth squared


class Decl(NamedTuple):
    prop: str  # lower-cased, except custom properties which are case-sensitive
    value: str  # without "!important"
    important: bool
    line: int


class Block(object):
    """A style rule (``kind == "rule"``), an at-rule (``kind == "at"``) or the root."""

    def __init__(self, kind: str, name: str, prelude: str, line: int, parent: Optional["Block"] = None):
        self.kind, self.name, self.prelude, self.line, self.parent = kind, name, prelude, line, parent
        self.decls = []  # type: List[Decl]
        self.children = []  # type: List[Block]
        self.statements = []  # type: List[Tuple[str, str, int]]  # (@name, params, line) of at-rules without a block


class StyleRule(NamedTuple):
    selectors: Tuple[str, ...]  # fully resolved
    decls: Tuple[Decl, ...]
    line: int
    context: Tuple[Tuple[str, str], ...]  # enclosing at-rules as (name, params), outermost first
    order: int
    applies: Tuple[Tuple[str, int], ...]  # (@apply value, line)
    mixes: Tuple[str, ...] = ()  # what brings in declarations written somewhere else: @include, @extend, ${mixin}


class Lines(object):
    """Offset to 1-based line number."""

    def __init__(self, text: str, first: int = 1):
        self.first = first
        self.starts = [m.start() for m in re.finditer("\n", text)]

    def at(self, offset: int) -> int:
        return self.first + bisect.bisect_left(self.starts, offset)


def _make_decl(text: str, line: int) -> Optional[Decl]:
    prop, sep, value = text.partition(":")
    prop = prop.strip()
    if not sep or not prop or any(c.isspace() for c in prop):
        return None
    if not prop.startswith("--"):
        prop = prop.lower()
    value = value.strip()
    important = False
    m = _IMPORTANT.search(value)
    if m:
        important, value = True, value[:m.start()].rstrip()
    return Decl(prop, value, important, line)


# Less: ".rounded();", "#theme > .dark() !important;", ".bordered;" and "&:extend(.card);" bring in declarations too
_LESS_CALL = re.compile(r"(?:&:extend\(.*\)|[.#][\w-]+(?:\s*(?:>\s*)?[.#][\w-]+)*(?:\s*\(.*\))?(?:\s*!important)?)\Z", re.DOTALL)


# CSS-in-JS: a ${mixin} on a line of its own, as htmlscan spells it. It needs no semicolon, so what follows is told apart by the line.
_HOLE = r"var\(--js-expr[^()\s]*\)"
_HOLES_BEFORE = re.compile(r"(?:(?:%s[ \t]*)+\n\s*)+(?=\S)" % _HOLE)
_HOLES_ONLY = re.compile(r"(?:%s\s*)+\Z" % _HOLE)


def parse(text: str, first_line: int = 1, scss: bool = False) -> Block:
    """Parse a stylesheet (or a declaration list such as a ``style`` attribute)."""
    lines = Lines(text, first_line)
    root = Block("root", "", "", first_line)
    block = root
    pieces = []  # type: List[str]
    start = [-1]  # offset of the first non-blank character of the pending statement
    depth = 0
    pos, n = 0, len(text)

    def take(a: int, b: int) -> None:
        if a >= b:
            return
        chunk = text[a:b]
        if start[0] < 0:
            stripped = chunk.lstrip()
            if stripped:
                start[0] = a + len(chunk) - len(stripped)
        pieces.append(chunk)

    def flush() -> Tuple[str, int]:
        statement = "".join(pieces).strip()
        line = lines.at(start[0]) if start[0] >= 0 else first_line
        del pieces[:]
        start[0] = -1
        holes = _HOLES_BEFORE.match(statement)
        if holes:
            block.statements.append(("mixin", " ".join(holes.group().split()), line))
            line += holes.group().count("\n")
            statement = statement[holes.end():]
        return statement, line

    def end_statement() -> None:
        statement, line = flush()
        if not statement:
            return
        if statement.startswith("@"):
            m = _AT.match(statement)
            if m:
                block.statements.append((m.group(1).lower(), m.group(2).strip(), line))
            return
        if _LESS_CALL.match(statement) or _HOLES_ONLY.match(statement):
            block.statements.append(("mixin", statement, line))
            return
        decl = _make_decl(statement, line)
        if decl:
            block.decls.append(decl)

    while pos < n:
        m = _SIGNIFICANT.search(text, pos)
        if not m:
            take(pos, n)
            break
        take(pos, m.start())
        token, i = m.group(0), m.start()
        if token == "/*":
            end = text.find("*/", i + 2)
            pos = n if end < 0 else end + 2
            pieces.append(" ")
            continue
        if token == "//":
            if scss and depth == 0 and (i == 0 or text[i - 1] != ":"):
                end = text.find("\n", i)
                pos = n if end < 0 else end
            else:
                take(i, i + 2)
                pos = i + 2
            continue
        if token in ('"', "'"):
            sm = _STRING[token].match(text, i)
            end = sm.end() if sm else i + 1
            take(i, end)
            pos = end
            continue
        if token == "#{":
            end = text.find("}", i + 2)
            end = i + 2 if end < 0 else end + 1
            take(i, end)
            pos = end
            continue
        pos = i + 1
        if token == "(":
            depth += 1
            take(i, i + 1)
        elif token == ")":
            depth = max(0, depth - 1)
            take(i, i + 1)
        elif depth > 0 and token == ";":
            take(i, i + 1)
        elif token == ";":
            end_statement()
        elif token == "{":
            depth = 0
            prelude, line = flush()
            am = _AT.match(prelude) if prelude.startswith("@") else None
            if am:
                child = Block("at", am.group(1).lower(), am.group(2).strip(), line, block)
            else:
                child = Block("rule", "", prelude, line, block)
            block.children.append(child)
            block = child
        elif token == "}":
            depth = 0
            end_statement()
            if block.parent is not None:
                block = block.parent
    end_statement()
    return root


def parse_declarations(text: str, line: int = 1) -> List[Decl]:
    """Declarations of a ``style="..."`` attribute."""
    out = []
    for decl in parse(text, line).decls:
        out.append(decl)
    return out


def split_list(text: str, sep: str = ",") -> List[str]:
    """Split at top level (outside parentheses, brackets and quotes)."""
    parts, depth, quote, last = [], 0, "", 0
    for i, ch in enumerate(text):
        if quote:
            if ch == quote and text[i - 1] != "\\":
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == sep and depth <= 0:
            parts.append(text[last:i])
            last = i + 1
    parts.append(text[last:])
    return [p.strip() for p in parts if p.strip()]


def tokens(value: str) -> List[str]:
    """Whitespace-separated components of a value, keeping function calls together."""
    out, depth, current = [], 0, []  # type: ignore[var-annotated]
    for ch in value:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch.isspace() and depth <= 0:
            if current:
                out.append("".join(current))
                current = []
        else:
            current.append(ch)
    if current:
        out.append("".join(current))
    return out


def _combine(parents: Tuple[str, ...], selector: str) -> Tuple[str, ...]:
    own = split_list(selector)
    if not parents:
        return tuple(own[:MAX_SELECTORS])
    out = []  # type: List[str]
    for child in own:
        for parent in parents:
            out.append(child.replace("&", parent) if "&" in child else "%s %s" % (parent, child))
            if len(out) >= MAX_SELECTORS:
                return tuple(out)
    return tuple(out)


_MIXES = ("include", "extend", "mixin")  # statements that bring in declarations written somewhere else


def style_rules(root: Block) -> Iterator[StyleRule]:
    """Every block that carries declarations, in source order, with its selectors and at-rule context.

    Declarations written directly inside an at-rule that is nested in a style rule belong to
    that rule's selectors. ``@font-face``, ``@property`` and ``@theme`` blocks are reported
    with their at-rule name as selector (``@font-face``).
    """
    counter = [0]
    stack = [(root, (), (), 0)]  # type: List[Tuple[Block, Tuple[str, ...], Tuple[Tuple[str, str], ...], int]]
    while stack:
        block, selectors, context, depth = stack.pop()
        if block.kind == "rule":
            selectors = _combine(selectors, " ".join(block.prelude.split()))
        elif block.kind == "at":
            context = context + ((block.name, " ".join(block.prelude.split())),)
        own = selectors
        if block.kind == "at" and block.name in ("font-face", "property", "theme", "page", "font-feature-values"):
            own = ("@" + block.name,)
        applies = tuple((params, line) for name, params, line in block.statements if name == "apply")
        mixes = () if block.kind != "rule" else tuple(
            [params for name, params, _ in block.statements if name in _MIXES] + [child.prelude for child in block.children if child.kind == "at" and child.name in _MIXES])
        if own and (block.decls or applies or mixes):
            counter[0] += 1
            yield StyleRule(own, tuple(block.decls), block.line, context, counter[0], applies, mixes)
        if block.children and depth >= MAX_NESTING:
            raise ValueError("blocks nested deeper than %d levels" % MAX_NESTING)
        for child in reversed(block.children):
            stack.append((child, selectors, context, depth + 1))
