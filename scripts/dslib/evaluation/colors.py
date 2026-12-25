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
with values we cannot resolve is skipped, not guessed.
"""

from __future__ import annotations

import posixpath
import re
from typing import Dict, List, Optional, Tuple

from .. import color as colour
from .. import cssscan
from ..htmlscan import Node
from .common import font_size_px, inline_decls, is_dom, matches, parse_selector, specificity, split_variants
from .context import Context, StyleEntry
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


def resolve(value: str, variables: Dict[str, str], depth: int = 0) -> Optional[str]:
    """Substitute ``var()`` references; None when one cannot be resolved."""
    while True:
        m = _VAR.search(value)
        if not m:
            return value
        if depth > 8:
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
        replacement = resolve(replacement, variables, depth + 1)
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

    def check(self, fg: colour.Color, bg: colour.Color, size: float, weight: int, source: SourceFile, line: int, where: str) -> None:
        if bg.a < 1:
            return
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
    __slots__ = ("color", "color_at", "bg", "bg_at", "image", "size", "weight", "off", "variables")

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


def _utility_decls(tokens: List[str], line: int) -> List[cssscan.Decl]:
    out = []
    for variants, utility in map(split_variants, tokens):
        if variants:
            continue
        if utility.startswith("text-") and utility[5:] in TAILWIND:
            out.append(cssscan.Decl("color", TAILWIND[utility[5:]], False, line))
        elif utility.startswith("bg-") and utility[3:] in TAILWIND:
            out.append(cssscan.Decl("background-color", TAILWIND[utility[3:]], False, line))
        elif utility.startswith(("bg-gradient", "bg-linear", "bg-[url")):
            out.append(cssscan.Decl("background-image", "url(x)", False, line))
        elif utility.startswith("bg-") and ("/" in utility or utility.startswith("bg-[")):
            out.append(cssscan.Decl("background-color", "var(--tw-unknown)", False, line))
        elif utility in _TEXT_SIZES:
            out.append(cssscan.Decl("font-size", "%gpx" % _TEXT_SIZES[utility], False, line))
        elif utility in ("font-bold", "font-extrabold", "font-black"):
            out.append(cssscan.Decl("font-weight", "700", False, line))
    return out


def _exempt(node: Node) -> bool:
    for n in [node] + list(node.ancestors()):
        if n.has("disabled", "hidden") or (n.static("aria-hidden") or "") == "true" or (n.static("aria-disabled") or "") == "true":
            return True
        if n.lname in ("head", "script", "style", "title", "template", "svg", "option"):
            return True
    return False


def _cascade_index(entries: List[StyleEntry]):
    """Rules that can apply statically, keyed by what their last compound targets."""
    index = {}  # type: Dict[Tuple[str, str], list]
    for order, entry in enumerate(entries):
        if not entry.is_base() or entry.keyframes():
            continue
        for text in entry.rule.selectors:
            selector = parse_selector(text)
            last = selector.compounds[-1]
            if last.element or "+" in selector.combinators or "~" in selector.combinators or any(p != "root" for c in selector.compounds for p in c.pseudos):
                continue  # compound_matches never evaluates state pseudo-classes
            key = ("#", next(iter(last.ids))) if last.ids else (".", next(iter(last.classes))) if last.classes else ("t", last.tag)
            above = frozenset(name for compound in selector.compounds[:-1] for name in compound.classes)
            index.setdefault(key, []).append((specificity(selector), order, selector, entry, above))
    dark = any(d.prop == "color-scheme" and d.value.strip() == "dark" for e in entries for d in e.rule.decls)
    return index, root_variables(entries), dark


def _document_pass(ctx: Context, document: SourceFile, by_source: dict, report: _Reporter, used_entries: set, budget: List[int], cache: dict) -> None:
    sources, external = _linked_sheets(ctx, document)
    key = tuple(s.rel for s in sources)
    if key not in cache:  # pages that share their stylesheets share one index
        cache[key] = _cascade_index([e for s in sources for e in by_source.get(s.rel, ())])
    index, variables, dark = cache[key]
    dark = dark or any((n.static("name") or "") == "color-scheme" and (n.static("content") or "").startswith("dark") for n in document.scan.find("meta"))
    base = _Style()
    base.size, base.weight, base.image, base.off, base.variables = 16.0, 400, False, False, variables
    if not external and not dark:
        base.color, base.bg = colour.Color(0.0, 0.0, 0.0), colour.Color(1.0, 1.0, 1.0)
    computed = {}  # type: Dict[int, _Style]
    inherited = {}  # type: Dict[int, frozenset]  # class names on each node and its ancestors
    for node in document.scan.nodes:
        parent = computed.get(id(node.parent), base) if node.parent is not None else base
        classes = set(ctx.tokens(node))
        keys = [("t", node.lname), ("t", "")] + [(".", c) for c in classes]
        if node.static("id"):
            keys.append(("#", node.static("id")))
        matched = []
        ancestors = inherited.get(id(node.parent), frozenset())
        inherited[id(node)] = ancestors.union(classes) if classes else ancestors
        for key in keys:
            for item in index.get(key, ()):
                if item[4] <= ancestors:
                    budget[0] -= 1
                    if matches(node, item[2], classes, ctx.tokens):
                        matched.append(item)
        if budget[0] < 0:
            break
        matched.sort(key=lambda item: (item[0], item[1]))
        decls = []  # type: List[Tuple[int, int, cssscan.Decl, SourceFile]]
        for rank, (_weight, _order, _, entry, _above) in enumerate(matched):
            used_entries.add(id(entry.rule))
            decls.extend((2 if d.important else 0, rank, d, entry.source) for d in entry.rule.decls)
        top = len(matched)
        decls.extend((0, top, d, document) for d in _utility_decls(ctx.tokens(node), node.line))
        decls.extend((3 if d.important else 1, top + 1, d, document) for d in inline_decls(node))
        ordered = [(d, s) for _, _, d, s in sorted(decls, key=lambda item: (item[0], item[1]))]
        computed[id(node)] = style = _compute(node, parent, ordered)
        if style.off or style.color is None or style.bg is None or style.image or _exempt(node):
            continue
        if not any(re.search(r"[^\W_]", text) for text, _ in node.texts):
            continue
        where = style.color_at or style.bg_at
        if where is None:
            continue
        report.check(style.color, style.bg, style.size, style.weight, where[0], where[1], "on <%s> at %s:%d" % (node.lname, document.rel, node.line))


def _compute(node: Node, parent: _Style, decls) -> _Style:
    style = _Style(parent)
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
                style.off = style.off or float(value.rstrip("%")) < (100 if value.endswith("%") else 1)
            except ValueError:
                pass
        elif (d.prop == "display" and value == "none") or (d.prop == "visibility" and value == "hidden"):
            style.off = True
        elif d.prop in ("-webkit-text-fill-color", "background-clip", "-webkit-background-clip") and value in ("transparent", "text"):
            style.off = True
    kind, value_, line = background_of(plain, style.variables)
    if kind is not None:
        source = next((s for d, s in reversed(decls) if d.line == line and d.prop.startswith("background")), None)
        style.bg_at = (source, line) if source is not None else None
        if kind == "image":
            style.image = True
        elif kind == "unknown":
            style.bg = None
        elif value_ is not None and value_.a < 1:
            style.bg = colour.composite(value_, style.bg) if style.bg is not None else None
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


def _rule_pass(ctx: Context, report: _Reporter, used_entries: set) -> None:
    variables = root_variables(ctx.entries)
    page = None  # type: Optional[colour.Color]
    backgrounds, imagery = set(), False  # type: ignore[var-annotated]
    for entry in ctx.entries:
        if entry.keyframes():
            continue
        kind, value, _ = background_of(entry.rule.decls, variables)
        if kind == "image":
            imagery = True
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
        if fg is None or fg.a == 0:
            continue
        size, weight = _rule_metrics(entry, local)
        kind, bg, _ = background_of(entry.rule.decls, local)
        where = "in %s" % ", ".join(selectors[:2])
        if kind == "color" and bg.a == 1:
            report.check(fg, bg, size, weight, entry.source, fg_decl.line, where)
        elif kind is None and page is not None:
            on_page = any(s in ("body", "html", ":root") for s in selectors)
            shown = colour.composite(fg, page) if fg.a < 1 else fg
            fails_everywhere = not imagery and all(colour.contrast_ratio(shown, b) < required_ratio(size, weight) for b in backgrounds)
            if on_page or fails_everywhere:
                report.check(fg, page, size, weight, entry.source, fg_decl.line, where + " against the page background")


# --- pass 3: utility classes and inline styles outside documents ---------------

def _component_pass(ctx: Context, report: _Reporter) -> None:
    variables = root_variables(ctx.entries)
    for source in ctx.scripted():
        if source.is_document:
            continue
        for node in source.scan.nodes:
            own = _utility_decls(ctx.tokens(node), node.line) + inline_decls(node)
            fg_decl = next((d for d in reversed(own) if d.prop == "color"), None)
            if fg_decl is None or _exempt(node) or not (node.texts or node.exprs):
                continue
            bg, size, weight = None, None, None
            for current in [node] + list(node.ancestors()):
                decls = _utility_decls(ctx.tokens(current), current.line) + inline_decls(current)
                for d in decls:
                    if d.prop == "font-size" and size is None:
                        size = font_size_px(d.value)
                    elif d.prop == "font-weight" and weight is None:
                        weight = _weight(d.value, 400)
                if bg is None:
                    kind, value, _ = background_of(decls, variables)
                    if kind == "color":
                        bg = value
                    elif kind is not None:
                        break
            fg = parse(fg_decl.value, variables)
            if fg is None or bg is None:
                continue
            tag = node.lname if is_dom(node, source.dialect) else ""
            report.check(fg, bg, size or _HEADING_SIZES.get(tag, 16.0), weight or (700 if tag in _BOLD else 400), source, fg_decl.line, "on <%s>" % node.name)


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
