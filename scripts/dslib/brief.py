"""Read a design brief: what it is about, what it refuses, and how much motion or 3D it wants.

English only, rules only, deterministic; an unsure reading changes nothing. One negation rule serves every concept. It
works on a stream of words in which "," ends a list item and "." ends a clause (a sentence, ";", "but", "however",
"instead"): a cue before a thing ("no", "without", "skip" ...) refuses it and the list that follows, a cue after it ("is
not allowed", ": off") refuses what stands before. Naming a defect to avoid ("no layout shift") refuses nothing.
"""

from __future__ import annotations

import re
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from dslib.textutil import STOPWORDS, fold, is_word, tokenize, unique

Phrase = Tuple[str, ...]

# canonical term -> the words and phrases ("|" separated) that mean it. The terms are the values allowed in the `fit` block
# of a pattern (catalog/schemas/patterns.schema.json); tests keep the two lists in step.
DOMAIN_WORDS = {
    "law": "law|lawyer|legal|attorney|solicitor|barrister|notary|litigation|paralegal",
    "healthcare": "health|healthcare|medical|medicine|clinic|clinical|doctor|physician|hospital|patient|dental|dentist|pharmacy|therapist|therapy|nurse|veterinary|vet|optometrist|optician|physiotherapy|physiotherapist|chiropractor|midwife|orthodontist|psychologist|psychology|psychiatrist|psychotherapist|psychotherapy|counsellor|counselor|counselling|counseling|care home|nursing home|hospice|surgeon|surgery|podiatrist|osteopath|paediatrician|pediatrician|rehabilitation",
    "wellness": "wellness|wellbeing|yoga|meditation|mindfulness|spa|massage|life coach|sauna|pilates|sleep|retreat",
    "finance": "finance|financial|fintech|bank|banking|insurance|insurer|investment|investing|investor|wealth|accounting|accountant|tax|mortgage|loan|payment|wallet|budgeting|trading|trader|stock market|brokerage",
    "crypto": "crypto|cryptocurrency|blockchain|bitcoin|ethereum|web3|defi|nft|dao",
    "government": "government|gov|civic|municipal|city council|council|public service|public sector|ministry|citizen|election",
    "education": "education|educational|school|university|college|learning|course|lesson|classroom|teacher|tutoring|academy|elearning|training|edtech|tutor|nursery school|preschool|kindergarten|daycare|childcare|summer camp|coaching|exam|quiz|flashcard",
    "food": "food|restaurant|cafe|coffee|bakery|bar|pub|bistro|diner|dining|recipe|brewery|winery|catering|chef|tea|roaster|farmer|farmers market|pizza|pizzeria|butcher|greengrocer|grocer|grocery|deli|delicatessen|ice cream|gelato|hot dog|patisserie|chocolatier|fishmonger|sushi|ramen|brunch|cocktail|vineyard|wine bar|wine shop|winemaker",
    "hospitality": "hospitality|hotel|resort|inn|ryokan|hostel|travel|tourism|vacation|holiday|guesthouse|bed and breakfast|motel|lodge|chalet|cruise|sightseeing|tour guide|tour operator|walking tour|city tour|boat trip|itinerary|trip",
    "events": "event|conference|summit|festival|concert|exhibition|expo|meetup|gala|poster|escape room|theme park|amusement park|carnival|trade show|hackathon|birthday|bowling",
    "music": "music|musician|band|album|dj|jazz|record label|record store|record shop|vinyl|nightclub|club|nightlife|concert|festival|synth|audio|choir|orchestra|ensemble|philharmonic|opera|singer|songwriter|karaoke",
    "culture": "art|artist|museum|gallery|culture|cultural|theatre|theater|film|cinema|library|heritage|ballet|dance|dancer|circus|comedy|comedian|sculptor|sculpture",
    "craft": "craft|handmade|handcrafted|ceramic|pottery|artisan|woodworking|maker|stationery|weaving|leatherwork|florist|barber|barbershop|tailor|studio pottery|carpenter|carpentry|joiner|joinery|cabinet maker|furniture maker|boat builder|woodworker|upholsterer|upholstery|goldsmith|silversmith|blacksmith|shoemaker|cobbler|bookbinder|restorer|restoration|tattoo|salon|hairdresser|knitting|sewing|embroidery",
    "fashion": "fashion|apparel|clothing|clothes|streetwear|couture|runway|lookbook|sneaker|boutique|skincare|cosmetics|beauty",
    "luxury": "luxury|jewellery|jewelry|watchmaker|watches|fragrance|perfume|yacht|private jet",
    "wedding": "wedding|bride|bridal|engagement|rsvp",
    "gaming": "game|gaming|gamer|esports|arcade|game jam",
    "developer": "developer|devtool|dev tool|developer tool|api|sdk|cli|infrastructure|observability|devops|terminal|coding|programming|open source|database",
    "software": "saas|software|startup|b2b|platform|crm|chat app|messaging app|messenger|social network|social app|dating|video call|forum",
    "ai": "ai|artificial intelligence|machine learning|ml|llm|chatbot|copilot",
    "ecommerce": "ecommerce|commerce|shop|store|retail|marketplace|product page|cart|checkout|merch|supermarket|webshop|thrift|second hand|auction|classified",
    "portfolio": "portfolio|resume|cv|freelancer|personal site|personal website|freelance|videographer|illustrator|animator",
    "photography": "photography|photographer|photo",
    "agency": "agency|creative studio|design studio",
    "publishing": "editorial|magazine|blog|podcast|news|newspaper|publication|publisher|journalism|journal|newsletter|long form|longform|essay|bookshop|bookstore|novelist|author|writer|copywriter|translator|poet|poetry|comic book|webcomic|zine|radio station|ebook|e book",
    "docs": "documentation|docs|doc site|knowledge base|manual|handbook|wiki|help center|help centre|user guide|api reference",
    "architecture": "architecture|architect|interior|real estate|property|realtor|furniture|construction|building company|home builder|house builder|renovation|estate agent|letting agent|landlord|apartment|housing|structural engineer|civil engineer|surveyor|engineering firm|engineering company",
    "science": "science|scientific|research|laboratory|lab|biotech|weather|astronomy|chemistry|biology|planetarium|observatory",
    "security": "security|cybersecurity|cyber|hacker|infosec",
    "hardware": "hardware|robotics|robot|aerospace|automotive|car|vehicle|ebike|iot|drone|smart home|device|electronics|wearable|smartwatch|headphone|mechanical engineer|electrical engineer",
    "nonprofit": "nonprofit|non profit|charity|ngo|donation|donate|fundraising|fundraiser|animal shelter|animal rescue|volunteer|community|foundation|church|mosque|synagogue|temple|parish|congregation|trade union|labour union|labor union|political party|activist|activism|neighbourhood association|neighborhood association|residents association|food bank|refugee|human rights",
    "nature": "eco|sustainable|sustainability|nature|farm|garden|environmental|botanical|gardener|gardening|landscaping|landscaper|plant nursery|plant shop|houseplant|recycling|climate|conservation|national park|wildlife|zoo|aquarium|campsite|camping|glamping|hiking|beekeeper|beekeeping|pet|dog|cat|animal|horse",
    "productivity": "productivity|admin|internal tool|back office|internal admin|todo|to do list|to do app|task list|task manager|task management|project management|kanban|note taking|notes app|note app|invoicing|invoice|time tracking|timesheet|habit|file manager|inbox|email client|email app|spreadsheet|scheduling|scheduler|calculator|calendar app|password manager|intranet",
    "sports": "sport|gym|fitness|workout|football|soccer|basketball|rugby|hockey|tennis|golf|swimming|boxing|martial art|climbing|skateboard|skateboarding|surf|surfing|marathon|triathlon|athlete|athletic|personal trainer|crossfit",
    "services": "plumber|plumbing|electrician|locksmith|handyman|roofer|roofing|cleaning company|cleaning service|cleaning business|house cleaning|office cleaning|window cleaning|moving company|removal company|courier|delivery service|taxi|airline|airport|flight|ferry|railway|train operator|bus|public transport|mechanic|garage|car dealer|car dealership|car repair|car rental|car wash|motorcycle|motorbike|scooter|bike|bicycle|repair shop|repair service|repair business|pest control|heating|hvac|laundry|dry cleaning|dry cleaner|tradesman|tradesperson|tradespeople|local business|small business|family business|logistics|freight|warehouse|wholesale|wholesaler|supplier|manufacturer|manufacturing|factory|machinery|recruiter|recruitment|recruiting|staffing|job board|consultant|consultancy|consulting|coworking|printing company|print shop|solar|energy company|contractor",
}

