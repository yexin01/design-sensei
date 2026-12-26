"""Responsive behaviour, touch targets and typography (RESP-*, TYPO-*)."""

from __future__ import annotations

import itertools
import re
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .. import cssscan
from ..htmlscan import Node
from .colors import resolve, root_variables
from .common import (MAX_CANDIDATES, NUMBER, Selector, SelectorIndex, covers, font_size_px, inline_decls, is_dom, last_value, length_px, matches, parse_selector, specificity,
                     split_variants)
from .context import Context, StyleEntry
from .project import SourceFile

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


def _on_phones(variants: Sequence[str]) -> bool:
    """Do these variants limit a utility to small or touch screens?"""
    return any(re.search(r"max-|coarse|touch|hover:none", part) for part in variants)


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
        touch = [u for v, u in map(split_variants, ctx.tokens(node)) if _on_phones(v)]
        if small and not any(u in ("text-base", "text-lg") or re.match(r"text-\d?xl$", u) or (_arbitrary_size(u) or 0) >= 16 for u in touch):
            ctx.add("RESP-004", source.rel, node.line, "%gpx text on <%s>" % (small[0], node.name))


def _arbitrary_size(utility: str) -> Optional[float]:
    m = re.match(r"^text-\[(" + NUMBER + r"(?:px|rem))\]$", utility)
    return length_px(m.group(1)) if m else None


def _button_selector(selector: str) -> bool:
    last = parse_selector(selector).compounds[-1]
    if last.element:
        return False
    return last.tag == "button" or "role=button" in last.attrs or any(_BUTTON_CLASS.search(c) for c in last.classes)


_BLOCKS = ("block", "inline-block", "flex", "inline-flex", "grid", "inline-grid")
_NEGATIVE = re.compile(r"(?:^|\s)-\d|calc\([^)]*-")
# utilities that let a layer stick out of the element it belongs to
_STICKS_OUT = re.compile(r"^-(?:inset|m|top|right|bottom|left)[xytrbl]?-|^(?:inset|m)[xy]?-\[-")


def _makes_room(decls: Iterable[cssscan.Decl]) -> bool:
    """Would these declarations give a small box a size that is easy to hit?"""
    for d in decls:
        value = d.value.strip().lower()
        if re.match(r"(?:min-)?(?:width|height|inline-size|block-size)$", d.prop):
            px = length_px(value)
            if px is None or px >= 24:
                return True
        elif d.prop.startswith("padding") and value not in ("0", "0px"):
            return True
    return False


def _too_small(decls: Iterable[cssscan.Decl]) -> Optional[str]:
    values = {d.prop: d.value.strip().lower() for d in decls}
    width, height = (length_px(values.get(name, values.get(logical, ""))) for name, logical in (("width", "inline-size"), ("height", "block-size")))
    if width is None or height is None or width >= 24 or height >= 24 or not width or not height or max(width, height) <= 1:
        return None  # 1 px: hidden from view, or until it gets the focus
    if any(k.startswith("padding") and v not in ("0", "0px") for k, v in values.items()):
        return None
    if any((length_px(values.get(name, "")) or 0) >= 24 for name in ("min-width", "min-height", "min-inline-size", "min-block-size")):
        return None
    return "%gx%g px" % (width, height)


def _in_a_sentence(link: Node) -> bool:
    """A target among words is exempt from the minimum size: the line height sets it."""
    return link.parent is not None and any(len(text.strip()) > 1 for text, _ in link.parent.texts)


