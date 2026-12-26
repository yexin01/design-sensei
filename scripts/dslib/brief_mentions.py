"""What a brief mentions without asking for it: what was there before, what others do, a question, an opinion, a topic.

The last step of ``dslib/brief_refusals.py``. A look (a style, an effect, motion, 3D) is asked for by a noun phrase ("cards with
neon edges"), by a word that wishes ("we want parallax") and by a sentence about the page ("the hero is a gradient"). Any
other sentence only mentions it ("I read an article about neumorphism"). What is mentioned is left out and said back, so a
wish read as a mention costs one more option, while a mention read as a wish costs a design that nobody asked for.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Sequence, Set

from dslib.brief_stream import ENDS, NEAR, occurrences
from dslib.brief_text import is_a_trade
from dslib.brief_words import CUES, EFFECT_WORDS, IT, LOOKS, MOTION_WORDS, NEW_ITEM, OPINIONS, POINTING, RESUMES, STATES, STATUS_QUO, TAIL, WEBGL_WORDS, WHILE

if TYPE_CHECKING:
    from dslib.brief_refusals import Reader

_WELCOME = frozenset("adore want wanted need love loved like prefer preferred perfect great ideal fine good welcome required must important essential key goal idea direction way nice "
                     "favourite favorite best right sense encouraged ok okay allowed mandatory plus cool fit suitable appropriate thing brand beautiful expected "
                     "suit lift delight elevate improve enhance shine pop alive impress wow engage charm apart remember yes enough present worth happy proud smile".split())
_PRAISED = frozenset("approved praised compliment praise".split())  # "we got so many compliments for the video"
_LIKED_IT = frozenset("love loved like liked keep want wanted need enjoy enjoyed".split())  # "our old site was retro and people loved it"
_AGREED = frozenset("agree agreed convinced".split())
_LEADS = frozenset("loved liked adore adored enjoyed in on with of to for at by from into like as toward around about than plus and or but via using want need use add include keep love prefer make get give have see hide play pause load loop "
                   "try choose pick go take bring show apply follow embrace build create do doing think consider imagine say mean evoke channel capture match reflect echo celebrate "
                   "push explore enjoy admire maintain retain expand extend is are be fix improve polish refine tune speed up smooth optimise optimize debug repair rework redo rebuild review "
                   "audit check test remember".split())
_HAPPENED = frozenset("had used tried was were did went gave made built got relied leaned depended contained featured looked felt".split())
_PROPOSED = frozenset("suggested proposed pitched offered presented recommended delivered gave showed tried".split())
_NAGS = frozenset("seeing hearing noticing telling asking saying suggesting pushing begging urging nagging sending insisting recommending".split())  # "my nephew keeps suggesting x"
_AUDIENCE = frozenset("user visitor customer reader client people member patient guest fan everyone everybody".split())  # what these keep asking for is a wish
_PERIODS = frozenset("time year month week season round version decade century".split())  # "last year", not "last thing"
_WISHES = frozenset("want need should would like prefer please make let must".split())
_INSISTS = _WISHES | frozenset("with only add include use keep but".split())  # a thing refused elsewhere is wanted here ("a carousel only on the home page")
_OURS = frozenset("our my their".split())
_SITES = frozenset("site website homepage page app application shop store blog portfolio dashboard landing hero header template theme version design redesign relaunch product".split())
_ASSETS = WEBGL_WORDS - {"webgl", "webgpu", "shader"} | {"video", "audio", "sound"}  # "we have a video of the bakery" is something to show
_SUBORDINATE = frozenset("without that which who so because since when while where if unless until as than then just only instead".split())
_BINDS = frozenset("should must can need to may".split())  # "the gradient must not move" says how it has to be
_HURTS = frozenset("scare annoy confuse distract irritate bore alienate intimidate repel offend hurt kill ruin slow bother frustrate overwhelm frighten cheapen distract ruin".split())
_ON_THE_WAY = STATES | frozenset("tend to".split())  # "tends to annoy"
_WHAT_WE_HAVE = frozenset([("is", "what", "we", "have"), ("is", "what", "we", "had"), ("is", "what", "there", "is")])
_HAS_BEEN = frozenset("have be look use do feel".split())  # "we used to have it", not "a form used to book"

# A sentence about a person asks for a look only with one of the words of the second set between the two.
_PEOPLE = frozenset("i we he she boss friend client colleague designer nephew niece brother sister wife husband partner".split())
_OTHERS = (STATUS_QUO | _PEOPLE) - frozenset("current currently existing old today i we".split())
_ASKS_FOR = _WISHES | frozenset("wanted love loved add adding use using include including give keep keeping build building create creating design designing redesign redesigning make making launch launching "
                                "open opening start starting plan planning go going gone try trying aim aiming hope hoping imagine picture think thinking consider considering looking look after request "
                                "requested require expect can could may will insist ask asked asking demand choose chose chosen decided pick picked settled agreed happy fan into keen excited wish envision "
                                "wanting adore adored take ll signed insisted insisting demanded demanding specified ready mind dream dreaming fine ok okay liked rather redo rebuilding relaunching refreshing developing working do if switch switching".split())
_OPENERS = frozenset("and so also hey hi hello ok okay well then please but".split())
_ASKED_ABOUT = frozenset("is are was were does do did has have".split())
_CAN_WE = frozenset("possible ok okay fine allowed doable feasible option included available work fit help suit".split())  # "is dark mode possible?"
_DO_YOU = frozenset("remember recall know see saw seen hear heard read think like".split())
_EXPLAIN = frozenset("explain define describe compare tell".split())  # "can you explain neumorphism?"
_TEXTS = frozenset("piece chapter opinion debate discussion research report news quiz magazine thesis dissertation article post talk tutorial thread book course lecture workshop documentary paper essay history guide video podcast blog".split())
_TERMS = frozenset("term word phrase expression".split())  # "the term neumorphism"
_SPEAKS_OF = frozenset("discuss discussed discussing debate debated mention mentioned cover covered study studied studying teach teaching taught learn learning learned learnt".split())
_MEANS = frozenset("is are was were mean meant stand".split())  # "asked me what x is"
_KEEN = frozenset("how what crazy excited passionate serious think thinking mad enthusiastic dreaming all doubt".split())  # "how about parallax", "we are serious about 3d"
_EVERYWHERE = frozenset("everywhere common popular trendy trending ubiquitous fad hype everyone".split())
_POSTPONED = frozenset("later eventually someday wait".split())
_JOINS = frozenset("for on in at by from with into to of and or that which as when where if so because please like".split())
# "neon screams template", "carousels belong in a museum": what one says of a look, and not what its noun phrase goes on with ("neon look")
_SAID_OF_A_LOOK = frozenset("came showed appeared divide belong scream tend cause caused make made give drive remind clash age date come go get got take kill ruin read smell sound seem add bring serve break violate lose lost won keep "
                            "hurt".split())
_FANS = frozenset("lover person people fan fanatic enthusiast".split())  # "I'm a neon person"
_FOUND = frozenset("find found".split())  # "our users find parallax confusing"
_FINDS = _PEOPLE | frozenset("they user visitor customer reader people member patient client team".split())
_OTHER_PEOPLE = frozenset("site website people company brand agency designer business shop startup app".split())
_BRINGS = frozenset("rely relies relied has have had use used get got run ran came come feature featured contain contained show showed include included add added is was".split())  # what somebody's site does
_THREATS = frozenset("scream cry quit leave cancel cancelling die kill walk puke vomit sue faint resign".split())
_SOME_OF_THEM = frozenset("most many some other few every".split())  # "most sites use parallax"
_TO_SOMEBODY = frozenset("me us people user customer visitor everyone".split())  # "neon gives me a headache"


def set_aside_mentions(reader: "Reader") -> None:
    """Leave out what the brief only mentions, unless it asks for it elsewhere."""
    i = 0
    while i < len(reader.stream):
        size = reader.size(i)
        unit = tuple(reader.stream[i:i + size])
        look = unit in reader.plain_names or bool(set(unit) & (EFFECT_WORDS | WEBGL_WORDS | MOTION_WORDS)) or reader.at(i) == "dark"
        if reader.kept[i] and (look or unit in reader.moods or set(unit) & reader.tools or unit in reader.packages) and (
                not _is_asked_for(reader, i, i + size, look) or look and reader.core(unit) in reader.refused and not _INSISTS & {*reader.said_before(i), reader.at(i + size)}):
            reader.set_aside(i, i + size)
        i += size
    reader.unclear = [thing for thing in dict.fromkeys(reader.unclear) if thing not in reader.refused and not occurrences(reader.kept, thing)]


def _is_asked_for(reader: "Reader", start: int, end: int, look: bool) -> bool:
    if start in reader.doubtful or _is_denied_before(reader, start) or is_turned_round(reader, start, end) or reader.at(start - 1) in OPINIONS or _is_second_to_another(reader, start):
        return False
    before, after = reader.said_before(start), reader.item(end)
    if after[:2] == ["in", "mind"] or after[:1] and after[0] in _FANS or _PRAISED & set(before) or reader.insisted & set(range(start - len(before), start)):
        return True  # "we had neumorphism in mind", "we never get tired of parallax"
    spoken_of = _is_a_topic(reader, start, after) or _is_a_question(reader, start, after) or _is_talked_about(reader, start, before, after) or _is_somebody_elses(before, after) or (
        _is_a_threat(reader, start, end, before, after))
    if set(reader.stream[start:end]) & reader.tools or tuple(reader.stream[start:end]) in reader.packages:
        return not spoken_of and (not _OTHERS & set(before) or bool(_WISHES & set(before)))  # what our site is built with today is what it will be built with
    if _AGREED & set(after) and not CUES & set(after):
        return True  # "the designer suggested x and we agree"
    if any(w in _LIKED_IT and after[k + 1:k + 2] and (after[k + 1] in IT or after[k + 1:k + 3] == ["to", "keep"]) and not CUES & set(after[max(k - 3, 0):k]) for k, w in enumerate(after)):
        return True  # "our old site was retro and people loved it"
    if _looks_back(before, after, bool(_ASSETS & set(reader.stream[start:end]))):
        return False
    return not look or not spoken_of and not _is_told(before, after) and _is_a_wish(reader, start, end, before)


def _is_denied_before(reader: "Reader", start: int) -> bool:
    """Whether a refusal earlier in the item reaches this far: "we don't want a site that looks like x"."""
    for k in range(start - 1, start - 1 - len(reader.said_before(start)), -1):
        word, following = reader.at(k), reader.at(k + 1)
        if k in reader.open:
            return True
        if word in ("so", "then", "just", "only", "instead", "also") or word == "and" and following in RESUMES | NEW_ITEM:
            return False  # "we don't sell online and want a retro look"
        if word in ("in", "on", "at", "across") and following in _OURS | {"this"}:
            return False  # "no ads on our calm site"
    return False


def _is_second_to_another(reader: "Reader", start: int) -> bool:
    """Whether something else is preferred: "more x than y", "closer to x than to y"."""
    j = reader.back(start - 1, POINTING | {"to", "a", "an", "of", "like"})
    return reader.at(j) == "than" and bool({"more", "closer", "rather", "sooner", "better"} & set(reader.said_before(j)))


def _is_the_subject(reader: "Reader", start: int) -> bool:
    return not set(reader.said_before(start)) - _OPENERS


def is_turned_round(reader: "Reader", start: int, end: int) -> bool:
    """Whether the rest of the item denies or runs down the thing at ``start``: "x is not subtle", "x would be a mistake"."""
    item = reader.item(end)
    for k, word in enumerate(item):
        following = item[k + 1] if k + 1 < len(item) else "."
        if word in _SUBORDINATE or word == "and" and following in RESUMES | CUES | NEW_ITEM | {"the", "do"}:
            return False  # "x that does not shout", "x and no y"
        if word == "not" and following in OPINIONS:
            return False  # "x is not boring"
        linked = bool(set(item[max(k - 4, 0):k]) & (STATES | {"look", "feel", "turn", "turned"}))
        if word in ("no", "nothing") and k and _is_the_subject(reader, start) and item[k - 1] not in _JOINS | {"have", "has", "had", "need", "just", "only"}:
            return True  # "x adds nothing", "x serves no purpose"
        if word in ("not", "never", "nobody") and not set(item[max(k - 1, 0):k]) & _BINDS and following not in ("only", "just") and end + k not in reader.insisted:
            return linked or word == "nobody" or word == "never" and not k
        if word in OPINIONS and linked or word in _HURTS and k < 5 and set(item[:k]) <= _ON_THE_WAY and (word != "slow" or following in ("down", "the", "everything", "it")):  # "x hurts readability"
            return True
        if word == "too" and following not in (",", ".", "and", "please", "for", "on", "in") and "not" not in item[:k]:  # "we find x too harsh"
            return True
    return False


def _looks_back(before: Sequence[str], after: Sequence[str], to_show: bool) -> bool:
    """Whether the item tells of the past or of somebody else: "our old site was retro", "competitors use it", "we tried it".
    What there is ``to_show`` may be from last year."""
    now = next((k for k, w in enumerate(before) if w in STATUS_QUO and (w != "last" or before[k + 1:k + 2] and before[k + 1] in _PERIODS | _SITES | {"agency", "designer"})), len(before))
    told = next((k for k in range(len(before) - 1, now, -1) if before[k] in STATES | _HAPPENED | _PROPOSED | {"look", "feel", "use"}), None)
    if told is None:  # "we used to have", "they suggested something"
        told = next((k for k, w in enumerate(before) if w in _PROPOSED or w in _NAGS and before[max(k - 1, 0)] in ("keep", "kept") and not _AUDIENCE & set(before[:k]) or w == "used" and before[k + 1:k + 2] == ["to"] and before[k + 2:k + 3] and before[k + 2] in _HAS_BEEN), None)
    if told is not None:
        return not _WISHES & set(before[min(now, told):])
    return after[:1] and after[0] in ("was", "were") or tuple(after[:4]) in _WHAT_WE_HAVE or not to_show and any(w == "last" and after[k + 1:k + 2] and after[k + 1] in _PERIODS or w == "ago" for k, w in enumerate(after))


def _is_a_topic(reader: "Reader", start: int, after: Sequence[str]) -> bool:
    """"an article about neumorphism", "a talk on parallax", "the term glassmorphism", "asked me what x is": not what the page
    looks like, but what somebody speaks of."""
    if reader.at(start - 1) in _TERMS or reader.at(start - 1) == "what" and after[:1] and after[0] in _MEANS:
        return True
    j = reader.back(start - 1, POINTING | {"a", "an", "all"})
    while j > start - NEAR and reader.at(j) in ("and", "or") and reader.thing_ending_at(j - 1):  # "about gsap and webgl"
        j = reader.back(j - 1 - reader.thing_ending_at(j - 1), POINTING | {"a", "an", "all"})
    return reader.at(j) == "about" and reader.at(j - 1) not in _KEEN or reader.at(j) in ("on", "of", "to") and reader.at(j - 1) in _TEXTS or reader.at(j) in _SPEAKS_OF


def _is_somebody_elses(before: Sequence[str], after: Sequence[str]) -> bool:
    """"my neighbour's template came with x", "the museum has x on its website", "sites that use x" (which have no article)."""
    if (_ASKS_FOR - _BRINGS) & set(before):
        return False
    for k, word in enumerate(before):
        if word in _SITES and "s" in before[max(k - 3, 0):k] and _BRINGS & set(before[k + 1:k + 4]):
            return True
        if word in _SITES and before[k + 1:k + 2] and before[k + 1] in ("that", "which", "who") and before[max(k - 1, 0)] not in POINTING | NEW_ITEM | {"one", "your", "new"}:
            return True
    return any(w in ("its", "his", "her", "their") and k and after[k - 1] in ("on", "in") and _SITES & set(after[k + 1:k + 4]) for k, w in enumerate(after[:4]))


def _is_a_threat(reader: "Reader", start: int, end: int, before: Sequence[str], after: Sequence[str]) -> bool:
    """"if I see x I will cry", "if you use x, I will scream"."""
    if "if" not in before or _WELCOME & set(after):
        return False
    said = before[before.index("if") + 1:]
    return len(said) > 1 and (said[0] in ("i", "we") and said[1] in ("see", "spot", "find", "get", "hear") or bool(_THREATS & {*after, *reader.item(end + len(after) + 1, 8)}))


def _is_a_question(reader: "Reader", start: int, after: Sequence[str]) -> bool:
    """A question about the look, not for it: "is brutalism still a thing?", "do you remember glassmorphism?", "who needs parallax"."""
    first = reader.forward(start - len(reader.said_before(start)), _OPENERS)
    if first >= start:
        return False
    word, following = reader.at(first), reader.at(first + 1)
    if word == "who" or word == "what" and following not in ("about", "if") or word == "when" and following in _ASKED_ABOUT or word in _EXPLAIN:
        return True
    if word in ("can", "could", "would") and following == "you" and reader.at(first + 2) in _EXPLAIN:
        return True
    if word == "why":
        return reader.at(start - 1) not in POINTING | _OURS  # "why is the carousel so slow" asks for a repair
    if word in _ASKED_ABOUT and following == "you":
        return reader.at(first + 2) in _DO_YOU
    return word in _ASKED_ABOUT and first + 1 == start and not _CAN_WE & set(after)


def _is_told(before: Sequence[str], after: Sequence[str]) -> bool:
    """A sentence about a person without a word that wishes: "I saw a site with parallax", "my friend is a glass blower"."""
    if any(w in _OTHER_PEOPLE and before[max(k - 1, 0)] in _SOME_OF_THEM for k, w in enumerate(before)):
        return True  # "most sites use parallax"
    who = next((k for k in range(len(before) - 1, -1, -1) if before[k] in _PEOPLE), None)
    if who is None or before[who] in ("i", "we") and is_a_trade(after):  # "we're an animation studio": what the site is about
        return False
    return not _ASKS_FOR & set(before[max(who - 1, 0):])  # with the word before it: "can we have a carousel"


def _is_talked_about(reader: "Reader", start: int, before: Sequence[str], after: Sequence[str]) -> bool:
    """A sentence about the look in general: "gradients are everywhere", "neon gives me a headache", "video can wait"."""
    if _POSTPONED & set(after) or before[-1:] and before[-1] in _FOUND and before[-2:-1] and before[-2] in _FINDS and not _WELCOME & set(after):
        return True
    said = list(after[:4])
    return bool(said[:1]) and _is_the_subject(reader, start) and not _WELCOME & _without_likeness(after) and (
        said[0] in STATES and bool(_EVERYWHERE & set(after)) or said[0] in ("look", "feel") and len(said) > 1 and said[1] not in RESUMES | TAIL | _SITES
        or said[0] in _SAID_OF_A_LOOK and len(said) > 1 or said[:2] in (["has", "been"], ["have", "been"]) or bool(_TO_SOMEBODY & set(said[1:3])) and said[0] not in _JOINS)


def _without_likeness(words: Sequence[str]) -> Set[str]:
    """The words, but not the "like" of "dark feels like a nightclub"."""
    return {w for k, w in enumerate(words) if w != "like" or not k or words[k - 1] not in ("look", "feel", "sound", "smell", "read", "seem")}


def _is_a_wish(reader: "Reader", start: int, end: int, before: Sequence[str]) -> bool:
    """False for "brutalism is timeless", "nuke the gradients", "our homepage has a carousel", "the video there is slow"."""
    after = reader.forward(end, LOOKS)
    named = tuple(reader.stream[start:end]) in reader.plain_names or reader.at(start) == "dark"
    acts = reader.at(end) in ("look", "feel") and reader.at(end + 1) not in ENDS and _is_the_subject(reader, start)  # not "a bauhaus look for the team page"
    said = reader.item(end if acts else after)
    if named and said[1:] and said[0] in STATES | {"look", "feel"}:  # not "dark mode only"
        rest = _without_likeness(said)
        return bool(rest & _WELCOME) and not rest & CUES
    verb = reader.back(start - 1, POINTING | {"a", "an", "all", "very", "really", "quite", "full", "big", "huge", "lot", "of", "some", "nice"})
    in_mind = reader.stream[after:after + 2] == ["in", "mind"]
    if reader.at(start) in ("animate", "move") and reader.at(start - 1) in POINTING:
        return reader.at(start - 2) not in ("anything", "everything", "thing", "stuff")  # "charts that animate as they appear"
    if reader.at(verb) in _HAPPENED and "if" not in before:  # "we would love it if the page used webgl"
        return in_mind
    if reader.at(verb) in ("have", "has", "is", "use", "ha") and not set(reader.stream[start:end]) & _ASSETS and not (_WISHES | {"can", "could", "to"}) & set(before):
        owner = reader.said_before(verb)
        if len(owner) > 1 and owner[-1] in _SITES and owner[-2] in _OURS or owner[-1:] == ["we"] and reader.at(verb) != "is" or owner[-1:] == ["there"]:
            return in_mind  # "our homepage has a carousel", "we have a carousel", "there is a carousel"
    pointed = bool(POINTING & set(reader.stream[verb + 1:start]))
    if pointed and reader.at(after) in ("there", "here"):
        return False
    if reader.stream[max(verb - 1, 0):verb + 1] in (["easy", "on"], ["light", "on"]):
        return False
    alone = reader.at(after) in {",", ".", "and", "or"} | (RESUMES - WHILE) | TAIL
    return not (pointed and alone and reader.at(verb) not in _LEADS | set(ENDS) and verb not in reader.insisted)
