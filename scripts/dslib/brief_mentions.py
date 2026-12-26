"""What a brief mentions without asking for it: what was there before, what others do, a question, an opinion, a topic.

The last step of ``dslib/brief_refusals.py``. A look (a style, an effect, motion, 3D) is asked for by a noun phrase ("cards with
neon edges"), by a word that wishes ("we want parallax") and by a sentence about the page ("the hero is a gradient"). Any
other sentence only mentions it ("I read an article about neumorphism"). What is mentioned is left out and said back, so a
wish read as a mention costs one more option, while a mention read as a wish costs a design that nobody asked for.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Dict, Sequence, Set, Tuple

from dslib.brief_stream import ENDS, NEAR, occurrences
from dslib.brief_text import is_a_trade
from dslib.brief_words import CUES, EFFECT_WORDS, IT, LOOKS, MOTION_WORDS, NEW_ITEM, OPINIONS, POINTING, RESUMES, STATES, STATUS_QUO, TAIL, WEBGL_WORDS, WHILE

if TYPE_CHECKING:
    from dslib.brief_refusals import Reader

_WELCOME = frozenset("lovely amazing brilliant fantastic wonderful awesome superb neat adore want wanted need love loved like prefer preferred perfect great ideal fine good welcome required must important essential key goal idea direction way nice "
                     "favourite favorite best right sense encouraged ok okay allowed mandatory plus cool fit suitable appropriate thing brand beautiful expected "
                     "suit lift delight elevate improve enhance shine pop alive impress wow engage charm apart remember yes enough present worth happy proud smile".split())
_PRAISED = frozenset("approved praised compliment praise".split())  # "we got so many compliments for the video"
_LIKED_IT = frozenset("love loved like liked keep want wanted need enjoy enjoyed".split())  # "our old site was retro and people loved it"
_AGREED = frozenset("agree agreed convinced signed".split())
# "we have a video, use it in the hero", "I saw a site with neon and want the same": what the brief goes on to ask for
_TAKES = frozenset("use add include put show embed feature place insert display keep love want need like have do take copy get recreate apply reuse incorporate try stick pop work wire fire run play match echo mirror reflect "
                   "restore reinstate".split())
_A_FEW = frozenset("few couple bit lot".split())
_ONE_OF_IT = IT | frozenset("one some same".split())
_AND_THERE = frozenset("to into onto behind above below under over next when once if where in on at for as with too also please again instead everywhere there here so and asap well exactly now of both all".split())
_BEGINS_WITH = frozenset("open start begin lead go".split())  # "the page should open with it"
_CHOSEN = frozenset([("went", "with"), ("go", "with"), ("going", "with"), ("settled", "on"), ("landed", "on"), ("decided", "on"), ("agreed", "on"), ("voted", "for"), ("vote", "for"), ("opted", "for")])
_AGREES_TO = frozenset([("agreed", "to"), ("agree", "to"), ("go", "for"), ("went", "for"), ("going", "for"), ("happy", "with"), ("sold", "on")])
# "our video is too heavy. Compress it": whoever wants a thing repaired wants to keep it
_REPAIRS = frozenset("fix repair compress optimise optimize smooth tune debug improve polish tweak correct adjust restore refine solve sort speed lighten shrink".split())
_FAULTY = frozenset("broken buggy glitchy laggy missing lacking".split())  # "dark mode is broken on Android": to be repaired, so to be kept
_WE_HAVE = frozenset("there is are we have has a an our".split())  # "there is a carousel on the home page. Make it faster"
_LISTS_ON = frozenset("a an the some lot and".split())
_OWN_SENTENCE = frozenset("we i you please use add want need include make keep prefer give show should must will would can could is are was were do does let put new now".split())
_HOW_MUCH = frozenset("more less look feel a an bit lot much very really all nice and".split())
_FILL_A_LIST = LOOKS | TAIL | POINTING | NEW_ITEM | frozenset("one two three four five six several couple few many some and or any all lot of very quite now today too etc currently background card button hero text".split())
_TROUBLES = frozenset("bother worry concern bug wrong bad worst trouble stress".split())  # "what bothers me is the carousel"
_EVEN = frozenset("even exactly actually really the hell heck on earth".split())  # "what even is brutalism"
_MEANS_OF = frozenset("with using through via by in".split())  # "tell our story with parallax"
_KIND_OF = POINTING | NEW_ITEM | frozenset("all big huge nice cool really very short simple subtle small little few full of lovely".split())
_LEADS = frozenset("loved liked adore adored enjoyed in on with of to for at by from into like as toward around about than plus and or but via using want need use add include keep love prefer make get give have see hide play pause load loop "
                   "try choose pick go take bring show apply follow embrace build create do doing think consider imagine say mean evoke channel capture match reflect echo celebrate "
                   "push explore enjoy admire maintain retain expand extend is are be fix improve polish refine tune speed up smooth optimise optimize debug repair rework redo rebuild review "
                   "audit check test remember".split())
_HAPPENED = frozenset("launched introduced advertised had used tried was were did went gave made built got relied leaned depended contained featured looked felt added included installed".split())
_PROPOSED = frozenset("brought floated raised suggested proposed pitched offered presented recommended delivered gave showed tried".split())
_NAGS = frozenset("seeing hearing noticing telling asking saying suggesting pushing begging urging nagging sending insisting recommending".split())  # "my nephew keeps suggesting x"
_AUDIENCE = frozenset("user visitor customer reader client people member patient guest fan everyone everybody".split())  # what these keep asking for is a wish
_RIVALS = frozenset("competitor competition rival".split())
_PERIODS = frozenset("time year month week season round version decade century".split())  # "last year", not "last thing"
_WISHES = frozenset("want need should would like prefer please make let must".split())
_INSISTS = _WISHES | frozenset("with only add include use keep but".split())  # a thing refused elsewhere is wanted here ("a carousel only on the home page")
_OURS = frozenset("our my their".split())
_SITES = frozenset("site website homepage page app application shop store blog portfolio dashboard landing hero header template theme version design redesign relaunch product".split())
_ASSETS = WEBGL_WORDS - {"webgl", "webgpu", "shader"} | {"video", "audio", "sound"}  # "we have a video of the bakery" is something to show
_SUBORDINATE = frozenset("without that which who so because since when while where if unless until as than then just only instead".split())
_BINDS = frozenset("should must can need to may".split())  # "the gradient must not move" says how it has to be
_HURTS = frozenset(stem + ending for stem in "scare annoy confuse distract irritate bore alienate intimidate repel offend hurt kill ruin slow bother frustrate overwhelm frighten cheapen".split()
                   for ending in ("", "d" if stem.endswith("e") else "led" if stem == "repel" else "ed"))
_WHAT_KIND_OF = frozenset("a an the so really at all that very ever".split())
_DRAFTS = frozenset("mockup draft concept one stuff thing layout idea".split())  # "the brutalist mockup scared us"
_ON_THE_WAY = STATES | frozenset("tend to".split())  # "tends to annoy"
_WHAT_WE_HAVE = frozenset([("is", "what", "we", "have"), ("is", "what", "we", "had"), ("is", "what", "there", "is")])
_HAS_BEEN = frozenset("have be look use do feel sell make build study teach".split())  # "we used to have it", not "a form used to book"

# A sentence about a person asks for a look only with one of the words of the second set between the two.
_PEOPLE = frozenset("i we he she boss friend client colleague designer nephew niece brother sister wife husband partner son daughter mum mom dad father mother cousin uncle aunt neighbour neighbor flatmate "
                    "mate kid student teacher lecturer intern developer grandson granddaughter".split())
# what somebody else may do with a look without wanting it on this page: "my son builds things with x", "the intern used x"
_DOES = frozenset("add adding use using include including build building create creating make making give keep keeping open opening start starting try trying look do go going plan can could may will consider considering "
                  "considered think thinking developing working ready if".split())
_OTHERS = (STATUS_QUO | _PEOPLE) - frozenset("current currently existing old today i we".split())
_ASKS_FOR = _WISHES | frozenset("dying wanted love loved add adding use using include including give keep keeping build building create creating design designing redesign redesigning make making launch launching "
                                "open opening start starting plan planning go going gone try trying aim aiming hope hoping imagine picture think thinking consider considering looking look after request "
                                "requested require expect can could may will insist ask asked asking demand choose chose chosen decided pick picked settled agreed happy fan into keen excited wish envision "
                                "wanting adore adored take ll signed insisted insisting demanded demanding specified ready mind dream dreaming fine ok okay liked rather redo rebuilding relaunching refreshing developing working do if switch switching".split())
_OPENERS = frozenset("and so also hey hi hello ok okay well then please but".split())
_ASKED_ABOUT = frozenset("is are was were does do did has have".split())
_CAN_WE = frozenset("possible ok okay fine allowed doable feasible option included available work fit help suit".split())  # "is dark mode possible?"
_ASKS_US = frozenset("we us can could add include make put build want need".split())  # "do you think we could have x", "do you want me to add x"
_HOW_IS_IT = frozenset("long old many common popular".split())
_EXPLAIN = frozenset("explain define describe compare tell".split())  # "can you explain neumorphism?"
_TEXTS = frozenset("note notes poll survey vote touched view opinion series column session seminar webinar lesson module episode issue newsletter panel exhibition exhibit show piece chapter opinion debate discussion research report news quiz magazine thesis dissertation article post talk tutorial thread book course lecture workshop documentary paper essay history guide video podcast blog".split())
_ITS_STORY = frozenset("rise fall history story future end death origin role use popularity return comeback importance psychology impact".split())
_TERMS = frozenset("term word phrase expression".split())  # "the term neumorphism"
_SPEAKS_OF = frozenset("mentions mentioning explain explained explaining describe described pronounce spell research researching researched investigate investigated invented coined discuss discussed discussing debate debated mention mentioned cover covered study studied studying teach teaching taught learn learning learned learnt".split())
_MEANS = frozenset("is are was were mean meant stand".split())  # "asked me what x is"
_KEEN = frozenset("how what crazy excited passionate serious think thinking mad enthusiastic dreaming all doubt".split())  # "how about parallax", "we are serious about 3d"
_EVERYWHERE = frozenset("everywhere common popular trendy trending ubiquitous fad hype everyone".split())
_POSTPONED = frozenset("later eventually someday wait".split())
_PUT_OFF = _POSTPONED | frozenset("maybe perhap possibly probably can that this for in the a one day phase version two 2 year next not now yet".split())
_JOINS = frozenset("for on in at by from with into to of and or that which as when where if so because please like".split())
# "neon screams template", "carousels belong in a museum": what one says of a look, and not what its noun phrase goes on with ("neon look")
_SAID_OF_A_LOOK = frozenset("featured came showed appeared divide belong scream tend cause caused make made give drive remind clash age date come go get got take kill ruin read smell sound seem add bring serve break violate lose lost won keep "
                            "hurt".split())
_FANS = frozenset("lover person people fan fanatic enthusiast".split())  # "I'm a neon person"
_FOUND = frozenset("find found".split())  # "our users find parallax confusing"
_FINDS = _PEOPLE | frozenset("they user visitor customer reader people member patient client team".split())
_OTHER_PEOPLE = frozenset("site website people company brand agency designer business shop startup app".split())
_HAS = frozenset("has have had use used sell sold show showed contain".split())
_WHOSE = frozenset("the a an my our his her their one another some".split())
_GOES_ON_ABOUT = frozenset("we i you that who which of in at for from with on next s downstair upstair".split())
_ON_THE_PAGE = _SITES | frozenset("page section hero header footer".split())  # "our student union site has x" is about the site
_SOMEBODY = _PEOPLE - frozenset("i we he she client designer developer".split()) | frozenset("grandmother grandma grandfather grandpa tutor accountant vet officer agent volunteer speaker rival competitor competition door "
                                                                                            "downstairs upstairs opposite box packaging lorry truck van shopfront uniform brochure flyer".split())
_ANOTHERS = frozenset("his her their your another somebody someone".split())
_NAMES_A_THING = _SITES | frozenset("conference portal platform tool event night week club group community union association society art friendly centre center zone area hub lounge".split())
_FOR_EXAMPLE = frozenset("demo sample example neighbour neighbor door".split())  # "the company next door"
_BRINGS = frozenset("went opted chose picked launch launched advertise advertised spend spent compare compared boast boasted offer offered rely relied has have had use used get got run ran came come feature featured contain contained show showed include included add added is was".split())  # what somebody's site does
_THREATS = frozenset("scream cry quit leave cancel cancelling die kill walk puke vomit sue faint resign".split())
_SOME_OF_THEM = frozenset("most many some other few every".split())  # "most sites use parallax"
_TO_SOMEBODY = frozenset("me us people user customer visitor everyone".split())  # "neon gives me a headache"


def set_aside_mentions(reader: "Reader") -> None:
    """Leave out what the brief only mentions, unless it asks for it elsewhere."""
    refused_at: Dict[Tuple[str, ...], int] = {}  # where each refused thing stands last
    for k in range(len(reader.stream)):
        if not reader.kept[k] and reader.stream[k] not in ENDS:
            refused_at[reader.core(tuple(reader.stream[k:k + reader.size(k)]))] = k
    i, listed = 0, 0  # up to where a list goes on that began with something mentioned: "competitors use gradients, neon and glass"
    while i < len(reader.stream):
        size = reader.size(i)
        unit = tuple(reader.stream[i:i + size])
        look = unit in reader.plain_names or bool(set(unit) & (EFFECT_WORDS | WEBGL_WORDS | MOTION_WORDS)) or reader.at(i) == "dark"
        if reader.kept[i] and (look or unit in reader.moods or set(unit) & reader.tools or unit in reader.packages) and (
                i < listed and not is_taken_up(reader, i, i + size)
                or not _is_asked_for(reader, i, i + size, look) or look and reader.core(unit) in reader.refused and not reader.refused_piece(reader.core(unit), reader.at(i + size))
                and (i < refused_at.get(reader.core(unit), -1) or not _INSISTS & {*reader.said_before(i), reader.at(i + size)})):
            reader.set_aside(i, i + size)
            if _is_told_of(reader, i, i + size):
                listed = max(listed, _end_of_the_list(reader, i + size))
        i += size
    reader.unclear = [thing for thing in dict.fromkeys(reader.unclear) if thing not in reader.refused and not occurrences(reader.kept, thing)]


def _is_told_of(reader: "Reader", start: int, end: int) -> bool:
    """Whether it is what there was, or what others have: then the rest of the list is, too."""
    before, after = reader.said_before(start), reader.item(end)
    return _looks_back(before, after, False) or _is_told(before, after) or _is_somebody_elses(before, after)


def _end_of_the_list(reader: "Reader", end: int) -> int:
    """Where the items stop that name looks and nothing else."""
    items = []
    rest = reader.item(end, 16)
    if rest and not _OWN_SENTENCE & set(rest):
        end += len(rest)  # "a video (of their lorries), a carousel (of reviews)"
    while reader.at(end) == "," and end not in reader.list_ends:
        whole = reader.item(end + 1)
        said = whole[:next((k for k, w in enumerate(whole) if k and w in ("that", "which", "who") and whole[k - 1] != "and"), len(whole))]  # "and a video (that shouted)"
        item = [w for w in said if w not in _FILL_A_LIST]
        k = len(item) if whole[:1] and whole[0] in _LISTS_ON and not _OWN_SENTENCE & set(whole) else 0
        while k < len(item) and (reader.is_known(tuple(item[k:k + 2])) or reader.is_known(tuple(item[k:k + 1]))):
            k += 2 if reader.is_known(tuple(item[k:k + 2])) else 1
        if k < len(item) or not item:
            break
        items.append(end)
        end += 1 + len(reader.item(end + 1))
    end = reader.list_ends.get(end, end)
    reader.list_ends.update(dict.fromkeys(items, end))  # asked for at every item: a list of thousands would take minutes
    return end


def _is_asked_for(reader: "Reader", start: int, end: int, look: bool) -> bool:
    if start in reader.certain or look and is_taken_up(reader, start, end):
        return True
    verb = reader.back(start - 1, POINTING | {"a", "an"})
    if reader.at(verb) == "restore" or reader.at(verb) == "back" and reader.at(verb - 1) in ("bring", "put") or "broken" in reader.item(end)[:3]:
        return True  # "please bring back the x we had before", "the video testimonials are broken"
    if start in reader.doubtful or _is_denied_before(reader, start) or is_turned_round(reader, start, end) or reader.at(start - 1) in OPINIONS or _is_second_to_another(reader, start):
        return False
    before, after = reader.said_before(start), reader.item(end)
    if after[:2] == ["in", "mind"] or after[:1] and after[0] in _FANS or _PRAISED & set(before) or tuple(reader.stream[start - 2:start]) in _CHOSEN and not _ANOTHERS & set(before) or reader.insisted & set(range(start - len(before), start)):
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


def is_taken_up(reader: "Reader", start: int, end: int) -> bool:
    """Whether the brief goes on to ask for what it names here: "we have a video, use it in the hero", "I saw x and want the
    same", "a video that we'd love to use", or for its repair: "the gradient looks banded, fix it"."""
    after = reader.item(end, 16)
    who = next((k + 1 for k, w in enumerate(after[:8]) if w in ("that", "which")), len(after))
    if after[:3] in (["to", "go", "on"], ["to", "go", "in"], ["to", "go", "at"]) or after[who:who + 1] in (["we"], ["i"]) and (
            {"love", "like", "adore", "want"} & set(after[who + 1:who + 4]) and not CUES & set(after)):
        return True
    before = set(reader.said_before(start))
    ours = before & (POINTING | _OURS | _WE_HAVE)
    broken = not before - POINTING - _OURS - _WE_HAVE - _OPENERS - {w for part in reader.parts for w in part}
    repairs = _REPAIRS | ({"make"} if ours and not (_HURTS - {"slow"}) & set(after) else set())  # "the video is slow, make it load faster"
    k, listed = end, _end_of_the_list(reader, end)
    for step in range(6):
        said = reader.item(k, 16)
        if step and k <= listed:
            k += len(said) + 1
            continue
        if step and any(reader.is_thing(n) and reader.at(n) not in MOTION_WORDS for n in range(k, k + len(said))):
            return False  # an "it" is something else now
        denied = bool(CUES & set(said))
        if denied and step:
            return False
        if not denied and any(_asks_for_it(said, p) for p in range(len(said))):
            return True
        repair = reader.forward(k, _OPENERS | {"can", "could", "would", "you", "we", "to", "need"}) - k
        if step and broken and said[repair:repair + 1] and said[repair] in repairs and not (said[repair] == "make" and _is_the_look_of_the_page(reader, k + repair + 2)):
            return True
        k += len(said) + 1
    return False


