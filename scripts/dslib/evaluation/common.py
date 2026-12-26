"""Helpers shared by the checks: class lists, inline styles, selectors, names and lengths."""

from __future__ import annotations

import re
from typing import AbstractSet, Callable, Collection, Dict, Generic, Iterable, Iterator, List, NamedTuple, Optional, Sequence, Set, Tuple, TypeVar

from .. import cssscan
from ..htmlscan import Node
from .jsexpr import BOUND_CLASS_ATTRS, CLASS_ATTRS, literal_value, object_entries, strings_in
from .project import SourceFile

# --- elements ---------------------------------------------------------------

_OBJECT_KEY = re.compile(r"(?:^|[{,])\s*([A-Za-z_][\w-]*)\s*(?=:|,|\}|$)")
_TEMPLATE_HOLE = re.compile(r"\$\{[^{}]*\}")


def is_dom(node: Node, dialect: Optional[str]) -> bool:
    """A real HTML/SVG element, as opposed to a component or custom element."""
    name = node.name
    if not name:
        return False
    if dialect == "html":
        return "-" not in name
    return name[0].islower() and "-" not in name and "." not in name and ":" not in name and name not in ("slot", "template")


LINK_COMPONENTS = frozenset("Link NavLink RouterLink NuxtLink router-link nuxt-link".split())  # the frameworks' own: an <a> with their children
# Components that add no box or fill of their own; motion.div and friends are the element itself.
_PASS_THROUGH = LINK_COMPONENTS | frozenset("Fragment React.Fragment Suspense React.Suspense StrictMode React.StrictMode AnimatePresence template slot "
                                            "svelte:fragment".split())
_MOTION = re.compile(r"^(?:motion|m|animated)\.([a-z]\w*)$")


def element_tag(node: Node, dialect: Optional[str]) -> Optional[str]:
    """The HTML tag a node renders as; "" when it adds nothing; None for a component with styling of its own."""
    if is_dom(node, dialect):
        return node.lname
    if not node.name or node.name in _PASS_THROUGH:
        return ""
    m = _MOTION.match(node.name)
    return m.group(1) if m else None


def closing(code: str, start: int, pair: str = "{}") -> int:
    """Where the bracket that opens at or after ``start`` closes, in code whose strings are masked."""
    depth = 0
    for m in re.compile("[%s]" % re.escape(pair)).finditer(code, start):
        depth += 1 if m.group() == pair[0] else -1
        if depth <= 0:
            return m.end()
    return len(code)


def css_name(key: str) -> str:
    """``fontSize``, as a style object writes it: font-size."""
    return key if key.startswith("--") else re.sub(r"([A-Z])", r"-\1", key).lower()


def literal_strings(expr: str) -> List[str]:
    return [_TEMPLATE_HOLE.sub(" ", m.group()[1:-1]) for m in strings_in(expr)]


def class_tokens(node: Node) -> List[str]:
    """Every class name the element may carry, including literal strings inside dynamic class expressions."""
    tokens = []  # type: List[str]
    for attr in node.attrs:
        name = attr.name
        low = name.lower()
        if low.startswith("class:") and low != "class:list":  # Svelte class:active={...}
            tokens.append(name[6:])
            continue
        if low.startswith("[class.") and low.endswith("]"):  # Angular
            tokens.append(name[7:-1])
            continue
        if low not in CLASS_ATTRS:
            continue
        value = attr.value or ""
        if attr.kind == "str" and low not in BOUND_CLASS_ATTRS:
            tokens.extend(_TEMPLATE_HOLE.sub(" ", value).replace("{", " ").replace("}", " ").split())
        else:
            strings = literal_strings(value)
            for chunk in strings:
                tokens.extend(chunk.split())
            stripped = value.strip()
            if stripped.startswith("{") and stripped.endswith("}"):
                tokens.extend(_OBJECT_KEY.findall(stripped[1:-1]))
    return tokens


