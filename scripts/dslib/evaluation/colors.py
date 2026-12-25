"""Text contrast (A11Y-016) from colours that can be resolved statically.

Three passes, from most to least information:

1. HTML documents: a small cascade over the element tree (linked and inline styles,
   simple selectors, Tailwind colour classes) gives each text element its colour,
   background, size and weight;
2. style rules not exercised by any document: a rule that sets both colour and
   background, or a colour that fails against the declared page background and every
   other background the project declares;
3. JSX/Vue/Svelte/Astro elements with Tailwind text and background classes.

Anything behind an image or gradient, translucent over an unknown colour, or written
with values we cannot resolve is not verified, never guessed: an unrecognised utility,
a computed style, a conditional class, a selector we cannot evaluate or a component with
its own styling makes the colour unknown instead of borrowing one from further out. Such
text elements are counted and the count is reported.
"""

from __future__ import annotations

import itertools
import posixpath
import re
from typing import AbstractSet, Callable, Dict, List, NamedTuple, Optional, Sequence, Tuple

from .. import color as colour
from .. import cssscan
from ..htmlscan import Node
from .common import InlineStyle, Selector, Compound, expand_is, font_size_px, inline_style, is_dom, matches, parse_selector, specificity, split_variants
from .context import Context, StyleEntry
from .jsexpr import Classes, classes_of
from .overlay import REPLACED, covered_elements, stretched_behind
from .project import SourceFile

_VAR = re.compile(r"var\(\s*(--[-\w]+)\s*")
_ROOTS = {":root", "html", "body", "*", ":host", "@theme"}
_HEADING_SIZES = {"h1": 32.0, "h2": 24.0, "h3": 18.72, "h4": 16.0, "h5": 13.28, "h6": 10.72, "small": 13.33}
_BOLD = {"h1", "h2", "h3", "h4", "h5", "h6", "b", "strong", "th"}
_EXEMPT_SELECTOR = re.compile(r":disabled|\.(?:is-)?disabled|\[(?:aria-)?disabled|::?(?:placeholder|selection|-webkit-)|\.sr-only|visually-hidden")
MAX_MATCH_ATTEMPTS = 2_000_000  # per project; beyond this the remaining documents get no cascade pass
_GRADIENT = re.compile(r"gradient\(|url\(|image-set\(|element\(", re.IGNORECASE)

_PALETTE_STEPS = (50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950)
_PALETTE = {
    "slate": "f8fafc f1f5f9 e2e8f0 cbd5e1 94a3b8 64748b 475569 334155 1e293b 0f172a 020617",
    "gray": "f9fafb f3f4f6 e5e7eb d1d5db 9ca3af 6b7280 4b5563 374151 1f2937 111827 030712",
    "zinc": "fafafa f4f4f5 e4e4e7 d4d4d8 a1a1aa 71717a 52525b 3f3f46 27272a 18181b 09090b",
    "neutral": "fafafa f5f5f5 e5e5e5 d4d4d4 a3a3a3 737373 525252 404040 262626 171717 0a0a0a",
    "stone": "fafaf9 f5f5f4 e7e5e4 d6d3d1 a8a29e 78716c 57534e 44403c 292524 1c1917 0c0a09",
    "indigo": "eef2ff e0e7ff c7d2fe a5b4fc 818cf8 6366f1 4f46e5 4338ca 3730a3 312e81 1e1b4b",
    "violet": "f5f3ff ede9fe ddd6fe c4b5fd a78bfa 8b5cf6 7c3aed 6d28d9 5b21b6 4c1d95 2e1065",
    "purple": "faf5ff f3e8ff e9d5ff d8b4fe c084fc a855f7 9333ea 7e22ce 6b21a8 581c87 3b0764",
    "blue": "eff6ff dbeafe bfdbfe 93c5fd 60a5fa 3b82f6 2563eb 1d4ed8 1e40af 1e3a8a 172554",
    "yellow": "fefce8 fef9c3 fef08a fde047 facc15 eab308 ca8a04 a16207 854d0e 713f12 422006",
}
TAILWIND = {"%s-%d" % (name, step): "#" + value for name, values in _PALETTE.items() for step, value in zip(_PALETTE_STEPS, values.split())}
TAILWIND.update({"white": "#ffffff", "black": "#000000"})
_TEXT_SIZES = {"text-xs": 12.0, "text-sm": 14.0, "text-base": 16.0, "text-lg": 18.0, "text-xl": 20.0, "text-2xl": 24.0, "text-3xl": 30.0,
               "text-4xl": 36.0, "text-5xl": 48.0, "text-6xl": 60.0, "text-7xl": 72.0, "text-8xl": 96.0, "text-9xl": 128.0}


MAX_VALUE = 4000  # characters of a value while its var() references are substituted
MAX_SUBSTITUTIONS = 200


def resolve(value: str, variables: Dict[str, str]) -> Optional[str]:
    """Substitute ``var()`` references; None when one cannot be resolved (or expands past the limits above)."""
    return _substitute(value, variables, 0, [MAX_SUBSTITUTIONS])


