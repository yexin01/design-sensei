"""Accessibility checks on markup and styles (contrast lives in colors.py)."""

from __future__ import annotations

import bisect
import itertools
import re
from typing import Dict, Iterator, List, NamedTuple, Optional, Tuple

from .. import color as colour
from .. import cssscan
from ..htmlscan import Node
from .colors import _foreign_classes
from .common import (LINK_COMPONENTS, MAX_CANDIDATES, SelectorIndex, class_tokens, closing, covers, element_tag, expand_is, has_accessible_name, has_naming_attribute,
                     icon_imports, inline_decls, is_dom, is_icon, parse_selector, specificity, split_variants)
from .jsexpr import CLASS_ATTRS
from .context import Context, StyleEntry
from .project import SourceFile

# --- focus outlines ------------------------------------------------------------

_NO_OUTLINE = re.compile(r"^(?:none|0(?:px|rem|em)?)(?:\s+(?:none|solid|transparent|currentcolor))*$", re.IGNORECASE)
_FOCUS = ("focus", "focus-visible", "focus-within")
_FOCUS_UTILITY = re.compile(r"^(?:(?:inset-)?ring(?:-|$)|outline(?:-|$)|border(?:-|$)|bg-|(?:inset-|drop-)?shadow(?:-|$)|underline$|decoration-|opacity-|scale-|brightness-"
                            r"|\[(?:box-shadow|outline|border|background|text-decoration)[\w-]*:)")
# ... of which these draw nothing: no width, no colour, or a detail of a ring that something else has to draw
_UNSEEN_UTILITY = re.compile(r"^(?:(?:inset-)?ring|outline|border|(?:inset-|drop-)?shadow|decoration)-(?:\S+-)?(?:0|none|hidden|transparent|\[(?:0(?:px|rem)?|none|transparent)\])$"
                             r"|^(?:ring|outline)-offset-|^ring-(?:inset$|opacity-)|^opacity-0$|^(?:scale|brightness)-100$|/0$|^\[.*:(?:0|none|transparent)\]$")


def removes_outline(decl: cssscan.Decl) -> bool:
    value = decl.value.strip().lower()
    if decl.prop == "outline":
        return bool(_NO_OUTLINE.match(value))
    if decl.prop == "outline-style":
        return value == "none"
    return decl.prop == "outline-width" and value in ("0", "0px")


def _seen(value: str) -> bool:
    """Would this outline, shadow, border or fill draw something? Not without any size or colour; ``var()`` may."""
    for layer in cssscan.split_list(value):
        parts = cssscan.tokens(layer)
        colours = [found for found in map(colour.parse_color, parts) if found is not None]
        sizes = [float(m.group(1)) for m in (re.match(r"^([-+]?\d*\.?\d+)[a-z]*$", part) for part in parts) if m]
        unknown = any(part.startswith(("$", "@")) or "(" in part and colour.parse_color(part) is None for part in parts)
        if not (colours and all(c.a == 0 for c in colours)) and (any(sizes) or not sizes or unknown):
            return True
    return False


_OUTLINE_PARTS = ("outline", "outline-style", "outline-width")


def _indicators(entry: StyleEntry) -> List[cssscan.Decl]:
    """Declarations that could be a visible focus indicator."""
    out = []
    for d in entry.rule.decls:
        value = d.value.strip().lower()
        if value in ("none", "0", "transparent", "inherit", "initial", "unset"):
            continue
        if d.prop in _OUTLINE_PARTS:
            if not removes_outline(d) and _seen(value):  # color-mix(..., transparent) draws
                out.append(d)
        elif d.prop.startswith("background"):
            if d.prop in ("background", "background-color") and not (colour.parse_color(value) or colour.Color(0, 0, 0)).a == 0:
                out.append(d)
        elif d.prop in ("box-shadow", "text-decoration", "text-decoration-line") or d.prop.startswith("border") and "radius" not in d.prop:
            if _seen(value):
                out.append(d)
    return out