MOOD_WORDS = {
    "calm": "calm|serene|serenity|peaceful|relaxed|relaxing|soothing|quiet|gentle|tranquil|zen|mindful|funeral|cemetery|memorial|bereavement|grief|mourning|hospice",
    "trustworthy": "trustworthy|trust|reliable|credible|credibility|professional|serious|conservative|corporate|formal|authoritative|reassuring|dependable|established|sober|honest|authentic|sincere|traditional|academic|scholarly",
    "friendly": "friendly|approachable|welcoming|inviting|down to earth|optimistic|uplifting|hopeful|upbeat",
    "playful": "playful|fun|cheerful|whimsical|quirky|cute|joyful|silly|lighthearted|youthful|witty|humorous|funny|irreverent",
    "warm": "warm|cozy|cosy|homely|earthy|rustic|hygge",
    "elegant": "elegant|sophisticated|refined|classy|graceful|chic|tasteful|timeless|classic|delicate|feminine",
    "luxurious": "luxury|luxurious|premium|opulent|exclusive|high end|upscale|lavish",
    "romantic": "romantic|romance|dreamy|intimate",
    "bold": "bold|loud|striking|vibrant|energetic|expressive|punchy|colourful|colorful|vivid|psychedelic|trippy|eclectic|neon|adventurous|adventure|daring|athletic|sport|gym|fitness|workout|football|soccer|basketball|rugby|boxing|martial art|climbing|skateboard|skateboarding|surf|surfing|marathon|triathlon|athlete|crossfit",
    "edgy": "edgy|rebellious|raw|punk|gritty|underground|provocative|dystopian|gothic|spooky|eerie|sinister",
    "futuristic": "futuristic|futurism|sci fi|scifi|cutting edge|innovative|high tech|next gen|neon",
    "technical": "technical|technological|engineering|precise|nerdy",
    "retro": "retro|vintage|nostalgic|nostalgia|old school|70s|80s|90s|mid century",
    "minimal": "minimal|minimalist|minimalism|clean|simple|simplicity|uncluttered|understated|whitespace|sleek|airy|spacious|scandinavian|nordic",
    "artistic": "artistic|creative|experimental|avant garde|unconventional|unusual|distinctive|surreal|psychedelic",
    "handmade": "handmade|handcrafted|hand crafted|artisan|artisanal|crafted|organic|tactile|homemade|natural",
    "immersive": "immersive|cinematic|atmospheric|story driven|moody|mysterious|dramatic",
}

AUDIENCE_WORDS = {
    "children": "kid|child|children|childrens|toddler|preschool|kindergarten",
    "youth": "teen|teenager|youth|young|gen z|student",
    "developers": "developer|programmer|devops|software engineer|frontend engineer|front end engineer|backend engineer|back end engineer|web engineer|platform engineer|data engineer|devops engineer|ml engineer|site reliability|engineering team",
    "older-adults": "senior|elderly|older adult|older people|older user|older patient|retiree|pensioner|retirement|dementia|older person|older visitor|older customer|older client|older guest|older reader|older audience|older resident|older parent|older man|older woman|older men|older women|older generation|mostly older|grandparent|care home|nursing home",
    "enterprise": "enterprise|b2b|corporate",
    "creators": "creator|designer|maker|artist",
}

SURFACE_WORDS = {
    "hero": "hero|headline|header|landing|landing page|homepage|home page",
    "navigation": "navigation|nav|navbar|menu|sidebar|app shell|dock|sticky header|site header|breadcrumb|command palette",
    "form": "form|signup|sign up|login|log in|register|registration|booking|appointment|reservation|checkout|application form|survey|onboarding|contact|rsvp|subscribe|waitlist|wait list|settings|preferences",
    "dashboard": "dashboard|admin|console|analytics|monitoring|metrics|kpi|data table|table|control panel|trading|tracker",
    "chart": "chart|graph|data visualization|visualisation|visualization|analytics|trading|data story|data storytelling|statistics|stats|tracker",
    "pricing": "pricing|price|plan|plans|subscription|tier",
    "product": "product showcase|configurator|viewer|product page|product",
    "gallery": "gallery|portfolio|photo|photography|photographer|lookbook|image|images",
    "cards": "card|cards|grid|bento|tiles",
    "layout": "layout|responsive",
    "typography": "typography|type|headline|lettering|text|reading app|reading experience|long read|e reader",
    "story": "story|storytelling|scrollytelling|scroll|narrative|timeline|annual report",
    "transition": "transition|page transition",
    "background": "background|gradient|shader|aurora",
    "button": "button|cta|call to action",
    "cursor": "cursor|pointer|mouse",
    "logo": "logo|wordmark|brand mark",
    "3d": "3d|webgl|threejs|three js|three fiber|r3f|glb|gltf",
    "theming": "theme|theming|token|design token|dark mode|design system",
    "motion": "animation|animate|animated|motion|transition",
    "docs": "documentation|docs",
    "review": "review|audit|redesign|checklist|workflow|testing|lint|polish|polishing|critique|restyle|restyling|revamp|generic|slop|qa|improve|fix|ai generated|ai looking|before we ship|ready to ship|before launch|pre launch",
}

