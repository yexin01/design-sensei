"""Motion checks (MOT-001 ... MOT-008).

Reduced-motion coverage is judged where the motion is, never once for the whole project:

* a CSS rule that moves something is covered when it sits inside ``no-preference``, when a
  ``reduce`` rule whose selector covers it (and can win the cascade) switches the motion off,
  or when a global stylesheet resets everything with ``* { ... !important }``;
* a JavaScript file that animates must itself consult the preference (or import a local
  module that does); a ``<MotionConfig reducedMotion="user">`` covers Motion components;
* Tailwind ``animate-*`` classes need ``motion-safe:`` or ``motion-reduce:`` on the element.
"""

from __future__ import annotations

import functools
import itertools
import posixpath
import re
from typing import Callable, Container, Dict, Iterable, Iterator, List, Optional, Set, Tuple

from .. import cssscan
from .common import (MAX_CANDIDATES, NUMBER, SelectorIndex, Weight, class_tokens, closing, covers, inline_decls, last_value, parse_selector, seconds, specificity,
                     split_selector, split_variants)
from .context import Context, StyleEntry, minds_motion
from .project import SourceFile

LAYOUT_PROP = re.compile(r"^(?:(?:min-|max-)?(?:width|height)|top|left|right|bottom|(?:margin|padding|inset)(?:-[a-z-]+)?)$")
# animating only these does not move anything
_STILL_PROP = re.compile(r"^(?:opacity|color|background(?:-color)?|fill|stroke|visibility|box-shadow|text-shadow|filter|backdrop-filter|z-index|pointer-events|"
                         r"text-decoration(?:-color)?|outline(?:-color|-offset|-width)?|border(?:-(?:top|right|bottom|left))?-color|caret-color|accent-color|"
                         r"animation-timing-function|content-visibility|display|--[\w-]+)$")
_ANIM_KEYWORDS = {"ease", "ease-in", "ease-out", "ease-in-out", "linear", "step-start", "step-end", "infinite", "alternate", "alternate-reverse", "reverse",
                  "normal", "forwards", "backwards", "both", "none", "running", "paused", "initial", "inherit", "unset", "revert", "allow-discrete"}
_UNIVERSAL = {"*", "*::before", "*::after", "*:before", "*:after", "html *", "body *", ":root *"}
_REMOVES = ("display", "visibility", "content")  # these stop motion without touching the property that declares it
# what a script may put on the page, or its absence: .reduce-motion, [data-motion="off"], :not(.motion-ok)
_MARK = re.compile(r":not\(\s*(\[[^\[\]]*\]|\.[-\w]+)\s*\)|\[[^\[\]]*\]|\.[-\w]+")
# the page in any state (html.js) but one of two themes, or the box that an app is drawn into; "" is any of them
_PAGE = re.compile(r"^(?:(?:html|body|:root|:host)(?![-\w])(?!.*(?:dark|light|theme)).*|[#.](?:app|root|page|site|layout|__next|__nuxt|svelte))?$", re.IGNORECASE)
_AROUND = re.compile(r"^:(?:global|host-context)\((.+)\)$")  # how CSS modules and Angular write what is around a component
_WISH = re.compile(r"reduc|prefer|respect|a11y|accessible", re.IGNORECASE)
_MAY_BE_MARKED = re.compile(r"motion|anim", re.IGNORECASE)
_THING = re.compile(r"(?:motion|anim(?:ation)?s?)[-_]+(?:toggle|switch|button|btn|control|setting|option|demo|note|hint|label|banner)s?$", re.IGNORECASE)  # .reduce-motion-toggle
_STATE = re.compile(r"\[[^\[\]]*\]|(?<!:):(?!:|before|after)[-\w]+(?:\([^()]*\))?")  # what an element can be in and out of
_BLOCK = re.compile(r"^(\.[A-Za-z][\w-]*?)--")  # .toast--no-animation is a variant of .toast


def _is_mark(m: "re.Match") -> bool:
    return minds_motion(m.group(1) or m.group()) and not _THING.search(m.group())