# a focus pseudo-class, or the attribute a library sets on the item the keyboard is on
_FOCUS_PSEUDO = re.compile(r":focus(?:-visible|-within)?(?![-\w])|\[(?:data-highlighted|data-active|data-focus[-\w]*|data-selected|aria-selected)(?:=[^\]]*)?\]")
_HAS_FOCUS = re.compile(r":has\(([^()]*:focus(?:-visible|-within)?(?![-\w])[^()]*)\)")
_CONTROL = re.compile(r"btn|button|link|input|field|search|control|select|tab|menu|option|toggle|switch|check|radio|slider|trigger|chip|close|nav", re.IGNORECASE)
_FOCUSABLE_TAGS = ("a", "button", "input", "select", "textarea", "summary")
_COMBINATOR = re.compile(r"(\s*[>+~]\s*|\s+)(?![^()]*\))")
_CONTAINER = re.compile(r"(?:popup|popover|dialog|drawer|modal|positioner|backdrop|viewport|overlay|list)$", re.IGNORECASE)  # focused by script


def _focusable(selector: str) -> bool:
    """Might someone tab to what this matches? Targets focused only by script (main, headings, app roots) are not."""
    read = parse_selector(selector)
    last = read.compounds[-1]
    if last.tag in ("main", "h1", "h2", "h3", "h4", "h5", "h6") or last.ids & {"main", "content", "app", "root"} or any(map(_CONTAINER.search, last.classes)):
        return False
    if _FOCUS_PSEUDO.search(selector) or last.tag in _FOCUSABLE_TAGS:
        return True
    if any(p.split("(")[0] in ("hover", "active") for p in last.pseudos):
        return False
    return not (last.tag or last.ids or last.classes or last.attrs) or any(_CONTROL.search(part) for part in last.classes | last.ids | set(last.attrs))


def _focus_heads(candidate: str) -> List[Tuple[List[str], bool]]:
    """For each focus pseudo-class in ``candidate``: the elements that would carry it, and whether it is :focus-within."""
    wrapper = _HAS_FOCUS.search(candidate)
    heads = []  # type: List[Tuple[List[str], bool]]
    if wrapper:  # .field:has(input:focus) draws on the wrapper when .field input has the focus
        inner = wrapper.group(1).strip()
        candidate = candidate[:wrapper.start()] + " " + inner
        field = _FOCUS_PSEUDO.sub("", inner).lstrip(">+~ ")
        if field and "," not in field and _is_field(field):  # a field is taken to sit in its wrapper
            heads.append(([field], False))
    pieces = _COMBINATOR.split(candidate.strip())
    for i in range(0, len(pieces), 2):
        if _FOCUS_PSEUDO.search(pieces[i]):
            stripped = re.sub(r"::?(?:before|after)(?![-\w])", "", _FOCUS_PSEUDO.sub("", "".join(pieces[:i + 1])))  # drawn on the element
            stripped = re.sub(r":where\(\s*\)|:is\(\s*\)", "", stripped).strip()
            if not stripped or stripped.endswith((">", "+", "~")):
                stripped += "*"
            heads.append((expand_is(stripped), ":focus-within" in pieces[i]))
    return heads


def _focus_replaces(heads: List[Tuple[List[str], bool]], removal: str) -> bool:
    """Does the focus selector described by ``heads`` target every element that ``removal`` strips?"""
    target = _FOCUS_PSEUDO.sub("", removal).strip() or "*"
    for selectors, within in heads:
        if any(covers(s, target, ignore_pseudos=("root",)) for s in selectors):
            return True
        if within:  # focus inside a wrapper: fields sit in one, and so does whatever the removal reaches through it
            outer = _COMBINATOR.split(target)
            if _is_field(target) or any(covers(s, "".join(outer[:i + 1])) for s in selectors for i in range(0, len(outer) - 2, 2)):
                return True
    return False


def _is_field(target: str) -> bool:
    last = parse_selector(target).compounds[-1]
    return last.tag in ("input", "textarea", "select") or any(re.search(r"input|search|field|control", c, re.IGNORECASE) for c in last.classes)


class Candidate(NamedTuple):
    entry: StyleEntry
    indicators: List[cssscan.Decl]
    applied: bool  # through an @apply focus utility, a mixin or @extend
    selector: str
    heads: List[Tuple[List[str], bool]]


