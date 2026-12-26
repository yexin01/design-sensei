"""What a brief refuses: the first half of reading it (``dslib/brief.py`` is the second).

The method is that of NegEx and ConText, which read clinical notes: find the things a text names, find the words that turn
them round (a trigger), and let the scope of a trigger decide. It works on the words of ``dslib/brief_text.py``, in which ","
ends an item of a list and "." a clause (a sentence, ";", "but", "however", "instead"). A thing ends up as one of four:

* refused: a trigger stands right at it ("no x, y or z", "x is not allowed", "we had x. Get rid of it")
* less of it: "no flashy x", "not too x"
* unclear: its item holds a refusal, an opinion, a look back or somebody else's taste, but nothing that settles it ("the
  last agency suggested x", "it doesn't have to be x", "no y, x"). It is left out like a refused thing, and the reader is told
* asked for: everything else

Offering what was refused is the worst mistake here, so doubt speaks against a thing. Naming a defect to avoid ("no layout
shift") refuses nothing, and a trigger with other uses ("remove", "drop") needs a thing the catalog knows.
"""

from __future__ import annotations

from typing import AbstractSet, List, Mapping, Sequence, Set, Tuple

from dslib.brief_words import (EFFECT_WORDS, FRAMEWORK_WORDS, FRAMEWORKS, LIBRARY_KINDS, LIBRARY_WORDS, MASKS, MOTION_KINDS, MOTION_TRIGGERS, MOTION_WORDS, NAMED_THINGS, VOCABULARY,
                               WEBGL_WORDS, Phrase, phrases)

ENDS = (",", ".")
_NEAR = 30  # words: how far a statement reaches (and what keeps a long text without punctuation fast)

# Triggers before what they refuse. The first set refuses whatever follows.
_REFUSING_VERBS = frozenset("avoid skip hate dislike loathe despise detest ban disable forbid disallow resist".split())
_CUES = _REFUSING_VERBS | frozenset("no not never nobody without nothing none nor neither zero".split())
_DENIES = _REFUSING_VERBS | frozenset("not never nobody nothing neither".split())  # these deny a whole statement, not only the thing next to them
# These have other uses, so they refuse only a thing the catalog knows: "remove the animations", not "remove pet hair". The
# second set also needs a "the" or "all" in between: "drop shadow", "cut glass" and "stop motion" refuse nothing.
_REMOVALS = frozenset("remove removed removing eliminate eliminated eliminating reject rejected refuse refused scrap scrapped scrapping dump dumped dumping abandon abandoned abandoning "
                      "replace replaced replacing swap swapped swapping banish banished banned vetoed veto axe axed minus sans unlike goodbye kein keine keinen ohne sin zonder geen senza".split())
_DECIDED = frozenset("banned vetoed rejected refused banished axed scrapped dumped abandoned eliminated".split())  # no "when" makes these a behaviour
_LOOSE_REMOVALS = frozenset("drop dropped dropping cut cutting kill killed killing lose losing stop stopping hold forget quit bin rip strip throw threw take leave".split())
_PHRASE_CUES = phrases("turn off|switch off|rather than|instead of|away from|rid of|tired of|sick of|bored of|bored with|bored by|enough of|enough with|fed up with|"
                       "spare me|spare us|away with|up to here with|opposed to|allergic to|hands off|goodbye to|forget about|never mind|stop using|stop with|quit using|quit with|move on from|moving on from|"
                       "complain about|complained about|complaining about|complaint about|"
                       "clear of|free of|free from|pass on|decided against|decide against|advise against|too many|too much|as little|hardly any|barely any|no more")
# ... and these only as the statement itself: "done with minimalism", "we are over gradients", but not "a logo done with gradients"
_SAID_BY_THE_CLIENT = phrases("done with|finished with|through with|so over|over|against")
_CLIENT = frozenset("we i they everyone everybody client boss team".split())
_CLIENT_IS = frozenset("are am re m d ll is ve have has been be to would like want ready so very totally just really completely strongly dead firmly quite pretty".split())
_WHILE = frozenset("when if after once while until unless during".split())  # "stop the animation when the tab is hidden" says how it works
_NOT_A_REFUSAL = {"not": frozenset("only just least yet".split()), "no": frozenset("matter idea problem worry doubt code".split())}
_NOT_A_REFUSAL_PAIRS = frozenset([("more", "than"), ("less", "than"), ("fewer", "than")])
_HESITATES = frozenset("sure necessarily certain convinced decided".split())  # after "not": neither a wish nor a refusal
_FILLERS = frozenset("any a an the so very of at use using used want wanting wanted need needing needed include including add adding have having do doing make making "
                     "show put be being it its to for with more some look looking feel like liked kind sort fan that anything which going go way too much many "
                     "allow allowing permit support lot please longer another one single overly super stand bear tolerate abide love loved enjoy see should must may ever all our your my".split())
_TO_BE = frozenset("so very too that be look looking feel super overly ever".split())  # "should not look too static"
_LOUD = frozenset("flashy unnecessary excessive distracting heavy aggressive crazy gratuitous intense wild big complex expensive fancy annoying".split())
_FLASHY = frozenset("flashy aggressive crazy wild fancy intense".split())  # on its own ("nothing flashy") it asks for calm
_LESS_OF_IT = frozenset("too much many less fewer little hardly barely".split())
# After the refused thing, any of these starts something the brief does want again.
_RESUMES = frozenset("on for in at by from with into over under about per via during before after while when where because since so as if then just only "
                     "also use add want need include build make keep prefer give show design ship create love has have get put is are we it they our my "
                     "this these that i you your please welcome instead help should must will would can".split())