def _without_mark(m: "re.Match") -> str:
    block = _BLOCK.match(m.group())
    return m.group() if not _is_mark(m) else block.group(1) if block else ""


def _unmarked(selector: str) -> Optional[str]:
    """What a rule for a page that a script has marked is for: ``.x`` for ``html[data-motion="reduced"] .x``. None without such
    a mark. One that only says "off" has to be on the page: ``.x.no-animation`` is a variant of .x, but whoever sets
    ``.x[data-reduced-motion]`` knows what the reader wants."""
    pieces, found, outermost = split_selector(selector.strip()), False, True
    for i in range(0, len(pieces), 2):
        piece = _AROUND.sub(r"\1", pieces[i])
        marks = [m.group() for m in _MARK.finditer(piece) if _is_mark(m)]
        rest = _MARK.sub(_without_mark, piece)
        on_page = bool(_PAGE.match(rest) and (rest or outermost))
        outermost = outermost and on_page
        if not marks:
            continue
        found = True
        if on_page:
            pieces[i:i + 2] = ["", ""] if i < len(pieces) - 1 else [rest or "html"]  # everything is in the page
        elif rest and any(map(_WISH.search, marks)):
            pieces[i] = rest
        else:
            return None
    return "".join(pieces) if found else None


def _animation_parts(value: str, known: Container[str]) -> List[Tuple[str, Optional[float], bool]]:
    """(name, duration in seconds, infinite) for each animation in an ``animation`` shorthand. ``known``: the names of
    the project's keyframes, among them those that styled components insert (``var(--js-expr-name)``)."""
    out = []
    for item in cssscan.split_list(value):
        name, duration, infinite = "", None, False
        for token in cssscan.tokens(item):
            low = token.lower()
            if seconds(low) is not None:
                duration = seconds(low) if duration is None else duration
            elif low == "infinite":
                infinite = True
            elif token not in known and (low in _ANIM_KEYWORDS or "(" in low or re.match(r"^-?" + NUMBER + "$", low)):
                continue
            else:
                name = token.strip("\"'")
        if name and "paused" not in item.lower().split():  # a paused animation waits for whatever starts it
            out.append((name, duration, infinite))
    return out


def _transition_parts(value: str) -> List[Tuple[str, Optional[float]]]:
    """(property, duration) for each item of a ``transition`` shorthand; a missing property means "all"."""
    out = []
    for item in cssscan.split_list(value):
        prop, duration, unknown = "", None, False
        for token in cssscan.tokens(item):
            low = token.lower()
            if seconds(low) is not None:
                duration = seconds(low) if duration is None else duration
            elif low.startswith(("var(", "calc(")):
                unknown = True
            elif low in _ANIM_KEYWORDS - {"none", "initial", "inherit", "unset", "revert"} or "(" in low:
                continue
            else:
                prop = low
        if not prop:
            if unknown or duration is None:
                continue
            prop = "all"
        if prop not in ("none", "initial", "inherit", "unset", "revert"):
            out.append((prop, duration))
    return out


