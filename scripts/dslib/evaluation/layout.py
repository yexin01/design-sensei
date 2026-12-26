"""Responsive behaviour, touch targets and typography (RESP-*, TYPO-*)."""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from .. import cssscan
from .colors import resolve, root_variables
from .common import font_size_px, inline_decls, is_dom, last_value, length_px, parse_selector, split_variants
from .context import Context, StyleEntry

_FIELDS = ("input", "select", "textarea")
_NON_TEXT_INPUTS = ("checkbox", "radio", "range", "submit", "button", "reset", "color", "file", "image", "hidden")
_BUTTON_CLASS = re.compile(r"(?:^(?:btn|button)|-(?:btn|button))(?:$|--[\w-]+$|-(?:xs|sm|md|lg|close|primary|secondary|ghost)$)")
_GENERIC_FAMILIES = {"inherit", "initial", "unset", "revert", "sans-serif", "serif", "monospace", "system-ui", "ui-sans-serif", "ui-serif", "ui-monospace", "ui-rounded",
                     "-apple-system", "blinkmacsystemfont", "cursive", "fantasy", "math", "emoji", "segoe ui emoji", "segoe ui symbol", "apple color emoji", "noto color emoji"}
_REFLEX = {"inter", "roboto", "arial", "helvetica", "helvetica neue", "segoe ui", "space grotesk", "fraunces", "instrument serif",
           "geist", "geist sans"}
_NEXT_FONT = re.compile(r"""import\s*\{([^{}]*)\}\s*from\s*["']next/font/google["']""")


# --- responsive ---------------------------------------------------------------

def _viewport(ctx: Context) -> None:
    for source in ctx.scripted():
        if source.whole_head and not any((n.static("name") or "").lower() == "viewport" for n in source.scan.find("meta")):
            ctx.add("RESP-001", source.rel, 1)


def _technique(ctx: Context) -> bool:
    for entry in ctx.entries:
        for name, params in entry.rule.context:
            if name == "container" or (name == "media" and re.search(r"width|height|orientation|aspect-ratio|hover|pointer", params)):
                return True
        for d in entry.rule.decls:
            value = d.value.lower()
            if re.search(r"clamp\(|(?<![\w-])(?:min|max)\(|\d(?:vw|vi|cqw|cqi|vmin|vmax)\b|minmax\(|auto-fit|auto-fill", value):
                return True
            if d.prop in ("max-width", "max-inline-size", "columns", "column-width") or (d.prop in ("width", "inline-size", "flex-basis") and value.endswith("%")):
                return True
            if d.prop in ("flex-wrap", "flex-flow") and "wrap" in value and "nowrap" not in value:
                return True
    return any(split_variants(t)[0] and split_variants(t)[0][0] in ("sm", "md", "lg", "xl", "2xl", "max-sm", "max-md", "max-lg") or t.startswith("flex-wrap")
               for t in ctx.all_tokens())


def _responsive(ctx: Context) -> None:
    sized = [e for e in ctx.entries if any(d.prop in ("width", "display", "grid-template-columns", "float", "position", "flex") for d in e.rule.decls)]
    # without a page it is a component or a fragment, which the page around it may well lay out
    if sized and any(s.is_document for s in ctx.scripted()) and not ctx.project.partial and not _technique(ctx):
        first = sized[0]
        ctx.add("RESP-002", first.source.rel, first.rule.line)


def _viewport_units(ctx: Context) -> None:
    for entry in ctx.entries:
        fallbacks = {d.prop for d in entry.rule.decls if re.search(r"\d(?:d|s|l)vh\b", d.value)}
        for d in entry.rule.decls:
            if d.prop != "content" and re.search(r"(?<![\d.])100vh\b", d.value) and d.prop not in fallbacks:
                ctx.add("RESP-003", entry.source.rel, d.line, "%s uses 100vh without a dvh/svh fallback (%s)" % (d.prop, entry.rule.selectors[0]))
    for source, node in ctx.nodes():
        tokens = ctx.tokens(node)
        screen = next((t for t in tokens if t in ("h-screen", "min-h-screen")), "")
        if screen and not any(re.search(r"h-(?:dvh|svh|lvh|\[100[dsl]vh\])$", t) for t in tokens):
            ctx.add("RESP-003", source.rel, node.line, "%s is 100vh; add %sdvh or %ssvh" % (screen, screen[:-6], screen[:-6]))
        for d in inline_decls(node):
            if re.search(r"(?<![\d.])100vh\b", d.value):
                ctx.add("RESP-003", source.rel, d.line, "inline %s uses 100vh" % d.prop)


