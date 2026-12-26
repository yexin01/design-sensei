"""The recommendation behind ``design-sensei recommend``: one style, a few patterns and what to watch, for a design brief.

``settings`` reads what is asked for besides the brief, ``words`` what a brief says about a catalog entry; ``styles`` and
``patterns`` rank; ``advice`` adds licences, a fallback, next steps and notes; ``render`` prints the result.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from .. import catalog, compact, frameworks as fw, retrieval
from ..brief import Intent, extract_intent
from ..paths import Layout
from ..textutil import has_non_ascii_word
from .advice import NO_MATCH_HINT, dial_notes, fallback_for, license_gate, next_steps, over_limit_notes, why_no_patterns
from .patterns import Ranked, pattern_view, possible, rank_patterns
from .render import render_text
from .settings import DependencyPolicy, Options, options_win, resolve_settings, understood
from .styles import named_styles, ordinary_words, other_names, pick_styles, style_names
from .words import STYLE_CATEGORY, is_ruled_out, package_names

MAX_BRIEF_CHARS = 10000  # a longer brief is a pasted document: reading all of it takes seconds and changes little
RESTRAINT_NOTE = "calm/accessibility brief: intense motion, high-GPU and cursor effects are left out"
GENERIC_NOTE = ("most of this brief is outside the catalog vocabulary, so patterns that fit only a generic word such as \"hero\" are left out; "
                "name what to build, or use `design-sensei search`")
GENERIC_ONLY_NOTE = ("no patterns: \"landing page\" or \"hero\" alone could be anything. Add one detail: what it is for (\"for a dentist\") "
                     "or a part it needs (form, gallery, pricing, navigation)")
OUT_OF_SCOPE_NOTE = "out of scope: the brief asks for %s; the patterns here are parts of web pages, so none are listed"
UNCLEAR_NOTE = ("the brief mentions %(names)s without clearly asking for it, so it is left out: if it is wanted, say \"with %(first)s\"; "
                "if not, pass --avoid \"%(names)s\"")
UNREAD_REFUSAL_NOTE = "also refused, but nothing in the catalog is sorted by it, so check it yourself: %s"


def _framework_notes(entries: List[retrieval.Entry], shown: List[Dict[str, Any]], settings: Mapping[str, Any], intent: Intent) -> List[str]:
    """What the wanted framework did to the list of patterns."""
    wanted = settings["frameworks"]
    remedy = {"option": "rerun without --framework", "package.json": "pass --framework"}.get(settings["origins"].get("framework"), "pass --framework react")
    notes = []  # type: List[str]
    if wanted and not shown and not intent.out_of_scope:
        notes.append("no implementation pattern matched framework %s; %s and adapt a React or vanilla pattern" % (", ".join(wanted), remedy))
    notes += ["unknown framework %s" % name for name in fw.unknown(wanted, [f for e in entries for f in e.payload.get("frameworks") or []])]
    other = set(wanted) - fw.AGNOSTIC - fw.REACT_FAMILY
    if other and shown and not any(fw.fit(p["frameworks"], wanted)[1] for p in shown):
        notes.append("nothing listed is made for %s, only framework-free patterns; to see React ones to adapt, %s" % (", ".join(sorted(other)), remedy))
    return notes


def recommend(layout: Layout, brief: str, opts: Optional[Options] = None) -> Dict[str, Any]:
    """Build the recommendation as a JSON-serialisable dict (no printing, no network)."""
    opts = opts or Options()
    read = brief[:MAX_BRIEF_CHARS]
    sources = catalog.by_id(catalog.load_sources(layout))
    entries = retrieval.pattern_entries(layout, sources)
    left_out = [e.key for e in entries if e.key in opts.avoid and e.payload["category"] != STYLE_CATEGORY]  # one entry by its id, not all that shares its words
    entries = [e for e in entries if e.key not in left_out]
    styles_in_catalog = [e.payload for e in entries if e.payload["category"] == STYLE_CATEGORY]
    names = {name: everyday for s in styles_in_catalog for name, everyday in style_names(s)}
    intent = extract_intent(read, names, [a for a in opts.avoid if a not in left_out], package_names(e.payload for e in entries), other_names(styles_in_catalog))
    intent.ruled_out += left_out
    intent.avoid = list(opts.avoid)
    intent.styles = named_styles(styles_in_catalog, intent.stream, intent.negated_phrases)
    intent.ordinary = ordinary_words(intent.styles, styles_in_catalog)
    overruled = options_win(intent, opts)
    settings = resolve_settings(layout, opts, intent)
    policy = DependencyPolicy(settings["allowed_dependencies"], settings["project_dependencies"])
    universe = possible(layout, entries, sources, settings)
    styles = pick_styles(universe, intent, settings)
    ranked = Ranked([], [], False, []) if intent.out_of_scope else rank_patterns(layout, entries, sources, intent, settings, styles, opts.limit)
    shown = [pattern_view(layout, p, sources, policy) for p in ranked.patterns[: opts.limit]]
    notes = overruled + list(settings["notes"]) + policy.doubts() + styles.pop("warnings") + dial_notes(universe, intent, settings, styles, ranked.held_back)
    if intent.unclear:
        unclear = [" ".join(p) for p in intent.unclear]
        notes.append(UNCLEAR_NOTE % {"names": ", ".join(unclear), "first": unclear[0]})
    unread = [" ".join(p) for p in intent.unread_refusals if not any(is_ruled_out(e.payload, p) for e in entries)]
    intent.ruled_out += [" ".join(p) for p in intent.unread_refusals if " ".join(p) not in unread]
    if unread:
        notes.append(UNREAD_REFUSAL_NOTE % compact.capped(unread, 6))
    notes += over_limit_notes(universe, styles, settings)
    if intent.restrained:
        notes.append(RESTRAINT_NOTE)
    if ranked.vague or ranked.generic_only:
        notes.append(GENERIC_ONLY_NOTE if ranked.vague else GENERIC_NOTE)
    if len(read) < len(brief):
        notes.append("only the first %d characters of the brief were read" % len(read))
    if has_non_ascii_word(read):
        notes.append("the catalog is written in English; only the English words of the brief were read")
    notes += _framework_notes(entries, shown, settings, intent)
    if intent.out_of_scope:
        notes.append(OUT_OF_SCOPE_NOTE % intent.out_of_scope)
    elif not shown and not ranked.vague:
        hint = "" if styles["primary"] else "; %s, or see `design-sensei search --facets` for the vocabulary" % NO_MATCH_HINT
        notes.append("no matches for patterns: %s%s" % (why_no_patterns(intent, settings), hint))
    fallback = fallback_for(shown[0] if shown else None, ranked.patterns, policy)
    filters = {key: settings[key] for key in ("preferred_frameworks", "max_gpu", "no_webgl", "reduced_motion_safe", "reduced_motion", "allowed_dependencies",
                                              "performance_budget", "source_acquisition_mode", "dials", "origins")}
    return {
        "brief": brief, "intent": intent.as_dict(), "understood": understood(intent, settings), "count": len(shown), "policy": policy.describe(),
        "filters": dict(filters, framework=settings["frameworks"], limit=opts.limit), "style": styles, "patterns": shown,
        "license_gate": license_gate(shown), "fallback": fallback, "notes": notes, "next_steps": next_steps(styles, shown, fallback, settings),
    }


__all__ = ["MAX_BRIEF_CHARS", "Options", "recommend", "render_text"]
