"""Implementation patterns ranked for a brief, and the facts shown about each one."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, NamedTuple, Optional, Sequence, Tuple

from .. import catalog, frameworks as fw, retrieval
from ..brief import Intent
from ..brief_words import EFFECT_WORDS, FRAMEWORK_WORDS, MOTION_WORDS, Phrase
from ..paths import Layout
from ..textutil import tokenize, truncate, unique
from .settings import DependencyPolicy
from .words import PATTERN_GENERIC_TOKENS, SAME_EFFECT, STYLE_CATEGORY, headline_words, library_names, ruled_out_by, split_words, tag_words

# Design styles are chosen separately; `workflow` patterns (checklists, reference sites, tooling) may be shown when
# they match but are never offered as a fallback implementation.
NON_IMPLEMENTATION_CATEGORIES = (STYLE_CATEGORY,)
UNMATCHED_TOKENS = frozenset(["mobile"])  # where it runs, not which piece to build: matches nothing, yet counts as an unknown word
# Surfaces that nearly every page has: on their own they say little about which pattern to use.
GENERIC_SURFACES = frozenset(["hero"])
EXPRESSIVE_MOODS = frozenset(["artistic", "bold", "edgy", "futuristic", "immersive", "playful"])  # a page with something to show at the top
PAGE_TYPES = frozenset(["landing", "landing page", "homepage", "home page"])  # a kind of page: it has a hero, but nobody asked about the hero
MAX_UNKNOWN_WORDS = 3  # beyond this, and outnumbering the understood words, a brief is mostly about something unknown
MOTION_RANK = {"none": 0, "subtle": 1, "moderate": 2, "intense": 3}
# Pattern scoring.
PATTERN_LEXICAL_WEIGHTS = {"id": 4.0, "title": 5.0, "tags": 4.0, "category": 3.0, "use_cases": 1.5, "dependencies": 2.0, "frameworks": 1.0}
FIRST_SURFACE_POINTS = 14.0  # the surface the brief mentions first
SURFACE_PATTERN_POINTS = 10.0
MODIFIER_SURFACE_POINTS = 4.0  # "animated" next to a real surface: moving is not enough to answer the brief
EXTRA_SURFACE_POINTS = 3.0
PROCESS_BRIEF_FACTOR = 0.4  # a review/redesign brief: something to build that no brief word points at
SCOPED_GUIDE_FACTOR = 0.75  # a process guide for one subject (motion, 3D ...) that the brief does not mention
ACCESSIBILITY_GUIDE_BOOST = 1.3  # an accessibility-first brief: guides that check accessibility lead
REDESIGN_WORDS = frozenset(["redesign", "restyle", "restyling", "revamp", "polish", "polishing"])  # what redesign guides are for
DOMAIN_SURFACE_POINTS = 6.0  # a surface typical for the domain, not named in the brief
COVERAGE_SHARE = 0.3  # to represent a wanted surface a pattern needs this share of the best score
DOMAIN_COVERAGE_SHARE = 0.6  # ... and this much when the brief did not name the surface itself
DEFAULT_MAX_DEPENDENCIES = 1  # an unasked-for default needs at most this many packages, under a free licence
FREE_REUSE = ("original", "copy_with_attribution")
# Variety among the patterns shown: a second one of a category, or from the same library, counts less.
SAME_CATEGORY_FACTOR = 0.7
SAME_LIBRARY_FACTOR = 0.75
DISALLOWED_DEPENDENCY_FACTOR = 0.6  # a pattern that breaks a stated allowed_dependencies ranks behind those that do not
NO_DEPENDENCY_FACTOR = 0.15  # ... and with "none", it is listed only when nothing else comes close
PLATFORM_TAG = "web-platform"  # sources with this tag describe the browser itself: using them twice is not a monoculture
# Between comparably relevant patterns the cheaper one wins: the platform before a package, light before GPU heavy,
# free-to-copy before restricted. Small factors, so they only decide close calls.
DEPENDENCY_COUNT_FACTORS = (1.1, 1.0, 0.95, 0.9)  # for 0, 1, 2, 3 packages
MANY_DEPENDENCIES_FACTOR = 0.82
GPU_COST_FACTORS = {"medium": 0.93, "unknown": 0.93, "high": 0.85}
REUSE_COST_FACTORS = {"license_review_required": 0.92, "verify_first": 0.92, "reimplement_only": 0.9, "reference_only": 0.9}
# Effects that show up only when the brief asks for them: a title/tag word, or one of the listed surfaces by name.
OPT_IN_CATEGORIES = {"cursor": ("cursor",), "interactive-logo": ("logo",), "image-to-3d": ("3d",), "three-scene": ("3d",),
                     "background-shader": ("background",), "page-transition": ("transition",), "liquid-glass": ()}
DECORATIVE_CATEGORIES = ("cursor", "interactive-logo", "background-shader")  # effects: many look nothing like each other
# their subject is movement: even subtle ones go when the brief wants none
MOTION_CATEGORIES = ("animation", "scroll", "background-shader", "cursor", "interactive-logo", "page-transition")
WEBGL_SURFACES = ("3d", "background", "logo")  # a WebGL pattern needs one of these, or a specific word
# Only these kinds of pattern are offered just because they are typical for the brief's domain.
STRUCTURAL_CATEGORIES = ("button", "card-grid", "data-visualization", "design-system", "hero", "navigation", "product-showcase",
                         "responsive-layout", "typography", "workflow")
CATEGORY_SURFACES = {  # for patterns without `fit.surfaces`
    "button": ["button"], "cursor": ["cursor"], "data-visualization": ["chart", "dashboard"], "navigation": ["navigation"], "hero": ["hero"],
    "typography": ["typography"], "card-grid": ["cards"], "gradient": ["background"], "background-shader": ["background"],
    "product-showcase": ["product", "gallery"], "three-scene": ["3d"], "scroll": ["story"], "page-transition": ["transition"],
    "interactive-logo": ["logo"], "responsive-layout": ["layout"], "image-to-3d": ["3d"], "animation": ["motion"], "design-system": ["theming"],
    "workflow": ["review"],
}
DENSE_SURFACES = frozenset(["dashboard", "chart", "layout", "cards"])
AIRY_SURFACES = frozenset(["hero", "3d", "story", "background", "typography"])
NOISE_FLOOR = 0.2  # matches scoring below this share of the best match are dropped (one weak synonym hit)
REPEAT_FLOOR = 0.25  # ... and below this share when they add no brief word the better matches do not already have
STYLE_RELATED_BOOST = 1.2  # implementation pattern listed in the primary style's `related` (weaker evidence than the brief's own words)
SUPPORTING_RELATED_BOOST = 1.15
PREFERRED_FRAMEWORK_BOOST = 1.2
SCARCE_FRAMEWORK_BOOST = 1.15  # Vue or Svelte asked for: the few pieces made for it lead over agnostic ones


def source_state(entry: Mapping[str, Any], sources: Mapping[str, Mapping[str, Any]], layout: Layout) -> str:
    """downloaded | not downloaded | path not found in download | reference only (no download)."""
    if entry["present"]:
        return "downloaded"
    src = sources.get(catalog.split_source_path(entry["ref"])[0])
    if src is None:
        return "unknown source"
    if src.get("acquisition_method") == "reference_only" or src.get("type") in catalog.SOURCE_TYPES_WITHOUT_CLONE:
        return "reference only (no download)"
    return "path not found in download" if layout.source_path(src).is_dir() else "not downloaded"


def pattern_view(layout: Layout, p: Mapping[str, Any], sources: Mapping[str, Mapping[str, Any]], policy: DependencyPolicy) -> Dict[str, Any]:
    perf, acc = p.get("performance") or {}, p.get("accessibility") or {}
    deps = list(p.get("dependencies") or [])
    present = retrieval.decorate(layout, sources, dict(p))["files"]
    files = []
    for f in present[:3]:
        entry = {"ref": f["ref"], "path": f["path"], "present": f["present"]}
        entry["state"] = source_state(entry, sources, layout)
        files.append(entry)
    warnings = []  # type: List[str]
    if acc.get("motion", "none") != "none" and not acc.get("reduced_motion_alternative"):
        warnings.append("has motion but no documented reduced-motion alternative: add a prefers-reduced-motion path yourself")
    warnings += ["stricter terms for %s" % line for line in p["stricter_files"]]
    return {
        "id": p["id"], "title": p["title"], "category": p["category"], "score": p["score"], "match": p.get("match", "query"),
        "summary": truncate(p.get("summary", ""), 240), "source_ids": list(p.get("source_ids") or []), "source_licenses": list(p.get("sources") or []),
        "reuse": p["reuse"], "license_status": p["license_status"], "redistribution_status": p["redistribution_status"], "gpu_intensity": retrieval.gpu_of(p),
        "fallback_required": bool(perf.get("fallback_required")), "motion": acc.get("motion"),
        "reduced_motion_alternative": bool(acc.get("reduced_motion_alternative")), "dependencies": deps,
        "dependencies_outside_policy": policy.outside(deps), "frameworks": list(p.get("frameworks") or []),
        "implementation_status": p.get("implementation_status"), "knowledge_doc": p.get("knowledge_doc"),
        "knowledge_doc_path": p.get("knowledge_doc_path"), "recipe": p.get("recipe"), "recipe_path": p.get("recipe_path"),
        "source_paths": files, "source_paths_total": len(present), "stricter_files": p["stricter_files"], "warnings": warnings, "why": list(p.get("why") or []),
    }


def pattern_surfaces(p: Mapping[str, Any]) -> List[str]:
    return list((p.get("fit") or {}).get("surfaces") or CATEGORY_SURFACES.get(p["category"], []))


def _restraint(p: Mapping[str, Any], intent: Intent, surfaces: Sequence[str]) -> Tuple[float, List[str]]:
    """(factor, reasons) from the brief's constraints; factor 0 removes the pattern."""
    acc = p.get("accessibility") or {}
    motion, gpu = acc.get("motion", "none"), retrieval.gpu_of(p)
    asked = bool(set(surfaces) & set(intent.surfaces))
    if set(surfaces) & set(intent.negated_terms) or any(all(part & set(surfaces) for part in mix) for mix in intent.negated_mixes):
        return 0.0, []
    if "no-motion" in intent.constraints and (motion in ("moderate", "intense") or motion != "none" and p["category"] in MOTION_CATEGORIES):
        return 0.0, []
    if "low-power" in intent.constraints and gpu == "high":
        return 0.0, []
    if intent.motion == "low" and motion == "moderate":  # asked for in so many words, not merely implied by the audience
        return 0.0, []
    factor, why = 1.0, []  # type: float, List[str]
    if intent.restrained:
        if motion == "intense" or gpu == "high" or (not asked and p["category"] in OPT_IN_CATEGORIES):
            return 0.0, []
        if motion == "moderate":
            factor *= 0.85 if acc.get("reduced_motion_alternative") else 0.5
            why.append("restrained brief, moderate motion")
    if (intent.restrained or "low-power" in intent.constraints) and gpu == "medium":
        factor *= 0.6
        why.append("restrained brief, gpu medium")
    return factor, why


