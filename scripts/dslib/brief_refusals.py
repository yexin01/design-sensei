"""What a brief refuses: the first half of reading it (``dslib/brief.py`` is the second).

One negation rule serves every concept. It works on a stream of words in which "," ends a list item and "." ends a clause
(a sentence, ";", "but", "however", "instead"): a cue before a thing ("no", "without", "skip" ...) refuses it and the list
that follows, a cue after it ("is not allowed", ": off") refuses what stands before. Naming a defect to avoid ("no layout
shift") refuses nothing, and a cue that has other uses ("remove", "drop") refuses only a thing the catalog knows.
"""

from __future__ import annotations

import re
from typing import AbstractSet, List, Mapping, Sequence, Set, Tuple

from dslib.brief_words import HOMONYMS, MASKS, VOCABULARY
from dslib.textutil import STOPWORDS, fold, tokenize

Phrase = Tuple[str, ...]


def _phrases(text: str) -> Tuple[Phrase, ...]:
    """The phrases of a "|" separated list, longest first, so that "no go" is found before "no"."""
    return tuple(sorted((tuple(phrase.split()) for phrase in text.split("|")), key=len, reverse=True))


WEBGL_WORDS = frozenset("3d webgl webgpu threejs r3f shader glb gltf".split())
MOTION_WORDS = frozenset("motion animation animate animated animating move movement moving".split())
ANY_MOTION = frozenset("css js javascript web website site ui part kind type sort form".split())  # "no css animations" is still all of them
# "no autoplay animations" or "no animated gifs" refuses one kind; any other word next to the motion is an opinion ("no silly animations")
_MOTION_TRIGGERS = frozenset("scroll scrolling hover load loading loader autoplay autoplaying entrance intro exit splash loop looping infinite click tap typing "
                             "typewriter marquee parallax transition".split())
MOTION_KINDS = _MOTION_TRIGGERS | frozenset("gif particle video image photo icon illustration character mascot letter number counter background text headline cursor "
                                             "button hero header menu card logo route 3d confetti emoji banner".split())
# Things a brief refuses by name. Only these (and style names) carry a refusal across a comma or an "and".
EFFECT_WORDS = frozenset("gradient parallax autoplay video audio sound carousel slider popup modal shadow cursor particle glow blur neon confetti glass".split())
FRAMEWORKS = {phrase: name for name, spellings in (
    ("vue", "vue|vuej|vue js"), ("nuxt", "nuxt|nuxtj|nuxt js"), ("svelte", "svelte|sveltekit"), ("nextjs", "nextj|next js"), ("react", "react|reactj|react js"),
    ("angular", "angular")) for phrase in _phrases(spellings)}
FRAMEWORK_WORDS = frozenset(word for spelling in FRAMEWORKS for word in spelling)
FRAMER_MOTION = ("framer", "motion")
_NAMED_THINGS = _phrases("liquid glass|glass morphism|scroll jacking|scroll hijacking|smooth scroll|neo brutalism|art deco|dark mode|stock photo|three js|framer motion")
LIBRARY_WORDS = frozenset("library dependency package npm plugin".split())
# "no third-party libraries" is about packages; "no-nonsense public library" is about books
_LIBRARY_KINDS = frozenset("third 3rd party external extra additional new other further outside heavy big js javascript css ui component animation motion chart icon npm "
                           "node frontend runtime jquery".split()) | LIBRARY_WORDS
MORE_THAN_THERE_ARE = frozenset("new extra additional further other".split())  # "no extra packages": the installed ones may be used

# Cues before what they refuse. The first set refuses whatever follows.
_REFUSING_VERBS = frozenset("avoid skip hate dislike loathe despise detest ban disable forbid disallow".split())
_CUES = _REFUSING_VERBS | frozenset("no not never without nothing none nor neither zero".split())
# These have other uses, so they refuse only a thing the catalog knows: "remove the animations", not "remove pet hair". The
# second set also needs a "the" or "all" in between: "drop shadow", "cut glass" and "stop motion" refuse nothing.
_REMOVALS = frozenset("remove eliminate reject refuse scrap dump abandon replace swap banish axe nobody minus sans".split())
_LOOSE_REMOVALS = frozenset("drop cut kill lose stop hold forget quit bin".split())
_PHRASE_CUES = _phrases("turn off|switch off|rather than|instead of|away from|rid of|tired of|sick of|bored of|bored with|bored by|enough of|enough with|fed up with|"
                        "spare me|spare us|opposed to|allergic to|hands off|goodbye to|forget about|never mind|stop using|stop with|quit using|move on from|moving on from|"
                        "clear of|free of|free from|pass on|decided against|decide against|advise against|too many|too much|as little|hardly any|barely any")
# ... and these only as the statement itself: "done with minimalism", "we are over gradients", but not "a logo done with gradients"
_SAID_BY_THE_CLIENT = _phrases("done with|finished with|through with|so over|over|against")
_CLIENT = frozenset("we i they everyone everybody client boss team".split())
_CLIENT_IS = frozenset("are am re m is ve have has been be so very totally just really completely strongly dead firmly quite pretty".split())
_WHILE = frozenset("when if after once while until unless during".split())  # "stop the animation when the tab is hidden" says how it works
_NOT_A_REFUSAL = {"not": frozenset("only just necessarily sure least yet".split()), "no": frozenset("matter idea problem worry doubt code".split())}
_NOT_A_REFUSAL_PAIRS = frozenset([("more", "than"), ("less", "than"), ("fewer", "than"), ("have", "to")])
_FILLERS = frozenset("any a an the so very of at use using used want wanting need needing include including add adding have having do doing make making "
                     "show put be being it its to for with more some look looking feel like kind sort fan that anything which going go way too much many "
                     "lot please longer another one single overly super stand bear tolerate abide love enjoy see should must may ever".split())
