"""What to say about the chosen styles and patterns: licences, a lighter fallback, the next steps and notes."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

from .. import catalog, compact, config as ds_config, retrieval
from ..brief import Intent
from .patterns import pattern_surfaces
from .settings import DependencyPolicy
from .styles import pick_styles
from .words import split_words

NON_FALLBACK_CATEGORIES = ("workflow",)
GPU_HEAVY = ("medium", "high", "unknown")  # unknown counts as medium, as in `search --max-gpu`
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
NO_MATCH_HINT = 'add the audience and mood (for example "calm, trustworthy, for patients")'
RELEVANCE_FLOOR = 0.2  # a fallback alternative must score at least this share of the top pattern
CSS_ONLY_ACTION = ("no catalog alternative with gpu none/low and allowed dependencies matched, so build a CSS-only version "
                   "(custom properties, transitions, transforms, gradients, SVG) from the project's own components, adding no packages")
FALLBACK_BOILERPLATE = "ship the heavy version only as progressive enhancement with a static fallback and a prefers-reduced-motion path"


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
        if cand["id"] == top["id"] or cand["score"] < floor or cand["category"] in NON_FALLBACK_CATEGORIES or "review" in surfaces or retrieval.gpu_of(cand) in GPU_HEAVY or policy.outside(deps):
            continue
        # prefer a stand-in for the same thing: shared words first, then a shared surface, then the cheapest
        same = (not cand.get("words", set()) & original.get("words", set()), not set(surfaces) & set(pattern_surfaces(original)) if original else True)
        key = same + (retrieval.GPU_ORDER.get(retrieval.gpu_of(cand), 2), len(deps), -cand["score"], cand["id"])
        if best_key is None or key < best_key:
            best, best_key = cand, key
    alternative = None
    if best is not None:
        deps = list(best.get("dependencies") or [])
        alternative = {"id": best["id"], "title": best["title"], "score": best["score"], "gpu_intensity": retrieval.gpu_of(best), "dependencies": deps, "reuse": best["reuse"],
                       "knowledge_doc_path": best.get("knowledge_doc_path"), "recipe_path": best.get("recipe_path")}
        action = "use `%s` instead (gpu %s, %s, reuse %s)" % (best["id"], retrieval.gpu_of(best), "no dependencies" if not deps else "needs " + ", ".join(deps), best["reuse"])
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


def dial_notes(universe: Sequence[Mapping[str, Any]], intent: Intent, settings: Mapping[str, Any], styles: Mapping[str, Any],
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


def over_limit_notes(universe: Sequence[Mapping[str, Any]], styles: Mapping[str, Any], settings: Mapping[str, Any]) -> List[str]:
    """Styles with a CSS route stay when WebGL or GPU load is limited: say which route to take."""
    by_id = {p["id"]: p for p in universe}
    notes = []  # type: List[str]
    for style in (styles.get("primary"), styles.get("supporting")):
        if not style:
            continue
        gpu, limit = style["gpu_intensity"], settings["max_gpu"]
        if settings["no_webgl"] and retrieval.uses_webgl(by_id[style["id"]]) or limit and retrieval.GPU_ORDER.get(gpu, 2) > retrieval.GPU_ORDER[limit]:
            notes.append("%s is listed as gpu %s: build it with the CSS route in its note%s" % (style["id"], gpu, ", not WebGL" if settings["no_webgl"] else ""))
    return notes
