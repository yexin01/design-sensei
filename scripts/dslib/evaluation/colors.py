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

import functools
import itertools
import posixpath
import re
from typing import AbstractSet, Callable, Dict, Iterable, List, NamedTuple, Optional, Sequence, Tuple

from .. import color as colour
from .. import cssscan
from ..htmlscan import Node
from .common import MAX_CANDIDATES, NUMBER, InlineStyle, Selector, Compound, element_tag, expand_is, font_size_px, inline_style, length_px, matches, parse_selector, specificity, split_variants
from .context import Context, StyleEntry
from .jsexpr import Classes, classes_of
from .overlay import REPLACED, covered_elements, stretched_behind
from .project import SourceFile

_VAR = re.compile(r"var\(\s*(--[-\w]+)\s*")
_ROOTS = {":root", "html", "body", "*", ":host", "@theme"}
_HEADING_SIZES = {"h1": 32.0, "h2": 24.0, "h3": 18.72, "h4": 16.0, "h5": 13.28, "h6": 10.72, "small": 13.33}
_BOLD = {"h1", "h2", "h3", "h4", "h5", "h6", "b", "strong", "th"}
# inactive controls, placeholders, hidden text, and things that are drawn rather than read
_EXEMPT_SELECTOR = re.compile(r":disabled|\.(?:is-)?disabled|--disabled|\[(?:aria-|data-)?disabled|::?(?:placeholder|selection|-webkit-|-moz-)|\.sr-only|visually-hidden"
                              r"|(?<![\w.#-])(?:hr|svg|path)(?![\w-])")
_NOT_TEXT = re.compile(r"<|icon|logo|svg|image|avatar|emoji", re.IGNORECASE)  # an expression child that renders no words
_LARGE = 24.0  # assumed for a size that cannot be worked out: only what fails even large text is then reported
_SHORTHAND_SIZE = re.compile(r"(?:^|\s)(" + NUMBER + r"(?:px|rem|pt))(?=\s|/|$)")


def _declared_size(d: cssscan.Decl, variables: Dict[str, str], parent: float) -> Optional[float]:
    """The size a ``font-size`` or ``font`` declaration gives text; None when it keeps the parent's."""
    value = (resolve(d.value, variables) or "?").strip()
    if d.prop == "font":
        m = _SHORTHAND_SIZE.search(value)
        value = m.group(1) if m else "?"
    if value in ("inherit", "unset"):
        return None
    return font_size_px(value, parent) or _LARGE


_CLIPPED = re.compile(r"inset\((?:\s*(?:50|100)%)+\s*\)|rect\((?:\s*[01](?:px)?\s*,?){4}\)")
_FAR_AWAY = re.compile(r"-(?:999|[1-9]\d{3,})(?:\.\d+)?[a-z]+$")  # -9999px, -999em


def _for_screen_readers(decls) -> bool:
    """Kept off the screen the usual way, whatever the class is called: clipped to nothing, a box of one pixel, or far to the side."""
    values = {d.prop: d.value.strip().lower() for d in decls}
    lifted = values.get("position") in ("absolute", "fixed")
    tiny = [length_px(values.get(name, "")) for name in ("width", "height")]
    moved = [values.get(name, "") for name in (("text-indent", "left", "top", "inset-inline-start") if lifted else ("text-indent",))]
    return bool(_CLIPPED.match(values.get("clip-path", ""))
                or _CLIPPED.match(values.get("clip", "")) and lifted
                or values.get("overflow") in ("hidden", "clip") and all(size is not None and size <= 1 for size in tiny)
                or any(map(_FAR_AWAY.match, moved)))


MAX_MATCH_ATTEMPTS = 2_000_000  # per project; text left unmatched beyond this is counted as not verified
MAX_VARIABLE_COPIES = 2_000_000  # per document, of custom properties copied from element to element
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


class Background(NamedTuple):
    kind: Optional[str]  # None (not set or transparent), "color", "image" or "unknown"
    color: Optional[colour.Color]
    line: int

    @property
    def solid(self) -> Optional[colour.Color]:
        """The colour, if it hides what is behind it."""
        return self.color if self.color is not None and self.color.a >= 1 else None


def background_of(decls: Iterable[cssscan.Decl], variables: Dict[str, str]) -> Background:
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
        return Background("image", None, line)
    if unknown:
        return Background("unknown", None, line)
    if value is None or value.a == 0:
        return Background(None, None, line)
    return Background("color", value, line)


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


def _color_schemes(decls) -> List[str]:
    return [d.value for d in decls if d.prop == "color-scheme"]


def _plain_root(selector: Selector) -> bool:
    """``:root``, ``html``, ``body`` or ``*`` and nothing else."""
    only = selector.compounds[0]
    return (len(selector.compounds) == 1 and only.tag in ("", "html", "body") and not (only.ids or only.classes or only.attrs)
            and set(only.pseudos) <= {"root"})