def split_variants(token: str) -> Tuple[Tuple[str, ...], str]:
    """``md:hover:text-sm`` -> (("md", "hover"), "text-sm"); brackets may contain colons."""
    parts, depth, last = [], 0, 0
    for i, ch in enumerate(token):
        if ch in "[(":
            depth += 1
        elif ch in "])":
            depth -= 1
        elif ch == ":" and depth == 0:
            parts.append(token[last:i])
            last = i + 1
    return tuple(parts), token[last:].strip("!")


_UNITLESS = {"opacity", "z-index", "line-height", "font-weight", "flex", "flex-grow", "flex-shrink", "order", "zoom", "scale", "animation-iteration-count"}
_BRACES = re.compile(r"\{\{[^{}]*\}\}|\{[^{}]*\}")
_COMPUTED = "var(--js-expr)"


class InlineStyle(NamedTuple):
    decls: List[cssscan.Decl]  # declarations whose value is written out
    computed: Set[str]  # properties whose value is computed at run time
    opaque: bool  # part of the style cannot be read at all, so it may set any property


def inline_style(node: Node) -> InlineStyle:
    """``style="..."``, ``style={{...}}``, bound styles (Vue, Alpine, Angular, Svelte ``style:prop``) and ``bgcolor``.

    A CSS-in-JS prop (``css``, ``sx``, ``tw``) makes the whole style unreadable.
    """
    out = []  # type: List[cssscan.Decl]
    computed = set()  # type: Set[str]
    opaque = False
    for attr in node.attrs:
        low = attr.name.lower()
        if low.startswith("style:"):
            computed.add(low[6:].split("|")[0])
            continue
        if low.startswith("[style."):  # Angular [style.background], [style.width.px]
            computed.add(css_name(attr.name[7:].rstrip("]").split(".")[0]))
            continue
        if low in ("css", "sx", "tw"):
            opaque = True
            continue
        if low == "bgcolor":
            out.append(cssscan.Decl("background-color", attr.value or "", False, attr.line))
            continue
        if low not in ("style", ":style", "v-bind:style", "x-bind:style", "[style]", "[ngstyle]"):
            continue
        value = attr.value or ""
        if attr.kind == "str" and low == "style":
            if "{" in value:  # template or Svelte interpolation: a brace would read as a CSS block
                value = _BRACES.sub(_COMPUTED, value)
                opaque = opaque or "{" in value or any(part.strip() == _COMPUTED for part in value.split(";"))
                for decl in cssscan.parse_declarations(value, attr.line):
                    if _COMPUTED in decl.value:
                        computed.add(decl.prop)
                    else:
                        out.append(decl)
            else:
                out.extend(cssscan.parse_declarations(value, attr.line))
            continue
        entries = object_entries(value)
        if entries is None:
            opaque = True
            continue
        for key, source in entries:
            if key is None:
                opaque = True
                continue
            prop = css_name(key)
            literal = literal_value(source)
            if literal is None:
                computed.add(prop)
                continue
            raw, number = literal
            if number and prop not in _UNITLESS and not prop.startswith("--") and float(raw) != 0:
                raw += "px"
            out.append(cssscan.Decl(prop, raw, False, attr.line))
    return InlineStyle(out, computed, opaque)


def inline_decls(node: Node) -> List[cssscan.Decl]:
    """The declarations of an element's inline style that are written out."""
    return inline_style(node).decls


_NAMED_IMPORT = re.compile(r"""import\s+(?:type\s+)?(\{[^{}]*\}|(?:\*\s+as\s+)?[\w$]+)\s+from\s*["']([^"'\n]{1,300})["']""")
# a package of icons, or a folder of them in a project, by its name: react-icons, @tabler/icons-react, @/components/icons, ./social-icons
_HOLDS_ICONS = re.compile(r"(?:^|[/@~-])(?:(?:box|hero|huge|ion|oct|un|v)?icons|icon-park|iconoir|iconsax|remixicon|lucide|phosphor|material-symbols|feather)(?=$|[/-])")
_ONE_ICON = re.compile(r"(?:^|[/-])(?<!-with-)icon$")  # ./close-icon, ui/icon, but not ./heading-with-icon
_NO_ICON = re.compile(r"(?:Button|Label|Text|Link)$")
_LOGO = re.compile(r"Logo(?:s|type)?(?![a-z])")  # often names itself; not a "Logout" icon. Only Phosphor calls the icons of brands so
# what else a folder of the project may hold: a UserCard or a StatusBadge, but not the icons CreditCard and BadgeCheck
_MAY_HOLD_TEXT = re.compile(r"Wordmark|Avatar|Illustration|(?:Badge|Brand(?:Name|Mark)?|(?<!Credit)(?<!Id)(?<!Gift)(?<!Sim)Card|Item|Row|State)$")
_OWN = re.compile(r"^(?:\.|/|[@~#]/|src/|\$)")


