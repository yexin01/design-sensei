"""Which text may have something else painted behind it.

A colour can only be judged against the fills of the element and its ancestors. A hero image,
video or scrim that is taken out of flow and stretched over the box is behind the text without
being an ancestor of it, so the colour behind such text is unknown. A layer that is never shown,
or a see-through backdrop fixed over the whole viewport, is no such thing.
"""

from __future__ import annotations

import re
from typing import Callable, Dict, Iterable, List, Optional, Sequence

from .. import color as colour
from .. import cssscan
from ..htmlscan import Node
from .common import split_variants

# Drawn from their own content, whatever their background says.
REPLACED = frozenset(["img", "video", "picture", "canvas", "svg", "iframe", "object", "embed"])
_ZEROS = frozenset(["0", "0px", "0 0", "0 0 0 0"])
_EDGES = ("top", "right", "bottom", "left")
_SHOWING = frozenset(["block", "flex", "grid", "inline", "inline-block", "inline-flex", "inline-grid", "table", "contents", "flow-root"])
_SEE_THROUGH = re.compile(r"^bg-(?:[a-z]+(?:-\d+)?/(?:\d{1,2}|\[0?\.\d+\])|opacity-\d{1,2})$")


def _never_shown(values: Dict[str, str], split: Sequence[tuple]) -> bool:
    base = {utility for variants, utility in split if not variants}
    later = {utility for variants, utility in split if variants}  # md:block, group-hover:visible
    return ("hidden" in base and not later & _SHOWING) or ("invisible" in base and "visible" not in later) \
        or values.get("display") == "none" or values.get("visibility") == "hidden"


def _backdrop(values: Dict[str, str], names: set) -> bool:
    """Fixed over the viewport and see-through: it dims the page under a dialog, which nobody reads meanwhile."""
    if not (values.get("position") == "fixed" or "fixed" in names):
        return False
    fill = colour.parse_color(values.get("background-color") or values.get("background") or "")
    return any(_SEE_THROUGH.match(name) for name in names) or (fill is not None and fill.a < 1)


def stretched_behind(decls: Sequence[cssscan.Decl], tokens: Iterable[str]) -> bool:
    """Out of flow, spread over the whole box and not just a faint texture (``decls`` in cascade order)."""
    values = {d.prop: d.value.strip().lower() for d in decls}
    split = [split_variants(token) for token in tokens]
    names = {utility for variants, utility in split if not variants}
    if not (values.get("position") in ("absolute", "fixed") or names & {"absolute", "fixed"}):
        return False
    if _never_shown(values, split) or _backdrop(values, names):
        return False
    try:
        if float(values.get("opacity", "1").rstrip("%")) < (50 if values.get("opacity", "").endswith("%") else 0.5):
            return False
    except ValueError:
        pass
    if any(n.startswith("opacity-") and n[8:].isdigit() and int(n[8:]) < 50 for n in names):
        return False
    return bool("inset-0" in names or "size-full" in names or {"w-full", "h-full"} <= names or {"inset-x-0", "inset-y-0"} <= names
                or {edge + "-0" for edge in _EDGES} <= names or values.get("inset") in _ZEROS or all(values.get(e) in _ZEROS for e in _EDGES)
                or (values.get("width") == "100%" and values.get("height") == "100%"))


def covered_elements(nodes: Sequence[Node], stretched: Callable[[Node], bool], paints: Callable[[Node], bool], opaque: Callable[[Node], bool]) -> Callable[[Node], bool]:
    """A test for "something beside this element or one of its ancestors is stretched behind it".

    ``nodes`` in document order. ``stretched``/``paints``/``opaque`` describe one element by itself:
    positioned over its box, filled or drawn, and filled with a colour that hides what is behind.
    """
    painted: Dict[int, bool] = {}
    for node in reversed(nodes):  # children come after their parent
        painted[id(node)] = paints(node) or any(painted.get(id(child), False) for child in node.children)
    covering: Dict[int, List[Node]] = {}
    for node in nodes:
        hidden = node.attr("hidden")
        if hidden is not None and hidden.kind in ("bool", "str"):  # hidden={...} may well be shown
            continue
        if node.parent is not None and painted[id(node)] and (stretched(node) or (node.name.endswith("Image") and node.has("fill"))):  # next/image
            covering.setdefault(id(node.parent), []).append(node)

    def covered(node: Node) -> bool:
        current: Optional[Node] = node
        while current is not None and not opaque(current):
            beside = covering.get(id(current.parent), ()) if current.parent is not None else ()
            if beside and (len(beside) > 1 or beside[0] is not current):
                return True
            current = current.parent
        return False

    return covered