def _field_selector(selector: str) -> bool:
    last = parse_selector(selector).compounds[-1]
    if last.element or any(re.match(r"type=(?:%s)$" % "|".join(_NON_TEXT_INPUTS), a) for a in last.attrs):
        return False
    return last.tag in _FIELDS


def _desktop_only(entry: StyleEntry) -> bool:
    return any(re.search(r"min-width|min-device-width|print|>=?\s*width|width\s*>", p) for p in entry.media())


def _small_fields(ctx: Context) -> None:
    variables = root_variables(ctx.entries)

    def size_of(entry: StyleEntry) -> Tuple[Optional[cssscan.Decl], Optional[float]]:
        d = last_value(entry.rule.decls, "font-size")
        return d, font_size_px(resolve(d.value, variables) or "") if d else None

    # a media query that gives the field 16px (on touch screens, on phones) has dealt with it
    raised = {s for e in ctx.entries if e.media() and not _desktop_only(e) and (size_of(e)[1] or 0) >= 16 for s in e.rule.selectors}
    for entry in ctx.entries:
        if entry.keyframes() or _desktop_only(entry) or not any(_field_selector(s) for s in entry.rule.selectors) or raised & set(entry.rule.selectors):
            continue
        d, size = size_of(entry)
        if d and size and size < 16:
            ctx.add("RESP-004", entry.source.rel, d.line, "%gpx text on %s" % (size, entry.rule.selectors[0]))
    for source, node in ctx.nodes():
        if node.lname not in _FIELDS or not is_dom(node, source.dialect) or (node.static("type") or "").lower() in _NON_TEXT_INPUTS:
            continue
        plain = [u for v, u in map(split_variants, ctx.tokens(node)) if not v]
        sizes = [12.0 if u == "text-xs" else 14.0 if u == "text-sm" else _arbitrary_size(u) for u in plain]
        small = [s for s in sizes if s and s < 16]
        small += [s for s in (font_size_px(d.value) for d in inline_decls(node) if d.prop == "font-size") if s and s < 16]
        touch = [u for v, u in map(split_variants, ctx.tokens(node)) if any(re.search(r"max-|coarse|touch|hover:none", part) for part in v)]
        if small and not any(u in ("text-base", "text-lg") or re.match(r"text-\d?xl$", u) or (_arbitrary_size(u) or 0) >= 16 for u in touch):
            ctx.add("RESP-004", source.rel, node.line, "%gpx text on <%s>" % (small[0], node.name))


def _arbitrary_size(utility: str) -> Optional[float]:
    m = re.match(r"^text-\[(\d*\.?\d+(?:px|rem))\]$", utility)
    return length_px(m.group(1)) if m else None


def _button_selector(selector: str) -> bool:
    last = parse_selector(selector).compounds[-1]
    if last.element:
        return False
    return last.tag == "button" or "role=button" in last.attrs or any(_BUTTON_CLASS.search(c) for c in last.classes)


def _too_small(decls: List[cssscan.Decl]) -> Optional[str]:
    values = {d.prop: d.value.strip().lower() for d in decls}
    width, height = length_px(values.get("width", "")), length_px(values.get("height", ""))
    if width is None or height is None or width >= 24 or height >= 24 or not width or not height:
        return None
    if any(k.startswith("padding") and v not in ("0", "0px") for k, v in values.items()):
        return None
    for name in ("min-width", "min-height"):
        if (length_px(values.get(name, "")) or 0) >= 24:
            return None
    return "%gx%g px" % (width, height)