class Replacements(object):
    """The rules that could restore a focus indicator, findable by the element they target."""

    def __init__(self, candidates: List[Candidate]):
        self.index = SelectorIndex([(s, c) for c in candidates for selectors, _ in c.heads for s in selectors])
        self.within = [c for c in candidates if any(within for _, within in c.heads)]  # these reach further than they name

    def candidates(self, removal: str) -> Iterator[Candidate]:
        yield from self.index.candidates(_FOCUS_PSEUDO.sub("", removal).strip() or "*")
        yield from self.within


def _focus_rules(ctx: Context) -> Replacements:
    """Rules with a focus selector that draw something."""
    out = []  # type: List[Candidate]
    seen: Dict[tuple, int] = {}  # identical rules add nothing: keep the latest of each
    for entry in ctx.entries:
        if entry.keyframes() or entry.media() and entry.motion_query():
            continue
        selectors = [s for s in entry.rule.selectors if _FOCUS_PSEUDO.search(s) and ":not(:focus" not in s]
        if not selectors:
            continue
        indicators = _indicators(entry)
        applied = entry.rule.mixes or _shows_focus([t for value, _ in entry.rule.applies for t in value.split()], _FOCUS_VARIANT)
        if not (indicators or applied):
            continue
        strength = (applied, any(d.prop not in _OUTLINE_PARTS for d in indicators), any(d.important for d in indicators))
        for selector in selectors:
            for variant in expand_is(selector) if ":is(" in selector or ":where(" in selector else [selector]:
                found = Candidate(entry, indicators, applied, selector, _focus_heads(variant))
                key = (id(entry.sheet), selector, variant, strength)
                if key in seen:
                    out[seen[key]] = found
                else:
                    seen[key] = len(out)
                    out.append(found)
    return Replacements(out)


def _replaced(replacements: Replacements, entry: StyleEntry, selector: str) -> bool:
    if any(p.split("(")[0] in _FOCUS for p in parse_selector(selector).compounds[-1].pseudos) and any(d.prop not in _OUTLINE_PARTS for d in _indicators(entry)):
        return True
    removal_weight = specificity(parse_selector(selector))
    for read, (other, indicators, applied, candidate, heads) in enumerate(replacements.candidates(selector)):
        if read >= MAX_CANDIDATES:
            return True
        if other.sheet is not entry.sheet and other.sheet.scoped and other.source is not entry.source:
            continue
        if not _focus_replaces(heads, selector):
            continue
        if applied or any(d.prop not in _OUTLINE_PARTS for d in indicators) or any(d.important for d in indicators):
            return True
        drawn_on = _COMBINATOR.split(candidate.strip())[-1]
        if not _FOCUS_PSEUDO.search(drawn_on) or "::" in drawn_on or ":focus-within" in drawn_on or _HAS_FOCUS.search(drawn_on):
            return True  # drawn on another box than the one stripped, so the cascade does not set them against each other
        weight = specificity(parse_selector(candidate))
        later = other.sheet is not entry.sheet or other.rule.order > entry.rule.order
        if weight > removal_weight or (weight == removal_weight and later):
            return True
    return False


_STATE_VARIANT = re.compile(r"focus|^(?:data|aria|peer|group)-")
_FOCUS_VARIANT = re.compile(r"focus")
_OPAQUE_CLASSES = re.compile(r"[\w$](?:Variants|Classes|Styles?|ClassName)\b|\b(?:styles|classes|theme)\b")


def _shows_focus(tokens: List[str], variant: "re.Pattern" = _STATE_VARIANT) -> bool:
    """A utility that could draw the focus: behind a focus variant, or behind a state a component library sets."""
    return any(any(variant.search(v) for v in variants) and _FOCUS_UTILITY.match(utility) and not _UNSEEN_UTILITY.search(utility)
               for variants, utility in map(split_variants, tokens))