_TO_BE = frozenset("so very too that be look looking feel super overly ever".split())  # "should not look too static"
_LOUD = frozenset("flashy unnecessary excessive distracting heavy aggressive crazy gratuitous intense wild big complex expensive fancy annoying".split())
_FLASHY = frozenset("flashy aggressive crazy wild fancy intense".split())  # on its own ("nothing flashy") it asks for calm
# After the refused thing, any of these starts something the brief does want again.
_RESUMES = frozenset("on for in at by from with into over under about per via during before after while when where because since so as if then just only "
                     "also use add want need include build make keep prefer give show design ship create love has have get put is are we it they our my "
                     "this these that".split())
_NEW_ITEM = frozenset("a an our my their some lot".split())  # "and a gallery" is not part of the list
_TAIL = frozenset("effect scene graphic content stuff thing element please whatsoever anywhere anymore vibe at all".split())
_PIECES = frozenset("background backdrop text border button card hero header headline banner footer image photo logo icon overlay panel".split())  # "no video backgrounds"
_LOOKS = frozenset("style look design aesthetic theme vibe feel effect trend direction approach".split())
_SCHEMES = frozenset("background theme design style look aesthetic scheme palette colour color ui page site website layout interface screen".split())
_DEFECT_NOUNS = frozenset("problem issue error bug shift jank flash flicker delay lag clutter confusion friction regression failure violation "
                          "warning overlap overlapping overflow overflowing sickness seizure epilepsy risk".split())
_DEFECT_VERBS = frozenset("sacrifice sacrificing compromise compromising losing break breaking broken hurt hurting affect affecting block blocking "
                          "clear reset crash jump overlap disappear freeze reload cover hide shift slow".split())

# Cues after what they refuse. The first group may say where it applies ("not allowed on this site"); the second are opinions,
# which end the clause or say for whom ("a mistake for a law firm").
_AFTER_CUES = _phrases("not allowed|not wanted|not needed|not required|not permitted|not welcome|not necessary|not essential|not important|not appropriate|"
                       "not an option|not for us|not our thing|not our style|is out|are out|ruled out|turned off|switched off|forbidden|banned|prohibited|disallowed|disabled|"
                       "unwanted|unnecessary|inappropriate|off|overdone|overused|outdated|dated|overkill|too much|out of the question|off the table|not what we want")
_VERDICTS = _phrases("no|nope|nah|hard no|big no|no no|no go|no way|no thank|not us|not it|not great|not good|not ideal|not right|not what we need|not what i want|not work|"
                     "not fit|not suit|never work|need not apply|nothing for me|nothing for us|cheap|mistake|bad idea|terrible idea|wrong|boring|annoying|distracting|tacky|cheesy|ugly|awful|terrible|horrible|cliche|overrated|passe|played out|old hat|"
                     "old news|off brand|unprofessional|dead|hated|last year|last decade|last season|last century|can go|has to go|have to go|need to go|must go|should go|"
                     "make me sick|make me dizzy|make me cringe|last thing we want|last thing we need|last thing i want|last thing i need|%s"
                     % "|".join("not %s %s" % (whose, what) for whose in ("my", "our", "their") for what in ("thing", "style", "vibe", "taste", "brand", "cup of tea")))
_FOR_WHOM = frozenset("for here now already anymore honestly to us our me my".split())
_LINKS = frozenset("is are be been being was were stay remain keep kept should must will would can could to strictly completely entirely totally also look feel seem really "
                   "probably just simply definitely so very bit a an the such kind of always still all now pretty quite rather too has have had does do did it that they those this s".split())
_IT = frozenset("it that they those this".split())
_DISLIKED = frozenset("hate hated dislike disliked loathe loathed despise despised regret regretted dropped scrapped ditched removed abandoned".split())
_LIKED = frozenset("like liked love loved want wanted enjoy enjoyed stand need".split())  # with a "not" before: "did not like it"
_BARE = frozenset("no none off not never nope nah absolutely definitely please thank way a fan chance big huge hell god ever really".split())  # "WebGL: no", "neo-brutalism? absolutely not"
_BARE_NO = frozenset("no none off not never nope nah".split())

# A style is wanted when it is named, but not when the brief only makes a statement about it.
_STATES = frozenset("is are was were can could will would should may might must has have had does did do make seem get never always just really still also only become became".split())
_WELCOME = frozenset("want wanted need love loved like prefer preferred perfect great ideal fine good welcome required must important essential key goal idea direction way nice "
                     "favourite favorite best right encouraged ok okay allowed mandatory plus cool fit suitable appropriate thing brand beautiful expected".split())
_POINTING = frozenset("the that this these those all".split())
_LEADS = frozenset("in on with of to for at by from into like as toward around about than plus and or but via using want need use add include keep love prefer make get give have see "
                   "try choose pick go take bring show apply follow embrace build create do doing think consider imagine say mean evoke channel capture match reflect echo celebrate "
                   "push explore enjoy admire maintain retain expand extend is are be".split())
