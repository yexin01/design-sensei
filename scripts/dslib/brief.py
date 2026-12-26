"""Read a design brief: what it is about, what it refuses, and how much motion or 3D it wants.

English only, rules only, deterministic. ``dslib/brief_words.py`` holds the vocabulary, ``dslib/brief_text.py`` makes the text
ready, ``dslib/brief_negators.py``, ``brief_refusals.py`` and ``brief_mentions.py`` find what is refused or left unclear, and this
module turns what is left into canonical terms.
"""

from __future__ import annotations

import re
from types import MappingProxyType
from typing import AbstractSet, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from dslib.brief_refusals import Reader
from dslib.brief_stream import occurrences
from dslib.brief_text import without_company_names, without_long_gaps, word_stream
from dslib.brief_words import (A_CHECK, ANY_MOTION, ASKS_TO, AUDIENCE_SURFACES, DOMAIN_SURFACES, EFFECT_WORDS, FRAMER_MOTION, FRAMEWORK_WORDS, FRAMEWORKS, GOES_ON_AS_A_REVIEW, KINDS,
                               LIBRARY_WORDS, MASKS, MORE_THAN_THERE_ARE, MOTION_KINDS, MOTION_WORDS, OVERTONES, PAGE_WORDS, PROCESS_PHRASES, PROCESS_SIGNS, PROCESS_VERBS, SAID_OF_A_REVIEW, TRADE_WORDS, VOCABULARY, WEBGL_WORDS, Phrase)
from dslib.textutil import STOPWORDS, is_word, tokenize, unique


# ---------------------------------------------------------------------------
# motion, frameworks, out of scope
# ---------------------------------------------------------------------------

_LESS = frozenset("less minimal minimum minimise minimize reduce reduced reducing subtle little limited gentle slight modest restrained few fewer hardly barely sparing occasional".split())
_MORE = frozenset("lot rich heavy bold big full plenty highly".split())
_KEPT_LOW = _LESS | {"low", "sparingly", "calm", "slow"}  # after the motion: "motion: low", "keep animations subtle"
_AMOUNT = frozenset(", is are be should must kept used stay very really fairly quite pretty to level amount intensity a the at yes".split())
_FOLLOWS_REDUCED = frozenset("respect prefer support honor honour handle".split())
_PRECEDES_REDUCED = frozenset("fallback alternative support option mode variant version preference setting user people friendly safe compliant".split())
_STATIC_AFTER = frozenset("page design layout visual version only".split())
_STATIC_BEFORE = frozenset("completely fully entirely totally purely keep it be".split())
_STILL_BEFORE = frozenset("stay keep be stand remain completely perfectly absolutely everything it".split())
_NO_SCRIPT = frozenset([("javascript",), ("js",)])
# conditions that motion can harm: no moving effects (the first set), or only subtle ones
_HARMED = ("vestibular", "epilepsy", "epileptic", "seizure", "photosensitive", "migraine", "dizzy", "dizziness", "nausea", "motion sick", "motion sickness")
_SENSITIVE = ("autistic", "autism", "sensory", "adhd", "dementia")


def refused_motion(phrase: Phrase) -> Optional[str]:
    """How much motion a refused phrase leaves: "none" ("no animations"), "low" ("no silly animations"), or None when it
    refuses no motion or one kind of it only ("no scroll animations")."""
    rest = set(phrase) - MOTION_WORDS - ANY_MOTION
    if not set(phrase) & MOTION_WORDS or rest & (LIBRARY_WORDS | MOTION_KINDS) or phrase == FRAMER_MOTION:
        return None
    return "low" if rest else "none"


def _is_kept_low(after: Sequence[str]) -> bool:
    """Whether the words after a motion word say how much of it: "motion: subtle", "animations should be used sparingly"."""
    rest = [w for i, w in enumerate(after) if not set(after[:i + 1]) <= _AMOUNT]
    return rest[:1] != [] and rest[0] in _KEPT_LOW and (rest[1:2] or ["."])[0] in (",", ".", "and", "or", "please", "enough")


