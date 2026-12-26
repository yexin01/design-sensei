"""The words a design brief is read by (see ``dslib/brief.py``): what each canonical term is called, which effects and
packages a brief names, and where a word means something else. Tables only.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

from dslib.textutil import tokenize

Phrase = Tuple[str, ...]


def phrases(text: str) -> Tuple[Phrase, ...]:
    """The phrases of a "|" separated list, longest first, so that "no go" is found before "no"."""
    return tuple(sorted((tuple(phrase.split()) for phrase in text.split("|")), key=len, reverse=True))


# canonical term -> the words and phrases ("|" separated) that mean it. The terms are the values allowed in the `fit` block
# of a pattern (catalog/schemas/patterns.schema.json); tests keep the two lists in step.
DOMAIN_WORDS = {
    "law": "law|lawyer|legal|attorney|solicitor|barrister|notary|litigation|paralegal",
    "healthcare": "health|healthcare|medical|medicine|clinic|clinical|doctor|physician|hospital|patient|dental|dentist|dentistry|pharmacy|therapist|therapy|nurse|veterinary|vet|optometrist|optician|physiotherapy|physiotherapist|chiropractor|midwife|orthodontist|psychologist|psychology|psychiatrist|psychotherapist|psychotherapy|counsellor|counselor|counselling|counseling|care home|nursing home|hospice|surgeon|surgery|podiatrist|osteopath|paediatrician|pediatrician|rehabilitation",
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
    # the last group sells advice, not a banking app
    "services": "plumber|plumbing|electrician|locksmith|handyman|roofer|roofing|cleaning company|cleaning service|cleaning business|house cleaning|office cleaning|window cleaning|moving company|removal company|courier|delivery service|taxi|airline|airport|flight|ferry|railway|train operator|bus|public transport|mechanic|garage|car dealer|car dealership|car repair|car rental|car wash|motorcycle|motorbike|scooter|bike|bicycle|repair shop|repair service|repair business|pest control|heating|hvac|laundry|dry cleaning|dry cleaner|tradesman|tradesperson|tradespeople|local business|small business|family business|logistics|freight|warehouse|wholesale|wholesaler|supplier|manufacturer|manufacturing|factory|machinery|recruiter|recruitment|recruiting|staffing|job board|consultant|consultancy|consulting|coworking|printing company|print shop|solar|energy company|contractor"
                "|accountant|accounting firm|accounting practice|accounting llp|accounting ltd|bookkeeper|bookkeeping|tax advisor|tax adviser|tax consultant|financial advisor|"
                "financial adviser|financial planner|wealth management|insurance broker|insurance agent|insurance agency|mortgage broker",
}

MOOD_WORDS = {
    "calm": "calm|calmness|unhurried|restful|hushed|serene|serenity|peaceful|relaxed|relaxing|soothing|quiet|gentle|tranquil|zen|mindful|funeral|cemetery|memorial|bereavement|grief|mourning|hospice",
    "trustworthy": "trustworthy|trust|rely on|businesslike|business like|buttoned up|steady|seriousness|professionalism|reliable|credible|credibility|professional|serious|conservative|corporate|formal|authoritative|reassuring|dependable|established|sober|honest|authentic|sincere|traditional|academic|scholarly",
    "friendly": "friendly|friendliness|approachable|welcoming|inviting|down to earth|optimistic|uplifting|hopeful|upbeat",
    "playful": "playful|playfulness|mischief|mischievous|giggle|bouncy|fun|cheerful|whimsical|quirky|cute|joyful|silly|lighthearted|youthful|witty|humorous|funny|irreverent",
    "warm": "warm|warmth|cozy|cosy|homely|earthy|rustic|hygge",
    "elegant": "elegant|elegance|sophisticated|refined|classy|graceful|chic|tasteful|timeless|classic|delicate|feminine",
    "luxurious": "luxury|luxurious|upmarket|look expensive|premium|opulent|exclusive|high end|upscale|lavish",
    "romantic": "romantic|romance|dreamy|intimate",
    "bold": "bold|loud|flashy|aggressive|striking|vibrant|energetic|expressive|punchy|colourful|colorful|vivid|psychedelic|trippy|eclectic|neon|adventurous|adventure|daring|athletic|sport|gym|fitness|workout|football|soccer|basketball|rugby|boxing|martial art|climbing|skateboard|skateboarding|surf|surfing|marathon|triathlon|athlete|crossfit",
    "edgy": "edgy|grungy|grunge|grit|menace|menacing|with attitude|confrontational|rebellious|raw|punk|gritty|underground|provocative|dystopian|gothic|spooky|eerie|sinister",
    "futuristic": "futuristic|futurism|sci fi|scifi|cutting edge|innovative|high tech|next gen|neon",
    "technical": "technical|technological|engineering|precise|nerdy",
    "retro": "retro|vintage|nostalgic|nostalgia|old school|old time|old fashioned|throwback|50s|60s|70s|80s|90s|1950s|1960s|1970s|1980s|1990s|fifties|sixties|seventies|eighties|nineties|mid century",
    "minimal": "minimal|minimalist|minimalism|pared back|pared down|stripped back|stripped down|clean|simple|simplicity|uncluttered|understated|whitespace|sleek|airy|spacious|scandinavian|nordic",
    "artistic": "artistic|weird|creative|experimental|avant garde|unconventional|unusual|distinctive|surreal|psychedelic",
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
    "3d": "3d|webgl|three js|three fiber|r3f|glb|gltf",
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
# Most of them have other uses ("nail polish", "customer reviews", "a packing checklist"), so they count only where they are
# aimed at a page. The verbs: after one of these words, and with a page or its look as their object ...
PROCESS_VERBS = frozenset("review audit polish critique improve fix".split())
ASKS_TO = frozenset("to please and then you us me help just also first should must s want need or".split())
PAGE_WORDS = frozenset("page site website webpage app ui ux design look style layout interface screen view homepage landing hero header footer section component css html frontend code "
                       "accessibility a11y contrast spacing hierarchy typography font colour color palette usability readability performance speed motion animation responsiveness mobile "
                       "copy flow experience conversion mess bug issue problem".split())
# ... the nouns: between one of the first and one of the second
SAID_OF_A_REVIEW = frozenset("a an the our design ui ux site website page accessibility a11y quick full visual code seo performance usability heuristic final thorough critical expert "
                             "launch qa quality release need do run give".split())
GOES_ON_AS_A_REVIEW = frozenset(", . of for before on and with pass round".split())
# what each of the others needs next to it: (words before it, words after it)
PROCESS_SIGNS = {
    ("generic",): (frozenset("look looking feel feeling too so very is are be less seem bit".split()), frozenset("look looking ai".split())),
    ("ai", "generated"): (frozenset("look looking feel too so very less seem bit".split()), frozenset("look looking feel slop design page site website ui landing layout code".split())),
    ("checklist",): (frozenset("launch accessibility a11y qa design ux ui ship shipping quality review site web website performance release visual final".split()), frozenset(["before"])),
}
A_CHECK = frozenset("check review audit test ready final checklist look pass".split())  # with "before launch"; alone that is a date

# What a site in this domain usually needs, when the brief names no surface itself.
DOMAIN_SURFACES = {domain: surfaces.split() for domains, surfaces in (
    ("law", "typography layout form"), ("healthcare government", "form layout"), ("wellness", "form typography"), ("finance productivity", "dashboard form"), ("services", "form layout"), ("sports", "form cards"),
    ("crypto", "chart dashboard"), ("education", "cards button"), ("food hospitality", "form cards gallery"), ("events", "typography layout form"), ("music", "gallery typography"),
    ("culture craft", "gallery typography"), ("fashion luxury", "gallery product typography"), ("wedding", "typography gallery form"), ("gaming ai", "cards typography"),
    ("developer", "theming layout"), ("software", "cards typography layout"), ("ecommerce", "product cards"), ("portfolio agency", "gallery typography"), ("photography", "gallery"),
    ("publishing", "typography layout"), ("docs", "navigation layout"), ("architecture", "gallery layout"), ("science security nature", "layout"),
    ("hardware", "product gallery layout"), ("nonprofit", "form cards")) for domain in domains.split()}
# The same for a brief that says who it is for, but not what it is.
AUDIENCE_SURFACES = {"older-adults": ["form", "typography"], "children": ["button", "cards"]}

# Fixed expressions in which one word does not carry its usual meaning ({words: index of that word}): "long form" is not a
# form, "pixel art" is not the arts, a "senior developer" is not an older adult, a "customer review" asks for no review.
MASKS = {("long", "form"): 1, ("art", "deco"): 0, ("pixel", "art"): 1, ("line", "art"): 1, ("clip", "art"): 1, ("old", "school"): 1, ("board", "game"): 1,
          ("sticky", "header"): 1, ("site", "header"): 1, ("weak", "hardware"): 1, ("old", "hardware"): 1, ("ai", "generated"): 0, ("ai", "looking"): 0,
          ("ai", "slop"): 0, ("table", "of"): 0, ("scroll", "jacking"): 0, ("scroll", "hijacking"): 0, ("car", "park"): 0,
          ("framer", "motion"): 1, ("motion", "blur"): 0, ("minimal", "motion"): 0, ("minimal", "animation"): 0, ("stop", "motion"): 0, ("static", "electricity"): 0,
          ("airport", "terminal"): 1, ("farm", "to", "table"): 0, ("maker", "of"): 0, ("bar", "chart"): 0, ("bar", "graph"): 0, ("law", "clinic"): 1, ("under", "construction"): 1, ("hot", "dog"): 1, ("pet", "project"): 0, ("natural", "language"): 0, ("natural", "history"): 0, ("natural", "gas"): 0,
          ("memorial", "day"): 0, ("solar", "system"): 0, ("developer", "friend"): 0, ("designer", "friend"): 0}
for _index, _second, _firsts in (
        (1, "bar", "progress nav navigation side app tool search status scroll tab menu top bottom"),
        (1, "club", "football soccer tennis golf rugby hockey boxing sport running rowing sailing swimming surf book chess youth fan country wine supper"),
        (1, "library", "javascript js positioning component ui animation motion chart icon source"),
        (1, "review", "customer user restaurant movie book hotel star product wine game verified")):
    MASKS.update({(first, _second): _index for first in _firsts.split()})
MASKS.update({("review", w): 0 for w in "site app section platform card widget carousel score rating wall".split()})
MASKS.update({("legal", w): 0 for w in "team department approve approved approval sign say want need counsel requirement reason notice page".split()})
MASKS.update({("car", w): 0 for w in "dealer dealership repair rental wash".split()})
MASKS.update({("senior", w): 0 for w in "developer engineer designer manager consultant analyst partner role position staff".split()})
MASKS.update({("retirement", w): 0 for w in "plan planning saving fund calculator account party".split()})
# In these trades the word is a thing on the premises (a list of dishes, a piece of furniture), unless the word before it, or
# another word of the brief, makes it a piece of interface: (trades, words before it, words anywhere).
TRADE_WORDS = {
    "menu": (frozenset(["food", "hospitality"]), frozenset("navigation nav dropdown mobile hamburger side popover context command mega slide drawer".split()), frozenset()),
    "table": (frozenset(["food", "hospitality", "craft", "architecture", "sports", "wedding"]),
              frozenset("data comparison compare pricing price sortable feature specification schedule hour league result score ranking responsive editable html".split()),
              frozenset("sort sorting sortable filter filtering column row pagination spreadsheet csv".split())),
}

# A word that says nothing about the look when one of these follows it: a shop for neon signs is not a neon shop.
HOMONYMS = {
    "neon": "artist maker bender", "3d": "print printer printing printed scan scanner scanning", "gradient": "descent boosting dyed yarn",
    "raw": "juice food honey denim milk material data vegan fish meat chocolate cacao bar", "cyber": "monday week", "liquid": "death soap asset nitrogen fertiliser fertilizer diet",
    "dark": "chocolate roast matter web rum comedy humour humor sky pattern", "motion": "picture sensor detector capture", "shadow": "puppet boxing banking",
    "particle": "physics accelerator board", "carousel": "ride horse", "bold": "flavour flavor coffee roast taste", "terminal": "illness cancer care building",
    "glass": "counter jar bottle vase bead window door ceiling eye fibre fiber roof conservatory",
    "popup": "restaurant shop store bar gallery market exhibition museum event dinner cinema kitchen cafe supper bakery",
}
# Words that colour a mood without naming it: refusing one ("not corporate") is a wish for less of it, not for the opposite.
OVERTONES = frozenset("corporate formal serious conservative authoritative established sober traditional academic scholarly classic delicate feminine clean simple sleek "
                      "innovative raw youthful silly cute rustic earthy".split())

# Things a brief names besides the terms above, as stemmed words.
WEBGL_WORDS = frozenset("3d webgl webgpu r3f shader glb gltf".split())
MOTION_WORDS = frozenset("motion animation animate animated animating move movement moving".split())
MOVES = frozenset("sliding fading spinning bouncing flashing blinking flickering wobbling wiggling jumping zooming whizzing shaking flying twirling rotating pulsing swirling".split())  # refused, these mean motion
ANY_MOTION = frozenset("css js javascript web website site ui part kind type sort form element object item around".split())  # "no css animations" is still all of them
# "no autoplay animations" or "no animated gifs" refuses one kind; any other word next to the motion is an opinion ("no silly animations")
MOTION_TRIGGERS = frozenset("scroll scrolling hover load loading loader autoplay entrance intro exit splash loop looping infinite click tap typing "
                            "typewriter marquee parallax transition".split())
MOTION_KINDS = MOTION_TRIGGERS | frozenset("gif particle video image photo icon illustration character mascot letter number counter background text headline cursor "
                                           "button hero header menu card logo route 3d confetti emoji banner".split())
EFFECT_WORDS = frozenset("gradient parallax autoplay video audio sound carousel slider popup modal shadow cursor particle glow blur neon confetti glass".split())
FRAMEWORKS = {phrase: name for name, spellings in (
    ("vue", "vue|vuej|vue js"), ("nuxt", "nuxt|nuxtj|nuxt js"), ("svelte", "svelte|sveltekit"), ("nextjs", "nextj|next js"), ("react", "react|reactj|react js"),
    ("angular", "angular")) for phrase in phrases(spellings)}
FRAMEWORK_WORDS = frozenset(word for spelling in FRAMEWORKS for word in spelling)
FRAMER_MOTION = ("framer", "motion")
NAMED_THINGS = phrases("liquid glass|glass morphism|scroll jacking|scroll hijacking|smooth scroll|neo brutalism|art deco|dark mode|stock photo|three js|framer motion")
LIBRARY_WORDS = frozenset("library dependency package npm plugin".split())
# "no third-party libraries" is about packages; "no-nonsense public library" is about books
LIBRARY_KINDS = frozenset("third 3rd party external extra additional new other further outside heavy big js javascript css ui component animation motion chart icon npm "
                          "node frontend runtime jquery".split()) | LIBRARY_WORDS
MORE_THAN_THERE_ARE = frozenset("new extra additional further other".split())  # "no extra packages": the installed ones may be used

# Words of grammar and opinion that several steps of reading a brief share.
REFUSING_VERBS = frozenset("avoid skip hate dislike loathe despise detest ban disable forbid disallow prohibit outlaw resist".split())
CUES = REFUSING_VERBS | frozenset("no not never nobody without nothing none nor neither zero".split())
OPINIONS = frozenset("boring annoying distracting tacky cheesy ugly awful terrible horrible cliche overrated passe unprofessional hated overdone overused outdated dated overkill unwanted "
                      "unnecessary inappropriate unreadable unusable unacceptable dealbreaker stupid lame hideous messy mess gross pointless useless cheap wrong bad mistake dizzy sick nauseou gimmick "
                      "disaster nightmare".split())
STATES = frozenset("is are was were can could will would should may might must has have had does did do make seem get never always just really still also only become became".split())
POINTING = frozenset("the that this these those".split())
IT = frozenset("it that them they those this these both".split())
LOOKS = frozenset("style look design aesthetic theme vibe feel effect trend direction approach".split())
TAIL = frozenset("effect scene graphic content stuff thing element whatsoever anywhere anymore yet vibe at all either".split())
NEW_ITEM = frozenset("a an our my their some lot".split())  # "and a gallery" is not part of the list
WHILE = frozenset("when if after once while until unless during".split())  # "stop the animation when the tab is hidden" says how it works
RESUMES = frozenset("on for in at by from with into over under about per via during before after while when where because since so as if then just only "
                     "also use add want need include build make keep prefer give show design ship create love has have get put is are we it they our my "
                     "this these that i you your please welcome instead help should must will would can".split())
STATUS_QUO = frozenset("current currently existing old previous previously former formerly last earlier original competitor competition everyone everybody other rival today friend agency trend everything".split())

KINDS = ("domains", "moods", "audiences", "surfaces", "constraints")
# kind -> [(canonical term, the stemmed words of one phrase that means it)], in vocabulary order
VOCABULARY: Dict[str, List[Tuple[str, Phrase]]] = {
    kind: [(term, phrase) for term, words in table.items() for phrase in (tuple(tokenize(p, short=True)) for p in words.split("|")) if phrase]
    for kind, table in zip(KINDS, (DOMAIN_WORDS, MOOD_WORDS, AUDIENCE_WORDS, SURFACE_WORDS, CONSTRAINT_WORDS))}
