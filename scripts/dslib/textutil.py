"""Tiny text helpers: tokenizing for search, the design-brief vocabulary and consistent hashing/formatting."""

from __future__ import annotations

import functools
import hashlib
import re
import unicodedata
from typing import Dict, Iterable, List, Sequence, Tuple

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_KEEP_SHORT = {"ui", "ux", "3d", "2d", "gl", "ar", "vr", "js", "ts", "r3f", "css", "svg"}
_KEEP_PLURAL = {"news", "saas", "series"}  # words whose trailing "s" is not a plural
_US_PLURALS = {"menus": "menu"}  # plurals the "-us is a singular" rule below would miss
_EIGHT_BIT_RE = re.compile(r"(?<![a-z0-9])(8|16)[ -]bit(?![a-z0-9])", re.IGNORECASE)
_GPU_API_RE = re.compile(r"web(?:gl|gpu)", re.IGNORECASE)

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


@functools.lru_cache(maxsize=1 << 16)
def stem(token: str) -> str:
    """Very light singularization so 'shaders' matches 'shader' (deterministic, no deps)."""
    if token in _KEEP_PLURAL:
        return token
    if token in _US_PLURALS:
        return _US_PLURALS[token]
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 4 and token.endswith("sses"):
        return token[:-2]
    if len(token) > 3 and token.endswith("s") and not token.endswith(("ss", "us", "is")):
        return token[:-1]
    return token


def tokenize(text: str) -> List[str]:
    """Lower-case alphanumeric tokens with light stemming. Camel/kebab/snake case is split."""
    return list(_tokens(text or ""))


@functools.lru_cache(maxsize=1 << 15)  # the same tags, frameworks and ids recur across hundreds of entries
def _tokens(text: str) -> Tuple[str, ...]:
    text = _EIGHT_BIT_RE.sub(r"\1bit", fold(text))
    text = _GPU_API_RE.sub(lambda m: m.group().lower(), text)  # "WebGL" is one word, not "web" and "gl"
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    out = []
    for raw in _TOKEN_RE.findall(text.lower()):
        if len(raw) < 2 and raw not in _KEEP_SHORT:
            continue
        out.append(stem(raw))
    return tuple(out)


# other spellings people type -> the name the catalog uses
FRAMEWORK_ALIASES = {"next": "nextjs", "next.js": "nextjs", "reactjs": "react", "vuejs": "vue", "nuxtjs": "nuxt", "tailwindcss": "tailwind"}


def normalize_framework(name: str) -> str:
    key = name.strip().lower()
    return FRAMEWORK_ALIASES.get(key, key)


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
    "nonprofit": "nonprofit|non profit|charity|ngo|donation|donate|fundraising|fundraiser|animal shelter|animal rescue|volunteer|community|foundation",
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
    "navigation": "navigation|nav|navbar|menu|sidebar|app shell|dock|sticky header|site header|breadcrumb|command palette",
    "form": "form|signup|sign up|login|log in|register|registration|booking|appointment|reservation|checkout|application form|survey|onboarding|contact|rsvp|subscribe|waitlist|wait list|settings|preferences",
    "dashboard": "dashboard|admin|console|analytics|monitoring|metrics|kpi|data table|table|control panel|trading|tracker",
    "chart": "chart|graph|data visualization|visualisation|visualization|analytics|trading|data story|data storytelling|statistics|stats|tracker",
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
    "3d": "3d|webgl|three|threejs|glb|gltf",
    "theming": "theme|theming|token|design token|dark mode|design system",
    "motion": "animation|animate|animated|motion|transition",
    "docs": "documentation|docs",
    "review": "review|audit|redesign|checklist|workflow|testing|lint|polish|polishing|critique|restyle|restyling|revamp|generic|slop|qa|improve|fix|ai generated|ai looking|before we ship|ready to ship|before launch|pre launch",
}

# Surface words that ask for a process (judge or repair what exists) rather than for something to build.
PROCESS_PHRASES = frozenset(["review", "audit", "redesign", "checklist", "polish", "polishing", "critique", "restyle", "restyling", "revamp", "generic", "slop", "qa",
                             "improve", "fix", "ai generated", "ai looking", "before we ship", "ready to ship", "before launch", "pre launch"])