def _substitute(value: str, variables: Dict[str, str], depth: int, left: List[int]) -> Optional[str]:
    while True:
        m = _VAR.search(value)
        if not m:
            return value
        left[0] -= 1
        if depth > 8 or left[0] < 0 or len(value) > MAX_VALUE:
            return None
        level, i = 1, m.end()
        while i < len(value):
            level += {"(": 1, ")": -1}.get(value[i], 0)
            if level == 0:
                break
            i += 1
        rest = value[m.end():i].lstrip()
        replacement = variables.get(m.group(1))
        if replacement is None:
            if not rest.startswith(","):
                return None
            replacement = rest[1:].strip()
        replacement = _substitute(replacement, variables, depth + 1, left)
        if replacement is None:
            return None
        value = value[:m.start()] + replacement + value[i + 1:]


def parse(value: str, variables: Dict[str, str]) -> Optional[colour.Color]:
    resolved = resolve(value, variables)
    return None if resolved is None else colour.parse_color(resolved)


def background_of(decls, variables: Dict[str, str]) -> Tuple[Optional[str], Optional[colour.Color], int]:
    """(kind, colour, line): kind is None (not set or transparent), "color", "image" or "unknown"."""
    image, value, unknown, line = False, None, False, 0
    for d in decls:
        if d.prop not in ("background", "background-color", "background-image"):
            continue
        line = d.line
        text = resolve(d.value, variables)
        if text is None:
            unknown, value = True, None
            continue
        low = text.strip().lower()
        if d.prop == "background-image":
            image = low not in ("none", "initial", "unset")
        elif d.prop == "background":
            image = bool(_GRADIENT.search(low))
            value, unknown = None, False
            if low and low not in ("none", "transparent", "inherit", "initial", "unset"):
                for token in cssscan.tokens((cssscan.split_list(text) or [""])[-1]):
                    found = colour.parse_color(token)
                    if found is not None:
                        value = found
                if value is None and not image:
                    unknown = True
        else:
            value = colour.parse_color(low)
            unknown = value is None and low not in ("inherit", "initial", "unset")
    if image:
        return "image", None, line
    if unknown:
        return "unknown", None, line
    if value is None or value.a == 0:
        return None, None, line
    return "color", value, line


def root_variables(entries: List[StyleEntry]) -> Dict[str, str]:
    out = {}  # type: Dict[str, str]
    for entry in entries:
        if entry.is_base() and any(s in _ROOTS for s in entry.rule.selectors):
            for d in entry.rule.decls:
                if d.prop.startswith("--"):
                    out[d.prop] = d.value
    return out


class _Implicit(colour.Color):
    """The browser's own canvas and text colours: they have a dark value, but the author wrote no ``light-dark()``."""

    __slots__ = ()


CANVAS = _Implicit(1.0, 1.0, 1.0, dark=colour.parse_color("#121212"))
CANVAS_TEXT = _Implicit(0.0, 0.0, 0.0, dark=colour.parse_color("#ffffff"))


def scheme_of(values) -> str:
    """"light", "dark" or "both": the schemes the ``color-scheme`` declarations allow. ``light-dark()`` follows them."""
    words = {word for value in values for word in value.lower().split()}
    return "light" if "dark" not in words else "both" if "light" in words else "dark"


def _color_schemes(entries: List[StyleEntry]) -> List[str]:
    return [d.value for e in entries for d in e.rule.decls if d.prop == "color-scheme"]


def required_ratio(size: float, weight: int) -> float:
    return 3.0 if size >= 24 or (size >= 18.66 and weight >= 700) else 4.5


def _weight(value: str, parent: int) -> int:
    low = value.strip().lower()
    if low.isdigit():
        return int(low)
    return {"normal": 400, "bold": 700, "bolder": 700, "lighter": 300}.get(low, parent)


class _Reporter(object):
    def __init__(self, ctx: Context):
        self.ctx = ctx
        self.done = set()  # type: set
        self.unverified = set()  # type: set  # (file, element) of text whose contrast could not be computed
        self.scheme = scheme_of(_color_schemes(ctx.entries))

    def skipped(self, source: SourceFile, node: Node) -> None:
        self.unverified.add((source.rel, id(node)))

    def check(self, fg: colour.Color, bg: colour.Color, size: float, weight: int, source: SourceFile, line: int, where: str,
              element_source: Optional[SourceFile] = None, element: Optional[Node] = None) -> None:
        if bg.a < 1:
            if element_source is not None and element is not None:
                self.skipped(element_source, element)
            return
        light = (fg._replace(dark=None), bg._replace(dark=None), "")
        pairs = [light]
        if self.scheme != "light" and any(c.dark is not None and not isinstance(c, _Implicit) for c in (fg, bg)):
            dark = (fg.dark or fg._replace(dark=None), bg.dark or bg._replace(dark=None), " in the dark scheme")
            pairs = [dark] if self.scheme == "dark" else [light, dark]
        for one, two, scheme in pairs:
            self._check_pair(one, two, size, weight, source, line, where + scheme)

    def _check_pair(self, fg: colour.Color, bg: colour.Color, size: float, weight: int, source: SourceFile, line: int, where: str) -> None:
        shown = colour.composite(fg, bg) if fg.a < 1 else fg
        ratio = colour.contrast_ratio(shown, bg)
        need = required_ratio(size, weight)
        if ratio >= need:
            return
        key = (source.rel, line, colour.to_hex(bg))
        if key in self.done:
            return
        self.done.add(key)
        mapped_ratio, clipped_ratio = colour.rendering_ratios(shown, bg)
        worse = 1 if clipped_ratio < mapped_ratio else 0
        outside = colour.out_of_srgb(shown) or colour.out_of_srgb(bg)
        self.ctx.add("A11Y-016", source.rel, line, "text contrast %.2f:1 (%s on %s%s) is below %g:1, %s" % (
            colour.display_ratio(ratio), colour.to_hex(colour.renderings(shown)[worse]), colour.to_hex(colour.renderings(bg)[worse]),
            ", out of sRGB" if outside else "", need, where))