def _targets(ctx: Context) -> None:
    for entry in ctx.entries:
        if entry.keyframes() or not any(_button_selector(s) for s in entry.rule.selectors):
            continue
        size = _too_small(list(entry.rule.decls))
        if size:
            ctx.add("RESP-005", entry.source.rel, entry.rule.line, "%s is %s" % (entry.rule.selectors[0], size))
    for source, node in ctx.nodes():
        if not is_dom(node, source.dialect) or not (node.lname == "button" or node.static("role") == "button"):
            continue
        size = _too_small(inline_decls(node))
        utilities = [u for v, u in map(split_variants, ctx.tokens(node)) if not v]
        if not any(re.match(r"^(?:p[xytrbl]?|min-[wh])-", u) for u in utilities):
            dims = {}
            for u in utilities:
                m = re.match(r"^(size|w|h)-(\d+(?:\.5)?)$", u)
                if m:
                    for key in (("w", "h") if m.group(1) == "size" else (m.group(1),)):
                        dims[key] = float(m.group(2)) * 4
            if len(dims) == 2 and max(dims.values()) < 24:
                size = "%gx%g px" % (dims["w"], dims["h"])
        if size:
            ctx.add("RESP-005", source.rel, node.line, "<%s> is %s" % (node.name, size))


def _fixed_widths(ctx: Context) -> None:
    # a sheet with a sideways scroller most likely put the wide thing inside it
    scrolling = {e.source.rel for e in ctx.entries if any(d.prop in ("overflow", "overflow-x") and re.search("auto|scroll", d.value) for d in e.rule.decls)}
    overridden = {s for e in ctx.entries if e.media() for s in e.rule.selectors if any(d.prop.endswith("width") for d in e.rule.decls)}
    for entry in ctx.entries:
        if not entry.is_base() or entry.keyframes() or entry.source.rel in scrolling or any(s in overridden for s in entry.rule.selectors):
            continue
        if any(d.prop in ("max-width", "max-inline-size") for d in entry.rule.decls):
            continue
        for d in entry.rule.decls:
            px = length_px(d.value) if d.prop in ("width", "min-width") else None
            drawn = parse_selector(entry.rule.selectors[0]).compounds[-1].tag in ("table", "pre", "svg", "canvas")  # they scroll or scale
            if px and px > (480 if d.prop == "width" else 400) and not drawn:
                ctx.add("RESP-006", entry.source.rel, d.line, "%s: %gpx on %s" % (d.prop, px, entry.rule.selectors[0]))


# --- typography ---------------------------------------------------------------

def _family(value: str, variables) -> str:
    text = resolve(value, variables)
    if not text:
        return ""
    parts = cssscan.split_list(text)
    return parts[0].strip().strip("'\"") if parts else ""


_SIZE = re.compile(r"^(?:\d*\.?\d+(?:px|rem|em|%|pt|vw|vh|vmin|cqi)|(?:clamp|calc|min|max)\(.*\)|(?:x{1,3}-)?(?:small|large)|medium|smaller|larger)(?:/.*)?$")


def _shorthand_family(value: str) -> str:
    """What follows the size and line height of a ``font`` shorthand; "" when the size cannot be told apart."""
    parts = cssscan.tokens(value)
    for i, part in enumerate(parts):
        if _SIZE.match(part):
            rest = parts[i + 1:]
            if part.endswith("/") or rest and rest[0].startswith("/"):
                rest = rest[2 if rest and rest[0] == "/" else 1:]
            return " ".join(rest)
    return ""


def _face(family: str) -> str:
    return re.sub(r"\s*(?:variable|var)$", "", family.lower())