_HAPPENED = frozenset("had used tried was were did went".split())
_THE_STATUS_QUO = frozenset("current currently existing old previous previously former formerly competitor competition everyone everybody other rival today".split())
_WISHES = frozenset("want need should would like prefer please make let".split())
_NEAR = 30  # words: how far a statement reaches (and what keeps a long text without punctuation fast)

# A "not" or "no" that rules nothing out: in a question or a complaint about what happens, or about something missing
# that the brief goes on to ask for.
_AUXILIARY = r"(?:is|are|was|were|does|did|can|could|will|would|should|has|have|had)"
_SOMEONE = r"(?=\s+(?:the|my|our|your|this|that|these|those|a|an|it|they|we|you|i|there)(?![a-z]))"
_START = r"(?:^|[.?!;:]\s*)(?:(?:and|so|but|also|hey)\s+)?"
_NOTHING_REFUSED = tuple(re.compile(p, re.IGNORECASE) for p in (
    # "why won't the drawer open", "how come it doesn't snap", "why not use ...", "why is there no ..."
    r"(?<![a-z])((?:why|how\s+come)(?![a-z])[^.?!;,]{0,160}?)(?<![a-z])(?:not|(?<=there\s)no)(?![a-z])",
    # "can't the toast stay longer?": the auxiliary stands before the subject, which "don't use ..." never does
    r"(%s(?:%s|do))\s+not%s" % (_START, _AUXILIARY, _SOMEONE),
    # "don't react to scrolling" is a wish, so "do" is not an auxiliary before a library name
    r"(%s%s)\s+not(?=\s+(?:react|vue|svelte|next|angular|nuxt)(?![a-z]))" % (_START, _AUXILIARY),
    # "the cards aren't stacking", "the drawer won't open": behaviour, not something unwanted
    r"(?<![a-z])(is|are|was|were)\s+not(?=\s+(?:[a-z]+ly\s+)?(?:open|clos|stay|stack|fir|work|load|scroll|appear|render|trigger|updat|mov|stick|snapp"
    r"|play|runn|respond|fitt|align|wrapp|collaps|expand|dismiss|disappear|focus|transition|animat|start|stopp|fad|slid|resiz|scal)[a-z]*ing(?![a-z]))",
    r"(?<![a-z])(does|did|will|can|could)\s+not(?=\s+(?:open|close|stay|stack|fire|work(?!\s+with)|load|appear|render|trigger|update|stick|snap"
    r"|run|respond|fit|align|wrap|collapse|expand|dismiss|disappear|focus|start|stop)s?(?![a-z])"
    r"(?!\s+(?:for\s+)?(?:us|our|me|my)(?![a-z])))",  # "does not work for us" is a verdict; not "do": "do not open a modal" is a wish
    # verbs that name motion, so only of one definite thing: "we will not animate" is a wish, "the logo won't animate" a fault
    r"(?<![a-z])((?:the|my|our|this|it)(?![a-z])[^.?!;,]{0,40}?(?<![a-z])(?:does|did|will|can|could))\s+not"
    r"(?=\s+(?:animate|transition|move|play|scroll(?![\s-]*(?:jack|hijack)))s?(?![a-z]))"))
_MISSING_RE = re.compile(
    r"(?<![a-z])(?:(?P<has_not>(?:does|do|did)\s+)not(?=\s+(?:yet\s+|currently\s+)?have(?!\s+(?:to|the\s+(?:time|budget)|time|budget|room|need)(?![a-z]))(?![a-z]))"
    r"|(?P<has_no>(?:has|have|had)\s+)no(?!\s+(?:need|reason|room|budget|time|point|intention|use)(?![a-z]))(?![a-z])"
    r"|(?P<there>there(?:'s|\u2019s|\s+is|\s+are)\s+(?:currently\s+|still\s+)?)no(?!\s+(?:need|reason|room|budget|time|point|way)(?![a-z]))(?![a-z]))",
    re.IGNORECASE)
_NOT_YET_RE = re.compile(r"(?<![a-z])no(?=(?:\s+[a-z0-9-]+){1,3}\s+(?:yet|so\s+far|at\s+the\s+moment|right\s+now)(?![a-z]))", re.IGNORECASE)  # how it is, not what is wanted
_ASKS_FOR_IT_RE = re.compile(
    r"(?<![a-z])(?<!not\s)(?<!never\s)"
    r"(?:(?:add|include|want|wants|need|needs|asking\s+for|asks?\s+for|give\s+(?:us|me)|put\s+in)\s+(?:(?:us|me)\s+)?(?:one|it|them|(?:some|more|a\s+few)(?!\s+[a-z]))(?![a-z])"
    r"|(?:build|create|implement|design|ship|set\s+up)\s+(?:(?:us|me)\s+)?(?:one(?![a-z])|(?:it|them)(?![a-z])(?!\s+(?:with|in|using|without|from|as)(?![a-z]))))",
    re.IGNORECASE)