class _Motion(object):
    def __init__(self, ctx: Context):
        self.ctx = ctx
        config = ctx.config
        self.static_first = config.get("reduced_motion") == "static_first"
        intensity = config.get("motion_intensity")
        self.intensity = intensity if isinstance(intensity, int) else 5
        self.level = "error" if self.static_first else "warning"
        self.overrides = list(self._for_less_motion(ctx.entries))
        self._indexes: Dict[str, SelectorIndex] = {}
        self._moves: Dict[Tuple[str, str], bool] = {}
        self._weights: Dict[str, Weight] = {}
        self.universal = {kind: self._universal_reset(kind) for kind in ("animation", "transition", "scroll")}

    # -- CSS coverage ------------------------------------------------------------
    @staticmethod
    def _for_less_motion(entries: Iterable[StyleEntry]) -> Iterator[Tuple[StyleEntry, List[Tuple[str, Weight]]]]:
        """The rules for those who want less motion, by the media query or by a mark on the page. With each: what it is for, and
        how much its selector weighs."""
        for entry in entries:
            query = entry.motion_query()
            if entry.keyframes() or query == "no-preference":
                continue
            targets = [(s if query else _unmarked(s), s) for s in entry.rule.selectors if query or _MAY_BE_MARKED.search(s)]
            if any(target for target, _ in targets):
                yield entry, [(target, specificity(parse_selector(s))) for target, s in targets if target]

    def keyframes_move(self, source: SourceFile, name: str) -> bool:
        """Whichever of the keyframes with this name the file means."""
        key = (source.rel if source.rel in self.ctx.keyframes.get(name, ()) else "", name)
        found = self._moves.get(key)
        if found is None:
            blocks = self.ctx.keyframes_for(source, name)
            found = self._moves[key] = (all(any(not _STILL_PROP.match(d.prop) for e in entries for d in e.rule.decls) for entries in blocks) if blocks
                                        else not re.search(r"fade|colou?r|opacity|blink|shimmer|glow", name, re.IGNORECASE))
        return found

    def neutralizes(self, entry: StyleEntry, kind: str, important_only: bool = False) -> Set[str]:
        """The properties of this rule that switch this kind of motion off."""
        return {d.prop for d in entry.rule.decls if (d.important or not important_only) and self._stops(entry.source, d, kind)}

    def _stops(self, source: SourceFile, d: cssscan.Decl, kind: str) -> bool:
        value = d.value.lower()
        if d.prop in _REMOVES:
            return value in ("none", "hidden") and kind != "scroll"
        if kind == "scroll":
            return d.prop == "scroll-behavior" and value == "auto"
        if d.prop == kind + "-duration":
            times = [seconds(v) for v in cssscan.split_list(value)]
            return bool(times) and all(t is not None and t <= 0.02 for t in times)
        if kind == "animation":
            parts = _animation_parts(d.value, self.ctx.keyframes) if d.prop == "animation" else []
            return (d.prop in ("animation", "animation-name") and value == "none"
                    or d.prop == "animation-play-state" and value == "paused"
                    or bool(parts) and not any(self.keyframes_move(source, n) for n, _, _ in parts)
                    or d.prop == "animation-name" and value in self.ctx.keyframes and not self.keyframes_move(source, value))
        if d.prop == "transition-property":
            return value == "none" or all(_STILL_PROP.match(p) for p in cssscan.split_list(value))
        if d.prop == "transition":
            items = _transition_parts(value)
            return value == "none" or bool(items) and all(_STILL_PROP.match(p) for p, _ in items)
        return False

    def _universal_reset(self, kind: str) -> List[SourceFile]:
        """Files whose ``reduce`` rules reset every element; an empty list when there is none."""
        return [e.source for e, targets in self.overrides
                if not e.sheet.scoped and any(target in _UNIVERSAL for target, _ in targets) and self.neutralizes(e, kind, important_only=True)]

    def covered(self, entry: StyleEntry, selector: str, kind: str) -> bool:
        if entry.motion_query() or self.ctx.project.partial_styles or _MAY_BE_MARKED.search(selector) and _unmarked(selector):
            return True
        if (self.universal[kind] and not entry.sheet.scoped) or entry.source in self.universal[kind]:
            return True
        wanted = specificity(parse_selector(selector))
        declared = {d.prop for d in entry.rule.decls}
        index = self._index(kind)
        for read, (other, candidate, weight, important, stops) in enumerate(itertools.chain(index.candidates(selector), index.universal)):
            if read >= MAX_CANDIDATES:
                return True
            if other.sheet is not entry.sheet and (other.sheet.scoped and other.source is not entry.source):
                continue
            # the same target with more around it, in the same sheet: ".grid .tools > img" for ".tools > img"
            narrowed = parse_selector(selector).compounds
            if other.sheet is entry.sheet and parse_selector(candidate).compounds[-len(narrowed):] == narrowed:
                return True
            if candidate not in _UNIVERSAL and covers(candidate, selector):
                later = other.sheet is not entry.sheet or other.rule.order > entry.rule.order
                # the cascade only weighs rules that set the same property; "animation: none" also takes away the duration, which a rule
                # with nothing but a name does not give back, unless another one does
                if important or weight > wanted or (weight == wanted and later) or any(p in _REMOVES and p not in declared for p in stops) or (
                        "animation" in stops and not declared & {"animation", "animation-duration"} and self._timed(selector) <= weight):
                    return True
            elif candidate in _UNIVERSAL and important:
                return True
        return False

    @functools.cached_property
    def _durations(self) -> "SelectorIndex[str]":
        """The selectors that set nothing but the duration of an animation, by what they target."""
        return SelectorIndex([(s, s) for e in self.ctx.entries if not (e.motion_query() or e.keyframes())
                              and any(d.prop == "animation-duration" for d in e.rule.decls) for s in e.rule.selectors])

    def _timed(self, selector: str) -> Weight:
        """How much the heaviest rule weighs that gives this element, in some state, nothing but the duration of its animation."""
        found = self._weights.get(selector)
        if found is None:
            rules = itertools.islice(self._durations.candidates(selector), MAX_CANDIDATES)
            found = self._weights[selector] = max((specificity(parse_selector(s)) for s in rules if covers(_STATE.sub("", s) or "*", selector)), default=(0, 0, 0))
        return found

    def _index(self, kind: str) -> "SelectorIndex":
        """The ``reduce`` rules that stop this kind of motion, by what they target."""
        found = self._indexes.get(kind)
        if found is None:
            pairs, universal = [], []
            for other, targets in self.overrides:
                stops = self.neutralizes(other, kind)
                if not stops:
                    continue
                important = bool(self.neutralizes(other, kind, important_only=True))
                for candidate, weight in targets:
                    item = (other, candidate, weight, important, stops)
                    if candidate in _UNIVERSAL:
                        universal.append(item)
                    else:
                        pairs.append((candidate, item))
            found = self._indexes[kind] = SelectorIndex(pairs)
            found.universal = [item for item in universal if item[3]]  # only an !important one covers
        return found

    def uncovered(self, entry: StyleEntry, kind: str) -> str:
        """The first selector of a rule whose motion nobody can switch off; "" when there is none."""
        if any(map(minds_motion, entry.rule.mixes)):  # @include reduced-motion; ${noMotion}
            return ""
        for selector in entry.rule.selectors:
            if not self.covered(entry, selector, kind):
                return selector
        return ""

    def css(self) -> None:
        ctx = self.ctx
        for entry in ctx.entries:
            rel = entry.source.rel
            if entry.keyframes():
                continue
            count = last_value(entry.rule.decls, "animation-iteration-count")
            infinite_count = bool(count and "infinite" in count.value.lower())
            state = last_value(entry.rule.decls, "animation-play-state")
            paused = bool(state and state.value.strip().lower() == "paused")
            for d in entry.rule.decls:
                value = d.value.lower()
                if d.prop in ("animation", "animation-name") and not paused:
                    parts = _animation_parts(d.value, ctx.keyframes) if d.prop == "animation" else [(n, None, False) for n in cssscan.split_list(d.value) if n.lower() != "none"]
                    for name, duration, infinite in parts:
                        infinite = infinite or infinite_count
                        if duration == 0 or name.startswith("var(") and name not in ctx.keyframes:
                            continue
                        if self.intensity <= 3 and infinite:
                            ctx.add("MOT-008", rel, d.line, "infinite animation '%s' on %s while motion_intensity is %d" % (name, entry.rule.selectors[0], self.intensity))
                        if not self.keyframes_move(entry.source, name):
                            continue
                        selector = self.uncovered(entry, "animation")
                        if selector:
                            ctx.add("MOT-001", rel, d.line, "%sanimation '%s' on %s has no prefers-reduced-motion alternative" % ("infinite " if infinite else "", name, selector),
                                    severity=self.level)
                elif d.prop == "scroll-behavior" and value == "smooth":
                    selector = self.uncovered(entry, "scroll")
                    if selector:
                        ctx.add("MOT-007", rel, d.line, "scroll-behavior: smooth on %s has no reduced-motion override" % selector)
                if d.prop in ("transition", "transition-property"):
                    self.transition(entry, d)
            for value, line in entry.rule.applies:
                self.classes(value.split(), rel, line, None)

        for name, files in sorted(ctx.keyframes.items()):
            for rel, entries in files.items():
                first = next((d for e in entries for d in e.rule.decls if LAYOUT_PROP.match(d.prop)), None)
                if first is not None:
                    ctx.add("MOT-004", rel, first.line, "@keyframes %s animates a layout property (%s)" % (name, first.prop))

    def transition(self, entry: StyleEntry, d: cssscan.Decl) -> None:
        ctx, rel = self.ctx, entry.source.rel
        if d.prop == "transition":
            parts = _transition_parts(d.value)
            named = last_value(entry.rule.decls, "transition-property")
            if named and entry.rule.decls.index(named) > entry.rule.decls.index(d):  # it replaces the "all"
                parts = [part for part in parts if part[0] != "all"]
        else:
            timed = last_value(entry.rule.decls, "transition-duration")
            duration = seconds(cssscan.split_list(timed.value)[0]) if timed else None
            parts = [(p.lower(), duration) for p in cssscan.split_list(d.value) if p.lower() not in ("none", "initial", "inherit", "unset")]
        layout, moving, slow = [], [], []  # type: List[str], List[str], List[float]
        for prop, duration in parts:
            if prop == "all":
                ctx.add("MOT-005", rel, d.line, "transition on all properties (%s)" % entry.rule.selectors[0])
            elif LAYOUT_PROP.match(prop) and duration != 0:  # 0s is a delayed switch, not an animation
                layout.append(prop)
            if duration and duration > 0.4:
                slow.append(duration)
            moves = prop in ("all", "transform", "translate", "rotate", "scale") or LAYOUT_PROP.match(prop)
            if moves and duration is not None and (duration >= 0.5 or (self.static_first and duration)):
                moving.append(prop)
        if layout:
            ctx.add("MOT-004", rel, d.line, "transition on a layout property (%s)" % ", ".join(layout))
        if self.intensity <= 3 and slow:
            ctx.add("MOT-008", rel, d.line, "%gs transition while motion_intensity is %d" % (max(slow), self.intensity))
        if moving:
            selector = self.uncovered(entry, "transition")
            if selector:
                ctx.add("MOT-001", rel, d.line, "%s transition on %s has no prefers-reduced-motion alternative" % (", ".join(moving), selector), severity=self.level)

    # -- utility classes and inline styles ----------------------------------------
    def classes(self, tokens: List[str], rel: str, line: int, node) -> None:
        ctx = self.ctx
        split = [split_variants(t) for t in tokens]
        unread = ctx.project.partial_styles  # a global reset may be in a stylesheet that was not read
        reduced_off = any("motion-reduce" in v and u in ("animate-none", "hidden", "[animation:none]") for v, u in split)
        scroll_off = any("motion-reduce" in v and u == "scroll-auto" for v, u in split)
        for variants, utility in split:
            if utility == "transition-all":
                ctx.add("MOT-005", rel, line, "Tailwind transition-all transitions every property")
            m = re.match(r"^transition-\[([^\]]+)\]$", utility)
            if m and any(LAYOUT_PROP.match(p.strip()) for p in m.group(1).split(",")):
                ctx.add("MOT-004", rel, line, "transition on a layout property (%s)" % m.group(1))
            if utility == "scroll-smooth" and "motion-safe" not in variants and not (scroll_off or unread or self.universal["scroll"]):
                ctx.add("MOT-007", rel, line, "scroll-smooth without motion-safe: or motion-reduce:scroll-auto")
            if utility.startswith("animate-") and utility not in ("animate-none", "animate-pulse", "animate-in", "animate-out"):
                loader = utility == "animate-spin" and node is not None and (
                    re.search(r"load|spinner", node.name + " " + " ".join(tokens), re.IGNORECASE)
                    or any(a.static("role") == "status" or a.has("aria-busy") for a in [node] + list(node.ancestors())))
                if loader:
                    continue
                if self.intensity <= 3:
                    ctx.add("MOT-008", rel, line, "%s while motion_intensity is %d" % (utility, self.intensity))
                if "motion-safe" not in variants and not (reduced_off or unread or self.universal["animation"]):
                    ctx.add("MOT-001", rel, line, "%s has no motion-safe: or motion-reduce: variant" % utility, severity=self.level)

    def markup(self) -> None:
        for source, node in self.ctx.nodes():
            tokens = self.ctx.tokens(node)
            if tokens:
                self.classes(tokens, source.rel, node.line, node)
            decls = inline_decls(node)
            for d in decls:
                value = d.value.lower()
                if d.prop == "transition":
                    for prop, duration in _transition_parts(value):
                        if prop == "all":
                            self.ctx.add("MOT-005", source.rel, d.line, "transition on all properties (inline style)")
                        elif LAYOUT_PROP.match(prop) and duration != 0:
                            self.ctx.add("MOT-004", source.rel, d.line, "transition on a layout property (%s)" % prop)
                elif d.prop == "animation" and any(self.keyframes_move(source, n) for n, t, _ in _animation_parts(d.value, self.ctx.keyframes) if t != 0):
                    if not (self.universal["animation"] or self.ctx.project.partial_styles or _handles(source)):
                        self.ctx.add("MOT-001", source.rel, d.line, "inline animation without reduced-motion handling in this file", severity=self.level)