def _drawn_nearby(ctx: Context, node: Node) -> bool:
    """A wrapper with focus-within:, a sibling with peer-focus: or a child with group-focus: shows it instead."""
    if any(_shows_focus(ctx.tokens(a), re.compile(r"focus-within|has-\[.*focus")) for a in node.ancestors()):
        return True
    peers = node.parent.children if node.parent is not None else []
    return (any(_shows_focus(ctx.tokens(n), re.compile(r"^peer-.*focus")) for n in peers)
            or any(_shows_focus(ctx.tokens(n), re.compile(r"^group-.*focus")) for n in node.descendants()))


def _takes_focus(node: Node, dialect: Optional[str]) -> bool:
    """A native control the user can tab to. What a component renders is not known."""
    tag, tab = element_tag(node, dialect), node.static("tabindex", "tabIndex")
    if tag is None or tab == "-1":
        return False
    if tag == "a":
        return node.has("href")
    if tag == "input":
        return (node.static("type") or "") != "hidden"
    return tag in _FOCUSABLE_TAGS or bool(tab and re.match(r"\s*\d", tab))


def _removes_by_utility(tokens: List[str]) -> Optional[str]:
    for token in tokens:
        variants, utility = split_variants(token)
        if utility in ("outline-none", "outline-hidden", "outline-0") and all(v in _FOCUS for v in variants):
            return token
    return None


def _outlines(ctx: Context) -> None:
    if ctx.project.partial_styles:  # the replacement may be in a stylesheet that was not read
        return
    candidates = _focus_rules(ctx)
    for entry in ctx.entries:
        if entry.keyframes():
            continue
        applies = [t for value, _ in entry.rule.applies for t in value.split()]
        removal = None
        for d in entry.rule.decls:  # a later outline in the same rule replaces the removal
            removal = d if removes_outline(d) else None if d.prop in ("outline", "outline-style") else removal
        line, label = (removal.line, "outline removed") if removal else (0, "")
        if not removal and _removes_by_utility(applies) and not _shows_focus(applies):
            line, label = entry.rule.applies[0][1], "outline removed with @apply outline-none"
        if not line:
            continue
        for selector in entry.rule.selectors:
            if (":not(:focus-visible)" in selector.replace(" ", "") or re.search(r"""tabindex=["']?-1""", selector)
                    or not any(map(_focusable, expand_is(selector)))):
                continue
            if not _replaced(candidates, entry, selector):
                ctx.add("A11Y-002", entry.source.rel, line, "%s on %s with no visible focus style for it" % (label, selector))
                break
    forced = any(d.prop == "outline" and d.important and not removes_outline(d) for e in ctx.entries for d in e.rule.decls if ":focus" in " ".join(e.rule.selectors))
    for source, node in ctx.nodes():
        if not _takes_focus(node, source.dialect) or node.spread:
            continue
        tokens = ctx.tokens(node)
        if _shows_focus(tokens) or any(_OPAQUE_CLASSES.search(a.value or "") for a in node.attrs if a.kind != "str" and a.name.lower() in CLASS_ATTRS):
            continue
        token = _removes_by_utility(tokens)
        inline = next((d for d in inline_decls(node) if removes_outline(d)), None)
        if not (token or inline and not forced) or _drawn_nearby(ctx, node):
            continue
        if token:
            ctx.add("A11Y-002", source.rel, node.line, "%s on <%s> with no visible focus: or focus-visible: replacement" % (token, node.name))
        elif inline:
            ctx.add("A11Y-002", source.rel, inline.line, "inline style removes the outline of <%s>; it cannot be restored from a stylesheet" % node.name)
    for source in ctx.scripted():
        _variant_definitions(ctx, source)