def _dial_factor(p: Mapping[str, Any], settings: Mapping[str, Any], surfaces: Sequence[str]) -> Tuple[float, List[str]]:
    """(factor, reasons) from the configured dials; factor 0 removes the pattern."""
    motion = (p.get("accessibility") or {}).get("motion", "none")
    dials = {name: d["value"] for name, d in settings["dials"].items() if d["applied"]}
    factor, why = 1.0, []  # type: float, List[str]

    def apply(change: float, name: str) -> None:
        why.append("%s %d x%.2f" % (name, dials[name], change))

    level = dials.get("motion_intensity")
    if level is not None:
        if (level <= 2 and motion in ("moderate", "intense")) or (level == 3 and motion == "intense"):
            return 0.0, []
        change = 0.6 if (level == 3 and motion == "moderate") or (level <= 5 and motion == "intense") else (1.25 if level >= 8 and motion in ("moderate", "intense") else 1.0)
        if change != 1.0:
            factor *= change
            apply(change, "motion_intensity")
    level = dials.get("design_variance")
    if level is not None and p["category"] in OPT_IN_CATEGORIES and (level <= 3 or level >= 8):
        change = 0.5 if level <= 3 else 1.25
        factor *= change
        apply(change, "design_variance")
    level = dials.get("visual_density")
    if level is not None and (level <= 3 or level >= 8):
        dense, airy = bool(set(surfaces) & DENSE_SURFACES), bool(set(surfaces) & AIRY_SURFACES)
        change = (1.25 if dense else 0.8 if airy else 1.0) if level >= 8 else (0.85 if dense else 1.1 if airy else 1.0)
        if change != 1.0:
            factor *= change
            apply(change, "visual_density")
    return factor, why