def _motion(words: Sequence[str], refused: Sequence[Phrase], softened: Sequence[Phrase]) -> Tuple[Optional[str], bool, List[str], bool]:
    """(level none | low | high | None, reduced-motion support asked for, health words that set the level,
    whether the brief both refuses motion and asks for more of it)."""
    text = " %s " % " ".join(words)
    harmed, sensitive = ([w for w in group if " %s " % w in text] for group in (_HARMED, _SENSITIVE))
    limits = {refused_motion(phrase) for phrase in refused}
    low, high, reduced = any(MOTION_WORDS & set(phrase) for phrase in softened) or "low" in limits or bool(sensitive), False, False
    none = bool(harmed) or "motionless" in words or "none" in limits
    named = -1  # where motion is spoken of last: "animations? A few subtle ones"
    for i, word in enumerate(words):
        before, after = list(words[max(i - 3, 0):i]), list(words[i + 1:i + 5])
        named = i if word in MOTION_WORDS else -1 if word in EFFECT_WORDS else named
        if word == "static" and (after[:1] and after[0] in _STATIC_AFTER or before[-1:] and before[-1] in _STATIC_BEFORE):
            none = none or after[:1] not in (["site"], ["html"]) and not {"boring", "dull", "than", "instead", "not", "bland"} & set(before)
        if word == "still" and before[-1:] and before[-1] in _STILL_BEFORE and (after[:1] or ["."])[0] in (",", ".", "please", "and"):
            none = True  # "everything should stay still"
        if word not in MOTION_WORDS and not (word in ("one", "them") and named >= 0 and i - named < 12):
            continue
        near = [w for w in before if w not in (",", ".", "of", "the", "on", "in")][-2:]
        if "reduced" in near and (_FOLLOWS_REDUCED & set(before) or _PRECEDES_REDUCED & set(after[:2])):
            reduced = True
        elif _LESS & set(near) or "minimum" in after or ("tone" in before and "down" in before + after) or _is_kept_low(words[i + 1:i + 8]):
            low = True
        elif _MORE & set(near):
            high = True
    return "none" if none else "low" if low else "high" if high else None, reduced, harmed + sensitive, none and high


_VERB_SUBJECTS = frozenset("user customer people visitor shopper they we you it how".split())
_VERB_AFTER = frozenset("to when as on quickly fast well badly positively negatively immediately instantly differently strongly emotionally".split())
_TECH_BEFORE = frozenset("use using with in built write written our plain stack and or plus prefer migrate port via framework".split())
_TECH_AFTER = frozenset("app application project site website component frontend spa codebase code library version router hook based page widget template "
                        "typescript ts js 3d ui and".split())
_MIGRATE = frozenset("migrate migrating switch switching move moving port convert rewrite".split())
_VANILLA = tuple(tuple(v.split()) for v in "vanilla js|vanilla javascript|plain html|plain css|plain javascript|plain js".split("|"))