# spellings rewritten before the words are read
_REWRITES = tuple((re.compile(pattern, re.IGNORECASE), replacement) for pattern, replacement in (
    (r"(?<![a-z])can['\u2019]?t(?![a-z])|\bcannot\b", "can not"), (r"(?<![a-z])won['\u2019]?t(?![a-z])", "will not"), (r"(?<=[a-z])n['\u2019]t(?![a-z])", " not"),
    (r"\b(do|does|did|is|are|was|were|should|would|could|must|need|has|have)nt\b", r"\1 not"),
    # a "no" in a welcome: "I don't mind animations", "nothing against gradients", "can't have too many", "not without motion"
    (r"\bnot\s+(?:mind|afraid\s+of|scared\s+of|shy\s+(?:about|of)|opposed\s+to|averse\s+to|against|hold\s+back\s+on)\b|\bnever\s+say\s+never\b"
     r"|\bnothing\s+(?:against|wrong\s+with)\b|\bno\s+(?:problems?|issues?|objections?|quarrel)\s+(?:with|to|about|against)\b", " "),
    (r"\bnever\s+(?:enough|too\s+(?:many|much))\b|\bcan\s+not\s+(?:ever\s+)?(?:have|get|be)\s+(?:enough|too\s+(?:many|much))\b|\bnot\s+(?:have\s+)?enough\b"
     r"|\bno\s+(?:shortage|lack|end)\s+of\b", "lots of"),
    (r"\bnot\s+(?:(?:live|do|be|go|work|manage)\s+)?(?:the\s+same\s+)?without\b", "with"),
    (r"\b(?:the\s+)?last\s+thing\s+(?:[a-z]+\s+){1,3}?(?:wants?|needs?)\s+(?:is|are)\b", "no"),  # "the last thing we want is animation"
    # "go easy on the animations", "light on 3d": less of it
    (r"\b(?:(?:go|going)\s+)?(?:(?:easy|easier|light|lighter)\s+on|sparing\s+with)\s+(?:the\s+|any\s+|our\s+)?"
     r"(?=(?:[a-z]+\s+)?(?:animations?|motion|movement|3d|webgl|effects?|gradients?|parallax|shadows?|blur|glow|transitions?|videos?|particles?|neon|glass)\b)", "no heavy "),
    # "we don't really want", "I don't think we need", "not keen on", "leave out": the plain cue behind the phrase
    (r"\bnot\s+(?:really|actually|particularly|especially|honestly|personally|even)\s+", "not "),
    (r"\bnot\s+(?:think|believe|feel|reckon|see\s+why)\s+(?:that\s+)?(?:we|i|you|they|it|this|there|users?|people|visitors?|customers?)\s+(?:(?:would|will|should|really|actually|even)\s+)*", "not "),
    (r"\bnot\s+(?:(?:very|too|that|so|overly|at\s+all)\s+)?(?:interested\s+in|keen\s+on|into|sold\s+on|big\s+on|bothered\s+(?:about|with)|care\s+(?:much\s+)?(?:for|about))\s+", "no "),
    (r"\b(?:leave\s+out|leave\s+off|hold\s+off\s+on|steer\s+clear\s+of|refrain\s+from|exclud(?:e|ing)|omit|ditch)\b", "avoid")))
_SPELLINGS = tuple((re.compile(pattern, re.IGNORECASE), replacement) for pattern, replacement in (
    (r"\b(webgl|3d|animation|motion|js|javascript|framework|dependency|react|gradient|parallax|video|audio|carousel|popup|shadow|blur)-free\b", r"no \1"),
    (r"\bover[ -]the[ -]top\b|\bbells and whistles\b|\bgimmick(?:s|y)?\b|\bshowy\b|\bgaudy\b|\bgarish\b|\bin[ -]your[ -]face\b", "flashy"),
    # ages, but not counts or decades: "over-65s", "people over 65", "65+", "in their 70s"; never "over 80 recipes" or "a 70s look"
    (r"\b(?:over|aged?)[ -]?[6-9]\d'?s\b|\b[6-9]\d ?\+(?=\s+(?:users?|patients?|customers?|people|adults?)|\s*(?:$|[,.;)]))"
     r"|\b(?:in|into) their (?:late |early |mid[ -]?)?(?:[6-9]0'?s|sixties|seventies|eighties|nineties)\b"
     r"|\b(?:people|users?|patients?|customers?|adults?|women|men|those|anyone|everyone|visitors?|members?|residents?|clients?|audience)(?: who are| is| are)?"
     r" (?:over|above|aged|older than|past) (?:the age of )?[6-9]\d(?: ?\+| and (?:over|older|up|above)| or (?:over|older|more)| plus)?(?!\d)"
     r"|\b(?:ages?|aged) [6-9]\d(?: ?\+| and (?:over|older|up|above)| or (?:over|older|more)| plus)(?!\d)", " seniors "),
    (r"\bnot[ -]for[ -]profit\b", "nonprofit"),
    (r"\bglass?[ -]?morphi(?:sm|c)\b", "glassmorphism"), (r"\bneomorphi(sm|c)\b", r"neumorphi\1"), (r"\bskeumorphi(sm|c)\b", r"skeuomorphi\1"),
    (r"\b(minimal|brutal|maximal)istic\b", r"\1ist"), (r"\b(warm|calm|bold|quiet|loud|sleek|dark)er\b", r"\1"), (r"\b(friendl|edg|mood|class|co[sz]|earth)ier\b", r"\1y"),
    (r"\bsimpler\b", "simple"),
    # said about the business, not about its page: "no-frills gym", "no cost consultation", "no win no fee lawyer", "no-code tool"
    (r"\bno[ -](?:frills?|costs?|fees?|obligations?|commitments?|contracts?|deposits?|nonsense|fuss|hassle|code|limits?|kill|shows?|stress|strings attached"
     r"|win,?[ -]no[ -]fee|credit card)\b(?: (?:required|needed|necessary))?", " "),
    (r"\b(no|zero|never|skip|nothing)-([a-z0-9]+(?:-[a-z0-9]+)*)", r"\1 \2; "),  # "zero-waste shop" refuses "waste" at most, never the shop
    (r"\b(?:any|every)thing (?:but|except|other than|apart from|besides)\b", "no"),  # "anything but brutalism"
    # "please avoid: gradients, glass", "not allowed: video"; a bare "no:" answers what stands before it
    (r"\b((?:avoid|skip|without)(?: [a-z]+){0,2}|(?:never|no|not|nothing)(?: [a-z]+){1,2})\s*:\s", r"\1 "),
    (r"\bnon[ -](?!profit)[a-z]+", ""),  # "non-technical" says nothing technical
    (r"\b((?:no|without(?: an?| any)?) )(?:js|javascript) (?=framework|librar)", r"\1"),  # it refuses the framework, not JavaScript
    (r"\bvideo[ -]?game", "game"), (r"\bpop[ -]ups?\b", "popup"), (r"\baged? (?:[2-9]|1[0-2]) ?(?:-|to) ?(?:[4-9]|1[0-3])\b", "children"),
    # "no animations except a fade" asks for little motion, not for none
    (r"\bno (?:\w+ )?(?:animations?|motion) (?:except|apart from|other than|besides)\b", "little motion,"),
    (r"\s*/\s*", " or "), (r"&", " and ")))