# --- pass 1: documents ------------------------------------------------------

class _Style(object):
    __slots__ = ("color", "color_at", "bg", "bg_at", "image", "size", "weight", "faded", "hidden", "variables", "fill")

    def __init__(self, parent: Optional["_Style"] = None):
        for name in self.__slots__:
            setattr(self, name, getattr(parent, name) if parent is not None else None)


def _linked_sheets(ctx: Context, document: SourceFile):
    by_rel = {s.rel: s for s in ctx.sources}
    used, external = [document], False
    for node in document.scan.find("link"):
        if "stylesheet" not in (node.static("rel") or "").lower():
            continue
        href = (node.static("href") or "").split("?")[0].split("#")[0]
        if not href:
            continue
        if re.match(r"^(?:[a-z]+:)?//|^data:", href, re.IGNORECASE):
            external = external or "fonts.googleapis" not in href
            continue
        rel = href.lstrip("/") if href.startswith("/") else posixpath.normpath(posixpath.join(posixpath.dirname(document.rel), href))
        target = by_rel.get(rel) or by_rel.get("public/" + rel)
        if target is None:
            external = True  # styles we cannot see
        else:
            used.append(target)
    return used, external


# Utilities that start with text- or bg- and set no colour. Every other one is a colour we may not know.
_TEXT_NEUTRAL = re.compile(r"^text-(?:left|center|right|justify|start|end|wrap|nowrap|balance|pretty|ellipsis|clip|shadow(?:-.*)?|box-.*|\[clamp\(.*\)\])$")
_TEXT_SIZE = re.compile(r"^(text-(?:xs|sm|base|lg|xl|[2-9]xl))(?:/.*)?$")
_BG_NEUTRAL = re.compile(r"^bg-(?:auto|cover|contain|center|top|bottom|left|right|(?:top|bottom)-(?:left|right)|(?:left|right)-(?:top|bottom)|repeat(?:-[xy]|-round|-space)?"
                         r"|no-repeat|fixed|local|scroll|transparent|inherit|none|(?:clip-(?:border|padding|content)|origin|blend|position|size)(?:-.*)?)$")
_UNKNOWN = "var(--tw-unknown)"
_BG_PROPS = ("background", "background-color", "background-image")


def _utility_decls(tokens: Sequence[str], line: int, css_classes: AbstractSet[str] = frozenset()) -> List[cssscan.Decl]:
    """Declarations of Tailwind-style utilities; a colour utility we cannot resolve declares an unknown colour."""
    out = []  # type: List[cssscan.Decl]

    def add(prop: str, value: str) -> None:
        out.append(cssscan.Decl(prop, value, False, line))

    for variants, utility in map(split_variants, tokens):
        if variants:
            continue
        arbitrary = utility[utility.find("-") + 2:-1] if "-[" in utility and utility.endswith("]") else None
        if utility.startswith("text-"):
            name = utility[5:]
            size = _TEXT_SIZE.match(utility)
            if name in TAILWIND:
                add("color", TAILWIND[name])
            elif size:
                add("font-size", "%gpx" % _TEXT_SIZES[size.group(1)])
            elif name in ("current", "inherit"):
                add("color", "inherit")
            elif name == "transparent":
                add("-webkit-text-fill-color", "transparent")
            elif arbitrary is not None and colour.parse_color(arbitrary) is not None:
                add("color", arbitrary)
            elif arbitrary is not None and font_size_px(arbitrary.replace("length:", ""), 16.0) is not None:
                add("font-size", "%gpx" % font_size_px(arbitrary.replace("length:", ""), 16.0))
            elif not _TEXT_NEUTRAL.match(utility) and utility not in css_classes:
                add("color", _UNKNOWN)
        elif utility.startswith("bg-"):
            name = utility[3:]
            if name in TAILWIND:
                add("background-color", TAILWIND[name])
            elif name == "clip-text":
                add("background-clip", "text")
            elif name.startswith(("gradient", "linear", "radial", "conic", "[url")):
                add("background-image", "url(x)")
            elif arbitrary is not None and colour.parse_color(arbitrary) is not None:
                add("background-color", arbitrary)
            elif not _BG_NEUTRAL.match(utility) and utility not in css_classes:
                add("background-color", _UNKNOWN)
        elif utility in ("font-bold", "font-extrabold", "font-black"):
            add("font-weight", "700")
    return out


