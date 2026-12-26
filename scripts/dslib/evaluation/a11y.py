"""Accessibility checks on markup and styles (contrast lives in colors.py)."""

from __future__ import annotations

import bisect
import itertools
import re
from typing import Dict, FrozenSet, Iterable, Iterator, List, NamedTuple, Optional, Set, Tuple

from .. import color as colour
from .. import cssscan
from ..htmlscan import Node
from .colors import _foreign_classes
from .common import (LINK_COMPONENTS, MAX_CANDIDATES, NUMBER, Compound, SelectorIndex, class_tokens, closing, covers, element_tag, expand_is, has_accessible_name, has_naming_attribute,
                     icon_imports, inline_decls, is_dom, is_icon, parse_selector, specificity, split_selector, split_variants)
from .jsexpr import classes_of, names_in
from .context import Context, StyleEntry
from .project import SourceFile

# --- focus outlines ------------------------------------------------------------

_NO_OUTLINE = re.compile(r"^(?:none|0(?:px|rem|em)?)(?:\s+(?:none|solid|transparent|currentcolor))*$", re.IGNORECASE)
_FOCUS = ("focus", "focus-visible", "focus-within")
_FOCUS_UTILITY = re.compile(r"^(?:(?:inset-)?ring(?:-|$)|outline(?:-|$)|border(?:-|$)|bg-|(?:inset-|drop-)?shadow(?:-|$)|underline$|decoration-|opacity-|scale-|brightness-"
                            r"|(?:fill|stroke)-|not-sr-only$|-?(?:top|right|bottom|left|inset|translate|rotate)-"
                            r"|\[(?:box-shadow|outline|border|background|text-decoration)[\w-]*:)")
# ... of which these draw nothing: no width, no colour, or a detail of a ring that something else has to draw
_UNSEEN_UTILITY = re.compile(r"^(?:(?:inset-)?ring|outline|border|(?:inset-|drop-)?shadow|decoration)-(?:\S+-)?(?:0|none|hidden|transparent|\[(?:0(?:px|rem)?|none|transparent)\])$"
                             r"|^(?:ring|outline)-offset-|^ring-(?:inset$|opacity-)|^opacity-0$|/0$|^\[.*:(?:0|none|transparent)\]$")
# ... and these leave the element as it is, unless they undo another utility: "-top-10 focus:top-0" brings a skip link into view
_PLAIN_UTILITY = re.compile(r"^-?(opacity|scale|brightness|fill|stroke|top|right|bottom|left|inset|translate|rotate)(?:-[xyz])?-(?:0|100|none|auto)$")
_NO_COLOUR = re.compile(r"^(ring|outline|border|shadow|bg)-(?:transparent|\S+/0)$")  # "ring-2 ring-transparent" is a ring that nobody sees
_NO_COLOUR_NAMED = re.compile(r"^[a-z]+(?:-[xytrblse])?(?:-(?:\d+|\[\d[^\]]*\]|solid|dashed|dotted|double|\d?xs|sm|md|lg|\d?xl|offset-\S+))?$")  # "ring-2": some width, no colour


def removes_outline(decl: cssscan.Decl) -> bool:
    value = decl.value.strip().lower()
    if decl.prop == "outline":
        return bool(_NO_OUTLINE.match(value))
    if decl.prop == "outline-style":
        return value == "none"
    return decl.prop == "outline-width" and value in ("0", "0px")


_SIZE = re.compile(r"^([-+]?" + NUMBER + r")[a-z]*$")


def _seen(value: str) -> bool:
    """Would this outline, shadow, border or fill draw something? Not without any size or colour; ``var()`` may."""
    for layer in cssscan.split_list(value):
        parts = cssscan.tokens(layer)
        colours = [found for found in map(colour.parse_color, parts) if found is not None]
        sizes = [float(m.group(1)) for m in (_SIZE.match(part) for part in parts) if m]
        unknown = any(part.startswith(("$", "@")) or "(" in part and colour.parse_color(part) is None for part in parts)
        if not (colours and all(c.a == 0 for c in colours)) and (any(sizes) or not sizes or unknown):
            return True
    return False


_OUTLINE_PARTS = ("outline", "outline-style", "outline-width")
# these move the element, bring it into view or draw it differently ...
_CHANGES = re.compile(r"^(?:transform|translate|scale|rotate|filter|opacity|visibility|clip|clip-path|stroke(?:-(?:width|opacity|dasharray|dashoffset))?|fill|top|right|bottom|left"
                      r"|inset(?:-(?:block|inline)(?:-(?:start|end))?)?)$")