def _frameworks(reader: Reader) -> List[str]:
    """UI frameworks asked for, in order; ``["javascript"]`` when the brief asks for none ("vanilla", "no react")."""
    at, kept = reader.at, reader.kept
    named, targets, vanilla = [], [], False  # type: List[str], List[str], bool
    surfaces = {p[0] for _, p in VOCABULARY["surfaces"]}
    food = bool({p[0] for domain, p in VOCABULARY["domains"] if domain == "food" and len(p) == 1} & set(kept)) or ("ice", "cream") in zip(kept, kept[1:])
    moving = False  # "migrate", "switch" ... earlier in this clause
    for i, word in enumerate(reader.stream):
        moving = word not in (",", ".") and (moving or word in _MIGRATE)
        target = moving and at(i - 1) == "to"
        for size in (2, 1):
            key = tuple(reader.stream[i:i + size])
            before, after = at(i - 1), at(i + size)
            if key in _VANILLA or key == ("vanilla",) and not food and ("only" in (before, after) or before in _TECH_BEFORE and after in (",", ".")):
                vanilla = True
            name = FRAMEWORKS.get(key)
            if not name:
                continue
            if not kept[i]:
                vanilla = vanilla or name == "react" and key in reader.refused
                break
            if name == "react":  # also a verb
                wanted = before not in _VERB_SUBJECTS | {"from"} and after not in _VERB_AFTER and (before != "to" or target)
            elif name in ("svelte", "angular") and key != ("sveltekit",):  # also ordinary adjectives
                moods = {p[0] for _, p in VOCABULARY["moods"]}
                own_item = before in (",", ".") and after in (",", ".") and not {at(i - 2), at(i + size + 1)} & moods
                wanted = target or before in _TECH_BEFORE or after in _TECH_AFTER or own_item or (name == "svelte" and after in surfaces)
            else:
                wanted = before != "from"
            if wanted:
                named.append(name)
                targets += [name] if target else []
            break
    return unique(targets or named) or (["javascript"] if vanilla or any("framework" in p for p in reader.refused) else [])


# A web catalog cannot serve these, when they are the thing asked for: "an email for our sale", but not "a page with an email form".
_EMAIL_KIND = (r"(?:an?|the|our|my|this|new|html|responsive|marketing|newsletter|welcome|onboarding|confirmation|transactional|promotional|promo|receipt|reminder|"
               r"announcement|launch|reset|notification)")
_OUT_OF_SCOPE = tuple((label, re.compile(pattern)) for label, pattern in (
    ("an email", r"\b(?:e ?mail|newsletter) (?:template|campaign|signature|blast|design|layout|sequence)\b|\b(?:in|across|by) (?:\w+ )?e ?mail client\b|\b(?:in|for) outlook\b|\bmjml\b"
                 r"|\b%s (?:(?!by\b|via\b|or\b|and\b|with\b|through\b|per\b|to\b)\w+ ){0,2}?e ?mail\b|^e ?mail (?:for|to|about)\b" % _EMAIL_KIND),
    ("print", r"\bfor print\b|\bpdf template\b|\bprinted (?!circuit)\w+|\bprint (?:design|layout|brochure|flyer|poster|card|material|ready|ad)\b"
              r"|(?<!digital )(?<!online )(?<!virtual )\bbusiness card\b|(?<!frequent )\b(?:flyer|leaflet|billboard|letterpress|letterhead|brochure)\b"
              r"|\bposter (?:for|design)\b|\b(?:an?|our|my|the|event|gig|concert|festival|party) poster$|\b(?:book|album) cover\b|\b(?:packaging|label) design\b"),
    ("slides", r"\bpower ?point\b|\bpptx\b|\bgoogle slide\b|\b(?:slide|pitch|investor|sales) ?deck\b|\bkeynote (?:deck|slide|presentation|template)\b"),
    ("a social media graphic", r"\b(?:instagram|facebook|linkedin|tiktok|social media) (?:post|story|carousel|graphic|banner|ad|template)\b|\byoutube (?:thumbnail|banner)\b"),
    ("a logo", r"\b(?:logo|wordmark|brand mark) (?:design )?for\b|\blogo design\b|^(?:an? |new |our |my |design |create |make )*(?:logo|wordmark|brand mark|brand identity)$"),
    ("Flutter", r"\bflutter (?:app|mobile|widget|project|screen|ui)\b|\b(?:in|with|using) flutter\b|^flutter\b"),
    ("a native app", r"\bswift ?ui\b|\buikit\b|\bjetpack compose\b|\breact native\b|\bxcode\b|\bnative mobile app\b|\b(?:ios|android) (?:app|screen)\b")))