def _is_the_look_of_the_page(reader: "Reader", i: int) -> bool:
    """"Make it plain", "make it more modern": it is the page then, and not the thing named before."""
    i = reader.forward(i, _HOW_MUCH)
    return reader.is_mood(i) or reader.at(i) in ("plain", "flat", "static", "our", "still")


def _asks_for_it(said: Sequence[str], p: int) -> bool:
    """Whether the word at ``p`` asks for an "it": "use it", "want the same", "can ours be like that", "it would look great"."""
    word, rest = said[p], list(said[p + 1:])
    if word in IT and not p and rest[:1] and rest[0] in ("would", "could", "will", "might"):
        return bool(_WELCOME & set(rest[1:5]))
    if word == "like" and rest[:1] != ["the"]:
        return rest[:1] != [] and rest[0] in (_ONE_OF_IT if said[max(p - 1, 0)] == "would" else IT) and (len(rest) < 2 or rest[1] in _AND_THERE) and bool((_WISHES | {"can", "could", "ours", "make", "something", "do"}) & set(said[:p]))
    if word in _BEGINS_WITH:
        return rest[:1] == ["with"] and rest[1:2] != [] and rest[1] in IT and (len(rest) < 3 or rest[2] in _AND_THERE)
    if (word, *rest[:1]) in _AGREES_TO:
        return rest[1:2] != [] and rest[1] in IT
    if word == "should" and ({"too", "also", "match"} & set(rest[:3]) or said[max(p - 1, 0)] == "so"):
        return True  # "our deck uses x, and so should the site"
    if word not in _TAKES:
        return False
    rest = rest[1:] if rest[:1] in (["exactly"], ["just"], ["precisely"]) else rest
    if rest[:1] == ["a"] and rest[1:2] and rest[1] in _A_FEW:
        return True  # "I have videos and I'd love a few on there"
    rest = rest[1:] if rest[:2] == ["the", "same"] else rest
    return rest[:1] != [] and rest[0] in _ONE_OF_IT and (len(rest) < 2 or rest[1] in _AND_THERE | LOOKS)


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
    if reader.at(j) == "over" and {"day", "time"} & set(reader.item(start, 6)) and {"any", "every"} & set(reader.item(start, 6)):
        return True  # "x over y any day"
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
        if word in ("not", "never") and next((w for w in item[k + 1:] if w not in _WHAT_KIND_OF), ".") in OPINIONS:
            return False  # "x is not boring", "x is never a mistake"
        linked = bool(set(item[max(k - 4, 0):k]) & (STATES | {"look", "feel", "turn", "turned"}))
        if word in ("no", "nothing") and k and _is_the_subject(reader, start) and item[k - 1] not in _JOINS | {"have", "has", "had", "need", "just", "only"}:
            return True  # "x adds nothing", "x serves no purpose"
        if word in ("not", "never", "nobody") and not set(item[max(k - 1, 0):k]) & _BINDS and following not in ("only", "just") and end + k not in reader.insisted:
            return linked or word == "nobody" or word == "never" and not k
        if word in OPINIONS and linked or word in _HURTS and k < 5 and set(item[:k]) <= _ON_THE_WAY | LOOKS | _SITES | _DRAFTS and (word != "slow" or following in ("down", "the", "everything", "it")):  # "x hurts readability"
            return True
        if word == "too" and following not in (",", ".", "and", "please", "for", "on", "in") and "not" not in item[:k]:  # "we find x too harsh"
            return True
    return False