class _Boxes(object):
    """What the stylesheets say about the size of an element, and about layers that make its hit area larger."""

    def __init__(self, ctx: Context):
        self.ctx = ctx
        sized: List[Tuple[str, Tuple[int, StyleEntry, Selector]]] = []
        layers: List[Tuple[str, str]] = []
        for order, entry in enumerate(ctx.entries):
            if entry.keyframes():
                continue
            values = {d.prop: d.value.strip().lower() for d in entry.rule.decls}
            for text in entry.rule.selectors:
                if parse_selector(text).compounds[-1].element:
                    if values.get("position") == "absolute" and any(_NEGATIVE.search(v) for p, v in values.items() if p.startswith(("inset", "top", "left", "right", "bottom", "margin"))):
                        base = re.sub(r"::?[\w-]+$", "", text) or "*"
                        layers.append((base, base))
                elif any(re.match(r"(?:min-)?(?:width|height|inline-size|block-size)$|padding|display$", p) for p in values):
                    sized.append((text, (order, entry, parse_selector(text))))
        self.sized = SelectorIndex(sized)
        self.layers = SelectorIndex(layers)

    def reaches_out(self, selector: str) -> bool:
        """Does a ::before or ::after of the same elements stick out of them and take the taps around them?"""
        return any(covers(base, selector) for base in itertools.islice(self.layers.candidates(selector), MAX_CANDIDATES))

    def size_of(self, source: SourceFile, node: Node, sheets: Optional[List[SourceFile]]) -> Tuple[Optional[StyleEntry], str, str]:
        """(the rule that sets the width, its selector, the size) when the matching rules add up to a small box."""
        classes = self.ctx.tokens(node)
        own = set(classes)
        found = []
        for order, entry, selector in itertools.islice(self.sized.matching(node, classes), MAX_CANDIDATES):
            if (entry.sheet.scoped and entry.source is not source or sheets is not None and entry.source not in sheets
                    or not matches(node, selector, own, self.ctx.tokens)):
                continue
            if not entry.is_base():
                if not _desktop_only(entry) and _makes_room(entry.rule.decls):  # larger on touch screens, or on phones
                    return None, "", ""
                continue
            found.append((specificity(selector), order, entry))
        found.sort(key=lambda item: item[:2])
        decls = {}  # type: Dict[str, cssscan.Decl]
        for d in (d for _, _, entry in found for d in entry.rule.decls):
            if d.important or d.prop not in decls or not decls[d.prop].important:
                decls[d.prop] = d
        size = _too_small(decls.values())
        display = decls["display"].value.strip().lower() if "display" in decls else ""
        if not size or node.lname == "a" and (display not in _BLOCKS or display.startswith("inline") and _in_a_sentence(node)):
            return None, "", ""
        entry = next(e for _, _, e in reversed(found) if any(d.prop in ("width", "inline-size") for d in e.rule.decls))
        text = next((t for t in entry.rule.selectors if matches(node, parse_selector(t), own, self.ctx.tokens)), entry.rule.selectors[0])
        return entry, text, size


_SIZE_UTILITY = re.compile(r"^(?:(?:min-)?[wh]|size|p[xytrbl]?)-(?:(\d+(?:\.\d+)?)|px|\[(" + NUMBER + r"(?:px|rem))\]|.+)$")


def _enlarges(utility: str) -> bool:
    """Might this utility make a small box easy to hit: ``size-11``, ``p-3``, ``h-[var(--row)]``; not ``size-4`` or ``p-0``?"""
    m = _SIZE_UTILITY.match(utility)
    if not m or utility.endswith("-px"):
        return False
    size = float(m.group(1)) * 4 if m.group(1) else length_px(m.group(2)) if m.group(2) else None
    return size is None or size >= (1 if utility[0] == "p" else 24)


def _targets(ctx: Context) -> None:
    boxes = _Boxes(ctx)
    reported = set()  # type: set  # ids of the rules that have a finding
    for entry in ctx.entries:
        named = [] if entry.keyframes() else [s for s in entry.rule.selectors if _button_selector(s)]
        size = _too_small(entry.rule.decls) if named else None
        if size and not boxes.reaches_out(named[0]):
            reported.add(id(entry.rule))
            ctx.add("RESP-005", entry.source.rel, entry.rule.line, "%s is %s" % (named[0], size))
    for source in ctx.scripted():
        sheets = ctx.linked(source)[0] if source.is_document else None
        for node in source.scan.nodes:
            if not is_dom(node, source.dialect) or not (node.lname in ("button", "summary") or node.static("role") == "button" or node.lname == "a" and node.has("href")):
                continue
            tokens = [split_variants(t) for t in ctx.tokens(node)]
            if any(_on_phones(v) and _enlarges(u) or not v and u == "sr-only" for v, u in tokens):
                continue
            if any(v and v[-1] in ("before", "after") and _STICKS_OUT.match(u) for v, u in tokens) or any(
                    "absolute" in ctx.tokens(child) and any(_STICKS_OUT.match(t) for t in ctx.tokens(child)) for child in node.children):
                continue  # a layer that sticks out takes the taps around it
            rule, selector, size = boxes.size_of(source, node, sheets)
            if rule is not None:
                if id(rule.rule) not in reported and not boxes.reaches_out(selector):
                    reported.add(id(rule.rule))
                    ctx.add("RESP-005", rule.source.rel, rule.rule.line, "%s is %s, on <%s> at %s:%d" % (selector, size, node.name, source.rel, node.line))
                continue
            if node.lname == "a":
                continue
            own_size = _too_small(inline_decls(node))
            utilities = [u for v, u in tokens if not v]
            if not any(u.startswith(("p", "min-")) and _enlarges(u) for u in utilities):
                dims = {}
                for u in utilities:
                    m = re.match(r"^(size|w|h)-(\d+(?:\.5)?)$", u)
                    if m:
                        for key in (("w", "h") if m.group(1) == "size" else (m.group(1),)):
                            dims[key] = float(m.group(2)) * 4
                if len(dims) == 2 and max(dims.values()) < 24:
                    own_size = "%gx%g px" % (dims["w"], dims["h"])
            if own_size:
                ctx.add("RESP-005", source.rel, node.line, "<%s> is %s" % (node.name, own_size))


