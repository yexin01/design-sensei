"""A tolerant scanner for HTML, JSX/TSX, Vue, Svelte and Astro (standard library only).

``scan(text, dialect)`` returns a :class:`Scan`: the element tree with attributes and
line numbers, comments, inline scripts and styles, string and template literals, import
specifiers, and the *masked code* (the JavaScript with comments, string contents and
markup blanked out), so that a word in a comment or in page copy is never mistaken for
code. It never raises on broken input; it just sees less.

Dialects: ``html``, ``vue``, ``svelte``, ``astro`` (markup first), ``jsx`` (JavaScript
with JSX), ``js`` (JavaScript or TypeScript without JSX).
"""

from __future__ import annotations

import re
from typing import Iterator, List, NamedTuple, Optional, Tuple

from .cssscan import Lines

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr", "!doctype"}
RAW_TEXT = ("script", "style", "textarea", "title")
# opening one of these closes a still-open sibling of the listed names (HTML implied end tags)
IMPLIED_END = {"li": ("li",), "p": ("p",), "tr": ("tr", "td", "th"), "td": ("td", "th"), "th": ("td", "th"), "option": ("option",), "dt": ("dt", "dd"), "dd": ("dt", "dd")}
CLOSES_P = {"address", "article", "aside", "blockquote", "div", "dl", "fieldset", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6",
            "header", "hr", "main", "nav", "ol", "p", "pre", "section", "table", "ul"}
MAX_DEPTH = 120
MAX_FAILURES = 64  # failed attempts per file before "<" is only an operator and "{" in markup only text
LONG_LINE = 2000  # a literal that fails to close within this many characters counts against MAX_FAILURES too
MAX_HTML_DEPTH = 200  # deeper (usually unclosed) markup is flattened

_NAME = re.compile(r"[A-Za-z_$][\w$.:-]*")
_HTML_NAME = re.compile(r"[A-Za-z][^\s/>\"'=<{}]*")
_ATTR_NAME = re.compile(r"[^\s/=>\"'<{}]+")
_SERVER_TAG = re.compile(r"\{\{[^{}]*\}\}|\{%.*?%\}|<%.*?%>|<\?.*?\?>", re.DOTALL)
_WS = re.compile(r"\s*")
_CODE_SIGNIFICANT = re.compile(r"""["'`{}/<]""")
_JS_STRING = {'"': re.compile(r'"(?:\\.|[^"\\\n])*"', re.DOTALL), "'": re.compile(r"'(?:\\.|[^'\\\n])*'", re.DOTALL)}
_JS_UNCLOSED = {'"': re.compile(r'"(?:\\.|[^"\\\n])*', re.DOTALL), "'": re.compile(r"'(?:\\.|[^'\\\n])*", re.DOTALL)}
_REGEX_LITERAL = re.compile(r"/(?![*/\s])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/[a-z]*")
_JSX_CHILD = re.compile(r"[<{]")
_JSX_CLOSE = re.compile(r"</\s*([\w$.:-]*)\s*>")
_TEMPLATE_PART = re.compile(r"`|\$\{|\\.", re.DOTALL)
# what a hole of a template is called: ${name}, ${theme.name}, ${(props) => props.theme.name}, ${name("md")} or ${name`...`}
_HOLE_NAME = re.compile(r"\s*(?:(?:\([^()]*\)|[\w$]+)\s*=>\s*)?([A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*)\s*(?:[(`].*)?\Z", re.DOTALL)
_ASSIGNED = re.compile(r"\b([A-Za-z_$][\w$]*)\s*(?::[^=;`]{0,80})?=\s*\Z")
_TEMPLATE_TAG = re.compile(r"((?:\bstyled(?:\.\w+|\([^()`]*\))(?:\.attrs\([^`]*?\))?(?:<[^`<>]*>)?)|\bcss|\bkeyframes|\bcreateGlobalStyle|\binjectGlobal)\s*$")
_IMPORT_PREFIX = re.compile(r"(?:\bfrom|\bimport|\brequire\s*\(|\bimport\s*\()\s*$")
_EXPR_WORDS = {"return", "yield", "default", "case", "else", "do", "in", "of", "typeof", "delete", "void", "throw", "await", "export"}
_LAST_WORD = re.compile(r"[A-Za-z_$][\w$]*$")


