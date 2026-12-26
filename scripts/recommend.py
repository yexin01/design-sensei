#!/usr/bin/env python3
"""Turn a short design brief into one actionable recommendation (offline, deterministic).

`recommend` reads the brief as intent (``dslib/brief.py``), ranks the design styles by their ``fit`` metadata and the
words they share with the brief, ranks implementation patterns by the surfaces the brief needs, applies the options, the
brief's own constraints and the project configuration, and returns: what it understood, a PRIMARY style (at most one
SUPPORTING) or an honest "no confident match", up to N patterns with licence, GPU, dependency and reduced-motion facts, a
LICENSE GATE line, a FALLBACK when the top pattern is heavy or needs disallowed packages, and the files to read next.

How ranking works (``--explain`` prints the signals for each result)
  * Constraints: an option wins over the brief, the brief over the configuration and package.json. "no X", "without X",
    "X is not allowed" rule X out; "less motion" lowers motion; naming a defect to avoid rules nothing out.
  * A style needs positive evidence: it is named, its ``fit`` domains, moods or audiences match, or a brief word is in
    its title or tags. An everyday word ("flat", "glass") names a style only next to "style", "look" and the like.
    ``fit.avoid_for`` removes a style unless the brief asks for it by name: then it stays, with a warning. What the brief
    rules out stays out, named or not. 3D-first styles need a 3D or immersive brief.
  * A pattern needs a surface the brief names, a word of its own in the brief, or a surface typical for the domain.
    "A landing page" alone gets a question instead. A review or redesign brief leads with the process guides.
    Platform beats package, light beats GPU heavy, free-to-copy beats restricted terms, and variety beats repetition.
  * Calm, accessibility, healthcare, government, children, older-adult and low-motion briefs leave out intense motion,
    high GPU load and cursor effects.
  * Project dials count only when a configuration file gives a value other than the shipped default. A style loses a
    point per step the setting moves away from its range, measured from the default, and never more than a domain or
    mood match is worth. Patterns are demoted or dropped.
  * Email, print, Flutter and native apps are out of scope: no web patterns are listed for them.

Examples
  design-sensei recommend "liquid glass hero for a fintech"
  design-sensei recommend "law firm website, trustworthy and conservative" --explain
  design-sensei recommend "dark developer tool landing" --no-webgl --allowed-deps gsap,lenis --json

Defaults come from .design-sensei.yaml (see `design-sensei config show`): the three dials,
preferred_frameworks (soft preference), webgl_enabled and performance_budget.max_webgl_canvases
(no WebGL), reduced_motion static_first (only patterns with a reduced-motion alternative) and
allowed_dependencies.
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
from pathlib import Path
from typing import AbstractSet, Any, Dict, List, Mapping, Optional, Sequence, Tuple

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import search_patterns
from dslib import EXIT_OK, EXIT_USAGE
from dslib import catalog, compact, config as ds_config, frameworks as fw, knowledge
from dslib.cli import add_global_options, csv_list, fail, print_json, printable, run_with_layout
from dslib.brief import Intent, extract_intent
from dslib.brief_refusals import FRAMEWORK_WORDS, MOTION_WORDS
from dslib.paths import Layout
from dslib.textutil import STOPWORDS, has_non_ascii_word, normalize_framework, tokenize, truncate, unique

STYLE_CATEGORY = "design-style"
# Design styles are chosen separately; `workflow` patterns (checklists, reference sites, tooling) may be shown when
# they match but are never offered as a fallback implementation.
NON_IMPLEMENTATION_CATEGORIES = (STYLE_CATEGORY,)
NON_FALLBACK_CATEGORIES = ("workflow",)

GPU_ORDER = search_patterns.GPU_ORDER
uses_webgl = search_patterns.uses_webgl
GPU_HEAVY = ("medium", "high", "unknown")  # unknown counts as medium, as in `search --max-gpu`
GPU_NAMES = ("none", "low", "medium", "high")

# Strictest last. "original" is project-authored guidance; the rest follow catalog.REDISTRIBUTION_ORDER.
REUSE_ORDER = ["original"] + [catalog.REUSE_GUIDANCE[r][0] for r in catalog.REDISTRIBUTION_ORDER]
REUSE_ALLOWED = {
    "original": "Project-authored guidance: free to use.",
    "copy_with_attribution": "Copy or adapt freely, keeping the upstream copyright and licence notice.",
    "license_review_required": "Custom terms: use as a dependency per the upstream terms; never bundle or republish its code.",
    "verify_first": "Rights not verified: treat as reference only until the licence is checked.",
    "reimplement_only": "No licence granted: study the idea, write your own implementation, copy no code or assets.",
    "reference_only": "Link and describe only: copy nothing.",
}

# Brief words that carry no design meaning (grammatical words are in textutil.STOPWORDS).
BRIEF_FILLER = frozenset("i want need like make build create design designing page site website app new using use one two three four five up down out off no not never without".split())
# Words too common in this catalog to be evidence that a style or pattern is about the brief.
GENERIC_TOKENS = frozenset("design style look feel brand studio site website page app company business service online new modern product landing portal screen flow letter tool club".split()) | BRIEF_FILLER
# The same for implementation patterns only: how a brief is phrased, not what has to be built.
PATTERN_GENERIC_TOKENS = GENERIC_TOKENS | frozenset(
    "animated animation motion effect interactive before after once keep existing make less more one get look looks ship shared between rotate show people plain".split())
UNMATCHED_TOKENS = frozenset(["mobile"])  # where it runs, not which piece to build: matches nothing, yet counts as an unknown word

# Surfaces that nearly every page has: on their own they say little about which pattern to use.
GENERIC_SURFACES = frozenset(["hero"])
EXPRESSIVE_MOODS = frozenset(["artistic", "bold", "edgy", "futuristic", "immersive", "playful"])  # a page with something to show at the top
PAGE_TYPES = frozenset(["landing", "landing page", "homepage", "home page"])  # a kind of page: it has a hero, but nobody asked about the hero
MAX_BRIEF_CHARS = 10000  # a longer brief is a pasted document: reading all of it takes seconds and changes little
MAX_UNKNOWN_WORDS = 3  # beyond this, and outnumbering the understood words, a brief is mostly about something unknown
# A style's ``fit.context_names`` are everyday words: they name the style only next to one of the context words, or
# shortly before a piece of interface they would dress ("glass card", "glass video player controls"). Otherwise they are
# no evidence at all ("a flat in London", "glass vases").
STYLE_CONTEXT_WORDS = frozenset("style styled design look aesthetic theme ui vibe feel inspired".split())
STYLED_PIECES = frozenset("button card control modal navbar overlay panel player ui widget".split())

# Style scoring. Points for one brief term found in a style's `fit` list; later list positions count a little less.
DOMAIN_POINTS = 7.0
MOOD_POINTS = 5.0
AUDIENCE_POINTS = 5.0
SURFACE_POINTS = 3.0  # surfaces rank styles but never make one a confident match on their own
GENERIC_HERO_POINTS = 1.0  # nearly every "landing page" has a hero: it says little about art direction
POSITION_FACTORS = (1.0, 0.9, 0.8, 0.65)
ASIDE_DOMAIN_FACTORS = (1.0, 0.4, 0.25)  # by order of mention, for domains that are not what the thing is
NAME_BONUS = 20.0  # the brief names the style ("brutalist", "art deco", "bento")
TAG_POINTS = 5.0  # a brief word in the style's id, title or tags (less when many styles share it)
USE_CASE_POINTS = 2.0
EXPLAINED_FACTOR = 0.3  # a word already counted as domain/mood/audience/surface counts less as a tag
CONFIDENCE_FLOOR = 4.0  # below this evidence there is no primary style, only "closest" suggestions
DIAL_STEP_PENALTY = 1.0  # per dial step outside a style's range
DIAL_PENALTY_CAP = 3.0  # less than any domain or mood match: dials reorder comparable styles, they do not replace the brief
# A brief that states no mood or audience gets the familiar option: each step of variance above 5 costs this much.
EXPRESSIVE_STEP_PENALTY = 0.75
MOTION_RANGES = {"none": (1, 2), "subtle": (1, 4), "moderate": (3, 7), "intense": (7, 10)}  # when a style states no range
MOTION_RANK = {"none": 0, "subtle": 1, "moderate": 2, "intense": 3}
DIALS = (("design_variance", "variance"), ("motion_intensity", "motion"), ("visual_density", "density"))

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
MOOD_MISS_PENALTY = 3.0  # the brief states a mood and the style lists none of them: a domain match alone should not carry it
# Effects that show up only when the brief asks for them: a title/tag word, or one of the listed surfaces by name.
OPT_IN_CATEGORIES = {"cursor": ("cursor",), "interactive-logo": ("logo",), "image-to-3d": ("3d",), "three-scene": ("3d",),
                     "background-shader": ("background",), "page-transition": ("transition",), "liquid-glass": ()}
SCHEME_WORDS = frozenset(["dark", "light"])
# Other words by which the catalog knows a refused effect: "no blur" also means no frosted glass.
SAME_EFFECT = {"blur": "frosted glass", "gradient": "aurora", "glow": "bloom neon", "carousel": "slider", "slider": "carousel", "popup": "dialog modal popover",
               "modal": "dialog", "confetti": "particle"}
LIBRARY_SUFFIXES = frozenset(["ui", "js", "css", "web"])
EVERYDAY_LIBRARY_NAMES = frozenset(["animate", "base", "canvas", "fancy", "hallmark", "impeccable", "motion", "spark"])
DECORATIVE_CATEGORIES = ("cursor", "interactive-logo", "background-shader")  # effects: many look nothing like each other
MOTION_CATEGORIES = ("animation", "scroll")  # their subject is movement: even subtle ones go when the brief wants none
WEBGL_SURFACES = ("3d", "background", "logo")  # a WebGL pattern needs one of these, or a specific word
# Only these kinds of pattern are offered just because they are typical for the brief's domain.
STRUCTURAL_CATEGORIES = ("button", "card-grid", "data-visualization", "design-system", "hero", "navigation", "product-showcase",
                         "responsive-layout", "typography", "workflow")
EVIDENCE_SURFACES = ("3d", "story", "docs")  # surfaces that describe the art direction itself, so they justify a style
CATEGORY_SURFACES = {  # for patterns without `fit.surfaces`
    "button": ["button"], "cursor": ["cursor"], "data-visualization": ["chart", "dashboard"], "navigation": ["navigation"], "hero": ["hero"],
    "typography": ["typography"], "card-grid": ["cards"], "gradient": ["background"], "background-shader": ["background"],
    "product-showcase": ["product", "gallery"], "three-scene": ["3d"], "scroll": ["story"], "page-transition": ["transition"],
    "interactive-logo": ["logo"], "responsive-layout": ["layout"], "image-to-3d": ["3d"], "animation": ["motion"], "design-system": ["theming"],
    "workflow": ["review"],
}
DENSE_SURFACES = frozenset(["dashboard", "chart", "layout", "cards"])
AIRY_SURFACES = frozenset(["hero", "3d", "story", "background", "typography"])
ECHO_LIMIT = 80
NO_MATCH_HINT = 'add the audience and mood (for example "calm, trustworthy, for patients")'
RESTRAINT_NOTE = "calm/accessibility brief: intense motion, high-GPU and cursor effects are left out"
GENERIC_NOTE = ("most of this brief is outside the catalog vocabulary, so patterns that fit only a generic word such as \"hero\" are left out; "
                "name what to build, or use `design-sensei search`")
GENERIC_ONLY_NOTE = ("no patterns: \"landing page\" or \"hero\" alone could be anything. Add one detail: what it is for (\"for a dentist\") "
                     "or a part it needs (form, gallery, pricing, navigation)")
OUT_OF_SCOPE_NOTE = "out of scope: the brief asks for %s; the patterns here are parts of web pages, so none are listed"
UNCLEAR_NOTE = ("the brief mentions %(names)s without clearly asking for it, so it counts neither way: ask for it in plain words, "
                "or pass --avoid \"%(names)s\"")
UNREAD_REFUSAL_NOTE = "also refused, but nothing in the catalog is sorted by it, so check it yourself: %s"

DEPENDENCY_KEYWORDS = ("none", "existing", "minimal", "any")
PACKAGE_FRAMEWORKS = {"react": "react", "next": "react", "vue": "vue", "nuxt": "vue", "svelte": "svelte", "@sveltejs/kit": "svelte"}
MINIMAL_NEW_DEPENDENCIES = 1  # `minimal` tolerates one package the project does not already have

SUPPORT_LINE_RE = re.compile(r"^\s*[-*]\s*Supporting influences that work:\s*(.+)$", re.MULTILINE)
AVOID_SPLIT_RE = re.compile(r"\b(?:[Aa]void|[Dd]o not mix|[Dd]on't mix)\b")
RELEVANCE_FLOOR = 0.2  # a fallback alternative must score at least this share of the top pattern
NOISE_FLOOR = 0.2  # matches scoring below this share of the best match are dropped (one weak synonym hit)
REPEAT_FLOOR = 0.25  # ... and below this share when they add no brief word the better matches do not already have
STYLE_RELATED_BOOST = 1.2  # implementation pattern listed in the primary style's `related` (weaker evidence than the brief's own words)
SUPPORTING_RELATED_BOOST = 1.15
PREFERRED_FRAMEWORK_BOOST = 1.2
SCARCE_FRAMEWORK_BOOST = 1.15  # Vue or Svelte asked for: the few pieces made for it lead over agnostic ones
CSS_ONLY_ACTION = ("no catalog alternative with gpu none/low and allowed dependencies matched, so build a CSS-only version "
                   "(custom properties, transitions, transforms, gradients, SVG) from the project's own components, adding no packages")
FALLBACK_BOILERPLATE = "ship the heavy version only as progressive enhancement with a static fallback and a prefers-reduced-motion path"


# ---------------------------------------------------------------------------
# options and configuration
# ---------------------------------------------------------------------------

class Options(object):
    """Resolved request options. ``None`` means "not given on the command line"."""

    def __init__(self, frameworks: Optional[Sequence[str]] = None, max_gpu: Optional[str] = None, reduced_motion_safe: Optional[bool] = None,
                 no_webgl: Optional[bool] = None, allowed_deps: Optional[Sequence[str]] = None, limit: int = 3, project: Optional[Path] = None,
                 avoid: Sequence[str] = ()):
        self.frameworks = [normalize_framework(f) for f in (frameworks or [])]
        self.max_gpu = max_gpu
        self.reduced_motion_safe = reduced_motion_safe
        self.no_webgl = no_webgl
        self.allowed_deps = list(allowed_deps) if allowed_deps else None
        self.limit = limit
        self.project = project
        self.avoid = list(avoid)


def read_project_dependencies(project: Path) -> List[str]:
    """Package names from the project's package.json (empty when absent or unreadable)."""
    try:
        if not (project / "package.json").is_file():  # reading a named pipe would wait forever
            return []
        data = json.loads((project / "package.json").read_text(encoding="utf-8-sig"))  # editors may write a BOM
    except (OSError, ValueError, RecursionError):
        return []
    names = []  # type: List[str]
    if isinstance(data, dict):
        for key in ("dependencies", "devDependencies", "peerDependencies"):
            block = data.get(key)
            if isinstance(block, dict):
                names.extend(str(n).lower() for n in block)
    return sorted(set(names))


