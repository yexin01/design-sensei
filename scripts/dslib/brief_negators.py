"""The negators of a brief that refuse nothing: "why won't the drawer open", "we have no dark mode, add one", "no site without video".

They leave the word stream before ``dslib/brief_refusals.py`` looks for refusals. One taken out by mistake turns a refusal into
a wish, the worst mistake here, so a negator stays unless the words around it show that it refuses nothing: who the sentence is
about, what the verb is, and what comes next. Where they show neither, the thing next to it counts as mentioned only.
"""

from __future__ import annotations

from typing import AbstractSet, FrozenSet, Iterable, Sequence, Set

from dslib.brief_stream import ENDS, Words
from dslib.brief_words import FRAMEWORK_WORDS
from dslib.textutil import STOPWORDS

_NEGATORS = frozenset("not no never nothing nobody".split())
_OPENERS = frozenset("and so also hey hi hello ok okay well then please sorry".split())  # before the first word that counts
_DEFINITE = frozenset("the my our your this that these those its their his her".split())
_PRONOUNS = frozenset("it they this that these those which".split())

# "why won't the drawer open", but not "that is why we don't want it"
_BEFORE_A_WHY = frozenset("know idea wonder wondering check see tell me us explain find out understand sure figure ask asking".split())
_ASKS_FIRST = frozenset("is are was were do does did can could will would should has have had".split())  # "can't the toast stay longer?"
_SOMEBODY = frozenset("the my our your this that these those a an it they we you i there".split())
_SUGGESTED_TO = frozenset("we you i".split())

# "the cards aren't stacking", "the drawer won't open": verbs of what a page does by itself. Those of the second set name motion.
_BEHAVES = frozenset("open close stay stack fire work load appear render trigger update stick snap run respond fit align wrap collapse expand dismiss disappear focus start stop "
                     "resize scale loop swipe remember save trap change autoplay repeat pause".split())
_MOVES = frozenset("move play scroll transition animate fade slide".split())
_SUITS = frozenset("work fit align working fitting aligning".split())  # "does not fit our style"
_IS = frozenset("is are was were".split())
_DOES = frozenset("do does did will can could would".split())
_HOW = frozenset("still just always ever even really properly correctly smoothly currently now suddenly sometime often quite yet also actually reliably consistently".split())
_US = frozenset("we i us me brand client company team business boss management owner board firm agency organisation organization committee founder ceo".split())  # what they do not do, they do not want
_VISITORS = frozenset("user visitor customer reader people shopper member patient guest student nobody everyone".split())  # what they do not do is an observation

# "make sure the gradient never sits behind text", but not "make sure the carousel is not used"
_MAKE_SURE = (("make", "sure"), ("be", "sure"), ("ensure",))
_NOT_THERE = frozenset("a an any the in on at there here anywhere used use included include present visible shown show appear appearing exist part come creep sneak return happen needed required allowed wanted".split())
# "don't let the gradient overpower the text", but not "don't let popups ruin it"
_HARMS = frozenset("overpower overshadow overwhelm distract compete cover hide block slow hurt harm get interfere drown obscure fight steal dominate push break delay overlap touch jump".split())

# "we have no animations, add some"
_NOT_A_THING = frozenset("need reason room budget time money point intention use way plan idea problem issue doubt to".split())
_FOR_NOW = (("yet",), ("so", "far"), ("right", "now"), ("at", "the", "moment"), ("currently",), ("at", "present"), ("for", "now"), ("today",))
_ASKS = frozenset("add include want need for give us me put build create implement design ship make set up get".split())
_ASKING = _ASKS | frozenset("we i you they it there please can could would will should must let to ask asking requesting keep been have has had is are be great nice good really also just finally now love like "
                            "user customer visitor people client team everyone everybody boss member reader staff some many lot of all our my the their and so do does wish hope long since".split())
_THE_MISSING = frozenset("one it them some more few that".split())
_LATER = frozenset("later eventually someday future phase next after once v2 finished done".split())
_GOES_ON = frozenset("please to in on for and now asap soon today everywhere across too so because where here there as".split())

# "no site without video"
_NO_CONDITION = frozenset("exception doubt question fail hesitation compromise excuse delay".split())
_NEW_THOUGHT = frozenset("and but or so with because if when unless".split())


def settle(words: Words) -> None:
    """Take the negators that refuse nothing out of the stream."""
    gone: Set[int] = set()
    for rules in ((_twice, _not_enough, _asked), (_two_make_a_wish,), (_a_requirement, _a_fault, _missing)):  # in this order: "it can't work without video" is no fault
        for i, word in enumerate(words.stream):
            if i not in gone and (word == "without" if rules == (_two_make_a_wish,) else word in _NEGATORS):
                gone |= next((found for found in (rule(words, i, gone) for rule in rules) if found), set())
    words.take_out(gone)