# Requirements stated as plain words. Motion, 3D and dependency limits have their own readings below.
CONSTRAINT_WORDS = {
    "accessible": "accessible|accessibility|a11y|wcag|screen reader|inclusive|ada compliant|section 508|low vision|visually impaired|colour blind|color blind",
    "low-power": "lightweight|low end|low bandwidth|fast loading|slow network|weak hardware|weak device|old hardware|old device|old phone|old computer|old laptop|low spec|low powered|slow device|budget phone|small bundle",
}

# review words that ask to judge or repair what exists, not for something to build
PROCESS_PHRASES = frozenset(SURFACE_WORDS["review"].split("|")) - {"workflow", "testing", "lint"}

# What a site in this domain usually needs, when the brief names no surface itself.
DOMAIN_SURFACES = {domain: surfaces.split() for domains, surfaces in (
    ("law", "typography layout form"), ("healthcare government", "form layout"), ("wellness", "form typography"), ("finance productivity", "dashboard form"), ("services", "form layout"), ("sports", "form cards"),
    ("crypto", "chart dashboard"), ("education", "cards button"), ("food hospitality", "form gallery"), ("events", "typography layout form"), ("music", "gallery typography"),
    ("culture craft", "gallery typography"), ("fashion luxury", "gallery product"), ("wedding", "typography gallery form"), ("gaming ai", "cards typography"),
    ("developer", "theming layout"), ("software", "cards typography layout"), ("ecommerce", "product cards"), ("portfolio agency", "gallery typography"), ("photography", "gallery"),
    ("publishing", "typography layout"), ("docs", "navigation layout"), ("architecture", "gallery layout"), ("science security nature", "layout"),
    ("hardware", "product gallery layout"), ("nonprofit", "form cards")) for domain in domains.split()}

# Fixed expressions in which one word does not carry its usual meaning ({words: index of that word}): "long form" is not a
# form, "pixel art" is not the arts, a "senior developer" is not an older adult, a "customer review" asks for no review.
_MASKS = {("long", "form"): 1, ("art", "deco"): 0, ("pixel", "art"): 1, ("line", "art"): 1, ("clip", "art"): 1, ("old", "school"): 1, ("board", "game"): 1,
          ("sticky", "header"): 1, ("site", "header"): 1, ("weak", "hardware"): 1, ("old", "hardware"): 1, ("ai", "generated"): 0, ("ai", "looking"): 0,
          ("ai", "slop"): 0, ("table", "of"): 0, ("scroll", "jacking"): 0, ("scroll", "hijacking"): 0, ("car", "park"): 0,
          ("framer", "motion"): 1, ("motion", "blur"): 0, ("minimal", "motion"): 0, ("minimal", "animation"): 0, ("stop", "motion"): 0, ("static", "electricity"): 0,
          ("airport", "terminal"): 1, ("farm", "to", "table"): 0, ("maker", "of"): 0, ("bar", "chart"): 0, ("bar", "graph"): 0, ("law", "clinic"): 1, ("under", "construction"): 1, ("hot", "dog"): 1, ("pet", "project"): 0, ("natural", "language"): 0, ("natural", "history"): 0, ("natural", "gas"): 0,
          ("memorial", "day"): 0, ("solar", "system"): 0, ("developer", "friend"): 0, ("designer", "friend"): 0}
for _index, _second, _firsts in (
        (1, "bar", "progress nav navigation side app tool search status scroll tab menu top bottom"),
        (1, "club", "football soccer tennis golf rugby hockey boxing sport running rowing sailing swimming surf book chess youth fan country"),
        (1, "library", "javascript js positioning component ui animation motion chart icon source"),
        (1, "review", "customer user restaurant movie book hotel star product wine game verified")):
    _MASKS.update({(first, _second): _index for first in _firsts.split()})
_MASKS.update({("review", w): 0 for w in "site app section platform card widget carousel score rating wall".split()})
_MASKS.update({("car", w): 0 for w in "dealer dealership repair rental wash".split()})
_MASKS.update({("senior", w): 0 for w in "developer engineer designer manager consultant analyst partner role position staff".split()})
_MASKS.update({("retirement", w): 0 for w in "plan planning saving fund calculator account party".split()})
# In these trades the word is a thing on the premises (a list of dishes, a piece of furniture), unless the word before it, or
# another word of the brief, makes it a piece of interface: (trades, words before it, words anywhere).
_TRADE_WORDS = {
    "menu": (frozenset(["food", "hospitality"]), frozenset("navigation nav dropdown mobile hamburger side popover context command mega slide drawer".split()), frozenset()),
    "table": (frozenset(["food", "hospitality", "craft", "architecture", "sports", "wedding"]),
              frozenset("data comparison compare pricing price sortable feature specification schedule hour league result score ranking responsive editable html".split()),
              frozenset("sort sorting sortable filter filtering column row pagination spreadsheet csv".split())),
}

# ---------------------------------------------------------------------------
# negation
# ---------------------------------------------------------------------------

WEBGL_WORDS = frozenset("3d webgl webgpu threejs r3f shader glb gltf".split())
MOTION_WORDS = frozenset("motion animation animate animated animating move movement moving".split())
_ANY_MOTION = frozenset("css js javascript web website site ui part kind type sort form".split())  # "no css animations" is still all of them
# "no autoplay animations" or "no animated gifs" refuses one kind; any other word next to the motion is an opinion ("no silly animations")
_MOTION_TRIGGERS = frozenset("scroll scrolling hover load loading loader autoplay autoplaying entrance intro exit splash loop looping infinite click tap typing "
                             "typewriter marquee parallax transition".split())
_MOTION_KINDS = _MOTION_TRIGGERS | frozenset("gif particle video image photo icon illustration character mascot letter number counter background text headline cursor "
                                             "button hero header menu card logo route 3d confetti emoji banner".split())
# Things a brief refuses by name. Only these (and style names) carry a refusal across a comma or an "and".
_EFFECT_WORDS = frozenset("gradient parallax autoplay video audio sound carousel slider popup modal shadow cursor particle glow blur neon confetti glass".split())
_FRAMEWORKS = {tuple(spelling.split()): name for name, spellings in (
    ("vue", "vue|vuej|vue js"), ("nuxt", "nuxt|nuxtj|nuxt js"), ("svelte", "svelte|sveltekit"), ("nextjs", "nextj|next js"), ("react", "react|reactj|react js"),
    ("angular", "angular")) for spelling in spellings.split("|")}
_NAMED_THINGS = tuple(tuple(n.split()) for n in "liquid glass|glass morphism|scroll jacking|scroll hijacking|smooth scroll|neo brutalism|art deco|dark mode|stock photo|three js".split("|"))

_CUES = frozenset("no not never without nothing none nor neither avoid skip hate dislike zero ban disable forbid disallow".split())
_PAIR_CUES = frozenset([("turn", "off"), ("switch", "off"), ("rather", "than"), ("instead", "of"), ("away", "from"), ("rid", "of"),
                        ("tired", "of"), ("sick", "of"), ("bored", "of"), ("bored", "with"), ("enough", "of")])
