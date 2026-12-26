"""Design styles ranked for a brief: evidence for each one, reasons against it, and the pair that is recommended."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from .. import knowledge, retrieval
from ..brief import Intent
from ..brief_words import EFFECT_WORDS
from ..textutil import STOPWORDS, tokenize, truncate, unique
from .settings import DIALS
from .words import GENERIC_TOKENS, STYLE_CATEGORY, headline_words, ruled_out_by

# A style's ``fit.context_names`` are everyday words: they name the style only next to one of the context words, after one
# as a label ("style: swiss"), or shortly before a piece of interface they would dress ("glass card", "glass video player
# controls"). Otherwise they are no evidence at all ("a flat in London", "glass vases").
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
MOOD_MISS_PENALTY = 3.0  # the brief states a mood and the style lists none of them: a domain match alone should not carry it
SCHEME_WORDS = frozenset(["dark", "light"])
EVIDENCE_SURFACES = ("3d", "story", "docs")  # surfaces that describe the art direction itself, so they justify a style
SUPPORT_LINE_RE = re.compile(r"^\s*[-*]\s*Supporting influences that work:\s*(.+)$", re.MULTILINE)
AVOID_SPLIT_RE = re.compile(r"\b(?:[Aa]void|[Dd]o not mix|[Dd]on't mix)\b")


def is_3d_bound_style(p: Mapping[str, Any]) -> bool:
    """Styles whose note is built on a GPU scene (gpu high or react-three-fiber); the others have a CSS route."""
    return retrieval.gpu_of(p) == "high" or "r3f" in (p.get("frameworks") or [])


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
        return (-round(self.score, 3), -self.domain_points, sum(motion), retrieval.GPU_ORDER.get(retrieval.gpu_of(self.style), 2), sum(variance), self.order)


def style_names(style: Mapping[str, Any]) -> List[Tuple[Tuple[str, ...], bool]]:
    """[(name as tokens, whether it needs a context word)]: the slug, ``fit.names`` and ``fit.context_names``."""
    fit = style.get("fit") or {}

    def phrase(name: str) -> Tuple[str, ...]:
        return tuple(t for t in tokenize(name) if t not in STOPWORDS)

    weak = {phrase(n) for n in fit.get("context_names") or []}
    names = [style_slug(style).replace("-", " ")] + list(fit.get("names") or []) + list(fit.get("context_names") or [])
    return [(p, p in weak) for p in dict.fromkeys(phrase(n) for n in names) if p]


def other_names(styles: Sequence[Mapping[str, Any]]) -> Dict[Tuple[str, ...], List[Tuple[str, ...]]]:
    """{name of a style: its other names}, without the everyday words among them: "glassmorphism" is also "frosted glass" and "glass"."""
    families = [[name for name, everyday in style_names(style) if not everyday or set(name) <= EFFECT_WORDS] for style in styles]
    return {name: [other for other in family if other != name] for family in families for name in family}


def named_styles(styles: Sequence[Mapping[str, Any]], words: Sequence[str], refused: Sequence[Tuple[str, ...]] = ()) -> Dict[str, str]:
    """{style id: matched name} in ``words`` (the brief in order, refused words blanked). The longest name wins its words
    ("neo brutalism" is not also "brutalism"). A style with a ``refused`` name is not asked for by another of its names."""
    names = {style["id"]: style_names(style) for style in styles}
    phrases = sorted(((phrase, weak, sid) for sid, called in names.items() if not {name for name, _ in called} & set(refused) for phrase, weak in called),
                     key=lambda x: (-len(x[0]), x[0], x[2]))
    used = {}  # type: Dict[int, Tuple[str, ...]]
    out = {}  # type: Dict[str, str]
    for phrase, weak, sid in phrases:
        for i in range(len(words) - len(phrase) + 1):
            end = i + len(phrase)
            if tuple(words[i:end]) != phrase or any(used.get(k, phrase) != phrase for k in range(i, end)):
                continue
            beside = {words[i - 1] if i else "", words[end] if end < len(words) else ""}
            if i > 1 and words[i - 1] == "," and (i == 2 or words[i - 3] in (",", ".")):
                beside.add(words[i - 2])  # "style: swiss"
            pieces = next((words[end:end + k] for k in range(3) if words[end + k:end + k + 1] in ([","], ["."])), words[end:end + 3])
            if weak and not (STYLE_CONTEXT_WORDS & beside or STYLED_PIECES & set(pieces)):
                continue
            used.update((k, phrase) for k in range(i, end))
            out.setdefault(sid, " ".join(phrase))
    return out


def ordinary_words(named: Mapping[str, str], styles: Sequence[Mapping[str, Any]]) -> frozenset:
    """Everyday words that name a style elsewhere but none here ("a flat in London", "glass vases"): they are no evidence
    for a style or for a decorative effect. Other patterns may still use them ("japanese localisation")."""
    ordinary = {t for style in styles for phrase, weak in style_names(style) if weak for t in phrase}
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
        synonyms = [t for syn in retrieval.SYNONYMS.get(token, []) for t in tokenize(syn)]
        if token in strong:
            points, hit = TAG_POINTS, token
        elif token in weak:
            points, hit = USE_CASE_POINTS, token
        else:
            hit = next((t for t in synonyms if t in strong), "")
            points = TAG_POINTS * retrieval.SYNONYM_WEIGHT if hit else 0.0
        if not points:
            continue
        cand.tag_hit = cand.tag_hit or (hit in strong and token not in explained)
        points /= 1.0 + 0.15 * (frequency.get(hit, 1) - 1)
        total += points * (EXPLAINED_FACTOR if token in explained else 1.0)
        hits.append(token)
    if total:
        # "dark" alone is a colour scheme, not a direction: it counts as evidence only for a style that fits something else too
        cand.add(total, "words:%s" % ",".join(hits), bool(set(hits) - SCHEME_WORDS) or cand.score > 0)


def _refused_as(style: Mapping[str, Any], intent: Intent, unclear: bool) -> Optional[str]:
    """The refused thing that this style is, by its id, tags or one of its names; None: it is not refused."""
    refused = intent.negated_phrases + (intent.unclear if unclear else [])
    return ruled_out_by(style, intent, unclear) or next((" ".join(name) for name, _ in style_names(style) if name in refused), None)


def _block_reason(cand: Candidate, intent: Intent, settings: Mapping[str, Any]) -> Optional[str]:
    """Why a style must not be recommended for this request (None = it may)."""
    style, fit = cand.style, cand.style.get("fit") or {}
    acc = style.get("accessibility") or {}
    motion = acc.get("motion", "none")
    named_out = _refused_as(style, intent, unclear=not cand.named)  # asked for in one place: what another place mentions does not count
    if named_out:
        return "the brief rules out %s" % named_out
    if (settings["no_webgl"] or settings["max_gpu"] in ("none", "low", "medium")) and is_3d_bound_style(style):
        return "needs WebGL/3D"
    if "low-power" in intent.constraints and retrieval.gpu_of(style) == "high" and not cand.named:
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
    if intent.restrained and retrieval.gpu_of(style) == "high":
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
    if intent.restrained and retrieval.gpu_of(style) == "medium":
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
        "reuse": style.get("reuse"), "gpu_intensity": retrieval.gpu_of(style), "motion": acc.get("motion"),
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
    refused = {style_slug(p) for p in universe if p["category"] == STYLE_CATEGORY and _refused_as(p, intent, unclear=True)} - {style_slug(first.style)}
    cache = {}  # type: Dict[str, Tuple[List[str], List[str]]]

    def hints(style: Mapping[str, Any]) -> Tuple[List[str], List[str]]:
        if style["id"] not in cache:
            pairs, avoid = parse_style_hints(style, known_slugs)
            cache[style["id"]] = ([slug for slug in pairs if slug not in refused], avoid)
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