# --- JavaScript -----------------------------------------------------------------

_HANDLING_NAMES = re.compile(r"\b(?:useReducedMotion|usePrefersReducedMotion|prefersReducedMotion|shouldReduceMotion|reducedMotion|reduceMotion|REDUCED_MOTION)\b")
_MOTION_LIBS = re.compile(r"^(?:framer-motion|motion(?:/react|/vue)?|motion-v)$")
_MOVE_KEYS = re.compile(r"(?<![\w-])(?:x|y|z|scale[XY]?|rotate[XYZ]?|width|height|top|left|right|bottom|translate[XY]?|skew[XY]?|pathLength|offsetDistance)\s*:")
_MOTION_PROPS = ("animate", "initial", "whilehover", "whileinview", "whiletap", "whilefocus", "exit", "variants", "layout", "layoutid")
_JS_EVIDENCE = (
    ("GSAP", re.compile(r"\bgsap\s*\.\s*(?:to|from|fromTo|timeline)\s*\(|\bScrollTrigger\s*\.\s*(?:create|batch)\s*\(")),
    ("Lenis smooth scrolling", re.compile(r"\bnew\s+Lenis\s*\(")),
    ("a WebGL frame loop (useFrame)", re.compile(r"\buseFrame\s*\(")),
    ("anime.js", re.compile(r"\banime\s*(?:\.\s*timeline\s*)?\(\s*\{")),
    ("Vanta", re.compile(r"\bVANTA\s*\.\s*\w+\s*\(")),
    ("scroll-linked motion", re.compile(r"(?<!return )\buseScroll\s*\(")),  # one that hands it on moves nothing
    ("Web Animations", re.compile(r"\.animate\s*\(\s*[\[{]")),
)
_RAF = re.compile(r"\brequestAnimationFrame\s*\(\s*([A-Za-z_$][\w$]*)?")


