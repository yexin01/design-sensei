"""Just enough of JavaScript expressions to tell what a class or style attribute certainly says.

The contrast check must not merge the branches of ``cn(on ? "bg-black" : "bg-white")`` or guess
what ``style={styles.hero}`` holds. Every function here runs in linear time: it reads project
files nobody vetted.
"""

from __future__ import annotations

import re
from typing import Dict, Iterator, List, NamedTuple, Optional, Tuple

from ..htmlscan import Node

# attributes that put classes on an element; the bound ones hold an expression
BOUND_CLASS_ATTRS = (":class", "v-bind:class", "x-bind:class", "[ngclass]", "[class]", "ngclass")
CLASS_ATTRS = ("class", "classname", "class:list") + BOUND_CLASS_ATTRS

MAX_EXPRESSION = 20000  # characters; anything longer counts as unknown
MAX_NESTING = 12
_JOINERS = ("cn", "clsx", "classnames", "classNames", "cx", "twMerge", "twJoin")
_NOTHING = ("", "undefined", "null", "false", "true", '""', "''", "``")
_STRING = re.compile(r"""'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`(?:\\.|[^`\\])*`""", re.DOTALL)
_UNCLOSED = {quote: re.compile(quote + body, re.DOTALL) for quote, body in (("'", r"(?:\\.|[^'\\\n])*"), ('"', r'(?:\\.|[^"\\\n])*'), ("`", r"(?:\\.|[^`\\])*"))}
_QUOTE = re.compile("[\"'`]")
_HOLE = re.compile(r"\$\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}")
_MARK = re.compile(r"""["'`()\[\]{}?:,+&|]|/[/*]""")
_CALL = re.compile(r"^([A-Za-z_$][\w$]*)\s*\(")
_ARRAY_TAIL = re.compile(r"(?:\.\s*(?:filter\s*\(\s*Boolean\s*\)|join\s*\(\s*(?:\" \"|' ')\s*\))\s*)+$")
_IDENTIFIER = re.compile(r"^[A-Za-z_$][\w$]*$")
_NUMBER = re.compile(r"^-?(?:\d+(?:\.\d+)?|\.\d+)$")


class Classes(NamedTuple):
    definite: List[str]  # classes the element certainly has
    conditional: List[str]  # classes it has only sometimes
    opaque: bool  # part of the list is computed and cannot be read
    unread: List[str] = []  # the expressions that stand for such parts


def string_at(text: str, i: int, dead: Dict[str, int]) -> Optional["re.Match"]:
    """The string literal that opens at ``i``. Where one runs out unclosed, no later quote of its kind can close before
    that point either, so none is tried (``dead``): stray quotes are read once, not once from each of them."""
    quote = text[i]
    if i < dead.get(quote, 0):
        return None
    found = _STRING.match(text, i)
    if found is None:
        dead[quote] = _UNCLOSED[quote].match(text, i).end()  # type: ignore[union-attr]  # it begins with that quote
    return found


def strings_in(text: str) -> Iterator["re.Match"]:
    """The string literals of ``text``, as ``_STRING.finditer`` finds them."""
    dead = {}  # type: Dict[str, int]
    m = _QUOTE.search(text)
    while m:
        found = string_at(text, m.start(), dead)
        if found:
            yield found
        m = _QUOTE.search(text, found.end() if found else m.start() + 1)


def names_in(expr: str, depth: int = 0) -> str:
    """``expr`` without the text of its strings: the names it uses, those in ``${...}`` included."""
    out, last = [], 0
    for m in strings_in(expr):
        out.append(expr[last:m.start()])
        if m.group().startswith("`") and depth < MAX_NESTING:
            out.extend(names_in(hole, depth + 1) for hole in _HOLE.findall(m.group()))
        last = m.end()
    return " ".join(out + [expr[last:]])


def _marks(text: str):
    """(position, token, depth) of brackets and operators outside strings and comments, in order."""
    i, depth, n = 0, 0, len(text)
    dead = {}  # type: Dict[str, int]
    while i < n:
        m = _MARK.search(text, i)
        if not m:
            return
        token, i = m.group(0), m.start()
        if token in ('"', "'", "`"):
            string = string_at(text, i, dead)
            i = string.end() if string else i + 1
            continue
        if token == "//":
            end = text.find("\n", i)
            i = n if end < 0 else end
            continue
        if token == "/*":
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
            continue
        if token in ")]}":
            depth -= 1
        yield i, token, depth
        if token in "([{":
            depth += 1
        i += 1