# ... except with a value like these. Such a one shows something only where it undoes another: "top: 0" of a skip link that waits above the page
_LEAVES = re.compile(r"^(?:none|auto|visible|1|100%|0[a-z%]*|(?:translate|rotate|skew)\w*\((?:[\s,]*0[a-z%]*)+\s*\)|scale\w*\(\s*1\s*\)|inherit|initial|unset)$")
# and these tell only by comparison: a skip link that waits beside the page has a margin until it is reached
_UNDOES = re.compile(r"^(?:margin(?:-(?:top|right|bottom|left|(?:block|inline)(?:-(?:start|end))?))?|position|width|height|text-indent)$")
_NOT_FOCUSED = re.compile(r":not\(\s*:focus(?:-visible|-within)?\s*\)")
_PASSING = re.compile(r":(?:hover|active|disabled|target)(?![-\w])")  # states that come and go without the focus


class _Resting(object):
    """What the rules say about an element that does not have the focus."""

    def __init__(self, ctx: Context):
        pairs = []  # type: List[Tuple[str, Tuple[str, int, Dict[str, str], bool]]]
        for order, entry in enumerate(ctx.entries):
            decls = {} if entry.keyframes() else {d.prop: d.value.strip().lower() for d in entry.rule.decls if _CHANGES.match(d.prop) or _UNDOES.match(d.prop)}
            unread = bool(entry.rule.mixes or entry.rule.applies)
            if decls or unread and not entry.keyframes():
                resting = (_NOT_FOCUSED.sub("", selector).strip() or "*" for selector in entry.rule.selectors)
                pairs.extend((selector, (selector, order, decls, unread)) for selector in resting if not (_FOCUS_PSEUDO.search(selector) or _PASSING.search(selector)))
        self.index = SelectorIndex(pairs)

    def differs(self, entry: StyleEntry, d: cssscan.Decl) -> bool:
        """Is this property something else without the focus: by the rule that counts for all these elements, or, where one waits out of
        sight, by a rule for some of them (``.header .skip { top: -4rem }``)?"""
        value, waits = d.value.strip().lower(), _CHANGES.match(d.prop)
        for target in map(_unfocused, entry.rule.selectors):
            strongest = ((0, 0, 0), -1, value)
            for selector, order, decls, unread in itertools.islice(self.index.candidates(target), MAX_CANDIDATES):
                other = decls.get(d.prop)
                if other is None and not (unread and waits):
                    continue
                for_all = covers(selector, target)
                if other != value and waits and (other is None or not for_all) and (for_all or covers(target, selector)):
                    return True
                if for_all and other is not None:
                    strongest = max(strongest, (specificity(parse_selector(selector)), order, other))
            if strongest[2] != value:
                return True
        return False

    def undone(self, tokens: List[str]) -> bool:
        """Does a focus utility undo what a stylesheet says about one of these classes: ``focus:top-0`` for ``.skip { top: -4rem }``?"""
        props = set()  # type: Set[str]
        for variants, utility in map(split_variants, tokens):
            plain = _PLAIN_UTILITY.match(utility) if any("focus" in v for v in variants) else None
            if plain:
                props |= {{"brightness": "filter"}.get(plain.group(1), plain.group(1))} | ({"transform"} if plain.group(1) in ("scale", "translate", "rotate") else set())
        for token in dict.fromkeys(tokens if props else ()):
            for selector, _, decls, unread in itertools.islice(self.index.candidates("." + token), MAX_CANDIDATES):
                if token in parse_selector(selector).compounds[-1].classes and (
                        unread or any(prop in props and (not _LEAVES.match(value) or prop == "opacity" and value.startswith("0")) for prop, value in decls.items())):
                    return True
        return False