def _themes_the_page(text: str) -> bool:
    """A selector that can switch the whole page: a qualified root (``html.dark``) or a bare theme class."""
    last = parse_selector(text).compounds[-1]
    return last.tag in ("html", "body") or "root" in last.pseudos or (not last.tag and not last.ids and bool(re.search("dark|theme", text)))


def page_scheme(entries: List[StyleEntry], metas: Sequence[str] = ()) -> Tuple[str, List[str]]:
    """(the page's own scheme, schemes it can be switched to). The first comes from unconditional root rules and
    ``<meta>``; a media query or a theme switch only adds to it, and the styles of one part of a page do neither."""
    own, switched = list(metas), []  # type: Tuple[List[str], List[str]]
    for entry in entries:
        values = _color_schemes(entry.rule.decls)
        for text in entry.rule.selectors if values else ():
            if entry.is_base() and _plain_root(parse_selector(text)):
                own.extend(values)
            elif _plain_root(parse_selector(text)) or _themes_the_page(text):
                switched.extend(values)
    return scheme_of(own), [scheme_of([value]) for value in switched]


def combined(scheme: str, switched: Sequence[str]) -> str:
    return scheme if all(other == scheme for other in switched) else "both"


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
        self.scheme = "light"  # of what is being checked: each pass sets it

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
    """What an element is painted with. ``None`` for a colour is "cannot be told"; ``*_at`` is (file, line)."""

    __slots__ = ("color", "color_at", "bg", "bg_at", "image", "size", "weight", "faded", "hidden", "variables", "fill", "scheme")
    color: Optional[colour.Color]
    color_at: Optional[Tuple[Optional[SourceFile], int]]
    bg: Optional[colour.Color]
    bg_at: Optional[Tuple[Optional[SourceFile], int]]
    image: bool
    size: float
    weight: int
    faded: bool
    hidden: bool
    variables: Dict[str, str]
    fill: Optional[str]  # its own background: None, "color", "solid", "image" or "unknown"
    scheme: Optional[str]

    def __init__(self, variables: Dict[str, str]):
        self.color = self.color_at = self.bg = self.bg_at = self.fill = self.scheme = None
        self.image = self.faded = self.hidden = False
        self.size, self.weight, self.variables = 16.0, 400, variables

    def inherited(self) -> "_Style":
        child = _Style(self.variables)
        for name in self.__slots__:
            setattr(child, name, getattr(self, name))
        child.fill = None
        return child


# Utilities that start with text- or bg- and set no colour. Every other one is a colour we may not know.
_TEXT_NEUTRAL = re.compile(r"^text-(?:left|center|right|justify|start|end|wrap|nowrap|balance|pretty|ellipsis|clip|shadow(?:-.*)?|box-.*|\[clamp\(.*\)\])$")
_TEXT_SIZE = re.compile(r"^(text-(?:xs|sm|base|lg|xl|[2-9]xl))(?:/.*)?$")
_BG_NEUTRAL = re.compile(r"^bg-(?:auto|cover|contain|center|top|bottom|left|right|(?:top|bottom)-(?:left|right)|(?:left|right)-(?:top|bottom)|repeat(?:-[xy]|-round|-space)?"
                         r"|no-repeat|fixed|local|scroll|transparent|inherit|none|(?:clip-(?:border|padding|content)|origin|blend|position|size)(?:-.*)?)$")
_UNKNOWN = "var(--tw-unknown)"
_BG_PROPS = ("background", "background-color", "background-image")
_PAINT_PROPS = _BG_PROPS + ("color", "-webkit-text-fill-color", "opacity")
# Tailwind's own utility families (text-, bg- and arbitrary properties are read on their own). A class that is none of
# these and in no stylesheet read here may be a component library's, which can paint anything.
_UTILITY = re.compile(
    r"^-?(?:(?:container|block|inline|flex|grid|table|contents|hidden|flow-root|list-item|static|fixed|absolute|relative|sticky|visible|invisible"
    r"|collapse|isolate|antialiased|subpixel-antialiased|italic|not-italic|underline|overline|line-through|no-underline|uppercase|lowercase"
    r"|capitalize|normal-case|truncate|ordinal|slashed-zero|lining-nums|oldstyle-nums|proportional-nums|tabular-nums|diagonal-fractions"
    r"|stacked-fractions|normal-nums|sr-only|not-sr-only|rounded|border|shadow|ring|outline|blur|grayscale|invert|sepia|filter|transition|transform"
    r"|transform-gpu|resize|grow|shrink|group|peer|dark|light|not-prose|no-scrollbar|lucide)$"
    r"|(?:inline|min|max|p|px|py|pt|pr|pb|pl|ps|pe|m|mx|my|mt|mr|mb|ml|ms|me|w|h|size|gap|space|inset|top|right|bottom|left|start|end|z|basis|flex"
    r"|grow|shrink|order|grid|col|row|auto|justify|content|items|self|place|aspect|columns|break|box|float|clear|object|overflow|overscroll|isolation"
    r"|font|tracking|line|leading|placeholder|decoration|underline|indent|align|whitespace|hyphens|wrap|from|via|to|rounded|border|divide|outline"
    r"|ring|shadow|opacity|mix|mask|blur|brightness|contrast|drop|grayscale|hue|invert|saturate|sepia|backdrop|backface|filter|transition|duration"
    r"|ease|delay|animate|fade-in|fade-out|zoom-in|zoom-out|slide-in|slide-out|scale|rotate|translate|skew|transform|perspective|origin|accent"
    r"|appearance|cursor|caret|pointer|resize|scroll|scrollbar|scheme|field|snap|touch|select|will|fill|stroke|forced|caption|group|peer|js|lucide"
    r")[-/].*"
    r"|list-(?:none|disc|decimal|inside|outside|item|image-.*)|table-(?:auto|fixed|caption|cell|row|column|footer-group|header-group|row-group|column-group))$")