_NOT_A_REFUSAL = {"not": frozenset("only just necessarily sure least yet".split()), "no": frozenset("matter idea problem worry doubt code".split())}
_NOT_A_REFUSAL_PAIRS = frozenset([("more", "than"), ("less", "than"), ("fewer", "than"), ("have", "to")])
_FILLERS = frozenset("any a an the so very of at use using used want wanting need needing include including add adding have having do doing make making "
                     "show put be being it its to for with more some look looking feel like kind sort fan that anything which going way too much many "
                     "lot please".split())
_LOUD = frozenset("flashy unnecessary excessive distracting heavy aggressive crazy gratuitous intense wild big complex expensive".split())
# After the refused thing, any of these starts something the brief does want again.
_RESUMES = frozenset("on for in at by from with into over under about per via during before after while when where because since so as if then just only "
                     "also use add want need include build make keep prefer give show design ship create love has have get put is are we it they our my "
                     "this these that".split())
_NEW_ITEM = frozenset("a an our my their some lot".split())  # "and a gallery" is not part of the list
_TAIL = frozenset("effect scene graphic content stuff thing element please whatsoever anywhere anymore vibe at all".split())
_DEFECT_NOUNS = frozenset("problem issue error bug shift jank flash flicker delay lag clutter confusion friction regression failure violation "
                          "warning overlap overlapping overflow overflowing sickness seizure epilepsy risk".split())
_DEFECT_VERBS = frozenset("lose losing sacrifice sacrificing compromise compromising break breaking broken hurt hurting affect affecting block blocking "
                          "clear reset crash jump overlap disappear freeze reload cover hide shift slow forget".split())
_AFTER_CUES = tuple(tuple(c.split()) for c in "not allowed|not wanted|not needed|not required|not permitted|not welcome|not necessary|not essential|not important|"
                                              "not appropriate|not an option|not for us|not our thing|not our style|is out|are out|ruled out|turned off|switched off|"
                                              "forbidden|banned|prohibited|disallowed|disabled|unwanted|unnecessary|inappropriate|off|overdone|overused|outdated|"
                                              "dated|overkill|too much|out of the question|off the table|not what we want".split("|"))
_LINKS = frozenset("is are be been being stay remain keep kept should must will would to strictly completely entirely totally also look feel seem really probably just "
                   "simply definitely so very bit a".split())
_LIBRARY_WORDS = frozenset("library dependency package npm plugin".split())
# "no third-party libraries" is about packages; "no-nonsense public library" is about books
_LIBRARY_KINDS = frozenset("third 3rd party external extra additional new other further outside heavy big js javascript css ui component animation motion chart icon npm "
                           "node frontend runtime jquery".split()) | _LIBRARY_WORDS
_MORE_THAN_THERE_ARE = frozenset("new extra additional further other".split())  # "no extra packages": the installed ones may be used
_BARE = frozenset("no none off not never nope absolutely definitely please thank way".split())  # "WebGL: no", "neo-brutalism? absolutely not"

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
    r"|run|respond|fit|align|wrap|collapse|expand|dismiss|disappear|focus|start|stop)s?(?![a-z]))",  # not "do": "do not open a modal" is a wish
    # verbs that name motion, so only of one definite thing: "we will not animate" is a wish, "the logo won't animate" a fault
    r"(?<![a-z])((?:the|my|our|this|it)(?![a-z])[^.?!;,]{0,40}?(?<![a-z])(?:does|did|will|can|could))\s+not"
    r"(?=\s+(?:animate|transition|move|play|scroll(?![\s-]*(?:jack|hijack)))s?(?![a-z]))"))
_MISSING_RE = re.compile(
    r"(?<![a-z])(?:(?P<has_not>(?:does|do|did)\s+)not(?=\s+(?:yet\s+|currently\s+)?have(?!\s+(?:to|the\s+(?:time|budget)|time|budget|room|need)(?![a-z]))(?![a-z]))"
    r"|(?P<has_no>(?:has|have)\s+)no(?!\s+(?:need|reason|room|budget|time|point|intention|use)(?![a-z]))(?![a-z])"
    r"|(?P<there>there(?:'s|\u2019s|\s+is|\s+are)\s+(?:currently\s+|still\s+)?)no(?!\s+(?:need|reason|room|budget|time|point|way)(?![a-z]))(?![a-z]))",
    re.IGNORECASE)
_ASKS_FOR_IT_RE = re.compile(
    r"(?<![a-z])(?<!not\s)(?<!never\s)"
    r"(?:(?:add|include|want|wants|need|needs|asking\s+for|asks?\s+for|give\s+(?:us|me)|put\s+in)\s+(?:(?:us|me)\s+)?(?:one|it|them)(?![a-z])"
    r"|(?:build|create|implement|design|ship|set\s+up)\s+(?:(?:us|me)\s+)?(?:one(?![a-z])|(?:it|them)(?![a-z])(?!\s+(?:with|in|using|without|from|as)(?![a-z]))))",
    re.IGNORECASE)

# spellings rewritten before the words are read
_REWRITES = tuple((re.compile(pattern, re.IGNORECASE), replacement) for pattern, replacement in (
    (r"(?<![a-z])can['\u2019]?t(?![a-z])|\bcannot\b", "can not"), (r"(?<![a-z])won['\u2019]?t(?![a-z])", "will not"), (r"(?<=[a-z])n['\u2019]t(?![a-z])", " not"),
    (r"\b(do|does|did|is|are|was|were|should|would|could|must|need|has|have)nt\b", r"\1 not"),
    # "we don't really want", "I don't think we need", "not keen on", "leave out": the plain cue behind the phrase
    (r"\bnot\s+(?:really|actually|particularly|especially|honestly|personally|even)\s+", "not "),
    (r"\bnot\s+(?:think|believe|feel|reckon|see\s+why)\s+(?:that\s+)?(?:we|i|you|they|it|this|there|users?|people|visitors?|customers?)\s+(?:(?:would|will|should|really|actually|even)\s+)*", "not "),
    (r"\bnot\s+(?:(?:very|too|that|so|overly|at\s+all)\s+)?(?:interested\s+in|keen\s+on|into|sold\s+on|big\s+on|bothered\s+(?:about|with)|care\s+(?:much\s+)?(?:for|about))\s+", "no "),
    (r"\b(?:leave\s+out|leave\s+off|hold\s+off\s+on|steer\s+clear\s+of|refrain\s+from|exclud(?:e|ing)|omit|ditch)\b", "avoid")))
