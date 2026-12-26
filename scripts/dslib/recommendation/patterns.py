"""Implementation patterns ranked for a brief, and the facts shown about each one."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from .. import catalog, frameworks as fw, retrieval
from ..brief import Intent
from ..brief_refusals import FRAMEWORK_WORDS, MOTION_WORDS
from ..paths import Layout
from ..textutil import tokenize, truncate, unique
from .settings import DependencyPolicy
from .words import PATTERN_GENERIC_TOKENS, STYLE_CATEGORY, headline_words, library_names, ruled_out_by, split_words, tag_words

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
MOTION_CATEGORIES = ("animation", "scroll")  # their subject is movement: even subtle ones go when the brief wants none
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


def rank_patterns(layout: Layout, catalog_entries: Sequence[retrieval.Entry], sources: Mapping[str, Mapping[str, Any]], intent: Intent,
                  settings: Mapping[str, Any], styles: Mapping[str, Any], limit: int, held_back: Optional[List[str]] = None,
                  held_generic: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Implementation patterns for the brief, best first (enough to fill ``limit``, plus candidates for the fallback).

    A pattern needs a reason: a surface the brief names, a word in its id/title/tags, or a surface typical for the brief's
    domain (``match: domain``). Decorative effects need one of the first two, and ``fit.on_request`` techniques need a word.
    Constraints and configured dials remove or demote; patterns listed in the chosen styles' ``related`` and
    ``preferred_frameworks`` get a small boost; fewer packages, lighter GPU load and freer licences decide close calls.
    Fewer than ``limit`` come back when no more have a reason. ``held_back`` (when given) receives the ids that only the
    configured dials removed; ``held_generic`` the ids that matched nothing but a generic surface in a brief that is mostly
    outside the vocabulary.
    """
    wanted, preferred = settings["frameworks"], settings["preferred_frameworks"]
    policy = DependencyPolicy(settings["allowed_dependencies"], settings["project_dependencies"])
    primary, supporting = styles.get("primary"), styles.get("supporting")
    related = [(rid, STYLE_RELATED_BOOST) for rid in (primary or {}).get("related_patterns", [])]
    related += [(rid, SUPPORTING_RELATED_BOOST) for rid in (supporting or {}).get("related_patterns", [])]
    boost = {}  # type: Dict[str, float]
    for rid, factor in related:
        boost.setdefault(rid, factor)

    def usable(r: Mapping[str, Any]) -> bool:
        if r["category"] in NON_IMPLEMENTATION_CATEGORIES or ruled_out_by(r, intent):
            return False
        if settings["no_webgl"] and retrieval.uses_webgl(r):
            return False
        if "no-js" in intent.constraints and (set(r.get("frameworks") or []) - fw.SCRIPT_FREE or r.get("dependencies")):
            return False
        return not wanted or fw.fit(r.get("frameworks") or [], wanted)[0]

    universe = [r for r in possible(layout, catalog_entries, sources, settings, settings["max_gpu"]) if usable(r)]
    order = {r["id"]: i for i, r in enumerate(universe)}
    entries = {e.key: e for e in catalog_entries}
    idf = retrieval.build_idf(list(entries.values()))
    framework_words = FRAMEWORK_WORDS | {t for name in intent.frameworks for t in tokenize(name)}
    tokens = [t for t in unique(intent.tokens)
              if t not in PATTERN_GENERIC_TOKENS | UNMATCHED_TOKENS and t not in intent.matched("constraints") and t not in framework_words]
    expansions = {t: [x for syn in retrieval.SYNONYMS.get(t, []) for x in tokenize(syn) if x not in tokens] for t in tokens}
    domain_surfaces = intent.domain_surfaces()
    surface_words = {}  # type: Dict[str, List[str]]
    for surface in intent.surfaces:
        for phrase in intent.words.get(surface, []):
            for token in phrase.split():
                surface_words.setdefault(token, []).append(surface)
    context_words = intent.matched("domains", "moods", "audiences")
    qualifiers = {word for word, described in zip(intent.stream, intent.stream[1:]) if described in context_words}  # "family dentist"
    ordered, modifiers = intent.surface_order()
    if "hero" in ordered and set(intent.words["hero"]) <= PAGE_TYPES and not EXPRESSIVE_MOODS & set(intent.moods):
        ordered.remove("hero")  # "a landing page for a bakery" needs what a bakery needs, not a moving headline
    known_words, unknown_words = split_words(intent, framework_words)
    understood = len(unknown_words) <= max(MAX_UNKNOWN_WORDS, len(known_words))
    # "a landing page" says nothing about which pieces to use
    if intent.surfaces and set(intent.surfaces) <= GENERIC_SURFACES | {"motion"} and not intent.domains and set(unknown_words) <= set(surface_words) | MOTION_WORDS:
        if held_generic is not None:
            held_generic.append("")
        return []

    def evaluate(r: Mapping[str, Any]) -> Tuple[float, str, List[str]]:
        """(score, match, reasons); score 0 means the brief gives no reason to show the pattern."""
        entry = entries[r["id"]]
        surfaces = pattern_surfaces(r)
        named = [s for s in ordered if s in surfaces]
        typical = [s for s in domain_surfaces if s in surfaces]
        guide = r["category"] == "workflow" and "review" in surfaces
        words = list(tokens)
        if guide:  # "accessibility" is a constraint on what to build, but the very subject of a guide that checks it
            words += sorted(intent.matched("constraints") & headline_words(r, intent.tokens))
        if retrieval.gpu_of(r) != "none":  # a visual treatment: "glass vases" asks for no liquid glass and no blur
            words = [w for w in words if w not in intent.ordinary or w in surface_words]
        title_words = headline_words(r, words)
        # a word that names a surface counts only for patterns serving that surface ("scroll" in a modal scroll-lock is not a story);
        # a word that only says the domain, mood or audience is not evidence for a piece of implementation
        strong = [t for t in words if t in title_words and t not in context_words and all(s in surfaces for s in surface_words.get(t, ()))]
        accessibility_check = "accessible" in intent.words and "accessibility" in r.get("tags", [])  # asked for, not just implied
        # "hero" the word is the hero surface again, not a second reason
        strong = [t for t in strong if not GENERIC_SURFACES & set(surface_words.get(t, ()))]
        # in a brief about more than one thing, one word of a title or compound tag is a collision ("family dentist" and a
        # button family, "reading" of "reading progress"): the pattern's subject is in its tags, category or library
        if len(strong) == 1 and len(known_words) + len(unknown_words) > 1 and strong[0] not in surface_words:
            subject = tag_words(r, intent.tokens) | set(tokenize(r["category"])) | library_names(r)
            if strong[0] not in subject:
                if not named or strong[0] in qualifiers:  # the collision must not lift it either
                    words = [w for w in words if w != strong[0]]
                strong = []
        # words that describe this pattern in particular, not just the surface ("form", "3d") or a constraint ("accessibility")
        specific = [t for t in strong if t not in surface_words and t not in intent.matched("constraints")]
        if (r.get("fit") or {}).get("on_request") and not specific:
            return 0.0, "", []  # a niche technique: only when the brief asks for it
        if retrieval.uses_webgl(r) and not (strong or set(named) & set(WEBGL_SURFACES)):
            return 0.0, "", []  # a canvas is not implied by "product page" or "settings"
        if guide:  # process guides only when the brief is about process (or asks for accessibility)
            if "review" not in intent.surfaces and len([t for t in tokens if t in title_words]) < 2 and not accessibility_check:
                return 0.0, "", []
            if accessibility_check and not strong:
                typical = ["review"]
        elif r["category"] in OPT_IN_CATEGORIES:
            named = [s for s in named if s in OPT_IN_CATEGORIES[r["category"]]]
            # a single shared word is too weak for a decorative effect ("portal" is also a React technique)
            if not (named or len(strong) >= (2 if OPT_IN_CATEGORIES[r["category"]] else 1)):
                return 0.0, "", []
            typical = []
        plain = retrieval.gpu_of(r) == "none" and (r.get("accessibility") or {}).get("motion", "none") in ("none", "subtle")
        asked_for_checks = guide and typical == ["review"]
        light = len(r.get("dependencies") or []) <= DEFAULT_MAX_DEPENDENCIES and r.get("reuse") in FREE_REUSE
        if not strong and named and set(named) <= GENERIC_SURFACES and not understood:
            named = []  # "hero" alone does not answer a brief that is mostly about something else
            if held_generic is not None:
                held_generic.append(r["id"])
        if not (strong or named or asked_for_checks) and not (plain and light and r["category"] in STRUCTURAL_CATEGORIES and r["category"] != "workflow"):
            typical = []  # unasked-for defaults are the plain, structural patterns only
        if not (strong or named or typical):
            return 0.0, "", []
        lexical = retrieval.score_entry(entry, words, expansions, idf, PATTERN_LEXICAL_WEIGHTS, " ".join(words)) if words else 0.0
        why = []  # type: List[str]
        score = lexical if strong or named else 0.5 * lexical
        if strong:
            why.append("words:%s" % ",".join(strong))
        if named:
            if named[0] in modifiers:
                score += MODIFIER_SURFACE_POINTS
            else:
                score += FIRST_SURFACE_POINTS if named[0] == ordered[0] else SURFACE_PATTERN_POINTS
            score += EXTRA_SURFACE_POINTS * (len(named) - 1)
            why.append("surface:%s" % ",".join(named))
        elif strong and r["category"] in OPT_IN_CATEGORIES:
            score += SURFACE_PATTERN_POINTS  # an effect asked for by its own word ranks like a piece asked for
        elif typical:
            score += DOMAIN_SURFACE_POINTS
            why.append("typical surface:%s" % ",".join(typical))
        if intent.process and not guide and not strong:
            score *= PROCESS_BRIEF_FACTOR
            why.append("review brief")
        subjects = set(surfaces) - {"review"}
        other_subject = subjects and not subjects & set(intent.surfaces) and not specific
        not_a_redesign = "redesign" in r.get("tags", []) and not REDESIGN_WORDS & set(intent.tokens)
        if guide and (other_subject or not_a_redesign):
            score *= SCOPED_GUIDE_FACTOR
            why.append("narrower subject")
        elif guide and accessibility_check:
            score *= ACCESSIBILITY_GUIDE_BOOST
            why.append("accessibility check")
        return score, "query" if strong or named else "domain", why

    def adjust(r: Mapping[str, Any]) -> Tuple[float, List[str]]:
        surfaces = pattern_surfaces(r)
        factor, why = _restraint(r, intent, surfaces)
        dial, dial_why = _dial_factor(r, settings, surfaces)
        return factor * dial, why + dial_why

    pool = []  # type: List[Dict[str, Any]]
    for r in universe:
        score, match, why = evaluate(r)
        if score <= 0:
            continue
        factor, adjustments = adjust(r)
        if factor <= 0:
            if held_back is not None and _restraint(r, intent, pattern_surfaces(r))[0] > 0:
                held_back.append(r["id"])
            continue
        if policy.allowed != "minimal" and policy.outside(r.get("dependencies") or []):
            factor *= DISALLOWED_DEPENDENCY_FACTOR if policy.allowed != "none" else NO_DEPENDENCY_FACTOR
        if r["id"] in boost:
            factor *= boost[r["id"]]
            why.append("listed by the chosen style")
        if not wanted and preferred and fw.fit(r.get("frameworks") or [], preferred)[1]:
            factor *= PREFERRED_FRAMEWORK_BOOST
            why.append("preferred framework")
        if wanted and not fw.REACT_FAMILY & set(wanted) and fw.fit(r.get("frameworks") or [], wanted)[1]:
            factor *= SCARCE_FRAMEWORK_BOOST
            why.append("made for the framework")
        cost, cost_why = cost_factor(r)
        words = {t for t in tokens if t in headline_words(r, tokens)}
        pool.append(dict(r, match=match, score=round(score * factor * cost, 3), why=why + adjustments + cost_why, words=words,
                         library=library_of(r, sources)))
    pool = _drop_outdescribed_effects(pool, set(surface_words))
    pool.sort(key=lambda r: _pattern_key(r, order))
    pool = _drop_weak(pool, set(intent.surfaces) - set(modifiers))
    pool = _select(pool, [s for s in ordered if s not in modifiers], limit, domain_surfaces)
    return pool