def _utility_decls(tokens: Sequence[str], line: int, css_classes: AbstractSet[str] = frozenset()) -> List[cssscan.Decl]:
    """Declarations of Tailwind-style utilities; a colour utility we cannot resolve declares an unknown colour."""
    out = []  # type: List[cssscan.Decl]

    def add(prop: str, value: str) -> None:
        out.append(cssscan.Decl(prop, value, False, line))

    for variants, utility in map(split_variants, tokens):
        if variants:
            continue
        if utility.startswith("[") and utility.endswith("]"):  # an arbitrary property: [background:#000]
            prop, colon, value = utility[1:-1].partition(":")
            if colon and prop in _PAINT_PROPS:
                add(prop, value.replace("_", " "))
            continue
        arbitrary = utility[utility.find("-") + 2:-1] if "-[" in utility and utility.endswith("]") else None
        if utility.startswith("text-"):
            name = utility[5:]
            named_size = _TEXT_SIZE.match(utility)
            size = font_size_px(arbitrary.replace("length:", ""), 16.0) if arbitrary is not None else None
            if name in TAILWIND:
                add("color", "var(--color-%s, %s)" % (name, TAILWIND[name]))  # an @theme may redefine it
            elif named_size:
                add("font-size", "%gpx" % _TEXT_SIZES[named_size.group(1)])
            elif name in ("current", "inherit"):
                add("color", "inherit")
            elif name == "transparent":
                add("-webkit-text-fill-color", "transparent")
            elif name.startswith("bg-"):  # text-bg-primary sets both
                add("color", _UNKNOWN)
                add("background-color", _UNKNOWN)
            elif arbitrary is not None and colour.parse_color(arbitrary) is not None:
                add("color", arbitrary)
            elif size is not None:
                add("font-size", "%gpx" % size)
            elif not _TEXT_NEUTRAL.match(utility) and utility not in css_classes:
                add("color", _UNKNOWN)
        elif utility.startswith("bg-"):
            name = utility[3:]
            if name in TAILWIND:
                add("background-color", "var(--color-%s, %s)" % (name, TAILWIND[name]))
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


def _is_utility(utility: str) -> bool:
    return utility.startswith(("text-", "bg-", "[", "@")) or bool(_UTILITY.match(utility))


def _foreign_classes(tokens: Sequence[str], css_classes: AbstractSet[str]) -> bool:
    """A class that no stylesheet read here names and that is no utility: what it paints cannot be known."""
    return any(not variants and utility not in css_classes and not _is_utility(utility) for variants, utility in map(split_variants, tokens))


def _mixed_in(entry: StyleEntry) -> List[cssscan.Decl]:
    """What a rule gets through ``@apply``, ``@include`` and ``@extend``: utilities are read, anything else is unknown."""
    out, unknown = [], bool(entry.rule.mixes)  # type: Tuple[List[cssscan.Decl], bool]
    for value, line in entry.rule.applies:
        names = [name for name in value.split() if name != "!important"]
        out.extend(_utility_decls(names, line))
        unknown = unknown or _foreign_classes(names, frozenset())
    if unknown:
        out[:0] = [cssscan.Decl(prop, _UNKNOWN, False, entry.rule.line) for prop in ("color", "background-color")]
    return out


def _computed_decls(style: InlineStyle, line: int) -> List[cssscan.Decl]:
    """Unknown-value declarations for what an inline style computes at run time."""
    props = set(style.computed)
    if style.opaque:
        props.update(("color", "background-color"))
    return [cssscan.Decl(p, _UNKNOWN, False, line) for p in sorted(props) if p == "color" or p in _BG_PROPS]


