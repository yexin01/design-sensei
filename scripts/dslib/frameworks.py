"""UI frameworks: spellings, families, and whether a pattern can be used in a project. Shared by `search` and `recommend`."""

from __future__ import annotations

import difflib
from typing import Iterable, List, Sequence, Tuple

from dslib.textutil import normalize_framework

# Names in a pattern's ``frameworks`` that do not tie it to one UI framework.
AGNOSTIC = frozenset(["css", "javascript", "typescript", "html", "svg", "webgl", "webgpu", "glsl", "three", "gsap", "lenis", "matter-js", "vite",
                      "tailwind", "animejs", "dotlottie", "nodejs", "python"])
STYLING_ONLY = frozenset(["tailwind"])  # says how a project is styled, not which UI framework it uses
SCRIPT_FREE = frozenset(["css", "html", "svg", "tailwind"])  # a pattern in nothing but these works on a page without JavaScript
REACT_FAMILY = frozenset(["react", "nextjs", "r3f", "framer-motion", "motion", "stylex", "base-ui", "shadcn"])
VUE_FAMILY = frozenset(["vue", "nuxt", "tresjs"])
OTHERS = frozenset(["svelte", "sveltekit", "angular", "solid", "astro"])  # known, whether or not the catalog has anything made for them


def family(name: str) -> frozenset:
    name = normalize_framework(name)
    return next((group for group in (REACT_FAMILY, VUE_FAMILY) if name in group), frozenset([name]))


def fit(listed: Sequence[str], wanted: Sequence[str]) -> Tuple[bool, bool]:
    """(compatible, named). Patterns tied to no UI framework are compatible; ``named`` means the pattern lists one of the wanted frameworks."""
    specific = set(listed) - AGNOSTIC
    if not specific or not set(wanted) - STYLING_ONLY:
        return True, False
    named = bool(specific & {name for w in wanted for name in family(w)})
    return named, named


def usable_with(listed: Sequence[str], wanted: Sequence[str]) -> bool:
    """The ``--framework`` filter of `search`: the pattern lists one of the names, or a wanted UI framework can use it (its
    family, or no UI framework at all: a CSS accordion works in Next.js)."""
    names = {normalize_framework(w) for w in wanted}
    interface = sorted(names - AGNOSTIC)
    return bool(names & {normalize_framework(f) for f in listed}) or bool(interface) and fit(listed, interface)[0]


def unknown(wanted: Iterable[str], listed: Iterable[str]) -> List[str]:
    """The wanted names that are neither in the catalog (``listed``) nor known here, each with the closest known one."""
    known = AGNOSTIC | REACT_FAMILY | VUE_FAMILY | OTHERS | {normalize_framework(f) for f in listed}
    out = []  # type: List[str]
    for name in wanted:
        if normalize_framework(name) not in known:
            close = difflib.get_close_matches(normalize_framework(name), sorted(known), 1, 0.7)
            out.append(name + (" (did you mean %s?)" % close[0] if close else ""))
    return out