def font_families(ctx: Context) -> List[Tuple[str, int, str]]:
    """(file, line, family) of every named (non-generic) primary family in use."""
    variables = root_variables(ctx.entries)
    out = []  # type: List[Tuple[str, int, str]]
    for entry, d in ctx.declarations():
        if entry.rule.selectors[0] == "@font-face":
            continue
        value = ""
        if d.prop == "font-family":
            value = _family(d.value, variables)
        elif d.prop == "font":
            value = _family(_shorthand_family(d.value), variables)
        low = value.lower()
        if value and low not in _GENERIC_FAMILIES and not re.search(r"icon|awesome|emoji|symbols|^katex_|^\$|^@|\(", low):
            out.append((entry.source.rel, d.line, value))
    for source in ctx.scripted():
        lines = None  # type: Optional[cssscan.Lines]
        for m in _NEXT_FONT.finditer(source.text):
            lines = lines or cssscan.Lines(source.text)
            for name in m.group(1).split(","):
                name = name.split(" as ")[0].strip()
                if name:
                    out.append((source.rel, lines.at(m.start()), name.replace("_", " ")))
    return out


def _typography(ctx: Context) -> None:
    variables = root_variables(ctx.entries)
    families = font_families(ctx)
    for page in ctx.per_page(families):
        first: Dict[str, Tuple[str, int, str]] = {}
        for item in page:
            first.setdefault(_face(item[2]), item)
        if len(first) > 3:
            fourth, names = list(first.values())[3], sorted((item[2] for item in first.values()), key=str.lower)
            ctx.add("TYPO-001", fourth[0], fourth[1], "%d different font families on one page or file: %s" % (len(first), ", ".join(names[:6])), once=True)
    used: Dict[str, Tuple[str, int, str]] = {}
    for item in families:
        used.setdefault(_face(item[2]), item)
    text_families = [used[low] for low in sorted(used) if not re.search(r"mono|code|courier|consolas|menlo", low)]
    if text_families and all(_face(item[2]) in _REFLEX for item in text_families):
        path, line, _ = text_families[0]
        ctx.add("TYPO-005", path, line, "heuristic: the only typefaces are default or reflex choices (%s)" % ", ".join(item[2] for item in text_families))

    fixed = []
    for entry, d in ctx.declarations():
        if d.prop == "font-size" and re.match(r"^\d+(?:\.\d+)?px$", d.value.strip()):
            fixed.append((entry.source.rel, d.line))
    for page in ctx.per_page(fixed):
        if len(page) > 10:
            ctx.add("TYPO-002", page[10][0], page[10][1], "%d fixed px font sizes" % len(page), once=True)

    for entry in ctx.entries:
        if (entry.rule.selectors[0] == "@font-face" and not any(d.prop == "font-display" for d in entry.rule.decls)
                and any(d.prop == "src" and "url(" in d.value for d in entry.rule.decls)):  # a local() face downloads nothing
            ctx.add("TYPO-003", entry.source.rel, entry.rule.line)

    for entry in ctx.entries:
        selectors = " ".join(entry.rule.selectors)
        if entry.keyframes() or selectors.startswith("@") or re.search(r"sr-only|visually-hidden|\bsu[pb]\b|::-webkit", selectors) or any("print" in p for p in entry.media()):
            continue
        for d in entry.rule.decls:
            if d.prop == "font-size":
                text = d.value
            elif d.prop == "font":
                m = re.search(r"(?:^|\s)(\d*\.?\d+(?:px|rem|pt))(?=\s|/)", d.value)
                text = m.group(1) if m else ""
            else:
                continue
            size = font_size_px(resolve(text, variables) or "")
            if size and 0 < size < 12:
                ctx.add("TYPO-004", entry.source.rel, d.line, "%gpx text on %s" % (round(size, 1), entry.rule.selectors[0]))
    for source, node in ctx.nodes():
        sizes = [_arbitrary_size(u) for u in (split_variants(t)[1] for t in ctx.tokens(node))]
        sizes += [font_size_px(d.value) for d in inline_decls(node) if d.prop == "font-size"]
        small = [s for s in sizes if s and 0 < s < 12]
        if small:
            ctx.add("TYPO-004", source.rel, node.line, "%gpx text on <%s>" % (small[0], node.name))


def check(ctx: Context) -> None:
    _viewport(ctx)
    _responsive(ctx)
    _viewport_units(ctx)
    _small_fields(ctx)
    _targets(ctx)
    _fixed_widths(ctx)
    _typography(ctx)


__all__ = ["check"]