def _exempts(node: Node, dialect: Optional[str] = "html") -> bool:
    """Is the text inside this element, itself included, outside the contrast requirement?"""
    return (node.lname in ("head", "script", "style", "title", "svg", "option") or node.has("disabled", "hidden")
            or node.lname == "template" and dialect != "vue"  # a Vue file's markup lives in one; in HTML the element is inert
            or (node.static("aria-hidden") or "") == "true" or (node.static("aria-disabled") or "") == "true")


def _exempt(node: Node, dialect: Optional[str] = "html") -> bool:
    return _exempts(node, dialect) or any(_exempts(a, dialect) for a in node.ancestors())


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
    decls: Tuple[cssscan.Decl, ...]  # the rule's own, after what it mixes in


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


def _key(selector: Selector) -> Tuple[str, str]:
    """What an element must have for the selector's last part to match it."""
    last = selector.compounds[-1]
    return ("#", next(iter(last.ids))) if last.ids else (".", next(iter(last.classes))) if last.classes else ("t", last.tag)


class _Cascade(object):
    """The stylesheets of one page: their rules by what the last compound targets."""

    def __init__(self, sources: List[SourceFile], by_source: dict):
        entries = [e for s in sources for e in by_source.get(s.rel, ())]
        self.index = {}  # type: Dict[Tuple[str, str], List[_Rule]]
        self.overlays = {}  # type: Dict[Tuple[str, str], List[Selector]]  # elements whose ::before or ::after is painted over their whole box
        self.classes = set()  # type: set
        self.layers = _layer_order(sources, by_source)
        for order, entry in enumerate(entries):
            for text in entry.rule.selectors:
                self.classes.update(name for c in parse_selector(text).compounds for name in c.classes)
            if not entry.is_base() or entry.keyframes():
                continue
            layer = _layer_of(entry)
            given = tuple(_mixed_in(entry)) + entry.rule.decls
            for text in entry.rule.selectors:
                weight = specificity(parse_selector(text))
                for variant in expand_is(text) if ":is(" in text or ":where(" in text else (text,):
                    selector = parse_selector(variant)
                    if selector.compounds[-1].element:
                        decls = entry.rule.decls
                        if stretched_behind(decls, ()) and background_of(decls, {}).kind is not None:
                            found = _relax(selector)
                            self.overlays.setdefault(_key(found), []).append(found)
                        continue
                    pseudos = {_pseudo_name(p) for c in selector.compounds for p in c.pseudos}
                    if pseudos & _STATE_PSEUDOS:
                        continue
                    certain = "+" not in selector.combinators and "~" not in selector.combinators and pseudos <= set(_EVALUATED)
                    if not certain:
                        selector = _relax(selector)
                    above = frozenset(name for compound in selector.compounds[:-1] for name in compound.classes)
                    self.index.setdefault(_key(selector), []).append(_Rule(weight, order, selector, entry, above, certain, layer, given))
        self.variables = root_variables(entries)
        self.entries = entries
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
        for d in rule.decls:
            if not certain:
                if d.prop != "color" and d.prop not in _BG_PROPS:
                    continue
                d = cssscan.Decl(d.prop, _UNKNOWN, d.important, d.line)
            out.append((2 if d.important else 0, cascade.layer_rank(rule.layer, d.important), rule.specificity, rule.order, d, rule.entry.source))
    return out


