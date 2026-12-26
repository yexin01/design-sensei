"""The text of a design brief, made ready for reading: one spelling for each thing, contractions spelled out, lists under a
heading that refuses ("Avoid:") written as refusals, names of companies taken out, and a stream of stemmed words at the end.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Iterator, List, Mapping, Sequence

from dslib.brief_words import EFFECT_WORDS, HOMONYMS, MOTION_WORDS, NAMED_THINGS, VOCABULARY, WEBGL_WORDS, Phrase
from dslib.textutil import STOPWORDS, fold, tokenize

# spellings rewritten before the words are read
_REWRITES = tuple((re.compile(pattern, re.IGNORECASE), replacement) for pattern, replacement in (
    (r"\bgood\s+(?:grief|lord|heavens|god)\b|\bfor\s+(?:heaven|god|goodness|pity|pete)['\u2019]?s?\s+sake\b", " "), (r"\bw/o\b", "without"), (r"\bgotta\b", "have to"), (r"\bwanna\b", "want to"), (r"\bgonna\b", "going to"), (r"\bleast\s+of\s+all\b|\b(?:nah|nope)\s+(?:to|on|for)\b", "no"),
    (r"\b(?:annoyed|disappointed|upset|unhappy|furious|angry|sad|sorry|horrified|shocked|embarrassed)\s+to\s+(?:see|find|get|have)\b", "avoid"), (r"\ba\s+sucker\s+for\b", "in love with"),
    (r"\bw/(?=\s|[a-z])", "with "),
    (r"!=|\u2260", " is not "), (r"\bnothing\s+but\b", "only"), (r"(?<![\w.,:%-])0(?=\s+[a-z]{3})", "zero"), (r"[\u274c\u2716\u2718\u2717\U0001f6ab\u26d4]\ufe0f?(?!\s*(?:do(?:n['\u2019]?t)?|not?|avoid|never|without)\b)", " no "),  # a red cross says it
    (r"(?<![a-z])can['\u2019]?t(?![a-z])|\bcannot\b", "can not"), (r"(?<![a-z])won['\u2019]?t(?![a-z])", "will not"), (r"(?<=[a-z])n['\u2019]t(?:['\u2019]?s)?(?![a-z])", " not"),
    (r"\b(it|that|this|which|there)['\u2019]s(?![a-z])", r"\1 is"), (r"\b(i|we|you|they|he|she|it)['\u2019]d(?![a-z])", r"\1 would"),
    (r"\bno[ -]?(?:one|body)\s+(?:does|makes|builds|designs)\s+([^.,;!?\n]{1,60}?)\s+(?:like|better\s+than|as\s+well\s+as)\s+(?:you|us|we|them|they)\b", r"\1"),  # praise
    (r"\b(do|does|did|is|are|was|were|should|would|could|must|need|has|have)nt\b", r"\1 not"), (r"\bno[ -]one\b", "nobody"),
    # no time, room or budget for it, however it is put
    (r"\b(?:not|no|zero)\s+(?:have\s+)?(?:(?:real|big|enough|the|any|much|more)\s+)*(?:need|room|budget|time|place|space|money|capacity|resources?|appetite|interest|desire|reason|use|point|patience|love|taste|energy"
     r"|tolerance)\s+(?:for|in|of|to\s+(?:have|use|add|include|build|do|make))\s+", "no "),
    (r"\b(?:hard|big|firm|huge|strong)\s+no\s+(?:on|to|for)\b|\bno\s+thank(?:s|\s+you)?\s+to\b", "no"), (r"\bno\s+way\s+(?:that\s+)?(we|i|they)\b", r"\1 will not"),
    # a "no" in a welcome: "I don't mind animations", "nothing against gradients", "can't have too many", "nobody will complain about video"
    (r"\bnot\s+(?:mind|worry\s+about|say\s+no\s+to|lack|(?:be\s+)?(?:afraid|scared|shy|hesitant|ashamed)\s+(?:of|about|to|with)|hesitate\s+to|wait\s+to|opposed\s+to|averse\s+to|against|hold\s+back\s+on)\b"
     r"|\bnever\s+say\s+never\b|\bnothing\s+(?:against|wrong\s+with)\b|\bno\s+(?:problems?|issues?|objections?|complaints?|quarrel)\s+(?:with|to|about|against)\b"
     r"|\b(?:nobody|not\s+anybody|not\s+anyone)\s+(?:(?:will|would|is\s+going\s+to|ever)\s+)*(?:complains?|minds?|objects?)(?:\s+(?:about|to))?\b", " like "),
    (r"\b(?:not|never)\s+(?:skimp|stint|scrimp|hold\s+back|go\s+easy|be\s+(?:shy|stingy|sparing|frugal))\s+(?:on|with|about)\b", "use"),
    (r"\b(?:must|should|may|can|could|shall)\s+(?:not|never)\s+be\s+(?:missing|missed|absent|forgotten|left\s+out|omitted|skipped|overlooked|dropped|removed|excluded|lost|lacking)\b", "is required"),
    (r"\bcan\s+(?:not|never)\s+(?:ever\s+)?(?:have|get)\s+(?:enough|too\s+(?:many|much))\b", "want lots"),
    (r"\bnever\s+(?:enough|too\s+(?:many|much))\b|\bcan\s+(?:not|never)\s+(?:ever\s+)?be\s+(?:enough|too\s+(?:many|much))\b|\bnot\s+(?:have\s+)?enough\b"
     r"|\bno\s+(?:shortage|lack|end)\s+of\b", "lots of"),
    # "leaving out x would be a mistake", "it would be a shame to drop x"
    (r"\b(?:leaving\s+out|(?:leav|dropp|skipp|remov|los|cutt|omitt|avoid|miss)ing)\s+([^.,;!?\n]{1,60}?)(?:\s+out)?\s+(?:would|will)\s+be\s+(?:an?\s+)?(?:[a-z]+\s+)?"
     r"(?:mistake|shame|pity|crime|error|loss|waste|wrong|sad|foolish|stupid|silly|unwise)\b", r"keep \1"),
    (r"\b(?:mistake|shame|pity|crime|error|waste|wrong|sad|foolish|stupid|silly|unwise)\s+(?:not\s+to\s+(?:have|use|include|add)|to\s+(?:leave\s+out|drop|skip|remove|lose|cut|omit|avoid|miss))\b", "good to keep"),
    # "a over b": b is what is not wanted
    (r"\b((?:prefer|choos|chos|pick|favou?r)(?:e|es|s|ed|ing)?\b[^.,;!?\n]{1,60}?)\s+over\b", r"\1 rather than"),
    (r"\b((?:take|want|have|like|give\s+(?:me|us))\b[^.,;!?\n]{1,60}?)\s+over\b(?!\s+(?:the|an?|our|my|your|its|their|each|every|it|them|this|that|these|those|top|all|time|there|here)\b)", r"\1 rather than"),
    # "everything except b", "use whatever you like apart from b"
    (r"((?:^|[.,;:!?\n])(?:(?!\b(?:not?|never|nothing|nobody|none|without)\b)[^.,;:!?\n]){0,80}?\b(?:everything|anything|whatever|any|every|all)\b[^.,;:!?\n]{0,60}?)"
     r"\s+(?:except(?:\s+for)?|excluding|(?:apart|aside)\s+from|besides|other\s+than)\b", r"\1 no"),
    (r"\bwho\s+(?:does|do|would|will|could)\s+not\b", "we"), (r"\b(?:nobody|who)\s+(?:will|would|can|could)\s+(?:say\s+no\s+to|refuse|resist|turn\s+down)\b", "we love"),
    (r"([a-z][a-z ]{1,30}?)\s*[?:]\s*as\s+(few|little)\s+as\s+possible\b", r"as \2 \1 as possible"),  # "animations? As few as possible"
    (r"\bnot\s+hurt(?=\s*(?:[.,;!?\n]|$)|\s+(?:either|at\s+all|to\s+(?:have|add|use))\b)", "be fine"), (r"\bnot\s+(?:you\s+)?(?:ever\s+)?forget\b", "remember"),
    (r"\b(?:there\s+is\s+)?no\s+such\s+thing\s+as\s+(?:enough|too\s+(?:many|much))\b", "we want lots of"),
    (r"\b(?:not\s+(?:accept|settle\s+for|want|take)\s+(?:anything\s+)?|nothing\s+)less\s+than\b", "we want"),
    (r"\bwithout\s+([^.,;!?\n]{1,90}?)\s+(?:would|will)\s+(?:be|feel|look|seem)\s+(?:[a-z]+\s+)?(?:pointless|useless|empty|incomplete|boring|dull|lifeless|bare|nothing|sad)\b", r"with \1"),
    (r"\bso\s+([a-z0-9]+)\s+(?:that\s+)?it\s+hurts\b", r"very \1"), (r"(?<=[a-z)])\s+=\s+(?=[a-z])", " is "),
    (r"\b(?:under|in|on|by|at)\s+no\s+(?:circumstances?|means|account|way|point|condition|case|time)\b", "not"),
    (r"\benough\s+(?=(?:[a-z]+\s+){1,3}already\b)", "no "), (r"\bso\s+(?:(?:19|20)\d\ds?|last\s+(?:year|season|decade|century))\b", "outdated"),
    (r"\b(?:the\s+)?last\s+thing\s+(?:[a-z]+\s+){1,3}?(?:wants?|needs?)\s+(?:is|are)\b", "no"),  # "the last thing we want is animation"
    (r"\b(?:things?|one)\s+(?:that\s+)?(?:i|we|they|he|she)(?:\s+have|\s+had|['\u2019]ve)?\s+(?:ruled\s+out|banned|vetoed|rejected|hated?|dislike|(?:do|can)\s+not\s+(?:want|need|like|stand))"
     r"\s+(?:is|are|was|were)\b", "no"),
    # said of the thing before: "neon, and that's exactly what I don't want", "a carousel, which I refuse to do", "minimalism? Ignore him"
    (r"\b(?:that|this|it|which)(?:['\u2019]s|\s+is|\s+was)\s+(?:(?:exactly|precisely|just)\s+)?what\s+(?:i|we|they)\s+(?:do|does|did)\s+not\s+(?:want|need|like)\b"
     r"|,?\s*\bwhich\s+(?:i|we|they)\s+(?:refuse|decline|do\s+not\s+(?:want|intend|plan)|will\s+not)(?:\s+to)?(?:\s+(?:do|have|use))?(?=\s*(?:[.,;!?\n]|$))"
     r"|\b(?:ignor|overrul)(?:e|ing)\s+(?:him|her|them|that|this|it|those)\b|\btalked\s+(?:him|her|them|us)\s+out\s+of\s+(?:it|that)\b", ", get rid of it"),
    (r"\b(?:makes?|made|making)\s+(?:me|us|them|people|everyone|(?:our|my|the|some)\s+[a-z]+|users|visitors|members|customers|patients|clients|readers)\s+(?:feel\s+|all\s+)?"
     r"(?:queasy|dizzy|cringe|sick|ill|nauseous|sea-?sick|panic|angry|anxious|uneasy|uncomfortable|leave|quit|squirm|wince|shudder)\b"
     r"|\b(?:puts?|putting|turns?|turned)\s+(?:me|us|them|people|users|visitors|members|customers|patients|clients|readers)\s+off\b", "is not wanted"),
    # praise that sounds like a refusal: "nothing beats a good carousel", "we'd be lost without it"
    (r"\b(?:nothing|not\s+much)\s+beats\b|\bthere\s+is\s+nothing\s+like\b|\bnothing\s+(?:says?|screams?|sells?)\s+[^.,;!?\n]{1,40}?\s+like\b|\bcan\s+not\s+(?:beat|go\s+wrong\s+with)\b|\bno\s+substitute\s+for\b", "we want"), (r"\b(?:lost|incomplete|naked|worse\s+off|poorer)\s+without\b", "with"),
    (r"\bwith\s+or\s+without\b", " "), (r"\b([a-z0-9]+)-less\b", r"no \1"),
    # "go easy on the animations", "light on 3d": less of it
    (r"\b(?:(?:go|going)\s+)?(?:(?:easy|easier|light|lighter)\s+on|sparing\s+with)\s+(?:the\s+|any\s+|our\s+)?"
     r"(?=(?:[a-z]+\s+)?(?:animations?|motion|movement|3d|webgl|effects?|gradients?|parallax|shadows?|blur|glow|transitions?|videos?|particles?|neon|glass)\b)", "no heavy "),
    # "we don't really want", "I don't think we need", "not keen on", "no budget for", "leave out": the plain trigger behind the phrase
    (r"\bnot\s+(?:really|actually|particularly|especially|honestly|personally|even)\s+", "not "),
    (r"\bnot\s+(?:think|believe|feel|reckon|see\s+why)\s+(?:that\s+)?(?:we|i|you|they|it|this|there|users?|people|visitors?|customers?)\s+(?:(?:would|will|should|really|actually|even)\s+)*", "not "),
    (r"\bnot\s+(?:(?:very|too|that|so|overly|at\s+all)\s+)?(?:interested\s+in|keen\s+on|into|sold\s+on|big\s+on|bothered\s+(?:about|with)|care\s+(?:much\s+)?(?:for|about))\s+", "no "),
    (r"\b(?:interested\s+in|(?:keen|sold|big|hooked|set)\s+on|convinced\s+(?:by|of)|fond\s+of)\b", "love"), (r"\bcup\s+of\s+tea\b", "thing"),
    (r"\b(not|never|without)\s+(?:ever\s+)?(?:rely|depend|lean|count)(?:ing)?\s+(?:up)?on\b", r"\1 use"), (r"\bsuch\s+as\b", "like"),
    # what would be done to the page with it: "don't clutter it with x", "a shame to ruin it with x"
    (r"(\b(?:not|never|without)\b[^.,;!?\n]{0,30}?)\b(?:ruin|spoil|clutter|litter|overload|bloat|cheapen|pollut|drown|crowd|mess\s+up|weigh\s+down)(?:e|ing)?\s+(?:it|this|the\s+[a-z]+|everything|people|users)\s+(?:up\s+)?with\b", r"\1 have"),
    (r"\b(?:ruin|spoil|clutter|litter|overload|bloat|cheapen|pollut|drown|crowd|mess\s+up|weigh\s+down)(?:e|ing|ed)?\s+(?:it|this|the\s+[a-z]+|everything|people|users)\s+(?:up\s+)?with\b", "avoid"),
    (r"\b(?:leav(?:e|ing)\s+(?:out|off)|(?:count|throw|kick|toss|chuck)(?:ing)?\s+out|hold(?:ing)?\s+off\s+on|(?:steer|stay|keep)\s+clear\s+of|(?:refrain|abstain)\s+from|exclud(?:e|ing)|omit(?:ting)?|ditch(?:ing)?|nix(?:ing)?"
     r"|(?:phas|weed|clean|edit)(?:e|es|ed|ing)?\s+out|opt(?:ed|ing)?\s+out\s+of|strip(?:ped|ping)?\s+(?:it|this|the\s+[a-z]+)\s+of|kill(?:ed|ing)?\s+off"
     r"|(?:mov(?:e|es|ed|ing)|get(?:ting)?|stay(?:ing)?|step(?:ping)?|go(?:ing)?|walk(?:ing)?|shift(?:ing)?|turn(?:ing)?|steer(?:ing)?)\s+(?:well\s+|far\s+|right\s+)?away\s+from)\b", "avoid"),
    # a change of mind, of tools or of address, not a movement: "we are moving to dark mode", but "the card moves to the left"
    (r"\bmov(?:e|es|ed|ing)\s+(?:house|home|offices?|premises|(?:on|forward|ahead)(?=\s*(?:[.,;:!?)\n]|$)|\s+(?:now|and)\b))", "changing"),
    (r"\btrying\s+too\s+hard\s+to\b", "trying to"), (r"\b(?:without|not)\s+(?:even\s+)?trying(?:\s+too\s+hard|(?!\s+to\b))", " "),  # "elegant without trying too hard"
    (r"\bmov(?:e|es|ed|ing)(?=\s+(?:over\s+)?(?:from|to|towards?)\s+(?!the\s+(?:left|right|top|bottom|side|cent(?:er|re)|middle|edge|front|back)\b))", "switching"),
    (r"\bnothing\s+(?:(?:that\s+)?(?:happens|moves|animates|triggers|fires|plays|runs)\s+)?on\s+(?:page\s+)?(scroll|hover|load|click)\b", r"no \1 animation"),
    (r"\bnon[ -](?:animated|moving|motion)\b|\bunanimated\b", "no animation")))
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
    (r"\bglass?[ -]?morphi(?:sm|c)\b", "glassmorphism"), (r"\bglassy\b", "glass"), (r"\bblurr(?:ed|y)\b", "blur"), (r"\bneobrutalis([tm])\b", r"neo brutalis\1"),
    (r"\b(go|going|(?:keep|make|want) (?:it|everything|the colou?rs?)|stay) flat\b|\bflat colou?rs?\b", r"\1 flat design"), (r"\bdrop[ -]?shadows?\b", "shadow"),
    (r"\bmaterial (?:3|you|guidelines?|components?|guide)\b", "material design"), (r"\bnight(?: ?time)?[ -](mode|theme)\b", r"dark \1"), (r"\bblack (?=background|page|theme)", "dark "), (r"\bneomorphi(sm|c)\b", r"neumorphi\1"), (r"\bskeumorphi(sm|c)\b", r"skeuomorphi\1"),
    (r"\b(minimal|brutal|maximal)istic\b", r"\1ist"), (r"\b(warm|calm|bold|quiet|loud|sleek|dark)er\b", r"\1"), (r"\b(friendl|edg|mood|class|co[sz]|earth)ier\b", r"\1y"),
    (r"\bsimpler\b", "simple"),
    # said about the business, not about its page: "no-frills gym", "no cost consultation", "no win no fee lawyer", "no-code tool"
    (r"\bno[ -](?:frills?|costs?|fees?|obligations?|commitments?|contracts?|deposits?|nonsense|fuss|hassle|code|limits?|kill|shows?|stress|strings attached"
     r"|win,?[ -]no[ -]fee|credit card)\b(?: (?:required|needed|necessary))?", " "),
    (r"\b(no|zero|never|skip|nothing)-([a-z0-9]+(?:-[a-z0-9]+)*)", r"\1 \2; "),  # "zero-waste shop" refuses "waste" at most, never the shop
    # "anything but brutalism", "any style other than brutalism", "something different from brutalism"
    (r"\b(?:any|every)thing (?:but|except)\b|\b(?:any|every|some)(?:thing|one)? (?:[a-z]+ ){0,2}?(?:other than|apart from|besides|different (?:from|than|to))\b", "no"),
    (r"\bnon[ -](?!profit)[a-z]+", ""),  # "non-technical" says nothing technical
    (r"\b((?:no|without(?: an?| any)?) )(?:js|javascript) (?=framework|librar)", r"\1"),  # it refuses the framework, not JavaScript
    (r"\b((?:any|every|no)?things?) (?:that|which) (?:(?:blink|slide|flash|spin|jump|bounce|wiggle)(?:s|es)?)\b", r"\1 that moves"),
    (r"\b(?:that|which) (?:follow|chase|trail)s? (?:the |your |my |our )?(?:mouse|cursor|pointer)(?: around| about)?\b|\b(?:mouse|cursor|pointer) (?:follower|trail|effect)s?\b"
     r"|\bmouse pointers?\b|\b(?:custom|fancy) (?:mouse )?pointers?\b", " cursor effect"),
    (r"\b(?:dark|light)(?: mode| theme)? or (?:dark|light)(?: mode| theme)?\s*\?", "?"),  # the answer says which
    (r"\b(?:floating|drifting) (?:[a-z]+ )?(?:dot|speck|bubble|orb)s?\b", "particles"),
    (r"\bslide ?shows?\b|\b(?:auto[ -]?)?(?:sliding|rotating) (?:banner|image|picture|photo|hero)s?\b", "carousel"),
    (r"\bvideo[ -]?game", "game"), (r"\bgreensock\b", "gsap"), (r"\bpop[ -]ups?\b", "popup"), (r"\bauto[ -]?play(?:s|ing)?\b", "autoplay"),
    (r"\baged? (?:[2-9]|1[0-2]) ?(?:-|to) ?(?:[4-9]|1[0-3])\b", "children"),
    # "no animations except a fade" asks for little motion, not for none
    (r"\bno (?:\w+ )?(?:animations?|motion) (?:except|apart from|other than|besides|beyond|outside)\b", "little motion,"),
    (r"\s*/\s*", " or "), (r"&", " and ")))
_OTHER_SENSE = {word: frozenset(followers.split()) for word, followers in HOMONYMS.items()}
# "glass vases shop", "sound engineer", "video production company": what somebody makes or does, not an effect
_MADE_OR_DONE = frozenset("video audio sound glass".split())
_WHO_DOES_IT = frozenset("engineer producer editor artist maker blower technician designer teacher specialist installer repair healer production company studio agency shop store business firm "
                         "school academy factory workshop supplier manufacturer".split())
# "a neon sign shop", "we sell neon lights", but not "a neon sign at the top"
_NEON_GOODS = frozenset("sign light tube lamp".split())
_SOLD = frozenset("for of sell selling make making repair repairing restore restoring custom handmade vintage old buy rent hire".split())
_PART_OF_A_PAGE = frozenset(p[0] for _, p in VOCABULARY["surfaces"] if len(p) == 1) | EFFECT_WORDS | STOPWORDS | frozenset("banner section overlay panel player effect style heavy first based".split())
_BOUNDARY_RE = re.compile(r"([.!?;]+(?=[\"'\u2019\u201d)\]]*(?:\s|$))|\n+|[,:()\[\]]|\s-+\s|[\u2013\u2014])")
_CLAUSE_WORDS = frozenset("but however though although except".split())

# A heading that refuses what is listed under it: "Avoid:", "What we don't want:", "Must not have", "Please, no:"
_REFUSES = frozenset("avoid no not never nothing none without skip hate hated dislike ban banned forbidden prohibited disallowed unwanted out off remove drop nope anti rejected vetoed veto non excluded exclusion dealbreaker breaker taboo flag peeve".split())
_HEADING_WORDS = _REFUSES | frozenset("on in this site website page homepage project build word deal goal the please do does must should to be we i you they it client customer user boss a of from stay away keep thing stuff element style design what "
                                      "which that list want wanted need needed like have has use see include included allow allowed permitted welcome strictly absolutely "
                                      "definitely also and or go goe gos s limit scope following these say brief thank keyword ruled by committee board team legal management ever red pet our cup tea thing".split())
_ANSWER_LINE_RE = re.compile(r"(\?[ \t]*|^[ \t>]*[\w.]{1,20}:[ \t]+(?:shall|should|can|could|do|does|want|would|may|what about|how about)\b[^\n]*)\n[ \t>]*[\w.]{1,20}:[ \t]+"
                             r"(?=(?:oh |god |hell |lord |good grief,? |please |absolutely |definitely )?(?:no|nah|nope|not|never|yes|yep|yeah|sure)\b)", re.IGNORECASE | re.MULTILINE)  # "want x?", "pm: nah"
_SPEAKER_RE = re.compile(r"^[ \t>]*(?:\[[^\]\n]{1,20}\][ \t]*)?(?P<name>[A-Z][\w.]{0,20}):(?=\s)", re.MULTILINE)
_BULLET_RE = re.compile(r"\s*(?:[-*+\u2022\u2013\u2014]|\d{1,2}[.)])\s+(?=\S)")
_LISTED_RE = re.compile(r"(?P<heading>[^.:;!?\n]{1,80}):(?=\s)(?P<list>[^.;!?\n:]+)(?=[.;!?\n]|$|,[^,.:;!?\n]{1,40}:)")
_ASIDE_RE = re.compile(r"[ \t]*\([^()\n]{1,40}\)[ \t]*(?=:\s)")  # "Exclusions (non-negotiable): x"
_AFTER_A_DASH_RE = re.compile(r"(?:^|(?<=[.!?;]\s))(?P<heading>[^.,:;!?\n]{1,60}?)\s[-\u2013\u2014]\s(?P<list>[^.;!?\n:]+)", re.MULTILINE)  # "Not wanted - x, y"
_OWN_STATEMENT_RE = re.compile(r"\s*(?:but|we|i|no|not|never|without|avoid|instead|prefer)\b", re.IGNORECASE)


def _heading_refuses(heading: str) -> bool:
    words = set(tokenize(heading.rpartition(",")[2], short=True))
    return words <= _HEADING_WORDS and bool(words & _REFUSES)


def _refuse_each(items: str) -> str:
    """"avoid" denies the whole item: the 3D in "maps in 3D" as well."""
    return ", ".join(item if _OWN_STATEMENT_RE.match(item) else "avoid " + item.strip() for item in items.split(",") if item.strip())


def _without_speakers(text: str) -> str:
    """A chat or an interview without the names before each line ("Sam: ...", "[14:02] Client: ...", "Q: ...")."""
    text = _ANSWER_LINE_RE.sub(r"\1\n", text)
    names = Counter(match.group("name") for match in _SPEAKER_RE.finditer(text))
    return _SPEAKER_RE.sub(lambda match: "" if names[match.group("name")] > 1 or len(match.group("name")) == 1 else match.group(), text)


def _headings_to_refusals(text: str) -> str:
    """"Avoid: x, y", or "Avoid" over a bulleted list, as "avoid x, avoid y"."""
    lines, out, refusing = text.split("\n"), [], False  # type: List[str], List[str], bool
    for number, line in enumerate(lines):
        bullet = _BULLET_RE.match(line)
        if bullet:
            out.append(_refuse_each(line[bullet.end():]) if refusing else line)
        elif line.strip():
            listed = next((below for below in lines[number + 1:number + 3] if below.strip()), "")
            refusing = bool(_BULLET_RE.match(listed)) and _heading_refuses(line)
            out.append("" if refusing else line)

    def spread(match: "re.Match[str]") -> str:
        answer = match.string[:match.start()].rstrip()[-1:] == "?"  # "WebGL? No: plain CSS will do"
        return match.group() if answer or not _heading_refuses(match.group("heading")) else ". " + _refuse_each(match.group("list"))

    return _AFTER_A_DASH_RE.sub(spread, _LISTED_RE.sub(spread, "\n".join(out)))


def ruling_text(brief: str) -> str:
    """The brief with contractions and headings spelled out, and idioms that refuse or welcome in plain words."""
    text = _ASIDE_RE.sub("", _without_speakers(brief or ""))
    for pattern, replacement in _REWRITES:
        text = pattern.sub(replacement, text)
    return _headings_to_refusals(text)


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
    return ["." if w in _CLAUSE_WORDS or (w == "instead" and out[i + 1:i + 2] != ["of"]) else w for i, w in enumerate(out) if not _has_another_sense(out, i)]


def _has_another_sense(words: Sequence[str], i: int) -> bool:
    word, after = words[i], words[i + 1:i + 3]
    if not after:
        return False
    if word == "neon" and after[0] in _NEON_GOODS:
        return after[1:] != [] and after[1] in _WHO_DOES_IT or i > 0 and words[i - 1] in _SOLD
    return after[0] in _OTHER_SENSE.get(word, ()) or word in _MADE_OR_DONE and is_a_trade(after)


def is_a_trade(after: Sequence[str]) -> bool:
    """Whether the words after an effect say what somebody does with it: "(sound) engineer", "(video) production company"."""
    return after[:1] != [] and after[0] in _WHO_DOES_IT or after[1:] != [] and after[1] in _WHO_DOES_IT and after[0] not in _PART_OF_A_PAGE and after[0] not in (",", ".")


# ---------------------------------------------------------------------------
# names of companies
# ---------------------------------------------------------------------------

_WRITTEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'\u2019]*")
_CAPITAL_RE = re.compile(r"[A-Z][a-z'\u2019]+$")
# before a name; the second set is what a company or its product is called in general
_INTRODUCES_A_NAME = frozenset("for of by at from called named the is are re".split())
_KIND_OF_COMPANY = frozenset("company firm studio agency shop store band brand startup client customer label school team app product platform tool service group "
                             "restaurant cafe hotel bar gym club magazine".split())
_SAYS_WHAT_IT_IS_RE = re.compile(r"\s*(?:$|[.;!?\n]|,\s*(?:an?|our|the|my)\b)")
_GOES_ON_LIKE_A_NAME_RE = re.compile(r"\s+(?:is|are|has|have|needs?|wants?|wish(?:es)?|sells?|offers?|makes?|helps?|was|does|runs?)\b")
_SAYS_A_NAME_FOLLOWS_RE = re.compile(r"(?:^|[^a-z])(?:name|brand|company|business|client|product|project|app)(?:\s+(?:name|is))?\s*[:=-]\s*$", re.IGNORECASE)
_QUOTED_NAME_RE = re.compile(r"\b(?:called|named|product|brand|company|app|tool|studio|(?:name|tagline|slogan|motto)(?:\s+is)?)\s+"
                             r"[\"'\u2018\u201c]([^\"'\u2019\u201d\n]{1,60})[\"'\u2019\u201d]", re.IGNORECASE)
_NO_NAME = frozenset("the style look design aesthetic theme vibe feel effect trend direction approach".split())  # with nothing but a look next to it
_STARTS_A_SENTENCE = frozenset("we i our my a an it this that make please".split())
_NO_IN_A_NAME = frozenset("no not never without nothing none zero".split())


def _capitalised_runs(brief: str, words: Sequence["re.Match[str]"]) -> Iterator[Sequence["re.Match[str]"]]:
    """Rows of words that begin with a capital: ["Bold", "Partners"] for "Bold & Partners"."""
    i = 0
    while i < len(words):
        if re.split("['\u2019]", words[i].group().lower())[0] in _STARTS_A_SENTENCE:  # "We're Bold Catering"
            i += 1
            continue
        k = i
        while k < len(words) and words[k].group()[0].isupper() and (k == i or not brief[words[k - 1].end():words[k].start()].strip(" &-")):
            k += 1
        if k > i:
            yield words[i:k]
        i = max(k, i + 1)


def _is_a_name(run: Sequence["re.Match[str]"], opening: bool, before: str, behind: str) -> bool:
    introduced = re.search(r"[A-Za-z]+$", before)
    by = introduced.group().lower() if introduced else ""
    if _SAYS_A_NAME_FOLLOWS_RE.search(before[-40:]):  # "company name: Vintage Motors"
        return True
    if len(run) == 1:
        return by in ("called", "named") or by in ("for", "of", "at") and bool(_SAYS_WHAT_IT_IS_RE.match(behind))
    if opening:
        return run[0].group() == "The" and len(run) > 2 or bool(_GOES_ON_LIKE_A_NAME_RE.match(behind))
    return by in _INTRODUCES_A_NAME | _KIND_OF_COMPANY or bool(re.match(r",\s*(?:an?|our|the|my)\b", behind))  # "I run Loud House, a music school"


def _as_read(word: str) -> str:
    """A single word as the stream has it: "Glassy" is "glass"."""
    word = word.lower()
    for pattern, replacement in _SPELLINGS:
        word = pattern.sub(replacement, word)
    return (tokenize(word, short=True)[:1] or [""])[0]


def without_company_names(brief: str, names: Mapping[Phrase, bool]) -> str:
    """The brief without the words of a company name that would steer the choice: the "Bold" of "a site for Bold Accounting LLP".

    ``names``: the style names a brief can use; one that is written in two words ("Art Deco") stays. In a brief that is
    otherwise in lower case, capitalised words are a name

    * two or more in a row after "for", "of", "called", "the firm" and the like, or before "is", "needs" and the like at the
      start of a sentence ("Retro Fitness is a gym chain"). At the start of any other sentence, where a capital says
      little, only a "no" inside the name is dropped ("Never Say Never yoga studio")
    * one alone, after "called", or after "for" when the brief says what it is ("for Neon, a law firm")

    and so is what stands in quotation marks after "called", "product", "tagline" and the like. What the company does
    ("Accounting") still counts.
    """
    words = list(_WRITTEN_RE.finditer(brief))
    if not any(w.group().islower() and len(w.group()) > 2 and w.group() not in STOPWORDS for w in words):
        return brief  # Title Case Throughout, or nothing but a name
    trades = {p[0] for _, p in VOCABULARY["domains"] if len(p) == 1}
    looks = {"dark", "light"} | {n[0] for n in names if len(n) == 1} | {p[0] for _, p in VOCABULARY["moods"] if len(p) == 1} - trades | MOTION_WORDS | EFFECT_WORDS | WEBGL_WORDS
    pairs = {p[:2] for p in [*names, *NAMED_THINGS, *(p for kind in ("moods", "surfaces", "constraints") for _, p in VOCABULARY[kind])] if len(p) > 1}
    drop = {match.span(1) for match in _QUOTED_NAME_RE.finditer(brief)}
    for run in _capitalised_runs(brief, words):
        said = [_as_read(w.group()) for w in run]
        if not all(_CAPITAL_RE.match(w.group()) for w in run[:2]) or pairs & set(zip(said, said[1:])):
            continue
        before, behind = brief[:run[0].start()].rstrip(), brief[run[-1].end():]
        opening = not before or before[-1] in ".!?:\n"
        named = _is_a_name(run, opening, before, behind)
        if named and (len(run) == 1 or set(said) - looks - _NO_NAME):
            drop.update(w.span() for w, t in zip(run, said) if t in looks)
        if len(run) > 1 and (named or opening):
            drop.update(w.span() for w, t, after in zip(run, said, said[1:] + said[-2:-1]) if t in _NO_IN_A_NAME and after not in looks)
    for first, last in sorted(drop, reverse=True):
        brief = brief[:first] + brief[last:]
    return brief
