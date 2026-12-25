"""Tiny text helpers: tokenizing for search, the design-brief vocabulary and consistent hashing/formatting."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Dict, Iterable, List, Sequence, Tuple

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_KEEP_SHORT = {"ui", "ux", "3d", "2d", "gl", "ar", "vr", "js", "ts", "r3f", "css", "svg"}
_KEEP_PLURAL = {"news", "saas", "series"}  # words whose trailing "s" is not a plural
_EIGHT_BIT_RE = re.compile(r"(?<![a-z0-9])(8|16)[ -]bit(?![a-z0-9])", re.IGNORECASE)

# Grammatical words: they say nothing about what to look for, so a query made only of them matches nothing.
STOPWORDS = frozenset(
    "a an the for of to in on at by with and or but nor my our your their its is are be as into from that this these those "
    "it we you they me us some very really please should would could can will am was were been has have had do does "
    "how what which who when where why there here than then so if".split()
)


def fold(text: str) -> str:
    """Drop accents so that 'café' and 'cafe' are the same word. Non-Latin scripts are kept as they are."""
    if not text:
        return ""
    try:
        text.encode("ascii")  # nothing to fold in plain ASCII (most of the catalog)
        return text
    except UnicodeEncodeError:
        pass
    decomposed = unicodedata.normalize("NFKD", text)
    kept = []  # type: List[str]
    base_is_ascii = False
    for ch in decomposed:
        if unicodedata.combining(ch):
            if base_is_ascii:
                continue
        else:
            base_is_ascii = ord(ch) < 128
        kept.append(ch)
    return unicodedata.normalize("NFC", "".join(kept))


def stem(token: str) -> str:
    """Very light singularization so 'shaders' matches 'shader' (deterministic, no deps)."""
    if token in _KEEP_PLURAL:
        return token
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 4 and token.endswith("sses"):
        return token[:-2]
    if len(token) > 3 and token.endswith("s") and not token.endswith(("ss", "us", "is")):
        return token[:-1]
    return token


def tokenize(text: str) -> List[str]:
    """Lower-case alphanumeric tokens with light stemming. Camel/kebab/snake case is split."""
    text = _EIGHT_BIT_RE.sub(r"\1bit", fold(text or ""))
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    out = []
    for raw in _TOKEN_RE.findall(text.lower()):
        if len(raw) < 2 and raw not in _KEEP_SHORT:
            continue
        out.append(stem(raw))
    return out


def content_tokens(text: str) -> List[str]:
    """``tokenize`` without grammatical words."""
    return [t for t in tokenize(text) if t not in STOPWORDS]


def has_non_ascii_word(text: str) -> bool:
    """True when the text contains a letter or digit outside ASCII (after accents are removed)."""
    return any(ord(c) > 127 and c.isalnum() for c in fold(text or ""))


# ---------------------------------------------------------------------------
# design-brief vocabulary
# ---------------------------------------------------------------------------
# canonical term -> the words and phrases (separated by "|") that mean it. The canonical terms are the values allowed in
# the `fit` block of a pattern (catalog/schemas/patterns.schema.json); tests keep the two lists in step.

DOMAIN_WORDS = {
    "law": "law|lawyer|legal|attorney|solicitor|barrister|notary|litigation|paralegal",
    "healthcare": "health|healthcare|medical|medicine|clinic|clinical|doctor|physician|hospital|patient|dental|dentist|pharmacy|therapist|therapy|nurse|veterinary|vet|optometrist|optician|physiotherapy|physiotherapist|chiropractor|midwife|orthodontist",
    "wellness": "wellness|wellbeing|yoga|meditation|mindfulness|spa|massage",
    "finance": "finance|financial|fintech|bank|banking|insurance|insurer|investment|investing|investor|wealth|accounting|accountant|tax|mortgage|loan|payment|wallet|budgeting|trading|trader|stock market|brokerage",
    "crypto": "crypto|cryptocurrency|blockchain|bitcoin|ethereum|web3|defi|nft|dao",
    "government": "government|gov|civic|municipal|city council|council|public service|public sector|ministry|citizen|election",
    "education": "education|educational|school|university|college|learning|course|lesson|classroom|teacher|tutoring|academy|elearning|training|edtech",
    "food": "food|restaurant|cafe|coffee|bakery|bar|pub|bistro|diner|dining|recipe|brewery|winery|catering|chef|tea|roaster|farmer|farmers market",
    "hospitality": "hospitality|hotel|resort|inn|ryokan|hostel|travel|tourism|vacation|holiday|guesthouse",
    "events": "event|conference|summit|festival|concert|exhibition|expo|meetup|gala|poster",
    "music": "music|musician|band|album|dj|jazz|record label|nightclub|club|nightlife|concert|festival|podcast|synth|audio",
    "culture": "art|artist|museum|gallery|culture|cultural|theatre|theater|film|cinema|library|heritage",
    "craft": "craft|handmade|handcrafted|ceramic|pottery|artisan|woodworking|maker|stationery|weaving|leatherwork|florist|barber|barbershop|tailor|studio pottery",
    "fashion": "fashion|apparel|clothing|clothes|streetwear|couture|runway|lookbook|sneaker|boutique|skincare|cosmetics|beauty",
    "luxury": "luxury|jewellery|jewelry|watchmaker|watches|fragrance|perfume|yacht|private jet",
    "wedding": "wedding|bride|bridal|engagement|rsvp",
    "gaming": "game|gaming|gamer|esports|arcade|game jam",
    "developer": "developer|devtool|dev tool|developer tool|api|sdk|cli|infrastructure|observability|devops|terminal|coding|programming|open source|database",
    "software": "saas|software|startup|b2b|platform|crm",
    "ai": "ai|artificial intelligence|machine learning|ml|llm|chatbot|copilot",
    "ecommerce": "ecommerce|commerce|shop|store|retail|marketplace|product page|cart|checkout|merch",
    "portfolio": "portfolio|resume|cv|freelancer|personal site|personal website",
    "photography": "photography|photographer|photo",
    "agency": "agency|creative studio|design studio",
    "publishing": "editorial|magazine|blog|news|newspaper|publication|publisher|journalism|journal|newsletter|long form|longform|essay",
    "docs": "documentation|docs|doc site|knowledge base|manual|handbook",
    "architecture": "architecture|architect|interior|real estate|property|realtor|furniture",
    "science": "science|scientific|research|laboratory|lab|biotech",
    "security": "security|cybersecurity|cyber|hacker|infosec",
    "hardware": "hardware|robotics|robot|aerospace|automotive|car|vehicle|ebike|bike|iot|drone|smart home|device",
    "nonprofit": "nonprofit|non profit|charity|ngo|donation|donate|volunteer|community|foundation",
    "nature": "eco|sustainable|sustainability|nature|farm|garden|environmental|botanical",
    "productivity": "productivity|admin|internal tool|back office|internal admin",
}

MOOD_WORDS = {
    "calm": "calm|serene|serenity|peaceful|relaxed|relaxing|soothing|quiet|gentle|tranquil|zen|mindful",
    "trustworthy": "trustworthy|trust|reliable|credible|credibility|professional|serious|conservative|corporate|formal|authoritative|reassuring|dependable|established|sober",
    "friendly": "friendly|approachable|welcoming|inviting",
    "playful": "playful|fun|cheerful|whimsical|quirky|cute|joyful|silly|lighthearted",
    "warm": "warm|cozy|cosy|homely|earthy|rustic",
    "elegant": "elegant|sophisticated|refined|classy|graceful|chic|tasteful",
    "luxurious": "luxury|luxurious|premium|opulent|exclusive|high end|upscale|lavish",
    "romantic": "romantic|romance|dreamy|intimate",
    "bold": "bold|loud|striking|vibrant|energetic|expressive|punchy|colourful|colorful|vivid|psychedelic|trippy|eclectic|neon|adventurous|adventure|daring|athletic|sport|gym|fitness|workout",
    "edgy": "edgy|rebellious|raw|punk|gritty|underground|provocative|dystopian",
    "futuristic": "futuristic|futurism|sci fi|scifi|cutting edge|innovative|high tech|next gen|neon",
    "technical": "technical|technological|engineering|precise|nerdy",
    "retro": "retro|vintage|nostalgic|nostalgia|old school|70s|80s|90s|mid century",
    "minimal": "minimal|minimalist|minimalism|clean|simple|simplicity|uncluttered|understated|whitespace",
    "artistic": "artistic|creative|experimental|avant garde|unconventional|unusual|distinctive|surreal|psychedelic",
    "handmade": "handmade|handcrafted|hand crafted|artisan|artisanal|crafted|organic|tactile|homemade",
    "immersive": "immersive|cinematic|atmospheric|story driven",
}

AUDIENCE_WORDS = {
    "children": "kid|child|children|childrens|toddler|preschool|kindergarten",
    "youth": "teen|teenager|youth|young|gen z|student",
    "developers": "developer|engineer|programmer|devops",
    "older-adults": "senior|seniors|elderly|older adult|older people|retiree",
    "enterprise": "enterprise|b2b|corporate",
    "creators": "creator|designer|maker|artist",
}

SURFACE_WORDS = {
    "hero": "hero|headline|header|landing|landing page|homepage|home page",
    "navigation": "navigation|nav|navbar|menu|sidebar|app shell|dock",
    "form": "form|signup|sign up|login|log in|register|registration|booking|appointment|reservation|checkout|application form|survey|onboarding|contact|rsvp|subscribe",
    "dashboard": "dashboard|admin|console|analytics|monitoring|metrics|kpi|data table|table|control panel|trading",
    "chart": "chart|graph|data visualization|visualisation|visualization|analytics|trading|data story|data storytelling|statistics|stats",
    "pricing": "pricing|price|plan|plans|subscription|tier",
    "product": "product showcase|configurator|viewer|product page|product",
    "gallery": "gallery|portfolio|photo|photography|photographer|lookbook|image|images",
    "cards": "card|cards|grid|bento|tiles",
    "layout": "layout|responsive",
    "typography": "typography|type|headline|lettering|text",
    "story": "story|storytelling|scrollytelling|scroll|narrative|timeline|annual report",
    "transition": "transition|page transition",
    "background": "background|gradient|shader|aurora",
    "button": "button|cta|call to action",
    "cursor": "cursor|pointer|mouse",
    "logo": "logo|wordmark|brand mark",
    "3d": "3d|webgl|three|threejs",
    "theming": "theme|theming|token|design token|dark mode|design system",
    "motion": "animation|animated|motion|transition",
    "docs": "documentation|docs",
    "review": "review|audit|redesign|checklist|workflow|testing|lint",
}

# What a site in this domain usually needs, when the brief names no surface itself.
DOMAIN_SURFACES = {
    "law": ["typography", "layout", "form"], "healthcare": ["form", "layout"], "wellness": ["form", "typography"],
    "finance": ["dashboard", "form"], "crypto": ["chart", "dashboard"], "government": ["form", "layout"], "education": ["cards", "button"],
    "food": ["form", "gallery"], "hospitality": ["form", "gallery"], "events": ["hero", "typography"], "music": ["hero", "gallery"],
    "culture": ["gallery", "typography"], "craft": ["gallery", "typography"], "fashion": ["gallery", "product"], "luxury": ["gallery", "product"],
    "wedding": ["typography", "gallery", "form"], "gaming": ["hero"], "developer": ["theming", "layout"], "software": ["hero", "cards"], "ai": ["hero"],
    "ecommerce": ["product", "cards"], "portfolio": ["gallery", "typography"], "agency": ["gallery", "typography"], "photography": ["gallery"], "publishing": ["typography", "layout"],
    "docs": ["navigation", "layout"], "architecture": ["gallery", "layout"], "science": ["layout"], "security": ["layout"], "hardware": ["product"],
    "nonprofit": ["form", "cards"], "nature": ["layout"], "productivity": ["dashboard", "form"],
}

# Requirements a brief can state. "restrained" is derived from them (and from some domains and audiences).
CONSTRAINT_WORDS = {
    "accessible": "accessible|accessibility|a11y|wcag|screen reader|inclusive|ada compliant|section 508",
    "no-motion": "static|motionless|reduced motion|no motion|no animation",
    "low-power": "lightweight|low end|low bandwidth|fast loading|slow network",
}
# What a negated word ("no 3d", "without animation") switches off.
NEGATED_CONSTRAINTS = {"motion": "no-motion", "animation": "no-motion", "animated": "no-motion", "3d": "no-webgl", "webgl": "no-webgl", "shader": "no-webgl"}
ACCESSIBLE_DOMAINS = ("government",)
RESTRAINED_DOMAINS = ("healthcare", "government")
RESTRAINED_AUDIENCES = ("older-adults", "children")
RESTRAINED_MOODS = ("calm",)

# Fixed expressions whose second word does not carry its usual meaning: "long form" is not a form, "pixel art" is not the arts.
_COMPOUND_MASKS = {("long", "form"): 1, ("art", "deco"): 0, ("pixel", "art"): 1, ("line", "art"): 1, ("clip", "art"): 1, ("old", "school"): 1, ("board", "game"): 1}

_NEGATORS = frozenset(["no", "not", "without", "avoid", "never"])
_NEGATION_FILLERS = frozenset(["any", "too", "much", "heavy", "a", "an", "the", "so", "very", "big", "overly", "lot", "of"])

VOCABULARIES = {"domains": DOMAIN_WORDS, "moods": MOOD_WORDS, "audiences": AUDIENCE_WORDS, "surfaces": SURFACE_WORDS, "constraints": CONSTRAINT_WORDS}


def _compile(vocabulary: Dict[str, str]) -> List[Tuple[str, Tuple[str, ...]]]:
    """[(canonical, stemmed phrase tokens)] in vocabulary order."""
    out = []  # type: List[Tuple[str, Tuple[str, ...]]]
    for canonical, words in vocabulary.items():
        for phrase in words.split("|"):
            toks = tuple(tokenize(phrase))
            if toks:
                out.append((canonical, toks))
    return out


_COMPILED = {kind: _compile(v) for kind, v in VOCABULARIES.items()}


def _occurrences(tokens: Sequence[str], phrase: Tuple[str, ...]) -> List[int]:
    n = len(phrase)
    return [i for i in range(len(tokens) - n + 1) if tuple(tokens[i:i + n]) == phrase]


class Intent(object):
    """What a brief asks for, in canonical terms. Lists keep the order in which the brief mentions them."""

    def __init__(self) -> None:
        self.domains = []  # type: List[str]
        self.moods = []  # type: List[str]
        self.audiences = []  # type: List[str]
        self.surfaces = []  # type: List[str]
        self.constraints = []  # type: List[str]
        self.negated = []  # type: List[str]
        self.negated_terms = []  # type: List[str]
        self.tokens = []  # type: List[str]
        self.words = {}  # type: Dict[str, List[str]]

    def matched(self, *kinds: str) -> set:
        """The brief tokens that were understood as one of the given kinds of term."""
        return {t for kind in kinds for term in getattr(self, kind) for phrase in self.words.get(term, ()) for t in phrase.split()}

    @property
    def restrained(self) -> bool:
        """Calm, accessibility-first and similar briefs: intense motion and high GPU load are wrong by default."""
        return bool(self.constraints and set(self.constraints) & {"accessible", "no-motion"}
                    or set(self.domains) & set(RESTRAINED_DOMAINS)
                    or set(self.audiences) & set(RESTRAINED_AUDIENCES)
                    or set(self.moods) & set(RESTRAINED_MOODS))

    def domain_surfaces(self) -> List[str]:
        return unique(s for d in self.domains for s in DOMAIN_SURFACES.get(d, ()) if s not in self.surfaces)

    def as_dict(self) -> Dict[str, List[str]]:
        return {"domains": list(self.domains), "moods": list(self.moods), "audiences": list(self.audiences), "surfaces": list(self.surfaces),
                "constraints": list(self.constraints), "negated": list(self.negated)}


def _split_negated(tokens: Sequence[str]) -> Tuple[List[str], List[str]]:
    """(tokens with negators and negated words blanked, negated words). "no 3d or animation" negates both."""
    kept = list(tokens)
    negated = []  # type: List[str]
    i = 0
    while i < len(tokens):
        if tokens[i] not in _NEGATORS:
            i += 1
            continue
        kept[i] = ""
        j = i + 1
        while j < len(tokens):
            while j < len(tokens) and tokens[j] in _NEGATION_FILLERS:
                kept[j] = ""
                j += 1
            if j >= len(tokens) or tokens[j] in _NEGATORS:
                break
            negated.append(tokens[j])
            kept[j] = ""
            if j + 2 < len(tokens) and tokens[j + 1] in ("or", "nor"):
                kept[j + 1] = ""
                j += 2
                continue
            j += 1
            break
        i = max(j, i + 1)
    return kept, negated


def extract_intent(brief: str) -> Intent:
    """Map the words of a brief to domains, moods, audiences, surfaces and constraints (pure and deterministic)."""
    intent = Intent()
    tokens = tokenize(brief)
    kept, negated = _split_negated(tokens)
    intent.negated = unique(negated)
    intent.tokens = [t for t in kept if t and t not in STOPWORDS]

    def found(kind: str, source: Sequence[str]) -> List[str]:
        hits = []  # type: List[Tuple[int, int, str, str]]
        for order, (canonical, phrase) in enumerate(_COMPILED[kind]):
            # a mask only stops a word matching on its own; longer phrases ("old school", "long form") still count
            for pos in _occurrences(kept if len(phrase) > 1 and source is meaning else source, phrase):
                hits.append((pos, order, canonical, " ".join(phrase)))
        for _, _, canonical, word in sorted(hits):
            known = intent.words.setdefault(canonical, [])
            if word not in known:
                known.append(word)
        return unique(h[2] for h in sorted(hits))

    meaning = list(kept)
    for (first, second), index in _COMPOUND_MASKS.items():
        for i in _occurrences(kept, (first, second)):
            meaning[i + index] = ""
    intent.domains = found("domains", meaning)
    intent.moods = found("moods", meaning)
    intent.audiences = found("audiences", meaning)
    intent.surfaces = found("surfaces", meaning)
    intent.constraints = found("constraints", tokens)  # "no animation" is itself a constraint phrase
    for word in intent.negated:
        constraint = NEGATED_CONSTRAINTS.get(word)
        if constraint and constraint not in intent.constraints:
            intent.constraints.append(constraint)
    intent.negated_terms = unique(c for kind in ("domains", "moods", "audiences", "surfaces") for c in found(kind, intent.negated))
    if "accessible" not in intent.constraints and (set(intent.domains) & set(ACCESSIBLE_DOMAINS) or "older-adults" in intent.audiences):
        intent.constraints.append("accessible")
    return intent


def unique(items: Iterable[str]) -> List[str]:
    seen = set()
    out = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def sha256_file(path: "str") -> str:
    digest = hashlib.sha256()
    with open(str(path), "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def truncate(text: str, limit: int = 200) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"