def _pattern_key(r: Mapping[str, Any], order: Mapping[str, int]) -> Tuple[Any, ...]:
    """Best first; ties go to the cheaper and calmer pattern, then to catalog order."""
    motion = (r.get("accessibility") or {}).get("motion", "none")
    return (-r["score"], retrieval.GPU_ORDER.get(retrieval.gpu_of(r), 2), MOTION_RANK.get(motion, 1), len(r.get("dependencies") or []), order.get(r["id"], 0))


def library_of(p: Mapping[str, Any], sources: Mapping[str, Mapping[str, Any]]) -> Optional[str]:
    """The third-party library a pattern comes from (None for original guidance and for the web platform itself)."""
    first = next(iter(p.get("source_ids") or []), None)
    if first is None or PLATFORM_TAG in ((sources.get(first) or {}).get("tags") or []):
        return None
    return first


def cost_factor(p: Mapping[str, Any]) -> Tuple[float, List[str]]:
    """(factor, reasons): the preference for fewer packages, lighter GPU load and fewer licence restrictions."""
    deps = len(p.get("dependencies") or [])
    count = DEPENDENCY_COUNT_FACTORS[deps] if deps < len(DEPENDENCY_COUNT_FACTORS) else MANY_DEPENDENCIES_FACTOR
    gpu = GPU_COST_FACTORS.get(retrieval.gpu_of(p), 1.0)
    reuse = REUSE_COST_FACTORS.get(p.get("reuse", ""), 1.0)
    why = []  # type: List[str]
    if count != 1.0:
        why.append("%d package(s) x%.2f" % (deps, count))
    if gpu != 1.0:
        why.append("gpu %s x%.2f" % (retrieval.gpu_of(p), gpu))
    if reuse != 1.0:
        why.append("licence terms x%.2f" % reuse)
    return count * gpu * reuse, why