_NEW_ITEM = frozenset("a an our my their some lot".split())  # "and a gallery" is not part of the list
_TAIL = frozenset("effect scene graphic content stuff thing element whatsoever anywhere anymore vibe at all either".split())
_PIECES = frozenset("background backdrop text border button card hero header headline banner footer image photo logo icon overlay panel".split())  # "no video backgrounds"
_MOVES = frozenset("sliding fading spinning bouncing flashing blinking flickering wobbling wiggling jumping zooming whizzing shaking flying twirling rotating pulsing swirling".split())  # refused, these mean motion
_LOOKS = frozenset("style look design aesthetic theme vibe feel effect trend direction approach".split())
_SCHEMES = frozenset("background theme design style look aesthetic scheme palette colour color ui page site website layout interface screen mode".split())
_DEFECT_NOUNS = frozenset("problem issue error bug shift jank flash flicker delay lag clutter confusion friction regression failure violation "
                          "warning overlap overlapping overflow overflowing sickness seizure epilepsy risk".split())
_DEFECT_VERBS = frozenset("sacrifice sacrificing compromise compromising losing break breaking broken hurt hurting affect affecting block blocking "
                          "clear reset crash jump overlap disappear freeze reload cover hide shift slow distract".split())

# Triggers after what they refuse. The first group is a plain refusal, which also refuses a part of the page ("a blog is not
# needed"); like the second it may say where it applies ("not allowed on this site"). The third are opinions, which end the
# clause or say for whom ("a mistake for a law firm").
_PLAIN_REFUSALS = phrases("not allowed|not wanted|not needed|not required|not permitted|not welcome|not necessary|not essential|not an option|not for us|forbidden|banned|prohibited|"
                          "disallowed|not happening|not invited|out of place|unwanted|unnecessary|out of scope|out of the question|off the table|not what we want|avoided|vetoed|rejected|scrapped|excluded|omitted|"
                          "no longer wanted|no longer needed|off the page|off the site|off the screen|can go|has to go|have to go|need to go|must go|should go")
_AFTER_CUES = phrases("not important|not appropriate|not belong|no place|not our thing|not our style|is out|are out|ruled out|turned off|switched off|disabled|inappropriate|off|overdone|overused|"
                      "outdated|dated|overkill|too much|gone|off limit|off limits")
_VERDICTS = phrases("no|nope|nah|hard no|hard pass|beyond us|beyond me|big no|no no|no go|no way|no thank|not us|not it|not great|not good|not ideal|not right|not what we need|not what i want|not work|"
                    "not fit|not suit|never work|need not apply|nothing for me|nothing for us|cheap|mistake|bad idea|terrible idea|wrong|boring|annoying|distracting|tacky|cheesy|ugly|awful|terrible|horrible|cliche|overrated|passe|played out|old hat|"
                    "old news|off brand|unprofessional|dead|hated|remove|delete|last year|last decade|last season|last century|"
                    "make me sick|make me dizzy|make me cringe|last thing we want|last thing we need|last thing i want|last thing i need|%s"
                    % "|".join("not %s %s" % (whose, what) for whose in ("my", "our", "their") for what in ("thing", "style", "vibe", "taste", "brand", "cup of tea")))
_FOR_WHOM = frozenset("for here now already anymore honestly to us our me my".split())
_WHERE = _FOR_WHOM | {"on", "in", "by", "at"}
_LINKS = frozenset("is are be been being was were stay remain keep kept should must will would can could may might to strictly completely entirely totally also look feel seem really best "
                   "probably just simply definitely so very bit a an the such kind of always still all both badly now pretty quite rather too has have had does do did it that they those this s staying about around "
                   "get got as by itself we i client customer user people nobody everyone".split())
_SINGULAR = frozenset("is was has does it".split())
_IT = frozenset("it that them they those this these both".split())
_ALL_OF_IT = frozenset("both them they those these all".split())  # more than one thing
_AFTER_IT = frozenset("out off away all again please anymore either altogether completely entirely now look style design kind of stuff at too".split())
_OPPOSITE = frozenset("opposite reverse contrary nowhere".split())
_DISLIKED = frozenset("hate hated dislike disliked loathe loathed despise despised regret regretted dropped scrapped ditched removed abandoned rejected vetoed binned killed".split())
_LIKED = frozenset("like liked love loved want wanted enjoy enjoyed stand need".split())  # with a "not" before: "did not like it"
_BARE = frozenset("do no none off not never nope nah absolutely definitely probably please thank way a fan chance big huge hell god ever really again at all say said think so we i they client".split())
_BARE_NO = frozenset("no none off not never nope nah".split())

# Signs that a thing is mentioned without being asked for.
_STATES = frozenset("is are was were can could will would should may might must has have had does did do make seem get never always just really still also only become became".split())
_WELCOME = frozenset("want wanted need love loved like prefer preferred perfect great ideal fine good welcome required must important essential key goal idea direction way nice "
                     "favourite favorite best right sense encouraged ok okay allowed mandatory plus cool fit suitable appropriate thing brand beautiful expected".split())
_LIKED_IT = frozenset("love loved like liked keep want wanted need enjoy enjoyed".split())  # "our old site was retro and people loved it"
_POINTING = frozenset("the that this these those".split())
_LEADS = frozenset("in on with of to for at by from into like as toward around about than plus and or but via using want need use add include keep love prefer make get give have see hide play pause load loop "
                   "try choose pick go take bring show apply follow embrace build create do doing think consider imagine say mean evoke channel capture match reflect echo celebrate "
                   "push explore enjoy admire maintain retain expand extend is are be fix improve polish refine tune speed up smooth optimise optimize debug repair rework redo rebuild review "
                   "audit check test".split())