def _indicators(entry: StyleEntry, resting: _Resting) -> List[cssscan.Decl]:
    """Declarations that could be a visible focus indicator."""
    counts, out = {}, []  # type: Dict[str, cssscan.Decl], List[cssscan.Decl]
    for d in entry.rule.decls:  # of each property the last one counts, or the last !important one
        if d.important or d.prop not in counts or not counts[d.prop].important:
            counts[d.prop] = d
    for d in counts.values():
        value = d.value.strip().lower()
        if _CHANGES.match(d.prop) or _UNDOES.match(d.prop):
            if _CHANGES.match(d.prop) and not _LEAVES.match(value) or resting.differs(entry, d):
                out.append(d)
        elif value in ("none", "0", "transparent", "inherit", "initial", "unset"):
            continue
        elif d.prop in _OUTLINE_PARTS:
            if not removes_outline(d) and _seen(value):  # color-mix(..., transparent) draws
                out.append(d)
        elif d.prop.startswith("background"):
            if d.prop in ("background", "background-color") and not (colour.parse_color(value) or colour.Color(0, 0, 0)).a == 0:
                out.append(d)
        elif d.prop == "box-shadow" or d.prop.startswith("text-decoration") or d.prop.startswith("border") and "radius" not in d.prop:
            if _seen(value):
                out.append(d)
    return out


# a focus pseudo-class; a class for it, of the polyfill or a library; one that ends in it (.field--focused, .ant-input-focused); or the
# attribute a library sets on the item the keyboard is on
_FOCUS_PSEUDO = re.compile(r":focus(?:-visible|-within)?(?![-\w])"
                           r"|(?::global\()?\.(?:(?:is|has|Mui|cdk|p)-)?(?:keyboard-)?focus(?:ed|-visible|Visible|-within)?(?![-\w\\])\)?"
                           r"|(?P<thing>\.(?!(?:no|not|un|hide|disable|without)[-_])[-\w]+?)(?:[-_]{1,2}(?:is-|keyboard-)?focus|(?<=[a-z\d])Focus)(?:ed|-visible|Visible)?(?![-\w\\])"
                           r"|\[(?:data-highlighted|data-active|data-focus[-\w]*|data-selected|aria-selected)(?:=[^\]]*)?\]")
_HAS_FOCUS = re.compile(r":has\(([^()]{0,200}?(?::focus(?:-visible|-within)?(?![-\w])|\[data-(?:highlighted|focus))[^()]*)\)")
_HAS_ANY_FOCUS = re.compile(r":has\(\s*:focus(?:-visible|-within)?\s*\)")  # :focus-within in other words


def _unfocused(selector: str) -> str:
    """The same element, whether it has the focus or not: ``.btn`` for ``.btn:focus``, ``.field`` for ``.field--focused``."""
    return _FOCUS_PSEUDO.sub(lambda m: m.group("thing") or "", selector).strip() or "*"


_CONTROL = re.compile(r"btn|button|link|input|field|search|control|select|tab|menu|option|toggle|switch|check|radio|slider|trigger|chip|close|nav", re.IGNORECASE)
_FOCUSABLE_TAGS = ("a", "button", "input", "select", "textarea", "summary")
_LIST_ITEM = frozenset("cell choice command day entry item listitem menuitem option result row suggestion tab treeitem".split())  # what a bare [data-highlighted] is for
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


# Words of a class or attribute that says how somebody uses the page: .using-mouse, [data-whatinput="mouse"], .user-is-tabbing. One with
# other words in it is about a thing: .touch-card, .keyboard-shortcuts, .no-focus-ring.
_WORD = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])")
_BY_KEYBOARD = frozenset("focus focused keyboard tabbing".split())
_BY_POINTER = frozenset("mouse pointer touch touchevents".split())
_PREFIXES = frozenset("app c cdk js mat o t u ui".split())  # what a library puts before all its names: .cdk-mouse-focused, .u-mouse-user
_HOW = _BY_KEYBOARD | _BY_POINTER | frozenset("active added current data device enabled has input intent is js last method modality mode nav navigating navigation source "
                                              "true type used user uses using visible what whatinput whatintent with within".split())


def _words(name: str) -> Set[str]:
    return {word.lower() for word in _WORD.findall(name)}


def _says(name: str, how: FrozenSet[str]) -> bool:
    words = [word.lower() for word in _WORD.findall(name)]
    said = set(words[1:] if words and words[0] in _PREFIXES else words)
    if not said <= _HOW or said == {"pointer"}:  # a class for the cursor
        return False
    return bool(said & how) and (how is _BY_POINTER or not said & _BY_POINTER)  # "mouse-focused": in focus, but by the mouse