def _variety(p: Mapping[str, Any], picked: Sequence[Mapping[str, Any]]) -> float:
    """How much less ``p`` counts next to the patterns already picked."""
    if p["words"] - set().union(*(q["words"] for q in picked)):
        return 1.0  # it covers a brief word the picked ones do not
    factor = SAME_CATEGORY_FACTOR if any(q["category"] == p["category"] for q in picked) else 1.0
    return min(factor, SAME_LIBRARY_FACTOR) if p["library"] and any(q["library"] == p["library"] for q in picked) else factor


def _drop_outdescribed_effects(pool: Sequence[Dict[str, Any]], surface_words: set) -> List[Dict[str, Any]]:
    """Leave out decorative effects that only share the surface's name when the brief describes what it wants there.

    "a logo that draws itself" describes a line drawing: a liquid-metal shader is also a logo effect, but not that one.
    """
    described = set()  # type: set
    for r in pool:
        if r["words"] - surface_words:
            described.update(s for s in pattern_surfaces(r) if s != "motion")
    return [r for r in pool if r["category"] not in DECORATIVE_CATEGORIES or r["words"] - surface_words or not set(pattern_surfaces(r)) & described]


def _drop_weak(pool: Sequence[Dict[str, Any]], asked: set) -> List[Dict[str, Any]]:
    """``pool`` (best first) without the weak matches; the best pattern for each surface the brief names always stays."""
    kept, covered, served = [], set(), set()  # type: List[Dict[str, Any]], set, set
    for r in pool:
        floor = NOISE_FLOOR if r["words"] - covered else REPEAT_FLOOR
        surfaces = set(pattern_surfaces(r))
        if r["score"] >= floor * pool[0]["score"] or surfaces & asked - served:
            kept.append(r)
            covered |= r["words"]
            served |= surfaces
    return kept


