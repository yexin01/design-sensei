"""The words of a brief as a stream that knows what is named in it (made by ``dslib/brief_text.py``; ``dslib/brief_negators.py``
and ``dslib/brief_refusals.py`` read it)."""

from __future__ import annotations

from typing import AbstractSet, List, Mapping, Sequence, Set

from dslib.brief_words import EFFECT_WORDS, FRAMEWORK_WORDS, FRAMEWORKS, LIBRARY_WORDS, MASKS, MOTION_WORDS, MOVES, NAMED_THINGS, VOCABULARY, WEBGL_WORDS, Phrase

ENDS = (",", ".")  # "," ends an item of a list, "." a clause
NEAR = 30  # words: how far a statement reaches (and what keeps a long text without punctuation fast)


def occurrences(words: Sequence[str], phrase: Phrase) -> List[int]:
    n = len(phrase)
    return [i for i, word in enumerate(words) if word == phrase[0] and tuple(words[i:i + n]) == phrase]


class Words(object):
    """One word stream, and where a thing the catalog knows starts and ends in it.

    ``names``: the style names a brief can use, tokenized, and whether each is an everyday word too ("glass"); ``packages``:
    names of libraries, tokenized (("gsap",), ("react", "three", "fiber")).
    """

    def __init__(self, stream: Sequence[str], names: Mapping[Phrase, bool], packages: AbstractSet[Phrase] = frozenset()):
        self.stream = list(stream)
        self.doubtful: Set[int] = set()  # where a thing stands that is mentioned, but neither refused nor asked for
        self.certain: Set[int] = set()  # where a thing stands that is asked for, whatever is said of it: "make sure the video never blocks the text"
        self.packages = packages
        self.names = set(names) | set(NAMED_THINGS) | set(packages) | {p for p in FRAMEWORKS if len(p) > 1}
        self.plain_names = {name for name, everyday in names.items() if not everyday} | set(NAMED_THINGS)
        compounds = self.names | set(MASKS) | {p for vocabulary in VOCABULARY.values() for _, p in vocabulary}
        self.compounds = sorted((c for c in compounds if len(c) > 1), key=lambda c: (-len(c), c))
        self.tools = FRAMEWORK_WORDS | LIBRARY_WORDS | {"js", "javascript"} | {p[0] for p in packages if len(p) == 1}
        self.things = WEBGL_WORDS | MOTION_WORDS | EFFECT_WORDS | MOVES | self.tools | {"dark"} | {n[0] for n in self.names if len(n) == 1}
        self.subjects = {p[0] for _, p in VOCABULARY["domains"] if len(p) == 1}  # what a site is about
        self.moods = {p for _, p in VOCABULARY["moods"]}
        self.parts = {p for kind in ("domains", "surfaces") for _, p in VOCABULARY[kind]}

    def at(self, i: int) -> str:
        return self.stream[i] if 0 <= i < len(self.stream) else "."

    def starts(self, i: int, wanted: Sequence[Phrase]) -> Phrase:
        """The one of ``wanted`` that starts at ``i`` (empty: none)."""
        word = self.at(i)
        return next((p for p in wanted if p[0] == word and tuple(self.stream[i:i + len(p)]) == p), ())

    def size(self, i: int) -> int:
        """Words of the compound that starts here ("liquid glass"), else 1."""
        return len(self.starts(i, self.compounds)) or 1

    def is_thing(self, i: int) -> bool:
        unit = tuple(self.stream[i:i + self.size(i)])
        return unit in self.names or bool(set(unit) & self.things)

    def is_known(self, words: Phrase) -> bool:
        """Whether these words are the name of a thing or a mood, all of them."""
        return words in self.names or words in self.moods or len(words) == 1 and words[0] in self.things

    def is_mood(self, i: int) -> bool:
        return tuple(self.stream[i:i + self.size(i)]) in self.moods

    def thing_ending_at(self, j: int, parts: bool = False) -> int:
        """Words of the thing or mood whose last word is at ``j`` (0: none); with ``parts`` also of a part of the page or a subject."""
        known = self.names | self.moods | (self.parts if parts else set())
        size = next((n for n in (3, 2, 1) if j + 1 >= n and tuple(self.stream[j + 1 - n:j + 1]) in known), 0)
        if not size and j > 0 and self.stream[j] not in self.things and self.stream[j - 1] in MOVES | {"moving"}:
            return 2  # "bouncing arrows", "moving elements"
        return size or int(j >= 0 and self.stream[j] in self.things)

    def back(self, j: int, words: AbstractSet[str]) -> int:
        """The nearest position at or before ``j`` whose word is not one of ``words``."""
        while j >= 0 and self.stream[j] in words:
            j -= 1
        return j

    def forward(self, i: int, words: AbstractSet[str]) -> int:
        while i < len(self.stream) and self.stream[i] in words:
            i += 1
        return i

    def item(self, i: int, longest: int = NEAR) -> List[str]:
        """The words from ``i`` to the end of its item, at most ``longest``."""
        words = self.stream[i:i + longest]
        return words[:next((k for k, w in enumerate(words) if w in ENDS), len(words))]

    def said_before(self, i: int) -> List[str]:
        """The words before ``i`` in the same item, at most ``NEAR``."""
        first = max(i - NEAR, 0)
        return self.stream[next((k + 1 for k in range(i - 1, first - 1, -1) if self.stream[k] in ENDS), first):i]

    def take_out(self, positions: AbstractSet[int]) -> None:
        """Take these words out of the stream; what is doubtful or certain stays marked."""
        kept = [i for i in range(len(self.stream)) if i not in positions]
        self.doubtful, self.certain = ({new for new, old in enumerate(kept) if old in marked} for marked in (self.doubtful, self.certain))
        self.stream = [self.stream[i] for i in kept]