# "customer reviews", "a review site": the word is the product's content, not a request to review.
_CONTENT_REVIEW_BEFORE = frozenset(["customer", "user", "restaurant", "movie", "book", "hotel", "star", "product", "wine", "game", "verified"])
_CONTENT_REVIEW_AFTER = frozenset(["site", "app", "section", "platform", "card", "widget", "carousel", "score", "rating", "wall"])
# "static site" is how it is built, not a request for no motion; "image to 3d" is a source image, not a gallery.
_STATIC_BUILD_WORDS = frozenset(["site", "website", "generator", "export", "hosting", "html"])
_SOURCE_IMAGE_WORDS = frozenset(["image", "photo", "picture"])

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
    "low-power": "lightweight|low end|low bandwidth|fast loading|slow network|weak hardware|weak device|old hardware|old device|old phone|low spec|low powered|slow device|budget phone",
}
# What a negated word ("no 3d", "without animation") switches off.
NEGATED_CONSTRAINTS = {"motion": "no-motion", "animation": "no-motion", "animated": "no-motion", "3d": "no-webgl", "webgl": "no-webgl", "shader": "no-webgl"}
ACCESSIBLE_DOMAINS = ("government",)
RESTRAINED_DOMAINS = ("healthcare", "government")
RESTRAINED_AUDIENCES = ("older-adults", "children")
RESTRAINED_MOODS = ("calm",)

# Fixed expressions in which one word does not carry its usual meaning ({pair: index of that word}): "long form" is not a
# form, "pixel art" is not the arts, a "progress bar" is not a bar, "AI generated" does not make the brief about AI.
_COMPOUND_MASKS = {("long", "form"): 1, ("art", "deco"): 0, ("pixel", "art"): 1, ("line", "art"): 1, ("clip", "art"): 1, ("old", "school"): 1, ("board", "game"): 1}
_COMPOUND_MASKS.update({(first, "bar"): 1 for first in ("progress", "nav", "navigation", "side", "app", "tool", "search", "status", "scroll", "tab", "menu", "top", "bottom")})
_COMPOUND_MASKS.update({(first, "library"): 1 for first in ("javascript", "js", "positioning", "component", "ui", "animation", "motion", "chart", "icon", "source")})
_COMPOUND_MASKS.update({("sticky", "header"): 1, ("site", "header"): 1, ("weak", "hardware"): 1, ("old", "hardware"): 1,
                        ("ai", "generated"): 0, ("ai", "looking"): 0, ("ai", "slop"): 0, ("table", "of"): 0,
                        ("scroll", "jacking"): 0, ("scroll", "hijacking"): 0})

# UI frameworks a brief can name. "react" followed by to/when/as/on is the verb; "angular" alone is a shape.
_FRAMEWORK_RE = re.compile(
    r"(?<![a-z0-9])(?P<negated>(?:no|not|without)\s+(?:(?:use|using|want|need|require)\s+)?)?(?:(?P<vue>vue(?:\.?js)?)|(?P<nuxt>nuxt(?:\.?js)?)|(?P<svelte>svelte(?:kit)?)|(?P<nextjs>next\.?js)"
    r"|(?P<react>react(?:\.?js)?(?!\s+(?:to|when|as|on)(?![a-z])))|(?P<angular>angular(?=\s+(?:app|project|site|frontend|component))))(?![a-z0-9])")
_NO_FRAMEWORK_RE = re.compile(r"(?<![a-z0-9])(?:vanilla(?:\s+(?:js|javascript))?|plain\s+(?:html|css|javascript|js)|(?:no|without(?:\s+a)?)\s+(?:js\s+|javascript\s+)?framework)(?![a-z0-9])")


_CONTRACTION_RE = re.compile(r"(?<=[a-z])n['\u2019]t(?![a-z])", re.IGNORECASE)
_BARE_CONTRACTION_RE = re.compile(r"(?<![a-z0-9])(?:(?:do|does|did|is|are|was|were|should|would|could|must|need|has|have|ca|wo)nt|cannot)(?![a-z0-9])", re.IGNORECASE)


def expand_contractions(text: str) -> str:
    """"don't" -> "do not": the negation must survive tokenizing."""
    return _BARE_CONTRACTION_RE.sub(" not ", _CONTRACTION_RE.sub(" not", text or ""))