def _select(pool: List[Dict[str, Any]], wanted: Sequence[str], limit: int, unnamed: Sequence[str] = ()) -> List[Dict[str, Any]]:
    """Reorder ``pool`` (best first) so that its first ``limit`` entries cover the wanted surfaces and are not all of one kind or library.

    ``wanted`` surfaces were named by the brief; ``unnamed`` ones are only typical for its domain.
    """
    if not pool:
        return pool
    top = pool[0]["score"]
    picked = []  # type: List[Dict[str, Any]]

    def take(candidates: Sequence[Dict[str, Any]]) -> None:
        if candidates:
            # the first of equals wins, so the order of ``pool`` still decides ties
            picked.append(max(candidates, key=lambda p: p["score"] * _variety(p, picked)))

    for surface, share in [(x, COVERAGE_SHARE) for x in wanted] + [(x, DOMAIN_COVERAGE_SHARE) for x in unnamed]:
        if len(picked) >= limit:
            break
        if any(surface in pattern_surfaces(p) for p in picked):
            continue
        take([p for p in pool if p not in picked and surface in pattern_surfaces(p) and p["score"] >= share * top])
    while len(picked) < limit and len(picked) < len(pool):
        take([p for p in pool if p not in picked])
    position = {p["id"]: i for i, p in enumerate(pool)}
    return sorted(picked, key=lambda p: position[p["id"]]) + [p for p in pool if p not in picked]


def possible(layout: Layout, entries: Sequence[retrieval.Entry], sources: Mapping[str, Mapping[str, Any]], settings: Mapping[str, Any],
             max_gpu: Optional[str] = None) -> List[Dict[str, Any]]:
    """Every catalog entry within the limits of the request, unscored, with its licence facts and the paths of its notes.

    ``entries`` come from one ``pattern_entries`` call (parsing the catalog is the slow part) and keep the curated
    catalog order, which is the last tie-break.
    """
    return [dict(retrieval.decorate(layout, sources, e.payload, check_files=False), score=0.0)  # only the patterns shown need their files checked
            for e in entries if retrieval.within_gpu(e.payload, max_gpu) and (retrieval.motion_safe(e.payload) or not settings["reduced_motion_safe"])]


class Ranked(NamedTuple):
    patterns: List[Dict[str, Any]]  # best first: enough to fill the limit, plus candidates for the fallback
    held_back: List[str]  # ids that only the configured dials removed
    vague: bool  # the brief names nothing but "a landing page"
    generic_only: List[str]  # ids that matched nothing but "hero" in a brief that is mostly outside the vocabulary


class _Reason(NamedTuple):
    """Why a pattern may be shown."""

    words: List[str]  # words of the brief to score it with
    strong: List[str]  # those of them that are a reason by themselves
    named: List[str]  # surfaces the brief names
    typical: List[str]  # surfaces typical for the domain of the brief
    specific: List[str]  # strong words that describe this pattern in particular, not just the surface ("form") or a constraint
    guide: bool  # a process guide
    checks: bool  # the brief asks for accessibility and the pattern is about that