_HAPPENED = frozenset("had used tried was were did went gave made built got".split())
_PROPOSED = frozenset("suggested proposed pitched offered presented recommended delivered gave showed tried".split())
_THE_STATUS_QUO = frozenset("current currently existing old previous previously former formerly last earlier original competitor competition everyone everybody other rival today friend agency".split())
_NAGS = frozenset("telling asking saying suggesting pushing begging urging nagging sending insisting recommending".split())  # "my nephew keeps suggesting x"
_PERIODS = frozenset("time year month week season round version decade century".split())  # "last year", not "last thing"
_WISHES = frozenset("want need should would like prefer please make let must".split())
_INSISTS = _WISHES | frozenset("with only add include use keep but".split())  # a thing refused elsewhere is wanted here ("a carousel only on the home page")
_OURS = frozenset("our my their".split())
_SITES = frozenset("site website homepage page app application shop store blog portfolio dashboard landing hero header template theme version design product".split())
_ASSETS = WEBGL_WORDS - {"webgl", "webgpu", "shader"} | {"video", "audio", "sound"}  # "we have a video of the bakery" is something to show
_SUBORDINATE = frozenset("that which who so because since when while where if unless until as than then just only instead".split())
_BINDS = frozenset("should must can need to may".split())  # "the gradient must not move" says how it has to be
_HURTS = frozenset("scare annoy confuse distract irritate bore alienate intimidate repel offend hurt kill ruin slow bother frustrate overwhelm frighten".split())
_OPINIONS = frozenset("boring annoying distracting tacky cheesy ugly awful terrible horrible cliche overrated passe unprofessional hated overdone overused outdated dated overkill unwanted "
                      "unnecessary inappropriate unreadable unusable unacceptable dealbreaker stupid lame hideous messy mess gross pointless useless cheap wrong bad mistake dizzy sick nauseou gimmick "
                      "disaster nightmare".split())


def occurrences(words: Sequence[str], phrase: Phrase) -> List[int]:
    n = len(phrase)
    return [i for i, word in enumerate(words) if word == phrase[0] and tuple(words[i:i + n]) == phrase]