def icon_imports(source: SourceFile) -> set:
    """What the file calls the icons that it imports: one by one, or all of them (``import * as Icons``)."""
    names = set()  # type: set
    for clause, path in _NAMED_IMPORT.findall(source.text):
        if not (_HOLDS_ICONS.search(path) or _ONE_ICON.search(path)):
            continue
        for part in filter(None, map(str.split, clause.strip("{}").split(","))):  # ["Close"], ["UserCard", "as", "Card"]
            if not any(_NO_ICON.search(name) or _MAY_HOLD_TEXT.search(name) and _OWN.search(path) or _LOGO.search(name) and "phosphor" not in path for name in part):
                names.add(part[-1])
    return names


_ICON_NAME = re.compile(r"Icon$|^Icon[A-Z]")


def is_icon(node: Node, icons: set) -> bool:
    parts = node.name.split(".")
    return node.name in icons or parts[0] in icons or bool(_ICON_NAME.search(parts[-1]))


_NAMING_ATTRS = ("aria-label", "aria-labelledby", "title")
_DYNAMIC_CONTENT = ("dangerouslysetinnerhtml", "v-text", "v-html", "set:html", "set:text", "innerhtml", "textcontent", "x-text", "x-html", "ng-bind", "ng-bind-html")


def has_naming_attribute(node: Node) -> bool:
    for name in _NAMING_ATTRS:
        attr = node.attr(name, "aria-" + name if name == "label" else name)
        if attr is not None and (attr.kind != "str" or (attr.value or "").strip()):
            return True
    return False


_QUOTED = re.compile(r"""['"`]([^'"`<>\n]*)(?=['"`])""")  # the closing quote may open the next match
_LETTER = re.compile(r"[^\W\d_]")
_REFERENCE_BRANCH = re.compile(r"""[?:]\s*[A-Za-z_$][\w$.]*\s*(?:[:})]|$)""")


def _expression_has_text(expr: str) -> bool:
    """A quoted string with a letter in it, or a ternary that yields a variable."""
    return any(_LETTER.search(m.group(1)) for m in _QUOTED.finditer(expr)) or bool(_REFERENCE_BRANCH.search(expr))


def has_accessible_name(node: Node, icons: set, depth: int = 0) -> bool:
    """Whether the element might have an accessible name. Unknown dynamic content counts as a name."""
    if has_naming_attribute(node) or node.spread or any(a.name.lower() in _DYNAMIC_CONTENT for a in node.attrs):
        return True
    if any(t.strip() for t, _ in node.texts):
        return True
    for expr, _ in node.exprs:
        if "<" not in expr or _expression_has_text(re.sub(r"<[^<>]*>", " ", expr)):
            return True
    if depth > 12:
        return True
    for child in node.children:
        if (child.static("aria-hidden") or "") == "true":
            continue
        low = child.lname
        if low == "img":
            alt = child.attr("alt")
            if (alt is not None and (alt.value or "").strip()) or child.spread:
                return True
            continue
        if low == "svg":
            if has_naming_attribute(child) or any(d.lname == "title" and d.text() for d in child.descendants()):
                return True
            continue
        if low in ("slot", "template", "content") or child.name.startswith("svelte:"):
            return True
        if child.name and (child.name[0].isupper() or "-" in child.name or "." in child.name):
            if is_icon(child, icons):
                if has_naming_attribute(child) or child.has("label", "alt", "titleAccess"):
                    return True
                continue
            return True  # an unknown component may render text
        if has_accessible_name(child, icons, depth + 1):
            return True
    return False


