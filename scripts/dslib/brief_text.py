"""The text of a design brief, made ready for reading: one spelling for each thing, contractions spelled out, lists under a
heading that refuses ("Avoid:") written as refusals, names of companies taken out, and a stream of stemmed words at the end.
"""

from __future__ import annotations

import itertools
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
    (r"!=|\u2260", " is not "), (r"\bnothing\s+but\b", "only"), (r"(?<![\w.,:%-])0(?=\s+[a-z]{3})", "zero"),
    (r"(?<![a-z])can['\u2019]?t(?![a-z])|\bcannot\b", "can not"), (r"(?<![a-z])won['\u2019]?t(?![a-z])", "will not"), (r"(?<=[a-z])n['\u2019]t(?:['\u2019]?s)?(?![a-z])", " not"),
    (r"\b(it|that|this|which|there)['\u2019]s(?![a-z])", r"\1 is"), (r"\b(i|we|you|they|he|she|it)['\u2019]d(?![a-z])", r"\1 would"),
    (r"\bmake\s+(it|them|that|this|these|those)\s+(?:go\s+away|disappear|vanish|stop)\b", r"remove \1"),
    (r"\bis\s+where\s+(?:i|we|they)\s+draw\s+the\s+line\b", "is not wanted"), (r"\bdraw\s+the\s+line\s+at\b|\bhold(?:ing)?\s+back\s+from\b", "avoid"),
    (r"\ba\s+(?:(?:big|hard|firm|definite|clear|strong|resounding|straight|flat)\s+)?no\s+(?:to|on|for)\b", "no"),
    (r"\b(?:dial|turn|tone|scale)\s+([^.,;!?\n]{1,40}?)\s+(?:right\s+|all\s+the\s+way\s+)?down\s+to\s+(?:nothing|zero)\b", r"no \1"),
    (r"\bnobody\s+(?:(?:on|in|at|from)\s+(?:our|the|my)\s+[a-z]+|here|around\s+here)\b", "nobody"),
    (r"\b((?:would|['\u2019]d)\s+)(?:sooner|rather)\s+([^.,;!?\n]{1,60}?)\s+than\b", r"\1\2 rather than"),
    # put off, or no matter: "x is a question for phase two", "we can talk about x some other time", "x? We can come back to that"
    (r"\b(?:is\s+(?:a\s+)?(?:question|topic|matter|something|one)\s+for\s+(?:phase|version|round|next|later|another|the\s+future)|goes?\s+to\s+a\s+vote|(?:some|an)\s*other\s+(?:time|day)|we\s+(?:can|will|could|may)\s+(?:come\s+back|return|get\s+back)\s+to\s+(?:it|that|them|this))\b", "can wait"),
    # wishes in other words: "x wouldn't go amiss", "x would make my day", "I was wondering whether x is possible", "we're up for x"
    (r"\bwould\s+(?:not\s+go\s+amiss|(?:really\s+)?make\s+(?:my|our|her|his|their)\s+(?:day|week|year)|go\s+down\s+(?:a\s+(?:treat|storm)|well)|be\s+(?:the\s+)?(?:cherry|icing)\s+on\s+(?:the\s+)?(?:top|cake)"
     r"|be\s+(?:so\s+|really\s+)?(?:sick|dope|lit|fire|rad|ace|epic|fab))\b", "would be great"),
    (r"\b(?:(?:i|we)(?:['\u2019](?:m|re)|\s+(?:was|were|am|are))?\s+)?(?:just\s+)?wonder(?:ing|ed)?\s+(?:if|whether)\b", "can we have"),
    (r"\b(i|we)(?:['\u2019](?:m|re)|\s+(?:am|are))\s+(?:so\s+|totally\s+|well\s+|really\s+)?up\s+for\b", r"\1 want"),
    (r"\bnothing\s+(?:would|could)\s+(?:please|delight|make)\s+(?:me|us|them|him|her)\s+(?:[a-z]+\s+)?(?:more\s+)?than\b", "we love"),
    (r"\bstays?\s+out\s+of\s+(?:it|this)\b", "stays out"),
    # said as a condition, what would be missing is what is wanted: "without dark mode we're out", "no dark mode, no deal"
    (r"\b(?:without|with\s+no|(?:if|unless)\s+(?:there\s+(?:is|are)|it\s+has|we\s+get)(?:\s+no)?)\s+(?!(?:(?:any|a)\s+)?(?:doubt|question|exception))"
     r"([^.?!\n,;:]{1,40}?)\s*(?:[,;:?]|\bthen\b)?\s*(?:(?:it|that|this)\s+(?:is|will\s+be|would\s+be)\s+(?:a\s+)?(?:(?:total|complete|real)\s+)?(?:deal[- ]?breaker|no[- ]go)|(?:we|i|they)(?:['\u2019]re|\s+are|\s+will\s+be|\s+would\s+be)\s+out|(?:we|i|they)\s+(?:will|would|can)\s+not\s+(?:use|buy|approve|sign(?:\s+off)?|accept|pay|take|consider|go\s+ahead)(?:\s+(?:with\s+)?(?:it|this|that|you|the\s+site))?|(?:we|i|they)(?:['\u2019]ll|\s+will|\s+would)\s+(?:walk(?:\s+away)?|pass|go\s+elsewhere)|(?:it|that|this)\s+(?:will|would|might|could)\s+put\s+off\s+(?:people|customers|clients|visitors|users)|(?:there\s+is\s+)?no\s+(?:deal|sale))(?:\s+for\s+(?:us|me|them))?(?=\s*(?:[.,;!?\n]|$))", r"we need \1"),
    (r"(?:^|(?<=[.!?\n]))\s*no\s+([^.?!\n,;:]{1,40}?)\s*,\s*no\s+(?:deal|sale|go|project|business|launch|sign[- ]?off|contract|order|approval)\b(?=\s*(?:[.,;!?\n]|$))", r" we need \1"),
    (r"\b(?:(?:would|will|could|might)\s+)?put(?:s|ting)?\s+off\s+(?:the\s+)?(?:(?:sort|kind|type)\s+of\s+)?(?:people|customers|clients|visitors|patients|readers|members|users)(?:\s+who\s+[^.,;!?\n]{0,40})?", "is not wanted"),
    (r"\b(?:we|i|they)\s+(?:will|would)\s+not\s+(?:approve|allow)\s+(?:it|that|them|this)\b", ", get rid of it"),
    # "no dark mode is a deal-breaker" wants it, however refused both words sound
    (r"\b(?:no|without|not\s+having|missing|lacking)\s+(?!(?:(?:any|a)\s+)?(?:doubt|question|exception))([^.?!\n,;:]{1,40}?)(?:\s+(?:that|it|which))?(?:['\u2019]s|\s+is|\s+would\s+be|\s+will\s+be)\s+(?:a\s+)?(?:(?:total|complete|real)\s+)?(?:deal[- ]?breaker|no[- ]go)\b", r"we need \1"),
    # a deadline is no condition: "it must be removed before we go live"
    (r"\s+before\s+(?:(?:we|it|the\s+(?:site|page))\s+)?(?:go(?:es)?[- ]live|launch(?:es|ing)?|(?:the\s+|our\s+)?(?:launch|release|deadline|go[- ]live|relaunch|event|inspection|opening)|(?:next\s+)?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|week|month))"
     r"(?=\s*(?:[.,;!?\n]|$))", ""),
    (r"\bnothing\s+(?:should|must|can|may|is\s+to|will|ought\s+to)\s+(?:ever\s+)?(?:flash|blink|flicker|strobe|animate|move|bounce|spin|wiggle|pulse)(?:\s*(?:,|\bor\b|\band\b)\s*(?:flash|blink|flicker|strobe|animate|move|bounce|spin|wiggle|pulse))*"
     r"(?=\s*(?:[.,;!?\n]|$|on\b|at\b|anywhere\b))", "no flashing, no animation"),
    # something that does not work is to be repaired, not left out: "the popup is not opening", "the video won't play on iPhones"
    (r"\b(?:(?:is|are|has|have)\s+(?:not|stopped)\s+(?:been\s+)?(?:opening|working|loading|playing|showing|scrolling|rotating|sliding|appearing|displaying|closing|running)"
     r"|(?:will\s+not|won['\u2019]t|would\s+not|wouldn['\u2019]t)\s+(?:open|load|play|close|show|scroll|rotate|display|appear)"
     r"|stopped\s+(?:working|rotating|playing|loading|opening|scrolling|sliding|showing))\b(?=\s*(?:[.,;!?\n]|$|(?:on|since|in|after|when|at|anymore|any\s+more|properly|correctly)\b(?!\s+our)))", "is broken"),  # without an object: not "we are not running x"
    (r"\b(?:looking|searching)\s+for\s+(?:an?|some(?:one|body)?)\s*(?:[a-z-]+\s+){0,2}(?:who|that)\s+can\s+(?:do|build|make|code|create|add)\b", "we want"),
    (r"\b(i|we)\s+(?:really\s+|do\s+)?fancy\b", r"\1 want"),
    (r"\b(i|we)(?:['\u2019](?:m|re)|\s+(?:am|are))\s+(?:very\s+|totally\s+|so\s+)?all\s+for\b", r"\1 want"),
    (r"\b(?:that|it)(?:['\u2019]s|\s+is)\s+a\s+(?:(?:total|complete|real)\s+)?(?:deal[- ]?breaker|no[- ]go)\b|\b(?:is|are)\s+a\s+(?:(?:total|complete|real)\s+)?deal[- ]?breaker\b", "is not wanted"),
    (r"\bcount\s+(?:me|us)\s+out\s+(?:on|of|for|when\s+it\s+comes\s+to)\b|\b(?:a\s+)?veto\s+on\b", "no"),
    (r"\b(?:relies|leans|depends)\s+(?:(?:heavily|too\s+much|a\s+lot)\s+)?on\s+([^.?!\n,;]{1,40}?)\s+and\s+(?:we|i)\s+want\s+that\s+to\s+stop\b", r"remove \1"),
    (r"\bcan\s+stay\s+on\s+(?:other\s+people['\u2019]?s|someone\s+else['\u2019]?s|their|other)\s+(?:web\s*)?sites?(?:,?\s*not\s+(?:on\s+)?(?:mine|ours))?", "is not wanted"),
    # put off, or only wondered about
    (r"\b(?:the\s+)?jury(?:['\u2019]s|\s+is)\s+(?:still\s+)?out\s+on\b", "not sure about"),
    (r"\bwould\s+([^.?!\n]{1,30}?)\s+even\s+make\s+sense\b", r"is \1 still a thing"),
    (r"\bdo\s+(?:people|others|folks)\s+still\s+(?:go\s+in\s+for|use|do|like|bother\s+with)\s+([^.?!\n]{1,30}?)\?", r"is \1 still a thing?"),
    (r"\b(?:can\s*not|cannot|can['\u2019]t|could\s+not|couldn['\u2019]t)\s+decide\b(?=\s*(?:[.,;!?\n]|$))", "can wait"),
    (r"(?<=[.?!])\s+(?:undecided|tbc|tbd)(?=\s*(?:[.!]|$))", " can wait"),
    # "not you dare leave it out", "X: I have no strong feelings", "Mum says none whatsoever"
    (r"\bnot\s+(?:you\s+)?(?:ever\s+)?dare\s+(?:to\s+)?(?:leav(?:e|ing)\s+out|avoid|drop|remove|cut|skip|forget|lose|delete)\b", "keep"),
    (r"([^.:;!?\n]{1,60}?)\s*[:,]\s*(?:i|we)\s+(?:really\s+)?(?:have|got|hold)\s+no\s+(?:strong\s+|real\s+|particular\s+)?(?:feelings?|views?|opinions?|preferences?)\b", r"not sure about \1"),
    (r"\bno\s+(?:strong\s+|real\s+|particular\s+)?(?:feelings?|views?|opinions?|preferences?)\s+(?:either\s+way\s+)?(?:on|about|for|regarding|when\s+it\s+comes\s+to)\b", "not sure about"),
    (r"\bsays?\s+(?=(?:none|never|nothing\s+doing)\b)", ". "),
    # "take down the video", "the popup can come down now", "replace it with a photo", "fix it rather than remove it"
    (r"\btak(?:e|en|ing)\s+(?:down|off)\s+(?=(?:the|that|this|these|those|all|any|every|our|your|my)\b)", "remove "),
    (r"\bleav(?:e|ing)\s+(?=[^.,;!?\n]{1,50}?\s+(?:as\s+(?:it\s+|they\s+)?(?:is|are|was|were)|where\s+(?:it|they)|(?:just\s+)?the\s+way|in(?:\s+(?:place|there))?|on|untouched)\b)", "keep "),
    (r"\b(?:can|could|should|must|may|(?:needs?|ha(?:s|ve))\s+to)\s+(?:now\s+)?come\s+(?:down|off)\b", "must go"),
    (r"\b(?:replac(?:e|ing)|swap(?:ping)?)\s+(it|them|that|this|these|those)\s+(?:with|by|for)\b", r"remove \1. use"),
    (r"\b(?:rather\s+than|instead\s+of)\s+(?:just\s+|simply\s+)?(?:remov(?:e|ing)|delet(?:e|ing)|drop(?:ping)?|los(?:e|ing)|scrap(?:ping)?|cut(?:ting)?|hid(?:e|ing)|ditch(?:ing)?|kill(?:ing)?|taking\s+out)\b", ". keep"),
    (r"\bsign(?:ed|s)?\s+off(?:\s+on)?\b", "agreed"), (r"\bkill\s+it\s+with\b", "no"),
    # "what I don't want is a popup", "animation level: zero", "motion preference = reduced"
    (r"\b(what\s+(?:i|we|they|he|she|the\s+[a-z]+)\s+[^.,;:!?\n]{0,30}?\b(?:not|never)\s+(?:\w+\s+){0,2}?(?:want|need|like|love|enjoy|stand|see))\s+(?:is|are)\b", r"\1"),
    (r"\b(?:animation|motion)s?(?:\s+(?:level|preference|intensity|amount|setting|budget))?\s*[:=]\s*(?:zero|0|nil)\b", "no animation"),
    (r"\b(?:animation|motion)s?\s+(?:level|preference|intensity|amount|setting|budget)\s*(?:[:=]|\bis\b)\s*(?=[a-z])", "motion: "),
    (r"\bmotion:\s*(?:high|lots|full|maximum|max)\b", "lots of motion"),
    (r"\bno[ -]?(?:one|body)\s+(?:does|makes|builds|designs)\s+([^.,;!?\n]{1,60}?)\s+(?:like|better\s+than|as\s+well\s+as)\s+(?:you|us|we|them|they)\b", r"\1"),  # praise
    (r"\b(do|does|did|is|are|was|were|should|would|could|must|need|has|have)nt\b", r"\1 not"), (r"\bno[ -]one\b", "nobody"),
    (r"\bnot\s+go\s+(?:ahead\s+)?and\s+(?=[a-z])|\bnot\s+go\s+(?=(?:add|put|us|mak|build|creat|includ|stick|slapp|throw)ing\b)", "not "),  # "don't go and put confetti on it"
    # "no reason not to have a video", "I can't stress this enough", "nothing I love more than neon", "don't shy away from it", "not ready to give up on it"
    (r"\b(?:no|not\s+(?:see|have|know|think\s+of)\s+(?:a|any|one))\s+(?:(?:good|real|single)\s+)?reason\s+(?:why\s+)?(?:not\s+to|(?:we|you|they|i)\s+(?:should|would|could|can)\s+not)"
     r"(?:\s+(?:use|have|add|include|do|go\s+for))?\b", "we want"),
    (r"\bcan\s+not\s+(?:stress|emphasi[sz]e|say|repeat|overstate)\s+(?:(?:this|that|it)\s+)?enough\b", " "),
    (r"\bnothing\s+(?:that\s+)?(?:i|we|they|people)\s+(?:love|like|enjoy|want)\s+more\s+than\b", "we love"),
    (r"\bnot\s+(?:shy|shrink|back)\s+away\s+from\b", "use"), (r"\bnot\s+(?:(?:want|willing|ready|going|prepared)\s+to\s+)?(?:give\s+up(?:\s+on)?|part\s+with|do\s+away\s+with)\b", "keep"),
    # "it's not finished until you add dark mode", but not "don't show it until they scroll"
    (r"\bnot\s+(?:(?:be|really|quite|properly)\s+)*(?:an?\s+|the\s+)?(?:finished|done|complete|ready|real|proper|modern|happy|launch|launching|live|over)(?:\s+[a-z]+){0,3}?\s+(?:until|unless|till)"
     r"\s+(?:(?:we|you|it|there|they|i)\s+)?(?:(?:can|will)\s+)?(?:add|have|has|get|gets|include|includes|is|are|see|use|uses)\b", "with"),
    # "the days of x are over", "no. more. x.", "you can keep your x", "keep the x to yourself"
    (r"\bgone\s+are\s+the\s+days\s+of\b|\byou\s+can\s+keep\s+your\b", "no"), (r"\bno\s*\.\s*more\s*\.?\s+", "no more "), (r"\bkeep\s+(?:the|your|that|those|all)\s+([^.,;!?\n]{1,40}?)\s+to\s+yourse(?:lf|lves)\b", r"no \1"),
    (r"(?<=\?)\s*(?:we|i|they|everybody|everyone)(?:['\u2019]ve|\s+ha(?:ve|s))?\s+moved\s+on\b", " no"),
    # no time, room or budget for it, however it is put
    (r"\b(?:not|no|zero)\s+(?:have\s+)?(?:(?:real|big|enough|the|any|much|more)\s+)*(?:need|room|budget|time|place|space|money|capacity|resources?|appetite|interest|desire|reason|use|point|patience|love|taste|energy"
     r"|tolerance)\s+(?:for|in|of|to\s+(?:have|use|add|include|build|do|make))\s+", "no "),
    (r"\b(?:hard|big|firm|huge|strong)\s+no\s+(?:on|to|for)\b|\bno\s+thank(?:s|\s+you)?\s+to\b", "no"), (r"\bno\s+way\s+(?:that\s+)?(we|i|they)\b", r"\1 will not"),
    # a "no" in a welcome: "I don't mind animations", "nothing against gradients", "can't have too many", "nobody will complain about video"
    (r"\bnot\s+(?:mind|object\s+to|worry\s+about|say\s+no\s+to|lack|(?:be\s+)?(?:afraid|scared|shy|hesitant|ashamed)\s+(?:of|about|to|with)|hesitate\s+to|wait\s+to|opposed\s+to|averse\s+to|against|hold\s+back\s+on|care(?=\s+(?:how|what|if|whether|when|who|which)\b))\b"
     r"|\bnever\s+say\s+never\b|\bnothing\s+(?:against|wrong\s+with)\b|\bno\s+(?:problems?|issues?|objections?|complaints?|quarrel)\s+(?:with|to|about|against)\b"
     r"|\b(?:nobody|not\s+anybody|not\s+anyone)\s+(?:(?:will|would|is\s+going\s+to|ever)\s+)*(?:complains?|minds?|objects?)(?:\s+(?:about|to))?\b", " like "),
    (r"\b(?:not|never)\s+(?:skimp|stint|scrimp|hold\s+back|go\s+easy|be\s+(?:shy|stingy|sparing|frugal))\s+(?:on|with|about)\b", "use"),
    (r"\b(?:must|should|may|can|could|shall)\s+(?:not|never)\s+be\s+(?:missing|missed|absent|forgotten|left\s+out|omitted|skipped|overlooked|dropped|removed|excluded|lost|lacking)\b", "is required"),
    (r"\bcan\s+(?:not|never)\s+(?:ever\s+)?(?:have|get)\s+(?:enough|too\s+(?:many|much))\b", "want lots"),
    (r"\bnever\s+(?:enough|too\s+(?:many|much))\b|\bcan\s+(?:not|never)\s+(?:ever\s+)?be\s+(?:enough|too\s+(?:many|much))\b|\bnot\s+(?:have\s+)?enough\b"
     r"|\bno\s+(?:shortage|lack|end)\s+of\b", "lots of"),
    # "leaving out x would be a mistake", "it would be a shame to drop x"
    (r"\b(?:leaving\s+out|not\s+(?:having|using|adding|including|offering)|(?:leav|dropp|skipp|remov|los|cutt|omitt|avoid|miss)ing)\s+([^.,;!?\n]{1,60}?)(?:\s+out)?\s+(?:would|will)\s+be\s+(?:an?\s+)?(?:[a-z]+\s+)?"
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
    (r"\bwithout\s+([^.,;!?\n]{1,60}?),?\s+(?:we|you|they|it|i|people|users|customers|visitors|the\s+[a-z]+)\s+(?:will|would|might|could|may)\s+(?:(?:all|just|also|probably|certainly|definitely|surely)\s+)*"
     r"(?:lose|miss|leave|fail|struggle|suffer|not\s+(?:work|sell|buy|come|convert|stand|compete|win|survive))\b", r"with \1 we will"),
    (r"\bso\s+([a-z0-9]+)\s+(?:that\s+)?it\s+hurts\b", r"very \1"), (r"(?<=[a-z)])\s+=\s+(?=[a-z])", " is "),
    (r"\b(?:under|in|on|by|at)\s+no\s+(?:circumstances?|means|account|way|point|condition|case|time)\b", "not"),
    (r"\benough\s+(?=(?:[a-z]+\s+){1,3}already\b)", "no "), (r"\bso\s+(?:(?:19|20)\d\ds?|last\s+(?:year|season|decade|century))\b", "outdated"),
    (r"\b(?:the\s+)?last\s+thing\s+(?:[a-z]+\s+){1,3}?(?:wants?|needs?)\s+(?:is|are)\b", "no"),  # "the last thing we want is animation"
    (r"\b(?:things?|one)\s+(?:that\s+)?(?:i|we|they|he|she)(?:\s+have|\s+had|['\u2019]ve)?\s+(?:ruled\s+out|banned|vetoed|rejected|hated?|dislike|(?:do|can)\s+not\s+(?:want|need|like|stand))"
     r"\s+(?:is|are|was|were)\b", "no"),
    # said of the thing before: "neon, and that's exactly what I don't want", "a carousel, which I refuse to do", "minimalism? Ignore him"
    (r"\b(?:that|this|it|which)(?:['\u2019]s|\s+is|\s+was)\s+(?:(?:exactly|precisely|just)\s+)?what\s+(?:i|we|they)\s+(?:do|does|did)\s+not\s+(?:want|need|like)\b"
     r"|,?\s*\bwhich\s+(?:i|we|they)\s+(?:refuse|decline|do\s+not\s+(?:want|intend|plan)|will\s+not)(?:\s+to)?(?:\s+(?:do|have|use))?(?=\s*(?:[.,;!?\n]|$))"
     r"|\b(?:ignor|overrul)(?:e|ing)\s+(?:him|her|them|that|this|it|those)\b|\btalk(?:ed|ing)?\s+(?:him|her|them|us)\s+out\s+of\s+(?:it|that)\b", ", get rid of it"),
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
    (r"\bvideo[ -]?game", "game"), (r"\bgreensock\b", "gsap"), (r"\bthreejs\b", "three js"), (r"\bpop[ -]ups?\b", "popup"), (r"\bauto[ -]?play(?:s|ing)?\b", "autoplay"),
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
# ... or that ends in such an order, whatever stands before it: "Brand guidelines say we avoid:", "Forbidden by our compliance people:"
_ENDS_IN_A_REFUSAL_RE = re.compile(
    r"(?<!nothing to )(?<!not )(?<!never )(?<!no need to )\b(?:avoid(?:ing|ed|s)?|(?:never|not)\s+(?:to\s+)?(?:be\s+)?(?:(?:use|want|like|have|need|do|see|add|show|include|put|allow|accept|require|support)(?:ed)?|having|doing|using|wanting|after|permitted|acceptable|happening|keen\s+on|into|(?:going|looking|asking)\s+for|interested\s+in)|leave\s+out|keep\s+out|stay\s+(?:away|clear)(?:\s+(?:from|of))?"
    r"|steer\s+clear\s+of|get\s+rid\s+of|rul(?:e|ed|ing)\s+out|hate[sd]?|dislike[sd]?|detest|loathe|can\s+not\s+stand|forbidden|banned|prohibited|off\s+limits|unwelcome|complain(?:s|ed|ing|ts)?\s+about)"
    r"(?:\s+(?:is|are|at\s+all|anywhere|here|these|those|the\s+following|following|things?|stuff|please|too|also|(?:in|on|for|by|from)\s+(?:(?:the|our|my|this|your|all)\s+)?(?:[a-z]+\s+)?[a-z]+))*\s*$", re.IGNORECASE)
_ANSWER_LINE_RE = re.compile(r"(\?[ \t]*|^[ \t>]*[\w.]{1,20}:[ \t]+(?:shall|should|can|could|do|does|want|would|may|what about|how about)\b[^\n]*)\n[ \t>]*[\w.]{1,20}:[ \t]+"
                             r"(?=(?:oh |god |hell |lord |good grief,? |please |absolutely |definitely )?(?:no|nah|nope|not|never|yes|yep|yeah|sure)\b)", re.IGNORECASE | re.MULTILINE)  # "want x?", "pm: nah"
_SPEAKER_RE = re.compile(r"^[ \t>]*(?:\[[^\]\n]{1,20}\][ \t]*)?(?P<name>[A-Z][\w.]{0,20}):(?=\s)", re.MULTILINE)
_CROSSES = "\u274c\u2716\u2718\u2717\U0001f6ab\u26d4\U0001f44e"
_MARK_RE = re.compile("([%s\u2705\u2714\u2611\U0001f44d])\ufe0f?" % _CROSSES)
_SAYS_NO_RE = re.compile(r"\s*(?:do(?:n['\u2019]?t)?|not?|avoid|never|without)\b", re.IGNORECASE)
_BULLET_RE = re.compile(r"\s*(?:[-*+\u2022\u2013\u2014]|\d{1,2}[.)])\s+(?=\S)")
_LISTED_RE = re.compile(r"(?P<heading>[^.:;!?\n]{1,80}):(?=\s)(?P<list>[^.;!?\n:]+)(?=[.;!?\n]|$|,[^,.:;!?\n]{1,40}:)")
_ASIDE_RE = re.compile(r"[ \t]*\([^()\n]{1,40}\)[ \t]*(?=:\s)")  # "Exclusions (non-negotiable): x"
_AFTER_A_DASH_RE = re.compile(r"(?:^|(?<=[.!?;]\s))(?P<heading>[^.,:;!?\n]{1,60}?)\s[-\u2013\u2014]\s(?P<list>[^.;!?\n:]+)", re.MULTILINE)  # "Not wanted - x, y"
_AND_RE = re.compile(r"^\s*(?:and|or|also|plus)\s+", re.IGNORECASE)
# "Anything you dislike? Carousels", "What should we avoid?" with the answer on the next line
_ASKS_WHAT_NOT_RE = re.compile(r"(?:(?:^|(?<=[.!?\n]))[ \t>]*(?:[A-Za-z0-9]{1,3}[.:)][ \t]+)?)(?:(?:is|are)\s+there\s+)?(?:any|anything|what|which|things?|dislikes|no-?gos|pet\s+(?:hates|peeves))\b[^.,:;!?\n]{0,60}?(?<!mind )"
                               r"(?:\b(?:dislike|hate|avoid|off\s+limits|not\s+(?:want|like|need|see|stand|have|include))\b[^.:;!?\n]{0,40})?\?[ \t]*\n*[ \t>]*(?:[A-Za-z]:[ \t]+)?(?P<list>[^.;!?\n]+)", re.IGNORECASE)
_WHAT_NOT_RE = re.compile(r"\b(?:dislikes?|hates?|peeves|avoid|no-?gos|off\s+limits|not\s+(?:want|like|need|see|stand|have|include))\b", re.IGNORECASE)
_OWN_STATEMENT_RE = re.compile(r"\s*(?:but|we|i|no|not|never|without|avoid|instead|prefer)\b", re.IGNORECASE)


# A heading over what there was or is: "Our old site had:", "Current site:"
_LOOKS_BACK_RE = re.compile(r"\b(?:old|current|existing|previous|former|last|competitors?|rivals?)\b[^.,:;!?\n]*?\b(?:site|website|homepage|page|version|design|look|agency|template|theme|app)s?\b"
                            r"(?:\s+(?:has|have|had|is|was|uses?|used|with|now|today|before|features?|featured|contained|(?:(?:so\s+)?many|lots\s+of|all\s+(?:sorts|kinds)\s+of|some)\s+[a-z]+))*\s*$|^\W*(?:our\s+|the\s+)?(?:competitors?|rivals?)(?:\s+(?:have|has|had|uses?|used|do))?\s*$",
                            re.IGNORECASE)


_PUTS_OFF_RE = re.compile(r"\W*(?:(?:still\s+)?(?:undecided|unsure|not\s+(?:sure|decided)(?:\s+(?:about|on|yet))?|open(?:\s+(?:questions?|points?))?|tb[dc]|to\s+(?:be\s+)?(?:decided?|discuss(?:ed)?))|maybe|perhaps|possibly"
                          r"|(?:for\s+)?later|(?:for\s+)?(?:phase|version|v|round)\s*(?:two|three|[2-9])|parked|parking\s+lot|on\s+hold|some\s*day|(?:for\s+)?the\s+future)\W*$", re.IGNORECASE)


def _heading_refuses(heading: str) -> bool:
    last = heading.rpartition(",")[2]
    words = tokenize(last, short=True)
    if words[-1:] != ["no"] and {"have", "has"} & set(words[:-2]) and words[-2:-1] == ["no"]:
        return False  # "we have no website: portfolio, blog"
    return set(words) <= _HEADING_WORDS and bool(set(words) & _REFUSES) or bool(_ENDS_IN_A_REFUSAL_RE.search(last))


def _said_by(heading: str) -> str:
    """What a heading says of each thing in its list ("": nothing that has to be repeated)."""
    return "avoid " if _heading_refuses(heading) else "the old site had " if _LOOKS_BACK_RE.search(heading) else "not sure about " if _PUTS_OFF_RE.match(heading) else ""


def _say_of_each(items: str, said: str) -> str:
    """"avoid" denies the whole item: the 3D in "maps in 3D" as well."""
    return ", ".join(item if _OWN_STATEMENT_RE.match(item) else said + _AND_RE.sub("", item).strip() for item in items.split(",") if item.strip())


def _without_speakers(text: str) -> str:
    """A chat or an interview without the names before each line ("Sam: ...", "[14:02] Client: ...", "Q: ...")."""
    text = _ANSWER_LINE_RE.sub(r"\1\n", text)
    names = Counter(match.group("name") for match in _SPEAKER_RE.finditer(text))
    return _SPEAKER_RE.sub(lambda match: "" if names[match.group("name")] > 1 or len(match.group("name")) == 1 else match.group(), text)


def _headings_to_statements(text: str) -> str:
    """"Avoid: x, y", or "Avoid" over a bulleted list, as "avoid x, avoid y"."""
    lines, out, said = text.split("\n"), [], ""  # type: List[str], List[str], str
    for number, line in enumerate(lines):
        bullet = _BULLET_RE.match(line)
        if bullet:
            out.append(_say_of_each(line[bullet.end():], said) if said else line)
        elif line.strip():
            listed = next((below for below in lines[number + 1:number + 3] if below.strip()), "")
            above = next((above for above in lines[number - 1::-1] if above.strip()), "") if number else ""
            answers = above.rstrip()[-1:] == "?"  # "5. Popups?", "No.", "6. Animations?"
            said = _said_by(line.strip().rstrip(":")) if _BULLET_RE.match(listed) and not answers else ""
            out.append("" if said else line)

    def spread(match: "re.Match[str]") -> str:
        answer = match.string[:match.start()].rstrip()[-1:] == "?"  # "WebGL? No: plain CSS will do"
        meant = "" if answer else _said_by(match.group("heading"))
        return ". " + _say_of_each(match.group("list"), meant) if meant else match.group()

    def answer(match: "re.Match[str]") -> str:
        asked, listed = match.group()[:match.start("list") - match.start()], match.group("list")
        return "%s %s" % (asked, _say_of_each(listed, "avoid ")) if _WHAT_NOT_RE.search(asked) else match.group()

    return _ASKS_WHAT_NOT_RE.sub(answer, _AFTER_A_DASH_RE.sub(spread, _LISTED_RE.sub(spread, "\n".join(out))))


def _read_marks(line: str) -> str:
    """Crosses and ticks as words. They stand before what they judge ("\u274c popups \u2705 video"), or behind it when the line ends in one."""
    pieces = _MARK_RE.split(line)  # text, mark, text, mark, text
    if len(pieces) == 1:
        return line
    behind = re.search(r"\w", pieces[0]) and not re.search(r"\w", pieces[-1])
    judged = zip(pieces[0::2], pieces[1::2]) if behind else zip(pieces[2::2], pieces[1::2])
    said = ["no " + text.strip(" :-") if mark in _CROSSES and re.search(r"\w", text) and not _SAYS_NO_RE.match(text) else text for text, mark in judged]
    return ". ".join(said if behind else [pieces[0]] * bool(pieces[0].strip()) + said)


def ruling_text(brief: str) -> str:
    """The brief with contractions and headings spelled out, and idioms that refuse or welcome in plain words."""
    text = "\n".join(map(_read_marks, _ASIDE_RE.sub("", _without_speakers(brief or "")).split("\n")))
    for pattern, replacement in _REWRITES:
        text = pattern.sub(replacement, text)
    return _headings_to_statements(text)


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
_GOES_ON_RE = re.compile(r"^((?:\s+[a-z]+){0,3}).*", re.DOTALL)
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


_SPACES_RE = re.compile(r"[^\S\n]+")
_BLANK_LINES_RE = re.compile(r"\n(?: ?\n){2,}")


def without_long_gaps(brief: str) -> str:
    """The brief with a run of spaces made one, and a run of blank lines one blank line: the patterns that read it
    try every way of splitting a gap, so that a long one costs seconds."""
    return _BLANK_LINES_RE.sub("\n\n", _SPACES_RE.sub(" ", brief))


def without_company_names(brief: str, names: Mapping[Phrase, bool]) -> str:
    """The brief without the words of a company name that would steer the choice: the "Bold" of "a site for Bold Accounting LLP".

    ``names``: the style names a brief can use; one that is written in two words ("Art Deco") stays. In a brief that is
    otherwise in lower case, capitalised words are a name

    * two or more in a row after "for", "of", "called", "the firm" and the like, or before "is", "needs" and the like at the
      start of a sentence ("Retro Fitness is a gym chain"). At the start of any other sentence, where a capital says
      little, only a "no" inside a name that says what it is gets dropped ("Never Say Never yoga studio", not "No Lottie.")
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
        what = list(itertools.takewhile(lambda w: w not in STOPWORDS, _GOES_ON_RE.sub(r"\1", behind[:60], count=1).split()))  # "Never Say Never (yoga studio)"
        a_firm = named or opening and bool((trades | _KIND_OF_COMPANY) & {*tokenize(" ".join(what), short=True), *(said[1:] if what or not before and len(run) > 2 else ())})
        if named and (len(run) == 1 or set(said) - looks - _NO_NAME):
            drop.update(w.span() for w, t in zip(run, said) if t in looks)
        if len(run) > 1 and a_firm:
            drop.update(w.span() for w, t, after in zip(run, said, said[1:] + said[-2:-1]) if t in _NO_IN_A_NAME and after not in looks)
    for first, last in sorted(drop, reverse=True):
        brief = brief[:first] + brief[last:]
    return brief