def _looks_back(before: Sequence[str], after: Sequence[str], to_show: bool) -> bool:
    """Whether the item tells of the past or of somebody else: "our old site was retro", "competitors use it", "we tried it".
    What there is ``to_show`` may be from last year."""
    if _RIVALS & set(before) and not (_WISHES | {"we", "us"}) & set(before):
        return True
    now = next((k for k, w in enumerate(before) if w == "once" and before[max(k - 1, 0)] in ("i", "we", "he", "she", "they") or w in STATUS_QUO and (w != "last" or before[k + 1:k + 2] and before[k + 1] in _PERIODS | _SITES | {"agency", "designer"})), len(before))
    acts = STATES | _HAPPENED | _PROPOSED | {"look", "feel", "use"} | ({"insisted"} if now < len(before) and before[now] not in _AUDIENCE | _PEOPLE else set())  # "our last agency insisted on x"
    told = next((k for k in range(len(before) - 1, now, -1) if before[k] in acts), None)
    if told is None:  # "we used to have", "they suggested something"
        told = next((k for k, w in enumerate(before) if w in _PROPOSED or w in _NAGS and before[max(k - 1, 0)] in ("keep", "kept") and not _AUDIENCE & set(before[:k]) or w == "used" and before[k + 1:k + 2] == ["to"] and before[k + 2:k + 3] and before[k + 2] in _HAS_BEEN), None)
    if told is not None:
        return not _WISHES & set(before[min(now, told):])
    return after[:1] and after[0] in ("was", "were") or tuple(after[:4]) in _WHAT_WE_HAVE or not to_show and any(w == "last" and after[k + 1:k + 2] and after[k + 1] in _PERIODS or w == "ago" for k, w in enumerate(after))