def _past_space(text: str, i: int) -> int:
    return _WS.match(text, i).end()  # type: ignore[union-attr]  # nothing at all matches too


class Attr(NamedTuple):
    name: str
    value: Optional[str]  # None for a bare boolean attribute
    kind: str  # "str", "expr", "bool" or "spread"
    line: int


class Node(object):
    __slots__ = ("name", "lname", "attrs", "line", "parent", "children", "texts", "exprs", "self_closing", "in_svg", "_index")

    def __init__(self, name: str, line: int, parent: Optional["Node"]):
        self.name = name
        self.lname = name.lower()
        self.attrs = []  # type: List[Attr]
        self.line = line
        self.parent = parent
        self.children = []  # type: List[Node]
        self.texts: List[Tuple[str, int]] = []
        self.exprs: List[Tuple[str, int]] = []
        self.self_closing = False
        self.in_svg = self.lname == "svg" or (parent is not None and parent.in_svg)  # type: bool
        self._index = None

    # -- attributes ----------------------------------------------------------
    def _map(self):
        if self._index is None:
            index = {}
            for attr in self.attrs:
                if attr.kind != "spread":
                    index.setdefault(attr.name.lower(), attr)
            self._index = index
        return self._index

    def attr(self, *names: str) -> Optional[Attr]:
        """The first attribute present among ``names`` (case-insensitive); ``:x``, ``[x]``, ``[attr.x]``, ``bind:x``,
        ``v-bind:x`` and ``x-bind:x`` count as ``x``."""
        index = self._map()
        for name in names:
            low = name.lower()
            for key in (low, ":" + low, "[" + low + "]", "[attr." + low + "]", "v-bind:" + low, "x-bind:" + low, "bind:" + low):
                if key in index:
                    return index[key]
        return None

    def has(self, *names: str) -> bool:
        return self.attr(*names) is not None

    def static(self, *names: str) -> Optional[str]:
        """The literal value of an attribute, or None when it is absent or computed."""
        found = self.attr(*names)
        if found is None or found.kind != "str":
            return None
        value = found.value or ""
        return None if "{{" in value or (value.startswith("{") and value.endswith("}")) else value

    @property
    def spread(self) -> bool:
        return any(a.kind == "spread" or a.name == "v-bind" for a in self.attrs)

    def ancestors(self) -> Iterator["Node"]:
        node = self.parent
        while node is not None:
            yield node
            node = node.parent

    def descendants(self) -> Iterator["Node"]:
        stack = list(reversed(self.children))
        while stack:
            node = stack.pop()
            yield node
            stack.extend(reversed(node.children))

    def text(self) -> str:
        """All literal text below this element, whitespace collapsed."""
        parts = [t for t, _ in self.texts]
        for child in self.descendants():
            parts.extend(t for t, _ in child.texts)
        return " ".join(" ".join(parts).split())


class Template(NamedTuple):
    line: int
    tag: str  # "styled.button", "css", "keyframes"...; "" for an ordinary string
    content: str  # with ``var(--js-expr)`` for each ${...}, and in a tagged one ``var(--js-expr-theme-name)`` for ${theme.name}
    assigned: str  # the variable it is the value of


class Scan(object):
    def __init__(self) -> None:
        self.nodes = []  # type: List[Node]  # document order
        self.comments: List[Tuple[int, str]] = []
        self.scripts: List[Tuple[int, str, dict]] = []
        self.styles: List[Tuple[int, str, dict]] = []
        self.strings: List[Tuple[int, int, str]] = []  # (offset, line, value) of JS string literals
        self.templates: List[Template] = []
        self.imports: List[Tuple[str, int]] = []
        self.code = ""  # masked JavaScript of all scripts, line structure not guaranteed across blocks
        self.code_blocks = []  # type: List[Tuple[int, str]]  # (first line, masked code)
        self.has_doctype = False

    def find(self, *names: str) -> Iterator[Node]:
        wanted = {n.lower() for n in names}
        return (n for n in self.nodes if n.lname in wanted)