_WEB_WORDS = frozenset("website web site landing homepage marketing".split())
_PART_OF_THE_WEB = _WEB_WORDS | frozenset("page app dashboard form portal screen component section modal popup widget tool inbox editor builder platform saas software service "
                                          "plugin shop store library generator scheduler api provider client printer printing".split())
_LIVELY = MOTION_WORDS | WEBGL_WORDS | EFFECT_WORDS | frozenset("interactive draw drawing morph morphing spin spinning hover liquid reveal effect svg loader loading".split())


def _out_of_scope(words: Sequence[str]) -> Optional[str]:
    text = re.sub(r"[ ,.]+", " ", " ".join(words)).strip()
    for label, pattern in _OUT_OF_SCOPE:
        match = pattern.search(text)
        if not match:
            continue
        if label in ("a native app", "Flutter"):
            web = bool(_WEB_WORDS & set(words))  # "a site for our iOS app" is web work, and so is a "flutter-inspired" one
        else:
            web = bool(_PART_OF_THE_WEB & set(text[:match.start()].split() + text[match.end():].split()[:3]))
        if not web and not (label == "a logo" and _LIVELY & set(words)):  # "a logo that draws itself" is made of web code
            return label
    return None


# ---------------------------------------------------------------------------
# intent
# ---------------------------------------------------------------------------

_I_AM = (("i", "am"), ("i", "m"), ("i", "work", "as"), ("we", "are"), ("we", "re"))
_MOVING_EFFECTS = frozenset("parallax autoplay confetti particle".split())
_BUILDERS = frozenset("developer designer freelancer programmer engineer agency studio student copywriter illustrator".split())


class Intent(object):
    """What a brief asks for, in canonical terms. Lists keep the order in which the brief mentions them."""

    def __init__(self) -> None:
        self.domains = []  # type: List[str]
        self.main_domains = []  # type: List[str]  # what the thing is: the first mention and its neighbours; the rest are asides
        self.moods = []  # type: List[str]
        self.audiences = []  # type: List[str]
        self.surfaces = []  # type: List[str]
        self.constraints = []  # type: List[str]
        self.negated = []  # type: List[str]
        self.negated_terms = []  # type: List[str]
        self.negated_phrases = []  # type: List[Phrase]  # what was ruled out, a multi-word name kept together
        self.negated_mixes = []  # type: List[List[Set[str]]]  # surfaces ruled out only where they meet ("no scroll animations")
        self.lessened_terms = []  # type: List[str]  # moods the brief wants less of ("not too corporate"): a point against, not a veto
        self.lessened = []  # type: List[str]  # the words it used for them
        self.ruled_out = []  # type: List[str]  # the ones worth saying back: known things that no other line states
        self.unread_refusals = []  # type: List[Phrase]  # refused, but not a word of the vocabulary: nothing filters by them
        self.wants = []  # type: List[str]  # effects and packages that count as asked for, to be said back
        self.unclear = []  # type: List[Phrase]  # mentioned without being asked for: left out like a refused thing, and said back
        self.avoid = []  # type: List[str]  # refused outside the brief (``--avoid``)
        self.tokens = []  # type: List[str]
        self.styles = {}  # type: Dict[str, str]  # style id -> the name the brief used; both fields are filled in by recommend, which has the catalog
        self.ordinary = frozenset()  # type: frozenset  # words the catalog knows as style names, used here as everyday words
        self.stream = []  # type: List[str]  # the words with their boundaries, refused ones blanked
        self.words = {}  # type: Dict[str, List[str]]  # canonical term -> the words of the brief that meant it
        self.frameworks = []  # type: List[str]
        self.motion = None  # type: Optional[str]  # none | low | high
        self.reduced_motion = False  # asks for reduced-motion support
        self.health = []  # type: List[str]
        self.conflict = False  # motion both refused and asked for: the refusal stands, and the reader is told
        self.dependencies = None  # type: Optional[str]  # none | existing
        self.asks_webgl = False
        self.mentions_webgl = False  # nothing says "no WebGL", but nothing asks for it either: no pattern that needs it is offered
        self.out_of_scope = None  # type: Optional[str]

    def matched(self, *kinds: str) -> set:
        """The brief tokens that were understood as one of the given kinds of term."""
        return {t for kind in kinds for term in getattr(self, kind) for phrase in self.words.get(term, ()) for t in phrase.split()}

    @property
    def restrained(self) -> bool:
        """Calm, accessibility-first and similar briefs: intense motion and high GPU load are wrong by default."""
        return bool(set(self.constraints) & {"accessible", "no-motion", "low-motion"} or set(self.domains) & {"healthcare", "government"}
                    or set(self.audiences) & {"older-adults", "children"} or "calm" in self.moods)

    @property
    def process(self) -> bool:
        """The brief asks to review, audit, polish or redesign something."""
        return bool(set(self.words.get("review", ())) & PROCESS_PHRASES)

    def domain_surfaces(self) -> List[str]:
        typical = [s for d in self.main_domains for s in DOMAIN_SURFACES.get(d, ())] or [s for a in self.audiences for s in AUDIENCE_SURFACES.get(a, ())]
        return unique(s for s in typical if s not in self.surfaces and s not in self.negated_terms)

    def surface_order(self) -> Tuple[List[str], List[str]]:
        """(named surfaces, most specific first, the ones among them that only modify the others).

        A process request leads with ``review``. A surface read from a site-type word ("portfolio", "documentation") comes after a
        feature the brief spells out ("page transitions"), and "animated"/"motion" qualifies a surface rather than being one.
        """
        domain_words = self.matched("domains")
        ordered = sorted((s for s in self.surfaces if s != "motion"),
                         key=lambda s: ({t for p in self.words.get(s, ()) for t in p.split()} or {""}) <= domain_words)
        if self.process:
            ordered.sort(key=lambda s: s != "review")
        if "motion" not in self.surfaces:
            return ordered, []
        return ordered + ["motion"], ["motion"] if ordered else []

    def as_dict(self) -> Dict[str, List[str]]:
        return {key: list(getattr(self, key)) for key in ("domains", "moods", "audiences", "surfaces", "constraints", "negated", "frameworks")}