def _variant_definitions(ctx: Context, source: SourceFile) -> None:
    """Class lists built with cva()/tv() outside any element."""
    by_line = None  # type: Optional[List[Tuple[int, str]]]
    for first, block in source.scan.code_blocks:
        calls = list(itertools.islice(re.finditer(r"\b(?:cva|tv)\s*\(", block), MAX_CANDIDATES))
        if not calls:
            continue
        if by_line is None:
            by_line = sorted((n, value) for _, n, value in source.scan.strings)
        opened, closes, lines = [], {}, cssscan.Lines(block, first)  # type: List[int], Dict[int, int], cssscan.Lines
        for paren in re.finditer(r"[()]", block):
            if paren.group(0) == "(":
                opened.append(paren.start())
            elif opened:
                closes[opened.pop()] = paren.start()
        for m in calls:
            line = lines.at(m.start())
            last = lines.at(closes.get(m.end() - 1, len(block)))
            tokens = [t for n, value in by_line[bisect.bisect_left(by_line, (line, "")):bisect.bisect_left(by_line, (last + 1, ""))] for t in value.split()]
            token = _removes_by_utility(tokens)
            if token and not _shows_focus(tokens) and not _foreign_classes(tokens, frozenset()):  # such a class may draw it
                ctx.add("A11Y-002", source.rel, line, "%s in a class variant definition with no focus-visible replacement" % token)


# --- elements ---------------------------------------------------------------

_IMAGE_COMPONENT_IMPORT = re.compile(r"""import\s+(?:(\w+)|\{([^{}]*)\})[^;'"]{0,500}?from\s*["'](?:next/image|next/legacy/image|gatsby-plugin-image|astro:assets|@unpic/\w+)["']""")
_INTERACTIVE = {"a", "button", "input", "select", "textarea", "summary", "option", "label", "details", "audio", "video", "area", "dialog", "menu"}
_KEY_HANDLER = re.compile(r"^(?:onkey(?:down|up|press)(?:capture)?|(?:@|v-on:|x-on:|on:|\()key(?:down|up|press)\b.*)$", re.IGNORECASE)
_CLICK = re.compile(r"^(?:onclick(?:capture)?|\(click\)|@click(?:\..*)?|v-on:click(?:\..*)?|on:click(?:\|.*)?|x-on:click(?:\..*)?)$", re.IGNORECASE)
# elements that do nothing when pressed; other lower-case tags may be a canvas library's (<mesh>, <group>)
_PLAIN = frozenset("div span p li ul ol dl dt dd section article aside header footer main nav figure figcaption img svg table thead tbody tr td th "
                   "h1 h2 h3 h4 h5 h6 i b em strong small blockquote pre code time address form fieldset legend picture".split())
_STOP_ONLY = re.compile(r"^\s*(?:\(?\s*(\w+)\s*\)?\s*=>\s*\{?\s*\1\.(?:stopPropagation|preventDefault)\(\)\s*;?\s*\}?|\$event\.stopPropagation\(\))?\s*$")


def _hidden(node: Node) -> bool:
    attrs = (n.attr("aria-hidden") for n in itertools.chain((node,), node.ancestors()))
    return any(a is not None and (a.kind == "bool" or (a.value or "").strip() in ("true", "{true}")) for a in attrs)


def _sometimes_shown(node: Node) -> bool:
    """Hidden, hidden at some widths, or behind a condition."""
    return any(n.lname in ("noscript", "template") or n.has("hidden", "v-if", "v-else", "v-else-if", "v-show", "*ngif", "x-if", "x-show")
               or any(split_variants(t)[1] == "hidden" for t in class_tokens(n)) for n in itertools.chain((node,), node.ancestors()))


def _handed_over(node: Node) -> bool:
    """Written inside an attribute, as in render={<a href="/x"/>}: the component supplies the content."""
    return node.parent is not None and any(a.kind == "expr" and "<" + node.name in (a.value or "") for a in node.parent.attrs)


def _images(ctx: Context) -> None:
    for source in ctx.scripted():
        components = set()
        for m in _IMAGE_COMPONENT_IMPORT.finditer(source.text):
            if m.group(1) or re.search(r"\bImage\b", m.group(2)):
                components.add(m.group(1) or "Image")
        for node in source.scan.nodes:
            dom = is_dom(node, source.dialect)
            image = (dom and node.lname == "img") or node.name in components
            if dom and node.lname == "input":
                image = (node.static("type") or "").lower() == "image"
            if dom and node.lname == "area":
                image = node.has("href")
            if not image or node.in_svg or node.has("alt") or node.spread or _hidden(node) or (node.static("role") or "") in ("presentation", "none"):
                continue
            ctx.add("A11Y-001", source.rel, node.line, "<%s> without an alt attribute" % node.name)


