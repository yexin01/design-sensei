"""A recommendation as text, in three lengths."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

from .. import compact, retrieval
from ..textutil import truncate
from .advice import CSS_ONLY_ACTION, GPU_HEAVY, NO_MATCH_HINT

ECHO_LIMIT = 80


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
        lines.append("%d. %s | %s | reuse %s | gpu %s | deps %s" % (i, p["id"], p["title"], retrieval.reuse_text(p), p["gpu_intensity"], _deps_text(p)))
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
    seen_docs: Dict[str, int] = {}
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