def _find(intent: Intent, kind: str, words: Sequence[str], whole: Sequence[str]) -> List[str]:
    """Canonical terms of one kind, in order of first mention. Longer phrases are looked up in ``whole`` (the words before
    masking): a mask only stops a word counting on its own ("old school" is still a phrase)."""
    hits = sorted((pos, order, canonical, " ".join(phrase)) for order, (canonical, phrase) in enumerate(VOCABULARY[kind])
                  for pos in occurrences(whole if len(phrase) > 1 else words, phrase))
    for _, _, canonical, word in hits:
        known = intent.words.setdefault(canonical, [])
        if word not in known:
            known.append(word)
    return unique(h[2] for h in hits)


def _refused_terms(phrases: Sequence[Phrase]) -> List[str]:
    """Vocabulary terms that were refused as a whole: "stock photos" is a kind of photo, so it refuses no gallery. An effect
    refuses itself and not the place where it is used: "no gradients" allows other backgrounds."""
    out = []  # type: List[str]
    for kind in KINDS[:4]:
        for phrase in phrases:
            if kind == "surfaces" and set(phrase) & EFFECT_WORDS:
                continue
            whole = [c for c, p in VOCABULARY[kind] if p == phrase]
            if not whole and not (kind == "surfaces" and _refused_mix(phrase)):
                singles = [[c for c, p in VOCABULARY[kind] if p == (word,)] for word in phrase]
                whole = [c for found in singles for c in found] if all(singles) else []
            out.extend(whole)
    return unique(out)