def frameworks_in(brief: str) -> List[str]:
    """UI frameworks the brief asks for, in order; ``["javascript"]`` when it asks for none ("vanilla", "no react")."""
    text = fold(expand_contractions(brief)).lower()
    named, ruled_out = [], False  # type: List[str], bool
    for match in _FRAMEWORK_RE.finditer(text):
        if match.group("negated"):
            ruled_out = True
            continue
        named.append(next(k for k, v in match.groupdict().items() if v and k != "negated"))
    if not named and (ruled_out or _NO_FRAMEWORK_RE.search(text)):
        return ["javascript"]
    return unique(named)

_NEGATORS = frozenset(["no", "not", "without", "avoid", "never"])
_NEGATION_FILLERS = frozenset(["any", "too", "much", "heavy", "a", "an", "the", "so", "very", "big", "overly", "lot", "of",
                              # what stands between the negator and the thing: "do not want to use any X"
                              "use", "using", "used", "want", "wanting", "need", "needing", "include", "including", "add", "adding", "have", "having",
                              "do", "doing", "make", "making", "show", "put", "be", "it", "to", "for", "with", "more", "some", "look", "looking",
                              "feel", "like", "kind", "sort", "fan"])
# Names of more than one word that are negated as a whole ("without liquid glass"); style names are added by the caller.
_NEGATABLE_NAMES = (("liquid", "glass"), ("glass", "morphism"), ("scroll", "jacking"), ("scroll", "hijacking"), ("smooth", "scroll"), ("neo", "brutalism"),
                    ("art", "deco"), ("dark", "mode"), ("stock", "photo"))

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
        self.negated_phrases = []  # type: List[Tuple[str, ...]]  # what was ruled out, a multi-word name kept together
        self.tokens = []  # type: List[str]
        self.idioms = []  # type: List[str]  # words used here in another sense: not evidence for an implementation pattern
        self.words = {}  # type: Dict[str, List[str]]
        self.frameworks = []  # type: List[str]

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

    @property
    def process(self) -> bool:
        """The brief asks to review, audit, polish or redesign something."""
        return bool(set(self.words.get("review", ())) & PROCESS_PHRASES)

    def domain_surfaces(self) -> List[str]:
        return unique(s for d in self.domains for s in DOMAIN_SURFACES.get(d, ()) if s not in self.surfaces)

    def surface_order(self) -> Tuple[List[str], List[str]]:
        """(named surfaces, most specific first, the ones among them that only modify the others).

        A process request leads with ``review``. A surface read from a site-type word ("portfolio", "documentation") comes after a
        feature the brief spells out ("page transitions"), and "animated"/"motion" qualifies a surface rather than being one.
        """
        domain_words = self.matched("domains")
        feature, site_type = [], []  # type: List[str], List[str]
        for surface in self.surfaces:
            if surface == "motion":
                continue
            words = {t for phrase in self.words.get(surface, ()) for t in phrase.split()}
            (site_type if words and words <= domain_words else feature).append(surface)
        ordered = feature + site_type
        if self.process and "review" in ordered:
            ordered = ["review"] + [s for s in ordered if s != "review"]
        if "motion" not in self.surfaces:
            return ordered, []
        return ordered + ["motion"], ["motion"] if ordered else []

    def as_dict(self) -> Dict[str, List[str]]:
        return {"domains": list(self.domains), "moods": list(self.moods), "audiences": list(self.audiences), "surfaces": list(self.surfaces),
                "constraints": list(self.constraints), "negated": list(self.negated), "frameworks": list(self.frameworks)}


def _split_negated(tokens: Sequence[str], names: Sequence[Tuple[str, ...]] = ()) -> Tuple[List[str], List[Tuple[str, ...]]]:
    """(tokens with negators and negated words blanked, negated phrases). "no 3d or animation" negates both."""
    kept = list(tokens)
    negated = []  # type: List[Tuple[str, ...]]
    compounds = set(_NEGATABLE_NAMES) | set(_COMPOUND_MASKS) | {p for phrases in _COMPILED.values() for _, p in phrases if len(p) > 1}
    compounds.update(tuple(n) for n in names if len(n) > 1)
    by_length = sorted(compounds, key=len, reverse=True)
    i = 0
    while i < len(tokens):
        if tokens[i] not in _NEGATORS or tuple(tokens[i:i + 2]) == ("no", "code"):  # "no-code" is a kind of product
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
            phrase = next((c for c in by_length if tuple(tokens[j:j + len(c)]) == c), (tokens[j],))
            negated.append(phrase)
            kept[j:j + len(phrase)] = [""] * len(phrase)
            j += len(phrase) - 1
            if j + 2 < len(tokens) and tokens[j + 1] in ("or", "nor"):
                kept[j + 1] = ""
                j += 2
                continue
            j += 1
            break
        i = max(j, i + 1)
    return kept, negated