def _is_a_topic(reader: "Reader", start: int, after: Sequence[str]) -> bool:
    """"an article about neumorphism", "a talk on parallax", "the term glassmorphism", "asked me what x is": not what the page
    looks like, but what somebody speaks of."""
    before = reader.said_before(start)
    if before[-1:] and (before[-1] in _TERMS or before[-1] == "what" and after[:1] and after[0] in _MEANS):
        return True  # "the term x"
    if not _WISHES & set(before) and ("called" in before or any(w in ("about", "compare", "compares", "comparing") and "how" in before[k + 1:] for k, w in enumerate(before))):
        return True  # "a book called Living With x", "a workshop about how painters handle x", "my thesis compares how banks use x"
    j = reader.back(start - 1, POINTING | {"a", "an", "all"})
    while j > start - NEAR and reader.at(j) in ("and", "or") and reader.thing_ending_at(j - 1):  # "about gsap and webgl"
        j = reader.back(j - 1 - reader.thing_ending_at(j - 1), POINTING | {"a", "an", "all"})
    if reader.at(j) == "of" and reader.at(j - 1) in _ITS_STORY and reader.at(j - 1) not in _TEXTS:
        j = reader.back(j - 2, POINTING | {"a", "an"})  # "about the rise of x"
    if reader.at(j) in ("about", "on") and reader.at(j - 1) in ("is", "are", "s") and _TEXTS & set(before):
        return True  # "the lecture notes are about x", "the exhibition is on the x"
    if any(w in ("write", "writes", "writing", "blog", "blogging") and "about" in before[k + 1:] for k, w in enumerate(before)) and not _WISHES & set(before):
        return True  # "I write about web trends: x, y, that sort of thing"
    return reader.at(j) == "about" and reader.at(j - 1) not in _KEEN or reader.at(j) in ("on", "of", "to") and reader.at(j - 1) in _TEXTS or reader.at(j) in _SPEAKS_OF