def _lessened_terms(phrases: Sequence[Phrase]) -> List[str]:
    """The moods behind words that only colour them: "less corporate" or "no boring corporate look" is not "not trustworthy"."""
    subjects = {p for _, p in VOCABULARY["domains"]}
    return unique(mood for phrase in phrases for word in phrase if (word,) not in subjects for mood, p in VOCABULARY["moods"] if p == (word,))


def _refused_mix(phrase: Phrase) -> List[Set[str]]:
    """The surfaces a phrase refuses only together: "scroll animations" are what scrolls and moves, not all that does either."""
    if any(p == phrase for _, p in VOCABULARY["surfaces"]):
        return []
    parts = [found for found in ({c for c, p in VOCABULARY["surfaces"] if p == (word,)} for word in phrase) if found]
    return parts if len(parts) > 1 and not set.intersection(*parts) else []


def _main_domains(intent: Intent, words: Sequence[str]) -> List[str]:
    """The first domain and those whose words touch it ("furniture shop", "law school")."""
    if not intent.domains:
        return []
    spans = sorted((i, i + len(p), domain) for domain in intent.domains for p in (tuple(w.split()) for w in intent.words[domain]) for i in occurrences(words, p))
    start, end = next(((a, b) for a, b, d in spans if d == intent.domains[0]), (0, 0))
    main = intent.domains[:1]
    for a, b, domain in spans:
        if a <= end and b >= start:
            start, end = min(start, a), max(end, b)
            main.append(domain)
    return unique(main)


def _names_webgl(phrases: Sequence[Phrase]) -> bool:
    return any(set(phrase) & WEBGL_WORDS or phrase == ("three", "js") for phrase in phrases)


def _aimed_at_a_page(reader: Reader, i: int, phrase: Phrase) -> bool:
    """Whether a process word asks to judge or repair a page: "polish our header", "an accessibility audit of the shop", not
    "nail polish", "customer reviews" or "courses that improve your English"."""
    before, after, word = reader.at(i - 1), reader.at(i + len(phrase)), phrase[0]
    if phrase in PROCESS_SIGNS:
        said_before, said_after = PROCESS_SIGNS[phrase]
        return before in said_before or after in said_after
    if phrase[-1] == "launch":
        return bool(A_CHECK & set(reader.stream))
    if word == "qa":
        return after not in ("engineer", "team", "software", "tool", "company", "service", "platform", "lead", "tester")
    if word not in PROCESS_VERBS:
        return True  # "redesign", "restyle", "ready to ship"
    if before in SAID_OF_A_REVIEW and after in GOES_ON_AS_A_REVIEW and not {"that", "who", "which"} & set(reader.stream[max(i - 3, 0):i]):
        return True
    aim = reader.item(i + len(phrase), 8)
    pages = PAGE_WORDS | {p[0] for kind in ("surfaces", "constraints") for _, p in VOCABULARY[kind] if len(p) == 1}
    direct = aim[:1] in (["our"], ["my"], ["this"], ["it"], ["these"], ["what"], []) and (len(aim) < 3 or bool(pages & set(aim)))
    named = aim[:1] and (aim[0] in pages or aim[0] in ("the", "a", "an", "all", "any", "how", "existing", "current") and pages & set(aim))
    return before in ASKS_TO | {",", "."} and bool(direct or named)


def _speakers_job(stream: Sequence[str]) -> List[int]:
    """Where a brief says that its writer builds sites for a living: "I'm a developer and my client is a bakery"."""
    out = []  # type: List[int]
    for i, word in enumerate(stream):
        said = list(stream[max(i - 6, 0):i])
        begin = max((k + 1 for k, w in enumerate(said) if w in (",", ".")), default=0)
        named = [i - len(said) + k + len(p) for p in _I_AM for k in range(begin, len(said)) if said[k:k + len(p)] == list(p)]
        if word in _BUILDERS and named:
            out += range(max(named), i + 1)  # "a freelance designer"
    return out