def extract_intent(brief: str, names: Sequence[Tuple[str, ...]] = ()) -> Intent:
    """Map the words of a brief to domains, moods, audiences, surfaces and constraints (pure and deterministic).

    ``names`` are further multi-word names (tokenized) that a negation covers as a whole.
    """
    intent = Intent()
    tokens = tokenize(expand_contractions(brief))
    kept, phrases = _split_negated(tokens, names)
    intent.negated_phrases = list(unique(phrases))  # type: ignore[arg-type]
    intent.negated = unique(word for phrase in phrases for word in phrase)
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
        for i in _occurrences(tokens, (first, second)):
            meaning[i + index] = ""
    for i in _occurrences(tokens, ("review",)):
        if (i and tokens[i - 1] in _CONTENT_REVIEW_BEFORE) or (i + 1 < len(tokens) and tokens[i + 1] in _CONTENT_REVIEW_AFTER):
            meaning[i] = ""
    for i, token in enumerate(tokens):
        if token in _SOURCE_IMAGE_WORDS and tokens[i + 1:i + 3] == ["to", "3d"]:
            meaning[i] = ""
    intent.frameworks = frameworks_in(brief)
    idioms = []  # type: List[str]
    for word, mine in _idioms(tokens).items():
        for i in mine:
            meaning[i] = ""
        if len(mine) == tokens.count(word):
            idioms.append(word)
    intent.domains = found("domains", meaning)
    if set(intent.domains) & set(_DISH_DOMAINS):  # "restaurant menu" is a list of dishes, "mobile navigation menu" is not
        dishes = [i for i, t in enumerate(tokens) if t == "menu" and (not i or tokens[i - 1] not in _WIDGET_MENUS)]
        for i in dishes:
            meaning[i] = ""
        if dishes and len(dishes) == tokens.count("menu"):
            idioms.append("menu")
    intent.idioms = idioms
    intent.moods = found("moods", meaning)
    intent.audiences = found("audiences", meaning)
    intent.surfaces = found("surfaces", meaning)
    buildless = [t if not (t == "static" and set(tokens[i + 1:i + 3]) & _STATIC_BUILD_WORDS) else "" for i, t in enumerate(tokens)]
    intent.constraints = found("constraints", buildless)  # "no animation" is itself a constraint phrase
    for word in intent.negated:
        constraint = NEGATED_CONSTRAINTS.get(word)
        if constraint and constraint not in intent.constraints:
            intent.constraints.append(constraint)
    # "no scroll jacking" asks to leave scrolling alone, not to have no scroll effects at all
    ruled_out = unique(word for phrase in phrases if not phrase[-1].endswith("jacking") for word in phrase)
    intent.negated_terms = unique(c for kind in ("domains", "moods", "audiences", "surfaces") for c in found(kind, ruled_out))
    if "accessible" not in intent.constraints and (set(intent.domains) & set(ACCESSIBLE_DOMAINS) or "older-adults" in intent.audiences):
        intent.constraints.append("accessible")
    return intent


_DISH_DOMAINS = ("food", "hospitality")
_WIDGET_MENUS = frozenset(["navigation", "nav", "dropdown", "mobile", "hamburger", "side", "popover", "context", "command", "mega", "slide", "drawer"])


def _idioms(tokens: Sequence[str]) -> Dict[str, List[int]]:
    """{word: positions where it belongs to a fixed expression} ("video game" is a game, not a video)."""
    found = {}  # type: Dict[str, List[int]]
    for first, second in (("video", "game"),):
        for i in _occurrences(tokens, (first, second)):
            found.setdefault(first, []).append(i)
    return found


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