def _states(compounds: Iterable[Compound]) -> Iterator[Tuple[str, bool]]:
    """The class names and attributes that these ask for, and whether it is for something without them."""
    for compound in compounds:
        for name in itertools.chain(compound.classes, compound.attrs):
            yield re.sub(r"=false$", "", name), name.endswith("=false")
        for pseudo in compound.pseudos:
            if pseudo.startswith("not("):
                for inner in parse_selector(pseudo[4:-1]).compounds:
                    for name in itertools.chain(inner.classes, inner.attrs, inner.pseudos):
                        yield name, True


def _keyboard_in_use(piece: str) -> bool:
    """``.user-is-tabbing``, ``html:not(.using-mouse)``: true whenever a focus style is wanted."""
    return any(_says(name, _BY_POINTER if missing else _BY_KEYBOARD) for name, missing in _states(parse_selector(piece).compounds))


def _without_focus(selector: str) -> bool:
    """For what has the focus but not by keyboard, or not at all: it needs no indicator."""
    compounds = parse_selector(selector).compounds
    own = itertools.chain(compounds[-1].attrs, (name for name in compounds[-1].classes if "focus" in name.lower()))
    return (any(_says(name, _BY_KEYBOARD) for name, missing in _states(compounds) if missing)
            or any(_says(name, _BY_POINTER) for name, missing in _states(compounds[:-1]) if not missing)
            or any(_says(name, _BY_POINTER) for name in own))


class Head(NamedTuple):
    """The elements that a rule for something in focus is about."""
    selectors: List[str]
    within: bool  # what they have around the focus: :focus-within
    items: bool = False  # not named, but items of a list, a menu ...
    blocks: FrozenSet[str] = frozenset()  # that a script marks as in focus: .field--focused, for whatever .field__input shows


def _focus_heads(candidate: str) -> List[Head]:
    """For each focus pseudo-class in ``candidate``: the elements that would carry it."""
    candidate = _HAS_ANY_FOCUS.sub(":focus-within", candidate)
    wrapper = _HAS_FOCUS.search(candidate)
    heads = []  # type: List[Head]
    if wrapper:  # .field:has(input:focus) draws on the wrapper when .field input has the focus
        inner = wrapper.group(1).strip()
        candidate = candidate[:wrapper.start()] + " " + inner
        field = _unfocused(inner).lstrip(">+~ ")
        if field != "*" and "," not in field and _is_field(field):  # a field is taken to sit in its wrapper
            heads.append(Head([field], False))
    pieces = split_selector(candidate.strip())
    for i in range(0, len(pieces), 2):
        state = _FOCUS_PSEUDO.search(pieces[i])
        if not state:
            continue
        own = re.sub(r"::?(?:before|after)(?![-\w])", "", _unfocused(pieces[i]))  # drawn on the element
        own = re.sub(r":where\(\s*\)|:is\(\s*\)|^\*$", "", own).strip()
        if not own and i < len(pieces) - 1:
            continue  # ":focus .x" names none of the elements it is for: it cannot speak for all
        around = "".join(pieces[j] + pieces[j + 1] for j in range(0, i, 2) if not _keyboard_in_use(pieces[j]))
        if not own and "focus" not in state.group():
            heads.append(Head([], False, items=True))
        else:
            marked = parse_selector(own).compounds[-1].classes if own and state.group().startswith(".") else ()
            heads.append(Head(expand_is(around + (own or "*")), "focus-within" in pieces[i], blocks=frozenset(name.split("__")[0] + "__" for name in marked)))
    return heads


def _leaves_out(selector: str, target: Compound) -> bool:
    """``*:not(.btn)`` for ``.btn``. Another exception, such as ``:not(:disabled)`` or ``:not(.no-ring)``, is about a few of the elements."""
    pseudos = parse_selector(selector).compounds[-1].pseudos
    left_out = (parse_selector(p[4:-1]).compounds[-1] for p in pseudos if p.startswith("not("))
    return any(out.classes | out.ids | set(out.attrs) and out.classes <= target.classes and out.ids <= target.ids and set(out.attrs) <= set(target.attrs)
               or out.tag and out.tag == target.tag for out in left_out)


def _focus_replaces(heads: List[Head], removal: str) -> bool:
    """Does the focus selector described by ``heads`` target the elements that ``removal`` strips?"""
    target = _unfocused(removal)
    last = parse_selector(target).compounds[-1]
    for selectors, within, items, blocks in heads:
        if any(covers(s, target, ignore_pseudos=("root", "enabled", "not")) and not _leaves_out(s, last) for s in selectors):
            return True
        if items and any(_LIST_ITEM & _words(name) for name in itertools.chain(last.classes, last.attrs)):
            return True
        if any(name.startswith(block) for block in blocks for name in last.classes):
            return True
        if within:  # focus inside a wrapper: fields sit in one, and so does whatever the removal reaches through it
            outer = split_selector(target)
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
    heads: List[Head]