_OTHER_SENSE = {word: frozenset(followers.split()) for word, followers in HOMONYMS.items()}
_BOUNDARY_RE = re.compile(r"([.!?;]+(?=\s|$)|\n+|[,:()\[\]]|\s-+\s|[\u2013\u2014])")
_CLAUSE_WORDS = frozenset("but however though although except".split())


def ruling_text(brief: str) -> str:
    """The brief with contractions spelled out and without the negators that rule nothing out."""
    text = brief or ""
    for pattern, replacement in _REWRITES:
        text = pattern.sub(replacement, text)
    for pattern in _NOTHING_REFUSED:
        text = pattern.sub(r"\1", text)
    text = _NOT_YET_RE.sub("", text)
    last_ask = max((match.start() for match in _ASKS_FOR_IT_RE.finditer(text)), default=-1)  # once, not per missing thing
    return _MISSING_RE.sub(lambda m: m.group() if last_ask < m.end() else next(g for g in m.groups() if g), text)


def word_stream(brief: str) -> List[str]:
    """Stemmed words of the brief, with "," after a list item and "." after a clause."""
    text = fold(ruling_text(brief))  # accents off, contractions spelled out
    for pattern, replacement in _SPELLINGS:
        text = pattern.sub(replacement, text)
    out = []  # type: List[str]
    for i, piece in enumerate(_BOUNDARY_RE.split(text)):
        if i % 2:
            out.append("." if piece.strip()[:1] in (".", "!", "?", ";", "") else ",")
        else:
            out.extend(tokenize(piece, short=True))
    return ["." if w in _CLAUSE_WORDS or (w == "instead" and out[i + 1:i + 2] != ["of"]) else w for i, w in enumerate(out)
            if out[i + 1:i + 2] == [] or out[i + 1] not in _OTHER_SENSE.get(w, ())]


_WRITTEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'\u2019]*")
_CAPITAL_RE = re.compile(r"[A-Z][a-z'\u2019]+$")
_BEFORE_A_NAME = frozenset("for of by at from called named the is are".split())


def without_company_names(brief: str, names: Mapping[Phrase, bool]) -> str:
    """The brief without the words of a company name that would steer the choice: the "Bold" of "a site for Bold Accounting LLP".

    Two or more capitalised words in a row are a name after "for", "of", "called" and the like, when the brief is otherwise
    written in lower case. What the company does ("Accounting") still counts, and so does a style named in two words ("Art Deco").
    At the start of a sentence, where a capital says little, only a "no" inside the name is dropped ("Never Say Never yoga studio").
    """
    words = list(_WRITTEN_RE.finditer(brief))
    if not any(w.group().islower() and len(w.group()) > 2 and w.group() not in STOPWORDS for w in words):
        return brief  # Title Case Throughout, or nothing but a name
    looks = {"dark", "light"} | {n[0] for n in names if len(n) == 1} | {p[0] for _, p in VOCABULARY["moods"] if len(p) == 1} | MOTION_WORDS | EFFECT_WORDS | WEBGL_WORDS
    pairs = {p[:2] for p in [*names, *_NAMED_THINGS, *(p for kind in ("moods", "surfaces", "constraints") for _, p in VOCABULARY[kind])] if len(p) > 1}
    drop = []  # type: List[Tuple[int, int]]
    i = 0
    while i < len(words):
        k = i
        while k < len(words) and words[k].group()[0].isupper() and (k == i or not brief[words[k - 1].end():words[k].start()].strip(" &-")):
            k += 1
        run, before = words[i:k], brief[:words[i].start()].rstrip()
        i = max(k, i + 1)
        capitals = [w for w in run if _CAPITAL_RE.match(w.group())]
        tokens = [tokenize(w.group(), short=True)[:1] for w in run]
        said = [t[0] if t else "" for t in tokens]
        if len(capitals) < 2 or pairs & set(zip(said, said[1:])):
            continue
        opening = not before or before[-1] in ".!?:\n"
        introduced = re.search(r"[A-Za-z]+$", before)
        named = said[0] == "the" and len(capitals) > 2 if opening else introduced is not None and introduced.group().lower() in _BEFORE_A_NAME
        steering = [w for w, t in zip(run, said) if t in looks] if named and set(said) - looks - _LOOKS - {"the"} else []
        steering += [w for w, t, after in zip(run, said, said[1:] + said[-2:-1]) if t in _CUES and after not in looks] if named or opening else []
        drop += [w.span() for w in steering]
    for first, last in sorted(drop, reverse=True):
        brief = brief[:first] + brief[last:]
    return brief