def visible_text_nodes(source: SourceFile) -> Iterator[Tuple[Node, str, int]]:
    """Literal text written in markup (not attributes, not code, not comments)."""
    for node in source.scan.nodes:
        if node.lname in ("script", "style", "code", "pre", "kbd", "samp", "textarea"):
            continue
        if any(a.lname in ("code", "pre") for a in node.ancestors()):
            continue
        for text, line in node.texts:
            yield node, text, line


# --- selectors --------------------------------------------------------------

class Compound(NamedTuple):
    tag: str  # "" for none or "*"
    ids: frozenset
    classes: frozenset
    attrs: Tuple[str, ...]
    pseudos: Tuple[str, ...]  # pseudo-classes, functional ones with their argument
    element: str  # pseudo-element or ""


class Selector(NamedTuple):
    compounds: Tuple[Compound, ...]
    combinators: Tuple[str, ...]  # between compounds: " ", ">", "+", "~"


_SIMPLE = re.compile(r"""(::?[-\w]+(?:\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))?)|\.((?:\\.|[-\w\u0080-\uffff])+)|\#((?:\\.|[-\w])+)|(\[(?:[^\]\["']|"[^"]*"|'[^']*'){0,300}\])|(\*|[A-Za-z][-\w]*|%[-\w]*)|(\s*[>+~]\s*|\s+)""")
_PSEUDO_ELEMENTS = ("before", "after", "placeholder", "first-line", "first-letter", "marker", "selection", "backdrop")
_CACHE = {}  # type: dict


def parse_selector(text: str) -> Selector:
    found = _CACHE.get(text)
    if found is not None:
        return found
    compounds, combinators = [], []  # type: List[Compound], List[str]
    tag, ids, classes, attrs, pseudos, element = "", set(), set(), [], [], ""  # type: ignore[var-annotated]
    empty = True
    for m in _SIMPLE.finditer(text.strip()):
        pseudo, cls, ident, attribute, name, comb = m.groups()
        if comb is not None:
            if not empty:
                compounds.append(Compound(tag, frozenset(ids), frozenset(classes), tuple(attrs), tuple(pseudos), element))
                combinators.append(comb.strip() or " ")
                tag, ids, classes, attrs, pseudos, element, empty = "", set(), set(), [], [], "", True
            continue
        empty = False
        if pseudo:
            bare = pseudo.lstrip(":").split("(")[0].lower()
            if pseudo.startswith("::") or bare in _PSEUDO_ELEMENTS:
                element = bare
            else:
                pseudos.append(pseudo[1:])
        elif cls:
            classes.add(cls.replace("\\", ""))
        elif ident:
            ids.add(ident)
        elif attribute:
            attrs.append(re.sub(r"""["'\s]""", "", attribute[1:-1]))
        elif name and name != "*":
            tag = name.lower()
    compounds.append(Compound(tag, frozenset(ids), frozenset(classes), tuple(attrs), tuple(pseudos), element))
    result = Selector(tuple(compounds), tuple(combinators))
    if len(_CACHE) < 20000:
        _CACHE[text] = result
    return result


def split_selector(text: str) -> List[str]:
    """The compounds as they are written, in between what joins them: ``["ul", " > ", "li:hover"]``."""
    out, start = [], 0  # type: List[str], int
    for m in _SIMPLE.finditer(text):
        if m.lastindex == 6:
            out += [text[start:m.start()], m.group()]
            start = m.end()
    return out + [text[start:]]


_IS_WHERE = re.compile(r":(?:is|where)\(([^()]*)\)")
MAX_EXPANSIONS = 24


def expand_is(selector: str) -> List[str]:
    """``.a :where(p, li)`` -> [``.a p``, ``.a li``] (matching only: specificity comes from the original)."""
    out, todo = [], [selector]  # type: Tuple[List[str], List[str]]
    while todo and len(out) < MAX_EXPANSIONS:
        current = todo.pop(0)
        m = _IS_WHERE.search(current)
        if not m:
            out.append(current)
            continue
        todo.extend(current[:m.start()] + part + current[m.end():] for part in cssscan.split_list(m.group(1))[:MAX_EXPANSIONS])
        del todo[MAX_EXPANSIONS:]
    return out