class _Evidence(object):
    """What a brief says that can be a reason to show a pattern."""

    def __init__(self, intent: Intent, entries: Sequence[retrieval.Entry], frameworks: Sequence[str]):
        framework_words = FRAMEWORK_WORDS | {t for name in intent.frameworks for t in tokenize(name)}
        self.intent = intent
        self.frameworks = frameworks  # what the page is built with, as far as anyone said
        self.entries = {e.key: e for e in entries}
        self.idf = retrieval.build_idf(list(self.entries.values()))
        self.constraints = intent.matched("constraints")
        self.tokens = [t for t in unique(intent.tokens)
                       if t not in PATTERN_GENERIC_TOKENS | UNMATCHED_TOKENS and t not in self.constraints and t not in framework_words]
        self.expansions = {t: [x for syn in retrieval.SYNONYMS.get(t, []) for x in tokenize(syn) if x not in self.tokens] for t in self.tokens}
        self.typical = intent.domain_surfaces()
        self.surface_words = {}  # type: Dict[str, List[str]]
        for surface in intent.surfaces:
            for phrase in intent.words.get(surface, []):
                for token in phrase.split():
                    self.surface_words.setdefault(token, []).append(surface)
        self.context = intent.matched("domains", "moods", "audiences")
        self.qualifiers = {word for word, described in zip(intent.stream, intent.stream[1:]) if described in self.context}  # "family dentist"
        self.ordered, self.modifiers = intent.surface_order()
        if "hero" in self.ordered and set(intent.words["hero"]) <= PAGE_TYPES and not EXPRESSIVE_MOODS & set(intent.moods):
            self.ordered.remove("hero")  # "a landing page for a bakery" needs what a bakery needs, not a moving headline
        if "dashboard" in self.ordered and "product" in self.ordered and set(intent.words["product"]) == {"product"}:
            self.ordered.remove("product")  # an admin panel lists products, it does not present them
        self.known, self.unknown = split_words(intent, framework_words)
        self.understood = len(self.unknown) <= max(MAX_UNKNOWN_WORDS, len(self.known))
        self.generic_only = []  # type: List[str]

    @property
    def vague(self) -> bool:
        """"A landing page" says nothing about which pieces to use."""
        surfaces = set(self.intent.surfaces)
        return bool(surfaces and surfaces <= GENERIC_SURFACES | {"motion"} and not self.intent.domains
                    and set(self.unknown) <= set(self.surface_words) | MOTION_WORDS)

    def _words_for(self, r: Mapping[str, Any], surfaces: Sequence[str], named: Sequence[str], guide: bool) -> Tuple[List[str], List[str]]:
        """(words of the brief to score the pattern with, those that are a reason to show it)."""
        words = list(self.tokens)
        if guide:  # "accessibility" is a constraint on what to build, but the very subject of a guide that checks it
            words += sorted(self.constraints & headline_words(r, self.intent.tokens))
        if retrieval.gpu_of(r) != "none":  # a visual treatment: "glass vases" asks for no liquid glass and no blur
            words = [w for w in words if w not in self.intent.ordinary or w in self.surface_words]
        title_words = headline_words(r, words)
        # a word that names a surface counts only for patterns serving that surface ("scroll" in a modal scroll-lock is not a story);
        # a word that only says the domain, mood or audience is not evidence for a piece of implementation
        strong = [t for t in words if t in title_words and t not in self.context and all(s in surfaces for s in self.surface_words.get(t, ()))]
        # "hero" the word is the hero surface again, not a second reason
        strong = [t for t in strong if not GENERIC_SURFACES & set(self.surface_words.get(t, ()))]
        # in a brief about more than one thing, one word of a title or compound tag is a collision ("family dentist" and a
        # button family, "reading" of "reading progress"): the pattern's subject is in its tags, category or library
        if len(strong) == 1 and len(self.known) + len(self.unknown) > 1 and strong[0] not in self.surface_words:
            if strong[0] not in tag_words(r, self.intent.tokens) | set(tokenize(r["category"])) | library_names(r):
                if not named or strong[0] in self.qualifiers:  # the collision must not lift it either
                    words = [w for w in words if w != strong[0]]
                strong = []
        return words, strong

    def reason(self, r: Mapping[str, Any]) -> Optional[_Reason]:
        """What in the brief speaks for the pattern; None when nothing does."""
        intent, category, surfaces = self.intent, r["category"], pattern_surfaces(r)
        named = [s for s in self.ordered if s in surfaces]
        typical = [s for s in self.typical if s in surfaces]
        guide = category == "workflow" and "review" in surfaces
        checks = "accessible" in intent.words and "accessibility" in r.get("tags", [])  # asked for, not just implied
        words, strong = self._words_for(r, surfaces, named, guide)
        specific = [t for t in strong if t not in self.surface_words and t not in self.constraints]
        if (r.get("fit") or {}).get("on_request") and not specific:
            return None  # a niche technique: only when the brief asks for it
        if retrieval.uses_webgl(r) and not (strong or set(named) & set(WEBGL_SURFACES)):
            return None  # a canvas is not implied by "product page" or "settings"
        if guide:  # process guides only when the brief is about process (or asks for accessibility)
            title_words = headline_words(r, words)
            if "review" not in intent.surfaces and len([t for t in self.tokens if t in title_words]) < 2 and not checks:
                return None
            if checks and not strong:
                typical = ["review"]
        elif category in OPT_IN_CATEGORIES:
            named = [s for s in named if s in OPT_IN_CATEGORIES[category]]
            # a single shared word is too weak for a decorative effect ("portal" is also a React technique)
            if not (named or len(strong) >= (2 if OPT_IN_CATEGORIES[category] else 1)):
                return None
            typical = []
        if not strong and named and set(named) <= GENERIC_SURFACES and not self.understood:
            named = []  # "hero" alone does not answer a brief that is mostly about something else
            self.generic_only.append(r["id"])
        if not (strong or named or guide and typical == ["review"] or self._is_plain_default(r)):
            typical = []
        return _Reason(words, strong, named, typical, specific, guide, checks) if strong or named or typical else None

    def _is_plain_default(self, r: Mapping[str, Any]) -> bool:
        """Fit to be offered unasked, only because the kind of site usually needs it: plain, light, structural, free, and
        usable with what the page is built with. When nobody said what that is, it must work on any page."""
        listed = r.get("frameworks") or []
        if not (fw.fit(listed, self.frameworks)[0] if self.frameworks else set(listed) <= fw.AGNOSTIC):
            return False
        return (r["category"] in STRUCTURAL_CATEGORIES and "review" not in pattern_surfaces(r) and retrieval.gpu_of(r) == "none"
                and (r.get("accessibility") or {}).get("motion", "none") in ("none", "subtle")
                and len(r.get("dependencies") or []) <= DEFAULT_MAX_DEPENDENCIES
                and (r.get("reuse") in FREE_REUSE or bool(r.get("recipe"))))  # the code of a recipe is our own, whatever its sources allow

    def score(self, r: Mapping[str, Any], reason: _Reason) -> Tuple[float, List[str]]:
        """(points, what they are for)."""
        intent, named, strong = self.intent, reason.named, reason.strong
        score = retrieval.score_entry(self.entries[r["id"]], reason.words, self.expansions, self.idf, PATTERN_LEXICAL_WEIGHTS, " ".join(reason.words)) if reason.words else 0.0
        why = []  # type: List[str]
        if not (strong or named):
            score *= 0.5
        if strong:
            why.append("words:%s" % ",".join(strong))
        if named:
            if named[0] in self.modifiers:
                score += MODIFIER_SURFACE_POINTS
            else:
                score += FIRST_SURFACE_POINTS if named[0] == self.ordered[0] else SURFACE_PATTERN_POINTS
            score += EXTRA_SURFACE_POINTS * (len(named) - 1)
            why.append("surface:%s" % ",".join(named))
        elif strong and r["category"] in OPT_IN_CATEGORIES:
            score += SURFACE_PATTERN_POINTS  # an effect asked for by its own word ranks like a piece asked for
        elif reason.typical:
            score += DOMAIN_SURFACE_POINTS
            why.append("typical surface:%s" % ",".join(reason.typical))
        if not reason.guide:
            if intent.process and not strong:
                score *= PROCESS_BRIEF_FACTOR
                why.append("review brief")
            return score, why
        subjects = set(pattern_surfaces(r)) - {"review"}
        other_subject = subjects and not subjects & set(intent.surfaces) and not reason.specific
        not_a_redesign = "redesign" in r.get("tags", []) and not REDESIGN_WORDS & set(intent.tokens)
        if other_subject or not_a_redesign:
            score *= SCOPED_GUIDE_FACTOR
            why.append("narrower subject")
        elif reason.checks:
            score *= ACCESSIBILITY_GUIDE_BOOST
            why.append("accessibility check")
        return score, why