def _clicks(ctx: Context) -> None:
    for source, node in ctx.nodes():
        if not is_dom(node, source.dialect) or node.lname not in _PLAIN:
            continue
        handlers = [a for a in node.attrs if _CLICK.match(a.name)]
        if not handlers or node.spread or node.has("contenteditable") or _hidden(node) or (node.static("role") or "") in ("presentation", "none"):
            continue
        if all(_STOP_ONLY.match(a.value or "") for a in handlers):
            continue
        if any((d.lname == "a" and d.has("href")) or d.lname in ("button", "input", "select", "textarea") for d in node.descendants()):
            continue
        missing = []
        if not node.has("role"):
            missing.append("role")
        if not node.has("tabindex", "tabIndex"):
            missing.append("tabindex")
        if not any(_KEY_HANDLER.match(a.name) for a in node.attrs):
            missing.append("a key handler")
        if missing:
            ctx.add("A11Y-004", source.rel, node.line, "click handler on <%s> without %s" % (node.name, ", ".join(missing)))


def _label_targets(ctx: Context):
    """({(page or None, id)} named by a label, files with a computed target). A whole page labels only its own fields."""
    static, dynamic = set(), set()
    for source, node in ctx.nodes():
        if node.lname == "label" or node.name.endswith("Label"):
            attr = node.attr("for", "htmlFor")
            if attr is not None:
                value = node.static("for", "htmlFor")
                if value is None:
                    dynamic.add(source.rel)
                else:
                    static.add((source.rel if source.is_document else None, value))
    return static, dynamic


def _named_by_scripts(sources) -> set:
    """The ids that strings of these files mention, as in getElementById("x") or querySelector("#x .label")."""
    return {name for s in sources for _, _, value in s.scan.strings for name in [value] + re.findall(r"#([A-Za-z_][\w-]*)", value)}


def _tab_order(ctx: Context) -> None:
    for source, node in ctx.nodes():
        attr = node.attr("tabindex", "tabIndex")
        if attr is None or not is_dom(node, source.dialect):
            continue
        tab = attr.value or "" if attr.kind == "expr" else node.static("tabindex", "tabIndex") or ""
        if re.match(r"^\s*[1-9]\d*\s*$", tab):
            ctx.add("A11Y-015", source.rel, node.line, "tabindex=%s" % tab.strip())


_LABELS_ITS_FIELD = re.compile(r"(?:Label|Field|FormItem|FormControl|Field\.Root)$")


def _labelled(ctx: Context, source: SourceFile, node: Node, static_for: set, dynamic_for: set) -> bool:
    """A label around the field or pointing at it, or one that may be where this scan did not look."""
    if any(a.lname == "label" or a.has("label") or _LABELS_ITS_FIELD.search(a.name) for a in node.ancestors()):
        return True
    if node.attr("id") is None:
        return False
    if ctx.project.partial and not source.is_document:
        return True
    value = node.static("id")
    if value is None:  # generated ids are usually labelled by the caller
        return source.rel in dynamic_for or source.dialect != "html"
    return ((None, value) in static_for or (source.rel, value) in static_for
            or not source.is_document and any(v == value for _, v in static_for))


# components of the common libraries that are a button, a link or a text field and show what they are given
_BUTTONS = frozenset(("Button", "IconButton", "ActionIcon", "Fab"))
_TEXT_FIELDS = frozenset(("Input", "InputBase", "OutlinedInput", "TextField", "Textarea", "TextArea"))
_MAY_NAME = re.compile(r"label|title|text|tip$|content|children|props$", re.IGNORECASE)  # a property that may become the name


def _unnamed_component(node: Node, icons: set) -> Tuple[str, str]:
    """(rule, what is wrong) for a component whose name can only come from what is written here; ("", "") for others."""
    if node.spread or any(_MAY_NAME.search(a.name) for a in node.attrs):
        return "", ""
    if node.name in _TEXT_FIELDS:
        return ("A11Y-011", "has a placeholder but no label") if node.has("placeholder") else ("", "")
    if node.name not in _BUTTONS | LINK_COMPONENTS or node.has("name", "alt") or not any(c.lname == "svg" or is_icon(c, icons) for c in node.children):
        return "", ""
    around = [a for a in node.ancestors() if "Tooltip" in a.name and any(_MAY_NAME.search(attr.name) for attr in a.attrs)]
    if around or has_accessible_name(node, icons):  # a tooltip that takes its text as a property may name the button
        return "", ""
    return "A11Y-012" if node.name in _BUTTONS else "A11Y-013", "shows only an icon and has no accessible name"