class Reader(object):
    """Applies the rules above to one word stream.

    ``names``: the style names a brief can use, tokenized, and whether each is an everyday word too ("glass"); ``packages``:
    names of libraries, tokenized (("gsap",), ("react", "three", "fiber")).
    """

    def __init__(self, stream: List[str], names: Mapping[Phrase, bool], packages: AbstractSet[Phrase] = frozenset()):
        self.stream = stream
        self.kept = list(stream)  # the words of refused and unclear things, and their triggers, are blanked
        self.refused = []  # type: List[Phrase]
        self.softened = []  # type: List[Phrase]  # less of it, not none: "no flashy animations", "not too corporate"
        self.qualities: Set[Phrase] = set()  # what follows a bare "not" ("not boring"): unless the word is known, it names nothing to leave out
        self.unclear = []  # type: List[Phrase]
        self.insisted: Set[int] = set()  # verbs under a "not": "do not remove the ..." asks for it
        self.open: Set[int] = set()  # triggers that deny a statement without naming a thing in it: they cast doubt on the rest of the item
        self.names = set(names) | set(NAMED_THINGS) | set(packages) | {p for p in FRAMEWORKS if len(p) > 1}
        self.plain_names = {name for name, everyday in names.items() if not everyday} | set(NAMED_THINGS)
        compounds = self.names | set(MASKS) | {p for vocabulary in VOCABULARY.values() for _, p in vocabulary}
        self.compounds = sorted((c for c in compounds if len(c) > 1), key=lambda c: (-len(c), c))
        self.tools = FRAMEWORK_WORDS | LIBRARY_WORDS | {"js", "javascript"} | {p[0] for p in packages if len(p) == 1}
        self.packages = packages
        self.things = WEBGL_WORDS | MOTION_WORDS | EFFECT_WORDS | _MOVES | self.tools | {"dark"} | {n[0] for n in self.names if len(n) == 1}
        self.subjects = {p[0] for _, p in VOCABULARY["domains"] if len(p) == 1}  # what a site is about
        self.moods = {p for _, p in VOCABULARY["moods"]}
        self.parts = {p for kind in ("domains", "surfaces") for _, p in VOCABULARY[kind]}

    # -- words ----------------------------------------------------------

    def at(self, i: int) -> str:
        return self.stream[i] if 0 <= i < len(self.stream) else "."

    def starts(self, i: int, wanted: Sequence[Phrase]) -> Phrase:
        """The one of ``wanted`` that starts at ``i`` (empty: none)."""
        return next((p for p in wanted if p[0] == self.at(i) and tuple(self.stream[i:i + len(p)]) == p), ())

    def size(self, i: int) -> int:
        """Words of the compound that starts here ("liquid glass"), else 1."""
        return len(self.starts(i, self.compounds)) or 1

    def is_thing(self, i: int) -> bool:
        unit = tuple(self.stream[i:i + self.size(i)])
        return unit in self.names or bool(set(unit) & self.things)

    def thing_ending_at(self, j: int, parts: bool = False) -> int:
        """Words of the thing or mood whose last word is at ``j`` (0: none); with ``parts`` also of a part of the page or a subject."""
        known = self.names | self.moods | (self.parts if parts else set())
        size = next((n for n in (3, 2, 1) if j + 1 >= n and tuple(self.stream[j + 1 - n:j + 1]) in known), 0)
        if not size and j > 0 and self.stream[j] not in self.things and self.stream[j - 1] in _MOVES | {"moving"}:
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

    def item(self, i: int, longest: int = _NEAR) -> List[str]:
        """The words from ``i`` to the end of its item, at most ``longest``."""
        words = self.stream[i:i + longest]
        return words[:next((k for k, w in enumerate(words) if w in ENDS), len(words))]

    def said_before(self, i: int) -> List[str]:
        """The words before ``i`` in the same item, at most ``_NEAR``."""
        first = max(i - _NEAR, 0)
        return self.stream[next((k + 1 for k in range(i - 1, first - 1, -1) if self.stream[k] in ENDS), first):i]

    def blank(self, start: int, end: int) -> None:
        self.kept[start:end] = [w if w in ENDS else "" for w in self.kept[start:end]]

    # -- the four outcomes ----------------------------------------------

    def core(self, phrase: Phrase) -> Phrase:
        """The thing in a phrase, without what is said about it: the catalog knows no "cheesy carousel", but it knows carousels."""
        name = next((n for size in (3, 2, 1) for k in range(len(phrase) + 1 - size) for n in [phrase[k:k + size]] if n in self.names), None)
        if name and not set(phrase) & (MOTION_WORDS | WEBGL_WORDS):
            return name[:1] if name[0] == "dark" and set(name[1:]) <= _SCHEMES else name
        if phrase[:1] == ("dark",) and set(phrase[1:]) <= _SCHEMES:
            return phrase[:1]  # "no dark theme", "avoid dark backgrounds"
        if set(phrase) & (MOTION_WORDS | LIBRARY_WORDS):
            return phrase  # which kind of motion or library it is makes the difference
        thing = next((word for word in reversed(phrase) if word in self.things and (len(phrase) == 1 or word not in ("js", "javascript"))), None)
        return (thing,) if thing else phrase  # "anime js" is the name of a library, not JavaScript

    def refuse(self, phrase: Phrase, loud: bool = False) -> None:
        phrase = tuple("moving" if word in _MOVES else word for word in phrase)  # "no bouncing arrows"
        if loud and (set(phrase) & (MOTION_WORDS | WEBGL_WORDS) or phrase in self.moods):
            self.softened.append(phrase)
        else:
            self.refused.append(self.core(phrase))

    def refuse_outside(self, words: Sequence[str]) -> Phrase:
        """Add a refusal that is not part of the brief, take what it names out of the brief, and return it (empty: no words)."""
        phrase = tuple(w for w in words if w not in _CUES | _FILLERS | _LOUD) or tuple(words)
        phrase = ("three", "js") if phrase in (("three",), ("threej",)) else phrase
        if not phrase:
            return ()
        self.refuse(phrase, bool(set(words) & _LOUD))
        for known in {phrase, self.core(phrase)}:
            for i in occurrences(self.kept, known):
                self.blank(i, i + len(known))
        return self.core(phrase)

    def set_aside(self, start: int, end: int) -> None:
        """Leave out what is only mentioned, and remember it."""
        self.unclear.append(self.core(tuple(self.stream[start:end])))
        self.blank(start, end)

    # -- rules ----------------------------------------------------------

    def read(self) -> None:
        self.after_cues()
        i = 0
        while i < len(self.stream):
            i = max(self.before_cue(i), i + 1)
        self.doubt()

    def after_cues(self) -> None:
        """"webgl is not allowed", "motion: off", "glassmorphism is a hard no": what stands before the trigger is refused."""
        start = 0
        for end, word in enumerate(self.stream + ["."]):
            if word not in ENDS:
                continue
            segment = set(self.stream[start:end])
            if segment and segment <= _BARE and segment & _BARE_NO and not segment >= {"not", "none"}:  # "few, not none"
                before = self.said_before(start - 1)
                label = self.at(start - 1) == "," and set(before) - _BARE and not any(map(self.is_thing, range(start - 1 - len(before), start - 1)))  # "extras: none"
                if self.refuse_backwards(start - 2, parts=True) or not label and self.refuse_last_thing(start - 2):  # "WebGL? No", "We had x. Never again"
                    self.blank(start, end)
            else:
                for i in range(start, end):
                    if self.at(i + 1) in _IT and self.dislikes(i) and self.at(self.forward(i + 1, _IT)) in (",", ".", "and"):
                        if self.refuse_last_thing(i - 1):  # "we had parallax before and hated it"
                            self.blank(i, i + 2)
                    if self.at(i) in _OPPOSITE and self.at(i + 1) != "else" and not segment & (_THE_STATUS_QUO | {"was", "were"}):
                        self.refuse_last_thing(i - 1)  # "they suggested something minimal, that's the opposite of us"
                    size, plain = self.verdict(i, end)
                    if size:
                        j = self.back(i - 1, _LINKS)
                        if self.refuse_backwards(j if j >= start else start - 2, parts=plain, one=bool(_SINGULAR & set(self.stream[j + 1:i]))) or (
                                _IT & set(self.stream[j + 1:i]) and self.refuse_last_thing(j)):
                            self.blank(i, i + size)
                        break
            start = end + 1

    def verdict(self, i: int, end: int) -> Tuple[int, bool]:
        """(words of the trigger that starts here and follows its thing, whether it is a plain refusal); ``end`` is where its item ends."""
        for cues, places in ((_PLAIN_REFUSALS, _WHERE), (_AFTER_CUES, _WHERE), (_VERDICTS, _FOR_WHOM)):
            cue = self.starts(i, cues)
            rest = self.stream[i + len(cue):end]
            addressed = rest[:1] and rest[0] in places | {"and"} and (rest[0] != "to" or rest[1:2] and rest[1] in _FOR_WHOM)  # "no to gradients"
            if cue and (addressed or set(rest) <= _TAIL | {"too", "also", "please", "as", "well"}) and self.at(i - 1) != "not":  # "not boring"
                return len(cue), cues is _PLAIN_REFUSALS
        return 0, False

    def dislikes(self, i: int) -> bool:
        return self.at(i) in _DISLIKED or self.at(i) in _LIKED and bool({"not", "never", "nobody"} & set(self.stream[max(i - 3, 0):i]))

    def refuse_backwards(self, j: int, parts: bool = False, one: bool = False) -> bool:
        """Refuse the thing that ends at ``j`` and the list it closes ("gradients, glass and neon are out"). ``one``: the
        trigger speaks of one thing ("x, y is out"). What stands before a bare comma may be a wish, so that is unclear."""
        while j >= 0 and self.stream[j] in ENDS:
            j -= 1
        j = self.back(j, _LINKS | _LOOKS)
        found = closed = False
        while j >= 0:
            size = self.thing_ending_at(j, parts)
            if size:
                while self.stream[j] in MOTION_WORDS and j >= size and self.stream[j - size] in MOTION_TRIGGERS:
                    size += 1  # "scroll animations are not allowed"
                while parts and j >= size and (self.stream[j - size],) in self.parts and (self.stream[j],) in self.parts:
                    size += 1  # "the image gallery is not needed"
                if closed or not found:
                    self.refuse(tuple(self.stream[j + 1 - size:j + 1]))
                    self.blank(j + 1 - size, j + 1)
                else:
                    self.set_aside(j + 1 - size, j + 1)
                j, found = j - size, True
            elif found and self.stream[j] in ("and", "or", "nor"):
                j, closed = j - 1, True
            elif found and self.stream[j] in _TAIL | {"the", "any", "anything", "something"}:
                j -= 1
            elif found and closed and self.short_item(j):
                j = self.short_item(j)
            elif not found and not one and self.before_an_and(j):  # "parallax and auto-advancing slides are prohibited"
                k = self.before_an_and(j)
                self.set_aside(k + 1 - self.thing_ending_at(k), k + 1)
                break
            elif found and self.stream[j] == "," and (closed or not one) and self.only_names_things(self.said_before(j)):
                j -= 1
            else:
                break
        return found

    def short_item(self, j: int) -> int:
        """In "x, a popup chat or y are out" the item in the middle ends in a word that is no thing: where its thing ends (0: it has none)."""
        for k in range(j - 1, max(j - 3, 0), -1):
            if self.stream[k] in ENDS or self.stream[k] in ("and", "or", "nor"):
                break
            if self.thing_ending_at(k):
                return k
        return 0

    def before_an_and(self, j: int) -> int:
        """Where a thing ends that an "and" joins to the unknown words up to ``j`` (0: nowhere)."""
        k = next((k for k in range(j, max(j - 4, 0), -1) if self.stream[k] in _CUES | {"and", "or", ",", "."}), 0)
        return k - 1 if k > 1 and self.stream[k] in ("and", "or") and self.thing_ending_at(k - 1) else 0

    def refuse_last_thing(self, j: int, all_of_it: bool = False) -> bool:
        """Refuse the last thing named up to ``j``, which is what an "it" means, or all that is named there. It is in this
        clause or the one before, or further back when those in between speak of "it" as well."""
        found, spoken_of, clauses = False, False, 0
        for k in range(min(j, len(self.stream) - 1), max(j - 2 * _NEAR, -1), -1):
            word = self.stream[k]
            if word == "." and self.at(k - 1) != ".":
                if found or clauses and not spoken_of:
                    break
                clauses, spoken_of = clauses + 1, False
            elif self.kept[k] and self.thing_ending_at(k) and self.refuse_backwards(k):
                found = True
                if not all_of_it:
                    break
            spoken_of = spoken_of or word in _IT
        return found

    def only_names_things(self, words: Sequence[str]) -> bool:
        """Whether an item is things and nothing else: "the gradients", "glass cards and neon", not "we want gradients"."""
        rest, i, named = [w for w in words if w not in _PIECES | _LOOKS | _TAIL | _POINTING | {"any", "and", "or", "nor", "a", "an"}], 0, 0
        while i < len(rest):
            size = next((n for n in (3, 2, 1) if tuple(rest[i:i + n]) in self.names), int(rest[i] in self.things))
            if not size:
                return False
            i, named = i + size, named + 1
        return 0 < named <= 4

    def thing_after(self, i: int) -> bool:
        """Whether a thing the catalog knows comes next ("the heavy scroll animations"), and it is not told when to act."""
        decided = self.at(i - 1) in _DECIDED
        i = self.past_opinions(self.forward(i, _FILLERS | _LOUD | _POINTING | {"every"}))
        for k in range(i, i + len(self.item(i, 3))):
            if self.is_thing(k):
                return decided or self.at(k + self.size(k)) not in _WHILE
            if self.at(k) in _RESUMES | _CUES | {"and", "or"}:
                break
        return False

    def past_opinions(self, i: int) -> int:
        """Where the thing starts of which an opinion is given: "(the cliche of) green particles"."""
        while self.at(i) in _OPINIONS and self.at(i + 1) == "of":
            i = self.forward(i + 2, _POINTING)
        return i

    def goes_out(self, i: int) -> bool:
        """"keep the video out of it", but not "keep the video and leave the neon out"."""
        item = self.item(i + 1, 7)
        return "out" in item and not {"and", "or"} & set(item[:item.index("out")])

    def end_of_it(self, i: int) -> int:
        """Where an "it" that is all that follows ends (0: something else follows): "get rid of it", "we don't want that look", "rip it out"."""
        end = self.forward(i, _FILLERS | _IT | _AFTER_IT)
        return end if self.at(end) in (",", ".", "and") and _IT & set(self.stream[i:end]) else 0

    def said_by_the_client(self, i: int) -> bool:
        """Whether the clause up to ``i`` is no more than "we are", "I'm so" or nothing at all."""
        j = self.back(i - 1, _CLIENT_IS)
        return self.at(j) in _CLIENT or self.at(j) in (",", ".", "and")

    def cue_at(self, i: int) -> int:
        """Words of the trigger that starts here (0: none)."""
        word, following = self.at(i), self.at(i + 1)
        if not self.kept[i] or self.size(i) > 1:  # "stop motion studio": the word belongs to a fixed expression
            return 0
        phrase = self.starts(i, _PHRASE_CUES) or self.said_by_the_client(i) and self.starts(i, _SAID_BY_THE_CLIENT)
        if phrase and (self.thing_after(i + len(phrase)) or self.end_of_it(i + len(phrase))):
            return len(phrase)
        if word in _REMOVALS or word in _LOOSE_REMOVALS and (following in _POINTING | {"any", "all", "our", "your", "my", "every"} or "out" in self.item(i, 7)) or (
                word == "keep" and self.goes_out(i)):
            return int(self.thing_after(i + 1) or following in _IT | {"all"} and bool(self.end_of_it(i + 1)))
        if word in _LOOSE_REMOVALS:
            return int(following in _IT and bool(self.end_of_it(i + 1)))
        if word in ("less", "fewer"):  # "less corporate" and "fewer gradients", but not "less boring cards"
            unit = tuple(self.stream[i + 1:i + 1 + self.size(i + 1)])
            return int(unit in self.names | self.moods or bool(set(unit) & EFFECT_WORDS))
        if word not in _CUES or following in _NOT_A_REFUSAL.get(word, ()) or (following, self.at(i + 2)) in _NOT_A_REFUSAL_PAIRS:
            return 0
        if word == "not" and (following in _HESITATES or (following, self.at(i + 2)) == ("have", "to")):  # "it doesn't have to be minimal"
            self.open.add(i)
            return 0
        return 0 if self.at(i - 1) in ("a", "an") and not self.is_thing(i + 1) else 1  # "a zero trust dashboard" names a kind of thing

    def before_cue(self, i: int) -> int:
        """"no x, y or z": refuse the list after the trigger; returns where reading goes on."""
        size = self.cue_at(i)
        if not size:
            return i + 1
        cue, j = self.stream[i:i + size], i + size
        end = self.end_of_it(j)
        if end:  # "we had x. Get rid of it"
            self.points_back(i, end)
            if self.stream[end:end + 2] not in (["and", "anything"], ["and", "everything"], ["and", "all"]):
                return end
            j, size = end + 1, end + 1 - i  # "... and anything else 3d"
        while True:
            passed = self.forward(j, _FILLERS | _LOUD | (frozenset() if set(cue) <= _CUES else _POINTING))
            said = set(self.stream[j:passed]) | set(cue)
            loud = bool(said & (_LOUD | _LESS_OF_IT))
            j = self.past_opinions(passed)
            if "anything" in said | {"anything" if cue == ["nothing"] else ""} and self.at(j + 1) in ("with", "to", "on", "about", "involving") and not self.is_thing(j) and self.thing_after(j + 2):
                j = self.forward(j + 2, _POINTING)  # "do not do anything clever to the cursor"
            if self.at(j) in ENDS:
                flashy = said & _FLASHY
                if flashy:  # "nothing flashy", "not too aggressive"
                    self.blank(i, j)
                    self.softened += [("motion",)] + [(w,) for w in sorted(flashy) if (w,) in self.moods]
                else:
                    self.points_back(i, j)
                return j
            governs = set(cue) & _DENIES or self.at(j - 1) == "to" or self.at(j).endswith("ing")  # "do not drop the x", but "no drop shadows"
            if governs and (self.at(j) in _REMOVALS | _LOOSE_REMOVALS | _REFUSING_VERBS or self.at(j) in ("get", "getting") and self.starts(j + 1, _PHRASE_CUES)):
                self.insisted.update((j, j + 1))
                return j + 1 + len(self.starts(j + 1, _PHRASE_CUES))  # "do not remove the animations", "I would hate to lose it"
            if self.at(j) in _CUES:
                return j
            if self.at(j) in _DEFECT_VERBS or set(self.item(j, 4)) & _DEFECT_NOUNS:
                return j + 1  # "no layout shift", "do not reset input": a fault to avoid, not a thing refused
            end, phrase = self.phrase_at(j, 1 if cue == ["zero"] else 4)
            known = bool(phrase) and (self.is_thing(j) or bool(set(phrase) & self.things) or phrase in self.moods | self.parts)
            if phrase and known and self.turned_round(end):  # "no animations would be boring"
                self.set_aside(j, end)
            elif phrase:
                self.refuse(phrase, loud)
                if set(cue) <= {"not", "never"} and set(self.stream[i + size:j]) <= _TO_BE or not known and cue == ["without"] and self.at(j).endswith("ing"):
                    self.qualities.add(phrase)
            if not known and (set(cue) & _DENIES or cue == ["without"] and self.at(j).endswith("ing")):  # "without going for x"
                self.open.add(i)
            j = self.forward(end, _TAIL)
            self.blank(i, j)
            if self.at(j) in ("or", "nor") or self.at(j) in ("and", ",") and self.list_goes_on(j + 1, self.at(j) == ","):
                i, j, size = j, j + 1, 1
                continue
            while self.at(j) == "," and self.only_names_things([w for w in self.item(j + 1) if w != "please"]):  # "no x, y": y may be a wish
                k = j + 1 + len(self.item(j + 1))
                self.set_aside(j + 1, k)
                j = k
            return j

    def points_back(self, i: int, j: int) -> None:
        """A trigger without a thing of its own means the one before: "cute is not", "the x we do not want", "we had x. Get rid of it"."""
        before = self.said_before(i)
        if before[-1:] and before[-1] in ("if", "or", "why", "whether") or self.at(i) in _CUES and set(before) & _THE_STATUS_QUO:
            return  # "if not", "the current site does not have any"
        if self.refuse_backwards(i - 1) if before and self.at(i - 1) not in ENDS else False:
            self.blank(i, j)
        elif _IT & set(self.stream[i:j]) and self.refuse_last_thing(i - 1, bool(_ALL_OF_IT & set(self.stream[i:j]))):
            self.blank(i, j)

    def phrase_at(self, j: int, longest: int) -> Tuple[int, Phrase]:
        """(end, words) of the refused thing that starts at ``j``: after a thing come only more things and the piece it dresses."""
        phrase, seen = [], False  # type: List[str], bool
        while len(phrase) < (4 if seen else longest) and self.at(j) not in _RESUMES | _CUES | {"and", "or", ",", "."}:
            here = self.is_thing(j) and (self.at(j) not in self.subjects or set(phrase) <= LIBRARY_KINDS)
            moving_thing = bool(phrase) and phrase[-1] in MOTION_WORDS and self.at(j) in MOTION_KINDS  # "animated gifs", "moving backgrounds"
            piece = seen and self.at(j) in _PIECES
            if seen and not here and not moving_thing and not piece and self.at(j) not in _TAIL or phrase and not here and self.at(j) in self.subjects and not self.subjects & set(phrase):
                break  # after unknown words comes what the site is about ("zero waste grocery shop", but "no food photography")
            end = j + self.size(j)
            if self.at(j) not in _TAIL:
                phrase.extend(self.stream[j:end])
            j, seen = end, seen or here
        return j, tuple(phrase)

    def list_goes_on(self, k: int, comma: bool) -> bool:
        """After "," or "and": another refused thing, or a list that an "or" closes ("no x, y or z"). After a comma a thing on its
        own is not enough: "no x, y" may ask for y."""
        k = self.forward(k, frozenset(["any", "the"]))
        if self.at(k) in _RESUMES | _NEW_ITEM | _CUES | {".", ","}:
            return False
        item = self.item(k)
        if self.is_thing(k) and (not comma or "and" in item and self.only_names_things(item)):
            return not _STATES & set(item)  # "and animations are welcome"
        rest = self.stream[k:k + 8]
        return next((w in ("or", "nor") for w in rest if w in ("or", "nor", ".") or w in _RESUMES or w in _CUES), False)

    # -- doubt ----------------------------------------------------------

    def doubt(self) -> None:
        """Set aside the looks that the brief mentions without asking for them, unless it asks for them elsewhere."""
        i = 0
        while i < len(self.stream):
            size = self.size(i)
            unit = tuple(self.stream[i:i + size])
            look = unit in self.plain_names or bool(set(unit) & (EFFECT_WORDS | WEBGL_WORDS | MOTION_WORDS)) or self.at(i) == "dark"
            if self.kept[i] and (look or unit in self.moods or set(unit) & self.tools or unit in self.packages) and (
                    not self.asked_for(i, i + size, look) or look and self.core(unit) in self.refused and not _INSISTS & set(self.said_before(i))):
                self.set_aside(i, i + size)
            i += size
        self.unclear = [thing for thing in dict.fromkeys(self.unclear) if thing not in self.refused and not occurrences(self.kept, thing)]

    def asked_for(self, start: int, end: int, look: bool) -> bool:
        """False when the item turns the thing round ("a site without it would be boring"), looks back ("we had it before") or
        only says what is there ("our homepage has a carousel")."""
        if self.denied_before(start) or self.turned_round(end) or self.at(start - 1) in _OPINIONS or self.is_second_to_another(start):
            return False
        if set(self.stream[start:end]) & self.tools or tuple(self.stream[start:end]) in self.packages:
            return True  # what a site is built with today is what it will be built with
        before, after = self.said_before(start), self.item(end)
        if any(w in _LIKED_IT and after[k + 1:k + 2] and (after[k + 1] in _IT or after[k + 1:k + 3] == ["to", "keep"]) for k, w in enumerate(after)):
            return True  # "our old site was retro and people loved it"
        if self.looks_back(before, after):
            return False
        return not look or self.is_a_wish(start, end, before)

    def denied_before(self, start: int) -> bool:
        """Whether a refusal earlier in the item reaches this far: "we don't want a site that looks like x"."""
        for k in range(start - 1, start - 1 - len(self.said_before(start)), -1):
            word, following = self.at(k), self.at(k + 1)
            if k in self.open:
                return True
            if word in ("so", "then", "just", "only", "instead", "also") or word == "and" and following in _RESUMES | _NEW_ITEM:
                return False  # "we don't sell online and want a retro look"
            if word in ("in", "on", "at", "across") and following in _OURS | {"this"}:
                return False  # "no ads on our calm site"
        return False

    def is_second_to_another(self, start: int) -> bool:
        """Whether something else is preferred: "more x than y", "closer to x than to y"."""
        j = self.back(start - 1, _POINTING | {"to", "a", "an", "of", "like"})
        return self.at(j) == "than" and bool({"more", "closer", "rather", "sooner", "better"} & set(self.said_before(j)))

    def turned_round(self, end: int) -> bool:
        """Whether the rest of the item denies or runs down what stands before it: "x is not subtle", "x would be a mistake"."""
        item = self.item(end)
        for k, word in enumerate(item):
            following = item[k + 1] if k + 1 < len(item) else "."
            if word in _SUBORDINATE or word == "and" and following in _RESUMES | _CUES | _NEW_ITEM | {"the", "do"}:
                return False  # "x that does not shout", "x and no y"
            if word == "not" and following in _OPINIONS:
                return False  # "x is not boring"
            linked = bool(set(item[max(k - 4, 0):k]) & (_STATES | {"look", "feel", "turn", "turned"}))
            if word in ("not", "never", "nobody") and not set(item[max(k - 1, 0):k]) & _BINDS and following not in ("only", "just") and end + k not in self.insisted:
                return linked or word == "nobody"
            if word in _OPINIONS and linked or word in _HURTS and k < 2 and (word != "slow" or following in ("down", "the", "everything", "it")):  # "x hurts readability"
                return True
            if word == "too" and following not in (",", ".", "and", "please", "for", "on", "in") and "not" not in item[:k]:  # "we find x too harsh"
                return True
        return False

    def looks_back(self, before: Sequence[str], after: Sequence[str]) -> bool:
        """Whether the item tells of the past or of somebody else: "our old site was retro", "competitors use it", "we tried it"."""
        now = next((k for k, w in enumerate(before) if w in _THE_STATUS_QUO and (w != "last" or before[k + 1:k + 2] and before[k + 1] in _PERIODS | _SITES | {"agency", "designer"})), len(before))
        told = next((k for k in range(len(before) - 1, now, -1) if before[k] in _STATES | _HAPPENED | _PROPOSED | {"look", "feel", "use"}), None)
        if told is None:  # "we used to have", "they suggested something"
            told = next((k for k, w in enumerate(before) if w in _PROPOSED or w in _NAGS and before[max(k - 1, 0)] in ("keep", "kept") or w == "used" and before[k + 1:k + 2] == ["to"] and before[k + 2:k + 3] and before[k + 2] in _HAS_BEEN), None)
        if told is not None:
            return not _WISHES & set(before[told:])
        return after[:1] and after[0] in ("was", "were") or tuple(after[:4]) in _WHAT_WE_HAVE or any(w == "last" and after[k + 1:k + 2] and after[k + 1] in _PERIODS or w == "ago" for k, w in enumerate(after))

    def is_a_wish(self, start: int, end: int, before: Sequence[str]) -> bool:
        """False for "brutalism is timeless", "nuke the gradients", "our homepage has a carousel", "the video there is slow"."""
        after = self.forward(end, _LOOKS)
        named = tuple(self.stream[start:end]) in self.plain_names or self.at(start) == "dark"
        said = self.item(end if self.at(end) in ("look", "feel") and self.at(end + 1) != "." else after)
        if named and said[1:] and said[0] in _STATES | {"look", "feel"}:  # not "dark mode only"
            rest = {w for k, w in enumerate(said) if w != "like" or said[k - 1] not in ("look", "feel")}  # "dark feels like a nightclub"
            return bool(rest & _WELCOME) and not rest & _CUES
        verb = self.back(start - 1, _POINTING | {"a", "an", "all", "very", "really", "quite", "full", "big", "huge", "lot", "of", "some", "nice"})
        in_mind = self.stream[after:after + 2] == ["in", "mind"]
        if self.at(start) in ("animate", "move") and self.at(start - 1) in _POINTING:
            return self.at(start - 2) not in ("anything", "everything", "thing", "stuff")  # "charts that animate as they appear"
        if self.at(verb) in _HAPPENED and "if" not in before:  # "we would love it if the page used webgl"
            return in_mind
        if self.at(verb) in ("have", "has", "is", "use", "ha") and not set(self.stream[start:end]) & _ASSETS and not (_WISHES | {"can", "could", "to"}) & set(before):
            owner = self.said_before(verb)
            if len(owner) > 1 and owner[-1] in _SITES and owner[-2] in _OURS or owner[-1:] == ["we"] and self.at(verb) != "is" or owner[-1:] == ["there"]:
                return in_mind  # "our homepage has a carousel", "we have a carousel", "there is a carousel"
        pointed = bool(_POINTING & set(self.stream[verb + 1:start]))
        if pointed and self.at(after) in ("there", "here"):
            return False
        if self.stream[max(verb - 1, 0):verb + 1] in (["easy", "on"], ["light", "on"]):
            return False
        alone = self.at(after) in {",", ".", "and", "or"} | (_RESUMES - _WHILE) | _TAIL
        return not (pointed and alone and self.at(verb) not in _LEADS | {",", "."} and verb not in self.insisted)


_WHAT_WE_HAVE = frozenset([("is", "what", "we", "have"), ("is", "what", "we", "had"), ("is", "what", "there", "is")])
_HAS_BEEN = frozenset("have be look use do feel".split())  # "we used to have it", not "a form used to book"
