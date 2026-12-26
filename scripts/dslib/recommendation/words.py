"""Which words of a brief say something about a catalog entry, and which refused words rule it out."""

from __future__ import annotations

from typing import AbstractSet, Any, List, Mapping, Optional, Sequence, Tuple

from .. import frameworks as fw
from ..brief import Intent
from ..brief_refusals import MOTION_WORDS
from ..textutil import STOPWORDS, tokenize, unique

STYLE_CATEGORY = "design-style"
# Brief words that carry no design meaning (grammatical words are in textutil.STOPWORDS).
BRIEF_FILLER = frozenset("i want need like make build create design designing page site website app new using use one two three four five up down out off no not never without".split())
# Words too common in this catalog to be evidence that a style or pattern is about the brief.
GENERIC_TOKENS = frozenset("design style look feel brand studio site website page app company business service online new modern product landing portal screen flow letter tool club".split()) | BRIEF_FILLER
# The same for implementation patterns only: how a brief is phrased, not what has to be built.
PATTERN_GENERIC_TOKENS = GENERIC_TOKENS | frozenset(
    "animated animation motion effect interactive before after once keep existing make less more one get look looks ship shared between rotate show people plain".split())
# Other words by which the catalog knows a refused effect: "no blur" also means no frosted glass.
SAME_EFFECT = {"blur": "frosted glass", "gradient": "aurora", "glow": "bloom neon", "carousel": "slider", "slider": "carousel", "popup": "dialog modal popover",
               "modal": "dialog", "confetti": "particle"}
LIBRARY_SUFFIXES = frozenset(["ui", "js", "css", "web"])
EVERYDAY_LIBRARY_NAMES = frozenset(["animate", "base", "canvas", "fancy", "hallmark", "impeccable", "motion", "spark"])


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