def extract_intent(brief: str, names: Mapping[Phrase, bool] = MappingProxyType({}), avoid: Sequence[str] = (), packages: AbstractSet[Phrase] = frozenset(),
                   synonyms: Mapping[Phrase, Sequence[Phrase]] = MappingProxyType({})) -> Intent:
    """Map the words of a brief to domains, moods, audiences, surfaces and constraints (pure and deterministic).

    ``names``: the style names a brief can use, tokenized, and whether each is an everyday word too ("glass"); ``packages``:
    names of libraries, tokenized (("gsap",)). ``avoid``: things refused outside the brief; they are taken out of it where it asks for them.
    ``synonyms``: the other names of a style ("frosted glass" for "glassmorphism"); whoever refuses one means them all.
    """
    brief = without_long_gaps(brief)
    reader = Reader(word_stream(without_company_names(brief, names)), names, packages)
    reader.read()
    stream = reader.stream
    written = {reader.refuse_outside(tokenize(thing, short=True)): thing for thing in avoid}
    for thing in list(written):
        for name in synonyms.get(thing, ()):
            reader.take_from_the_brief(name)
    refused = reader.told_apart()
    kept = reader.kept
    intent = Intent()
    intent.stream = kept
    intent.negated = unique(word for phrase in refused for word in phrase)
    exact = [p for p in refused if not OVERTONES & set(p)]
    intent.negated_terms = _refused_terms(exact)
    intent.lessened_terms = [t for t in _lessened_terms(refused + reader.softened) if t not in intent.negated_terms]
    intent.unclear = list(reader.unclear)
    intent.negated_mixes = [mix for mix in map(_refused_mix, refused) if mix]
    known = reader.names | set(FRAMEWORKS) | {("dark",)}
    spelled = {(tokenize(w, short=True) or [""])[0]: w.lower() for w in re.findall(r"[A-Za-z]\w+", brief)}  # a library by its name: "animejs", not its stem
    for p in dict.fromkeys(refused):
        if set(p) & (WEBGL_WORDS | LIBRARY_WORDS) or p in _NO_SCRIPT | {("three", "js")} or refused_motion(p):
            pass  # another line says it: "no WebGL", "motion none"
        elif p in known or set(p) & (EFFECT_WORDS | MOTION_WORDS) or p in exact and _refused_terms([p]) or _refused_mix(p):
            intent.ruled_out.append(written.get(p) or " ".join(spelled.get(w, w) if p in packages else w for w in p))
        elif p in reader.qualities:
            continue  # "not boring"
        elif not _lessened_terms([p]):
            intent.unread_refusals.append(p)
        intent.negated_phrases.append(p)
    intent.negated_phrases += [name for p in refused for name in synonyms.get(p, ()) if name not in intent.negated_phrases]
    intent.lessened = unique(w for p in refused + reader.softened for w in p if intent.lessened_terms and _lessened_terms([(w,)]) and not _refused_terms([p] if p in exact else []))
    intent.frameworks = _frameworks(reader)

    meaning = list(kept)  # without the words used in another sense
    for phrase, index in MASKS.items():
        for i in occurrences(stream, phrase):
            meaning[i + index] = ""
    whole = list(kept)
    for phrase in (tuple(p.split()) for p in PROCESS_PHRASES):
        for i in occurrences(stream, phrase):
            if not _aimed_at_a_page(reader, i, phrase):
                whole[i] = meaning[i] = ""
    job = _speakers_job(stream)
    others = [w if i not in job else "" for i, w in enumerate(meaning)]
    if job and any(p for _, p in VOCABULARY["domains"] if occurrences(others, p)):  # the site is about somebody else
        meaning, whole = others, [w if i not in job else "" for i, w in enumerate(whole)]
    domains = _find(intent, "domains", meaning, whole)
    premises = [i for i, t in enumerate(stream) if t == "matter" and reader.at(i + 1) != "js"]  # "performance matters" is not matter.js
    for word, (trades, widgets, signs) in TRADE_WORDS.items():
        if trades & set(domains) and not signs & set(stream):
            premises += [i for i, t in enumerate(stream) if t == word and (not i or stream[i - 1] not in widgets)]
    for i in premises:
        meaning[i] = ""
    intent.tokens = [t for i, t in enumerate(kept) if is_word(t) and t not in STOPWORDS and i not in premises]
    surface_words = {p[0] for _, p in VOCABULARY["surfaces"]}
    # "photo" or "portfolio" also name a part of a page, so another domain says better what the thing is ("documentation site" does name it)
    the_thing = {stream[i - 1] for i, t in enumerate(stream) if i and t in ("site", "website")}
    intent.domains = sorted(domains, key=lambda d: all(set(w.split()) <= surface_words - the_thing for w in intent.words[d]))
    intent.main_domains = _main_domains(intent, meaning)
    for kind in ("moods", "audiences", "surfaces"):
        setattr(intent, kind, [t for t in _find(intent, kind, meaning, whole) if t not in intent.negated_terms + intent.lessened_terms])
    pieces = {p[-1] for p in refused if len(p) == 2 and p[0] in EFFECT_WORDS}  # "no gradient backgrounds, gradient text is fine"
    intent.surfaces = [s for s in intent.surfaces if s not in pieces or s in kept]

    constraints = _find(intent, "constraints", kept, kept)
    unclear_motion = [p for p in reader.unclear if set(p) & MOTION_WORDS and p != FRAMER_MOTION]
    intent.motion, intent.reduced_motion, intent.health, intent.conflict = _motion(kept, reader.refused, reader.softened + unclear_motion)
    if intent.motion == "none":  # "motion sickness": the word is the harm, not a piece to build
        intent.surfaces = [s for s in intent.surfaces if s != "motion"]
    for applies, constraint in ((intent.motion == "none", "no-motion"), (intent.motion == "low", "low-motion"),
                                (_names_webgl(reader.refused), "no-webgl"),
                                (any(WEBGL_WORDS & set(p) for p in reader.softened), "low-power"),  # "no heavy 3d": keep the GPU load down
                                (_NO_SCRIPT & set(reader.refused), "no-js"),
                                (intent.health or "government" in domains or "older-adults" in intent.audiences, "accessible")):
        if applies:
            constraints.append(constraint)
    intent.constraints = unique(constraints)
    effects = EFFECT_WORDS | WEBGL_WORDS | {"dark", "animation"} | {p[0] for p in packages if len(p) == 1} - FRAMEWORK_WORDS
    if intent.motion:  # "motion low" says it
        effects -= {"animation"}
    if "no-webgl" in intent.constraints:
        effects -= WEBGL_WORDS
    said = [" ".join(w or "" for w in kept[i:i + 2]) if kept[i:i + 2] == ["three", "js"] else w for i, w in enumerate(kept)]
    intent.wants = unique(spelled.get(w, w) if (w,) in packages else w for i, w in enumerate(said) if (w in effects or w == "three js" and "webgl" in effects) and i not in premises)
    if intent.motion == "none" and _MOVING_EFFECTS & set(intent.wants):  # "parallax, no motion": the refusal stands
        intent.wants = [w for w in intent.wants if w not in _MOVING_EFFECTS]
        intent.conflict = True
    libraries = [p for p in reader.refused if set(p) & LIBRARY_WORDS]
    if libraries:
        intent.dependencies = "existing" if any(MORE_THAN_THERE_ARE & set(p) for p in libraries) else "none"
    intent.asks_webgl = "no-webgl" not in intent.constraints and bool(set(kept) & (WEBGL_WORDS - {"3d", "glb", "gltf"}) or occurrences(kept, ("three", "js")))
    intent.mentions_webgl = _names_webgl(reader.unclear) and not intent.asks_webgl
    intent.out_of_scope = _out_of_scope(kept)
    return intent
