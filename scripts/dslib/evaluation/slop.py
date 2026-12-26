"""AI-slop tells (SLOP-*, advisory) and art-direction signals (ART-*).

These are heuristics about *defaults*: patterns that often mean nobody made a decision.
Any one of them can be a deliberate, good choice, so they never fail a run. Each needs a
threshold or a combination of signals before it fires, to stay quiet on considered work.
"""

from __future__ import annotations

import html
import re
from typing import Dict, List, Optional, Set, Tuple

from .. import color as colour
from .. import cssscan
from ..htmlscan import Node
from .colors import background_of, parse, resolve, root_variables
from .common import (expand_is, icon_imports, inline_decls, is_icon, length_px, matches, parse_selector, split_variants, visible_text_nodes)
from .context import Context, StyleEntry
from .project import SourceFile

_GRADIENT_FUNC = re.compile(r"(?:linear|radial|conic)-gradient\(", re.IGNORECASE)
_TW_FROM = re.compile(r"^from-(indigo|violet|purple|fuchsia)-[4-7]00$")
_TW_TO = re.compile(r"^(?:to|via)-(indigo|violet|purple|fuchsia|pink|blue)-[4-7]00$")
_HEADINGISH = re.compile(r"(?<![a-z])(?:h[1-3])(?![a-z0-9])|title|headline|heading|hero|display")
_CARD_CLASS = re.compile(r"^(?!(?:bg|text|border|ring|from|via|to|fill|stroke|shadow|outline)-)(?:.*-)?card$|^card(?:--[\w-]+)?$")  # not bg-card
_CARDISH = re.compile(r"card|feature|tile|testimonial|pricing|service", re.IGNORECASE)
_NOT_A_CARD = re.compile(r"blockquote|\bcode\b|\bpre\b|active|current|selected|aria-|nav|tab(?!le)|alert|callout|note|admonition|quote|:hover|:focus", re.IGNORECASE)
_EMOJI = "[\U0001F300-\U0001FAFF\u2600-\u2604\u2607-\u2712\u2719-\u27bf\u2b50\u2b55]"
_EMOJI_ONLY = re.compile(r"^\s*%s[\ufe0f\u200d%s]*\s*$" % (_EMOJI, _EMOJI[1:-1]))
_EMOJI_LEADS = re.compile(r"^\s*%s" % _EMOJI)
_EYEBROW_CLASS = re.compile(r"eyebrow|kicker|overline|badge|pill|tagline|(?:^|-)label$")
_PLACEHOLDERS = (
    ("placeholder person", re.compile(r"\b(?:John|Jane) Doe\b")),
    ("placeholder company", re.compile(r"\bAcme\b")),
    ("placeholder brand", re.compile(r"\b(?:Your (?:Company|Brand|Logo)(?: Name)?|Company Name)\b")),
    ("round invented statistic", re.compile(r"(?<![\d,.])(?:10,?000|25,?000|50,?000|100,?000|1,?000,?000|10[kK]|50[kK]|100[kK]|1M)\+\s*(?:happy |active |satisfied )?"
                                            r"(?:users|customers|teams|developers|businesses|companies|creators|downloads)\b")),
    ("unbacked reliability figure", re.compile(r"(?<![\d.])(?:99\.9{1,3}%|100%\s+(?:satisfaction|guaranteed))")),
)
_ARROWS = ("→", "➔", "➜", "⟶", "»", "↗")
_ARROW_ICONS = re.compile(r"^(?:Arrow(?:Up)?Right|ArrowRightIcon|ArrowLongRightIcon|MoveRight|ChevronRight(?:Icon)?|FiArrowRight|FaArrowRight|MdArrowForward)$")
_SERIF = {"fraunces", "instrument serif", "playfair display", "cormorant", "cormorant garamond", "lora", "newsreader", "dm serif display", "eb garamond",
          "libre baskerville", "merriweather", "source serif 4", "young serif", "serif"}


def _heuristic(text: str) -> str:
    return "heuristic: " + text


# --- colour helpers ---------------------------------------------------------

def _stops(value: str, variables: Dict[str, str]) -> List[colour.Color]:
    text = resolve(value, variables) or value
    out = []
    for m in re.finditer(r"#[0-9a-fA-F]{3,8}\b|(?:rgb|hsl|oklch|oklab)a?\([^()]*\)|\b(?:purple|violet|indigo|blueviolet|fuchsia|magenta|hotpink|deeppink)\b", text):
        found = colour.parse_color(m.group(0))
        if found is not None and found.a > 0.3:
            out.append(found)
    return out