def _possible_decls(classes: Classes, line: int, css_classes: AbstractSet[str]) -> List[cssscan.Decl]:
    """Unknown-colour declarations for colour utilities an element only sometimes has: branches are never merged."""
    found = _utility_decls(classes.conditional, line, css_classes)
    out = []
    if any(d.prop == "color" or d.prop == "-webkit-text-fill-color" for d in found):
        out.append(cssscan.Decl("color", _UNKNOWN, False, line))
    if any(d.prop in _BG_PROPS or d.prop == "background-clip" for d in found):
        out.append(cssscan.Decl("background-color", _UNKNOWN, False, line))
    return out


def _computed_decls(style: InlineStyle, line: int) -> List[cssscan.Decl]:
    """Unknown-value declarations for what an inline style computes at run time."""
    props = set(style.computed)
    if style.opaque:
        props.update(("color", "background-color"))
    return [cssscan.Decl(p, _UNKNOWN, False, line) for p in sorted(props) if p == "color" or p in _BG_PROPS]


def _exempt(node: Node, dialect: Optional[str] = "html") -> bool:
    inert = ("head", "script", "style", "title", "svg", "option")
    if dialect != "vue":  # a Vue file's markup lives in <template>; in HTML that element is inert
        inert += ("template",)
    for n in [node] + list(node.ancestors()):
        if n.has("disabled", "hidden") or (n.static("aria-hidden") or "") == "true" or (n.static("aria-disabled") or "") == "true":
            return True
        if n.lname in inert:
            return True
    return False


# Pseudo-classes that are false on a page nobody is touching: rules using them do not apply to the base state.
_STATE_PSEUDOS = frozenset("hover focus focus-visible focus-within active visited target fullscreen checked disabled invalid user-invalid "
                           "user-valid popover-open open playing paused".split())
_EVALUATED = ("root", "link", "any-link")


class _Rule(NamedTuple):
    specificity: Tuple[int, int, int]
    order: int
    selector: Selector  # what is matched; relaxed when ``certain`` is False
    entry: StyleEntry
    above: frozenset  # class names some ancestor must carry
    certain: bool  # False: the selector may or may not match, so what it sets is unknown
    layer: Optional[str]


def _pseudo_name(pseudo: str) -> str:
    return pseudo.split("(")[0].lower()


def _relax(selector: Selector) -> Selector:
    """The same selector without what cannot be evaluated; it matches at least as much."""
    first = max([i + 1 for i, c in enumerate(selector.combinators) if c in ("+", "~")] or [0])  # siblings are not ancestors
    compounds = tuple(Compound(c.tag, c.ids, c.classes, c.attrs, tuple(p for p in c.pseudos if _pseudo_name(p) in _EVALUATED), c.element)
                      for c in selector.compounds[first:])
    return Selector(compounds, selector.combinators[first:])


def _layer_of(entry: StyleEntry) -> Optional[str]:
    names = [params or "(anonymous)" for name, params in entry.rule.context if name == "layer"]
    return ".".join(names) if names else None


def _layer_order(sources: List[SourceFile], by_source: dict) -> Dict[str, int]:
    """Cascade layers in order of first appearance."""
    order = {}  # type: Dict[str, int]
    for source in sources:
        seen = []  # type: List[Tuple[int, str]]
        for sheet in source.sheets:
            blocks = [sheet.root]
            while blocks:
                block = blocks.pop()
                seen.extend((line, part.strip()) for name, params, line in block.statements if name == "layer" for part in params.split(","))
                blocks.extend(block.children)
        seen.extend((entry.rule.line, _layer_of(entry) or "") for entry in by_source.get(source.rel, ()))
        for _, name in sorted(seen, key=lambda item: item[0]):
            if name and name not in order:
                order[name] = len(order)
    return order