_SPELLINGS = tuple((re.compile(pattern, re.IGNORECASE), replacement) for pattern, replacement in (
    (r"\b(webgl|3d|animation|motion|js|javascript|framework|dependency|react)-free\b", r"no \1"),
    # ages, but not counts or decades: "over-65s", "people over 65", "65+", "in their 70s"; never "over 80 recipes" or "a 70s look"
    (r"\b(?:over|aged?)[ -]?[6-9]\d'?s\b|\b[6-9]\d ?\+(?=\s+(?:users?|patients?|customers?|people|adults?)|\s*(?:$|[,.;)]))"
     r"|\b(?:in|into) their (?:late |early |mid[ -]?)?(?:[6-9]0'?s|sixties|seventies|eighties|nineties)\b"
     r"|\b(?:people|users?|patients?|customers?|adults?|women|men|those|anyone|everyone|visitors?|members?|residents?|clients?|audience)(?: who are| is| are)?"
     r" (?:over|above|aged|older than|past) (?:the age of )?[6-9]\d(?: ?\+| and (?:over|older|up|above)| or (?:over|older|more)| plus)?(?!\d)"
     r"|\b(?:ages?|aged) [6-9]\d(?: ?\+| and (?:over|older|up|above)| or (?:over|older|more)| plus)(?!\d)", " seniors "),
    (r"\bnot[ -]for[ -]profit\b", "nonprofit"),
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
_BOUNDARY_RE = re.compile(r"([.!?;]+(?=\s|$)|\n+|[,:()\[\]]|\s-+\s|[\u2013\u2014])")
_CLAUSE_WORDS = frozenset("but however though although except".split())


FRAMEWORK_WORDS = frozenset(word for spelling in _FRAMEWORKS for word in spelling)


def ruling_text(brief: str) -> str:
    """The brief with contractions spelled out and without the negators that rule nothing out."""
    text = brief or ""
    for pattern, replacement in _REWRITES:
        text = pattern.sub(replacement, text)
    for pattern in _NOTHING_REFUSED:
        text = pattern.sub(r"\1", text)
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
    return ["." if w in _CLAUSE_WORDS or (w == "instead" and out[i + 1:i + 2] != ["of"]) else w for i, w in enumerate(out)]


class _Reader(object):
    """Applies the negation rule to one word stream."""

    def __init__(self, stream: List[str], names: Iterable[Phrase]):
        self.stream = stream
        self.kept = list(stream)  # refused words and their cues are blanked
        self.refused = []  # type: List[Phrase]
        self.softened = set()  # type: Set[str]
        self.names = {tuple(n) for n in names} | set(_NAMED_THINGS)
        compounds = self.names | set(_MASKS) | {p for phrases in _COMPILED.values() for _, p in phrases}
        self.compounds = sorted((c for c in compounds if len(c) > 1), key=lambda c: (-len(c), c))
        self.things = WEBGL_WORDS | MOTION_WORDS | _EFFECT_WORDS | {w for k in _FRAMEWORKS for w in k} | {"js", "javascript"}
        self.things |= {n[0] for n in self.names if len(n) == 1} | _LIBRARY_WORDS
        self.subjects = {p[0] for _, p in _COMPILED["domains"] if len(p) == 1}  # what a site is about
        self.looks = self.names | {p for _, p in _COMPILED["moods"]}

    def at(self, i: int) -> str:
        return self.stream[i] if 0 <= i < len(self.stream) else "."

    def size(self, i: int) -> int:
        """Words of the compound that starts here ("liquid glass"), else 1."""
        word = self.at(i)
        return next((len(p) for p in self.compounds if p[0] == word and tuple(self.stream[i:i + len(p)]) == p), 1)

    def is_thing(self, i: int) -> bool:
        unit = tuple(self.stream[i:i + self.size(i)])
        return unit in self.names or bool(set(unit) & self.things)

    def blank(self, start: int, end: int) -> None:
        self.kept[start:end] = [w if w in (",", ".") else "" for w in self.kept[start:end]]

    def read(self) -> None:
        self.after_cues()
        i = 0
        while i < len(self.stream):
            i = max(self.before_cue(i), i + 1)

    def after_cues(self) -> None:
        """"webgl is not allowed", "motion: off": what stands before the cue is refused."""
        start = 0
        for end, word in enumerate(self.stream + ["."]):
            if word not in (",", "."):
                continue
            segment = set(self.stream[start:end])
            if segment and segment <= _BARE and segment & (_CUES | {"off"}):
                if self.refuse_backwards(start - 2):
                    self.blank(start, end)
            else:
                for i in range(start, end):
                    cue = next((c for c in _AFTER_CUES if tuple(self.stream[i:i + len(c)]) == c), None)
                    rest = self.stream[i + len(cue or ()):end]
                    if cue and (rest[:1] in (["on"], ["in"], ["for"], ["here"]) or all(w in _TAIL for w in rest)):
                        if self.refuse_backwards(i - 1):
                            self.blank(i, i + len(cue))
                        break
            start = end + 1

    def refuse_backwards(self, j: int) -> bool:
        while self.at(j) in _LINKS or (self.at(j) == "," and j > 0):
            j -= 1
        found = False
        while j >= 0:
            pair = tuple(self.stream[max(j - 1, 0):j + 1])
            size = 2 if len(pair) == 2 and pair in self.names else 1 if self.stream[j] in self.things else 0
            if size:
                while self.stream[j] in MOTION_WORDS and j >= size and self.stream[j - size] in _MOTION_TRIGGERS:
                    size += 1  # "scroll animations are not allowed"
                self.refused.append(tuple(self.stream[j + 1 - size:j + 1]))
                self.blank(j + 1 - size, j + 1)
                j, found = j - size, True
            elif found and self.stream[j] in ("and", "or", "nor", ",", "the", "any"):
                j -= 1
            else:
                break
        return found

    def cue_at(self, i: int) -> int:
        """Words of the cue that starts here (0: none)."""
        word, following = self.at(i), self.at(i + 1)
        if not self.kept[i] or self.size(i) > 1:  # "stop motion studio": the word belongs to a fixed expression
            return 0
        if (word, following) in _PAIR_CUES:
            return 2
        if word == "less" and tuple(self.stream[i + 1:i + 1 + self.size(i + 1)]) in self.looks:  # "less corporate", but not "less boring cards"
            return 1
        if word not in _CUES or following in _NOT_A_REFUSAL.get(word, ()) or (following, self.at(i + 2)) in _NOT_A_REFUSAL_PAIRS:
            return 0
        return 0 if self.at(i - 1) in ("a", "an") and not self.is_thing(i + 1) else 1  # "a zero trust dashboard" names a kind of thing

    def before_cue(self, i: int) -> int:
        """"no x, y or z": refuse the list after the cue; returns where reading goes on."""
        size = self.cue_at(i)
        if not size:
            return i + 1
        j = i + size
        while True:
            loud = False
            while self.at(j) in _FILLERS or self.at(j) in _LOUD:
                loud = loud or self.at(j) in _LOUD or self.at(j) in ("too", "much", "many")
                j += 1
            if self.at(j) in (",", ".") or self.at(j) in _CUES:
                return j
            item = self.stream[j:j + 4]
            item = item[:next((k for k, w in enumerate(item) if w in (",", ".")), len(item))]
            if self.at(j) in _DEFECT_VERBS or set(item) & _DEFECT_NOUNS:
                return j + 1  # "no layout shift", "do not lose input": a fault to avoid, not a thing refused
            self.blank(i, j)
            j, phrase = self.take(j)
            if phrase and loud and set(phrase) & (MOTION_WORDS | WEBGL_WORDS):
                self.softened.add("motion" if set(phrase) & MOTION_WORDS else "3d")  # "no flashy animations": less of it
            elif phrase:
                self.refused.append(phrase)
            while self.at(j) in _TAIL:
                self.blank(j, j + 1)
                j += 1
            if self.at(j) not in ("or", "nor") and not (self.at(j) in ("and", ",") and self.list_goes_on(j + 1)):
                return j
            i, j = j, j + 1

    def take(self, j: int) -> Tuple[int, Phrase]:
        """The refused thing that starts at ``j``: up to four words, and after a thing only more things."""
        phrase, seen = [], False  # type: List[str], bool
        while len(phrase) < 4 and self.at(j) not in _RESUMES | _CUES | {"and", "or", ",", "."}:
            here = self.is_thing(j) and (self.at(j) not in self.subjects or set(phrase) <= _LIBRARY_KINDS)
            moving_thing = phrase and phrase[-1] in MOTION_WORDS and self.at(j) in _MOTION_KINDS  # "animated gifs", "moving backgrounds"
            if seen and not here and not moving_thing and self.at(j) not in _TAIL or phrase and not here and self.at(j) in self.subjects and not self.subjects & set(phrase):
                break  # after unknown words comes what the site is about ("zero waste grocery shop", but "no food photography")
            end = j + self.size(j)
            if self.at(j) not in _TAIL:
                phrase.extend(self.stream[j:end])
            self.blank(j, end)
            j, seen = end, seen or here
        return j, tuple(phrase)

    def list_goes_on(self, k: int) -> bool:
        """After "," or "and": another refused thing, or a list that an "or" closes ("no x, y or z")."""
        while self.at(k) in ("any", "the"):
            k += 1
        if self.at(k) in _RESUMES | _NEW_ITEM | _CUES | {".", ","}:
            return False
        if self.is_thing(k):
            return True
        rest = self.stream[k:k + 8]
        return next((w in ("or", "nor") for w in rest if w in ("or", "nor", ".") or w in _RESUMES or w in _CUES), False)


# ---------------------------------------------------------------------------
# motion, frameworks, out of scope
# ---------------------------------------------------------------------------

_LESS = frozenset("less minimal minimum minimise minimize reduce reduced reducing subtle little limited gentle slight modest restrained few".split())
_MORE = frozenset("lot rich heavy bold big full plenty highly".split())
_FOLLOWS_REDUCED = frozenset("respect prefer support honor honour handle".split())
_PRECEDES_REDUCED = frozenset("fallback alternative support option mode variant version preference setting user people friendly safe compliant".split())
_STATIC_AFTER = frozenset("page design layout visual version only".split())
_STATIC_BEFORE = frozenset("completely fully entirely totally purely keep it be".split())
# conditions that motion can harm: no moving effects (the first set), or only subtle ones
_HARMED = ("vestibular", "epilepsy", "epileptic", "seizure", "photosensitive", "migraine", "dizzy", "dizziness", "nausea", "motion sick", "motion sickness")
_SENSITIVE = ("autistic", "autism", "sensory", "adhd", "dementia")


def refused_motion(phrase: Phrase) -> Optional[str]:
    """How much motion a refused phrase leaves: "none" ("no animations"), "low" ("no silly animations"), or None when it
    refuses no motion or one kind of it only ("no scroll animations")."""
    rest = set(phrase) - MOTION_WORDS - _ANY_MOTION
    if not set(phrase) & MOTION_WORDS or rest & (_LIBRARY_WORDS | _MOTION_KINDS):
        return None
    return "low" if rest else "none"


def _motion(words: Sequence[str], refused: Sequence[Phrase], softened: Set[str]) -> Tuple[Optional[str], bool, List[str], bool]:
    """(level none | low | high | None, reduced-motion support asked for, health words that set the level,
    whether the brief both refuses motion and asks for more of it)."""
    text = " %s " % " ".join(words)
    harmed, sensitive = ([w for w in group if " %s " % w in text] for group in (_HARMED, _SENSITIVE))
    limits = {refused_motion(phrase) for phrase in refused}
    low, high, reduced = "motion" in softened or "low" in limits or bool(sensitive), False, False
    none = bool(harmed) or "motionless" in words or "none" in limits
    for i, word in enumerate(words):
        before, after = list(words[max(i - 3, 0):i]), list(words[i + 1:i + 5])
        if word == "static" and (after[:1] and after[0] in _STATIC_AFTER or before[-1:] and before[-1] in _STATIC_BEFORE):
            none = none or after[:1] not in (["site"], ["html"])
        if word not in MOTION_WORDS:
            continue
        near = [w for w in before if w not in (",", ".", "of", "the", "on", "in")][-2:]
        if "reduced" in near and (_FOLLOWS_REDUCED & set(before) or _PRECEDES_REDUCED & set(after[:2])):
            reduced = True
        elif _LESS & set(near) or "minimum" in after or ("tone" in before and "down" in before + after):
            low = True
        elif _MORE & set(near):
            high = True
    return "none" if none else "low" if low else "high" if high else None, reduced, harmed + sensitive, none and high


_VERB_SUBJECTS = frozenset("user customer people visitor shopper they we you it how".split())
_VERB_AFTER = frozenset("to when as on quickly fast well badly positively negatively immediately instantly differently strongly emotionally".split())
_TECH_BEFORE = frozenset("use using with in built write written our plain stack and or plus prefer migrate port via framework".split())
_TECH_AFTER = frozenset("app application project site website component frontend spa codebase code library version router hook based page widget template "
                        "typescript ts js 3d ui and".split())
_MIGRATE = frozenset("migrate migrating switch switching move moving port convert rewrite".split())
_VANILLA = tuple(tuple(v.split()) for v in "vanilla js|vanilla javascript|plain html|plain css|plain javascript|plain js".split("|"))


def _frameworks(reader: _Reader) -> List[str]:
    """UI frameworks asked for, in order; ``["javascript"]`` when the brief asks for none ("vanilla", "no react")."""
    at, kept = reader.at, reader.kept
    named, targets, vanilla = [], [], False  # type: List[str], List[str], bool
    surfaces = {p[0] for _, p in _COMPILED["surfaces"]}
    moving = False  # "migrate", "switch" ... earlier in this clause
    for i, word in enumerate(reader.stream):
        moving = word not in (",", ".") and (moving or word in _MIGRATE)
        target = moving and at(i - 1) == "to"
        for size in (2, 1):
            key = tuple(reader.stream[i:i + size])
            before, after = at(i - 1), at(i + size)
            if key in _VANILLA or (key == ("vanilla",) and before in _TECH_BEFORE and after in (",", ".")):
                vanilla = True
            name = _FRAMEWORKS.get(key)
            if not name:
                continue
            if not kept[i]:
                vanilla = vanilla or name == "react"
                break
            if name == "react":  # also a verb
                wanted = before not in _VERB_SUBJECTS | {"from"} and after not in _VERB_AFTER and (before != "to" or target)
            elif name in ("svelte", "angular") and key != ("sveltekit",):  # also ordinary adjectives
                moods = {p[0] for _, p in _COMPILED["moods"]}
                own_item = before in (",", ".") and after in (",", ".") and not {at(i - 2), at(i + size + 1)} & moods
                wanted = target or before in _TECH_BEFORE or after in _TECH_AFTER or own_item or (name == "svelte" and after in surfaces)
            else:
                wanted = before != "from"
            if wanted:
                named.append(name)
                targets += [name] if target else []
            break
    return unique(targets or named) or (["javascript"] if vanilla or any("framework" in p for p in reader.refused) else [])


# A web catalog cannot serve these.
_OUT_OF_SCOPE = tuple((label, re.compile(pattern)) for label, pattern in (
    ("an email", r"\b(?:e ?mail|newsletter) (?:template|campaign|signature|blast)\b|\bhtml e ?mail\b|\b(?:in|across|by) (?:\w+ )?e ?mail client\b|\b(?:in|for) outlook\b|\bmjml\b"),
    ("print", r"\bfor print\b|\bpdf template\b|\bprint(?:ed)? (?:design|layout|brochure|flyer|poster|card|material|ready)\b|(?<!digital )(?<!online )(?<!virtual )\bbusiness card\b"
              r"|(?<!frequent )\b(?:flyer|leaflet|billboard|letterpress)\b"),
    ("Flutter", r"\bflutter (?:app|mobile|widget|project|screen|ui)\b|\b(?:in|with|using) flutter\b|^flutter\b"),
    ("a native app", r"\bswift ?ui\b|\buikit\b|\bjetpack compose\b|\breact native\b|\bxcode\b|\bnative mobile app\b|\b(?:ios|android) (?:app|screen)\b")))
_WEB_WORDS = frozenset("website web site landing homepage marketing".split())


def _out_of_scope(words: Sequence[str]) -> Optional[str]:
    text = re.sub(r"[ ,.]+", " ", " ".join(words)).strip()
    web = bool(_WEB_WORDS & set(words))  # "a site for our iOS app" is web work, and so is a "flutter-inspired" one
    return next((label for label, pattern in _OUT_OF_SCOPE if pattern.search(text) and not (web and label in ("a native app", "Flutter"))), None)


# ---------------------------------------------------------------------------
# intent
# ---------------------------------------------------------------------------

_KINDS = ("domains", "moods", "audiences", "surfaces", "constraints")
_VOCABULARY = (DOMAIN_WORDS, MOOD_WORDS, AUDIENCE_WORDS, SURFACE_WORDS, CONSTRAINT_WORDS)
# [(canonical, stemmed phrase tokens)] in vocabulary order
_COMPILED = {kind: [(canonical, toks) for canonical, words in table.items() for toks in (tuple(tokenize(p, short=True)) for p in words.split("|")) if toks]
             for kind, table in zip(_KINDS, _VOCABULARY)}


def _occurrences(words: Sequence[str], phrase: Phrase) -> List[int]:
    n = len(phrase)
    return [i for i, word in enumerate(words) if word == phrase[0] and tuple(words[i:i + n]) == phrase]


class Intent(object):
    """What a brief asks for, in canonical terms. Lists keep the order in which the brief mentions them."""

    def __init__(self) -> None:
        self.domains = []  # type: List[str]
        self.main_domains = []  # type: List[str]  # what the thing is: the first mention and its neighbours; the rest are asides
        self.moods = []  # type: List[str]
        self.audiences = []  # type: List[str]
        self.surfaces = []  # type: List[str]
        self.constraints = []  # type: List[str]
        self.negated = []  # type: List[str]
        self.negated_terms = []  # type: List[str]
        self.negated_phrases = []  # type: List[Phrase]  # what was ruled out, a multi-word name kept together
        self.negated_mixes = []  # type: List[List[Set[str]]]  # surfaces ruled out only where they meet ("no scroll animations")
        self.ruled_out = []  # type: List[str]  # the ones worth saying back: known things that no other line states
        self.tokens = []  # type: List[str]
        self.styles = {}  # type: Dict[str, str]  # style id -> the name the brief used; both fields are filled in by recommend, which has the catalog
        self.ordinary = frozenset()  # type: frozenset  # words the catalog knows as style names, used here as everyday words
        self.stream = []  # type: List[str]  # the words with their boundaries, refused ones blanked
        self.words = {}  # type: Dict[str, List[str]]  # canonical term -> the words of the brief that meant it
        self.frameworks = []  # type: List[str]
        self.motion = None  # type: Optional[str]  # none | low | high
        self.reduced_motion = False  # asks for reduced-motion support
        self.health = []  # type: List[str]
        self.conflict = False  # motion both refused and asked for: the refusal stands, and the reader is told
        self.dependencies = None  # type: Optional[str]  # none | existing
        self.asks_webgl = False
        self.out_of_scope = None  # type: Optional[str]

    def matched(self, *kinds: str) -> set:
        """The brief tokens that were understood as one of the given kinds of term."""
        return {t for kind in kinds for term in getattr(self, kind) for phrase in self.words.get(term, ()) for t in phrase.split()}

    @property
    def restrained(self) -> bool:
        """Calm, accessibility-first and similar briefs: intense motion and high GPU load are wrong by default."""
        return bool(set(self.constraints) & {"accessible", "no-motion", "low-motion"} or set(self.domains) & {"healthcare", "government"}
                    or set(self.audiences) & {"older-adults", "children"} or "calm" in self.moods)

    @property
    def process(self) -> bool:
        """The brief asks to review, audit, polish or redesign something."""
        return bool(set(self.words.get("review", ())) & PROCESS_PHRASES)

    def domain_surfaces(self) -> List[str]:
        return unique(s for d in self.main_domains for s in DOMAIN_SURFACES.get(d, ()) if s not in self.surfaces and s not in self.negated_terms)

    def surface_order(self) -> Tuple[List[str], List[str]]:
        """(named surfaces, most specific first, the ones among them that only modify the others).

        A process request leads with ``review``. A surface read from a site-type word ("portfolio", "documentation") comes after a
        feature the brief spells out ("page transitions"), and "animated"/"motion" qualifies a surface rather than being one.
        """
        domain_words = self.matched("domains")
        ordered = sorted((s for s in self.surfaces if s != "motion"),
                         key=lambda s: ({t for p in self.words.get(s, ()) for t in p.split()} or {""}) <= domain_words)
        if self.process:
            ordered.sort(key=lambda s: s != "review")
        if "motion" not in self.surfaces:
            return ordered, []
        return ordered + ["motion"], ["motion"] if ordered else []

    def as_dict(self) -> Dict[str, List[str]]:
        return {key: list(getattr(self, key)) for key in ("domains", "moods", "audiences", "surfaces", "constraints", "negated", "frameworks")}


def _find(intent: Intent, kind: str, words: Sequence[str], whole: Sequence[str]) -> List[str]:
    """Canonical terms of one kind, in order of first mention. Longer phrases are looked up in ``whole`` (the words before
    masking): a mask only stops a word counting on its own ("old school" is still a phrase)."""
    hits = sorted((pos, order, canonical, " ".join(phrase)) for order, (canonical, phrase) in enumerate(_COMPILED[kind])
                  for pos in _occurrences(whole if len(phrase) > 1 else words, phrase))
    for _, _, canonical, word in hits:
        known = intent.words.setdefault(canonical, [])
        if word not in known:
            known.append(word)
    return unique(h[2] for h in hits)


def _refused_terms(phrases: Sequence[Phrase]) -> List[str]:
    """Vocabulary terms that were refused as a whole: "stock photos" is a kind of photo, so it refuses no gallery."""
    out = []  # type: List[str]
    for kind in _KINDS[:4]:
        for phrase in phrases:
            whole = [c for c, p in _COMPILED[kind] if p == phrase]
            if not whole and not (kind == "surfaces" and _refused_mix(phrase)):
                singles = [[c for c, p in _COMPILED[kind] if p == (word,)] for word in phrase]
                whole = [c for found in singles for c in found] if all(singles) else []
            out.extend(whole)
    return unique(out)


def _refused_mix(phrase: Phrase) -> List[Set[str]]:
    """The surfaces a phrase refuses only together: "scroll animations" are what scrolls and moves, not all that does either."""
    if any(p == phrase for _, p in _COMPILED["surfaces"]):
        return []
    parts = [found for found in ({c for c, p in _COMPILED["surfaces"] if p == (word,)} for word in phrase) if found]
    return parts if len(parts) > 1 and not set.intersection(*parts) else []


def _main_domains(intent: Intent, words: Sequence[str]) -> List[str]:
    """The first domain and those whose words touch it ("furniture shop", "law school")."""
    if not intent.domains:
        return []
    spans = sorted((i, i + len(p), domain) for domain in intent.domains for p in (tuple(w.split()) for w in intent.words[domain]) for i in _occurrences(words, p))
    start, end = next(((a, b) for a, b, d in spans if d == intent.domains[0]), (0, 0))
    main = intent.domains[:1]
    for a, b, domain in spans:
        if a <= end and b >= start:
            start, end = min(start, a), max(end, b)
            main.append(domain)
    return unique(main)


def extract_intent(brief: str, names: Sequence[Phrase] = ()) -> Intent:
    """Map the words of a brief to domains, moods, audiences, surfaces and constraints (pure and deterministic).

    ``names`` are style names (tokenized) that a negation covers as a whole.
    """
    stream = word_stream(brief)
    reader = _Reader(stream, names)
    reader.read()
    kept = reader.kept
    intent = Intent()
    intent.stream = kept
    intent.negated_phrases = unique(reader.refused)  # type: ignore[arg-type,assignment]
    intent.negated = unique(word for phrase in reader.refused for word in phrase)
    intent.negated_terms = _refused_terms(reader.refused)
    intent.negated_mixes = [mix for mix in map(_refused_mix, reader.refused) if mix]
    known, stated = reader.names | set(_FRAMEWORKS), WEBGL_WORDS | _LIBRARY_WORDS | {"js", "javascript"}
    intent.ruled_out = [" ".join(p) for p in intent.negated_phrases if not set(p) & stated and not refused_motion(p)
                        and (p in known or set(p) & (_EFFECT_WORDS | MOTION_WORDS) or _refused_terms([p]) or _refused_mix(p))]
    intent.frameworks = _frameworks(reader)

    meaning = list(kept)  # without the words used in another sense
    for phrase, index in _MASKS.items():
        for i in _occurrences(stream, phrase):
            meaning[i + index] = ""
    domains = _find(intent, "domains", meaning, kept)
    premises = []  # type: List[int]
    for word, (trades, widgets, signs) in _TRADE_WORDS.items():
        if trades & set(domains) and not signs & set(stream):
            premises += [i for i, t in enumerate(stream) if t == word and (not i or stream[i - 1] not in widgets)]
    for i in premises:
        meaning[i] = ""
    intent.tokens = [t for i, t in enumerate(kept) if is_word(t) and t not in STOPWORDS and i not in premises]
    surface_words = {p[0] for _, p in _COMPILED["surfaces"]}
    # "photo" or "portfolio" also name a part of a page, so another domain says better what the thing is ("documentation site" does name it)
    the_thing = {stream[i - 1] for i, t in enumerate(stream) if i and t in ("site", "website")}
    intent.domains = sorted(domains, key=lambda d: all(set(w.split()) <= surface_words - the_thing for w in intent.words[d]))
    intent.main_domains = _main_domains(intent, meaning)
    for kind in ("moods", "audiences", "surfaces"):
        setattr(intent, kind, [t for t in _find(intent, kind, meaning, kept) if t not in intent.negated_terms])

    constraints = _find(intent, "constraints", kept, kept)
    intent.motion, intent.reduced_motion, intent.health, intent.conflict = _motion(kept, reader.refused, reader.softened)
    if intent.motion == "none":  # "motion sickness": the word is the harm, not a piece to build
        intent.surfaces = [s for s in intent.surfaces if s != "motion"]
    refused_words = set(intent.negated)
    for applies, constraint in ((intent.motion == "none", "no-motion"), (intent.motion == "low", "low-motion"),
                                (refused_words & WEBGL_WORDS or ("three", "js") in reader.refused, "no-webgl"),
                                ("3d" in reader.softened, "low-power"),  # "no heavy 3d": keep the GPU load down
                                (set(reader.refused) & {("javascript",), ("js",)}, "no-js"),
                                (intent.health or "government" in domains or "older-adults" in intent.audiences, "accessible")):
        if applies:
            constraints.append(constraint)
    intent.constraints = unique(constraints)
    libraries = [p for p in reader.refused if set(p) & _LIBRARY_WORDS]
    if libraries:
        intent.dependencies = "existing" if any(_MORE_THAN_THERE_ARE & set(p) for p in libraries) else "none"
    intent.asks_webgl = "no-webgl" not in intent.constraints and bool(set(kept) & (WEBGL_WORDS - {"3d", "glb", "gltf"}) or _occurrences(kept, ("three", "js")))
    intent.out_of_scope = _out_of_scope(kept)
    return intent