def _is_purple(c: colour.Color) -> bool:
    lightness, chroma, hue = colour.color_to_oklch(c)
    return 0.35 <= lightness <= 0.82 and chroma >= 0.14 and 270 <= hue <= 325


def _is_companion(c: colour.Color) -> bool:
    lightness, chroma, hue = colour.color_to_oklch(c)
    return chroma >= 0.1 and 235 <= hue <= 360


def _gradient_values(entry: StyleEntry):
    for d in entry.rule.decls:
        if (d.prop in ("background", "background-image", "border-image") or d.prop.startswith("--")) and _GRADIENT_FUNC.search(d.value):
            yield d


# --- individual tells -------------------------------------------------------

def _purple_gradients(ctx: Context, variables: Dict[str, str]) -> None:
    for entry in ctx.entries:
        for d in _gradient_values(entry):
            # one gradient of only these hues: a rainbow or a mesh of single colours is something else
            layers = (_stops(layer, variables) for layer in cssscan.split_list(d.value))
            if any(len(stops) >= 2 and any(map(_is_purple, stops)) and all(_is_purple(s) or _is_companion(s) for s in stops) for stops in layers):
                ctx.add("SLOP-001", entry.source.rel, d.line, _heuristic("indigo/violet/purple gradient on %s" % entry.rule.selectors[0]))
    for source, node in ctx.nodes():
        utilities = [u for _, u in map(split_variants, ctx.tokens(node))]
        start = next((u for u in utilities if _TW_FROM.match(u)), None)
        end = next((u for u in utilities if _TW_TO.match(u)), None)
        if start and end:
            ctx.add("SLOP-001", source.rel, node.line, _heuristic("Tailwind %s %s gradient" % (start, end)))


def _clipped_headlines(ctx: Context) -> None:
    for entry in ctx.entries:
        clip = next((d for d in entry.rule.decls if d.prop in ("background-clip", "-webkit-background-clip") and "text" in d.value), None)
        if clip and any(True for _ in _gradient_values(entry)) and _HEADINGISH.search(" ".join(entry.rule.selectors).lower()):
            ctx.add("SLOP-002", entry.source.rel, clip.line, _heuristic("gradient-clipped text on %s" % entry.rule.selectors[0]))
    for source, node in ctx.nodes():
        utilities = {u for _, u in map(split_variants, ctx.tokens(node))}
        if "bg-clip-text" in utilities and any(u.startswith(("bg-gradient", "bg-linear", "from-")) for u in utilities):
            if any(re.match(r"^h[1-3]$", n.lname) or _HEADINGISH.search(" ".join(ctx.tokens(n)).lower()) for n in [node] + list(node.ancestors())):
                ctx.add("SLOP-002", source.rel, node.line, _heuristic("gradient-clipped headline text"))


def _centred(ctx: Context, node: Node, centering: List[Tuple[str, StyleEntry]]) -> bool:
    for current in [node] + list(node.ancestors()):
        if current.lname in ("body", "html"):
            break
        tokens = ctx.tokens(current)
        if "text-center" in tokens or any(d.prop == "text-align" and d.value == "center" for d in inline_decls(current)):
            return True
        classes = set(tokens)
        if any(matches(current, parse_selector(sel), classes, ctx.tokens) for sel, _ in centering):
            return True
    return False


def _has_icon(node: Node, icons: set) -> bool:
    for child in node.descendants():
        if child.lname == "svg" or is_icon(child, icons):
            return True
        if any("icon" in t.lower() for t in (child.static("class", "className") or "").split()):
            return True
        if any(_EMOJI_ONLY.match(t) for t, _ in child.texts):
            return True
    return False


def _icon_card(node: Node, icons: set) -> bool:
    return (_has_icon(node, icons) and any(d.lname in ("h2", "h3", "h4") for d in node.descendants())
            and any(d.lname == "p" for d in node.descendants()))