def raf_loop_line(code: str, inside: Callable[[int], bool] = lambda at: True) -> int:
    """Line of a self-rescheduling requestAnimationFrame loop in masked code that is started ``inside``, or 0."""
    tried = set()  # type: set
    for call in _RAF.finditer(code):
        name = call.group(1)
        if not name or name in ("function", "async") or name in tried or len(tried) >= MAX_CANDIDATES or not inside(call.start()):
            continue
        tried.add(name)  # each definition is searched for once
        definition = re.search(r"\bfunction\s+%s\b|\b(?:const|let|var)\s+%s\s*=\s*(?:async\s*)?(?:function|\()|\b%s\s*=\s*(?:\([^()]*\)|\w+)\s*=>" % ((re.escape(name),) * 3), code)
        if definition and len(re.findall(r"\b%s\b" % re.escape(name), code)) >= 3:
            # a loop asks for the next frame from inside itself; a resize handler that schedules one does not
            brace, newline = code.find("{", definition.start()), code.find("\n", definition.start())
            end = closing(code, brace) if brace >= 0 and (newline < 0 or brace < newline or "=>" not in code[definition.start():newline]) else newline
            if re.search(r"\brequestAnimationFrame\s*\(\s*%s\b" % re.escape(name), code[definition.start():end if end >= 0 else len(code)]):
                return code.count("\n", 0, call.start()) + 1
    return 0