def split_top(text: str, sep: str) -> List[str]:
    """Split at ``sep`` (one operator character) outside brackets, strings and comments."""
    parts, last = [], 0
    for i, token, depth in _marks(text):
        if token == sep and depth == 0:
            parts.append(text[last:i])
            last = i + 1
    parts.append(text[last:])
    return parts


def _enclosed(text: str, opening: str, closing: str) -> Optional[str]:
    """The inside of ``text`` when one ``opening``...``closing`` pair wraps all of it."""
    if not (text.startswith(opening) and text.endswith(closing)):
        return None
    for i, token, depth in _marks(text):
        if token == closing and depth == 0:
            return text[1:-1] if i == len(text) - 1 else None
    return None


def _operators(text: str) -> Tuple[List[int], List[int], List[int], List[int]]:
    """Top-level positions of ternary ``?``, its ``:``, ``&&`` and ``||``/``??``."""
    question, colon, both, either = [], [], [], []  # type: Tuple[List[int], List[int], List[int], List[int]]
    skip = -1
    for i, token, depth in _marks(text):
        if depth or i == skip:
            continue
        pair = text[i:i + 2]
        if token == "?":
            if pair == "??":
                either.append(i)
                skip = i + 1
            elif pair != "?.":
                question.append(i)
        elif token == ":":
            colon.append(i)
        elif pair in ("&&", "||"):
            (both if pair == "&&" else either).append(i)
            skip = i + 1
    return question, colon, both, either


class _Reader(object):
    def __init__(self) -> None:
        self.definite = []  # type: List[str]
        self.conditional = []  # type: List[str]
        self.opaque = False
        self.unread = []  # type: List[str]

    def words(self, text: str, conditional: bool) -> None:
        (self.conditional if conditional else self.definite).extend(text.split())

    def literal_parts(self, body: str, conditional: bool, depth: int) -> None:
        """A template literal body: the text is certain, each ``${...}`` hole is read on its own."""
        pieces = _HOLE.split(body)
        for index, piece in enumerate(pieces):
            if index % 2:
                self.read(piece, True, depth + 1)
                continue
            words = piece.split()
            glued = []  # type: List[str]  # "bg-" next to a hole is only part of a class name
            if words and index > 0 and not piece[0].isspace():
                glued.append(words.pop(0))
            if words and index < len(pieces) - 1 and not piece[-1].isspace():
                glued.append(words.pop())
            for word in glued:
                self.opaque = True
                for prefix in ("bg-", "text-"):
                    if word.startswith(prefix):
                        self.conditional.append(prefix + "?")
            (self.conditional if conditional else self.definite).extend(words)

    def read(self, expr: str, conditional: bool = False, depth: int = 0) -> None:
        expr = expr.strip()
        if expr in _NOTHING:
            return
        if depth > MAX_NESTING or len(expr) > MAX_EXPRESSION:
            self.opaque = True
            return
        string = _STRING.match(expr)
        if string and string.end() == len(expr):
            if expr[0] == "`":
                self.literal_parts(expr[1:-1], conditional, depth)
            else:
                self.words(expr[1:-1], conditional)
            return
        inner = _enclosed(expr, "(", ")")
        if inner is not None:
            self.read(inner, conditional, depth + 1)
            return
        question, colon, both, either = _operators(expr)
        if question:
            nested, split = 0, -1
            marks = sorted([(i, "?") for i in question[1:]] + [(i, ":") for i in colon if i > question[0]])
            for i, token in marks:
                if token == "?":
                    nested += 1
                elif nested:
                    nested -= 1
                else:
                    split = i
                    break
            if split > 0:
                self.read(expr[question[0] + 1:split], True, depth + 1)
                self.read(expr[split + 1:], True, depth + 1)
                return
        if either:
            last = 0
            for i in either + [len(expr)]:
                self.read(expr[last:i], True, depth + 1)
                last = i + 2
            return
        if both:
            self.read(expr[both[-1] + 2:], True, depth + 1)
            return
        added = split_top(expr, "+")
        if len(added) > 1:
            for part in added:
                text = part.strip()
                piece = _STRING.match(text)
                if piece and piece.end() == len(text):
                    for word in text[1:-1].split():
                        if word.startswith(("bg-", "text-")) and word.endswith(("-", "[")):
                            self.conditional.append(word.split("-")[0] + "-?")
                self.read(part, conditional, depth + 1)
            return
        call = _CALL.match(expr)
        if call and call.group(1) in _JOINERS:
            args = _enclosed(expr[call.end() - 1:], "(", ")")
            if args is not None:
                for part in split_top(args, ","):
                    self.read(part, conditional, depth + 1)
                return
        tail = _ARRAY_TAIL.search(expr)
        items = _enclosed(expr[:tail.start()].rstrip() if tail else expr, "[", "]")
        if items is not None:
            for part in split_top(items, ","):
                self.read(part, conditional, depth + 1)
            return
        entries = object_entries(expr)
        if entries is not None:
            for key, value in entries:
                if key is None:
                    self.opaque = True
                else:
                    self.words(key, conditional or value != "true")
            return
        # a variable, a member, an unknown call: whatever strings it mentions are only possibilities
        self.opaque = True
        self.unread.append(expr)
        for m in strings_in(expr):
            self.conditional.extend(m.group(0)[1:-1].split())