def _array_of_three_icon_items(code: str) -> bool:
    for m in re.finditer(r"\b(?:const|let)\s+\w+\s*(?::[^=\n]+)?=\s*\[", code):
        level, i, items, start = 1, m.end(), [], 0
        while i < len(code) and level:
            ch = code[i]
            if ch in "[{(":
                if level == 1 and ch == "{":
                    start = i
                level += 1
            elif ch in "]})":
                level -= 1
                if level == 1 and ch == "}":
                    items.append(code[start:i])
            i += 1
        if len(items) == 3 and all(re.search(r"\bicon\s*:", item) for item in items):
            return True
    return False


def _hero_and_three_cards(ctx: Context) -> None:
    centering = [(sel, e) for e in ctx.entries if any(d.prop == "text-align" and d.value == "center" for d in e.rule.decls) for sel in e.rule.selectors]
    for source in ctx.scripted():
        h1 = next((n for n in source.scan.nodes if n.lname == "h1"), None)
        if h1 is None or not _centred(ctx, h1, centering):
            continue
        icons = icon_imports(source)
        for node in source.scan.nodes:
            kids = node.children
            if node.line >= h1.line and len(kids) == 3 and len({(k.name, tuple(ctx.tokens(k))) for k in kids}) == 1 and all(_icon_card(k, icons) for k in kids):
                ctx.add("SLOP-004", source.rel, node.line, _heuristic("centred hero followed by three identical icon cards"))
                return
        if _array_of_three_icon_items(source.scan.code) and any(".map(" in expr for n in source.scan.nodes for expr, _ in n.exprs):
            ctx.add("SLOP-004", source.rel, h1.line, _heuristic("centred hero with three mapped icon feature cards"))
            return


def _card_like(ctx: Context, node: Node) -> bool:
    if node.name == "Card":
        return True
    if node.lname in ("button", "input", "select", "textarea"):
        return False
    utilities = {u for v, u in map(split_variants, ctx.tokens(node)) if not v}
    if any(_CARD_CLASS.search(u) and "__" not in u for u in utilities):
        return True
    return (any(u.startswith("rounded") for u in utilities) and any(u == "shadow" or u.startswith("shadow-") and u != "shadow-none" for u in utilities)
            and "border" in utilities)


def _cards(ctx: Context) -> None:
    recipes = {}  # type: Dict[Tuple[str, str, str], List[Tuple[str, int]]]
    for entry in ctx.entries:
        values = {d.prop: " ".join(d.value.split()) for d in entry.rule.decls}
        recipe = (values.get("border-radius", ""), values.get("box-shadow", ""), values.get("border", ""))
        if all(v and v not in ("none", "0") for v in recipe) and entry.is_base():
            recipes.setdefault(recipe, []).append((entry.source.rel, entry.rule.line))
    for places in recipes.values():
        for page in ctx.per_page(places):
            if len(page) >= 4:
                ctx.add("SLOP-005", page[3][0], page[3][1], _heuristic("the same radius + shadow + border recipe in %d rules" % len(page)), once=True)
    utility = {}  # type: Dict[Tuple[str, ...], List[Tuple[str, int]]]
    for source, node in ctx.nodes():
        if _card_like(ctx, node):
            key = tuple(sorted(u for u in ctx.tokens(node) if u.startswith(("rounded", "shadow", "border"))))
            if key:
                utility.setdefault(key, []).append((source.rel, node.line))
    for places in utility.values():
        for page in ctx.per_page(places):
            if len(page) >= 6:
                ctx.add("SLOP-005", page[5][0], page[5][1], _heuristic("the same card utilities repeated %d times" % len(page)), once=True)


def _emoji_icons(ctx: Context) -> None:
    for source in ctx.scripted():
        found = []  # type: List[int]
        for node in source.scan.nodes:
            if re.match(r"^h[2-5]$", node.lname):
                if node.texts and _EMOJI_LEADS.match(node.texts[0][0]):
                    found.append(node.line)
                continue
            if node.texts and all(_EMOJI_ONLY.match(t) for t, _ in node.texts) and not node.children and node.parent is not None:
                if any(re.match(r"^h[2-5]$", s.lname) for s in node.parent.children):
                    found.append(node.line)
        for offset, line, value in source.scan.strings:
            if _EMOJI_ONLY.match(value) and re.search(r"\bicon\s*:\s*$", source.text[max(0, offset - 20):offset]):
                found.append(line)
        if len(found) >= 3:
            ctx.add("SLOP-006", source.rel, sorted(found)[0], _heuristic("%d emoji used as feature icons" % len(found)))