def _names(ctx: Context) -> None:
    static_for, dynamic_for = _label_targets(ctx)
    from_scripts = _named_by_scripts(s for s in ctx.scripted() if s.dialect in ("js", "jsx"))
    for source in ctx.scripted():
        icons = icon_imports(source)
        named = (from_scripts, _named_by_scripts((source,)))  # two sets: joining them for every file would cost files times names

        def filled_later(node: Node, named: tuple = named) -> bool:
            """An empty element a script writes into at run time cannot be judged."""
            return any(n.static("id") in names for n in itertools.chain((node,), node.descendants()) if n.static("id") for names in named)

        for node in source.scan.nodes:
            if node.has("hidden") or _hidden(node) or _handed_over(node):
                continue
            if not is_dom(node, source.dialect):
                rule, problem = _unnamed_component(node, icons)
                if rule and not (rule == "A11Y-011" and _labelled(ctx, source, node, static_for, dynamic_for)):
                    ctx.add(rule, source.rel, node.line, "<%s> %s" % (node.name, problem))
                continue
            low = node.lname
            role = (node.static("role") or "").lower()
            kind = node.static("type")
            kind = None if kind is None and node.has("type") else (kind or "text").lower()
            if low in ("select", "textarea") or (low == "input" and kind not in (None, "hidden", "submit", "button", "reset", "image")):
                unreachable = node.static("tabindex", "tabIndex") == "-1" or "hidden" in class_tokens(node)  # a honeypot, a styled file input
                if has_naming_attribute(node) or node.spread or unreachable or any(d.prop == "display" and d.value == "none" for d in inline_decls(node)):
                    continue
                if not _labelled(ctx, source, node, static_for, dynamic_for):
                    ctx.add("A11Y-011", source.rel, node.line, "<%s%s> has no label or accessible name" % (node.name, "" if low != "input" else " type=%s" % kind))
            elif low == "button" or (role == "button" and low not in ("input", "a")):
                if not has_accessible_name(node, icons) and not filled_later(node):
                    ctx.add("A11Y-012", source.rel, node.line, "<%s> button has no accessible name" % node.name)
            elif low == "input" and kind == "button":
                if not (node.static("value") or has_naming_attribute(node) or node.spread or filled_later(node) or (node.has("value") and node.static("value") is None)):
                    ctx.add("A11Y-012", source.rel, node.line, "<input type=button> has no value or accessible name")
            elif low == "a" and (node.has("href") or any(_CLICK.match(a.name) for a in node.attrs)):
                if not has_accessible_name(node, icons) and not (role == "presentation") and not filled_later(node):
                    ctx.add("A11Y-013", source.rel, node.line, "link <a> has no accessible name")
            elif low == "iframe":
                invisible = node.static("width") == "0" or node.static("height") == "0" or re.search(r"display\s*:\s*none", node.static("style") or "")
                if not has_naming_attribute(node) and not node.spread and not invisible:
                    ctx.add("A11Y-014", source.rel, node.line)


_PAUSE = re.compile(r"pause|play", re.IGNORECASE)


def _media(ctx: Context) -> None:
    def on(node: Node, name: str) -> bool:
        attr = node.attr(name)
        return attr is not None and (attr.value or "").strip() not in ("false", "{false}")

    for source, node in ctx.nodes():
        if node.lname not in ("video", "audio") or not is_dom(node, source.dialect) or node.spread or not on(node, "autoplay"):
            continue
        if not on(node, "muted"):
            ctx.add("A11Y-007", source.rel, node.line, "autoplaying audio" if node.lname == "audio" else "autoplay video that is not muted")
        elif node.lname == "video" and on(node, "loop") and not on(node, "controls"):
            if not any(n.lname == "button" and _PAUSE.search(n.text() + " " + (n.static("aria-label") or "")) for n in source.scan.nodes):
                ctx.add("A11Y-017", source.rel, node.line)