def _mark(words: Words, positions: Iterable[int], marks: Set[int]) -> bool:
    """Mark the things among these words; returns whether there is one."""
    found = {k for i in positions if words.is_thing(i) for k in range(i, i + words.size(i))}
    marks |= found
    return bool(found)


def _mention(words: Words, positions: Iterable[int]) -> None:
    """The things among these words count as mentioned only."""
    _mark(words, positions, words.doubtful)


def _begins(words: Words, i: int) -> int:
    """Where the statement that holds ``i`` begins."""
    return words.forward(i - len(words.said_before(i)), _OPENERS)


def _twice(words: Words, i: int, _: AbstractSet[int]) -> Set[int]:
    return {i, i + 1} if words.at(i) == words.at(i + 1) == "not" else set()  # "I don't not want it"


def _not_enough(words: Words, i: int, _: AbstractSet[int]) -> Set[int]:
    """"the page is not bold enough" asks for more of it; "glass is not serious enough" also speaks against the glass."""
    if words.at(i) != "not" or words.at(i + 2) != "enough":
        return set()
    s = words.back(i - 1, _IS | _HOW | {"feel", "look", "seem", "do", "does"})
    _mention(words, range(s + 1 - words.thing_ending_at(s), s + 1))
    return {i}


def _asked(words: Words, i: int, _: AbstractSet[int]) -> Set[int]:
    """A question: "why won't the drawer open", "can't the toast stay longer?", "why don't we use a carousel"."""
    first = _begins(words, i)
    for k in range(first, i):
        if words.at(k) == "why" or (words.at(k), words.at(k + 1)) == ("how", "come"):
            if k > first and words.at(k - 1) not in _BEFORE_A_WHY:
                return set()  # "that is why we don't want it"
            words.stream[k] = "should"  # what is asked about so is wanted: "why is there no carousel"
            return set(range(k + 1, i + 1)) if i - k <= 2 and words.at(i + 1) in _SUGGESTED_TO else {i}  # "why don't we use one"
    if i != first + 1 or words.at(first) not in _ASKS_FIRST:
        return set()
    after = words.at(i + 1)
    if after in _SOMEBODY:
        return {i} if words.at(i + 2) != "dare" else set()
    if after in FRAMEWORK_WORDS:  # "won't react to scrolling?", but "don't react" is an order
        return {i} if words.at(first) != "do" else set()
    goes_on = words.at(i + 1 + words.size(i + 1))
    return {i} if words.is_thing(i + 1) and goes_on not in STOPWORDS - {"be"} and goes_on not in ENDS else set()  # "wouldn't a video be nice"


def _a_requirement(words: Words, i: int, _: AbstractSet[int]) -> Set[int]:
    """How a thing has to be, so it is wanted: "make sure the gradient never sits behind text", "don't let the video slow the page down"."""
    if words.at(i + 1) in ("let", "allow"):
        first = words.forward(i + 2, _DEFINITE)
        last = words.forward(first + words.size(first), frozenset(["to"]))
        held = first > i + 2 and words.at(last) in _HARMS
    else:
        first, last = _begins(words, i), i
        held = any(tuple(words.stream[first:first + len(p)]) == p for p in _MAKE_SURE) and words.at(words.forward(i + 1, _HOW | {"be"})) not in _NOT_THERE
    return {i} if held and _mark(words, range(first, last), words.certain) else set()


def _a_fault(words: Words, i: int, _: AbstractSet[int]) -> Set[int]:
    """What a part of the page does, which has to be repaired: "the cards aren't stacking", "the drawer won't open", "the video never loads"."""
    helper, v = words.at(i - 1), words.forward(i + 1, _HOW)
    verb, now = words.at(v), helper in _IS
    itself = words.at(i) == "never" and words.thing_ending_at(i - 1)  # without a helper
    if not (now and verb in _NOW_BEHAVES | _NOW_MOVES or (itself or helper in _DOES) and verb in _BEHAVES | _MOVES):
        return set()
    s = i - 1 if itself else words.back(i - 2, _HOW)
    who, after = words.at(s), words.item(v + 1, 5)
    size = words.thing_ending_at(s)
    pointed = who in _PRONOUNS or words.at(s - (size or 1)) in _DEFINITE
    if who in _US or verb in _SUITS and _is_a_verdict(after):
        return set()
    if who in ENDS or who in _OPENERS or who in STOPWORDS - _PRONOUNS:  # "does not open on Safari", but "do not open a modal"
        return {i} if helper != "do" and verb in _BEHAVES | _NOW_BEHAVES else set()
    if who in _VISITORS:
        _mention(words, range(v + 1, v + 1 + len(after)))
        return {i}
    if (itself or not now and verb in _MOVES) and not pointed:
        return set()  # "cards won't slide" may be a wish, "carousels never work" is a verdict
    if size and not pointed and (who,) not in words.parts:
        _mention(words, range(s + 1 - size, s + 1))  # "parallax does not work on mobile": a fault or a verdict
    if after[:1] and after[0] in ("with", "to", "toward", "for"):
        _mention(words, range(v + 2, v + 1 + len(after)))
    return {i}