def _is_the_refused_piece(r: Mapping[str, Any], phrase: Phrase) -> bool:
    """"No gradient backgrounds, gradient text is fine" leaves the gradients, but no background made of one."""
    if len(phrase) != 2 or phrase[0] not in EFFECT_WORDS or phrase[1] not in pattern_surfaces(r):
        return False
    return bool({phrase[0], *SAME_EFFECT.get(phrase[0], "").split()} & set(tokenize(" ".join([r["title"], r["summary"], *r.get("tags", [])]))))


def _usable(r: Mapping[str, Any], intent: Intent, settings: Mapping[str, Any]) -> bool:
    """Whether nothing the brief or the options say rules the pattern out."""
    if r["category"] in NON_IMPLEMENTATION_CATEGORIES or ruled_out_by(r, intent) or any(_is_the_refused_piece(r, phrase) for phrase in intent.negated_phrases):
        return False
    if (settings["no_webgl"] or intent.mentions_webgl) and retrieval.uses_webgl(r):
        return False
    if "no-js" in intent.constraints and (set(r.get("frameworks") or []) - fw.SCRIPT_FREE or r.get("dependencies")):
        return False
    return not settings["frameworks"] or fw.fit(r.get("frameworks") or [], settings["frameworks"])[0]


def _style_boosts(styles: Mapping[str, Any]) -> Dict[str, float]:
    """What the chosen styles list as related counts a little more, the primary's list first."""
    boost = {}  # type: Dict[str, float]
    for role, factor in (("primary", STYLE_RELATED_BOOST), ("supporting", SUPPORTING_RELATED_BOOST)):
        for rid in (styles.get(role) or {}).get("related_patterns", []):
            boost.setdefault(rid, factor)
    return boost