class DependencyPolicy(object):
    """allowed_dependencies: none | existing | minimal | any | explicit list."""

    def __init__(self, allowed: Any, project_dependencies: Sequence[str]):
        if isinstance(allowed, (list, tuple)):
            items = [str(a).strip() for a in allowed if str(a).strip()]
            if len(items) == 1 and items[0] in DEPENDENCY_KEYWORDS:
                allowed = items[0]
            else:
                allowed = items
        elif allowed not in DEPENDENCY_KEYWORDS:
            allowed = "minimal"
        self.allowed = allowed
        self.installed = set(project_dependencies)

    def outside(self, dependencies: Sequence[str]) -> List[str]:
        """Dependencies that break the policy (empty list = compliant)."""
        deps = list(dependencies)
        if self.allowed == "any":
            return []
        if self.allowed == "none":
            return deps
        if isinstance(self.allowed, list):
            allowed = set(a.lower() for a in self.allowed) | self.installed
            return [d for d in deps if d.lower() not in allowed]
        new = [d for d in deps if d.lower() not in self.installed]
        if self.allowed == "existing":
            return new
        return new if len(new) > MINIMAL_NEW_DEPENDENCIES else []  # minimal

    def doubts(self) -> List[str]:
        """A keyword typed wrong ("nonee") or next to packages ("none,gsap") reads as a package name: say so."""
        items = [str(a) for a in self.allowed] if isinstance(self.allowed, list) else []
        close = [(a, difflib.get_close_matches(a.lower(), DEPENDENCY_KEYWORDS, 1, 0.8)) for a in items if a not in DEPENDENCY_KEYWORDS]
        return (["\"%s\" is read as a package name; did you mean \"%s\"?" % (a, found[0]) for a, found in close if found]
                + ["\"%s\" says something only on its own; next to package names it is read as one more of them" % a for a in items if a in DEPENDENCY_KEYWORDS])

    def describe(self) -> str:
        if isinstance(self.allowed, list):
            return "only %s (plus installed packages)" % (", ".join(self.allowed) or "nothing")
        return {"none": "none (no packages)", "existing": "existing (packages already in package.json)",
                "minimal": "minimal (at most %d new package)" % MINIMAL_NEW_DEPENDENCIES, "any": "any"}[self.allowed]


def options_win(intent: Intent, opts: Options) -> List[str]:
    """Forget what the brief says against an option: "no react" with --framework react, "light on the GPU" with --max-gpu.
    Returns what the reader should be told about it."""
    notes = ["the brief asks for no JavaScript, but --framework %s is set; the option wins" % ",".join(opts.frameworks)
             ] if "no-js" in intent.constraints and set(opts.frameworks) - fw.SCRIPT_FREE else []
    overruled = {"no-js"} if notes else set()
    overruled |= {"low-power"} if opts.max_gpu else set()
    intent.constraints = [c for c in intent.constraints if c not in overruled]
    asked = {t for name in opts.frameworks + (opts.allowed_deps or []) if name not in DEPENDENCY_KEYWORDS for t in tokenize(name)}
    intent.negated = [word for word in intent.negated if word not in asked]
    intent.negated_phrases = [p for p in intent.negated_phrases if not asked & set(p)]
    intent.ruled_out = [name for name in intent.ruled_out if not asked & set(name.split())]
    intent.unread_refusals = [p for p in intent.unread_refusals if not asked & set(p)]
    return notes