def _is_eyebrow(ctx: Context, node: Node, uppercase: List[str]) -> bool:
    text = node.text()
    if not text or len(text) > 48 or re.match(r"^h[1-6]$", node.lname):
        return False
    tokens = ctx.tokens(node)
    if any(_EYEBROW_CLASS.search(t) for t in tokens):
        return True
    utilities = {u for _, u in map(split_variants, tokens)}
    small = utilities & {"text-xs", "text-sm"}
    if small and ("uppercase" in utilities or "rounded-full" in utilities):
        return True
    classes = set(tokens)
    return bool(classes) and any(matches(node, parse_selector(sel), classes, ctx.tokens) for sel in uppercase)


def _eyebrows(ctx: Context) -> None:
    uppercase = [sel for e in ctx.entries if any(d.prop == "text-transform" and d.value == "uppercase" for d in e.rule.decls) for sel in e.rule.selectors]
    for source in ctx.scripted():
        headings, labelled = 0, []
        position = {}  # type: Dict[int, int]  # of every child, so a flat page stays linear
        for node in source.scan.nodes:
            if node.lname not in ("h1", "h2") or node.parent is None:
                continue
            headings += 1
            siblings = node.parent.children
            if id(node) not in position:
                position.update((id(child), i) for i, child in enumerate(siblings))
            at = position.get(id(node), 0)
            if at and _is_eyebrow(ctx, siblings[at - 1], uppercase):
                labelled.append(node.line)
        if len(labelled) >= 3 and len(labelled) >= 0.75 * headings:
            ctx.add("SLOP-007", source.rel, labelled[0], _heuristic("an eyebrow label sits above %d of %d headings" % (len(labelled), headings)))


def _side_tabs(ctx: Context, variables: Dict[str, str]) -> None:
    for entry in ctx.entries:
        selectors = " ".join(entry.rule.selectors)
        if _NOT_A_CARD.search(selectors) or entry.keyframes():
            continue
        for d in entry.rule.decls:
            if d.prop not in ("border-left", "border-inline-start"):
                continue
            parts = cssscan.tokens(resolve(d.value, variables) or "")
            width = next((length_px(p) for p in parts if length_px(p) is not None), 0)
            tint = next((c for c in map(colour.parse_color, parts) if c is not None), None)
            props = {x.prop for x in entry.rule.decls}
            cardish = _CARDISH.search(selectors) or {"border-radius", "box-shadow"} <= props
            if width and width >= 3 and tint is not None and colour.color_to_oklch(tint)[1] >= 0.08 and cardish:
                ctx.add("SLOP-009", entry.source.rel, d.line, _heuristic("coloured side-tab border on %s" % entry.rule.selectors[0]))
    seen = []  # type: List[Tuple[str, int]]
    for source, node in ctx.nodes():
        utilities = {u for v, u in map(split_variants, ctx.tokens(node)) if not v}
        tinted = any(re.match(r"^border(?:-l)?-(?!(?:slate|gray|zinc|neutral|stone)-)[a-z]+-[3-8]00$", u) for u in utilities)
        cardish = node.lname != "blockquote" and (any(u.startswith(("rounded", "shadow")) for u in utilities) or _card_like(ctx, node))
        if utilities & {"border-l-4", "border-l-8"} and tinted and cardish:
            seen.append((source.rel, node.line))
    for path, line in seen:
        ctx.add("SLOP-009", path, line, _heuristic("coloured side-tab border on a card"))


