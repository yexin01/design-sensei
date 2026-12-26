"""What a request asks for besides the brief: options, project configuration and the packages already installed."""

from __future__ import annotations

import difflib
import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from .. import catalog, compact, config as ds_config, frameworks as fw
from ..brief import Intent
from ..brief_words import WEBGL_WORDS
from ..paths import Layout
from ..textutil import normalize_framework, tokenize, unique
from .words import is_made_with

DIALS = (("design_variance", "variance"), ("motion_intensity", "motion"), ("visual_density", "density"))
DEPENDENCY_KEYWORDS = ("none", "existing", "minimal", "any")
PACKAGE_FRAMEWORKS = {"react": "react", "next": "react", "vue": "vue", "nuxt": "vue", "svelte": "svelte", "@sveltejs/kit": "svelte"}
MINIMAL_NEW_DEPENDENCIES = 1  # `minimal` tolerates one package the project does not already have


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
    drawn = [w for w in intent.wants if w in WEBGL_WORDS - {"3d"} or w == "three js"] if opts.no_webgl else []  # CSS can turn things in 3D as well
    if drawn:
        notes.append("the brief asks for %s, but --no-webgl is set; the option wins" % " and ".join(drawn))
        intent.wants = [w for w in intent.wants if w not in drawn]
    overruled |= {"low-power"} if opts.max_gpu else set()
    intent.constraints = [c for c in intent.constraints if c not in overruled]
    asked = {"dependencies": [name for name in opts.frameworks + (opts.allowed_deps or []) if name not in DEPENDENCY_KEYWORDS]}
    wins = {p for p in intent.negated_phrases + intent.unclear if is_made_with(asked, " ".join(p)) or "no-js" in overruled and set(p) <= {"js", "javascript"}}
    intent.negated_phrases = [p for p in intent.negated_phrases if p not in wins]  # "no gsap" with --allowed-deps gsap, but embla-carousel-react asks for no carousel
    intent.negated = [w for w in intent.negated if not any(w in p for p in wins) or any(w in p for p in intent.negated_phrases)]
    intent.ruled_out = [name for name in intent.ruled_out if tuple(tokenize(name, short=True)) not in wins]
    intent.unread_refusals = [p for p in intent.unread_refusals if p not in wins]
    intent.unclear = [p for p in intent.unclear if p not in wins]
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
    in_a_style = {word for name in intent.styles.values() for word in tokenize(name, short=True)}
    wants = [name for name in intent.wants if name not in in_a_style]
    if wants:
        out.append("wants %s (brief)" % compact.capped(wants, 6))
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