def _is_a_verdict(after: Sequence[str]) -> bool:
    """"does not work for us", "does not fit our style", "does not work on our brand"."""
    rest = [w for w in after if w not in _DEFINITE and w not in ("for", "with", "on", "in", "at", "to")]
    ours = after[1:] if after[:1] in (["for"], ["with"]) else after
    return rest[:1] != [] and (rest[0] in _US or ours[:1] in (["our"], ["my"]) and rest[0] not in _VISITORS)


def _missing(words: Words, i: int, _: AbstractSet[int]) -> Set[int]:
    """"we have no animations, add some": what is not there is wanted when the brief goes on to ask for it. "No animations yet"
    is a refusal, "we have no animations yet" says how it is."""
    if words.at(i) == "no":
        has, first = words.back(i - 1, _HOW), i + 1
        there = words.at(has) in ("have", "has", "had") or words.at(has) in _IS and words.at(has - 1) == "there"
    elif words.at(i) == "not" and words.at(i - 1) in ("do", "does", "did"):
        has = words.forward(i + 1, _HOW)
        there, first = words.at(has) == "have", has + 1
    else:
        return set()
    if words.at(first) in _NOT_A_THING or words.at(first) == "the" and words.at(first + 1) in _NOT_A_THING:
        return set()
    item = words.item(first)
    end = first + next((k for k, w in enumerate(item) if w in ("and", "so", "which")), len(item))
    for_now = any(tuple(item[k:k + len(p)]) == p for p in _FOR_NOW for k in range(len(item)))
    if not there and not for_now:
        return set()
    if _is_asked_for(words, end):
        if there:
            words.stream[has] = "need"
        return {i}
    if there and for_now:
        _mention(words, range(first, end))
        return {i}
    return set()


def _is_asked_for(words: Words, k: int) -> bool:
    """Whether the brief goes on with "add one", "users keep asking for it", "we need some". "It" must follow at once: after
    another noun it means that ("There is a ticket for a page, can you build it?"). "One" may come a sentence later."""
    for clause in range(2):
        k = words.forward(k, _BETWEEN)
        said = words.item(k, 14)
        p = next((p for p in range(1, len(said)) if said[p] in _THE_MISSING and said[p - 1] in _ASKS), 0)
        if p and "one" in said[p + 1:p + 4]:  # "add some tasteful ones"
            said[p:said.index("one", p)] = []
        if p:
            after = said[p + 1:]
            return (not clause or said[p] == "one") and set(said[:p]) <= _ASKING and (not after or after[0] in _GOES_ON) and not _LATER & set(after)
        if any(words.is_thing(n) or words.at(n) in _DEFINITE | {"a", "an"} and words.at(n + 1) not in _ASKING | {"shame", "pity"} for n in range(k, k + len(said))):
            return False
        k += len(said)
    return False


def _two_make_a_wish(words: Words, i: int, gone: AbstractSet[int]) -> Set[int]:
    """"no site without video", "it is not the same without gradients". "No gradients without my approval" is no wish: what
    stands between the two is refused, or allowed under a condition."""
    firmly = words.forward(i + 1, frozenset(["any", "a"]))
    if words.at(firmly) in _NO_CONDITION:  # "without exception"
        return set(range(i, firmly + 1))
    said = words.said_before(i)[-8:]
    n = next((k for k in range(i - 1, i - 1 - len(said), -1) if words.at(k) in _NEGATORS and k not in gone), None)
    if n is None or _NEW_THOUGHT & set(words.stream[n + 1:i]):
        return set()
    between = [k for k in range(n + 1, i) if words.is_thing(k)]
    _mention(words, between)
    words.stream[i] = "with"
    return {n}


def _progressive(verbs: Iterable[str]) -> FrozenSet[str]:
    """"open" -> "opening", "close" -> "closing", "snap" -> "snapping"."""
    return frozenset(stem + "ing" for verb in verbs for stem in (verb, verb[:-1] if verb.endswith("e") else verb + verb[-1]))


_NOW_BEHAVES, _NOW_MOVES = _progressive(_BEHAVES), _progressive(_MOVES)
_BETWEEN = frozenset(ENDS) | {"and", "so"} | {word for phrase in _FOR_NOW for word in phrase}  # from what is missing to what is asked