def _uniform_spacing(ctx: Context) -> None:
    spacing = []  # type: List[Tuple[str, int, object, bool]]  # (file, line, step, whether it is a gap)
    for entry, d in ctx.declarations():
        if entry.keyframes() or not (d.prop in ("gap", "row-gap", "column-gap", "grid-gap") or d.prop.startswith(("padding", "margin"))):
            continue
        # a token scale is a decision
        steps = ("token", d.value) if "var(" in d.value else [px for px in map(length_px, d.value.split()) if px]
        spacing.extend((entry.source.rel, d.line, step, "gap" in d.prop and "var(" not in d.value) for step in steps)
    for page in ctx.per_page(spacing):
        gaps = [item for item in page if item[3]]
        if len(gaps) >= 6 and len({g[2] for g in gaps}) == 1 and len({item[2] for item in page}) <= 2:
            ctx.add("SLOP-010", gaps[5][0], gaps[5][1], _heuristic("every gap, padding and margin uses the same %gpx rhythm" % gaps[0][2]), once=True)
    utilities = []  # type: List[Tuple[str, int, str, bool]]
    for source, node in ctx.nodes():
        for _, u in map(split_variants, ctx.tokens(node)):
            m = re.match(r"^(gap|p[xytrbl]?|m[xytrbl]?|space-[xy])-(\d+(?:\.5)?)$", u)
            if m and m.group(2) != "0":
                utilities.append((source.rel, node.line, m.group(2), m.group(1) == "gap"))
    for page in ctx.per_page(utilities):
        gaps = [item for item in page if item[3]]
        if len(gaps) >= 8 and len({g[2] for g in gaps}) == 1 and len({item[2] for item in page}) <= 2:
            ctx.add("SLOP-010", gaps[7][0], gaps[7][1], _heuristic("gap-%s everywhere and almost no other spacing step" % gaps[0][2]), once=True)


def _copy(source: SourceFile):
    """(text, line) of copy a visitor could read: markup text and string literals with spaces."""
    for _, text, line in visible_text_nodes(source):
        yield html.unescape(text), line
    for _, line, value in source.scan.strings:
        if source.dialect in ("jsx", "js", "vue", "svelte", "astro") and " " in value.strip():
            yield value, line


def _placeholder_copy(ctx: Context) -> None:
    for source in ctx.scripted():
        if re.search(r"(?:\.(?:test|spec|stories)\.[jt]sx?$)|(?:^|/)(?:__tests__|__mocks__|tests?|fixtures|mocks)/", source.rel):
            continue
        reported: Set[str] = set()
        for text, line in _copy(source):
            for label, pattern in _PLACEHOLDERS:
                m = pattern.search(text)
                if m and label not in reported:
                    reported.add(label)
                    ctx.add("SLOP-011", source.rel, line, _heuristic("%s: \"%s\"" % (label, " ".join(m.group(0).split()))))


def _arrow_links(ctx: Context) -> None:
    for source in ctx.scripted():
        total, arrowed = 0, []
        for node in source.scan.nodes:
            if node.name not in ("a", "Link"):
                continue
            text = html.unescape(node.text())
            icon = any(_ARROW_ICONS.match(c.name) for c in node.descendants())
            if not text and not icon:
                continue
            total += 1
            if text.rstrip().endswith(_ARROWS) or icon or any(c.text() in _ARROWS for c in node.children):
                arrowed.append(node.line)
        if len(arrowed) >= 3 and len(arrowed) >= 0.6 * total:
            ctx.add("SLOP-012", source.rel, arrowed[0], _heuristic("%d of %d links end in an arrow" % (len(arrowed), total)))


def _hover_shift(ctx: Context) -> None:
    base = {}  # type: Dict[str, Dict[str, str]]
    for entry in ctx.entries:
        for selector in entry.rule.selectors:
            if ":hover" not in selector:
                base.setdefault(selector, {}).update({d.prop: d.value for d in entry.rule.decls})
    for entry in ctx.entries:
        hovered = [s for s in entry.rule.selectors if ":hover" in s]
        if not hovered or entry.keyframes():
            continue
        at_rest = base.get(hovered[0].replace(":hover", ""), {})
        for d in entry.rule.decls:
            shifts = d.prop in ("width", "height", "font-weight", "font-size", "letter-spacing", "border-width") or d.prop.startswith(("margin", "padding"))
            if d.prop == "border" and "border" not in at_rest and not any(k.startswith("border") and k != "border-radius" for k in at_rest):
                shifts = d.value not in ("none", "0")
            if shifts and at_rest.get(d.prop) != d.value:
                # changing the box of an absolutely positioned overlay moves nothing else
                if at_rest.get("position") in ("absolute", "fixed") or "::" in hovered[0]:
                    continue
                ctx.add("SLOP-013", entry.source.rel, d.line, _heuristic("%s changes %s on hover" % (hovered[0], d.prop)))
                break
    for source, node in ctx.nodes():
        tokens = ctx.tokens(node)
        resting = {u for v, u in map(split_variants, tokens) if not v}
        for variants, u in map(split_variants, tokens):
            if "hover" not in variants or "absolute" in resting or u in resting:
                continue
            if re.match(r"^(?:font-(?:medium|semibold|bold|extrabold)|p[xytrbl]?-\d|m[xytrbl]?-\d|[wh]-\d|text-(?:lg|xl|\dxl))", u) or (
                    re.match(r"^border-[248]$", u) and u not in resting):
                ctx.add("SLOP-013", source.rel, node.line, _heuristic("hover:%s changes layout" % u))
                break