class Replacements(object):
    """The rules that could restore a focus indicator, findable by the element they target."""

    def __init__(self, candidates: List[Candidate]):
        self.index = SelectorIndex([(s, c) for c in candidates for head in c.heads for s in head.selectors])
        self.further = [c for c in candidates if any(head.within or head.items or head.blocks for head in c.heads)]  # these reach further than they name

    def candidates(self, removal: str) -> Iterator[Candidate]:
        yield from self.index.candidates(_unfocused(removal))
        yield from self.further


def _focus_rules(ctx: Context, resting: _Resting) -> Replacements:
    """Rules with a focus selector that draw something."""
    out = []  # type: List[Candidate]
    seen: Dict[tuple, int] = {}  # identical rules add nothing: keep the latest of each
    for entry in ctx.entries:
        if entry.keyframes() or entry.media() and entry.motion_query():
            continue
        selectors = [s for s in entry.rule.selectors if _FOCUS_PSEUDO.search(s) and not _without_focus(s)]
        if not selectors:
            continue
        indicators = _indicators(entry, resting)
        applied = bool(entry.rule.mixes) or _shows_focus([t for value, _ in entry.rule.applies for t in value.split()], _FOCUS_VARIANT)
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


def _replaced(replacements: Replacements, resting: _Resting, entry: StyleEntry, selector: str, written: str) -> bool:
    """``selector``: one of the selectors that the ``written`` one, with its ``:is()``, stands for."""
    in_focus = any(p.split("(")[0] in _FOCUS for p in parse_selector(selector).compounds[-1].pseudos) or any(
        "focus" in m.group().lower() for m in _FOCUS_PSEUDO.finditer(selector.replace(":focus-within", "")))
    if in_focus and any(d.prop not in _OUTLINE_PARTS for d in _indicators(entry, resting)):
        return True
    removal_weight = specificity(parse_selector(written))
    for read, (other, indicators, applied, candidate, heads) in enumerate(replacements.candidates(selector)):
        if read >= MAX_CANDIDATES:
            return True
        if other.sheet is not entry.sheet and other.sheet.scoped and other.source is not entry.source:
            continue
        if not _focus_replaces(heads, selector):
            continue
        if applied or any(d.prop not in _OUTLINE_PARTS for d in indicators) or any(d.important for d in indicators):
            return True
        drawn_on = split_selector(candidate.strip())[-1]
        if not _FOCUS_PSEUDO.search(drawn_on) or "::" in drawn_on or ":focus-within" in drawn_on or _HAS_FOCUS.search(drawn_on):
            return True  # drawn on another box than the one stripped, so the cascade does not set them against each other
        weight = specificity(parse_selector(candidate))
        later = other.sheet is not entry.sheet or other.rule.order > entry.rule.order
        if weight > removal_weight or (weight == removal_weight and later):
            return True
    return False


_STATE_VARIANT = re.compile(r"focus|^(?:data|aria|peer|group)-")
_FOCUS_VARIANT = re.compile(r"focus")
_WITHIN_VARIANT = re.compile(r"focus-within|has-\[.{0,200}(?:focus|highlighted)")
_PEER_VARIANT = re.compile(r"^peer-.*focus")
_GROUP_VARIANT = re.compile(r"^group-.*focus")


def _shows_focus(tokens: List[str], variant: "re.Pattern" = _STATE_VARIANT) -> bool:
    """A utility that could draw the focus: behind a focus variant, or behind a state a component library sets."""
    split = [(frozenset("focus" if v == "focus-visible" else v for v in variants), utility) for variants, utility in map(split_variants, dict.fromkeys(tokens))]
    colourless = {(m.group(1), when) for when, m in ((when, _NO_COLOUR.match(u)) for when, u in split) if m}
    by_kind = {}  # type: Dict[str, Set[str]]
    for _, u in split:
        by_kind.setdefault(u.lstrip("-").split("-")[0], set()).add(u)
    for when, u in split:
        if not any(variant.search(v) for v in when):
            continue
        plain = _PLAIN_UTILITY.match(u)
        if plain:
            if len(by_kind[plain.group(1)]) > 1:
                return True
        elif _FOCUS_UTILITY.match(u) and not _UNSEEN_UTILITY.search(u):
            # transparent whenever it is there; "dark:focus:ring-transparent" leaves the ring of light mode
            if not (_NO_COLOUR_NAMED.match(u) and any(u.split("-")[0] == name and always <= when for name, always in colourless)):
                return True
    return False