class _Cascade(object):
    """The stylesheets of one page: their rules by what the last compound targets."""

    def __init__(self, sources: List[SourceFile], by_source: dict):
        entries = [e for s in sources for e in by_source.get(s.rel, ())]
        self.index = {}  # type: Dict[Tuple[str, str], List[_Rule]]
        self.overlays = []  # type: List[Selector]  # elements whose ::before or ::after is painted over their whole box
        self.classes = set()  # type: set
        self.layers = _layer_order(sources, by_source)
        for order, entry in enumerate(entries):
            for text in entry.rule.selectors:
                self.classes.update(name for c in parse_selector(text).compounds for name in c.classes)
            if not entry.is_base() or entry.keyframes():
                continue
            layer = _layer_of(entry)
            for text in entry.rule.selectors:
                weight = specificity(parse_selector(text))
                for variant in expand_is(text) if ":is(" in text or ":where(" in text else (text,):
                    selector = parse_selector(variant)
                    if selector.compounds[-1].element:
                        decls = entry.rule.decls
                        if stretched_behind(decls, ()) and background_of(decls, {})[0] is not None:
                            self.overlays.append(_relax(selector))
                        continue
                    pseudos = {_pseudo_name(p) for c in selector.compounds for p in c.pseudos}
                    if pseudos & _STATE_PSEUDOS:
                        continue
                    certain = "+" not in selector.combinators and "~" not in selector.combinators and pseudos <= set(_EVALUATED)
                    if not certain:
                        selector = _relax(selector)
                    last = selector.compounds[-1]
                    key = ("#", next(iter(last.ids))) if last.ids else (".", next(iter(last.classes))) if last.classes else ("t", last.tag)
                    above = frozenset(name for compound in selector.compounds[:-1] for name in compound.classes)
                    self.index.setdefault(key, []).append(_Rule(weight, order, selector, entry, above, certain, layer))
        self.variables = root_variables(entries)
        self.dark = any(d.prop == "color-scheme" and d.value.strip() == "dark" for e in entries for d in e.rule.decls)
        # Tailwind 4 puts utilities in a cascade layer, so unlayered rules beat them
        self.layered_utilities = any(re.search(r"""@import\s+["']tailwindcss""", s.text) for s in sources)

    def layer_rank(self, layer: Optional[str], important: bool) -> Tuple[int, int]:
        """Larger wins: unlayered beats layered, a later layer an earlier one; !important reverses both."""
        if layer is None:
            return (0, 0) if important else (1, 0)
        index = self.layers.get(layer, len(self.layers))
        return (1, -index) if important else (0, index)


def _matched_decls(cascade: _Cascade, matched: List[Tuple[_Rule, bool]]) -> list:
    """``(weight, layer, specificity, order, decl, source)`` for the rules that matched an element."""
    out = []
    for rule, certain in matched:
        for d in rule.entry.rule.decls:
            if not certain:
                if d.prop != "color" and d.prop not in _BG_PROPS:
                    continue
                d = cssscan.Decl(d.prop, _UNKNOWN, d.important, d.line)
            out.append((2 if d.important else 0, cascade.layer_rank(rule.layer, d.important), rule.specificity, rule.order, d, rule.entry.source))
    return out


def _document_pass(ctx: Context, document: SourceFile, by_source: dict, report: _Reporter, used_entries: set, budget: List[int], cache: dict) -> None:
    sources, external = _linked_sheets(ctx, document)
    key = tuple(s.rel for s in sources)
    if key not in cache:  # pages that share their stylesheets share one index
        cache[key] = _Cascade(sources, by_source)
    cascade = cache[key]
    dark = cascade.dark or any((n.static("name") or "") == "color-scheme" and (n.static("content") or "").startswith("dark") for n in document.scan.find("meta"))
    base = _Style()
    base.size, base.weight, base.image, base.faded, base.hidden, base.variables = 16.0, 400, False, False, False, cascade.variables
    if not external and not dark:
        base.color, base.bg = CANVAS_TEXT, CANVAS
    utilities = (0, len(cascade.layers) + 1) if cascade.layered_utilities else (2, 0)
    computed = {}  # type: Dict[int, _Style]
    stretched = set()  # type: set
    overlaid = set()  # type: set  # elements under their own ::before/::after
    judged = []  # type: List[Tuple[Node, _Style, tuple]]
    report.scheme = scheme_of(_color_schemes([e for s in sources for e in by_source.get(s.rel, ())])
                              + [n.static("content") or "" for n in document.scan.find("meta") if (n.static("name") or "") == "color-scheme"])
    inherited = {}  # type: Dict[int, frozenset]  # class names on each node and its ancestors
    for node in document.scan.nodes:
        parent = computed.get(id(node.parent), base) if node.parent is not None else base
        classes = set(ctx.tokens(node))
        written = classes_of(node)
        keys = [("t", node.lname), ("t", "")] + [(".", c) for c in classes]
        if node.static("id"):
            keys.append(("#", node.static("id")))
        matched = {}  # type: Dict[int, Tuple[_Rule, bool]]
        ancestors = inherited.get(id(node.parent), frozenset())
        inherited[id(node)] = ancestors.union(classes) if classes else ancestors
        for key_ in keys:
            for rule in cascade.index.get(key_, ()):
                if rule.above <= ancestors:
                    budget[0] -= 1
                    if matches(node, rule.selector, classes, ctx.tokens):
                        certain = rule.certain and not (rule.selector.compounds[-1].classes & set(written.conditional)) - set(written.definite)
                        if certain or id(rule.entry) not in matched:
                            matched[id(rule.entry)] = (rule, certain)
        if budget[0] < 0:
            break
        for rule, certain in matched.values():
            if certain:
                used_entries.add(id(rule.entry.rule))
        decls = _matched_decls(cascade, list(matched.values()))
        top = (9, 9, 9)
        extra = _utility_decls(written.definite, node.line, cascade.classes) + _possible_decls(written, node.line, cascade.classes)
        decls.extend((0, utilities, top, 0, d, document) for d in extra)
        style_attr = inline_style(node)
        inline = style_attr.decls + _computed_decls(style_attr, node.line)
        decls.extend((3 if d.important else 1, (0, 0), top, 0, d, document) for d in inline)
        ordered = [(item[4], item[5]) for item in sorted(decls, key=lambda item: item[:4])]
        computed[id(node)] = style = _compute(node, parent, ordered)
        if not style.hidden and stretched_behind([d for d, _ in ordered], classes):
            stretched.add(id(node))
        if any(matches(node, selector, classes, ctx.tokens) for selector in cascade.overlays):
            overlaid.add(id(node))
        if style.hidden or _exempt(node) or not any(re.search(r"[^\W_]", text) for text, _ in node.texts):
            continue
        where = style.color_at or style.bg_at
        if where is None or (style.color is None and style.color_at is None):
            continue  # nothing declared, or the browser's own link and control colours
        judged.append((node, style, where))

    def fill(node: Node) -> Optional[str]:
        return computed[id(node)].fill if id(node) in computed else None

    covered = covered_elements([n for n in document.scan.nodes if id(n) in computed], lambda n: id(n) in stretched,
                               lambda n: n.lname in REPLACED or fill(n) not in (None,), lambda n: fill(n) == "solid")
    for node, style, where in judged:
        behind = covered(node) or bool(overlaid) and fill(node) != "solid" and any(id(a) in overlaid for a in itertools.chain((node,), node.ancestors()))
        if style.faded or style.color is None or style.bg is None or style.image or behind:
            report.skipped(document, node)
            continue
        report.check(style.color, style.bg, style.size, style.weight, where[0], where[1], "on <%s> at %s:%d" % (node.lname, document.rel, node.line),
                     document, node)