def _is_somebody_elses(before: Sequence[str], after: Sequence[str]) -> bool:
    """"my neighbour's template came with x", "the museum has x on its website", "sites that use x" (which have no article)."""
    if any(w in ("its", "his", "her", "their") and k and after[k - 1] in ("on", "in") and _SITES & set(after[k + 1:k + 4]) for k, w in enumerate(after)):
        return True  # "the band that plays after us has x on their website"
    if any(w == "theirs" and k and after[k - 1] in ("on", "in") for k, w in enumerate(after[:6])):
        return True  # "the shop down the road has a 3d logo on theirs"
    if "whether" in before and not {"wonder", "wondering"} & set(before):
        return True  # "a customer asked whether we'd considered x"
    if _has_another_subject(before):
        return True
    if (_ASKS_FOR - _BRINGS) & set(before):
        return False
    whose = next((k for k, w in enumerate(before) if w in _ANOTHERS or w in _FOR_EXAMPLE or w == "them" and "of" in before[:k]), len(before))
    if _BRINGS & set(before[whose + 1:whose + 7]):
        return True  # "her banking app has x", "your piece for the dentist uses x", "the template demo shows x", "half of them advertised x"
    for k, word in enumerate(before):
        if word in _SITES and "s" in before[max(k - 3, 0):k] and _BRINGS & set(before[k + 1:k + 4]):
            return True
        if word in _SITES and before[k + 1:k + 2] and before[k + 1] in ("that", "which", "who") and before[max(k - 1, 0)] not in POINTING | NEW_ITEM | {"one", "your", "new"}:
            return True
    return False