# what the caller of a component adds to its classes; the component on its own has to show the focus without it
_FROM_CALLER = re.compile(r"^(?:[\w$]+\.)*(?:class|className|\$\$props\.class)$")


_STYLING_ATTR = re.compile(r"(?:v-bind|x-bind)?[:\[]?(?:class|style)", re.IGNORECASE)
_FOCUS_HANDLER = re.compile(r"^(?:on:?|@|v-on:|x-on:|\()focus(?:in)?\b", re.IGNORECASE)
# it styles the element, or notes that it has the focus: setFocused(true), isFocused = true. Whoever notes that draws it somewhere
_HANDLES_FOCUS = re.compile(r"\.(?:style|classList|className)\b|(?<!\w)(?=\w*focus)(?:set\w+\s*\(|\w+(?:\.value)?\s*=(?!=))", re.IGNORECASE)


def _may_be_styled_in_code(node: Node) -> bool:
    """Its class list takes in a constant or a call whose classes are not written here, or the code looks at the focus:
    ``cn("outline-none", ring)``, ``focused && "ring-2"``, ``class:ring-2={focused}``, ``onFocus={(e) => e.target.style...}``."""
    classes = classes_of(node)
    if any(not _FROM_CALLER.match(part) for part in classes.unread):
        return True
    draws = any(_FOCUS_UTILITY.match(split_variants(name)[1]) for name in classes.conditional)
    for attr in node.attrs:
        if attr.kind == "str" and not _FOCUS_HANDLER.match(attr.name):
            continue
        if _STYLING_ATTR.match(attr.name) and re.search("focus", names_in(attr.value or ""), re.IGNORECASE):
            return True
        if _FOCUS_HANDLER.match(attr.name) and (draws or _HANDLES_FOCUS.search(attr.value or "")):
            return True
    return False


def _follows_focus(node: Node) -> bool:
    """Is it drawn by a value that is named after the focus: ``className={focused ? "ring-2" : ""}``?"""
    return any(attr.kind == "expr" and not _FOCUS_HANDLER.match(attr.name) and re.search("focus", names_in(attr.value or ""), re.IGNORECASE) for attr in node.attrs)


class _Nearby(object):
    """Whether something else shows the focus of an element: a wrapper with focus-within:, a sibling with peer-focus: or
    a child with group-focus:. Siblings are read once, however many of them ask."""

    def __init__(self, ctx: Context):
        self.ctx = ctx
        self.peers = {}  # type: Dict[int, bool]

    def shows(self, node: Node) -> bool:
        tokens, parent = self.ctx.tokens, node.parent
        if parent is not None and id(parent) not in self.peers:
            self.peers[id(parent)] = any(_shows_focus(tokens(n), _PEER_VARIANT) for n in parent.children)
        if any(_FOCUS_HANDLER.match(attr.name) for attr in node.attrs) and any(map(_follows_focus, itertools.islice(node.ancestors(), 3))):
            return True
        return (parent is not None and self.peers[id(parent)] or any(_shows_focus(tokens(a), _WITHIN_VARIANT) for a in node.ancestors())
                or any(_shows_focus(tokens(n), _GROUP_VARIANT) for n in node.descendants()))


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


_NAMES_FOCUS = re.compile(r"focus|outline|(?<![a-z])ring", re.IGNORECASE)