class _Js(object):
    """Lexes JavaScript (optionally with JSX) starting at any offset of ``text``."""

    def __init__(self, text: str, scan_result: Scan, lines: Lines, jsx: bool, base: int = 0):
        self.text = text
        self.out = scan_result
        self.lines = lines
        self.jsx = jsx
        self.spans = []  # type: List[Tuple[int, int]]  # offsets that are real code
        self.failed = set()  # type: set
        self.unmatched = set()  # type: set  # "{" offsets known never to close
        self.unclosed_braces = 0
        self.unclosed = {"/": 0, '"': 0, "'": 0}  # literals of each kind that scanned a long line and failed
        self.base = base  # offset of self.text inside the file, for unique string offsets

    def comment(self, start: int) -> int:
        text = self.text
        if text.startswith("//", start):
            end = text.find("\n", start)
            end = len(text) if end < 0 else end
            body = text[start + 2:end]
        else:
            end = text.find("*/", start + 2)
            body = text[start + 2:len(text) if end < 0 else end]
            end = len(text) if end < 0 else end + 2
        self.out.comments.append((self.lines.at(start), body))
        return end

    @staticmethod
    def expression_position(last: str) -> bool:
        if not last:
            return True
        c = last[-1]
        if c.isalnum() or c in "_$":
            m = _LAST_WORD.search(last)
            return m is not None and m.group(0) in _EXPR_WORDS
        return c not in ")]\"'`."

    def code(self, pos: int, until_brace: bool, parent: Optional[Node], depth: int = 0) -> Optional[int]:
        """Lex code from ``pos``; with ``until_brace`` stop after the matching ``}`` (None if there is none)."""
        text, n = self.text, len(self.text)
        if until_brace and pos - 1 in self.unmatched:
            return None
        opened, i, last = [], pos, "{" if until_brace else ""  # type: Tuple[List[int], int, str]
        while i < n:
            m = _CODE_SIGNIFICANT.search(text, i)
            stop = m.start() if m else n
            if stop > i:
                self.spans.append((i, stop))
                segment = text[i:stop].rstrip()
                if segment:
                    last = segment[-24:]
            if not m:
                break
            ch, i = m.group(0), stop
            if ch == "/":
                if text.startswith("//", i) or text.startswith("/*", i):
                    i = self.comment(i)
                    continue
                if self.expression_position(last):
                    rm = self.literal(_REGEX_LITERAL, "/", i)
                    if rm:
                        i, last = rm.end(), ")"
                        continue
                self.spans.append((i, i + 1))
                last, i = "/", i + 1
            elif ch in "\"'":
                sm = self.literal(_JS_STRING[ch], ch, i)
                if sm:
                    self.string(i, sm.group(0)[1:-1])
                    self.spans.append((i, i + 1))
                    self.spans.append((sm.end() - 1, sm.end()))
                    i, last = sm.end(), ")"
                else:
                    last, i = ch, i + 1
            elif ch == "`":
                i = self.template(i, parent, depth)
                last = ")"
            elif ch == "{":
                if until_brace and i in self.unmatched:  # it never closes, so neither does the one around it
                    break
                opened.append(i)
                self.spans.append((i, i + 1))
                last, i = "{", i + 1
            elif ch == "}":
                if opened:
                    opened.pop()
                elif until_brace:
                    return i + 1
                self.spans.append((i, i + 1))
                last, i = "}", i + 1
            else:  # "<"
                if self.jsx and self.expression_position(last) and (text.startswith("<>", i) or _NAME.match(text, i + 1)):
                    end = self.element(i, parent, depth)
                    if end is not None:
                        i, last = end, ")"
                        continue
                self.spans.append((i, i + 1))
                last, i = "<", i + 1
        if not until_brace:
            return n
        self.unmatched.update(opened)  # reading from any of them would run to the end again
        self.unmatched.add(pos - 1)
        return None

    def literal(self, pattern: "re.Pattern", kind: str, pos: int) -> Optional["re.Match"]:
        """``pattern`` at ``pos``. Failing costs the rest of the line, so a file that keeps failing on long lines
        (hostile or broken) stops being read for that kind of literal."""
        if self.unclosed[kind] >= MAX_FAILURES:
            return None
        found = pattern.match(self.text, pos)
        if found is None:
            end = self.text.find("\n", pos, pos + LONG_LINE)
            if end < 0 and len(self.text) - pos >= LONG_LINE:
                self.unclosed[kind] += 1
        return found

    def string(self, offset: int, value: str) -> None:
        line = self.lines.at(offset)
        self.out.strings.append((self.base + offset, line, value))
        if _IMPORT_PREFIX.search(self.text[max(0, offset - 40):offset]):
            self.out.imports.append((value, line))

    def template(self, pos: int, parent: Optional[Node], depth: int) -> int:
        text = self.text
        before = text[max(0, pos - 200):pos]
        tag = _TEMPLATE_TAG.search(before)
        chunks, i = [], pos + 1
        while True:
            m = _TEMPLATE_PART.search(text, i)
            if not m:
                chunks.append(text[i:])
                i = len(text)
                break
            chunks.append(text[i:m.start()])
            if m.group(0) == "`":
                i = m.end()
                break
            if m.group(0) == "${":
                end = self.code(m.end(), True, parent, depth + 1) if depth < MAX_DEPTH else None
                if end is None:
                    i = len(text)
                    break
                name = _HOLE_NAME.match(text[m.end():end - 1]) if tag else None
                chunks.append("var(--js-expr%s)" % ("-" + name.group(1).replace(".", "-") if name else "") + "\n" * text.count("\n", m.start(), end))
                i = end
            else:
                chunks.append(m.group(0))
                i = m.end()
        content = "".join(chunks)
        line = self.lines.at(pos)
        assigned = _ASSIGNED.search(before[:tag.start(1)] if tag else before)
        self.out.templates.append(Template(line, tag.group(1) if tag else "", content, assigned.group(1) if assigned else ""))
        self.out.strings.append((self.base + pos, line, content))
        return i

    # -- JSX -------------------------------------------------------------------
    def _snapshot(self):
        o = self.out
        return len(o.nodes), len(o.comments), len(o.strings), len(o.templates), len(o.imports), len(self.spans)

    def _rollback(self, snap, parent: Optional[Node], children: int) -> None:
        o = self.out
        del o.nodes[snap[0]:], o.comments[snap[1]:], o.strings[snap[2]:], o.templates[snap[3]:], o.imports[snap[4]:], self.spans[snap[5]:]
        if parent is not None:
            del parent.children[children:]

    def braced(self, pos: int, parent: Optional[Node]) -> Optional[int]:
        """The end of the ``{...}`` at ``pos``; None (and no side effects) when it never closes."""
        if pos in self.unmatched or self.unclosed_braces >= MAX_FAILURES:
            return None
        snap = self._snapshot()
        siblings = len(parent.children) if parent is not None else 0
        end = self.code(pos + 1, True, parent)
        if end is None:
            self._rollback(snap, parent, siblings)
            self.unclosed_braces += 1
        return end

    def element(self, pos: int, parent: Optional[Node], depth: int) -> Optional[int]:
        """Parse a JSX element at ``pos``; None (and no side effects) if it is not one."""
        if pos in self.failed or depth >= MAX_DEPTH or len(self.failed) >= MAX_FAILURES:
            return None
        snap = self._snapshot()
        siblings = len(parent.children) if parent is not None else 0
        end = self._element(pos, parent, depth)
        if end is None:
            self._rollback(snap, parent, siblings)
            self.failed.add(pos)
        return end

    def _element(self, pos: int, parent: Optional[Node], depth: int) -> Optional[int]:
        text, n = self.text, len(self.text)
        if text.startswith("<>", pos):
            node = self._new("", pos, parent)
            return self._children(pos + 2, node, depth)
        m = _NAME.match(text, pos + 1)
        if not m:
            return None
        name, i = m.group(0), m.end()
        if i < n and text[i] == "<":  # type arguments: <Select<string> ...>
            level = 0
            while i < n:
                level += {"<": 1, ">": -1}.get(text[i], 0)
                i += 1
                if level == 0:
                    break
        if i >= n or not (text[i].isspace() or text[i] in "/>{"):
            return None
        node = self._new(name, pos, parent)
        while i < n:
            i = _past_space(text, i)
            if i >= n:
                return None
            ch = text[i]
            if ch == ">":
                if text.find("</%s" % name, i + 1) < 0:  # e.g. a TypeScript generic: <T>(value: T) => ...
                    return None
                return self._children(i + 1, node, depth)
            if text.startswith("/>", i):
                node.self_closing = True
                return i + 2
            if text.startswith("/*", i) or text.startswith("//", i):
                i = self.comment(i)
                continue
            if ch == "{":
                end = self.code(i + 1, True, node, depth + 1)
                if end is None:
                    return None
                node.attrs.append(Attr("...", text[i + 1:end - 1], "spread", self.lines.at(i)))
                i = end
                continue
            am = _ATTR_NAME.match(text, i)
            if not am:
                return None
            attr_name, line = am.group(0), self.lines.at(i)
            i = _past_space(text, am.end())
            if i < n and text[i] == "=":
                i = _past_space(text, i + 1)
                if i >= n:
                    return None
                if text[i] in "\"'":
                    close = text.find(text[i], i + 1)
                    if close < 0:
                        return None
                    node.attrs.append(Attr(attr_name, text[i + 1:close], "str", line))
                    self.out.strings.append((self.base + i, self.lines.at(i), text[i + 1:close]))
                    i = close + 1
                elif text[i] == "{":
                    end = self.code(i + 1, True, node, depth + 1)
                    if end is None:
                        return None
                    node.attrs.append(Attr(attr_name, text[i + 1:end - 1], "expr", line))
                    i = end
                else:
                    return None
            else:
                node.attrs.append(Attr(attr_name, None, "bool", line))
        return None

    def _new(self, name: str, pos: int, parent: Optional[Node]) -> Node:
        node = Node(name, self.lines.at(pos), parent)
        self.out.nodes.append(node)
        if parent is not None:
            parent.children.append(node)
        return node

    def _text(self, node: Node, start: int, end: int) -> None:
        chunk = self.text[start:end]
        if chunk.strip():
            node.texts.append((chunk, self.lines.at(start + len(chunk) - len(chunk.lstrip()))))

    def _children(self, i: int, node: Node, depth: int) -> Optional[int]:
        text = self.text
        while True:
            m = _JSX_CHILD.search(text, i)
            if not m:
                return None
            self._text(node, i, m.start())
            i = m.start()
            if m.group(0) == "{":
                end = self.code(i + 1, True, node, depth + 1)
                if end is None:
                    return None
                inner = text[i + 1:end - 1]
                if re.sub(r"/\*.*?\*/|//[^\n]*", "", inner, flags=re.DOTALL).strip():
                    node.exprs.append((inner, self.lines.at(i)))
                i = end
            elif text.startswith("</", i):
                close = _JSX_CLOSE.match(text, i)
                return close.end() if close and close.group(1) == node.name else None
            else:
                end = self.element(i, node, depth + 1) if (text.startswith("<>", i) or _NAME.match(text, i + 1)) else None
                i = i + 1 if end is None else end

    def masked(self) -> str:
        """The code only; everything else blanked, newlines kept."""
        out, last = [], 0
        for a, b in sorted(self.spans):
            if b <= last:
                continue
            a = max(a, last)
            out.append(re.sub(r"[^\n]", " ", self.text[last:a]))
            out.append(self.text[a:b])
            last = b
        out.append(re.sub(r"[^\n]", " ", self.text[last:]))
        return "".join(out)