def resolve_settings(layout: Layout, opts: Options, intent: Intent) -> Dict[str, Any]:
    """One set of constraints from options, brief and configuration. An option wins over the brief, the brief over the
    configuration and package.json. ``origins`` says where each one came from."""
    notes = []  # type: List[str]
    values = {}  # type: Dict[str, Any]
    origins = {}  # type: Dict[str, str]
    try:
        values, origins, problems = ds_config.effective_config(layout, opts.project)
        for p in problems:
            notes.append("config problem (ignored, using defaults for the affected layer): %s" % p)
    except catalog.CatalogError as exc:
        notes.append("configuration unavailable (%s); using built-in defaults" % exc)
    budget = values.get("performance_budget") or {}
    project_dir = opts.project or Path.cwd()
    installed = read_project_dependencies(project_dir)

    def pick(*choices: Tuple[Any, str]) -> Tuple[Any, str]:
        return next(((value, origin) for value, origin in choices if value not in (None, False, [])), (None, "default"))

    config_no_webgl = values.get("webgl_enabled") is False or budget.get("max_webgl_canvases") == 0
    if config_no_webgl and intent.asks_webgl and not opts.no_webgl:
        notes.append("the project configuration turns WebGL off, but the brief asks for it; the brief wins")
        config_no_webgl = False
    no_webgl, webgl_origin = pick((opts.no_webgl, "option"), ("no-webgl" in intent.constraints, "brief"), (config_no_webgl, "config"))
    reduced, reduced_origin = pick((opts.reduced_motion_safe, "option"), (intent.reduced_motion, "brief"),
                                   (values.get("reduced_motion") == "static_first", "config"))
    detected = unique(PACKAGE_FRAMEWORKS[n] for n in installed if n in PACKAGE_FRAMEWORKS)
    frameworks, framework_origin = pick((list(opts.frameworks), "option"), ([normalize_framework(f) for f in intent.frameworks], "brief"),
                                        (detected if len(detected) == 1 else [], "package.json"))
    configured = values.get("allowed_dependencies") if origins.get("allowed_dependencies", "default") != "default" else None
    allowed, allowed_origin = pick((opts.allowed_deps, "option"), (intent.dependencies, "brief"), (configured, "config"))
    try:
        shipped = catalog.load_yaml(layout.defaults_yaml) or {}
    except (catalog.CatalogError, OSError):
        shipped = {}
    dials = {}  # type: Dict[str, Dict[str, Any]]
    for name, _ in DIALS:
        value, origin = values.get(name), origins.get(name, "default")
        dials[name] = {"value": value, "origin": origin, "applied": value is not None and value != shipped.get(name), "default": shipped.get(name)}
    motion = dials["motion_intensity"]
    if motion["applied"] and intent.motion:
        motion["applied"] = False
        asks = {"none": "no motion", "low": "little motion", "high": "a lot of motion"}[intent.motion]
        notes.append("motion_intensity=%d from the configuration is set aside: the brief asks for %s" % (motion["value"], asks))
    return {
        "frameworks": frameworks or [],
        "preferred_frameworks": [normalize_framework(f) for f in values.get("preferred_frameworks") or []],
        "dials": dials,
        "max_gpu": opts.max_gpu,
        "no_webgl": bool(no_webgl),
        "reduced_motion_safe": bool(reduced),
        "reduced_motion": values.get("reduced_motion", "respect"),
        "allowed_dependencies": allowed or "minimal",
        "performance_budget": budget,
        "source_acquisition_mode": values.get("source_acquisition_mode", "on_demand"),
        "project": str(project_dir),
        "project_arg": str(opts.project) if opts.project else None,
        "project_dependencies": installed,
        "notes": notes,
        "origins": dict({"no_webgl": webgl_origin, "reduced_motion_safe": reduced_origin},
                        **{k: v for k, v in (("framework", framework_origin), ("allowed_dependencies", allowed_origin)) if v != "default"}),
    }


def understood(intent: Intent, settings: Mapping[str, Any]) -> List[str]:
    """What was read, and from where, so that a misreading shows: "no WebGL (brief)", "framework react (flag)"."""
    out = []  # type: List[str]
    said = "brief or --avoid" if intent.avoid else "brief"
    origin = {key: "flag" if value == "option" else said if value == "brief" else value for key, value in settings["origins"].items()}
    about = intent.main_domains + intent.audiences
    if about:
        out.append("for %s (brief)" % ", ".join(about))
    if intent.moods:
        out.append("mood %s (brief)" % compact.capped(intent.moods, 4))
    if intent.styles:
        out.append("style %s, named in the brief" % " and ".join(sorted(set(intent.styles.values()))))
    if intent.motion:
        detail = ": " + ", ".join(intent.health) if intent.health else ", which also asks for motion" if intent.conflict else ""
        out.append("motion %s (%s%s)" % (intent.motion, said, detail))
    if "accessible" in intent.constraints:
        out.append("accessible (brief)")
    if "low-power" in intent.constraints:
        out.append("light on the GPU (brief)")
    if "no-js" in intent.constraints:
        out.append("no JavaScript (%s)" % said)
    if settings["no_webgl"]:
        out.append("no WebGL (%s)" % origin["no_webgl"])
    if settings["reduced_motion_safe"]:
        out.append("reduced-motion safe (%s)" % origin["reduced_motion_safe"])
    if settings["frameworks"]:
        out.append("framework %s (%s)" % (",".join(settings["frameworks"]), origin["framework"]))
    elif settings["preferred_frameworks"]:
        out.append("prefers %s (config)" % ",".join(settings["preferred_frameworks"]))
    if settings["max_gpu"]:
        out.append("max GPU %s (flag)" % settings["max_gpu"])
    if settings["origins"].get("allowed_dependencies") == "brief":
        out.append("dependencies %s (%s)" % (settings["allowed_dependencies"], said))
    out += ["%s=%d (config)" % (name, d["value"]) for name, d in settings["dials"].items() if d["applied"]]
    if intent.lessened:
        out.append("less %s (%s)" % (compact.capped(intent.lessened, 4), said))
    if intent.ruled_out:
        out.append("not %s (%s)" % (compact.capped(intent.ruled_out, 6), said))
    return out


# ---------------------------------------------------------------------------
# search plumbing
# ---------------------------------------------------------------------------

def _search_namespace(query: str, **overrides: Any) -> argparse.Namespace:
    """A `search` namespace with the real parser's defaults, so new search options never break us."""
    parser = argparse.ArgumentParser(add_help=False)
    search_patterns.add_arguments(parser)
    ns = parser.parse_args([])
    ns.query = query
    ns.limit = 10 ** 6
    for key, value in overrides.items():
        setattr(ns, key, value)
    return ns


def _run_search(layout: Layout, entries: Sequence[search_patterns.Entry], sources: Mapping[str, Mapping[str, Any]], settings: Mapping[str, Any],
                **overrides: Any) -> List[Dict[str, Any]]:
    """Every catalog pattern that passes the `search` filters of this request, with paths and licence information.

    ``entries`` come from one ``pattern_entries`` call (parsing the catalog is the slow part) and keep the curated
    catalog order, which is the last tie-break.
    """
    ns = _search_namespace("", reduced_motion_safe=settings["reduced_motion_safe"], **overrides)
    results = []  # type: List[Dict[str, Any]]
    for entry in entries:
        if search_patterns.passes_filters(entry.payload, ns):
            item = search_patterns.decorate(layout, sources, entry.payload, check_files=False)  # only shown patterns need that
            item["score"] = 0.0
            results.append(item)
    return results


def is_3d_bound_style(p: Mapping[str, Any]) -> bool:
    """Styles whose note is built on a GPU scene (gpu high or react-three-fiber); the others have a CSS route."""
    return _gpu(p) == "high" or "r3f" in (p.get("frameworks") or [])


def _gpu(p: Mapping[str, Any]) -> str:
    return (p.get("performance") or {}).get("gpu_intensity", "unknown")


# ---------------------------------------------------------------------------
# styles
# ---------------------------------------------------------------------------

def style_slug(style: Mapping[str, Any]) -> str:
    doc = style.get("knowledge_doc")
    if doc:
        return Path(str(doc)).stem
    sid = str(style["id"])
    return sid[len("style-"):] if sid.startswith("style-") else sid


def parse_style_hints(style: Mapping[str, Any], known_slugs: Sequence[str]) -> Tuple[List[str], List[str]]:
    """(pairs well with, avoid) style slugs from the note's "Supporting influences that work" line."""
    path = style.get("knowledge_doc_path")
    if not path:
        return [], []
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return [], []
    _, body, _ = knowledge.parse_frontmatter(text)
    m = SUPPORT_LINE_RE.search(body)
    if not m:
        return [], []
    line = m.group(1)
    split = AVOID_SPLIT_RE.search(line)
    pair_text, avoid_text = (line[: split.start()], line[split.start():]) if split else (line, "")
    own = style_slug(style)

    def slugs_in(part: str) -> List[str]:
        found = []  # type: List[Tuple[int, str]]
        for slug in known_slugs:
            if slug == own:
                continue
            hit = re.search(r"(?<![a-z0-9-])%s(?![a-z0-9-])" % re.escape(slug), part)
            if hit:
                found.append((hit.start(), slug))
        return [slug for _, slug in sorted(found)]

    return slugs_in(pair_text), slugs_in(avoid_text)


class Candidate(object):
    """One design style with the evidence for and against it."""

    def __init__(self, style: Mapping[str, Any], order: int):
        self.style = style
        self.order = order
        self.score = 0.0
        self.evidence = 0.0  # points that justify recommending it at all
        self.domain_points = 0.0
        self.named = False
        self.tag_hit = False  # a brief word that is not a domain/mood/audience/surface word is in the id, title or tags
        self.why = []  # type: List[str]
        self.blocked = None  # type: Optional[str]
        self.warnings = []  # type: List[str]

    def add(self, points: float, reason: str, evidence: bool = True) -> None:
        self.score += points
        if evidence:
            self.evidence += points
        self.why.append("%s %+.1f" % (reason, points))

    @property
    def confident(self) -> bool:
        return self.evidence >= CONFIDENCE_FLOOR

    def sort_key(self) -> Tuple[Any, ...]:
        """Best first; ties go to the safer option (less motion, lighter GPU, more familiar), then to catalog order."""
        fit = self.style.get("fit") or {}
        motion = fit.get("motion") or MOTION_RANGES.get((self.style.get("accessibility") or {}).get("motion", ""), (1, 4))
        variance = fit.get("variance") or (5, 5)
        return (-round(self.score, 3), -self.domain_points, sum(motion), GPU_ORDER.get(_gpu(self.style), 2), sum(variance), self.order)


def _style_names(style: Mapping[str, Any]) -> List[Tuple[Tuple[str, ...], bool]]:
    """[(name as tokens, whether it needs a context word)]: the slug, ``fit.names`` and ``fit.context_names``."""
    fit = style.get("fit") or {}

    def phrase(name: str) -> Tuple[str, ...]:
        return tuple(t for t in tokenize(name) if t not in STOPWORDS)

    weak = {phrase(n) for n in fit.get("context_names") or []}
    names = [style_slug(style).replace("-", " ")] + list(fit.get("names") or []) + list(fit.get("context_names") or [])
    return [(p, p in weak) for p in dict.fromkeys(phrase(n) for n in names) if p]


