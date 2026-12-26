"""A strict, dependency-free parser for the YAML subset used by Design Sensei.

Why this exists: the Python standard library has no YAML parser and the tooling
must run on a stock Python 3 without ``pip install``. Catalog files are written
in a deliberately small, unambiguous dialect, and this module parses exactly that
dialect and *rejects everything else loudly* instead of guessing.

Supported:
  * block mappings and block sequences (nested, including ``- key: value`` items)
  * plain, single-quoted and double-quoted scalars
  * ``|`` and ``>`` block scalars with ``-``/``+`` chomping indicators
  * single-line flow sequences ``[a, b]`` and flow mappings ``{a: 1}``
  * ``#`` comments, one optional leading ``---``

Rejected with a ``YamlError`` (never silently mis-parsed):
  * tabs in indentation or in plain scalars, duplicate keys, anchors/aliases/tags,
    multiple documents, multi-line flow collections or quoted scalars, complex keys
  * plain scalars whose type differs between YAML 1.1 and 1.2 parsers (for example
    ``yes``/``no``/``on``/``off``, ``0123``, ``1e3``, ``2026-10-09``, ``1:30``).
    Quote them. Everything this parser accepts therefore loads identically with
    PyYAML, which the test-suite cross-checks when PyYAML is installed.
  * control characters, the line separators U+0085/U+2028/U+2029 (write them as
    escapes in a double-quoted scalar) and nesting deeper than ``MAX_DEPTH``

Every rejected input raises ``YamlError`` and nothing else: callers can rely on
catching that one exception (``load`` additionally raises ``OSError`` for files
that cannot be opened).
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple


class YamlError(ValueError):
    """Raised for malformed or unsupported YAML, with a source location."""

    def __init__(self, message: str, line: Optional[int] = None, source: Optional[str] = None):
        self.message = message
        self.line = line
        self.source = source
        where = ""
        if source and line:
            where = "%s:%d: " % (source, line)
        elif source:
            where = "%s: " % source
        elif line:
            where = "line %d: " % line
        super().__init__(where + message)


MAX_DEPTH = 100  # nesting levels of block and flow collections
MAX_INT_DIGITS = 4000  # below Python's own int/str conversion limit, so the outcome does not depend on the version

# Canonical forms this parser converts to numbers (the same value in YAML 1.1 and 1.2).
_INT_RE = re.compile(r"^[-+]?(0|[1-9][0-9]*)$")
_FLOAT_RE = re.compile(r"^[-+]?[0-9]+\.[0-9]+(?:[eE][-+][0-9]+)?$")
_INF_RE = re.compile(r"^[-+]?\.(?:inf|Inf|INF)$")
_NAN_RE = re.compile(r"^\.(?:nan|NaN|NAN)$")
# 1.5e3 is a string for YAML 1.1 and a float for YAML 1.2.
_UNSIGNED_EXPONENT_RE = re.compile(r"^[-+]?(?:[0-9]+\.[0-9]*|\.[0-9]+)[eE][0-9]+$")
# Forms another parser would turn into numbers (PyYAML is YAML 1.1, ``0o17`` and ``-.5`` are numbers in YAML 1.2)
# that are not canonical above.
_OTHER_INT_RE = re.compile(
    r"^(?:[-+]?0b[0-1_]+|[-+]?0[0-7_]+|[-+]?0o[0-7_]+|[-+]?(?:0|[1-9][0-9_]*)|[-+]?0x[0-9a-fA-F_]+"
    r"|[-+]?[1-9][0-9_]*(?::[0-5]?[0-9])+)$"
)
_OTHER_FLOAT_RE = re.compile(
    r"^(?:[-+]?(?:[0-9][0-9_]*)\.[0-9_]*(?:[eE][-+][0-9]+)?|[-+]?\.[0-9][0-9_]*(?:[eE][-+][0-9]+)?"
    r"|[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+\.[0-9_]*|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN))$"
)
_EXPONENT_ONLY_RE = re.compile(r"^[-+]?[0-9]+[eE][-+]?[0-9]+$")
_DATEISH_RE = re.compile(r"^\d{4}-\d{1,2}-\d{1,2}([Tt ].*)?$")
_YAML11_BOOLS = {"yes", "no", "on", "off"}
_BLOCK_HEADER_RE = re.compile(r"^([|>])([+-]?)$")
_COLON_RE = re.compile(r":([ \t]|$)")
_RESERVED_START = "&*!%@`,[]{}"
_BLANKS = " \t"  # YAML white space; str.strip() alone would also eat NBSP and friends
_MARKER_RE = re.compile(r"^(---|\.\.\.)([ \t]|$)")
_FORBIDDEN_CHARS_RE = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff\ufffe\uffff]")


class _Line(object):
    __slots__ = ("no", "indent", "raw", "text", "tab_error")

    def __init__(self, no: int, raw: str):
        self.no = no
        self.raw = raw
        stripped = raw.lstrip(" ")
        self.indent = len(raw) - len(stripped)
        text, stray_tab = _strip_comment(stripped)
        self.text = text.rstrip(_BLANKS)
        # Only an error when the line is structure: inside a block scalar a tab is ordinary content.
        self.tab_error = None  # type: Optional[str]
        if stripped.startswith("\t"):
            self.tab_error = "tab character in indentation"
        elif stray_tab:
            self.tab_error = "tab character outside a quoted or block scalar; use spaces"


def _strip_comment(s: str) -> Tuple[str, bool]:
    """Remove a trailing ``# comment``; return ``(rest, has a tab outside quotes and comment)``.

    A quote only opens a quoted scalar where a scalar can start (line start, after
    ``- `` or ``key: ``, or after ``[ { ,`` in a flow collection); elsewhere, as in
    ``it - 's``, it is an ordinary character and must not hide a later comment.
    """
    if "#" not in s and "\t" not in s:  # most lines: nothing to find
        return s, False
    quote = None  # type: Optional[str]
    token_start = True
    depth = 0  # flow collection nesting
    tab = False
    i = 0
    n = len(s)
    while i < n:
        c = s[i]
        if quote is None:
            if c == "#" and (i == 0 or s[i - 1] in _BLANKS):
                return s[:i], tab
            if c in _BLANKS:
                tab = tab or c == "\t"
            elif token_start and c in "\"'":
                quote = c
                token_start = False
            elif c in "[{" and (token_start or depth):
                depth += 1
                token_start = True
            elif c in "]}" and depth:
                depth -= 1
                token_start = False
            elif c == "," and depth:
                token_start = True
            elif c == ":" and (depth or i + 1 >= n or s[i + 1] in _BLANKS):
                token_start = True
            elif not (c == "-" and token_start and not depth and (i + 1 >= n or s[i + 1] == " ")):
                token_start = False
        else:
            if quote == '"' and c == "\\":
                i += 2
                continue
            if c == quote:
                if quote == "'" and i + 1 < n and s[i + 1] == "'":
                    i += 2
                    continue
                quote = None
        i += 1
    return s, tab


def _is_dash(text: str) -> bool:
    return text == "-" or text.startswith("- ")


def _resolve_plain(s: str, line: int) -> Any:
    if s in ("=", "<<"):
        raise YamlError("plain scalar %r is a special tag in YAML 1.1; quote it" % s, line)
    if s in ("", "~", "null", "Null", "NULL"):
        return None
    if s in ("true", "True", "TRUE"):
        return True
    if s in ("false", "False", "FALSE"):
        return False
    if s.lower() in _YAML11_BOOLS:
        raise YamlError("ambiguous plain scalar %r (a boolean in YAML 1.1); quote it" % s, line)
    if _INT_RE.match(s):
        if len(s) > MAX_INT_DIGITS:
            raise YamlError("integer with more than %d digits; quote it" % MAX_INT_DIGITS, line)
        return int(s)
    if _FLOAT_RE.match(s):
        return float(s)
    if _INF_RE.match(s):
        return float("-inf" if s.startswith("-") else "inf")
    if _NAN_RE.match(s):
        return float("nan")
    if (
        _UNSIGNED_EXPONENT_RE.match(s)
        or _OTHER_INT_RE.match(s)
        or _OTHER_FLOAT_RE.match(s)
        or _EXPONENT_ONLY_RE.match(s)
        or _DATEISH_RE.match(s)
    ):
        raise YamlError("ambiguous plain scalar %r (number/date forms differ across YAML parsers); quote it" % s, line)
    return s


def _check_plain(s: str, line: int) -> None:
    if s and s[0] in _RESERVED_START:
        raise YamlError("unsupported or reserved YAML syntax at start of scalar %r (anchors, aliases, tags, indicators); quote it" % s, line)
    if s and s[0] in "?:-" and (len(s) == 1 or s[1] in _BLANKS):
        raise YamlError("ambiguous indicator at start of scalar %r; quote it" % s, line)
    if "\t" in s:
        raise YamlError("tab in plain scalar %r; quote it" % s, line)
    if s and s[0] in "|>":
        raise YamlError("block scalar header not allowed here: %r" % s, line)
    if _COLON_RE.search(s):
        raise YamlError("plain scalar %r contains ': '; quote the value" % s, line)


_DQ_ESCAPES = {
    "0": "\0", "a": "\a", "b": "\b", "t": "\t", "n": "\n", "v": "\v", "f": "\f", "r": "\r",
    "e": "\x1b", " ": " ", '"': '"', "/": "/", "\\": "\\", "N": "\x85", "_": "\xa0",
    "L": "\u2028", "P": "\u2029",
}


def _parse_quoted(s: str, start: int, line: int) -> Tuple[str, int]:
    """Parse a quoted scalar beginning at ``s[start]``; return (value, index after closing quote)."""
    quote = s[start]
    i = start + 1
    out = []  # type: List[str]
    n = len(s)
    while i < n:
        c = s[i]
        if quote == "'":
            if c == "'":
                if i + 1 < n and s[i + 1] == "'":
                    out.append("'")
                    i += 2
                    continue
                return "".join(out), i + 1
            out.append(c)
            i += 1
        else:
            if c == '"':
                return "".join(out), i + 1
            if c == "\\":
                if i + 1 >= n:
                    break
                e = s[i + 1]
                if e in _DQ_ESCAPES:
                    out.append(_DQ_ESCAPES[e])
                    i += 2
                elif e in "xuU":
                    width = {"x": 2, "u": 4, "U": 8}[e]
                    hexpart = s[i + 2 : i + 2 + width]
                    if len(hexpart) != width or not re.match(r"^[0-9a-fA-F]+$", hexpart):
                        raise YamlError("bad \\%s escape in double-quoted scalar" % e, line)
                    code = int(hexpart, 16)
                    if code > 0x10FFFF or 0xD800 <= code <= 0xDFFF:
                        raise YamlError("\\%s%s is not a Unicode character" % (e, hexpart), line)
                    out.append(chr(code))
                    i += 2 + width
                else:
                    raise YamlError("unsupported escape \\%s in double-quoted scalar" % e, line)
            else:
                out.append(c)
                i += 1
    raise YamlError("unterminated quoted scalar (multi-line quoted scalars are not supported)", line)


class _Flow(object):
    """Parser for single-line flow collections."""

    def __init__(self, text: str, line: int, depth: int = 0):
        self.s = text
        self.i = 0
        self.line = line
        self.depth = depth

    def _ws(self) -> None:
        while self.i < len(self.s) and self.s[self.i] in _BLANKS:
            self.i += 1

    def parse(self) -> Any:
        value = self._value(in_map_key=False, closers="")
        self._ws()
        if self.i != len(self.s):
            raise YamlError("unexpected trailing text in flow collection: %r" % self.s[self.i :], self.line)
        return value

    def _value(self, in_map_key: bool, closers: str) -> Any:
        self._ws()
        if self.i >= len(self.s):
            raise YamlError("unexpected end of flow collection", self.line)
        c = self.s[self.i]
        if c in "[{":
            self.depth += 1
            if self.depth > MAX_DEPTH:
                raise YamlError("nesting deeper than %d levels" % MAX_DEPTH, self.line)
            value = self._seq() if c == "[" else self._map()  # type: Any
            self.depth -= 1
            return value
        if c in "\"'":
            value, self.i = _parse_quoted(self.s, self.i, self.line)
            return value
        return self._plain(in_map_key, closers)

    def _plain(self, in_map_key: bool, closers: str) -> Any:
        start = self.i
        while self.i < len(self.s):
            c = self.s[self.i]
            if c == "," or c in closers:
                break
            if in_map_key and c == ":" and (self.i + 1 >= len(self.s) or self.s[self.i + 1] in " \t,}"):
                break
            self.i += 1
        token = self.s[start : self.i].strip(_BLANKS)
        if token == "":
            raise YamlError("empty item or key in flow collection", self.line)
        if any(ch in token for ch in "[]{}?") or token[0] in ":#":
            raise YamlError("plain scalar %r in a flow collection contains an indicator; quote it" % token, self.line)
        _check_plain(token, self.line)
        value = _resolve_plain(token, self.line)
        if in_map_key and not isinstance(value, str):
            raise YamlError("flow mapping key %r would not be a string; quote it" % token, self.line)
        return value

    def _seq(self) -> List[Any]:
        self.i += 1  # [
        items = []  # type: List[Any]
        self._ws()
        if self.i < len(self.s) and self.s[self.i] == "]":
            self.i += 1
            return items
        while True:
            items.append(self._value(False, "]"))
            self._ws()
            if self.i >= len(self.s):
                raise YamlError("unterminated flow sequence (multi-line flow collections are not supported)", self.line)
            c = self.s[self.i]
            self.i += 1
            if c == ",":
                continue
            if c == "]":
                return items
            raise YamlError("expected ',' or ']' in flow sequence", self.line)

    def _map(self) -> Dict[str, Any]:
        self.i += 1  # {
        out = {}  # type: Dict[str, Any]
        self._ws()
        if self.i < len(self.s) and self.s[self.i] == "}":
            self.i += 1
            return out
        while True:
            key = self._value(True, "}")
            if not isinstance(key, str):
                raise YamlError("flow mapping keys must be strings", self.line)
            self._ws()
            if self.i >= len(self.s) or self.s[self.i] != ":":
                raise YamlError("expected ':' after flow mapping key %r" % key, self.line)
            self.i += 1
            if self.i < len(self.s) and self.s[self.i] not in " \t,}":
                raise YamlError("expected a space after ':' in a flow mapping", self.line)
            if key in out:
                raise YamlError("duplicate key %r" % key, self.line)
            self._ws()
            if self.i < len(self.s) and self.s[self.i] in ",}":
                out[key] = None
            else:
                out[key] = self._value(False, "}")
            self._ws()
            if self.i >= len(self.s):
                raise YamlError("unterminated flow mapping (multi-line flow collections are not supported)", self.line)
            c = self.s[self.i]
            self.i += 1
            if c == ",":
                continue
            if c == "}":
                return out
            raise YamlError("expected ',' or '}' in flow mapping", self.line)


class _Parser(object):
    def __init__(self, text: str):
        self.lines = []  # type: List[_Line]
        raw_lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        self.final_newline = len(raw_lines) > 1 and raw_lines[-1] == ""
        if self.final_newline:
            raw_lines.pop()  # the terminator of the last line, not a blank line of its own
        for no, raw in enumerate(raw_lines, start=1):
            if no == 1 and raw.startswith("\ufeff"):
                raw = raw[1:]
            bad = _FORBIDDEN_CHARS_RE.search(raw)
            if bad:
                raise YamlError("control or separator character U+%04X is not allowed; use an escape in a double-quoted scalar" % ord(bad.group()), no)
            self.lines.append(_Line(no, raw))
        self.pos = 0
        self.depth = 0

    def _peek(self) -> Optional[_Line]:
        while self.pos < len(self.lines):
            line = self.lines[self.pos]
            if line.tab_error:
                raise YamlError(line.tab_error, line.no)
            if line.text != "":
                return line
            self.pos += 1
        return None

    def _enter(self, line: _Line) -> None:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise YamlError("nesting deeper than %d levels" % MAX_DEPTH, line.no)

    # -- entry ------------------------------------------------------------
    def parse_document(self) -> Any:
        first = self._peek()
        if first is not None and first.text == "---" and first.indent == 0:
            self.pos += 1
        ln = self._peek()
        if ln is None:
            return None
        value = self._parse_block(-1)
        extra = self._peek()
        if extra is not None:
            if extra.text in ("---", "..."):
                raise YamlError("multiple YAML documents are not supported", extra.no)
            raise YamlError("unexpected content (check indentation): %r" % extra.text, extra.no)
        return value

    # -- blocks -----------------------------------------------------------
    def _parse_block(self, parent_indent: int) -> Any:
        """Parse the node that starts on the next line; ``parent_indent`` is that of the enclosing collection."""
        ln = self._peek()
        assert ln is not None
        if _is_dash(ln.text):
            return self._parse_seq(ln.indent)
        if self._looks_like_mapping(ln.text):
            return self._parse_map(ln.indent)
        if ln.indent == 0 and _MARKER_RE.match(ln.text):
            raise YamlError("document markers are only supported as one leading '---' line", ln.no)
        self.pos += 1
        return self._parse_inline(ln.text, ln, parent_indent)

    @staticmethod
    def _looks_like_mapping(text: str) -> bool:
        if text[0] in "[{":
            return False  # a flow collection, even though it contains ': '
        if text[0] in "\"'":
            try:
                _, end = _parse_quoted(text, 0, 0)
            except YamlError:
                return False
            rest = text[end:].lstrip(" ")
            return rest.startswith(":") and (len(rest) == 1 or rest[1] == " ")
        return _COLON_RE.search(text) is not None

    def _parse_seq(self, indent: int) -> List[Any]:
        items = []  # type: List[Any]
        self._enter(self.lines[self.pos])
        while True:
            ln = self._peek()
            if ln is None or ln.indent < indent:
                break
            if ln.indent > indent:
                raise YamlError("unexpected indentation inside sequence", ln.no)
            if not _is_dash(ln.text):
                break
            rest = ln.text[1:]
            content = rest.lstrip(" ")
            if content == "":
                self.pos += 1
                nxt = self._peek()
                if nxt is not None and nxt.indent > indent:
                    items.append(self._parse_block(indent))
                else:
                    items.append(None)
                continue
            col = ln.indent + 1 + (len(rest) - len(content))
            if _is_dash(content):
                ln.indent, ln.text = col, content
                items.append(self._parse_seq(col))
            elif self._looks_like_mapping(content):
                ln.indent, ln.text = col, content
                items.append(self._parse_map(col))
            else:
                self.pos += 1
                items.append(self._parse_inline(content, ln, indent))
        self.depth -= 1
        return items

    @staticmethod
    def _split_key(ln: _Line) -> Tuple[str, str]:
        t = ln.text
        if t[0] in "\"'":
            key, end = _parse_quoted(t, 0, ln.no)
            rest = t[end:].lstrip(" ")
            if not _COLON_RE.match(rest):
                raise YamlError("expected ': ' after quoted key", ln.no)
            return key, rest[1:]
        m = _COLON_RE.search(t)
        if m is None:
            raise YamlError("expected 'key: value' but found %r" % t, ln.no)
        key = t[: m.start()].rstrip(_BLANKS)
        if key == "":
            raise YamlError("empty mapping key", ln.no)
        if key[0] in _RESERVED_START or key[0] in "?|>" or "\t" in key or (ln.indent == 0 and _MARKER_RE.match(key)):
            raise YamlError("unsupported key syntax %r (anchors, tags and complex keys are not supported); quote it" % key, ln.no)
        if not isinstance(_resolve_plain(key, ln.no), str):
            raise YamlError("mapping key %r would not be a string; quote it" % key, ln.no)
        return key, t[m.start() + 1 :]

    def _parse_map(self, indent: int) -> Dict[str, Any]:
        result = {}  # type: Dict[str, Any]
        self._enter(self.lines[self.pos])
        while True:
            ln = self._peek()
            if ln is None or ln.indent < indent:
                break
            if ln.indent > indent:
                raise YamlError("unexpected indentation inside mapping", ln.no)
            if _is_dash(ln.text):
                raise YamlError("sequence item where a mapping key was expected", ln.no)
            key, rest = self._split_key(ln)
            if key in result:
                raise YamlError("duplicate key %r" % key, ln.no)
            self.pos += 1
            rest = rest.strip(_BLANKS)
            if rest == "":
                nxt = self._peek()
                if nxt is not None and (nxt.indent > indent or (nxt.indent == indent and _is_dash(nxt.text))):
                    result[key] = self._parse_block(indent)
                else:
                    result[key] = None
            else:
                result[key] = self._parse_inline(rest, ln, indent)
        self.depth -= 1
        return result

    # -- inline values ----------------------------------------------------
    def _parse_inline(self, text: str, ln: _Line, parent_indent: int) -> Any:
        text = text.strip(_BLANKS)
        m = _BLOCK_HEADER_RE.match(text)
        if m:
            return self._read_block_scalar(m.group(1), m.group(2), parent_indent)
        if text[0] in "|>":
            raise YamlError("unsupported block scalar header %r (indentation indicators are not supported)" % text, ln.no)
        if text[0] in "[{":
            return _Flow(text, ln.no, self.depth).parse()
        if text[0] in "\"'":
            value, end = _parse_quoted(text, 0, ln.no)
            if text[end:].strip(_BLANKS) != "":
                raise YamlError("unexpected text after quoted scalar: %r" % text[end:].strip(_BLANKS), ln.no)
            return value
        _check_plain(text, ln.no)
        return _resolve_plain(text, ln.no)

    def _read_block_scalar(self, style: str, chomp: str, parent_indent: int) -> str:
        body = []  # type: List[str]
        block_indent = None  # type: Optional[int]
        widest_blank = 0
        last_content = -1  # index into self.lines of the last content line
        parent_indent = max(parent_indent, 0)  # like PyYAML: content is indented even for a top-level scalar
        i = self.pos
        while i < len(self.lines):
            raw = self.lines[i].raw
            content = raw.lstrip(" ")
            indent = len(raw) - len(content)
            if content == "":
                if block_indent is None:
                    widest_blank = max(widest_blank, indent)
                    body.append("")
                else:
                    body.append(raw[block_indent:])
                    if body[-1]:
                        last_content = i  # spaces beyond the indentation are content
                i += 1
                continue
            if block_indent is None:
                if indent <= parent_indent:
                    break
                block_indent = indent
                if widest_blank > block_indent:
                    raise YamlError("a leading blank line is indented more than the block scalar content", self.lines[i].no)
            elif indent < block_indent:
                if indent > parent_indent and not content.startswith("#"):
                    raise YamlError("line is indented less than the block scalar content above it", self.lines[i].no)
                break
            body.append(raw[block_indent:])
            last_content = i
            i += 1
        self.pos = i
        # Trailing blank lines belong to chomping, not to the content.
        trailing = 0
        while body and body[-1] == "":
            body.pop()
            trailing += 1
        if trailing and i == len(self.lines) and not self.final_newline:
            trailing -= 1  # the last line has no line break of its own
        if not body:
            return "\n" * trailing if chomp == "+" else ""
        text = "\n".join(body) if style == "|" else self._fold(body)
        if chomp == "-":
            return text
        last_break = "" if last_content == len(self.lines) - 1 and not self.final_newline else "\n"
        if chomp == "+":
            return text + last_break + "\n" * trailing
        return text + last_break

    @staticmethod
    def _fold(lines: List[str]) -> str:
        """Folding of ``>`` scalars: single breaks between unindented lines become spaces."""
        out = []  # type: List[str]
        previous = None  # type: Optional[str]
        blank = 0
        for line in lines:
            if line == "":
                blank += 1
                continue
            if previous is None:
                out.append("\n" * blank)
            elif previous[0] in _BLANKS or line[0] in _BLANKS:  # more-indented lines keep their breaks
                out.append("\n" * (blank + 1))
            else:
                out.append("\n" * blank if blank else " ")
            out.append(line)
            previous = line
            blank = 0
        return "".join(out)


def loads(text: str, source: Optional[str] = None) -> Any:
    """Parse YAML text in the supported subset and return Python objects."""
    try:
        return _Parser(text).parse_document()
    except YamlError as exc:
        if source is not None and exc.source is None:
            raise YamlError(exc.message, exc.line, source) from None
        raise


def load(path: Any) -> Any:
    """Parse a YAML file (UTF-8)."""
    try:
        with open(str(path), encoding="utf-8") as handle:
            text = handle.read()
    except UnicodeDecodeError as exc:
        raise YamlError("file is not valid UTF-8 (%s at byte %d)" % (exc.reason, exc.start), source=str(path)) from None
    return loads(text, source=str(path))


# Characters that YAML does not allow raw in a scalar (or that older parsers treat as line breaks).
_ESCAPE_RE = re.compile("[\x7f-\x9f\u2028\u2029\ufeff\ufffe\uffff]")
_SURROGATE_RE = re.compile("[\ud800-\udfff]")
_NOT_PLAIN_RE = re.compile("[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff\ufeff\ufffe\uffff]")
_NOT_BLOCK_RE = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff\ufeff\ufffe\uffff]")


def quote(value: str) -> str:
    """Return ``value`` as a YAML double-quoted scalar (JSON string syntax is valid YAML)."""
    if _SURROGATE_RE.search(value):
        raise ValueError("cannot serialize a lone surrogate to YAML: %r" % value)
    return _ESCAPE_RE.sub(lambda m: "\\u%04x" % ord(m.group()), json.dumps(value, ensure_ascii=False))


_SAFE_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*\Z")
_PLAIN_OK_RE = re.compile(r"^[A-Za-z0-9_./+()=,;<>$^~\\-][^#\n]*\Z")


def _plain_ok(s: str) -> bool:
    if s == "" or s != s.strip() or _NOT_PLAIN_RE.search(s) or " #" in s or _COLON_RE.search(s):
        return False
    if s.startswith(("---", "...")):  # would read as a document marker
        return False
    if not _PLAIN_OK_RE.match(s) or s[0] in "-?:" and (len(s) == 1 or s[1] == " "):
        return False
    try:
        _check_plain(s, 0)
        return _resolve_plain(s, 0) == s
    except YamlError:
        return False


def _scalar(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        return int.__repr__(value)
    if isinstance(value, float):
        if value != value:
            return ".nan"
        if value in (float("inf"), float("-inf")):
            return ".inf" if value > 0 else "-.inf"
        text = float.__repr__(value)
        return text.replace("e", ".0e") if "e" in text and "." not in text else text  # 1e+20 -> 1.0e+20
    if isinstance(value, str):
        return value if _plain_ok(value) else quote(value)
    raise TypeError("cannot serialize %s to YAML" % type(value).__name__)


def _emit_key(key: Any) -> str:
    if not isinstance(key, str):
        raise TypeError("YAML mapping keys must be strings, got %s" % type(key).__name__)
    return key if _SAFE_KEY_RE.match(key) and isinstance(_resolve_key(key), str) else quote(key)


def _emit(value: Any, indent: int, out: List[str]) -> None:
    if indent > 2 * (MAX_DEPTH - 1):
        raise ValueError("structure is nested too deeply (or is circular) to serialize")
    pad = " " * indent
    if isinstance(value, dict) and value:
        for key, item in value.items():
            _emit_entry(pad + _emit_key(key) + ":", item, indent, out)
    elif isinstance(value, list) and value:
        for item in value:
            _emit_entry(pad + "-", item, indent, out, in_list=True)
    elif isinstance(value, dict):
        out.append(pad + "{}")
    elif isinstance(value, list):
        out.append(pad + "[]")
    else:
        out.append(pad + _scalar(value))


def _resolve_key(key: str) -> Any:
    try:
        return _resolve_plain(key, 0)
    except YamlError:
        return None


def _block_ok(s: str) -> bool:
    """Whether a multi-line string survives a ``|`` block scalar unchanged."""
    return "\n" in s and s.strip() != "" and not s.startswith((" ", "\n")) and not _NOT_BLOCK_RE.search(s)


def _emit_entry(head: str, item: Any, indent: int, out: List[str], in_list: bool = False) -> None:
    if isinstance(item, (dict, list)) and item:
        if in_list:
            sub = []  # type: List[str]
            _emit(item, indent + 2, sub)
            out.append(head + " " + sub[0].lstrip(" "))
            out.extend(sub[1:])
        else:
            out.append(head)
            _emit(item, indent + 2, out)
    elif isinstance(item, dict):
        out.append(head + " {}")
    elif isinstance(item, list):
        out.append(head + " []")
    elif isinstance(item, str) and _block_ok(item):
        chomp = "" if item.endswith("\n") and not item.endswith("\n\n") else ("-" if not item.endswith("\n") else "+")
        out.append(head + " |" + chomp)
        body = item[:-1] if item.endswith("\n") and chomp != "-" else item
        pad = " " * (indent + 2)
        for line in body.split("\n"):
            out.append((pad + line) if line else "")
    else:
        out.append(head + " " + _scalar(item))


def dumps(value: Any) -> str:
    """Serialize dict/list/scalar data into the same YAML subset ``loads`` accepts."""
    out = []  # type: List[str]
    _emit(value, 0, out)
    return "\n".join(out) + "\n"