Weight = Tuple[int, int, int]


def specificity(selector: Selector) -> Weight:
    a = b = c = 0
    for comp in selector.compounds:
        a += len(comp.ids)
        b += len(comp.classes) + len(comp.attrs)
        c += (1 if comp.tag else 0) + (1 if comp.element else 0)
        for pseudo in comp.pseudos:
            name, _, arg = pseudo.partition("(")
            if name == "where":
                continue
            if name in ("not", "is", "has") and arg:
                inner = specificity(parse_selector(cssscan.split_list(arg[:-1])[0] if arg[:-1].strip() else "*"))
                a, b, c = a + inner[0], b + inner[1], c + inner[2]
            else:
                b += 1
    return a, b, c


def _compound_within(general: Compound, specific: Compound) -> bool:
    return ((not general.tag or general.tag == specific.tag) and general.ids <= specific.ids and general.classes <= specific.classes
            and set(general.attrs) <= set(specific.attrs))


def _rooted(compound: Compound) -> Compound:
    """``:root`` is ``html`` by another name."""
    return compound._replace(tag="html", pseudos=tuple(p for p in compound.pseudos if p != "root")) if "root" in compound.pseudos else compound


_AROUND_ALL = {Compound(tag, frozenset(), frozenset(), (), (), "") for tag in ("html", "body")}


def covers(general: str, specific: str, ignore_pseudos: Sequence[str] = ()) -> bool:
    """True when every element matched by ``specific`` is certainly matched by ``general``."""
    g, s = parse_selector(general), parse_selector(specific)
    g_last, s_last = _rooted(g.compounds[-1]), _rooted(s.compounds[-1])
    if g_last.element != s_last.element or not _compound_within(g_last, s_last):
        return False
    wanted = {p for p in g_last.pseudos if p.split("(")[0] not in ignore_pseudos}
    if not wanted <= set(s_last.pseudos):
        return False
    remaining = list(s.compounds[:-1])
    for compound, joined in zip(reversed(g.compounds[:-1]), reversed(g.combinators)):
        if joined == " " and _rooted(compound) in _AROUND_ALL:
            continue
        while remaining:
            candidate = remaining.pop()
            if _compound_within(compound, candidate) and set(compound.pseudos) <= set(candidate.pseudos):
                break
        else:
            return False
    return True


MAX_CANDIDATES = 200  # one lookup reads this many entries at most; a project with more is given the benefit of the doubt


T = TypeVar("T")


class SelectorIndex(Generic[T]):
    """Items filed under one thing their selector requires of an element, so that asking what could ``cover`` a
    target reads only those, not every rule of the project."""

    def __init__(self, items: Sequence[Tuple[str, T]]):
        """``items``: (selector, item) pairs."""
        last = [(parse_selector(selector).compounds[-1], item) for selector, item in items]
        rarity: Dict[str, int] = {}
        for compound, _ in last:
            for name in compound.classes:
                rarity[name] = rarity.get(name, 0) + 1
        self.buckets = {}  # type: Dict[str, List[T]]
        for compound, item in last:
            if compound.classes:
                key = "." + min(compound.classes, key=lambda name: (rarity[name], name))
            elif compound.ids:
                key = "#" + min(compound.ids)
            elif compound.attrs:
                key = "[" + min(compound.attrs)
            else:
                key = compound.tag
            self.buckets.setdefault(key, []).append(item)
        self.universal = []  # type: List[T]  # for callers that keep "*" rules apart

    def matching(self, node: Node, classes: Sequence[str]) -> Iterator[T]:
        """What could match an element, by its class names, id or tag."""
        ident = node.static("id")
        for key in ["." + name for name in dict.fromkeys(classes)] + (["#" + ident] if ident else []) + [node.lname, ""]:
            yield from self.buckets.get(key, ())

    def candidates(self, target: str) -> Iterator[T]:
        compound = parse_selector(target).compounds[-1]
        keys = ["." + name for name in compound.classes] + ["#" + name for name in compound.ids] + ["[" + spec for spec in compound.attrs]
        for key in keys + ([compound.tag, ""] if compound.tag else [""]):
            yield from self.buckets.get(key, ())