def named_styles(styles: Sequence[Mapping[str, Any]], words: Sequence[str]) -> Dict[str, str]:
    """{style id: matched name} in ``words`` (the brief in order, refused words blanked). The longest name wins its words
    ("neo brutalism" is not also "brutalism")."""
    phrases = sorted(((phrase, weak, style["id"]) for style in styles for phrase, weak in _style_names(style)), key=lambda x: (-len(x[0]), x[0], x[2]))
    used = {}  # type: Dict[int, Tuple[str, ...]]
    out = {}  # type: Dict[str, str]
    for phrase, weak, sid in phrases:
        for i in range(len(words) - len(phrase) + 1):
            end = i + len(phrase)
            if tuple(words[i:end]) != phrase or any(used.get(k, phrase) != phrase for k in range(i, end)):
                continue
            beside = {words[i - 1] if i else "", words[end] if end < len(words) else ""}
            pieces = next((words[end:end + k] for k in range(3) if words[end + k:end + k + 1] in ([","], ["."])), words[end:end + 3])
            if weak and not (STYLE_CONTEXT_WORDS & beside or STYLED_PIECES & set(pieces)):
                continue
            used.update((k, phrase) for k in range(i, end))
            out.setdefault(sid, " ".join(phrase))
    return out


def ordinary_words(named: Mapping[str, str], styles: Sequence[Mapping[str, Any]]) -> frozenset:
    """Everyday words that name a style elsewhere but none here ("a flat in London", "glass vases"): they are no evidence
    for a style or for a decorative effect. Other patterns may still use them ("japanese localisation")."""
    ordinary = {t for style in styles for phrase, weak in _style_names(style) if weak for t in phrase}
    return frozenset(ordinary - {t for name in named.values() for t in name.split()})


def _position(values: Sequence[str], term: str) -> float:
    return POSITION_FACTORS[min(values.index(term), len(POSITION_FACTORS) - 1)]


def _score_intent(cand: Candidate, intent: Intent) -> None:
    fit = cand.style.get("fit") or {}
    for kind, label, points, evidence in (("domains", "domain", DOMAIN_POINTS, True), ("moods", "mood", MOOD_POINTS, True),
                                          ("audiences", "audience", AUDIENCE_POINTS, True), ("surfaces", "surface", SURFACE_POINTS, False)):
        values = list(fit.get(kind) or [])
        for mention, term in enumerate(getattr(intent, kind)):
            if term in values:
                got = (GENERIC_HERO_POINTS if kind == "surfaces" and term == "hero" else points) * _position(values, term)
                if kind == "domains" and term not in intent.main_domains:
                    got *= ASIDE_DOMAIN_FACTORS[min(mention, len(ASIDE_DOMAIN_FACTORS) - 1)]
                cand.add(got, "%s:%s" % (label, term), evidence or term in EVIDENCE_SURFACES)
                if kind == "domains":
                    cand.domain_points += got


def tag_words(p: Mapping[str, Any], brief_tokens: Sequence[str]) -> set:
    """Words of the tags. Part of a compound tag counts only when the brief has all its parts ("soft-3d" is not "3d")."""
    words = set()  # type: set
    have = set(brief_tokens)
    for tag in p.get("tags", []):
        parts = [t for t in tokenize(tag) if t not in STOPWORDS]  # "reveal-on-scroll" is "reveal" and "scroll"
        if len(parts) == 1 or set(parts) <= have:
            words.update(parts)
    return words


def library_names(p: Mapping[str, Any]) -> set:
    """Names of the pattern's libraries that one word of a brief can mean: "shadcn", but not the "number" of number-flow
    nor "fancy", which is the name of a library and an everyday word."""
    names = [[t for t in tokenize(source) if t not in LIBRARY_SUFFIXES] for source in p.get("source_ids") or []]
    return {name[0] for name in names if len(name) == 1} - EVERYDAY_LIBRARY_NAMES


def headline_words(p: Mapping[str, Any], brief_tokens: Sequence[str]) -> set:
    """Words of the id, title and tags (see ``tag_words``)."""
    return (set(tokenize(p["id"])) | set(tokenize(p["title"])) | tag_words(p, brief_tokens)) - {"style"}


def uses_library(p: Mapping[str, Any], phrase: Sequence[str]) -> bool:
    """Whether the entry needs the package or framework that ``phrase`` names ("gsap", "framer motion", "three js")."""
    name = {t for t in phrase if t not in LIBRARY_SUFFIXES} or set(phrase)
    listed = list(p.get("frameworks") or [])
    needed = [f for f in listed if f in fw.AGNOSTIC or not set(listed) - fw.AGNOSTIC - fw.family(f)]  # what works with React or Vue needs neither
    packages = [set(tokenize(d)) for d in list(p.get("dependencies") or []) + needed]
    return any(name <= package or package == {"motion"} and name == {"framer", "motion"} for package in packages)


def is_ruled_out(p: Mapping[str, Any], phrase: Sequence[str]) -> bool:
    """Whether the entry is what a refused phrase names: "glassmorphism", "liquid glass", "animation", "blur" (frosted glass is one)."""
    if len(phrase) == 1 and phrase[0] in GENERIC_TOKENS:
        return False
    words = headline_words(p, phrase) | set(tokenize(p.get("category", "")))
    same = set(SAME_EFFECT.get(phrase[0], "").split()) if len(phrase) == 1 else set()
    if set(phrase) <= words or same & words or set(phrase) <= MOTION_WORDS and words & MOTION_WORDS:
        return True
    return p["category"] != STYLE_CATEGORY and not set(phrase) <= {"js", "javascript"} and uses_library(p, phrase)  # "no javascript" is a constraint


def ruled_out_by(p: Mapping[str, Any], intent: Intent) -> Optional[str]:
    """The refused thing this entry answers to, or None."""
    return next((" ".join(phrase) for phrase in intent.negated_phrases if is_ruled_out(p, phrase)), None)


def split_words(intent: Intent, framework_words: AbstractSet[str]) -> Tuple[List[str], List[str]]:
    """(words of the brief the vocabulary knows, words it does not), leaving out the ones that only phrase a request."""
    content = [t for t in unique(intent.tokens) if t not in PATTERN_GENERIC_TOKENS]
    known = intent.matched("domains", "moods", "audiences", "surfaces", "constraints") | framework_words
    return [t for t in content if t in known], [t for t in content if t not in known]


def _style_words(style: Mapping[str, Any], brief_tokens: Sequence[str]) -> Tuple[set, set]:
    weak = {t for u in style.get("use_cases", []) for t in tokenize(u)}
    return headline_words(style, brief_tokens), weak


def _score_words(cand: Candidate, intent: Intent, words: Mapping[str, Tuple[set, set]], frequency: Mapping[str, int]) -> None:
    strong, weak = words[cand.style["id"]]
    explained = intent.matched("domains", "moods", "audiences", "surfaces") if cand.style.get("fit") else set()
    total, hits = 0.0, []  # type: float, List[str]
    for token in unique(intent.tokens):
        if token in GENERIC_TOKENS or token in intent.ordinary:
            continue
        synonyms = [t for syn in search_patterns.SYNONYMS.get(token, []) for t in tokenize(syn)]
        if token in strong:
            points, hit = TAG_POINTS, token
        elif token in weak:
            points, hit = USE_CASE_POINTS, token
        else:
            hit = next((t for t in synonyms if t in strong), "")
            points = TAG_POINTS * search_patterns.SYNONYM_WEIGHT if hit else 0.0
        if not points:
            continue
        cand.tag_hit = cand.tag_hit or (hit in strong and token not in explained)
        points /= 1.0 + 0.15 * (frequency.get(hit, 1) - 1)
        total += points * (EXPLAINED_FACTOR if token in explained else 1.0)
        hits.append(token)
    if total:
        # "dark" alone is a colour scheme, not a direction: it counts as evidence only for a style that fits something else too
        cand.add(total, "words:%s" % ",".join(hits), bool(set(hits) - SCHEME_WORDS) or cand.score > 0)


def _block_reason(cand: Candidate, intent: Intent, settings: Mapping[str, Any]) -> Optional[str]:
    """Why a style must not be recommended for this request (None = it may)."""
    style, fit = cand.style, cand.style.get("fit") or {}
    acc = style.get("accessibility") or {}
    motion = acc.get("motion", "none")
    named_out = ruled_out_by(style, intent) or next((" ".join(n) for n, _ in _style_names(style) if n in intent.negated_phrases), None)
    if named_out:
        return "the brief rules out %s" % named_out
    if (settings["no_webgl"] or settings["max_gpu"] in ("none", "low", "medium")) and is_3d_bound_style(style):
        return "needs WebGL/3D"
    if "low-power" in intent.constraints and _gpu(style) == "high" and not cand.named:
        return "high GPU load"
    asked = {"immersive"} | set((fit.get("moods") or [])[:1])  # "futuristic" asks for what futurism is about
    if is_3d_bound_style(style) and not (cand.named or cand.tag_hit or "3d" in intent.surfaces or asked & set(intent.moods)):
        return "a 3D-first style, and the brief asks for neither 3D nor immersion"
    ruled_out = [t for t in intent.negated_terms if t not in intent.domains  # "no food photography" on a restaurant site is not "no food"
                 and (t in (fit.get("moods") or []) or t in (fit.get("domains") or []))]
    if ruled_out:
        return "the brief rules out %s" % ", ".join(ruled_out)
    terms = intent.domains + intent.moods + intent.audiences + intent.surfaces + (["accessible"] if "accessible" in intent.constraints else [])
    poor = [t for t in unique(terms) if t in (fit.get("avoid_for") or [])]
    if poor and not cand.named:
        return "poor fit for %s" % ", ".join(poor)
    heavy = []  # type: List[str]
    if intent.restrained and motion == "intense":
        heavy.append("intense motion")
    if intent.restrained and _gpu(style) == "high":
        heavy.append("high GPU load")
    if "no-motion" in intent.constraints and motion in ("moderate", "intense"):
        return "the brief asks for no motion"
    if heavy and not cand.named:
        return ", ".join(heavy)
    # asked for by name: "poor fit" is our opinion and the person's wish wins, so keep it and say what to watch
    watch = (["it is a poor fit for %s" % ", ".join(poor)] if poor else []) + (["it carries %s" % " and ".join(heavy)] if heavy else [])
    if watch:
        cand.warnings.append("%s was asked for by name, but %s: read its cautions first" % (style["id"], "; ".join(watch)))
    return None