_PREFERENCE_QUERY = re.compile(r"\(\s*prefers-reduced-motion")  # as a media query is written, not as prose mentions it


def _handles(source: SourceFile) -> bool:
    """The file consults the preference in code (a mention in a comment does not count)."""
    scan = source.scan
    if any(_PREFERENCE_QUERY.search(value) or "motion-safe:" in value or "motion-reduce:" in value for _, _, value in scan.strings):
        return True
    if _HANDLING_NAMES.search(scan.code):
        return True
    return any(t.startswith(("motion-safe:", "motion-reduce:")) for node in scan.nodes for t in class_tokens(node))


def _resolve_import(ctx: Context, source: SourceFile, spec: str) -> Optional[SourceFile]:
    if spec.startswith("."):
        bases = [posixpath.normpath(posixpath.join(posixpath.dirname(source.rel), spec))]
    elif spec.startswith(("@/", "~/")):
        bases = [spec[2:], "src/" + spec[2:]]
    else:
        return None
    for base in bases:
        for suffix in ("", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".vue", ".svelte", "/index.ts", "/index.tsx", "/index.js"):
            if base + suffix in ctx.by_rel:
                return ctx.by_rel[base + suffix]
    return None


def handles_reduced_motion(ctx: Context, source: SourceFile) -> bool:
    if _handles(source):
        return True
    for spec, _ in source.scan.imports:
        target = _resolve_import(ctx, source, spec)
        if target is not None and target.dialect is not None and _handles(target):
            return True
    return False