def _preference(r: Mapping[str, Any], settings: Mapping[str, Any], policy: DependencyPolicy, boost: Mapping[str, float]) -> Tuple[float, List[str]]:
    """(factor, reasons) from the packages allowed, the chosen styles and the framework."""
    wanted, preferred, frameworks = settings["frameworks"], settings["preferred_frameworks"], r.get("frameworks") or []
    factor, why = 1.0, []  # type: float, List[str]
    if policy.allowed != "minimal" and policy.outside(r.get("dependencies") or []):
        factor *= DISALLOWED_DEPENDENCY_FACTOR if policy.allowed != "none" else NO_DEPENDENCY_FACTOR
    if r["id"] in boost:
        factor *= boost[r["id"]]
        why.append("listed by the chosen style")
    if not wanted and preferred and fw.fit(frameworks, preferred)[1]:
        factor *= PREFERRED_FRAMEWORK_BOOST
        why.append("preferred framework")
    if wanted and not fw.REACT_FAMILY & set(wanted) and fw.fit(frameworks, wanted)[1]:
        factor *= SCARCE_FRAMEWORK_BOOST
        why.append("made for the framework")
    return factor, why


def rank_patterns(layout: Layout, entries: Sequence[retrieval.Entry], sources: Mapping[str, Mapping[str, Any]], intent: Intent,
                  settings: Mapping[str, Any], styles: Mapping[str, Any], limit: int) -> Ranked:
    """Implementation patterns for the brief.

    A pattern needs a reason: a surface the brief names, a word in its id/title/tags, or a surface typical for the brief's
    domain (``match: domain``). Decorative effects need one of the first two, and ``fit.on_request`` techniques need a word.
    Constraints and configured dials remove or demote; patterns listed in the chosen styles' ``related`` and
    ``preferred_frameworks`` get a small boost; fewer packages, lighter GPU load and freer licences decide close calls.
    Fewer than ``limit`` come back when no more have a reason.
    """
    evidence = _Evidence(intent, entries, settings["frameworks"] or settings["preferred_frameworks"])
    if evidence.vague:
        return Ranked([], [], True, [])
    policy = DependencyPolicy(settings["allowed_dependencies"], settings["project_dependencies"])
    boost = _style_boosts(styles)
    universe = [r for r in possible(layout, entries, sources, settings, settings["max_gpu"]) if _usable(r, intent, settings)]
    pool, held_back = [], []  # type: List[Dict[str, Any]], List[str]
    for r in universe:
        reason = evidence.reason(r)
        if reason is None:
            continue
        surfaces = pattern_surfaces(r)
        restraint, restraint_why = _restraint(r, intent, surfaces)
        dial, dial_why = _dial_factor(r, settings, surfaces)
        if restraint * dial <= 0:
            if restraint > 0:
                held_back.append(r["id"])
            continue
        score, why = evidence.score(r, reason)
        preference, preference_why = _preference(r, settings, policy, boost)
        cost, cost_why = cost_factor(r)
        headline = headline_words(r, evidence.tokens)
        pool.append(dict(r, match="query" if reason.strong or reason.named else "domain", score=round(score * restraint * dial * preference * cost, 3),
                         why=why + preference_why + restraint_why + dial_why + cost_why, words={t for t in evidence.tokens if t in headline},
                         library=library_of(r, sources)))
    order = {r["id"]: i for i, r in enumerate(universe)}
    pool = _drop_outdescribed_effects(pool, set(evidence.surface_words))
    pool.sort(key=lambda r: _pattern_key(r, order))
    pool = _drop_weak(pool, set(intent.surfaces) - set(evidence.modifiers))
    pool = _select(pool, [s for s in evidence.ordered if s not in evidence.modifiers], limit, evidence.typical)
    return Ranked(pool, held_back, False, evidence.generic_only)