def _has_another_subject(before: Sequence[str]) -> bool:
    """"My pottery tutor has x", "the agent downstairs has x": somebody else has or does it, and nothing is asked. A subject that is only unfamiliar
    ("the top strip has a carousel") is taken to be a part of the writer's own page: dropping a wish is the worse mistake."""
    verb = next((k for k in range(len(before) - 1, 0, -1) if before[k] in _HAS), 0)
    words = list(before[:verb])
    while words and words[0] in _OPENERS:
        words.pop(0)
    subject = words[:next((k for k, w in enumerate(words) if k and w in _GOES_ON_ABOUT), len(words))]
    another = len(subject) > 1 and subject[0] in _WHOSE and (subject[0] in _ANOTHERS or bool(set(words) & _SOMEBODY))  # "the kettle's box has x"
    return another and not set(subject) & _ON_THE_PAGE and not (_WISHES | {"we", "i", "and", "but", "so"}) & set(before[verb:])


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
    said = reader.stream[first:start]
    if word == "who" or word == "when" and following in _ASKED_ABOUT:
        return True
    if word == "what" and following not in ("about", "if"):  # "what we want is parallax", "what would be cool is some neon" are no questions
        asked = next((k for k, w in enumerate(said) if k and w not in _EVEN), 0)
        return not {"is", "are", "was", "were"} & set(said[asked + 1:]) or bool((_HURTS | _TROUBLES) & set(said))
    if word in _EXPLAIN or word in ("can", "could", "would") and _EXPLAIN & set(reader.stream[first + 1:first + 5]):
        return reader.at(reader.back(start - 1, _KIND_OF)) not in _MEANS_OF
    if word == "why":
        return reader.at(start - 1) not in POINTING | _OURS  # "why is the carousel so slow" asks for a repair
    if word == "is" and following == "it" and reader.at(first + 2) == "true":
        return True
    if word in _ASKED_ABOUT and following in ("you", "your"):
        return not _ASKS_US & set(said)
    if word == "how" and (following in _HOW_IS_IT or _ASKED_ABOUT & set(said[2:]) and not _ASKS_US & set(said)):
        return True
    if word in ("have", "do") and (not after or after[0] in RESUMES | TAIL | {"and"}):
        return False  # "have parallax on the page"
    return word in _ASKED_ABOUT and first + 1 == start and not _CAN_WE & set(after)