def _document_pass(ctx: Context, document: SourceFile, by_source: dict, report: _Reporter, used_entries: set, budget: List[int], cache: dict,
                   unseen: bool) -> None:
    """``unseen``: the project loads styles that cannot be read here (another package's stylesheet or plugin)."""
    loaded, external = ctx.linked(document)
    sources = [s for s in loaded if s is document or s.is_style]
    key = tuple(s.rel for s in sources)
    if key not in cache:  # pages that share their stylesheets share one index
        cache[key] = _Cascade(sources, by_source)
    cascade = cache[key]
    page, switched = page_scheme(cascade.entries, [n.static("content") or "" for n in document.scan.find("meta") if (n.static("name") or "") == "color-scheme"])
    base = _Style(cascade.variables)
    if not external and page != "dark":
        base.color, base.bg = CANVAS_TEXT, CANVAS
    utilities = (0, len(cascade.layers) + 1) if cascade.layered_utilities else (2, 0)
    computed = {}  # type: Dict[int, _Style]
    copies = [MAX_VARIABLE_COPIES]
    class_sets = {}  # type: Dict[int, frozenset]

    def class_set(element: Node) -> frozenset:
        found = class_sets.get(id(element))
        if found is None:
            found = class_sets[id(element)] = frozenset(ctx.tokens(element))
        return found

    if next(document.scan.find("body"), None) is None:  # the browser makes one, and body rules apply to it
        body = Node("body", 1, None)
        given = _matched_decls(cascade, [(r, r.certain) for r in cascade.index.get(("t", "body"), ()) if matches(body, r.selector, frozenset(), class_set)])
        base = _compute(body, base, [(item[4], item[5]) for item in sorted(given, key=lambda item: item[:4])], False, copies)

    stretched = set()  # type: set
    overlaid = set()  # type: set  # elements under their own ::before/::after
    judged = []  # type: List[Tuple[Node, _Style, tuple]]
    path = []  # type: List[Tuple[Node, frozenset]]  # the current node's ancestors and their class names
    above = {}  # type: Dict[str, int]  # how many of the ancestors carry each class name
    above_names = set()  # type: set  # the same names, as the set a rule's needs are compared with
    exempt = set()  # type: set  # elements whose text the requirement does not cover
    for number, node in enumerate(document.scan.nodes):
        while path and path[-1][0] is not node.parent:
            for name in path.pop()[1]:
                above[name] -= 1
                if not above[name]:
                    above_names.discard(name)
        parent = computed.get(id(node.parent), base) if node.parent is not None else base
        classes = class_set(node)
        written = classes_of(node)
        keys = [("t", node.lname), ("t", "")] + [(".", c) for c in classes]
        if node.static("id"):
            keys.append(("#", node.static("id")))
        matched = {}  # type: Dict[int, Tuple[_Rule, bool]]
        for key_ in keys:
            for rule in cascade.index.get(key_, ()):
                if rule.above <= above_names:
                    budget[0] -= 1
                    if matches(node, rule.selector, classes, class_set):
                        certain = rule.certain and not (rule.selector.compounds[-1].classes & set(written.conditional)) - set(written.definite)
                        if certain or id(rule.entry) not in matched:
                            matched[id(rule.entry)] = (rule, certain)
        if budget[0] < 0:
            _count_unmatched(report, document, document.scan.nodes[number:])
            break
        path.append((node, classes))
        if id(node.parent) in exempt or _exempts(node):
            exempt.add(id(node))
        for name in classes:
            above[name] = above.get(name, 0) + 1
            above_names.add(name)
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
        foreign = (external or unseen) and _foreign_classes(written.definite + written.conditional, cascade.classes)
        computed[id(node)] = style = _compute(node, parent, ordered, foreign, copies)
        # its own scheme: from a rule about this part of the page (page-wide ones are in ``page`` already)
        own_scheme = _color_schemes([d for rule, certain in matched.values() if certain and not _plain_root(rule.selector) for d in rule.decls] + style_attr.decls)
        if own_scheme:
            style.scheme = scheme_of(own_scheme[-1:])
        if not style.hidden and stretched_behind([d for d, _ in ordered], classes):
            stretched.add(id(node))
        if any(matches(node, selector, classes, class_set) for key_ in keys for selector in cascade.overlays.get(key_, ())[:MAX_CANDIDATES]):
            overlaid.add(id(node))
        if style.hidden or id(node) in exempt or not any(re.search(r"[^\W_]", text) for text, _ in node.texts):
            continue
        where = style.color_at or style.bg_at
        if where is None or (style.color is None and style.color_at is None):
            continue  # nothing declared, or the browser's own link and control colours
        judged.append((node, style, where))

    def fill(node: Node) -> Optional[str]:
        return computed[id(node)].fill if id(node) in computed else None

    covered = covered_elements([n for n in document.scan.nodes if id(n) in computed], lambda n: id(n) in stretched,
                               lambda n: n.lname in REPLACED or fill(n) is not None, lambda n: fill(n) == "solid")
    for node, style, where in judged:
        behind = covered(node) or bool(overlaid) and fill(node) != "solid" and any(id(a) in overlaid for a in itertools.chain((node,), node.ancestors()))
        file, line = where
        if style.faded or style.color is None or style.bg is None or style.image or behind or file is None:
            report.skipped(document, node)
            continue
        report.scheme = style.scheme or combined(page, switched)
        report.check(style.color, style.bg, style.size, style.weight, file, line, "on <%s> at %s:%d" % (node.lname, document.rel, node.line),
                     document, node)


def _count_unmatched(report: _Reporter, document: SourceFile, nodes: Sequence[Node]) -> None:
    for node in nodes:
        if not _exempt(node) and any(re.search(r"[^\W_]", text) for text, _ in node.texts):
            report.skipped(document, node)