def _page_background(ctx: Context, variables: Dict[str, str]) -> Optional[Tuple[colour.Color, str, int]]:
    page = None
    for entry in ctx.entries:
        if entry.is_base() and any(s in ("body", "html", ":root") for s in entry.rule.selectors):
            found = background_of(entry.rule.decls, variables)
            if found.color is not None:
                page = (found.color, entry.source.rel, found.line)
    return page


def _new_defaults(ctx: Context, variables: Dict[str, str]) -> None:
    page = _page_background(ctx, variables)
    palette, serif = [], False
    for entry in ctx.entries:
        if not entry.is_base():
            continue
        for d in entry.rule.decls:
            if d.prop.startswith("--") or d.prop in ("color", "background", "background-color", "border-color"):
                found = parse(d.value, variables)
                if found is not None and found.a > 0.9:
                    palette.append(colour.color_to_oklch(found))
            if d.prop == "font-family" or (d.prop.startswith("--") and "serif" in d.value.lower()):
                names = [n.strip().strip("'\"").lower() for n in (resolve(d.value, variables) or "").split(",")]
                serif = serif or (bool(names) and names[0] in _SERIF)
    if page is None:
        return
    lightness, chroma, hue = colour.color_to_oklch(page[0])
    if serif and lightness >= 0.92 and 0.008 <= chroma <= 0.05 and 60 <= hue <= 110:
        if any(0.45 <= lum <= 0.72 and 0.09 <= c <= 0.19 and 28 <= h <= 55 for lum, c, h in palette):
            ctx.add("SLOP-014", page[1], page[2], _heuristic("cream page, serif type and a terracotta accent (low confidence)"))
    if lightness <= 0.22 and chroma <= 0.04 and any(lum >= 0.82 and c >= 0.18 and 108 <= h <= 142 for lum, c, h in palette):
        ctx.add("SLOP-015", page[1], page[2], _heuristic("near-black page with an acid/lime accent (low confidence)"))


# --- art direction and theming ------------------------------------------------

def _art_direction(ctx: Context, variables: Dict[str, str]) -> None:
    custom = [d for _, d in ctx.declarations() if d.prop.startswith("--")]
    if len(ctx.entries) >= 3 and not custom and not ctx.project.partial and not ctx.uses_tailwind():
        first = ctx.entries[0]
        ctx.add("ART-002", first.source.rel, first.rule.line)
    tokens = sum(1 for d in custom if parse(d.value, variables) is not None)
    if tokens >= 3:
        hard = []
        for entry, d in ctx.declarations():
            if d.prop in ("color", "background", "background-color", "border-color", "border", "fill", "stroke") and "var(" not in d.value:
                found = re.findall(r"#[0-9a-fA-F]{3,8}\b|(?:rgb|hsl|oklch)\([^()/,]*(?:,[^()/,]*){0,2}\)", d.value)
                if any(f.lower() not in ("#fff", "#ffffff", "#000", "#000000") for f in found):
                    hard.append((entry.source.rel, d.line))
        for page in ctx.per_page(hard):
            if len(page) >= 8:
                ctx.add("ART-003", page[7][0], page[7][1], "%d hard-coded colours although %d colour tokens exist" % (len(page), tokens), once=True)

    stacked = []  # type: List[Tuple[str, int, int]]
    for entry, d in ctx.declarations():
        if d.prop == "z-index" and re.match(r"^\d+$", d.value.strip()) and int(d.value) >= 100:
            stacked.append((entry.source.rel, d.line, int(d.value)))
    for source, node in ctx.nodes():
        for _, u in map(split_variants, ctx.tokens(node)):
            m = re.match(r"^z-\[(\d{3,})\]$", u)
            if m:
                stacked.append((source.rel, node.line, int(m.group(1))))
    for page in ctx.per_page(stacked):
        layers = {item[2]: item for item in reversed(page)}
        if len(layers) >= 4 or sum(1 for z in layers if z >= 999) >= 3:
            top = layers[max(layers)]
            ctx.add("ART-004", top[0], top[1], "%d different large z-index values (up to %d)" % (len(layers), top[2]), once=True)