def scan_js(text: str, out: Scan, first_line: int = 1, jsx: bool = False, base: int = 0) -> None:
    lexer = _Js(text, out, Lines(text, first_line), jsx, base)
    lexer.code(0, False, None)
    out.code_blocks.append((first_line, lexer.masked()))


class _Markup(object):
    def __init__(self, text: str, dialect: str, out: Scan):
        self.text, self.dialect, self.out = text, dialect, out
        self.lines = Lines(text)
        self.braces = dialect in ("svelte", "astro")
        self.js = _Js(text, out, self.lines, jsx=dialect == "astro")

    def run(self) -> None:
        text, n = self.text, len(self.text)
        significant = re.compile(r"<|\{\{" if self.dialect == "vue" else r"<|\{" if self.braces else r"<")
        stack = []  # type: List[Node]
        i = 0
        if self.dialect == "astro":
            fm = re.match(r"\s*---[ \t]*\n(.*?)\n---", text, re.DOTALL)
            if fm:
                first = self.lines.at(fm.start(1))
                self.out.scripts.append((first, fm.group(1), {"frontmatter": ""}))
                scan_js(fm.group(1), self.out, first, base=fm.start(1))
                i = fm.end()
        while i < n:
            m = significant.search(text, i)
            start = m.start() if m else n
            if stack:
                self.js._text(stack[-1], i, start)
            if not m:
                break
            i = start
            token = m.group(0)
            if token == "{{":
                end = text.find("}}", i + 2)
                end = n if end < 0 else end
                if stack:
                    stack[-1].exprs.append((text[i + 2:end], self.lines.at(i)))
                i = end + 2
            elif token == "{":
                i = self.brace(i, stack[-1] if stack else None)
            elif text.startswith("<!--", i):
                end = text.find("-->", i + 4)
                self.out.comments.append((self.lines.at(i), text[i + 4:n if end < 0 else end]))
                i = n if end < 0 else end + 3
            elif text.startswith("<!", i) or text.startswith("<?", i):
                if text[i:i + 9].lower() == "<!doctype":
                    self.out.has_doctype = True
                end = text.find(">", i)
                i = n if end < 0 else end + 1
            elif text.startswith("</", i):
                end = text.find(">", i)
                name = text[i + 2:n if end < 0 else end].strip().lower()
                for k in range(len(stack) - 1, -1, -1):
                    if stack[k].lname == name:
                        del stack[k:]
                        break
                i = n if end < 0 else end + 1
            else:
                nm = _HTML_NAME.match(text, i + 1)
                if not nm:
                    if stack:
                        stack[-1].texts.append(("<", self.lines.at(i)))
                    i += 1
                    continue
                i = self.tag(i, nm, stack)

    def brace(self, i: int, parent: Optional[Node]) -> int:
        """A ``{...}`` expression or block tag in Svelte/Astro text."""
        text = self.text
        if self.dialect == "svelte" and text[i + 1:i + 2] in ("#", "/", ":", "@"):
            level, j = 0, i
            dead = {'"': 0, "'": 0}  # no quote before this can close: a string ran out unclosed there
            while j < len(text):
                if text[j] in "\"'" and j >= dead[text[j]]:
                    sm = _JS_STRING[text[j]].match(text, j)
                    if sm:
                        j = sm.end()
                        continue
                    dead[text[j]] = _JS_UNCLOSED[text[j]].match(text, j).end()  # type: ignore[union-attr]  # it begins with that quote
                level += {"{": 1, "}": -1}.get(text[j], 0)
                j += 1
                if level == 0:
                    break
            if text[i + 1:i + 2] == "@" and parent is not None:
                parent.exprs.append((text[i + 1:j - 1], self.lines.at(i)))
            return j
        end = self.js.braced(i, parent)
        if end is None:
            return i + 1
        inner = text[i + 1:end - 1]
        if parent is not None and re.sub(r"/\*.*?\*/", "", inner, flags=re.DOTALL).strip():
            parent.exprs.append((inner, self.lines.at(i)))
        return end

    def tag(self, i: int, nm: "re.Match[str]", stack: List[Node]) -> int:
        text, n = self.text, len(self.text)
        name = nm.group(0)
        low = name.lower()
        closes = IMPLIED_END.get(low)
        if closes and stack and stack[-1].lname in closes:
            stack.pop()
        if low in CLOSES_P and stack and stack[-1].lname == "p":
            stack.pop()
        node = Node(name, self.lines.at(i), stack[-1] if stack else None)
        if stack:
            stack[-1].children.append(node)
        self.out.nodes.append(node)
        i = nm.end()
        closed = False
        while i < n:
            i = _past_space(text, i)
            if i >= n:
                break
            if text[i] == ">":
                i += 1
                break
            if text.startswith("/>", i):
                node.self_closing, closed = True, True
                i += 2
                break
            if text[i] == "<" and not text.startswith(("<%", "<?"), i):  # unterminated tag
                break
            if text[i] == "{" and self.braces:
                end = self.js.braced(i, node)
                if end is None:
                    i += 1
                    continue
                inner = text[i + 1:end - 1].strip()
                if inner.startswith("..."):
                    node.attrs.append(Attr("...", inner, "spread", self.lines.at(i)))
                else:  # shorthand {name}
                    node.attrs.append(Attr(inner, inner, "expr", self.lines.at(i)))
                i = end
                continue
            server = None if self.braces else _SERVER_TAG.match(text, i)
            if server:  # {{ attrs }} or <% if %> in a tag may write any attribute
                node.attrs.append(Attr("...", server.group(0), "spread", self.lines.at(i)))
                i = server.end()
                continue
            am = _ATTR_NAME.match(text, i)
            if not am:
                i += 1
                continue
            attr_name, line = am.group(0), self.lines.at(i)
            i = _past_space(text, am.end())
            if i < n and text[i] == "=":
                i = _past_space(text, i + 1)
                if i < n and text[i] in "\"'":
                    close = text.find(text[i], i + 1)
                    close = n if close < 0 else close
                    value = text[i + 1:close]
                    kind = "expr" if attr_name.startswith((":", "@", "v-", "#", "[", "(", "x-bind:")) else "str"
                    node.attrs.append(Attr(attr_name, value, kind, line))
                    i = close + 1
                elif i < n and text[i] == "{" and self.braces:
                    end = self.js.code(i + 1, True, node)
                    end = n if end is None else end
                    node.attrs.append(Attr(attr_name, text[i + 1:end - 1], "expr", line))
                    i = end
                else:
                    um = re.compile(r"[^\s>]*").match(text, i)
                    value = um.group(0) if um else ""
                    node.attrs.append(Attr(attr_name, value, "str", line))
                    i += len(value)
            else:
                node.attrs.append(Attr(attr_name, None, "bool", line))
        if low in RAW_TEXT and not closed:
            return self.raw(node, i)
        if not closed and low not in VOID and len(stack) < MAX_HTML_DEPTH:
            stack.append(node)
        return i

    def raw(self, node: Node, i: int) -> int:
        text = self.text
        m = re.compile(r"</%s\s*>" % node.lname, re.IGNORECASE).search(text, i)
        end = m.start() if m else len(text)
        content = text[i:end]
        line = self.lines.at(i)
        attrs = {a.name.lower(): a.value or "" for a in node.attrs}
        if node.lname == "script":
            self.out.scripts.append((line, content, attrs))
            kind = attrs.get("type", "").lower()
            if kind in ("", "module", "text/javascript", "text/babel", "application/javascript") or kind.startswith("text/typescript"):
                scan_js(content, self.out, line, jsx=kind == "text/babel", base=i)
        elif node.lname == "style":
            self.out.styles.append((line, content, attrs))
        elif content.strip():
            node.texts.append((content, line))
        return m.end() if m else len(text)


def scan(text: str, dialect: str) -> Scan:
    out = Scan()
    if dialect in ("js", "jsx"):
        scan_js(text, out, jsx=dialect == "jsx")
    else:
        markup = _Markup(text, dialect, out)
        markup.run()
        if markup.js.spans:  # expressions inside the template
            out.code_blocks.append((1, markup.js.masked()))
    out.code = "\n".join(block for _, block in out.code_blocks)
    return out