def _outlines(ctx: Context) -> None:
    if ctx.project.partial_styles:  # the replacement may be in a stylesheet that was not read
        return
    resting, nearby = _Resting(ctx), _Nearby(ctx)
    candidates = _focus_rules(ctx, resting)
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
        if not line or any(_NAMES_FOCUS.search(name) for name in entry.rule.mixes):  # a mixin may bring its focus style along
            continue
        for selector in entry.rule.selectors:
            if _without_focus(selector) or re.search(r"""tabindex=["']?-1""", selector):
                continue
            if not all(_replaced(candidates, resting, entry, one, selector) for one in expand_is(selector) if _focusable(one)):
                ctx.add("A11Y-002", entry.source.rel, line, "%s on %s with no clear focus style in its place" % (label, selector))
                break
    forced = any(d.prop == "outline" and d.important and not removes_outline(d) for e in ctx.entries for d in e.rule.decls if ":focus" in " ".join(e.rule.selectors))
    for source, node in ctx.nodes():
        if not _takes_focus(node, source.dialect) or node.spread:
            continue
        tokens = ctx.tokens(node)
        token = _removes_by_utility(tokens)
        inline = next((d for d in inline_decls(node) if removes_outline(d)), None)
        if not (token or inline and not forced) or _shows_focus(tokens) or resting.undone(tokens) or _may_be_styled_in_code(node) or nearby.shows(node):
            continue
        if token:
            ctx.add("A11Y-002", source.rel, node.line, "%s on <%s> with no clear focus: or focus-visible: style in its place" % (token, node.name))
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
                ctx.add("A11Y-002", source.rel, line, "%s in a class variant definition with no clear focus-visible: style in its place" % token)


# --- elements ---------------------------------------------------------------

_IMAGE_COMPONENT_IMPORT = re.compile(r"""import\s+(?:(\w+)|\{([^{}]*)\})[^;'"]{0,500}?from\s*["'](?:next/image|next/legacy/image|gatsby-plugin-image|astro:assets|@unpic/\w+)["']""")
_INTERACTIVE = {"a", "button", "input", "select", "textarea", "summary", "option", "label", "details", "audio", "video", "area", "dialog", "menu"}
_KEY_HANDLER = re.compile(r"^(?:onkey(?:down|up|press)(?:capture)?|(?:@|v-on:|x-on:|on:|\()key(?:down|up|press)\b.*)$", re.IGNORECASE)
_CLICK = re.compile(r"^(?:onclick(?:capture)?|\(click\)|@click(?:\..*)?|v-on:click(?:\..*)?|on:click(?:\|.*)?|x-on:click(?:\..*)?)$", re.IGNORECASE)
# elements that do nothing when pressed; other lower-case tags may be a canvas library's (<mesh>, <group>)
_PLAIN = frozenset("div span p li ul ol dl dt dd section article aside header footer main nav figure figcaption img svg table thead tbody tr td th "
                   "h1 h2 h3 h4 h5 h6 i b em strong small blockquote pre code time address form fieldset legend picture".split())
# the items of a widget that may hold the focus itself and take the keys for them, and what such a widget is
_ITEM_ROLES = frozenset("option menuitem menuitemcheckbox menuitemradio treeitem tab gridcell row".split())
_FIELD_ITEMS = frozenset("option treeitem gridcell row".split())  # what the list below a combobox is made of
_ITEM_HOLDERS = frozenset("combobox grid listbox menu menubar tablist toolbar tree treegrid".split())
_CLOSES_ONLY = re.compile(r"^(?!.*(?:arrow|enter|space|navigat|move|select|keys?down|nav\b)).*(?:esc|close|dismiss)", re.IGNORECASE | re.DOTALL)  # onKeyDown={closeOnEscape}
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
    points = {}  # type: Dict[str, bool]  # by file: does a field in it say which option is active, as that of a combobox does?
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
        around = []  # type: List[Node]
        if node.static("role") in _ITEM_ROLES:
            around = list(node.ancestors())
            if source.rel not in points:
                points[source.rel] = any(n.has("aria-activedescendant") for n in source.scan.nodes)
            if (points[source.rel] and node.static("role") in _FIELD_ITEMS or any(a.has("aria-activedescendant") for a in around)
                    or any(a.static("role") in _ITEM_HOLDERS and (a.has("tabindex", "tabIndex") or a.spread) for a in around)):
                continue
        missing = []
        if not node.has("role"):
            missing.append("role")
        if not node.has("tabindex", "tabIndex"):
            missing.append("tabindex")
        if not (any(_KEY_HANDLER.match(a.name) for a in node.attrs) or any(_KEY_HANDLER.match(a.name) and not _CLOSES_ONLY.match(a.value or "") for n in around for a in n.attrs)):
            missing.append("a key handler")
        if missing:
            ctx.add("A11Y-004", source.rel, node.line, "click handler on <%s> without %s" % (node.name, ", ".join(missing)))