def _compute(node: Node, parent: _Style, decls, foreign: bool, copies: List[int]) -> _Style:
    """``foreign``: the element has styling that cannot be read, which may set any colour it does not set itself."""
    style = parent.inherited()
    local = {d.prop: d.value for d, _ in decls if d.prop.startswith("--") and parent.variables.get(d.prop) != d.value}
    if local:  # past the budget nothing is known about any variable: unverified, never the value from further out
        style.variables = dict(parent.variables, **local) if copies[0] > 0 else {}
        copies[0] -= len(style.variables)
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
        elif d.prop in ("font-size", "font"):
            style.size = _declared_size(d, style.variables, parent.size) or parent.size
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
    style.hidden = style.hidden or _for_screen_readers(plain)
    own = background_of(plain, style.variables)
    style.fill = "solid" if own.solid else own.kind
    if own.kind is not None:
        source = next((s for d, s in reversed(decls) if d.line == own.line and d.prop.startswith("background")), None)
        style.bg_at = (source, own.line) if source is not None else None
        if own.kind == "image":
            style.image = True
        elif own.kind == "unknown":
            style.bg = None
        elif own.solid:
            style.bg, style.image = own.solid, False
        elif own.color is not None:
            over = style.bg
            style.bg = colour.composite(own.color, over) if over is not None else None
            if isinstance(over, _Implicit) and style.bg is not None and own.color.dark is None:
                style.bg = _Implicit(*style.bg)  # still the canvas, only tinted
    if foreign:
        if own.kind is None:
            style.bg, style.fill = None, "unknown"
        if not any(d.prop == "color" for d, _ in decls):
            style.color, style.color_at = None, style.color_at or (None, node.line)
    return style


# --- pass 2: rules on their own -----------------------------------------------

def _rule_metrics(entry: StyleEntry, variables: Dict[str, str]) -> Tuple[float, int]:
    last = parse_selector(entry.rule.selectors[0]).compounds[-1]
    size = _HEADING_SIZES.get(last.tag, 16.0)
    weight = 700 if last.tag in _BOLD else 400
    for d in entry.rule.decls:
        if d.prop in ("font-size", "font"):
            size = _declared_size(d, variables, 16.0) or size
        elif d.prop == "font-weight":
            weight = _weight(d.value, weight)
    return size, weight


_IMPORT_TARGET = re.compile(r"""^\s*(?:\([^)]*\)\s*)?(?:url\(\s*)?["']?([^"')\s;,]+)""")
_PACKAGE_SHEET = re.compile(r"""^[ \t]*import\s+["'](?![./]|~/|@/)([^"'\n]+\.(?:css|scss|sass|less))["']""", re.MULTILINE)
# stylesheets of other packages that set no colours of their own: fonts, resets, animations, the Tailwind build itself
_PAINTLESS = ("sass:", "tailwindcss", "@tailwindcss/", "@fontsource", "normalize.css", "modern-normalize", "sanitize.css", "animate.css")
_UI_KIT = re.compile(r"""(?:require\s*\(\s*|from\s+)["'](?:daisyui|flowbite|preline)\b""")


def _unseen_styles(ctx: Context) -> bool:
    """Does the project load styles that are not among its files: an imported package stylesheet or a plugin of one?"""
    names = {source.rel for source in ctx.sources}
    tails = {"/".join(parts[start:]) for parts in (name.split("/") for name in names) for start in range(1, len(parts))}
    for source in ctx.sources:
        if _UI_KIT.search(source.text) or any(not m.group(1).startswith(_PAINTLESS) for m in _PACKAGE_SHEET.finditer(source.text)):
            return True
        for sheet in source.sheets if source.is_style or source.dialect else ():
            for name, params, _ in sheet.root.statements:
                m = _IMPORT_TARGET.match(params) if name in ("import", "use", "forward", "plugin") else None
                if m is None or m.group(1).startswith(_PAINTLESS) or "fonts.googleapis" in m.group(1):
                    continue
                aliased = m.group(1).startswith(("@/", "~/", "/"))  # from a root the bundler knows
                target = m.group(1).split("/", 1)[1] if aliased else posixpath.join(posixpath.dirname(source.rel), m.group(1))
                head, tail = posixpath.split(posixpath.normpath(target))
                stems = (posixpath.join(head, tail), posixpath.join(head, "_" + tail))
                found = [stem + end for stem in stems for end in ("", ".css", ".scss", ".less", "/index.scss", "/_index.scss")]
                if not any(name in names or aliased and name in tails for name in found):
                    return True
    return False


def _background_utilities(ctx: Context, variables: Dict[str, str]) -> Tuple[set, bool]:
    """Backgrounds elements get from somewhere the stylesheets do not list: (colours that can be read, anything else)."""
    decls = _utility_decls(sorted({split_variants(token)[1] for token in ctx.all_tokens()}), 0)
    for _, node in ctx.nodes():
        style = inline_style(node)
        decls.extend(style.decls + _computed_decls(style, node.line))
    colours, unknown = set(), False  # type: ignore[var-annotated]
    for d in decls:
        if d.prop not in _BG_PROPS:
            continue
        found = background_of([d], variables)
        if found.solid:
            colours.add(found.solid)
        elif found.kind is not None:
            unknown = True
    return colours, unknown


_KEYWORDS = frozenset(["inherit", "currentcolor", "initial", "unset", "revert", "revert-layer"])


_THEME_SCOPE = re.compile(r"\[data-[\w-]*(?:theme|mode|scheme)|\.(?:dark|light)(?![-\w])|\.theme-|(?::root|\bhtml)[.\[]")