# --- documents --------------------------------------------------------------

_TEMPLATED = re.compile(r"\{\{|\{%|<%|<\?php|%sveltekit\.|<slot\b")


def _headings(source: SourceFile) -> List:
    out = []
    for node in source.scan.nodes:
        level = 0
        if re.match(r"^h[1-6]$", node.lname) and is_dom(node, source.dialect):
            level = int(node.lname[1])
        elif (node.static("role") or "") == "heading" and (node.static("aria-level") or "").isdigit():
            level = int(node.static("aria-level"))  # type: ignore[arg-type]
        if level and not _hidden(node) and not any(a.lname == "template" for a in node.ancestors()):
            out.append((level, node))
    return out


def _is_shell(source: SourceFile) -> bool:
    """A page whose content arrives from a script or a template engine."""
    if _TEMPLATED.search(source.text):
        return True
    body = next(source.scan.find("body"), None)
    if body is None:
        return False
    below = list(body.descendants())
    words = len(body.text().split()) - sum(len(n.text().split()) for n in below if n.lname == "noscript")
    scripted = next(source.scan.find("script"), None) is not None
    mount = any(n.static("id") in ("root", "app", "__next", "__nuxt") and not n.children and not n.text() for n in below)
    return words < 3 and len(below) < 6 and (scripted or mount or not words)


# a viewport setting that keeps people from doubling the text size
_NO_ZOOM = re.compile(r"(?:user-scalable\s*=\s*|userScalable\s*:\s*)(?:no|false|0)\b|(?:maximum-scale\s*=\s*|maximumScale\s*:\s*)(?:0?\.\d+|1(?:\.\d+)?)(?![\d.])",
                      re.IGNORECASE)


def _documents(ctx: Context) -> None:
    for source in ctx.scripted():
        rel = source.rel
        headings = _headings(source)
        h1 = [node for level, node in headings if level == 1]
        shown = [node for node in h1 if not _sometimes_shown(node)]
        for node in source.scan.nodes:
            if node.name == "html" and not node.has("lang") and not node.spread:
                ctx.add("A11Y-003", rel, node.line)
            elif node.lname == "meta" and (node.static("name") or "").lower() == "viewport":
                if _NO_ZOOM.search(node.static("content") or ""):
                    ctx.add("A11Y-005", rel, node.line)
        m = re.search(r"\bexport\s+(?:const\s+viewport\b|async\s+function\s+generateViewport\b)", source.scan.code)
        if m:
            zoom = _NO_ZOOM.search(source.scan.code, m.end(), closing(source.scan.code, m.end()))
            if zoom:
                ctx.add("A11Y-005", rel, source.scan.code.count("\n", 0, zoom.start()) + 1)
        is_doc = source.is_document
        if is_doc and (source.whole_head or h1):
            if source.whole_head and not any(n.lname == "title" and not n.in_svg and (n.text() or n.exprs) for n in source.scan.nodes) and not _TEMPLATED.search(source.text):
                ctx.add("A11Y-006", rel, 1)
            if len(shown) > 1:
                ctx.add("A11Y-008", rel, shown[1].line, "%d <h1> elements in one document" % len(shown))
            elif not h1 and source.whole_head and not _is_shell(source):
                ctx.add("A11Y-009", rel, 1)
        if is_doc or (h1 and source.dialect != "html"):
            previous, tree = 0, None
            for level, node in headings:
                if source.dialect != "html":  # each component in a file has its own outline
                    root = next((a for a in reversed(list(node.ancestors()))), node)
                    previous, tree = previous if root is tree else 0, root
                if previous and level > previous + 1:
                    ctx.add("A11Y-010", rel, node.line, "h%d follows h%d" % (level, previous))
                previous = level


def check(ctx: Context) -> None:
    _images(ctx)
    _clicks(ctx)
    _names(ctx)
    _tab_order(ctx)
    _media(ctx)
    _documents(ctx)
    _outlines(ctx)