def _label_targets(ctx: Context):
    """({(page or None, id)} named by a label, files with a computed target). A whole page labels only its own fields."""
    static, dynamic = set(), set()
    for source, node in ctx.nodes():
        if node.lname == "label" or node.name.endswith("Label") or node.has("htmlFor"):  # <Text as="label" htmlFor="x">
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


# a property that may become the name of what is inside
_MAY_NAME = re.compile(r"label|title|text|tip$|hint|(?<!-)description|content|children|props$", re.IGNORECASE)
# components that tie a label to the field inside them ...
_FIELD_ROW = re.compile(r"^Labell?ed|(?:Label|Field|^Form(?:Item|Control|Row|Element|Entry|Input))(?:\.Root)?$")
# ... and those that do when they hold one, or are given its text
_MAY_HOLD_LABEL = re.compile(r"(?:^FormGroup|^Form\.\w+|Combo[Bb]ox|Autocomplete|Picker)(?:\.Root)?$")
# React Aria names the buttons inside these and says what they do, and the ones with these slots. The first few are its names, but not only its
_LIKE_REACT_ARIA = re.compile(r"(?:SearchField|NumberField|ComboBox|RangeCalendar)$")
_NAMES_ITS_BUTTONS = re.compile(r"(?:SearchField|NumberField|Combo[Bb]ox|Autocomplete|Picker|Calendar)$")
_REACT_ARIA = re.compile(r"""\b(?:im|ex)port\s+(?:\*\s*as\s+\w+|\{[^{}]*(?:SearchField|NumberField|Combo[Bb]ox|Autocomplete|Picker|Calendar)\b[^{}]*\})\s*from\s*["'](?:react-aria|@react-aria/|@react-spectrum/|@adobe/react-spectrum)""")
_NAMED_SLOTS = frozenset("chevron clear decrement drag increment next previous remove".split())


def _holds_label(around: Node) -> bool:
    """A label that names no field: then the component around both ties them together."""
    return any(n.lname.endswith("label") and not n.has("for", "htmlFor") for n in itertools.islice(around.descendants(), 60))


def _labels_its_field(around: Node) -> bool:
    if around.lname == "label" or around.has("label") or around.static("as", "component", "tag") == "label" or _FIELD_ROW.search(around.name):
        return True
    return bool(_MAY_HOLD_LABEL.search(around.name)) and (around.spread or any(_MAY_NAME.search(attr.name) for attr in around.attrs) or _holds_label(around))


def _labelled(ctx: Context, source: SourceFile, node: Node, static_for: set, dynamic_for: set) -> bool:
    """A label around the field or pointing at it, or one that may be where this scan did not look."""
    if any(map(_labels_its_field, node.ancestors())):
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


def _unnamed_component(node: Node, icons: set, aria: bool) -> Tuple[str, str]:
    """(rule, what is wrong) for a component whose name can only come from what is written here; ("", "") for others.
    ``aria``: the project has such components of React Aria."""
    if node.spread or any(_MAY_NAME.search(a.name) for a in node.attrs):
        return "", ""
    if node.name in _TEXT_FIELDS:
        return ("A11Y-011", "has a placeholder but no label") if node.has("placeholder") else ("", "")
    if node.name not in _BUTTONS | LINK_COMPONENTS or node.has("name", "alt") or not any(c.lname == "svg" or is_icon(c, icons) for c in node.children):
        return "", ""
    own = any(_CLICK.match(a.name) for a in node.attrs)  # it does something by itself, so nobody else says what
    if node.static("slot") in _NAMED_SLOTS or any(_NAMES_ITS_BUTTONS.search(a.name) and (aria or _LIKE_REACT_ARIA.search(a.name) and not own or _holds_label(a)) for a in node.ancestors()):
        return "", ""
    # a tooltip that takes its text as a property may name the button too
    if any("tooltip" in a.lname and any(_MAY_NAME.search(attr.name) for attr in a.attrs) for a in node.ancestors()) or has_accessible_name(node, icons):
        return "", ""
    return "A11Y-012" if node.name in _BUTTONS else "A11Y-013", "shows only an icon and has no accessible name"


def _names(ctx: Context) -> None:
    static_for, dynamic_for = _label_targets(ctx)
    from_scripts = _named_by_scripts(s for s in ctx.scripted() if s.dialect in ("js", "jsx"))
    aria = any(_REACT_ARIA.search(s.text) for s in ctx.scripted())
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
                rule, problem = _unnamed_component(node, icons, aria)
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