def _rule_pass(ctx: Context, report: _Reporter, used_entries: set, unseen: bool) -> None:
    variables = root_variables(ctx.entries)
    values: Dict[str, set] = {}
    for d in (d for _, d in ctx.declarations() if d.prop.startswith("--")):
        values.setdefault(d.prop, set()).add(d.value.strip())
    steady = {name: value for name, value in variables.items() if len(values.get(name, ())) == 1}  # the same under every theme
    scheme = combined(*page_scheme(ctx.entries))
    pages = {}  # type: Dict[str, colour.Color]  # the page background of each package
    backgrounds, imagery = _background_utilities(ctx, variables)

    @functools.lru_cache(maxsize=None)
    def package(rel: str) -> str:
        parts = rel.split("/")[:-1]
        while parts and not ctx.project.base.joinpath(*parts, "package.json").is_file():
            parts.pop()
        return "/".join(parts)
    imagery = imagery or unseen or ctx.project.partial
    for entry in ctx.entries:
        if entry.keyframes():
            continue
        own = background_of(_mixed_in(entry) + list(entry.rule.decls), variables)
        if own.kind in ("image", "unknown"):
            imagery = True  # a background we cannot list: a colour may well be fine on it
        elif own.solid and entry.is_base():
            backgrounds.add(own.solid)
            if any(s in ("body", "html", ":root") for s in entry.rule.selectors):
                pages[package(entry.source.rel)] = own.solid
    for entry in ctx.entries:
        if entry.keyframes() or not entry.is_base() or id(entry.rule) in used_entries:
            continue
        selectors = entry.rule.selectors
        if any(_EXEMPT_SELECTOR.search(s) for s in selectors) or selectors[0].startswith("@") or _for_screen_readers(entry.rule.decls):
            continue
        fg_decl = next((d for d in reversed(entry.rule.decls) if d.prop == "color"), None)
        if fg_decl is None:
            continue
        key = (entry.source.rel, fg_decl.line)
        keyword = fg_decl.value.strip().lower() in _KEYWORDS
        if any(d.prop in ("opacity", "background-clip", "-webkit-background-clip", "-webkit-text-fill-color") and d.value.strip() not in ("1", "100%")
               for d in entry.rule.decls):
            if not keyword:
                report.unverified.add(key)
            continue
        themed = any(_THEME_SCOPE.search(s) for s in selectors)
        local = dict(steady if themed else variables, **{d.prop: d.value for d in entry.rule.decls if d.prop.startswith("--")})
        fg = parse(fg_decl.value, local)
        own = background_of(_mixed_in(entry) + list(entry.rule.decls), local)
        if (fg is None and not keyword) or (own.kind is not None and not own.solid):
            report.unverified.add(key)
        if fg is None or fg.a == 0:
            continue
        size, weight = _rule_metrics(entry, local)
        where = "in %s" % ", ".join(selectors[:2])
        own_scheme = _color_schemes(entry.rule.decls)
        report.scheme = scheme_of(own_scheme) if own_scheme and not all(_plain_root(parse_selector(s)) for s in selectors) else scheme
        if own.solid:
            report.check(fg, own.solid, size, weight, entry.source, fg_decl.line, where)
        elif own.kind is None and package(entry.source.rel) in pages:
            page = pages[package(entry.source.rel)]
            on_page = any(s in ("body", "html", ":root") for s in selectors)
            shown = colour.composite(fg, page) if fg.a < 1 else fg
            fails_everywhere = not imagery and all(colour.contrast_ratio(shown, b) < required_ratio(size, weight) for b in backgrounds)
            if on_page or fails_everywhere:
                report.check(fg, page, size, weight, entry.source, fg_decl.line, where + " against the page background")
            elif colour.contrast_ratio(shown, page) < required_ratio(size, weight):
                report.unverified.add(key)  # it may only ever be used on one of the backgrounds it passes on


# --- pass 3: utility classes and inline styles outside documents ---------------

_ATTRIBUTE = re.compile(r"^([^~|^$*=]+)(?:([~|^$*]?=)(.*))?$")
_BOUND_PREFIXES = (":", "v-bind:", "x-bind:", "bind:", "[attr.", "[")


def _may_have(node: Node, required: Sequence[str]) -> bool:
    """Could the element carry these attributes (``name`` or ``name=value``)? Unwritten ones it cannot."""
    if not required or node.spread:
        return True
    written = {a.name.lower(): a for a in node.attrs}
    for text in required:
        m = _ATTRIBUTE.match(text)
        name, operator, value = (m.group(1).lower(), m.group(2), m.group(3) or "") if m else (text, None, "")
        attr = written.get(name)
        if attr is None:
            if name != "class" and not any(prefix + name + ("]" if prefix.startswith("[") else "") in written for prefix in _BOUND_PREFIXES):
                return False
        elif operator == "=" and name != "class" and attr.kind == "str" and attr.value is not None and "{" not in attr.value and attr.value.lower() != value.lower():
            return False
    return True