def _compute(node: Node, parent: _Style, decls) -> _Style:
    style = _Style(parent)
    style.fill = None  # this element's own background: None, "color", "solid", "image" or "unknown"
    local = {d.prop: d.value for d, _ in decls if d.prop.startswith("--")}
    if local:
        style.variables = dict(parent.variables, **local)
    if node.lname in _HEADING_SIZES:
        style.size = _HEADING_SIZES[node.lname]
    if node.lname in _BOLD:
        style.weight = 700
    if node.lname == "a" and node.has("href"):
        style.color, style.color_at = None, None  # the browser's link colour unless a rule sets one
    if node.lname in ("button", "input", "select", "textarea"):
        style.color, style.bg = None, None  # native control colours
        style.color_at = style.bg_at = None
    plain = []
    for d, source in decls:
        value = d.value.strip().lower()
        plain.append(d)
        if d.prop == "color":
            if value == "inherit" or value == "currentcolor":
                style.color, style.color_at = parent.color, parent.color_at
            else:
                style.color, style.color_at = parse(d.value, style.variables), (source, d.line)
        elif d.prop == "font-size":
            size = font_size_px(resolve(d.value, style.variables) or "", parent.size)
            style.size = size if size is not None else style.size
        elif d.prop == "font-weight":
            style.weight = _weight(value, parent.weight)
        elif d.prop == "opacity":
            try:
                style.faded = style.faded or float(value.rstrip("%")) < (100 if value.endswith("%") else 1)
            except ValueError:
                pass
        elif (d.prop == "display" and value == "none") or (d.prop == "visibility" and value == "hidden"):
            style.hidden = True
        elif d.prop in ("-webkit-text-fill-color", "background-clip", "-webkit-background-clip") and value in ("transparent", "text"):
            style.faded = True  # what is painted is not the text colour
    kind, value_, line = background_of(plain, style.variables)
    style.fill = "solid" if kind == "color" and value_.a >= 1 else kind
    if kind is not None:
        source = next((s for d, s in reversed(decls) if d.line == line and d.prop.startswith("background")), None)
        style.bg_at = (source, line) if source is not None else None
        if kind == "image":
            style.image = True
        elif kind == "unknown":
            style.bg = None
        elif value_ is not None and value_.a < 1:
            over = style.bg
            style.bg = colour.composite(value_, over) if over is not None else None
            if isinstance(over, _Implicit) and value_.dark is None:
                style.bg = _Implicit(*style.bg)  # still the canvas, only tinted
        else:
            style.bg, style.image = value_, False
    return style


# --- pass 2: rules on their own -----------------------------------------------

def _rule_metrics(entry: StyleEntry, variables: Dict[str, str]) -> Tuple[float, int]:
    last = parse_selector(entry.rule.selectors[0]).compounds[-1]
    size = _HEADING_SIZES.get(last.tag, 16.0)
    weight = 700 if last.tag in _BOLD else 400
    for d in entry.rule.decls:
        if d.prop == "font-size":
            size = font_size_px(resolve(d.value, variables) or "", 16.0) or size
        elif d.prop == "font-weight":
            weight = _weight(d.value, weight)
    return size, weight


def _applies_background(entry: StyleEntry) -> bool:
    """``@apply bg-...`` gives the rule a background we do not compute."""
    return any(u.startswith("bg-") and not _BG_NEUTRAL.match(u) for value, _ in entry.rule.applies for _, u in map(split_variants, value.split()))