def _attr_matches(node: Node, spec: str) -> bool:
    m = re.match(r"^([-\w:]+)\s*(?:([~|^$*]?)=([^\]]*?)(?:\s*[is])?)?$", spec)
    if not m:
        return False
    attr = node.attr(m.group(1))
    if attr is None:
        return False
    if m.group(3) is None:
        return True
    value, want, op = attr.value or "", m.group(3), m.group(2)
    return {"": value == want, "~": want in value.split(), "|": value == want or value.startswith(want + "-"),
            "^": value.startswith(want), "$": value.endswith(want), "*": want in value}[op]


def compound_matches(node: Node, comp: Compound, classes: AbstractSet[str]) -> bool:
    if comp.tag and node.lname != comp.tag:
        return False
    if comp.ids and not all((node.static("id") or "") == i for i in comp.ids):
        return False
    if not comp.classes <= classes:
        return False
    for spec in comp.attrs:
        if not _attr_matches(node, spec):
            return False
    for pseudo in comp.pseudos:
        if pseudo == "root":
            if node.lname != "html":
                return False
        elif pseudo in ("link", "any-link"):
            if node.lname != "a" or not node.has("href"):
                return False
        else:
            return False  # state and structural pseudo-classes are not evaluated
    return True


def matches(node: Node, selector: Selector, classes: AbstractSet[str], tokens_of: Callable[[Node], Collection[str]]) -> bool:
    """Whether ``node`` (with class names ``classes``) matches a selector with descendant/child combinators."""
    if not compound_matches(node, selector.compounds[-1], classes):
        return False
    current: Optional[Node] = node
    for i in range(len(selector.compounds) - 2, -1, -1):
        compound, direct = selector.compounds[i], selector.combinators[i] == ">"
        current = current.parent if current is not None else None
        while current is not None:
            found = tokens_of(current) if compound.classes else frozenset()
            if compound_matches(current, compound, found if isinstance(found, frozenset) else set(found)):
                break
            if direct:
                return False
            current = current.parent
        if current is None:
            return False
    return True


# --- values -------------------------------------------------------------------

NUMBER = r"(?:\d+(?:\.\d+)?|\.\d+)"  # each digit has one place in it: on a long row of digits "\d*\.?\d+" would try them all twice over
_LENGTH = re.compile(r"^(-?" + NUMBER + r")(px|rem|pt)?$")


def length_px(value: str) -> Optional[float]:
    """A fixed length in CSS px (rem = 16px); None for anything relative or computed."""
    m = _LENGTH.match(value.strip().lower())
    if not m:
        return None
    number, unit = float(m.group(1)), m.group(2)
    if unit is None:
        return 0.0 if number == 0 else None
    return number * {"px": 1.0, "rem": 16.0, "pt": 4.0 / 3.0}[unit]


def font_size_px(value: str, parent: Optional[float] = None) -> Optional[float]:
    """px of a ``font-size``; ``clamp()`` uses its minimum, em and % need the parent size."""
    v = value.strip().lower()
    for _ in range(8):  # clamp(max(...), ...): a few levels are real, thousands are not
        if not v.startswith(("clamp(", "max(")):
            break
        inner = v[v.index("(") + 1:]
        parts = cssscan.split_list(inner[:-1] if inner.endswith(")") else inner)
        if not parts:
            return None
        v = parts[0].strip()
    fixed = length_px(v)
    if fixed is not None:
        return fixed
    if parent is not None:
        m = re.match(r"^(" + NUMBER + r")(em|%)$", v)
        if m:
            return parent * float(m.group(1)) / (100.0 if m.group(2) == "%" else 1.0)
    return None


def seconds(value: str) -> Optional[float]:
    m = re.match(r"^(" + NUMBER + r")(ms|s)$", value.strip().lower())
    if not m:
        return None
    return float(m.group(1)) / (1000.0 if m.group(2) == "ms" else 1.0)


def last_value(decls: Iterable[cssscan.Decl], prop: str) -> Optional[cssscan.Decl]:
    found = None
    for decl in decls:
        if decl.prop == prop:
            found = decl
    return found