def _is_told(before: Sequence[str], after: Sequence[str]) -> bool:
    """A sentence about a person without a word that wishes: "I saw a site with parallax", "my friend is a glass blower"."""
    if any(w in _OTHER_PEOPLE and _SOME_OF_THEM & set(before[max(k - 2, 0):k]) for k, w in enumerate(before)):
        return True  # "most (furniture) sites use parallax"
    who = next((k for k in range(len(before) - 1, -1, -1) if before[k] in _PEOPLE and not {"m", "am", "not", "re"} & set(before[max(k - 2, 0):k])  # not "I'm not a designer"
                and not _NAMES_A_THING & set(before[k + 1:k + 2])), None)  # not "our developer conference"
    if who is None or before[who] in ("i", "we") and is_a_trade(after):  # "we're an animation studio": what the site is about
        return False
    if {"would", "could", "might"} & set(after[:3]) and (_WELCOME - {"right"}) & set(after):
        return False  # "I reckon x would suit us"
    wishes = _ASKS_FOR if before[who] in ("i", "we") or {"to", "that"} & set(before[who:]) else _ASKS_FOR - _DOES
    return not wishes & set(before[max(who - 1, 0):])  # with the word before it: "can we have a carousel"


def _is_talked_about(reader: "Reader", start: int, before: Sequence[str], after: Sequence[str]) -> bool:
    """A sentence about the look in general: "gradients are everywhere", "neon gives me a headache", "video can wait"."""
    put_off = after if after or reader.at(start) in ENDS else reader.item(start + reader.size(start) + 1, 6)  # "video: maybe later"
    if _POSTPONED & set(put_off) and (after or set(put_off) <= _PUT_OFF) or before[-1:] and before[-1] in _FOUND and before[-2:-1] and before[-2] in _FINDS and not _WELCOME & set(after):
        return True
    said = list(after[:4])
    if before[-2:] == ["think", "about"] and {"after", "once", "when", "next", "then"} & set(after[:3]):
        return True  # "we'll think about x after the shop makes money"
    return bool(said[:1]) and _is_the_subject(reader, start) and not _WELCOME & _without_likeness(after) and (
        said[0] in STATES and bool(_EVERYWHERE & set(after)) or said[0] in ("look", "feel") and len(said) > 1 and said[1] not in RESUMES | TAIL | _SITES
        or said[0] in _SAID_OF_A_LOOK and len(said) > 1 or said[:2] in (["has", "been"], ["have", "been"]) or bool(_TO_SOMEBODY & set(said[1:3])) and said[0] not in _JOINS | STATES)