_WIDEST = {"width": 480, "min-width": 400}  # px that still fit a phone
_WIDTH_UTILITY = re.compile(r"^(min-)?w-\[(" + NUMBER + r"(?:px|rem))\]$")
_SCROLLS_OR_SCALES = ("table", "pre", "svg", "canvas")
# components that hold what is wider than they are; not TableOfContents, or those that move something with the scroll position or are a button for it
_SCROLLER = re.compile(r"Carousel|Swiper|Slide(?:r|show)|Marquee|SimpleBar|Table(?!OfContents)"
                       r"|(?<!On)(?<!No)(?<!Smooth)(?<!Parallax)Scroll(?!(?:ed|To|Up|Down|Top|Bottom|In|Button|Link|Hint|Cue|Arrow|Indicator|Progress|Spy|Trigger|Reveal|Fade|Blur|Zoom|Scale|"
                       r"Expand|Rotat\w*|Stack|Float|Text|Anim\w*|Motion|Effects?|Smooth\w*|Velocity|Parallax|Based|Linked|Driven|Story|Section|Scene|Restor\w*|Lock|Provider|Listener)(?![a-z]))")
_DRAWN_ONCE = re.compile(r"\bImageResponse\b|\bsatori\b|[\"']remotion[\"']")  # a social card or a video frame has one size


def _too_wide(prop: str, value: str) -> Optional[float]:
    px = length_px(value) if prop in _WIDEST else None
    return px if px and px > _WIDEST[prop] else None


class _Room(object):
    """Whether something around an element lets it be wider than the screen: it scrolls, clips, or is not shown on a phone.
    Each element is looked at once, however many wide ones it holds."""

    def __init__(self, ctx: Context):
        self.ctx = ctx
        self.known = {}  # type: Dict[int, bool]

    def holds(self, node: Node) -> bool:
        return (node.lname == "table" or node.name[:1].isupper() and bool(_SCROLLER.search(node.name))
                or any(t == "hidden" or re.match(r"overflow-(?:x-)?(?:auto|scroll|hidden|clip)$", t) for t in self.ctx.tokens(node)))

    def around(self, node: Node) -> bool:
        passed, found = [], False
        for above in node.ancestors():
            if id(above) in self.known:
                found = self.known[id(above)]
                break
            passed.append(above)
            if self.holds(above):
                found = True
                break
        self.known.update((id(above), found) for above in passed)
        return found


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
            px = _too_wide(d.prop, d.value)
            if px and parse_selector(entry.rule.selectors[0]).compounds[-1].tag not in _SCROLLS_OR_SCALES:
                ctx.add("RESP-006", entry.source.rel, d.line, "%s: %gpx on %s" % (d.prop, px, entry.rule.selectors[0]))
    capped = {parse_selector(s).compounds[-1].tag for e in ctx.entries if any(d.prop in ("max-width", "max-inline-size") for d in e.rule.decls)
              for s in e.rule.selectors}
    room = _Room(ctx)
    drawn_once = {source.rel for source in ctx.scripted() if _DRAWN_ONCE.search(source.text)}
    for source, node in ctx.nodes():
        tokens = [split_variants(t) for t in ctx.tokens(node)]
        own = {u for v, u in tokens if not v}
        # Tailwind's base styles cap the width of images and videos
        written = [] if node.lname in ("img", "video") else [(m.group(1) or "") + "width: " + m.group(2) for m in map(_WIDTH_UTILITY.match, sorted(own)) if m]
        decls = inline_decls(node)
        written += [] if any(d.prop == "max-width" for d in decls) else ["%s: %s" % (d.prop, d.value) for d in decls if d.prop in _WIDEST]
        wide = [text for text in written if _too_wide(*text.split(": "))]
        if not wide or not is_dom(node, source.dialect) or node.lname in _SCROLLS_OR_SCALES or node.lname in capped or source.rel in drawn_once:
            continue
        # narrower at some width, capped, not shown on a phone, or decoration that lies outside the flow
        if (any(u.startswith("max-w-") or v and re.match(r"(?:min-)?w-", u) for v, u in tokens) or own & {"absolute", "fixed", "hidden"}
                or node.static("aria-hidden") == "true" or room.around(node)):
            continue
        ctx.add("RESP-006", source.rel, node.line, "%s on <%s>" % (wide[0], node.name))


# --- typography ---------------------------------------------------------------

def _family(value: str, variables) -> str:
    text = resolve(value, variables)
    if not text:
        return ""
    parts = cssscan.split_list(text)
    return parts[0].strip().strip("'\"") if parts else ""


_SIZE = re.compile(r"^(?:" + NUMBER + r"(?:px|rem|em|%|pt|vw|vh|vmin|cqi)|(?:clamp|calc|min|max)\(.*\)|(?:x{1,3}-)?(?:small|large)|medium|smaller|larger)(?:/.*)?$")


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
                m = re.search(r"(?:^|\s)(" + NUMBER + r"(?:px|rem|pt))(?=\s|/)", d.value)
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