def _motion_component_line(ctx: Context, source: SourceFile) -> int:
    """First ``<motion.*>`` element whose props move something."""
    for node in source.scan.nodes:
        if not node.name.startswith(("motion.", "m.")):
            continue
        for attr in node.attrs:
            if attr.name.lower() not in _MOTION_PROPS:
                continue
            value = attr.value or ""
            # literal objects that only change opacity/colour are still; references to variables are unknown
            if attr.name.lower() in ("layout", "layoutid", "variants") or _MOVE_KEYS.search(value) or not value.strip().startswith(("{", '"', "'", "false")):
                return node.line
    return 0


_MOVEMENT = re.compile(r"\.(?:rotation|position|scale|quaternion|uniforms|offset|zoom)\b|\blookAt\b|\belapsedTime\b|\+=|-=|\+\+")


def _moves(code: str, call: "re.Match") -> bool:
    """Does the callback of this useFrame call change where or how something is drawn? A named one may."""
    argument = code[call.end():closing(code, call.end() - 1, "()")]
    return "=>" not in argument and "function" not in argument or bool(_MOVEMENT.search(argument))


def _javascript(ctx: Context, motion: _Motion) -> None:
    provider = any(node.name == "MotionConfig" and (node.static("reducedMotion") or "") in ("user", "always") for _, node in ctx.nodes())
    for source in ctx.scripted():
        scan = source.scan
        evidence = []  # type: List[Tuple[int, str]]
        code = scan.code
        smooth = 0
        for first, block in scan.code_blocks:
            for label, pattern in _JS_EVIDENCE:
                m = pattern.search(block)
                if m and label.endswith("(useFrame)"):  # a frame callback that only reads or flags moves nothing
                    m = next((call for call in itertools.islice(pattern.finditer(block), MAX_CANDIDATES) if _moves(block, call)), None)
                if m:
                    evidence.append((first + block.count("\n", 0, m.start()), label))
            line = raf_loop_line(block)
            if line:
                evidence.append((first + line - 1, "a requestAnimationFrame loop"))
        if any(_MOTION_LIBS.match(spec) for spec, _ in scan.imports):
            line = _motion_component_line(ctx, source)
            if line and not provider:
                evidence.append((line, "Motion component animation"))
        if provider:
            evidence = [e for e in evidence if e[1] != "scroll-linked motion"]
        for node in scan.nodes:
            if node.name == "ReactLenis":
                evidence.append((node.line, "Lenis smooth scrolling"))
            elif node.has("data-aos"):
                evidence.append((node.line, "scroll reveal (data-aos)"))
        m = re.search(r"\b(?:scrollIntoView|scrollTo|scrollBy)\s*\(\s*\{[^{}]*\bbehavior\s*:", code)
        if m and any(value == "smooth" for _, _, value in scan.strings):
            smooth = code.count("\n", 0, m.start()) + 1
        if evidence or smooth:
            # with files left out, the handling may be in a module, or a provider, that was not read
            unsure = ctx.project.partial and any(spec.startswith((".", "@/", "~/")) and _resolve_import(ctx, source, spec) is None
                                                 or _MOTION_LIBS.match(spec) for spec, _ in scan.imports)
            handled = unsure or handles_reduced_motion(ctx, source)
            if evidence and not handled:
                evidence.sort()
                labels = ", ".join(dict.fromkeys(label for _, label in evidence))
                ctx.add("MOT-001", source.rel, evidence[0][0], "%s without reduced-motion handling in this file" % labels, severity=motion.level)
            if smooth and not handled:
                line = next((line for _, line, value in scan.strings if value == "smooth"), smooth)
                ctx.add("MOT-007", source.rel, line, "smooth scrolling from script without checking prefers-reduced-motion")
        if motion.intensity <= 3:
            for line, label in evidence:
                if label in ("GSAP", "Lenis smooth scrolling", "scroll-linked motion", "scroll reveal (data-aos)"):
                    ctx.add("MOT-008", source.rel, line, "%s while motion_intensity is %d" % (label, motion.intensity))
        _cleanup(ctx, source)