def _without_likeness(words: Sequence[str]) -> Set[str]:
    """The words, but not the "like" of "dark feels like a nightclub"."""
    return {w for k, w in enumerate(words) if w != "like" or not k or words[k - 1] not in ("look", "feel", "sound", "smell", "read", "seem")}


def _is_a_wish(reader: "Reader", start: int, end: int, before: Sequence[str]) -> bool:
    """False for "brutalism is timeless", "nuke the gradients", "our homepage has a carousel", "the video there is slow"."""
    after = reader.forward(end, LOOKS)
    named = tuple(reader.stream[start:end]) in reader.plain_names or reader.at(start) == "dark"
    acts = reader.at(end) in ("look", "feel") and reader.at(end + 1) not in _JOINS | set(ENDS) and _is_the_subject(reader, start)  # not "bauhaus look for the team page"
    said = reader.item(end if acts else after)
    if named and said[1:] and said[0] in STATES | {"look", "feel"}:  # not "dark mode only"
        rest = _without_likeness(said)
        return (bool(rest & (_WELCOME | _FAULTY)) or said[-1] == "us" and said[0] in STATES) and not rest & CUES  # "brutalism is so us"
    verb = reader.back(start - 1, POINTING | {"a", "an", "all", "very", "much", "really", "quite", "full", "big", "huge", "lot", "of", "some", "nice"})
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
    if reader.at(verb) in ("me", "us") and reader.at(verb - 1) in ("give", "get", "bring"):
        return True  # "give me all the x you've got"
    if reader.at(after) in STATES and _WELCOME & _without_likeness(said) and not CUES & set(said):
        return True  # "our users said the animations are the best part"
    alone = reader.at(after) in {",", ".", "and", "or"} | (RESUMES - WHILE) | TAIL
    return not (pointed and alone and reader.at(verb) not in _LEADS | set(ENDS) and verb not in reader.insisted)
