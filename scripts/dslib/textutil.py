"""Tiny text helpers: tokenizing for search and consistent hashing/formatting."""

from __future__ import annotations

import functools
import hashlib
import re
import unicodedata
from typing import Iterable, List, Tuple

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_KEEP_SHORT = {"ui", "ux", "3d", "2d", "gl", "ar", "vr", "js", "ts", "r3f", "css", "svg"}
_KEEP_PLURAL = {"news", "saas", "series", "does", "goes", "always", "sans"}  # words whose trailing "s" is not a plural
_US_PLURALS = {"menus": "menu"}  # plurals the "-us is a singular" rule below would miss
_EIGHT_BIT_RE = re.compile(r"(?<![a-z0-9])(8|16)[ -]bit(?![a-z0-9])", re.IGNORECASE)
# names written with inner capitals that are one word, not two ("WebGL", "FinTech", "iOS")
_ONE_WORD_RE = re.compile(r"web(?:gl|gpu)|fintech|edtech|saas|ecommerce|devtools?|devops|javascript|typescript|(?<![A-Za-z])ios(?![a-z])", re.IGNORECASE)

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


def tokenize(text: str, short: bool = False) -> List[str]:
    """Lower-case alphanumeric tokens with light stemming. Camel/kebab/snake case is split.

    ``short`` keeps one-letter words ("a", "I"), which carry no meaning on their own but shape a sentence.
    """
    return [t for t in _tokens(text or "") if short or is_word(t)]


def is_word(token: str) -> bool:
    """True for a token that can mean something: two letters or more."""
    return len(token) > 1 and token[0] not in ",." or token in _KEEP_SHORT


@functools.lru_cache(maxsize=1 << 15)  # the same tags, frameworks and ids recur across hundreds of entries
def _tokens(text: str) -> Tuple[str, ...]:
    text = _EIGHT_BIT_RE.sub(r"\1bit", fold(text))
    text = _ONE_WORD_RE.sub(lambda m: m.group().lower(), text)
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)  # "useState"; not "3D", "B2B" or "R3F"
    return tuple(stem(raw) for raw in _TOKEN_RE.findall(text.lower()))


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