def object_entries(expr: str) -> Optional[List[Tuple[Optional[str], str]]]:
    """``(key, value source)`` of an object literal; key None for a spread or computed key. None: not an object."""
    if len(expr) > MAX_EXPRESSION:
        return None
    inner = _enclosed(expr.strip(), "{", "}")
    if inner is None:
        return None
    out = []  # type: List[Tuple[Optional[str], str]]
    for entry in split_top(inner, ","):
        entry = entry.strip()
        while entry.startswith(("/*", "//")):
            end = entry.find("*/" if entry.startswith("/*") else "\n", 2)
            entry = "" if end < 0 else entry[end + 2 if entry.startswith("/*") else end + 1:].strip()
        if not entry:
            continue
        pair = split_top(entry, ":")
        key, value = pair[0].strip(), ":".join(pair[1:]).strip()
        if key.startswith(("...", "[")):
            out.append((None, entry))
            continue
        if key[:1] in "\"'" and key[-1:] == key[:1]:
            key = key[1:-1]
        elif len(pair) == 1 and not _IDENTIFIER.match(key):
            out.append((None, entry))
            continue
        out.append((key, value if len(pair) > 1 else key))
    return out


def literal_value(source: str) -> Optional[Tuple[str, bool]]:
    """``(text, is_number)`` for a quoted string without holes or a plain number; None when it is computed."""
    text = source.strip()
    if _NUMBER.match(text):
        return text, True
    m = _STRING.match(text)
    if m and m.end() == len(text) and not (text[0] == "`" and "${" in text):
        return text[1:-1], False
    return None


def classes_of(node: Node) -> Classes:
    """What the class attributes of ``node`` certainly and possibly put on it."""
    reader = _Reader()
    for attr in node.attrs:
        low = attr.name.lower()
        if low.startswith("class:") and low != "class:list":  # Svelte class:name={condition}
            reader.conditional.append(attr.name[6:])
            continue
        if low.startswith("[class.") and low.endswith("]"):  # Angular [class.name]="condition"
            reader.conditional.append(attr.name[7:-1])
            continue
        if low not in CLASS_ATTRS:
            continue
        value = attr.value or ""
        if attr.kind == "str" and low not in BOUND_CLASS_ATTRS:
            if "{%" in value or "<%" in value or "<?" in value:  # a server template: any part may be skipped
                reader.words(re.sub(r"\{[{%][^{}]*[%}]\}|<[%?][^<>]*[%?]>", " ", value), True)
                reader.opaque = True
            else:
                reader.literal_parts(re.sub(r"\{\{([^{}]*)\}\}|\{([^{}]*)\}", lambda m: "${%s}" % (m.group(1) or m.group(2) or ""), value), False, 0)
        else:
            reader.read(value)
    if any(a.kind == "spread" or a.name == "v-bind" for a in node.attrs):
        reader.opaque = True
    return Classes(reader.definite, reader.conditional, reader.opaque, reader.unread)