def _score_settings(cand: Candidate, intent: Intent, settings: Mapping[str, Any]) -> None:
    style, fit = cand.style, cand.style.get("fit") or {}
    motion = (style.get("accessibility") or {}).get("motion", "none")
    if intent.restrained and motion == "moderate":
        cand.add(-3.0, "restrained brief, moderate motion", False)
    if intent.restrained and _gpu(style) == "medium":
        cand.add(-2.0, "restrained brief, gpu medium", False)
    variance = fit.get("variance")
    if variance and not (cand.named or intent.moods or intent.audiences):
        dial = settings["dials"]["design_variance"]
        excess = sum(variance) / 2.0 - (max(5, dial["value"]) if dial["applied"] else 5)
        if excess > 0:
            cand.add(-EXPRESSIVE_STEP_PENALTY * excess, "no mood stated, experimental style", False)
    outside, steps = [], 0  # type: List[str], int
    for name, key in DIALS:
        dial = settings["dials"][name]
        bounds = fit.get(key) or (MOTION_RANGES.get(motion) if key == "motion" else None)
        if not (dial["applied"] and bounds):
            continue
        # only what the setting changed counts: a style already two steps from the default loses one more per dial step, not three
        start = dial["default"] if dial["default"] is not None else dial["value"]
        now, before = (max(bounds[0] - value, value - bounds[1], 0) for value in (dial["value"], start))
        if now > before:
            outside.append("%s %d" % (name, dial["value"]))
            steps += now - before
        elif not now:
            cand.why.append("fits %s %d" % (name, dial["value"]))
    if outside:
        cand.add(-min(DIAL_PENALTY_CAP, DIAL_STEP_PENALTY * steps), ", ".join(outside), False)


def rank_styles(patterns: Sequence[Mapping[str, Any]], intent: Intent, settings: Mapping[str, Any]) -> List[Candidate]:
    """Every design style with any signal for the brief, best first (blocked ones keep their reason)."""
    styles = [p for p in patterns if p["category"] == STYLE_CATEGORY]
    words = {p["id"]: _style_words(p, intent.tokens) for p in styles}
    frequency = {}  # type: Dict[str, int]
    for strong, weak in words.values():
        for token in strong | weak:
            frequency[token] = frequency.get(token, 0) + 1
    out = []  # type: List[Candidate]
    for order, style in enumerate(styles):
        cand = Candidate(style, order)
        if style["id"] in intent.styles:
            cand.named = True
            cand.add(NAME_BONUS, "named:%s" % intent.styles[style["id"]])
        _score_intent(cand, intent)
        _score_words(cand, intent, words, frequency)
        if not cand.why:
            continue
        fit = style.get("fit") or {}
        art_direction = set(fit.get("surfaces") or []) & set(intent.surfaces) & set(EVIDENCE_SURFACES)  # "3d", "story": a direction by itself
        if intent.moods and not (cand.named or art_direction or set(fit.get("moods") or []) & set(intent.moods)):
            cand.add(-MOOD_MISS_PENALTY, "does not list the stated mood", False)
        for mood in intent.lessened_terms:
            if mood in (fit.get("moods") or []):
                cand.add(-MOOD_MISS_PENALTY * _position(fit["moods"], mood), "the brief wants less of %s" % mood, False)
        cand.blocked = _block_reason(cand, intent, settings)
        _score_settings(cand, intent, settings)
        out.append(cand)
    out.sort(key=Candidate.sort_key)
    return out


def _style_view(cand: Candidate, hints: Tuple[List[str], List[str]]) -> Dict[str, Any]:
    style = cand.style
    acc = style.get("accessibility") or {}
    return {
        "id": style["id"], "title": style["title"], "slug": style_slug(style), "score": round(cand.score, 3),
        "summary": truncate(style.get("summary", ""), 240), "note_path": style.get("knowledge_doc_path"),
        "pairs_well_with": hints[0], "avoid": hints[1], "related_patterns": list(style.get("related") or []),
        "reuse": style.get("reuse"), "gpu_intensity": _gpu(style), "motion": acc.get("motion"),
        "reduced_motion_alternative": bool(acc.get("reduced_motion_alternative")), "why": list(cand.why),
    }


def pick_styles(universe: Sequence[Mapping[str, Any]], intent: Intent, settings: Mapping[str, Any]) -> Dict[str, Any]:
    """Primary style = best allowed style with enough evidence; supporting = the best one its note lists as a pairing."""
    ranked = rank_styles(universe, intent, settings)
    allowed = [c for c in ranked if not c.blocked]
    result = {"primary": None, "supporting": None, "conflicts": [], "confidence": "none", "closest": [], "warnings": []}  # type: Dict[str, Any]
    first = next((c for c in allowed if c.confident), None)
    # a style asked for by name and then left out is said aloud
    result["warnings"] = ["%s was asked for by name but is left out (%s)" % (c.style["id"], c.blocked) for c in ranked if c.named and c.blocked]
    if first is None:
        result["closest"] = [{"id": c.style["id"], "slug": style_slug(c.style), "score": round(c.score, 3), "why": list(c.why)}
                             for c in allowed if c.score > 0][:3]
        return result
    known_slugs = sorted({style_slug(p) for p in universe if p["category"] == STYLE_CATEGORY}, key=lambda s: (-len(s), s))
    cache = {}  # type: Dict[str, Tuple[List[str], List[str]]]

    def hints(style: Mapping[str, Any]) -> Tuple[List[str], List[str]]:
        if style["id"] not in cache:
            cache[style["id"]] = parse_style_hints(style, known_slugs)
        return cache[style["id"]]

    p_pairs, p_avoid = hints(first.style)
    supporting = None
    conflicts = []  # type: List[str]
    for cand in allowed:
        if cand is first or not cand.confident:
            continue
        c_pairs, c_avoid = hints(cand.style)
        if style_slug(cand.style) in p_avoid or style_slug(first.style) in c_avoid:
            conflicts.append(cand.style["id"])
        elif style_slug(cand.style) in p_pairs or style_slug(first.style) in c_pairs:
            supporting = cand
            break
    result.update(primary=_style_view(first, (p_pairs, p_avoid)), supporting=_style_view(supporting, hints(supporting.style)) if supporting else None,
                  conflicts=conflicts[:3], confidence="high" if first.evidence >= 2.5 * CONFIDENCE_FLOOR else "medium",
                  warnings=result["warnings"] + first.warnings + (supporting.warnings if supporting else []))
    return result


# ---------------------------------------------------------------------------
# implementation patterns
# ---------------------------------------------------------------------------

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


def _pattern_view(layout: Layout, p: Mapping[str, Any], sources: Mapping[str, Mapping[str, Any]], policy: DependencyPolicy) -> Dict[str, Any]:
    perf, acc = p.get("performance") or {}, p.get("accessibility") or {}
    deps = list(p.get("dependencies") or [])
    present = search_patterns.decorate(layout, sources, dict(p))["files"]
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
        "reuse": p["reuse"], "license_status": p["license_status"], "redistribution_status": p["redistribution_status"], "gpu_intensity": _gpu(p),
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
    motion, gpu = acc.get("motion", "none"), _gpu(p)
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
    return (-r["score"], GPU_ORDER.get(_gpu(r), 2), MOTION_RANK.get(motion, 1), len(r.get("dependencies") or []), order.get(r["id"], 0))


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
    gpu = GPU_COST_FACTORS.get(_gpu(p), 1.0)
    reuse = REUSE_COST_FACTORS.get(p.get("reuse", ""), 1.0)
    why = []  # type: List[str]
    if count != 1.0:
        why.append("%d package(s) x%.2f" % (deps, count))
    if gpu != 1.0:
        why.append("gpu %s x%.2f" % (_gpu(p), gpu))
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