# the property, its meta tag, the DOM's name for it, Tailwind's utilities, or a library that sets it with the theme
_SETS_SCHEME = re.compile(r"(?<!prefers-)color-scheme|colorScheme|\bscheme-(?:dark|light)|next-themes")
_DARK_NAME = re.compile(r"^(?:dark(?:-?(?:mode|theme))?|theme-?dark)$", re.IGNORECASE)
_DARK_VALUE = re.compile(r"[~|^$*]?=dark(?![a-z])", re.IGNORECASE)  # of an attribute, as in [data-theme="dark"]
_FROM_OUTSIDE = re.compile(r":(?:global|host-context)\(([^()]*)\)")  # how a CSS module or a web component names a class of the page
_DARK_UTILITY = re.compile(r"^bg-(?:black|(?:slate|gray|zinc|neutral|stone)-9[05]0)$")


def _turns_page_dark(selector: str, sections: Set[str]) -> bool:
    """Does it switch the page to dark: ``html.dark``, or ``.dark`` and ``[data-theme=dark]`` with nothing else to them?
    ``.btn.dark`` is only a dark button, and what the markup puts on a part of the page (``sections``) is about that part."""
    if "dark" not in selector.lower():
        return False
    for written in expand_is(_FROM_OUTSIDE.sub(r"\1", selector)):
        for part in parse_selector(written).compounds:
            dark = [name for name in part.classes if _DARK_NAME.match(name)] + [spec for spec in part.attrs if _DARK_VALUE.search(spec)]
            alone = not (part.tag or part.ids) and len(part.classes) + len(part.attrs) == 1
            if dark and (part.tag in ("html", "body") or "root" in part.pseudos or alone and dark[0] not in sections):
                return True
    return False


def _color_scheme(ctx: Context, variables: Dict[str, str]) -> None:
    """A dark page, or the dark theme of one, that does not tell the browser: it draws light scrollbars and fields."""
    documents = [s for s in ctx.scripted() if s.is_document]
    if (ctx.project.partial or not documents or any(ctx.linked(s)[1] for s in documents)  # a stylesheet that is not here may set it
            or any(_SETS_SCHEME.search(s.text) for s in ctx.sources)):
        return
    page = _page_background(ctx, variables)
    if page and colour.color_to_oklch(page[0])[0] < 0.35:
        ctx.add("TECH-005", page[1], page[2], "dark page")
        return
    for source in documents:
        for node in source.scan.find("html", "body"):
            if any(not v and _DARK_UTILITY.match(u) for v, u in map(split_variants, ctx.tokens(node))):
                ctx.add("TECH-005", source.rel, node.line, "dark page")
                return
    parts = [node for s in documents for node in s.scan.nodes if node.lname not in ("html", "body")]
    sections = {name for node in parts for name in ctx.tokens(node)}
    # a switch for the theme says "dark" too, as in <button data-theme="dark">
    sections |= {"%s=%s" % (a.name, a.value) for node in parts if node.lname not in ("button", "input", "label", "option", "select", "a") for a in node.attrs if a.kind == "str"}
    for entry in ctx.entries:
        if any(d.prop.startswith(("--", "background")) for d in entry.rule.decls) and (
                any(re.search(r"color-scheme:\s*dark", query) for query in entry.media()) or any(_turns_page_dark(selector, sections) for selector in entry.rule.selectors)):
            ctx.add("TECH-005", entry.source.rel, entry.rule.line, "dark theme")
            return


def check(ctx: Context) -> None:
    variables = root_variables(ctx.entries)
    _purple_gradients(ctx, variables)
    _clipped_headlines(ctx)
    _hero_and_three_cards(ctx)
    _cards(ctx)
    _emoji_icons(ctx)
    _eyebrows(ctx)
    _side_tabs(ctx, variables)
    _uniform_spacing(ctx)
    _placeholder_copy(ctx)
    _arrow_links(ctx)
    _hover_shift(ctx)
    _new_defaults(ctx, variables)
    _art_direction(ctx, variables)
    _color_scheme(ctx, variables)