def _unlisted_backgrounds(ctx: Context) -> bool:
    """Do elements get backgrounds from somewhere the stylesheets do not list (utilities, computed styles)?"""
    if any(_applies_background(e) for e in ctx.entries):
        return True
    if any(u.startswith("bg-") and not _BG_NEUTRAL.match(u) for _, u in map(split_variants, ctx.all_tokens())):
        return True
    return any(_computed_decls(inline_style(node), node.line) for _, node in ctx.nodes())


_KEYWORDS = frozenset(["inherit", "currentcolor", "initial", "unset", "revert", "revert-layer"])


def _rule_pass(ctx: Context, report: _Reporter, used_entries: set) -> None:
    report.scheme = scheme_of(_color_schemes(ctx.entries))
    variables = root_variables(ctx.entries)
    page = None  # type: Optional[colour.Color]
    backgrounds, imagery = set(), _unlisted_backgrounds(ctx)  # type: ignore[var-annotated]
    for entry in ctx.entries:
        if entry.keyframes():
            continue
        kind, value, _ = background_of(entry.rule.decls, variables)
        if kind in ("image", "unknown"):
            imagery = True  # a background we cannot list: a colour may well be fine on it
        elif kind == "color" and value.a == 1:
            if entry.is_base():
                backgrounds.add(value)
                if any(s in ("body", "html", ":root") for s in entry.rule.selectors):
                    page = value
    for entry in ctx.entries:
        if entry.keyframes() or not entry.is_base() or id(entry.rule) in used_entries:
            continue
        selectors = entry.rule.selectors
        if any(_EXEMPT_SELECTOR.search(s) for s in selectors) or selectors[0].startswith("@"):
            continue
        fg_decl = next((d for d in reversed(entry.rule.decls) if d.prop == "color"), None)
        if fg_decl is None or any(d.prop in ("opacity", "background-clip", "-webkit-background-clip", "-webkit-text-fill-color") for d in entry.rule.decls):
            continue
        local = dict(variables, **{d.prop: d.value for d in entry.rule.decls if d.prop.startswith("--")})
        fg = parse(fg_decl.value, local)
        kind, bg, _ = background_of(entry.rule.decls, local)
        if (fg is None and fg_decl.value.strip().lower() not in _KEYWORDS) or kind == "unknown":
            report.unverified.add((entry.source.rel, fg_decl.line))
        if fg is None or fg.a == 0:
            continue
        size, weight = _rule_metrics(entry, local)
        where = "in %s" % ", ".join(selectors[:2])
        if _applies_background(entry):
            continue
        if kind == "color" and bg.a == 1:
            report.check(fg, bg, size, weight, entry.source, fg_decl.line, where)
        elif kind is None and page is not None:
            on_page = any(s in ("body", "html", ":root") for s in selectors)
            shown = colour.composite(fg, page) if fg.a < 1 else fg
            fails_everywhere = not imagery and all(colour.contrast_ratio(shown, b) < required_ratio(size, weight) for b in backgrounds)
            if on_page or fails_everywhere:
                report.check(fg, page, size, weight, entry.source, fg_decl.line, where + " against the page background")


# --- pass 3: utility classes and inline styles outside documents ---------------

# Components that add no box or fill of their own; motion.div and friends are the element itself.
_PASS_THROUGH = frozenset("Fragment React.Fragment Suspense React.Suspense StrictMode React.StrictMode AnimatePresence Link NavLink "
                          "RouterLink NuxtLink router-link nuxt-link template slot svelte:fragment".split())
_MOTION = re.compile(r"^(?:motion|m|animated)\.([a-z]\w*)$")


def _element_tag(node: Node, dialect: Optional[str]) -> Optional[str]:
    """The HTML tag a node renders as; "" when it adds nothing; None for a component with styling of its own."""
    if is_dom(node, dialect):
        return node.lname
    if not node.name or node.name in _PASS_THROUGH:
        return ""
    m = _MOTION.match(node.name)
    return m.group(1) if m else None


class _ProjectStyles(object):
    """What any stylesheet rule of the project may give a tag, class or id, whatever the rest of its selector says."""

    def __init__(self, entries: List[StyleEntry]):
        self.classes = set()  # type: set
        self.bg = {}  # type: Dict[Tuple[str, str], List[frozenset]]
        self.color = {}  # type: Dict[Tuple[str, str], List[frozenset]]
        inert = ("none", "transparent", "inherit", "initial", "unset", "currentcolor")
        for entry in entries:
            for text in entry.rule.selectors:
                self.classes.update(name for c in parse_selector(text).compounds for name in c.classes)
            if not entry.is_base() or entry.keyframes():
                continue
            given = {"bg" if d.prop in _BG_PROPS else "color" for d in entry.rule.decls
                     if (d.prop in _BG_PROPS or d.prop == "color") and d.value.strip().lower() not in inert}
            if _applies_background(entry):
                given.add("bg")
            if not given:
                continue
            for text in entry.rule.selectors:
                for variant in expand_is(text) if ":is(" in text or ":where(" in text else (text,):
                    last = parse_selector(variant).compounds[-1]
                    if last.element or last.tag in ("html", "body") or any(_pseudo_name(p) in _STATE_PSEUDOS or p == "root" for p in last.pseudos):
                        continue
                    key = ("#", next(iter(last.ids))) if last.ids else (".", next(iter(last.classes))) if last.classes else ("t", last.tag or "*")
                    for name in given:
                        getattr(self, name).setdefault(key, []).append(last.classes)

    @staticmethod
    def gives(table: dict, tag: str, classes: AbstractSet[str], ident: Optional[str]) -> Optional[str]:
        """"class" when a class or id rule may apply, "tag" when only a type selector does, else None."""
        for key in [(".", c) for c in classes] + ([("#", ident)] if ident else []):
            if any(required <= classes for required in table.get(key, ())):
                return "class"
        return "tag" if ("t", tag) in table or ("t", "*") in table else None