class _ProjectStyles(object):
    """What any stylesheet rule of the project may give a tag, class or id, whatever the rest of its selector says."""

    def __init__(self, entries: List[StyleEntry]):
        self.classes = set()  # type: set
        self.bg = {}  # type: Dict[Tuple[str, str], List[Compound]]
        self.color = {}  # type: Dict[Tuple[str, str], List[Compound]]
        inert = ("none", "transparent", "inherit", "initial", "unset", "currentcolor")
        for entry in entries:
            for text in entry.rule.selectors:
                self.classes.update(name for c in parse_selector(text).compounds for name in c.classes)
            if not entry.is_base() or entry.keyframes():
                continue
            given = {"bg" if d.prop in _BG_PROPS else "color" for d in _mixed_in(entry) + list(entry.rule.decls)
                     if (d.prop in _BG_PROPS or d.prop == "color") and d.value.strip().lower() not in inert}
            if not given:
                continue
            for text in entry.rule.selectors:
                for variant in expand_is(text) if ":is(" in text or ":where(" in text else (text,):
                    last = parse_selector(variant).compounds[-1]
                    if last.element or last.tag in ("html", "body") or any(_pseudo_name(p) in _STATE_PSEUDOS or p == "root" for p in last.pseudos):
                        continue
                    key = ("#", next(iter(last.ids))) if last.ids else (".", next(iter(last.classes))) if last.classes else ("t", last.tag or "*")
                    for name in given:
                        getattr(self, name).setdefault(key, []).append(last)

    @staticmethod
    def gives(table: dict, node: Node, tag: str, classes: AbstractSet[str], ident: Optional[str]) -> Optional[str]:
        """"class" when a class or id rule may apply, "tag" when only a type selector does, else None."""
        for key in [(".", c) for c in classes] + ([("#", ident)] if ident else []):
            if any(last.classes <= classes and _may_have(node, last.attrs) for last in table.get(key, ())):
                return "class"
        return "tag" if any(_may_have(node, last.attrs) for name in (tag, "*") for last in table.get(("t", name), ())) else None


class _Paint(NamedTuple):
    decls: List[cssscan.Decl]  # utilities, then inline styles, in cascade order
    inline: List[cssscan.Decl]
    css_bg: Optional[str]
    css_color: Optional[str]
    opaque: bool  # something computed may set any colour
    tag: Optional[str]
    foreign: bool  # a class that paints who knows what


def _paint(ctx: Context, node: Node, source: SourceFile, sheets: _ProjectStyles) -> _Paint:
    written = classes_of(node)
    style = inline_style(node)
    tag = element_tag(node, source.dialect)
    every = set(written.definite) | set(written.conditional)
    inline = style.decls + _computed_decls(style, node.line)
    decls = _utility_decls(written.definite, node.line, sheets.classes) + _possible_decls(written, node.line, sheets.classes) + inline
    ident = node.static("id")
    return _Paint(decls, inline, sheets.gives(sheets.bg, node, tag or "", every, ident), sheets.gives(sheets.color, node, tag or "", every, ident),
                  written.opaque or style.opaque, tag, _foreign_classes(written.definite + written.conditional, sheets.classes))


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
        own = background_of(paint(element).decls, variables)
        return "solid" if own.solid else own.kind

    return covered_elements(source.scan.nodes, lambda n: stretched_behind(paint(n).decls, ctx.tokens(n)),
                            lambda n: n.lname in REPLACED or paint(n).tag is None or fill(n) is not None, lambda n: fill(n) == "solid")


def _component_pass(ctx: Context, report: _Reporter) -> None:
    report.scheme = combined(*page_scheme(ctx.entries))
    variables = root_variables(ctx.entries)
    sheets = _ProjectStyles(ctx.entries)
    for source in ctx.scripted():
        if source.is_document:
            continue
        paint = _painter(ctx, source, sheets)
        covered = _component_cover(ctx, source, paint, variables)
        for node in source.scan.nodes:
            if not (node.texts or any(not _NOT_TEXT.search(e) for e, _ in node.exprs)) or _exempt(node, source.dialect):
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
                behind = background_of(look.decls, variables)
                if behind.kind is not None:
                    decided_inline = any(d.prop in _BG_PROPS for d in look.inline)
                    if decided_inline or look.css_bg != "class":
                        bg = behind.color
                    break
                if look.css_bg or look.opaque or look.foreign or look.tag is None:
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
    unseen = _unseen_styles(ctx)
    for source in ctx.scripted():
        if source.is_document and source.dialect == "html":
            if budget[0] >= 0:
                _document_pass(ctx, source, by_source, report, used, budget, cache, unseen)
            else:
                _count_unmatched(report, source, source.scan.nodes)
    _rule_pass(ctx, report, used, unseen)
    _component_pass(ctx, report)
    ctx.project.unverified_contrast = len(report.unverified)