def rank_patterns(layout: Layout, catalog_entries: Sequence[search_patterns.Entry], sources: Mapping[str, Mapping[str, Any]], intent: Intent,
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
        if settings["no_webgl"] and uses_webgl(r):
            return False
        if "no-js" in intent.constraints and (set(r.get("frameworks") or []) - fw.SCRIPT_FREE or r.get("dependencies")):
            return False
        return not wanted or fw.fit(r.get("frameworks") or [], wanted)[0]

    universe = [r for r in _run_search(layout, catalog_entries, sources, settings, max_gpu=settings["max_gpu"]) if usable(r)]
    order = {r["id"]: i for i, r in enumerate(universe)}
    entries = {e.key: e for e in catalog_entries}
    idf = search_patterns.build_idf(list(entries.values()))
    framework_words = FRAMEWORK_WORDS | {t for name in intent.frameworks for t in tokenize(name)}
    tokens = [t for t in unique(intent.tokens)
              if t not in PATTERN_GENERIC_TOKENS | UNMATCHED_TOKENS and t not in intent.matched("constraints") and t not in framework_words]
    expansions = {t: [x for syn in search_patterns.SYNONYMS.get(t, []) for x in tokenize(syn) if x not in tokens] for t in tokens}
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
        if _gpu(r) != "none":  # a visual treatment: "glass vases" asks for no liquid glass and no blur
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
        if uses_webgl(r) and not (strong or set(named) & set(WEBGL_SURFACES)):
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
        plain = _gpu(r) == "none" and (r.get("accessibility") or {}).get("motion", "none") in ("none", "subtle")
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
        lexical = search_patterns.score_entry(entry, words, expansions, idf, PATTERN_LEXICAL_WEIGHTS, " ".join(words)) if words else 0.0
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


# ---------------------------------------------------------------------------
# gate, fallback, next steps
# ---------------------------------------------------------------------------

def license_gate(patterns: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    if not patterns:
        return {"strictest_reuse": "original", "strictest_license_status": "verified", "allowed": REUSE_ALLOWED["original"], "by_reuse": {}, "review_sources": [],
                "line": "LICENSE GATE: no implementation patterns matched; the style notes are original guidance and free to use."}
    by_reuse = {}  # type: Dict[str, List[str]]
    for p in patterns:
        by_reuse.setdefault(p["reuse"], []).append(p["id"])

    def strictness(reuse: str) -> int:
        return REUSE_ORDER.index(reuse) if reuse in REUSE_ORDER else len(REUSE_ORDER)

    strictest = max(by_reuse, key=strictness)
    statuses = [p["license_status"] for p in patterns]
    worst = max(statuses, key=lambda s: catalog.LICENSE_STATUS_ORDER.index(s) if s in catalog.LICENSE_STATUS_ORDER else 0)
    allowed = REUSE_ALLOWED.get(strictest, catalog.reuse_for("pending_verification")[1])
    review = []  # type: List[str]
    if strictest in ("license_review_required", "verify_first", "reimplement_only", "reference_only"):
        for p in patterns:
            for src in p["source_licenses"]:
                if catalog.reuse_for(src["redistribution_status"])[0] == strictest and src["id"] not in review:
                    review.append(src["id"])
        if review:
            allowed += " Read the terms first: %s." % ", ".join("`design-sensei sources show %s`" % sid for sid in review)
    if any(p.get("stricter_files") for p in patterns):
        allowed += " This does not cover the files listed with stricter terms: follow theirs."
    line = "LICENSE GATE: strictest reuse class is %s (licence status %s). %s" % (strictest, worst, allowed)
    if len(by_reuse) > 1:
        line += " Per pattern: %s." % "; ".join("%s -> %s" % (r, ", ".join(ids)) for r, ids in sorted(by_reuse.items(), key=lambda kv: strictness(kv[0])))
    return {"strictest_reuse": strictest, "strictest_license_status": worst, "allowed": allowed, "by_reuse": by_reuse, "review_sources": review, "line": line}


def fallback_for(top: Optional[Mapping[str, Any]], pool: Sequence[Mapping[str, Any]], policy: DependencyPolicy) -> Optional[Dict[str, Any]]:
    """Present only when the top pattern is GPU heavy or needs dependencies the project does not allow."""
    if top is None:
        return None
    reasons = []  # type: List[str]
    if top["gpu_intensity"] in GPU_HEAVY:
        reasons.append("%s is gpu %s%s" % (top["id"], top["gpu_intensity"], " (counts as medium)" if top["gpu_intensity"] == "unknown" else ""))
    if top["dependencies_outside_policy"]:
        reasons.append("%s needs %s, outside allowed_dependencies = %s" % (top["id"], ", ".join(top["dependencies_outside_policy"]), policy.describe()))
    if not reasons:
        return None
    floor = RELEVANCE_FLOOR * top["score"]
    original = next((p for p in pool if p["id"] == top["id"]), {})
    best, best_key = None, None
    for cand in pool:
        deps = cand.get("dependencies") or []
        surfaces = pattern_surfaces(cand)
        if cand["id"] == top["id"] or cand["score"] < floor or cand["category"] in NON_FALLBACK_CATEGORIES or "review" in surfaces or _gpu(cand) in GPU_HEAVY or policy.outside(deps):
            continue
        # prefer a stand-in for the same thing: shared words first, then a shared surface, then the cheapest
        same = (not cand.get("words", set()) & original.get("words", set()), not set(surfaces) & set(pattern_surfaces(original)) if original else True)
        key = same + (GPU_ORDER.get(_gpu(cand), 2), len(deps), -cand["score"], cand["id"])
        if best_key is None or key < best_key:
            best, best_key = cand, key
    alternative = None
    if best is not None:
        deps = list(best.get("dependencies") or [])
        alternative = {"id": best["id"], "title": best["title"], "score": best["score"], "gpu_intensity": _gpu(best), "dependencies": deps, "reuse": best["reuse"],
                       "knowledge_doc_path": best.get("knowledge_doc_path"), "recipe_path": best.get("recipe_path")}
        action = "use `%s` instead (gpu %s, %s, reuse %s)" % (best["id"], _gpu(best), "no dependencies" if not deps else "needs " + ", ".join(deps), best["reuse"])
    else:
        action = CSS_ONLY_ACTION
    if top["gpu_intensity"] in GPU_HEAVY:
        action += "; " + FALLBACK_BOILERPLATE
    if top["dependencies_outside_policy"]:
        action += "; add %s only after the user agrees" % ", ".join(top["dependencies_outside_policy"])
    return {"reasons": reasons, "alternative": alternative, "line": "FALLBACK: %s. Suggestion: %s." % ("; ".join(reasons), action)}


def next_steps(styles: Mapping[str, Any], patterns: Sequence[Mapping[str, Any]], fallback: Optional[Mapping[str, Any]], settings: Mapping[str, Any]) -> List[str]:
    steps = []  # type: List[str]
    notes = [s["note_path"] for s in (styles.get("primary"), styles.get("supporting")) if s and s.get("note_path")]
    if notes:
        steps.append("Read the style note%s: %s" % ("s" if len(notes) > 1 else "", "; ".join(notes)))
    listed = set(notes)
    for i, p in enumerate(patterns, start=1):
        paths = [x for x in (p.get("knowledge_doc_path"), p.get("recipe_path")) if x and x not in listed]
        listed.update(paths)
        if paths:
            steps.append("Read for #%d %s: %s" % (i, p["id"], "; ".join(paths)))
    alt = (fallback or {}).get("alternative")
    if alt:
        paths = [x for x in (alt.get("knowledge_doc_path"), alt.get("recipe_path")) if x and x not in listed]
        if paths:
            steps.append("Read the fallback `%s`: %s" % (alt["id"], "; ".join(paths)))
    missing = []  # type: List[str]
    outdated = []  # type: List[str]  # downloaded, but a cited file is not there: usually an old download
    present = 0
    for p in patterns:
        for f in p["source_paths"]:
            if f["state"] in ("not downloaded", "path not found in download"):
                sid = catalog.split_source_path(f["ref"])[0]
                wanted = missing if f["state"] == "not downloaded" else outdated
                if sid not in wanted:
                    wanted.append(sid)
            elif f["present"]:
                present += 1
    offline = settings["source_acquisition_mode"] == "offline" or ds_config.offline_by_environment()
    if missing and offline:
        steps.append("Sources not downloaded: %s. Offline mode: do not sync; work from the notes and recipes." % ", ".join(missing))
    elif missing:
        steps.append("Download missing sources (needs network and git; `design-sensei sources show <id>` first): design-sensei sources sync %s" % " ".join(missing))
    if outdated and not offline:
        steps.append("Some cited files are not in the download (older than the catalog?): design-sensei sources sync %s" % " ".join(outdated))
    if present:
        steps.append("Open the files marked (downloaded) above; they are the real implementations.")
    if patterns or notes:
        steps.append("When done: design-sensei eval %s" % (settings["project_arg"] or "."))
    return steps


# ---------------------------------------------------------------------------
# entry points
# ---------------------------------------------------------------------------

def _dial_notes(universe: Sequence[Mapping[str, Any]], intent: Intent, settings: Mapping[str, Any], styles: Mapping[str, Any],
                held_back: Sequence[str]) -> List[str]:
    """What the configured dials actually changed (nothing to say when they changed nothing)."""
    dials = settings["dials"]
    if not any(d["applied"] for d in dials.values()):
        return []
    notes = []  # type: List[str]
    without = pick_styles(universe, intent, dict(settings, dials={name: dict(d, applied=False) for name, d in dials.items()}))
    before, after = ((x["primary"] or {}).get("slug", "none") for x in (without, styles))
    if before != after:
        used = ", ".join("%s=%d" % (name, d["value"]) for name, d in dials.items() if d["applied"])
        notes.append("%s changed the primary style (without dials: %s)" % (used, before))
    if held_back:
        notes.append("motion_intensity=%d left out %d moving pattern(s)" % (dials["motion_intensity"]["value"], len(held_back)))
    return notes


def why_no_patterns(intent: Intent, settings: Mapping[str, Any]) -> str:
    """One line on why no implementation pattern is listed."""
    reasons = []  # type: List[str]
    known, unknown = split_words(intent, set())
    if intent.negated:
        reasons.append("the brief rules out %s" % compact.capped(intent.negated, 6))
    if unknown:
        reasons.append("not in the catalog's vocabulary: %s" % compact.capped(unknown, 6))
    if known:
        reasons.append("no pattern fits %s" % compact.capped(known, 6))
    if not reasons:
        reasons.append("the brief has no words to match")
    limits = ["framework " + ",".join(settings["frameworks"])] if settings["frameworks"] else []
    limits += ["max GPU " + settings["max_gpu"]] if settings["max_gpu"] else []
    limits += ["no WebGL"] if settings["no_webgl"] else []
    if limits:
        reasons.append("filters in force: %s" % ", ".join(limits))
    return "; ".join(reasons)


def _over_limit_notes(universe: Sequence[Mapping[str, Any]], styles: Mapping[str, Any], settings: Mapping[str, Any]) -> List[str]:
    """Styles with a CSS route stay when WebGL or GPU load is limited: say which route to take."""
    by_id = {p["id"]: p for p in universe}
    notes = []  # type: List[str]
    for style in (styles.get("primary"), styles.get("supporting")):
        if not style:
            continue
        gpu, limit = style["gpu_intensity"], settings["max_gpu"]
        if settings["no_webgl"] and uses_webgl(by_id[style["id"]]) or limit and GPU_ORDER.get(gpu, 2) > GPU_ORDER[limit]:
            notes.append("%s is listed as gpu %s: build it with the CSS route in its note%s" % (style["id"], gpu, ", not WebGL" if settings["no_webgl"] else ""))
    return notes


def recommend(layout: Layout, brief: str, opts: Optional[Options] = None) -> Dict[str, Any]:
    """Build the recommendation as a JSON-serialisable dict (no printing, no network)."""
    opts = opts or Options()
    read = brief[:MAX_BRIEF_CHARS]
    sources = catalog.by_id(catalog.load_sources(layout))
    entries = search_patterns.pattern_entries(layout, sources)
    styles_in_catalog = [e.payload for e in entries if e.payload["category"] == STYLE_CATEGORY]
    intent = extract_intent(read, {name: everyday for s in styles_in_catalog for name, everyday in _style_names(s)}, opts.avoid)
    intent.styles = named_styles(styles_in_catalog, intent.stream)
    intent.ordinary = ordinary_words(intent.styles, styles_in_catalog)
    overruled = options_win(intent, opts)
    settings = resolve_settings(layout, opts, intent)
    policy = DependencyPolicy(settings["allowed_dependencies"], settings["project_dependencies"])
    universe = _run_search(layout, entries, sources, settings)
    styles = pick_styles(universe, intent, settings)
    held_back = []  # type: List[str]
    held_generic = []  # type: List[str]
    pool = [] if intent.out_of_scope else rank_patterns(layout, entries, sources, intent, settings, styles, opts.limit, held_back, held_generic)
    shown = [_pattern_view(layout, p, sources, policy) for p in pool[: opts.limit]]
    notes = overruled + list(settings["notes"]) + policy.doubts() + styles.pop("warnings") + _dial_notes(universe, intent, settings, styles, held_back)
    if intent.unclear:
        notes.append(UNCLEAR_NOTE % {"names": ", ".join(intent.unclear)})
    unread = [" ".join(p) for p in intent.unread_refusals if not any(is_ruled_out(e.payload, p) for e in entries)]
    intent.ruled_out += [" ".join(p) for p in intent.unread_refusals if " ".join(p) not in unread]
    if unread:
        notes.append(UNREAD_REFUSAL_NOTE % compact.capped(unread, 6))
    notes += _over_limit_notes(universe, styles, settings)
    if intent.restrained:
        notes.append(RESTRAINT_NOTE)
    if held_generic:
        notes.append(GENERIC_ONLY_NOTE if "" in held_generic else GENERIC_NOTE)
    if len(read) < len(brief):
        notes.append("only the first %d characters of the brief were read" % len(read))
    if has_non_ascii_word(read):
        notes.append("the catalog is written in English; only the English words of the brief were read")
    frameworks = settings["frameworks"]
    remedy = {"option": "rerun without --framework", "package.json": "pass --framework"}.get(settings["origins"].get("framework"), "pass --framework react")
    if frameworks and not shown and not intent.out_of_scope:
        notes.append("no implementation pattern matched framework %s; %s and adapt a React or vanilla pattern" % (", ".join(frameworks), remedy))
    notes += ["unknown framework %s" % name for name in fw.unknown(frameworks, [f for e in entries for f in e.payload.get("frameworks") or []])]
    other = set(frameworks) - fw.AGNOSTIC - fw.REACT_FAMILY
    if other and shown and not any(fw.fit(p["frameworks"], frameworks)[1] for p in shown):
        notes.append("nothing listed is made for %s, only framework-free patterns; to see React ones to adapt, %s" % (", ".join(sorted(other)), remedy))
    if intent.out_of_scope:
        notes.append(OUT_OF_SCOPE_NOTE % intent.out_of_scope)
    elif not shown and "" not in held_generic:
        hint = "" if styles["primary"] else "; %s, or see `design-sensei search --facets` for the vocabulary" % NO_MATCH_HINT
        notes.append("no matches for patterns: %s%s" % (why_no_patterns(intent, settings), hint))
    fallback = fallback_for(shown[0] if shown else None, pool, policy)
    rec = {
        "brief": brief, "intent": intent.as_dict(), "understood": understood(intent, settings), "count": len(shown),
        "policy": policy.describe(),
        "filters": {
            "framework": settings["frameworks"], "preferred_frameworks": settings["preferred_frameworks"], "max_gpu": settings["max_gpu"],
            "no_webgl": settings["no_webgl"], "reduced_motion_safe": settings["reduced_motion_safe"], "reduced_motion": settings["reduced_motion"],
            "allowed_dependencies": settings["allowed_dependencies"], "performance_budget": settings["performance_budget"], "limit": opts.limit,
            "source_acquisition_mode": settings["source_acquisition_mode"], "dials": settings["dials"], "origins": settings["origins"],
        },
        "style": styles,
        "patterns": shown, "license_gate": license_gate(shown), "fallback": fallback, "notes": notes,
    }
    rec["next_steps"] = next_steps(styles, shown, fallback, settings)
    return rec


def _why(item: Mapping[str, Any], explain: bool, indent: str = "   ") -> List[str]:
    return ["%swhy: %s" % (indent, "; ".join(item.get("why") or ["-"]))] if explain else []


def _no_style_lines(rec: Mapping[str, Any], explain: bool) -> List[str]:
    """The honest answer when the evidence is too weak for a primary style."""
    closest = rec["style"].get("closest") or []
    lines = ["no design style matched with confidence; %s, or `design-sensei search --category design-style <words>`" % NO_MATCH_HINT]
    if closest:
        lines.append("closest options (weak evidence): %s" % ", ".join("%s %.1f" % (c["slug"], c["score"]) for c in closest))
        if explain:
            lines += ["   %s why: %s" % (c["slug"], "; ".join(c["why"])) for c in closest]
    return lines


def _style_lines(label: str, s: Mapping[str, Any], explain: bool = False) -> List[str]:
    return ["  %s %s  \"%s\"  score %.1f" % (label, s["id"], s["title"], s["score"]), "      " + s["summary"], "      note: %s" % s["note_path"],
            "      pairs well with: %s | avoid: %s" % (", ".join(s["pairs_well_with"]) or "-", ", ".join(s["avoid"]) or "-")] + _why(s, explain, "      ")


def render_text(rec: Mapping[str, Any], detail: str = "full", root: Optional[Path] = None, home: Optional[Path] = None, explain: bool = False) -> str:
    """Text rendering. ``full`` is the verbose legacy layout; ``normal`` and ``brief`` print paths relative to one ``root:`` line.

    ``explain`` adds the ranking signals behind each result.
    """
    if detail == "full" or root is None:
        return _render_full(rec, explain)
    if detail == "brief":
        return _render_brief(rec, explain)
    return _render_normal(rec, root, home, explain)


def _head(title: str, rec: Mapping[str, Any], deps: str) -> List[str]:
    """The request (clipped: it is only an echo), the dependency policy and what was understood."""
    head = ["%s \"%s\" | deps: %s" % (title, truncate(rec["brief"], ECHO_LIMIT), deps)]
    return head + (["understood: " + "; ".join(rec["understood"])] if rec["understood"] else [])


def _deps_text(p: Mapping[str, Any]) -> str:
    deps = ", ".join(p["dependencies"]) or "-"
    outside = p["dependencies_outside_policy"]
    if outside and len(outside) == len(p["dependencies"]):
        deps += " (all outside allowed)"
    elif outside:
        deps += " (outside allowed: %s)" % ", ".join(outside)
    return deps


def _non_read_steps(rec: Mapping[str, Any]) -> List[str]:
    """Next steps that carry no file paths (sync hint, offline note, eval); the read steps are re-created cheaply."""
    return [s.replace("(needs network and git; `design-sensei sources show <id>` first)", "(network + git; `sources show <id>` first)")
            for s in rec["next_steps"] if not s.startswith("Read ")]


def _read_suggestion(rec: Mapping[str, Any], brief: bool) -> List[str]:
    slugs = [s["slug"] for s in (rec["style"]["primary"], rec["style"]["supporting"]) if s]
    ids = [p["id"] for p in rec["patterns"] if p.get("knowledge_doc") or p.get("recipe")]
    alt = (rec["fallback"] or {}).get("alternative")
    if alt and alt["id"] not in ids:
        ids.append(alt["id"])
    steps = []  # type: List[str]
    if slugs:
        steps.append("Read a style cheaply: " + " ; ".join(compact.read_style(sl) for sl in slugs[: 1 if brief else 2]))
    if ids:
        steps.append("Read a pattern section: %s" % compact.read_pattern("<id>") if not brief else "Then: %s for %s" % (compact.read_pattern("<id>"), ids[0]))
    return steps


def _render_brief(rec: Mapping[str, Any], explain: bool = False) -> str:
    style = rec["style"]
    lines = _head("RECOMMEND", rec, rec["policy"])
    if style["primary"]:
        names = style["primary"]["slug"] + (" + " + style["supporting"]["slug"] if style["supporting"] else "")
        lines.append("STYLE %s (%s, gpu %s)" % (names, style["primary"]["id"], style["primary"]["gpu_intensity"]))
        lines += _why(style["primary"], explain)
    else:
        closest = ", ".join(c["slug"] for c in style.get("closest") or [])
        lines.append("STYLE none matched with confidence%s; %s" % (" (closest: %s)" % closest if closest else "", NO_MATCH_HINT))
    for i, p in enumerate(rec["patterns"], start=1):
        lines.append("%d. %s | %s | reuse %s | gpu %s | deps %s" % (i, p["id"], p["title"], search_patterns.reuse_text(p), p["gpu_intensity"], _deps_text(p)))
        lines += _why(p, explain)
    if not rec["patterns"]:
        lines.append("PATTERNS none matched")
    gate = rec["license_gate"]
    lines.append("LICENSE GATE: strictest reuse class is %s (licence status %s)." % (gate["strictest_reuse"], gate["strictest_license_status"])
                 + ("".join(" `design-sensei sources show %s` first." % sid for sid in gate["review_sources"][:1])))
    fb = rec["fallback"]
    if fb:
        alt = fb["alternative"]
        lines.append("FALLBACK: %s -> %s" % ("; ".join(fb["reasons"]), "use `%s` (gpu %s)" % (alt["id"], alt["gpu_intensity"]) if alt else "build a CSS-only version, no packages"))
    steps = _read_suggestion(rec, brief=True)
    lines.append("NEXT: " + " | ".join(steps) if steps else "NEXT: design-sensei search --facets")
    lines += ["note: %s" % n for n in rec["notes"]]
    return "\n".join(lines) + "\n"


def _style_block(label: str, s: Mapping[str, Any], rel: Any, seen_pairs: Sequence[str], seen_avoid: Sequence[str]) -> List[str]:
    head = "%s %s \"%s\" %.1f: %s" % (label, s["id"], s["title"], s["score"], compact.clip(s["summary"]))
    pairs = [x for x in s["pairs_well_with"] if x not in seen_pairs]
    avoid = [x for x in s["avoid"] if x not in seen_avoid]
    tail = ["note: " + rel(s["note_path"])]
    if pairs:
        tail.append("pairs: " + compact.capped(pairs, compact.MAX_PAIRS))
    if avoid:
        tail.append("avoid: " + ", ".join(avoid))
    return [head, "   " + " | ".join(tail)]


def _fallback_normal(rec: Mapping[str, Any]) -> str:
    """The FALLBACK line without repeating the dependency list, the policy or boilerplate already shown elsewhere."""
    top, alt = rec["patterns"][0], rec["fallback"]["alternative"]
    reasons = ["is gpu %s" % top["gpu_intensity"]] if top["gpu_intensity"] in GPU_HEAVY else []
    reasons += ["needs deps outside allowed_dependencies"] if top["dependencies_outside_policy"] else []
    action = ("use `%s` instead (gpu %s, %s, reuse %s)" % (alt["id"], alt["gpu_intensity"], "no deps" if not alt["dependencies"] else "needs " + ", ".join(alt["dependencies"]), alt["reuse"])
              if alt else CSS_ONLY_ACTION)
    if top["gpu_intensity"] in GPU_HEAVY:
        action += "; ship heavy only as progressive enhancement (static + reduced-motion fallback)"
    if top["dependencies_outside_policy"]:
        action += "; add the outside deps only after the user agrees"
    return "FALLBACK: %s %s. Suggestion: %s." % (top["id"], " and ".join(reasons), action)


def _match_label(p: Mapping[str, Any]) -> str:
    return " (typical for this kind of site)" if p["match"] == "domain" else ""


def _render_normal(rec: Mapping[str, Any], root: Path, home: Optional[Path] = None, explain: bool = False) -> str:
    rel = lambda path: compact.rel_path(path, root, home)  # noqa: E731
    lines = [compact.root_header(root, home)] + _head("RECOMMENDATION for", rec, rec["policy"].split(" (")[0])
    style = rec["style"]
    if style["primary"]:
        lines += _style_block("PRIMARY", style["primary"], rel, [], []) + _why(style["primary"], explain)
        if style["supporting"]:
            lines += _style_block("SUPPORTING", style["supporting"], rel, style["primary"]["pairs_well_with"], style["primary"]["avoid"])
            lines += _why(style["supporting"], explain)
        else:
            lines.append("SUPPORTING: none")
        if style["conflicts"]:
            lines.append("also matched but not combined (the notes say avoid): %s" % ", ".join(style["conflicts"]))
    else:
        lines += _no_style_lines(rec, explain)
    lines.append("PATTERNS (%d)" % len(rec["patterns"]) + ("" if rec["patterns"] else ": none matched"))
    seen_docs = {}  # type: Dict[str, int]
    for i, p in enumerate(rec["patterns"], start=1):
        lines.append("%d. %s [%s] %.1f%s - %s" % (i, p["id"], p["category"], p["score"], _match_label(p), p["title"]))
        lines.append("   " + compact.clip(p["summary"], compact.RESULT_SUMMARY_LIMIT))
        lines += _why(p, explain)
        srcs = ", ".join("%s %s" % (x["id"], x["license"]) for x in p["source_licenses"]) or "original"
        status = "" if p["license_status"] in ("verified",) else " | license %s" % p["license_status"]
        lines.append("   %s | reuse %s%s | gpu %s | motion %s%s | deps %s | %s" % (
            srcs, p["reuse"], status, p["gpu_intensity"], p["motion"] or "?", " +reduced-motion alt" if p["reduced_motion_alternative"] else " (no reduced-motion alt)", _deps_text(p),
            p["implementation_status"]))
        shown = []  # type: List[str]
        for key, path in (("doc", p["knowledge_doc_path"]), ("recipe", p["recipe_path"])):
            if path:
                shown.append("%s: %s" % (key, "same as #%d" % (seen_docs[path]) if path in seen_docs else rel(path)))
                seen_docs.setdefault(path, i)
        if shown:
            lines.append("   " + " | ".join(shown))
        files = p["source_paths"]
        if files:
            names = [rel(f["path"] or f["ref"]) for f in files]
            prefix, names = compact.split_common_dir(names)
            states = {f["state"] for f in files}
            extra = compact.more(p.get("source_paths_total", len(files)), len(files))
            if len(states) == 1:
                lines.append("   files (%s) in %s: %s%s" % (files[0]["state"], prefix or "./", ", ".join(names), extra))
            else:
                lines.append("   files in %s: %s%s" % (prefix or "./", ", ".join("%s (%s)" % (n, f["state"]) for n, f in zip(names, files)), extra))
        for w in p["warnings"]:
            lines.append("   warning: %s" % w)
    gate = rec["license_gate"]
    gate_line = gate["line"]
    cut = gate_line.find(" Per pattern:")
    lines.append(gate_line[:cut] if cut > 0 else gate_line)  # each pattern already shows its own reuse class
    if rec["fallback"]:
        lines.append(_fallback_normal(rec))
    steps = _read_suggestion(rec, brief=False) + _non_read_steps(rec)
    if any(f["state"] == "downloaded" for p in rec["patterns"] for f in p["source_paths"]):
        steps = [x for x in steps if not x.startswith("Open the files marked")]
        steps = [x.replace("When done:", "Open the (downloaded) files above for the real code. When done:") for x in steps]
    if steps:
        lines.append("NEXT STEPS")
        lines += ["%d. %s" % (i, step) for i, step in enumerate(steps, start=1)]
    lines += ["note: %s" % n for n in rec["notes"]]
    return "\n".join(lines) + "\n"


def _render_full(rec: Mapping[str, Any], explain: bool = False) -> str:
    lines = _head("RECOMMENDATION for", rec, rec["policy"]) + ["", "STYLE"]
    style = rec["style"]
    if style["primary"]:
        lines.extend(_style_lines("PRIMARY:   ", style["primary"], explain))
        if style["supporting"]:
            lines.extend(_style_lines("SUPPORTING:", style["supporting"], explain))
        else:
            lines.append("  SUPPORTING: none (no other matching style is a listed pairing of the primary)")
        if style["conflicts"]:
            lines.append("  also matched but not combined (the notes say avoid): %s" % ", ".join(style["conflicts"]))
    else:
        lines += ["  " + x for x in _no_style_lines(rec, explain)]
    lines += ["", "PATTERNS (%d)" % len(rec["patterns"])]
    if not rec["patterns"]:
        lines.append("  none matched")
    for i, p in enumerate(rec["patterns"], start=1):
        deps = ", ".join(p["dependencies"]) or "-"
        if p["dependencies_outside_policy"]:
            deps += " (outside allowed: %s)" % ", ".join(p["dependencies_outside_policy"])
        lines.append("%d. %s  [%s]  score %.1f%s" % (i, p["id"], p["category"], p["score"], _match_label(p)))
        lines.append("   %s" % p["title"])
        lines.append("   " + p["summary"])
        lines += _why(p, explain)
        srcs = ", ".join("%s (%s)" % (x["id"], x["license"]) for x in p["source_licenses"]) or "none (original guidance)"
        lines.append("   sources: %s | reuse: %s | license status: %s" % (srcs, p["reuse"], p["license_status"]))
        lines.append("   gpu: %s | motion: %s (reduced-motion alt: %s) | deps: %s | status: %s" % (
            p["gpu_intensity"], p["motion"] or "?", "yes" if p["reduced_motion_alternative"] else "no", deps, p["implementation_status"]))
        lines.append("   doc: %s" % (p["knowledge_doc_path"] or "-"))
        lines.append("   recipe: %s" % (p["recipe_path"] or "-"))
        for fl in p["source_paths"]:
            lines.append("   file: %s  (%s)" % (fl["path"] or fl["ref"], fl["state"]))
        for w in p["warnings"]:
            lines.append("   warning: %s" % w)
    lines += ["", rec["license_gate"]["line"]]
    if rec["fallback"]:
        lines.append(rec["fallback"]["line"])
    if rec["next_steps"]:
        lines += ["", "NEXT STEPS"] + ["  %d. %s" % (i, step) for i, step in enumerate(rec["next_steps"], start=1)]
    lines += ["note: %s" % n for n in rec["notes"]]
    return "\n".join(lines) + "\n"


def cmd_recommend(layout: Layout, args: argparse.Namespace) -> int:
    brief = " ".join(args.brief).strip()
    if not brief:
        return fail("give a short brief in quotes, for example: design-sensei recommend \"liquid glass hero for a fintech\"", EXIT_USAGE)
    if args.limit < 1:
        return fail("--limit must be at least 1", EXIT_USAGE)
    opts = Options(frameworks=args.framework, max_gpu=args.max_gpu, reduced_motion_safe=True if args.reduced_motion_safe else None,
                   no_webgl=True if args.no_webgl else None, allowed_deps=args.allowed_deps, limit=args.limit,
                   project=Path(args.project).resolve() if args.project else None, avoid=args.avoid)
    rec = recommend(layout, brief, opts)
    if args.json:
        print_json(rec)
    else:
        detail = compact.resolve_detail(args.detail, layout, opts.project)
        sys.stdout.write(printable(render_text(rec, detail, layout.root, layout.home, args.explain)))
    return EXIT_OK


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("brief", nargs="*", metavar="BRIEF", help="mood / goal words, quoted (for example \"liquid glass hero for a fintech\")")
    parser.add_argument("--avoid", type=csv_list, default=[], metavar="LIST",
                        help="what must not come back: styles, effects or libraries, for example glassmorphism,parallax,gsap (surer than a \"no\" in the brief)")
    parser.add_argument("--framework", type=csv_list, default=[], metavar="LIST",
                        help="project framework(s), for example react, nextjs, vue; framework-agnostic patterns (css, gsap, three ...) always qualify")
    parser.add_argument("--max-gpu", choices=["none", "low", "medium", "high"], help="exclude patterns above this GPU intensity (unknown counts as medium)")
    parser.add_argument("--reduced-motion-safe", action="store_true", help="only patterns without motion or with a reduced-motion alternative")
    parser.add_argument("--no-webgl", action="store_true", help="exclude WebGL/3D patterns (CSS and SVG routes stay available)")
    parser.add_argument("--allowed-deps", type=csv_list, default=None, metavar="LIST",
                        help="comma-separated packages you may add, or one of none|existing|minimal|any")
    parser.add_argument("--limit", type=int, default=3, metavar="N", help="implementation patterns to return (default 3)")
    parser.add_argument("--project", metavar="DIR", help="project directory for .design-sensei.yaml and package.json (default: current directory)")
    parser.add_argument("--explain", action="store_true", help="show why each style and pattern was chosen (--json always has `why`)")
    compact.add_detail_option(parser)
    parser.add_argument("--json", action="store_true")
    add_global_options(parser)
    parser.set_defaults(func=lambda a: run_with_layout(a, cmd_recommend))


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="recommend.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_arguments(parser)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
