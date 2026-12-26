"""What a brief refuses, and what it leaves unclear.

The method is that of NegEx and ConText, which read clinical notes: find the things a text names, find the words that turn
them round (a trigger), and let the scope of a trigger decide. It works on the words of ``dslib/brief_stream.py``, in which ","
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

from dslib.brief_mentions import is_turned_round, set_aside_mentions
from dslib.brief_negators import settle
from dslib.brief_stream import ENDS, NEAR, Words, occurrences
from dslib.brief_words import (CUES, EFFECT_WORDS, IT, LIBRARY_KINDS, LIBRARY_WORDS, LOOKS, MOTION_KINDS, MOTION_TRIGGERS, MOTION_WORDS, MOVES, NEW_ITEM, OPINIONS, POINTING, REFUSING_VERBS,
                               RESUMES, STATES, STATUS_QUO, TAIL, WEBGL_WORDS, WHILE, Phrase, phrases)

# Triggers before what they refuse. Those of CUES refuse whatever follows.
_DENIES = REFUSING_VERBS | frozenset("not never nobody nothing neither".split())  # these deny a whole statement, not only the thing next to them
# These have other uses, so they refuse only a thing the catalog knows: "remove the animations", not "remove pet hair". The
# second set also needs a "the" or "all" in between: "drop shadow", "cut glass" and "stop motion" refuse nothing.
_REMOVALS = frozenset("remove removed removing retire retired retiring eliminate eliminated eliminating reject rejected refuse refused scrap scrapped scrapping dump dumped dumping abandon abandoned abandoning "
                      "replace replaced replacing swap swapped swapping banish banished banned vetoed veto axe axed delete deleted deleting erase erased minus sans unlike goodbye kein keine keinen ohne sin zonder geen senza anti".split())
_DECIDED = frozenset("banned vetoed rejected refused banished axed scrapped dumped abandoned eliminated".split())  # no "when" makes these a behaviour
_LOOSE_REMOVALS = frozenset("drop dropped dropping cut cutting kill killed killing lose losing stop stopping hold forget quit bin rip strip throw threw take leave".split())
# "drop gradients", "let us cut parallax": before one of the second set they are an order, but not in "a cut glass bowl"
_DROPS = frozenset("drop cut kill lose quit stop forget bin toss chuck trash junk nuke".split())
_ORDERS = frozenset(ENDS) | frozenset("please pls and or to just let us s then so also now simply should must shall can could will would we i you".split())
_CUT_TO = WHILE | frozenset("to into onto by down".split())  # "cut video to ten seconds"
_TAKES_OUT = frozenset("count kick chuck toss shut pull put get want vote".split())  # with an "out" behind it
_IN_THE_BIN = phrases("in the bin|in the trash|in the garbage")
_PHRASE_CUES = phrases("turn off|switch off|rather than|instead of|away from|rid of|tired of|sick of|bored of|bored with|bored by|enough of|enough with|fed up with|"
                       "spare me|spare us|save me from|save us from|devoid of|unhappy with|disappointed with|disappointed by|disappointed to see|annoyed by|annoyed with|had it with|seen enough|stop it with|quit it with|opposite of|reverse of|contrary to|away with|up to here with|opposed to|allergic to|hands off|goodbye to|forget about|never mind|stop using|stop with|quit using|quit with|move on from|moving on from|"
                       "complain about|complained about|complaining about|complaint about|"
                       "clear of|free of|free from|pass on|decided against|decide against|advise against|made against|voted against|vote against|rule out|ruled out|thumb down for|thumb down on|thumb down to|beat|trump|outweigh|too many|too much|as little|as few|hardly any|barely any|no more")
_TURNS_FROM = frozenset(phrases("rather than|beat|trump|outweigh|instead of|rid of|tired of|sick of|bored of|bored with|bored by|enough of|fed up with|had it with|seen enough|no more|opposite of|reverse of|contrary to"))  # a mood as well
_CHANGES = frozenset("switch switching switched change changing changed go going went shift shifting shifted migrate migrating migrated convert converting converted transition transitioning pivot take bring".split())
_BEHAVIOUR = frozenset("hover scroll scrolling click tap load when while as".split())  # "the card goes from glass to solid on hover"
# ... and these only as the statement itself: "done with minimalism", "we are over gradients", but not "a logo done with gradients"
_SAID_BY_THE_CLIENT = phrases("done with|finished with|through with|so over|over|against")
_CLIENT = frozenset("we i they everyone everybody client boss team".split())
_CLIENT_IS = frozenset("are am re m d ll is ve have has been be to would like want ready so very totally just really completely strongly dead firmly quite pretty".split())
_NOT_A_REFUSAL = {"not": frozenset("only just least yet".split()), "no": frozenset("matter idea problem worry doubt code offence offense wonder surprise joke kidding".split())}
_NOT_A_REFUSAL_PAIRS = frozenset([("more", "than"), ("less", "than"), ("fewer", "than")])
_HESITATES = frozenset("sure necessarily certain convinced decided".split())  # after "not": neither a wish nor a refusal
_FILLERS = frozenset("any a an the so very of at use using used want wanting wanted need needing needed include including add adding have having do doing make making "
                     "show put be being it its to for with more some look looking feel like liked kind sort fan that anything which going go way too much many "
                     "allow allowing permit support let expect plan planning intend dare think consider considering bother try trying aiming attempting lot please longer another one single overly super stand bear tolerate abide love loved enjoy see should must may ever all our your my".split())
_HAVE_IT = frozenset("have use add include get show contain put feature start build create look looking feel feeling become".split())
_TO_BE = frozenset("so very too that be look looking feel super overly ever".split())  # "should not look too static"
_LOUD = frozenset("flashy unnecessary excessive distracting heavy aggressive crazy gratuitous intense wild big complex expensive fancy annoying".split())
_FLASHY = frozenset("flashy aggressive crazy wild fancy intense".split())  # on its own ("nothing flashy") it asks for calm
_LESS_OF_IT = frozenset("too much many less fewer few little hardly barely".split())
# After the refused thing, any of these starts something the brief does want again.
_TAKES_UP = frozenset("adore embrace try go bring follow apply choose pick enjoy push explore".split())  # "no popups and embrace neon"
_WITHOUT_IT = frozenset("go goe goes do does live manage fine better happy happier be".split())  # "x ruined it, so we go without"
_PIECES = frozenset("background backdrop text border button card hero header headline banner footer image photo logo icon overlay panel".split())  # "no video backgrounds"
_SCHEMES = frozenset("background theme design style look aesthetic scheme palette colour color ui page site website layout interface screen mode".split())
_DEFECT_NOUNS = frozenset("problem issue error bug shift jank flash flicker delay lag clutter confusion friction regression failure violation "
                          "warning overlap overlapping overflow overflowing sickness seizure epilepsy risk".split())
_DEFECT_VERBS = frozenset("sacrifice sacrificing compromise compromising losing break breaking broken hurt hurting affect affecting block blocking "
                          "clear reset crash jump overlap disappear freeze reload cover hide shift slow distract".split())

# Triggers after what they refuse. The first group is a plain refusal, which also refuses a part of the page ("a blog is not
# needed"); like the second it may say where it applies ("not allowed on this site"). The third are opinions, which end the
# clause or say for whom ("a mistake for a law firm").
_PLAIN_REFUSALS = phrases("not approved|removed|taken off|taken down|come out|pulled|deleted|dropped|ditched|stripped|overruled|not allowed|not wanted|unwelcome|not included|not acceptable|not ok|not okay|not desired|undesired|not needed|not required|not permitted|not welcome|not necessary|not essential|not an option|not for us|forbidden|banned|prohibited|"
                          "disallowed|not happening|not invited|out of place|unwanted|unnecessary|out of scope|out of the question|off the table|not what we want|avoided|vetoed|rejected|scrapped|excluded|omitted|"
                          "no longer wanted|no longer needed|off the page|off the site|off the screen|off the list|off my list|off our list|over my dead body|can go|has to go|have to go|need to go|must go|should go|left out|taken out|crossed out|crossed off|kept out|kept off|stay out|staying out|stay away|stay off|rid of|in the bin|in the trash|in the garbage|thumb down")
_AFTER_CUES = phrases("not important|not appropriate|not belong|no place|no business|not our thing|not our style|is out|are out|ruled out|turned off|switched off|disabled|inappropriate|off|overdone|overused|"
                      "outdated|dated|voted down|turned down|shot down|overkill|too much|gone|off limit|off limits")
_VERDICTS = phrases("no|nope|nah|hard no|hard pass|beyond us|beyond me|big no|no no|no go|no way|no thank|not us|not it|not great|not good|not ideal|not right|not what we need|not what i want|not work|"
                    "not fit|not suit|never work|need not apply|not be there|not be present|not be visible|not be included|not appear|nothing for me|nothing for us|goes against|go against|is against|are against|hater|clashe with|clash with|conflict with|not on my watch|failed|flopped|backfired|cheap|mistake|bad idea|terrible idea|wrong|boring|annoying|distracting|tacky|cheesy|ugly|awful|terrible|horrible|cliche|overrated|passe|played out|old hat|"
                    "old news|off brand|unprofessional|dead|hated|remove|delete|last year|last decade|last season|last century|"
                    "make me sick|make me dizzy|make me cringe|last thing we want|last thing we need|last thing i want|last thing i need|%s"
                    % "|".join("not %s %s" % (whose, what) for whose in ("my", "our", "their") for what in ("thing", "style", "vibe", "taste", "brand", "cup of tea")))
_NO_AND_NOTHING_ELSE = phrases("no|nope|nah")
# "must not be part of this", "should never appear": it is not to be there at all. With any other word behind it that says how
# it has to be ("must not be on top of the text", "should not appear twice")
_BOUND = frozenset("must should may shall could would will to can".split())
_ON_THE_WAY_THERE = frozenset("be ever even go get come end up a an".split())
_THERE = frozenset("part on in here used included feature featured appear exist happen present shown seen found visible added there near anywhere live".split())
_NOT_SEEN = frozenset("shown seen found visible present there appear exist".split())  # after "can not" that is a fault
_ANYWHERE = frozenset("anywhere here there at all ever on in the our my your this any of it please again whole final new version redesign build design layout project product team us".split())
_PLACES = frozenset("page site website homepage app screen web shop store".split())
_FOR_WHOM = frozenset("from for here now already anymore honestly to us our me my".split())
_WHERE = _FOR_WHOM | {"on", "in", "by", "at", "be", "being"}
_FOR_A_WHILE = frozenset("off disabled".split())
_SOME_SCREENS = frozenset("phone mobile tablet small smaller touch old older slow slower low handheld".split())
_WHICH_ONE = frozenset("a an any all some every each our your my current old new so and also please".split())
_TO_THE_END = frozenset("too also please as well entirely completely altogether totally fully forever".split())
_LINKS = frozenset("please something what want prefer live is are be been being was were stay remain keep kept should must will would can could may might to strictly completely entirely totally also look feel seem really best "
                   "probably just simply definitely so very bit a an the such kind of always still all both badly now pretty quite rather too has have had does do did it that they those this s staying about around "
                   "get got as by itself we i client customer user people nobody everyone".split())
_SINGULAR = frozenset("is was has does it".split())
_ALL_OF_IT = frozenset("both them they those these all".split())  # more than one thing
_AFTER_IT = frozenset("after out off away all again please anymore either altogether completely entirely now look style design kind of stuff at too".split())
_OPPOSITE = frozenset("opposite reverse contrary nowhere".split())
_DISLIKED = frozenset("hate hated dislike disliked loathe loathed despise despised regret regretted dropped scrapped ditched removed abandoned rejected vetoed binned killed".split())
_LIKED = frozenset("like liked love loved want wanted enjoy enjoyed stand need".split())  # with a "not" before: "did not like it"
_BARE = frozenset("hmm um uh well honestly look sorry would rather prefer you do did no none off not never nope nah without yet absolutely definitely probably please thank way a fan chance big huge hell god ever really again at all say said think so we i they client here for us me this now today time project page site one on our the website homepage app web pls of in course certainly happening slightest "
                  "million year any more anymore longer good grief heaven lord gosh oh dear".split())
_BARE_NO = frozenset("no none off not never nope nah without".split())
_TAKE_IT_AWAY = frozenset("remove removed delete deleted".split())  # as a sentence of their own: "the intern added x. Please remove"
_WISHED = frozenset("want need like love stand again".split())
# the end of an item that says how it went on with the thing before it: "they asked for neon. We refused", "... but changed their mind"
_TURNED_DOWN = phrases("do not|refused|declined|objected|disagreed|vetoed|overruled|said no|say no|said never|not convinced|not having it|there is none|there are none|none of it|none of that|none of them|none of those|doubt it|think not|guess not|hope not|did not|does not|would not|"
                       + "|".join("changed %s mind" % whose for whose in "my our your his her its their".split()))
_FREE_OF_CHARGE = frozenset("of download downloadable trial shipping delivery plan tier consultation software template theme resource kit version account sample estimate quote ebook font icon asset demo "
                            "lesson class workshop entry parking wifi".split())  # "a gradient free download"


class Reader(Words):
    """Applies the rules above to one word stream."""

    def __init__(self, stream: Sequence[str], names: Mapping[Phrase, bool], packages: AbstractSet[Phrase] = frozenset()):
        super().__init__(stream, names, packages)
        settle(self)
        self.kept = list(self.stream)  # the words of refused and unclear things, and their triggers, are blanked
        self.refused: List[Phrase] = []
        self.softened: List[Phrase] = []  # less of it, not none: "no flashy animations", "not too corporate"
        self.qualities: Set[Phrase] = set()  # what follows a bare "not" ("not boring"): unless the word is known, it names nothing to leave out
        self.unclear: List[Phrase] = []
        self.insisted: Set[int] = set()  # verbs under a "not": "do not remove the ..." asks for it
        self.open: Set[int] = set()  # triggers that deny a statement without naming a thing in it: they cast doubt on the rest of the item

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
        phrase = tuple("moving" if word in MOVES else word for word in phrase)  # "no bouncing arrows"
        if loud and (set(phrase) & (MOTION_WORDS | WEBGL_WORDS) or phrase in self.moods):
            self.softened.append(phrase)
        else:
            self.refused.append(self.core(phrase))

    def refuse_outside(self, words: Sequence[str]) -> Phrase:
        """Add a refusal that is not part of the brief, take what it names out of the brief, and return it (empty: no words)."""
        phrase = tuple(w for w in words if w not in CUES | _FILLERS | _LOUD) or tuple(words)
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
        set_aside_mentions(self)

    def after_cues(self) -> None:
        """"webgl is not allowed", "motion: off", "glassmorphism is a hard no": what stands before the trigger is refused."""
        start = 0
        for end, word in enumerate(self.stream + ["."]):
            if word in ENDS:
                if end > start and not self.is_an_answer(start, end):
                    self.is_said_of(start, end)
                start = end + 1

    def is_an_answer(self, start: int, end: int) -> bool:
        """An item that only speaks of the thing before it: "WebGL? No", "We had x. Never again", "They wanted x. We refused"."""
        said, refused = self.stream[start:end], False
        segment = set(said)
        if segment & _TAKE_IT_AWAY and segment <= _TAKE_IT_AWAY | {"please", "pls"} and self.at(start - 1) == "." and (self.at(end) == "." or self.at(end + 1) in ("please", "pls")):
            segment, said = {"no"}, ["no"]
        if segment <= _BARE and segment & _BARE_NO and not segment >= {"not", "none"}:  # "few, not none"
            before = self.said_before(start - 1)
            names = any(map(self.is_thing, range(start - 1 - len(before), start - 1)))
            label = self.at(start - 1) == "," and set(before) - _BARE and not names  # "extras: none"
            refused = not names and self.refuse_backwards(start - 2, parts=True) or not label and self.refuse_last_thing(start - 2)
        elif len(said) <= 8 and not {"if", "or", "why", "whether", "when"} & segment and any(tuple(said[-len(p):]) == p for p in _TURNED_DOWN) and not any(map(self.is_thing, range(start, end))):
            refused = self.refuse_last_thing(start - 2)
        else:
            return False
        if refused:
            self.blank(start, end)
        return True

    def is_said_of(self, start: int, end: int) -> None:
        """An item in which a trigger follows its thing: "x is out", "we had x and hated it", "keep it x free"."""
        segment = set(self.stream[start:end])
        for i in range(start, end):
            word, following = self.at(i), self.at(i + 1)
            if word == "free" and following not in _FREE_OF_CHARGE and self.thing_ending_at(i - 1) and self.refuse_backwards(i - 1):
                self.blank(i, i + 1)
            if following in IT and self.dislikes(i) and self.at(self.forward(i + 1, IT)) in (",", ".", "and") and self.refuse_last_thing(self.before_who(i)):  # "we had x and hated it"
                self.blank(i, i + 2)
            if word in _OPPOSITE and following != "else" and not self.names_something(i + 2) and not segment & (STATUS_QUO | {"was", "were"}):
                self.refuse_last_thing(i - 1)  # "they suggested something minimal, that's the opposite of us"
            size, plain = self.verdict(i, end)
            if size:
                j = self.back(i - 1, _LINKS)
                if self.at(j) in ("not", "never"):
                    break  # "x is not at all out of place"
                if self.at(j) == "and" and plain and self.refuse_last_thing(j - 1):  # "x is fine in the logo and never on the website", "x came up and was rejected"
                    self.blank(i, i + size)
                    break
                if self.refuse_subject(start, j) or self.refuse_backwards(j if j >= start else start - 2, parts=plain, one=bool(_SINGULAR & set(self.stream[j + 1:i]))) or (
                        (j < start or IT & set(self.stream[j + 1:i])) and self.refuse_last_thing(j)):
                    self.blank(i, i + size)
                break

    def refuse_subject(self, start: int, j: int) -> bool:
        """"the x in your first draft (should go)": what stands between the thing and its trigger only says where it is."""
        i = self.forward(start, POINTING | _WHICH_ONE)
        end = i + self.size(i)
        if j < end or not self.is_thing(i) or self.at(end) not in ("in", "on", "at", "of", "from", "behind", "for") or any(map(self.is_thing, range(end, j + 1))):
            return False
        self.refuse(tuple(self.stream[i:end]))
        self.blank(i, end)
        return True

    def before_who(self, i: int) -> int:
        """Where to look back from a verb with an "it": before its subject, which may be a word that counts elsewhere ("engineering vetoed it")."""
        return i - 2 if (self.at(i - 1),) in self.moods else i - 1

    def verdict(self, i: int, end: int) -> Tuple[int, bool]:
        """(words of the trigger that starts here and follows its thing, whether it is a plain refusal); ``end`` is where its item ends."""
        for cues, places in ((_PLAIN_REFUSALS, _WHERE), (_AFTER_CUES, _WHERE), (_VERDICTS, _FOR_WHOM)):
            cue = self.starts(i, cues)
            rest = self.stream[i + len(cue):end]
            if cue and cue[-1] in _FOR_A_WHILE and rest[:1] == ["on"] and rest[1:2] and rest[1] in _SOME_SCREENS:
                return 0, False  # "switch that off on phones": elsewhere it stays
            addressed = rest[:1] and rest[0] in places | {"and"} and (rest[0] != "to" or rest[1:2] and rest[1] in _FOR_WHOM)  # "no to gradients"
            if cue and (addressed or set(rest) <= TAIL | _TO_THE_END) and self.at(i - 1) != "not":  # "not boring"
                return len(cue), cues is _PLAIN_REFUSALS or cue in _NO_AND_NOTHING_ELSE  # "page transitions no"
        shut_out = self.shut_out(i, end)
        return shut_out, bool(shut_out)

    def shut_out(self, i: int, end: int) -> int:
        """Words of the statement from the "not" at ``i`` when it says that the thing before is not to be there at all."""
        if self.at(i) not in ("not", "never") or self.at(i - 1) not in _BOUND and (self.at(i), self.at(i + 1)) not in (("never", "on"), ("never", "in")):
            return 0
        k = self.forward(i + 1, _ON_THE_WAY_THERE)
        if k >= end or self.at(k) not in _THERE or self.at(i - 1) == "can" and self.at(k) in _NOT_SEEN:
            return 0
        rest = [w for w in self.stream[k + 1:end] if w not in _ANYWHERE | _PLACES]
        return 0 if len(rest) > int(self.at(end - 1) in _PLACES) else end - i  # "on the club page"

    def dislikes(self, i: int) -> bool:
        return self.at(i) in _DISLIKED or self.at(i) in _LIKED and bool({"not", "never", "nobody"} & set(self.stream[max(i - 3, 0):i]))

    def refuse_backwards(self, j: int, parts: bool = False, one: bool = False) -> bool:
        """Refuse the thing that ends at ``j`` and the list it closes ("gradients, glass and neon are out"). ``one``: the
        trigger speaks of one thing ("x, y is out"). What stands before a bare comma may be a wish, so that is unclear."""
        while j >= 0 and self.stream[j] in ENDS:
            j -= 1
        j = self.back(j, _LINKS | LOOKS)
        found, closed, first = False, False, max(j - 2 * NEAR, 0)
        while j >= first:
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
            elif found and self.stream[j] in TAIL | {"the", "any", "anything", "something"}:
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
        k = next((k for k in range(j, max(j - 4, 0), -1) if self.stream[k] in CUES | {"and", "or", ",", "."}), 0)
        return k - 1 if 1 < k < j and self.stream[k] in ("and", "or") and self.thing_ending_at(k - 1) else 0

    def refuse_last_thing(self, j: int, all_of_it: bool = False) -> bool:
        """Refuse the last thing named up to ``j``, which is what an "it" means, or all that is named there. It is in this
        clause or the one before, or further back when those in between speak of "it" as well."""
        found, spoken_of, clauses = False, False, 0
        for k in range(min(j, len(self.stream) - 1), max(j - 2 * NEAR, -1), -1):
            word = self.stream[k]
            if word == "." and self.at(k - 1) != ".":
                if found or clauses and not spoken_of:
                    break
                clauses, spoken_of = clauses + 1, False
            elif self.kept[k] and self.thing_ending_at(k) and self.refuse_backwards(k):
                found = True
                if not all_of_it:
                    break
            elif not all_of_it and word not in ENDS and not self.kept[k] and self.thing_ending_at(k):
                return True  # it is settled already: "they kept pushing x and we said no, and we still say no"
            spoken_of = spoken_of or word in IT
        return found

    def only_names_things(self, words: Sequence[str]) -> bool:
        """Whether an item is things and nothing else: "the gradients", "glass cards and neon", not "we want gradients"."""
        rest, i, named = [w for w in words if w not in _PIECES | LOOKS | TAIL | POINTING | {"any", "and", "or", "nor", "a", "an"}], 0, 0
        while i < len(rest):
            size = next((n for n in (3, 2, 1) if tuple(rest[i:i + n]) in self.names), int(rest[i] in self.things))
            if not size:
                return False
            i, named = i + size, named + 1
        return 0 < named <= 4

    def thing_after(self, i: int) -> bool:
        """Whether a thing the catalog knows comes next ("the heavy scroll animations"), and it is not told when to act."""
        decided = self.at(i - 1) in _DECIDED
        i = self.past_opinions(self.forward(i, _FILLERS | _LOUD | POINTING | {"every"}))
        for k in range(i, i + len(self.item(i, 3))):
            if self.is_thing(k):
                return decided or self.at(k + self.size(k)) not in WHILE
            if self.at(k) in RESUMES | CUES | {"and", "or"}:
                break
        return False

    def names_something(self, i: int) -> bool:
        """Whether a thing or a mood comes next: "(tired of) the corporate look"."""
        return self.thing_after(i) or self.is_mood(self.forward(i, _FILLERS | _LOUD | POINTING))

    def past_opinions(self, i: int) -> int:
        """Where the thing starts of which an opinion is given: "(the cliche of) green particles"."""
        while self.at(i) in OPINIONS and self.at(i + 1) == "of":
            i = self.forward(i + 2, POINTING)
        return i

    def past_whom(self, i: int) -> int:
        """Where the thing starts after somebody who is not to have it: "(we don't want) you to add x", "(don't let) it look like x"."""
        item = self.item(i, 7)
        k = next((k for k, w in enumerate(item) if w in _HAVE_IT or w in CUES or self.is_thing(i + k)), 0)
        return self.forward(i + k + 1, _FILLERS | _LOUD | POINTING) if 0 < k and item[k] in _HAVE_IT and self.names_something(i + k + 1) else i

    def is_dropped(self, i: int) -> bool:
        """"drop gradients", "we should cut parallax", but not "a cut glass bowl", "cut video to ten seconds" or "we lose gradients in Safari"."""
        return self.at(i) in _DROPS and self.is_thing(i + 1) and self.at(i + 1 + self.size(i + 1)) not in _CUT_TO and (
            self.at(i - 1) in _ORDERS and (self.at(i) != "lose" or self.at(i - 1) not in ("we", "i", "you")))

    def goes_out(self, i: int) -> bool:
        """"keep the video out of it", "kick the video out", but not "keep the video and leave the neon out" or "want a video for showing off"."""
        if self.at(i) in _TAKES_OUT:
            k = self.forward(i + 1, _FILLERS | _LOUD | POINTING)
            k += self.size(k)
            return self.at(k) in ("out", "away") or bool(self.starts(k, _IN_THE_BIN))
        item = self.item(i + 1, 7)
        out = next((k for k, w in enumerate(item) if w in ("out", "away", "off")), 0)
        return self.at(i) == "keep" and bool(out) and not {"and", "or"} & set(item[:out])

    def end_of_it(self, i: int) -> int:
        """Where an "it" that is all that follows ends (0: something else follows): "get rid of it", "we don't want that look", "rip it out"."""
        end = self.forward(i, _FILLERS | IT | _AFTER_IT)
        return end if self.at(end) in (",", ".", "and") and IT & set(self.stream[i:end]) else 0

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
        if phrase and ((self.names_something if phrase in _TURNS_FROM else self.thing_after)(i + len(phrase)) or self.end_of_it(i + len(phrase))):
            return len(phrase)
        if word == "from" and _CHANGES & set(self.said_before(i)) and not _BEHAVIOUR & set(self.item(i)):
            left = self.item(i + 1, 8)
            return int(any(self.is_thing(k) or self.is_mood(k) for k in range(i + 1, i + 1 + left.index("to")))) if "to" in left else 0  # "switch from x to y"
        if word in _REMOVALS or word in _LOOSE_REMOVALS and (following in POINTING | {"any", "all", "our", "your", "my", "every"} or "out" in self.item(i, 7)) or (
                self.goes_out(i) or self.is_dropped(i)):
            return int(self.thing_after(i + 1) or following in IT | {"all"} and bool(self.end_of_it(i + 1)))
        if word in _LOOSE_REMOVALS:
            return int(following in IT and bool(self.end_of_it(i + 1)))
        if word in ("less", "fewer"):  # "less corporate" and "fewer gradients", but not "less boring cards"
            unit = tuple(self.stream[i + 1:i + 1 + self.size(i + 1)])
            return int(unit in self.names | self.moods or bool(set(unit) & EFFECT_WORDS))
        if word not in CUES or following in _NOT_A_REFUSAL.get(word, ()) or (following, self.at(i + 2)) in _NOT_A_REFUSAL_PAIRS:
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
            passed = self.forward(j, _FILLERS | _LOUD | (frozenset() if set(cue) <= CUES else POINTING))
            said = set(self.stream[j:passed]) | set(cue)
            loud = bool(said & (_LOUD | _LESS_OF_IT))
            j = self.past_opinions(self.past_whom(passed) if set(cue) & _DENIES else passed)
            if "anything" in said | {"anything" if cue == ["nothing"] else ""} and self.at(j + 1) in ("with", "to", "on", "about", "involving") and not self.is_thing(j) and self.thing_after(j + 2):
                j = self.forward(j + 2, POINTING)  # "do not do anything clever to the cursor"
            if self.at(j) in ENDS:
                flashy = said & _FLASHY
                if flashy:  # "nothing flashy", "not too aggressive"
                    self.blank(i, j)
                    self.softened += [("motion",)] + [(w,) for w in sorted(flashy) if (w,) in self.moods]
                else:
                    self.points_back(i, j)
                return j
            governs = set(cue) & _DENIES or self.at(j - 1) == "to" or self.at(j).endswith("ing")  # "do not drop the x", but "no drop shadows"
            if governs and (self.at(j) in _REMOVALS | _LOOSE_REMOVALS | REFUSING_VERBS or self.at(j) in ("get", "getting") and self.starts(j + 1, _PHRASE_CUES)):
                self.insisted.update((j, j + 1))
                return j + 1 + len(self.starts(j + 1, _PHRASE_CUES))  # "do not remove the animations", "I would hate to lose it"
            if self.at(j) in CUES:
                return j
            named = self.item(j, 4)
            if self.at(j) in _DEFECT_VERBS or set(named[:next((k for k, w in enumerate(named) if w in ("and", "or", "nor")), 4)]) & _DEFECT_NOUNS:
                return j + 1  # "no layout shift", "do not reset input": a fault to avoid, not a thing refused
            end, phrase = self.phrase_at(j, 1 if cue == ["zero"] else 4)
            known = bool(phrase) and (self.is_thing(j) or bool(set(phrase) & self.things) or phrase in self.moods | self.parts)
            if phrase and known and is_turned_round(self, j, end):  # "no animations would be boring"
                self.set_aside(j, end)
            elif phrase:
                self.refuse(phrase, loud)
                if set(cue) <= {"not", "never"} and set(self.stream[i + size:j]) <= _TO_BE or not known and cue == ["without"] and self.at(j).endswith("ing"):
                    self.qualities.add(phrase)
            if not known and (set(cue) & _DENIES or cue == ["without"] and self.at(j).endswith("ing")):  # "without going for x"
                self.open.add(i)
            j = self.forward(end, TAIL)
            self.blank(i, j)
            if self.at(j) in ("or", "nor") or self.at(j) == "like" and self.thing_after(j + 1) or self.at(j) in ("and", ",") and self.list_goes_on(j + 1, self.at(j) == ","):
                i, j, size = j, j + 1, 1
                continue
            while self.at(j) == "," and self.only_names_things([w for w in self.item(j + 1) if w != "please"]):  # "no x, y": y may be a wish
                k = j + 1 + len(self.item(j + 1))
                self.set_aside(j + 1, k)
                j = k
            if self.at(j) == "and" and self.at(j + 1) not in RESUMES | NEW_ITEM | CUES | _TAKES_UP and self.is_thing(j + 2) and self.at(j + 2 + self.size(j + 2)) in ENDS:
                self.set_aside(j + 2, j + 2 + self.size(j + 2))  # "avoid popups and heavy shadows"
            return j

    def points_back(self, i: int, j: int) -> None:
        """A trigger without a thing of its own means the one before: "cute is not", "the x we do not want", "we had x. Get rid of it"."""
        before = self.said_before(i)
        if before[-1:] and before[-1] in ("if", "or", "why", "whether") or self.at(i) in CUES and set(before) & STATUS_QUO and not set(self.stream[i:j]) & _WISHED:
            return  # "if not", "the current site does not have any"
        last = self.before_who(i) if self.at(i) in _DECIDED else i - 1
        if self.refuse_backwards(last) if before and self.at(last) not in ENDS else False:
            self.blank(i, j)
        elif (IT & set(self.stream[i:j]) or self.at(i) == "without" and self.at(i - 1) in _WITHOUT_IT) and self.refuse_last_thing(last, bool(_ALL_OF_IT & set(self.stream[i:j]))):
            self.blank(i, j)

    def phrase_at(self, j: int, longest: int) -> Tuple[int, Phrase]:
        """(end, words) of the refused thing that starts at ``j``: after a thing come only more things and the piece it dresses."""
        phrase, seen = [], False  # type: List[str], bool
        while len(phrase) < (4 if seen else longest) and self.at(j) not in RESUMES | CUES | {"and", "or", "to", ",", "."}:
            here = self.is_thing(j) and (self.at(j) not in self.subjects or set(phrase) <= LIBRARY_KINDS)
            moving_thing = bool(phrase) and phrase[-1] in MOTION_WORDS and self.at(j) in MOTION_KINDS  # "animated gifs", "moving backgrounds"
            piece = seen and self.at(j) in _PIECES
            if seen and not here and not moving_thing and not piece and self.at(j) not in TAIL or phrase and not here and self.at(j) in self.subjects and not self.subjects & set(phrase):
                break  # after unknown words comes what the site is about ("zero waste grocery shop", but "no food photography")
            end = j + self.size(j)
            if self.at(j) not in TAIL:
                phrase.extend(self.stream[j:end])
            j, seen = end, seen or here
        return j, tuple(phrase)

    def list_goes_on(self, k: int, comma: bool) -> bool:
        """After "," or "and": another refused thing, or a list that an "or" closes ("no x, y or z"). After a comma a thing on its
        own is not enough: "no x, y" may ask for y."""
        k = self.forward(k, frozenset(["any", "the"]))
        if self.at(k) in RESUMES | NEW_ITEM | CUES | {".", ","}:
            return False
        item = self.item(k)
        if self.is_thing(k) and (not comma or "and" in item and self.only_names_things(item)):
            return not STATES & set(item)  # "and animations are welcome"
        rest = self.stream[k:k + 8]
        return next((w in ("or", "nor") for w in rest if w in ("or", "nor", ".") or w in RESUMES or w in CUES), False)