def _cleanup(ctx: Context, source: SourceFile) -> None:
    for first, block in source.scan.code_blocks:
        effects = [(m.end(), closing(block, m.end() - 1, "()")) for m in itertools.islice(
            re.finditer(r"(?:\b(?:useEffect|useLayoutEffect|useIsomorphicLayoutEffect|onMounted|onMount)|\$effect)\s*\(", block), MAX_CANDIDATES)]

        def inside(at: int, effects: list = effects) -> bool:
            return any(a <= at < b for a, b in effects)

        def line_of(pattern: str, first: int = first, block: str = block, inside: Callable = inside) -> int:
            """The line of the first match inside an effect body; 0 when none is."""
            m = next((m for m in re.finditer(pattern, block) if inside(m.start())), None)
            return first + block.count("\n", 0, m.start()) if m else 0

        code = source.scan.code
        line = line_of(r"\bnew\s+Lenis\s*\(")
        if line and not re.search(r"\.destroy\s*\(", code):
            ctx.add("MOT-006", source.rel, line, "Lenis instance created in an effect without destroy()", "return a cleanup that calls lenis.destroy()")
        line = line_of(r"\bgsap\s*\.\s*(?:to|from|fromTo|timeline)\s*\(")
        if line and not re.search(r"\.revert\s*\(|\bgsap\s*\.\s*context\b|\buseGSAP\b|\bkill(?:TweensOf)?\s*\(", code):
            ctx.add("MOT-006", source.rel, line, "GSAP animation created in an effect without revert/kill cleanup", "wrap in gsap.context() or useGSAP and revert on unmount")
        loop = raf_loop_line(block, inside)  # a page script has no teardown, only an effect does
        if loop and "cancelAnimationFrame" not in code:
            ctx.add("MOT-006", source.rel, first + loop - 1, "requestAnimationFrame loop without cancelAnimationFrame", "keep the id and cancel it on teardown")


def check(ctx: Context) -> None:
    motion = _Motion(ctx)
    motion.css()
    motion.markup()
    _javascript(ctx, motion)