class _Paint(NamedTuple):
    decls: List[cssscan.Decl]  # utilities, then inline styles, in cascade order
    inline: List[cssscan.Decl]
    css_bg: Optional[str]
    css_color: Optional[str]
    opaque: bool  # something computed may set any colour
    tag: Optional[str]


def _paint(ctx: Context, node: Node, source: SourceFile, sheets: _ProjectStyles) -> _Paint:
    written = classes_of(node)
    style = inline_style(node)
    tag = _element_tag(node, source.dialect)
    every = set(written.definite) | set(written.conditional)
    inline = style.decls + _computed_decls(style, node.line)
    decls = _utility_decls(written.definite, node.line, sheets.classes) + _possible_decls(written, node.line, sheets.classes) + inline
    ident = node.static("id")
    return _Paint(decls, inline, sheets.gives(sheets.bg, tag or "", every, ident), sheets.gives(sheets.color, tag or "", every, ident),
                  written.opaque or style.opaque, tag)


def _painter(ctx: Context, source: SourceFile, sheets: _ProjectStyles) -> Callable[[Node], _Paint]:
    """``_paint`` for one file, computed once per element."""
    painted: Dict[int, _Paint] = {}

    def paint(element: Node) -> _Paint:
        found = painted.get(id(element))
        if found is None:
            found = painted[id(element)] = _paint(ctx, element, source, sheets)
        return found

    return paint


def _component_cover(ctx: Context, source: SourceFile, paint: Callable[[Node], _Paint], variables: Dict[str, str]) -> Callable[[Node], bool]:
    def fill(element: Node) -> Optional[str]:
        kind, value, _ = background_of(paint(element).decls, variables)
        return "solid" if kind == "color" and value.a >= 1 else kind

    return covered_elements(source.scan.nodes, lambda n: stretched_behind(paint(n).decls, ctx.tokens(n)),
                            lambda n: n.lname in REPLACED or paint(n).tag is None or fill(n) is not None, lambda n: fill(n) == "solid")


def _component_pass(ctx: Context, report: _Reporter) -> None:
    variables = root_variables(ctx.entries)
    sheets = _ProjectStyles(ctx.entries)
    for source in ctx.scripted():
        if source.is_document:
            continue
        paint = _painter(ctx, source, sheets)
        covered = _component_cover(ctx, source, paint, variables)
        for node in source.scan.nodes:
            if not (node.texts or node.exprs) or _exempt(node, source.dialect):
                continue
            own = paint(node)
            fg_decl = next((d for d in reversed(own.decls) if d.prop == "color"), None)
            if fg_decl is None:
                continue
            fg = parse(fg_decl.value, variables)
            if own.css_color == "class" and fg_decl not in own.inline:
                fg = None  # a stylesheet rule competes with the utility
            bg, size, weight = None, None, None
            for current in itertools.chain((node,), node.ancestors()):
                look = paint(current)
                for d in look.decls:
                    if d.prop == "font-size" and size is None:
                        size = font_size_px(d.value)
                    elif d.prop == "font-weight" and weight is None:
                        weight = _weight(d.value, 400)
                kind, value, _ = background_of(look.decls, variables)
                if kind is not None:
                    decided_inline = any(d.prop in _BG_PROPS for d in look.inline)
                    if kind == "color" and (decided_inline or look.css_bg != "class"):
                        bg = value
                    break
                if look.css_bg or look.opaque or look.tag is None:
                    break  # it has, or may have, a background we do not know: never look past it
            if fg is None or bg is None or covered(node):
                report.skipped(source, node)
                continue
            tag = own.tag or ""
            report.check(fg, bg, size or _HEADING_SIZES.get(tag, 16.0), weight or (700 if tag in _BOLD else 400), source, fg_decl.line, "on <%s>" % node.name,
                         source, node)


def check(ctx: Context) -> None:
    report = _Reporter(ctx)
    used = set()  # type: set
    by_source = {}  # type: Dict[str, List[StyleEntry]]
    for entry in ctx.entries:
        by_source.setdefault(entry.source.rel, []).append(entry)
    budget = [MAX_MATCH_ATTEMPTS]
    cache = {}  # type: dict
    for source in ctx.scripted():
        if source.is_document and source.dialect == "html" and budget[0] > 0:
            _document_pass(ctx, source, by_source, report, used, budget, cache)
    _rule_pass(ctx, report, used)
    _component_pass(ctx, report)
    ctx.project.unverified_contrast = len(report.unverified)