def occurrences(words: Sequence[str], phrase: Phrase) -> List[int]:
    n = len(phrase)
    return [i for i, word in enumerate(words) if word == phrase[0] and tuple(words[i:i + n]) == phrase]


class Reader(object):
    """Applies the rules above to one word stream.

    ``names``: the style names a brief can use, tokenized, and whether each is an everyday word too ("glass").
    """

    def __init__(self, stream: List[str], names: Mapping[Phrase, bool]):
        self.stream = stream
        self.kept = list(stream)  # refused words and their cues are blanked
        self.refused = []  # type: List[Phrase]
        self.softened = []  # type: List[Phrase]  # less of it, not none: "no flashy animations", "not too corporate"
        self.qualities: Set[Phrase] = set()  # what follows a bare "not" ("not boring"): unless the word is known, it names nothing to leave out
        self.unclear = []  # type: List[Phrase]  # style names that are mentioned without being asked for
        self.insisted: Set[int] = set()  # verbs under a "not": "do not remove the ..." asks for it
        self.names = set(names) | set(_NAMED_THINGS)
        self.plain_names = sorted((name for name, everyday in names.items() if not everyday), key=lambda n: (-len(n), n))
        compounds = self.names | set(MASKS) | {p for phrases in VOCABULARY.values() for _, p in phrases}
        self.compounds = sorted((c for c in compounds if len(c) > 1), key=lambda c: (-len(c), c))
        self.things = WEBGL_WORDS | MOTION_WORDS | EFFECT_WORDS | FRAMEWORK_WORDS | {"js", "javascript"}
        self.things |= {n[0] for n in self.names if len(n) == 1} | LIBRARY_WORDS
        self.subjects = {p[0] for _, p in VOCABULARY["domains"] if len(p) == 1}  # what a site is about
        self.moods = {p for _, p in VOCABULARY["moods"]}
        self.looks = self.names | self.moods

    # -- words ----------------------------------------------------------

    def at(self, i: int) -> str:
        return self.stream[i] if 0 <= i < len(self.stream) else "."

    def starts(self, i: int, phrases: Sequence[Phrase]) -> Phrase:
        """The one of ``phrases`` that starts at ``i`` (empty: none)."""
        return next((p for p in phrases if p[0] == self.at(i) and tuple(self.stream[i:i + len(p)]) == p), ())

    def size(self, i: int) -> int:
        """Words of the compound that starts here ("liquid glass"), else 1."""
        return len(self.starts(i, self.compounds)) or 1

    def is_thing(self, i: int) -> bool:
        unit = tuple(self.stream[i:i + self.size(i)])
        return unit in self.names or bool(set(unit) & self.things)

    def thing_ending_at(self, j: int) -> int:
        """Words of the thing whose last word is at ``j`` (0: none)."""
        size = next((n for n in (3, 2) if j + 1 >= n and tuple(self.stream[j + 1 - n:j + 1]) in self.names), 0)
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
        return words[:next((k for k, w in enumerate(words) if w in (",", ".")), len(words))]

    def said_before(self, i: int, boundary: AbstractSet[str] = frozenset(",.")) -> List[str]:
        """The words before ``i`` in the same item (or, with ``.`` alone, in the same clause), at most ``_NEAR``."""
        first = max(i - _NEAR, 0)
        return self.stream[next((k + 1 for k in range(i - 1, first - 1, -1) if self.stream[k] in boundary), first):i]

    def blank(self, start: int, end: int) -> None:
        self.kept[start:end] = [w if w in (",", ".") else "" for w in self.kept[start:end]]

    # -- rules ----------------------------------------------------------

    def read(self) -> None:
        self.after_cues()
        i = 0
        while i < len(self.stream):
            i = max(self.before_cue(i), i + 1)
        self.doubt()

    def also_refuse(self, text: str) -> None:
        """Add a refusal that is not part of the brief, and take what it names out of the brief."""
        other = Reader(word_stream(text), {})
        other.names, other.compounds, other.things, other.looks = self.names, self.compounds, self.things, self.looks
        other.read()
        self.refused += other.refused
        self.softened += other.softened
        for phrase in other.refused + other.softened:
            for i in occurrences(self.kept, phrase):
                self.blank(i, i + len(phrase))

    def after_cues(self) -> None:
        """"webgl is not allowed", "motion: off", "glassmorphism is a hard no": what stands before the cue is refused."""
        start = 0
        for end, word in enumerate(self.stream + ["."]):
            if word not in (",", "."):
                continue
            segment = set(self.stream[start:end])
            if segment and segment <= _BARE and segment & _BARE_NO:
                if self.refuse_backwards(start - 2):
                    self.blank(start, end)
            else:
                for i in range(start, end):
                    if self.at(i + 1) in _IT and self.dislikes(i) and self.at(self.forward(i + 1, _IT)) in (",", ".", "and"):
                        self.refuse_last_thing(i - 1)  # "we had parallax before and hated it"
                    size = self.verdict(i, end)
                    if size:
                        j = self.back(i - 1, _LINKS)
                        if self.refuse_backwards(j if j >= start else start - 2) or (_IT & set(self.stream[j + 1:i]) and self.refuse_last_thing(j)):
                            self.blank(i, i + size)
                        break
            start = end + 1

    def verdict(self, i: int, end: int) -> int:
        """Words of the after-cue that starts here (0: none); ``end`` is where its item ends."""
        for cues, places in ((_AFTER_CUES, _FOR_WHOM | {"on", "in"}), (_VERDICTS, _FOR_WHOM)):
            cue = self.starts(i, cues)
            rest = self.stream[i + len(cue):end]
            if cue and (rest[:1] and rest[0] in places | {"and"} or all(w in _TAIL for w in rest)):
                return len(cue)
        return 0

    def dislikes(self, i: int) -> bool:
        return self.at(i) in _DISLIKED or self.at(i) in _LIKED and bool({"not", "never", "nobody"} & set(self.stream[max(i - 3, 0):i]))

    def refuse_backwards(self, j: int) -> bool:
        """Refuse the thing that ends at ``j`` and the list it closes ("gradients and glass are out")."""
        j = self.back(j, _LINKS | _LOOKS | {","})
        found = False
        while j >= 0:
            size = self.thing_ending_at(j)
            if size:
                while self.stream[j] in MOTION_WORDS and j >= size and self.stream[j - size] in _MOTION_TRIGGERS:
                    size += 1  # "scroll animations are not allowed"
                self.refuse(tuple(self.stream[j + 1 - size:j + 1]))
                self.blank(j + 1 - size, j + 1)
                j, found = j - size, True
            elif found and self.stream[j] in ("and", "or", "nor", ",", "the", "any"):
                j -= 1
            else:
                break
        return found

    def refuse_last_thing(self, j: int) -> bool:
        """Refuse the last thing named in this clause up to ``j``: what an "it" after it means."""
        first = j + 1 - len(self.said_before(j + 1, frozenset(".")))
        return next((True for k in range(j, first - 1, -1) if self.thing_ending_at(k) and self.refuse_backwards(k)), False)

    def refuse(self, phrase: Phrase, loud: bool = False) -> None:
        name = next((n for size in (3, 2, 1) for k in range(len(phrase) + 1 - size) for n in [phrase[k:k + size]] if n in self.names), None)
        if name and not set(phrase) & (MOTION_WORDS | WEBGL_WORDS | EFFECT_WORDS):
            phrase = name  # "another brutalist site", "go brutalist"
        if len(phrase) > 1 and phrase[0] == "dark" and set(phrase[1:]) <= _SCHEMES:
            phrase = phrase[:1]  # "no dark theme", "avoid dark backgrounds"
        if loud and (set(phrase) & (MOTION_WORDS | WEBGL_WORDS) or phrase in self.moods):
            self.softened.append(phrase)
        else:
            self.refused.append(phrase)

    def thing_after(self, i: int) -> bool:
        """Whether a thing the catalog knows comes next ("the heavy scroll animations"), and it is not told when to act."""
        i = self.forward(i, _FILLERS | _LOUD | _POINTING | {"our", "your", "my", "every"})
        for k in range(i, i + len(self.item(i, 3))):
            if self.is_thing(k):
                return self.at(k + self.size(k)) not in _WHILE
            if self.at(k) in _RESUMES | _CUES | {"and", "or"}:
                break
        return False

    def said_by_the_client(self, i: int) -> bool:
        """Whether the clause up to ``i`` is no more than "we are", "I'm so" or nothing at all."""
        j = self.back(i - 1, _CLIENT_IS)
        return self.at(j) in _CLIENT or self.at(j) in (",", ".", "and")

    def cue_at(self, i: int) -> int:
        """Words of the cue that starts here (0: none)."""
        word, following = self.at(i), self.at(i + 1)
        if not self.kept[i] or self.size(i) > 1:  # "stop motion studio": the word belongs to a fixed expression
            return 0
        phrase = self.starts(i, _PHRASE_CUES) or self.said_by_the_client(i) and self.starts(i, _SAID_BY_THE_CLIENT)
        if phrase and self.thing_after(i + len(phrase)):
            return len(phrase)
        if word in _REMOVALS or word in _LOOSE_REMOVALS and following in _POINTING | {"any", "our", "your", "my", "every"}:
            return int(self.thing_after(i + 1))
        if word in ("leave", "take", "keep", "cut") and "out" in self.item(i, 7):  # "leave the gradients out"
            return int(self.thing_after(i + 1))
        if word in ("less", "fewer"):  # "less corporate" and "fewer gradients", but not "less boring cards"
            unit = tuple(self.stream[i + 1:i + 1 + self.size(i + 1)])
            return int(unit in self.looks or bool(set(unit) & EFFECT_WORDS))
        if word not in _CUES or following in _NOT_A_REFUSAL.get(word, ()) or (following, self.at(i + 2)) in _NOT_A_REFUSAL_PAIRS:
            return 0
        return 0 if self.at(i - 1) in ("a", "an") and not self.is_thing(i + 1) else 1  # "a zero trust dashboard" names a kind of thing

    def before_cue(self, i: int) -> int:
        """"no x, y or z": refuse the list after the cue; returns where reading goes on."""
        size = self.cue_at(i)
        if not size:
            return i + 1
        cue, j = self.stream[i:i + size], i + size
        while True:
            passed = self.forward(j, _FILLERS | _LOUD | (frozenset() if set(cue) <= _CUES else _POINTING))
            said = set(self.stream[j:passed]) | set(cue)
            loud = bool(said & (_LOUD | {"too", "much", "many", "less", "fewer", "little", "hardly", "barely"}))
            j = passed
            if self.at(j) in (",", "."):
                flashy = said & _FLASHY
                if flashy:  # "nothing flashy", "not too aggressive"
                    self.blank(i, j)
                    self.softened += [("motion",)] + [(w,) for w in sorted(flashy) if (w,) in self.moods]
                return j
            if self.at(j) in _REMOVALS | _LOOSE_REMOVALS | _REFUSING_VERBS and set(cue) & {"not", "never"}:
                self.insisted.add(j)
                return j + 1  # "do not remove the animations"
            if self.at(j) in _CUES:
                return j
            if self.at(j) in _DEFECT_VERBS or set(self.item(j, 4)) & _DEFECT_NOUNS:
                return j + 1  # "no layout shift", "do not reset input": a fault to avoid, not a thing refused
            end, phrase = self.phrase_at(j, 1 if cue == ["zero"] else 4)
            if phrase:
                self.refuse(phrase, loud)
                if set(cue) <= {"not", "never"} and set(self.stream[i + size:j]) <= _TO_BE:
                    self.qualities.add(phrase)
            j = self.forward(end, _TAIL)
            self.blank(i, j)
            if self.at(j) not in ("or", "nor") and not (self.at(j) in ("and", ",") and self.list_goes_on(j + 1)):
                return j
            i, j, size = j, j + 1, 1

    def phrase_at(self, j: int, longest: int) -> Tuple[int, Phrase]:
        """(end, words) of the refused thing that starts at ``j``: after a thing come only more things and the piece it dresses."""
        phrase, seen = [], False  # type: List[str], bool
        while len(phrase) < (4 if seen else longest) and self.at(j) not in _RESUMES | _CUES | {"and", "or", ",", "."}:
            here = self.is_thing(j) and (self.at(j) not in self.subjects or set(phrase) <= _LIBRARY_KINDS)
            moving_thing = bool(phrase) and phrase[-1] in MOTION_WORDS and self.at(j) in MOTION_KINDS  # "animated gifs", "moving backgrounds"
            piece = seen and self.at(j) in _PIECES
            if seen and not here and not moving_thing and not piece and self.at(j) not in _TAIL or phrase and not here and self.at(j) in self.subjects and not self.subjects & set(phrase):
                break  # after unknown words comes what the site is about ("zero waste grocery shop", but "no food photography")
            end = j + self.size(j)
            if self.at(j) not in _TAIL:
                phrase.extend(self.stream[j:end])
            j, seen = end, seen or here
        return j, tuple(phrase)

    def list_goes_on(self, k: int) -> bool:
        """After "," or "and": another refused thing, or a list that an "or" closes ("no x, y or z")."""
        k = self.forward(k, frozenset(["any", "the"]))
        if self.at(k) in _RESUMES | _NEW_ITEM | _CUES | {".", ","}:
            return False
        if self.is_thing(k):
            return True
        rest = self.stream[k:k + 8]
        return next((w in ("or", "nor") for w in rest if w in ("or", "nor", ".") or w in _RESUMES or w in _CUES), False)

    def doubt(self) -> None:
        """Set aside the styles that the brief talks about without asking for them, and remember them."""
        for name in self.plain_names:
            for i in occurrences(self.kept, name):
                if not self.asked_for(i, i + len(name)):
                    self.blank(i, i + len(name))
                    self.unclear.append(name)

    def asked_for(self, start: int, end: int) -> bool:
        """False for "brutalism is timeless", "nuke the glassmorphism", "our current site is brutalist", "we had brutalism before"."""
        after = self.forward(end, _LOOKS)
        if self.at(after) in _STATES:
            rest = set(self.item(after))
            return bool(rest & _WELCOME) and not rest & _CUES
        before = self.back(start - 1, _POINTING | {"a", "an", "very", "really", "quite", "all", "full"})
        if self.at(before) in _HAPPENED:
            return self.stream[after:after + 2] == ["in", "mind"]
        pointed = bool(_POINTING & set(self.stream[before + 1:start]))
        alone = self.at(after) in {",", ".", "and", "or"} | _RESUMES | _TAIL
        if pointed and alone and self.at(before) not in _LEADS | {",", "."} and before not in self.insisted:
            return False
        if self.at(before) == "on" and self.at(before - 1) in ("easy", "light"):
            return False
        said = self.said_before(start)
        now = next((k for k, w in enumerate(said) if w in _THE_STATUS_QUO), len(said))
        told = next((k for k in range(len(said) - 1, now, -1) if said[k] in _STATES | _HAPPENED | {"look", "feel", "use"}), None)
        return told is None or bool(_WISHES & set(said[told:]))
