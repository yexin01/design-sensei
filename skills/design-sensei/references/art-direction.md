# Art direction

Turn a vague brief into written, checkable design decisions before any code exists: inventory the material, set the surface mode,
explore more than one direction, choose, and record why.

## When to load this

Load it at step 2, after inspecting the project and before searching for patterns. A `DESIGN.md`, brand guide or token system
already in the project outranks this file: keep what it decides and fill only the gaps. Never send the user a questionnaire; infer
the brief from the request and the codebase, state it, and let them correct it.

## Material inventory first

Design follows from what you have to show. List every piece of content the page needs and mark it:

| Mark | Meaning | What you may do |
| --- | --- | --- |
| **real** | supplied or in the codebase: copy, data, schedule, prices, screenshots, logo | use it as is; it can lead the composition |
| **pictures** | imagery exists but the facts in it are unverified or the quality is uneven | use as texture or evidence with care; never read claims out of a photo |
| **absent** | nobody has it: testimonials, user counts, customer logos, photography | design around it, ask, or leave a labelled slot |

Never invent facts: metrics, quotes, people, logos, awards, prices or dates. A fabricated "4,000 teams" reads as fact once shipped
and the owner answers for it. Do write the non-factual copy (headings, labels, buttons, how something works as far as you were
told), mark it as a draft, and list it with every slot under `Open`. Demo data in an app mock is fine when visibly demo data.
The inventory also rules directions out: uneven phone snapshots rule out full-bleed photography; a real, detailed schedule
makes a strong hero.

### A brief with no material

"A bookshop in Lisbon, warm, with readings" gives nothing to show, and the category fills the gap. Take the material from the
subject instead. Jot four short lists before any direction:

- **words** its practitioners use (shelfmark, signature, imprint, second printing);
- **places and moments** (the window table on Thursday, the queue before the doors);
- **objects** they handle (index cards, a date stamp, paper bands, the till slip);
- **data** they read (a call number, a timetable, a tide table, a tolerance, a dosage).

Then derive: structure from a data object (a date-stamp card becomes the events list); each colour from a named thing; type from
the printing or signage of that world; imagery as your own simple drawing of an object, never posing as a photo of the real one.
These are design material, not facts about this business: do not claim they own or do any of it.

## Surface mode sets the ambition

| Mode | The person is | Ambition | Density and motion |
| --- | --- | --- | --- |
| **persuade** | deciding whether to act (landing, launch, pricing) | one memorable idea, strong type or imagery | low density; one orchestrated moment |
| **operate** | doing a repeated task (dashboard, admin, editor) | scanning speed, stable positions, familiar controls | high density; motion only to show state change |
| **read** | finding and understanding (docs, article, report) | measure, rhythm, wayfinding | medium; almost no motion |
| **experience** | exploring for its own sake (portfolio, campaign) | the form can be the message | any; motion may lead, with a full static path |

A page can hold two modes (a marketing site with docs). Decide per surface. Bringing persuade habits to an operate screen (hero
banners, animated entrances, giant numbers) is the most common way to make software worse.

## Diverge, then decide

1. Write **2 or 3 directions**, each with a different page structure (table below) and differing in type voice, colour strategy,
   imagery source or density. Changing only the hue is one direction, not three.
2. Three lines each, plus an ASCII wireframe when layout is open:

```text
A  Booking board          B  Glaze sample wall        C  Documentary
[ name        Book ]      [ full-field colour     ]   [ full-bleed hands photo ]
[ SAT 3   10:00  4 ]      [ tile tile tile tile   ]   [ one line of type       ]
[ SAT 10  10:00  0 ]      [ tile = one workshop   ]   [ dates below the fold   ]
[ SAT 17  10:00  9 ]      [ price on the tile     ]   [                        ]
```

3. Choose one against the inventory, the mode and the audience, and write the reason. Note what you rejected. Name the single element
   the idea rests on and calm the rest of the page: several competing ideas read as none.
4. Run the two-guess test in [anti-slop](anti-slop.md), then the **swap test**: put a competitor's name on your headline and
   layout; if nothing feels wrong, it is not specific yet. For a new persuade or experience page, write down one choice a stranger
   could not predict from the category.

Why this is mandatory: the first direction that comes to mind is the average of everything seen for that category. Writing a second
and third forces the choice to be a choice.

### Page structures

Hero, three cards, call to action is one skeleton among many. Pick by what the visitor came to do.

| Structure | The first screen is | Suits |
| --- | --- | --- |
| Schedule | dates, times, places left | events, classes, clinics, opening hours |
| Index | the long scannable list itself, with filters | catalogues, directories, archives |
| Ledger | real numbers in rows, one row marked | pricing, specifications, comparisons |
| Specimen | one object, large and annotated | a single product, a typeface, a material |
| Plan | a map or floor plan that organises the rest | venues, routes, sites |
| Workbench | the input or tool, usable at once | search, calculators, converters |
| Questions | the visitor's own questions as headings | services, support, unfamiliar offers |
| Sequence | the steps of a real process, in order | onboarding, how an order is made |
| Wall | uneven images with captions | portfolios, collections (needs pictures) |
| Letter | one voice in prose, actions in the text | announcements, small practices |
| Split | a statement beside its evidence | the familiar default: choose it on purpose |

## Colour strategy before colours

| Strategy | Shape | Fits |
| --- | --- | --- |
| Restrained | tinted neutrals plus one action accent | operate, read, most product UI |
| Committed | one colour owns whole regions (often 30-60%) | persuade, brand-led sites |
| Full palette | 3 or 4 named roles used consistently, one of them the action accent | categories, data-rich brand pages |
| Drenched | the surface is the colour; text and controls sit on it | campaign, experience, a single hero |

Decide light or dark from one sentence about the use scene: "A ward nurse reads this at 3am beside sleeping patients" forces dark
and low glare. "A buyer compares plans at a desk in daylight" forces nothing; choose by brand. Never pick from the category
("developer tool, so dark"). Values and ramps: [colour](color-systems.md).

## The brief template

Keep it in task notes, one line per row with a reason. Show it in full when the brief is the deliverable; otherwise its design
read and chosen direction go on the `Direction:` line of the closing block.

```text
Design read:   <page kind> for <audience>, mode <persuade|operate|read|experience>
Audience/emotion: who, what they should feel in five seconds, what they must be able to do
Inventory:     real / pictures / absent
Directions:    A, B, C in one line each; chosen: X because ...; rejected: ...
Dials:         design_variance N, motion_intensity N, visual_density N
Style:         primary <style-id>, supporting <style-id or none>
Typography:    families, roles, scale ratio, body size and leading, measure
Colour:        strategy, scheme (and the scene sentence), bg / surface / text / muted / accent / state tokens
Layout:        grid, container, first screen, section layouts, narrow-screen order
Spacing:       base unit, scale, section padding
Surfaces:      radius rule, edge language (border or shadow), image treatment
Motion:        which moments move and why, easing, durations, reduced-motion state
Interaction:   hover, focus, pressed, disabled, forms, touch alternatives
Don'ts:        3 to 6 specific things, from the anti-slop list and this brief
Sources:       catalog pattern id for each borrowed idea, with its reuse class
```

Fill it in order: each row constrains the next. Adjectives such as "clean" or "premium" are not entries; convert them into
something a reviewer can check.

## Worked examples

Each is one answer to one brief. Reuse the method, never the values: copying a palette from here is the failure this file exists
to prevent.

**1. Ceramics studio, weekend workshops, phones mostly.** Inventory: real schedule, price, address; pictures: uneven phone photos;
absent: testimonials, pro photography. Directions: A booking board (timetable is the hero), B glaze sample wall (drenched, each
workshop a tile), C documentary full-bleed. Chosen **A**: the dates are the most useful real material; C needs photos that do not
exist. Committed strategy: a glaze-green field (`oklch(0.42 0.105 150)`, `#135C2C`) sampled from one pot, near-white reading
area and text on green (`#FBFCFA`, 7.86:1), a raspberry action (`#942D66`, 7.22:1 on near-white) so booking stands apart. On the
green field the same action inverts to near-white with green text: raspberry there is 1.09:1, hue without lightness. One
sturdy grotesque with tabular numerals; no script, no paper texture.

**2. On-call incident dashboard.** Operate; variance 3, density 8, motion 2. One direction is mostly fixed by the task, so
diverge on information architecture: list-first, timeline-first or service-map-first. Chosen: list-first, severity as shape plus
colour, cool tinted neutrals, one deep-teal action accent, a UI face whose 0/O and 1/l stay apart in alert ids (the system
stack qualifies; check it), no entrance motion. The unpredictable part is the row, which follows this team's escalation steps.

**3. Touring electronic festival.** Experience and persuade; variance 9. Drenched cobalt (`#1D44B9`, `#FBFCFA` on it 7.91:1) with a
yellow action (`#F5E05D`, 6.09:1 on the field); the lineup set as huge condensed type is the whole composition; no photography.
Rejected: the dark neon club look, because every rave site has it.

**4. Night-shift reading app for nurses.** Read; dark forced by the scene. Deep plum ground (`#1D1120`, not black) with soft
off-white text (`#EFEAF2`, 15.37:1) and a pale blue link colour (`#7EC8F2`, 9.91:1). Large body type, generous leading, no motion, warm
tint avoided because it muddies severity colours.

The four share a process and nothing else: different grounds, type, layout and density.

## How the dials map to decisions

Defaults are 6 / 5 / 5. User wording moves a dial ("calmer" lowers `motion_intensity`); do not ask them to edit config. Full
tables: [the dials recipe](../../../knowledge/implementation-recipes/art-direction-brief-from-dials.md); definitions:
[[taste-skill-three-dials]].

| Decision | Low (1-3) | Mid (4-7) | High (8-10) |
| --- | --- | --- | --- |
| Composition | proven split or stacked | asymmetric spans, offset headings | off-grid, overlaps, large voids |
| Type | one family, ratio 1.2 | display + text, ratio 1.25-1.333 | expressive display, at most 2 families |
| Colour | restrained | restrained or committed | committed, full palette or drenched |
| Density | one idea per screen | 2-3 columns | 4+ per row, dividers instead of cards |

Motion, pinning and 3D per `motion_intensity` have one table: the intensity budgets in [motion design](motion-design.md).
High variance with high density: keep data regions plain. High motion with high density: animate only state changes. `webgl_enabled:
false` removes shader and 3D options before you choose.

## Picking a style

Search by mood and product words, not framework names: `design-sensei search "<mood words>" --category design-style --limit 5`.
Read the top notes (fit, poor fit, typical mistakes), reject any whose poor fit matches, then choose a primary style and no more than one
supporting influence. A style note is vocabulary for a direction you already have, not a substitute for having one. The 40 styles
are indexed in [the style index](../../../knowledge/design-styles/README.md). If the brief names a design system (Material, shadcn,
a company system), that is the style: one system per project.

## Brief to implementation

Write tokens before components. If the project has no token file, offer a `DESIGN.md` ([[design-md-spec]],
[format note](../../../knowledge/design-intelligence/design-md-format.md)); do not create one unasked. Re-read the brief after
tokens, type, layout and surfaces; if a decision stopped fitting, change it deliberately, not just the CSS.

## Checklist before saying done

- [ ] Inventory written; no invented facts; drafts and slots listed
- [ ] Surface mode named; ambition and density match it
- [ ] Two or three directions with different structures, one chosen with a reason; on persuade or experience pages, one unpredictable choice named
- [ ] Colour strategy and scheme decided before hex values; tokens exist and components read them
- [ ] One action accent, one radius rule, one edge language
- [ ] Squint test: blurred screenshot still shows hierarchy and primary action
- [ ] Reduced-motion and no-WebGL states for every effect in the brief

## Common mistakes

- Three "directions" that differ only in accent hue.
- Picking a style from a screenshot or trend and ignoring its poor-fit line.
- Swapping one cliche for another and calling it a decision.
- Writing the brief and never reading it again while coding.
- Persuade-mode flourishes on an operate screen; default dials on a dashboard (variance 3, density 8 usually fits better).
- Inventing testimonials to fill a section the inventory marked absent.

## Related

Patterns: [[taste-skill-three-dials]], [[taste-skill-redesign-audit-protocol]], [[taste-skill-image-to-code-workflow]] (optional,
needs an image generator), [[design-md-spec]], [[astryx-theme-presets]].
References: [anti-slop](anti-slop.md), [critique-loop](critique-loop.md), [redesign](redesign.md), [typography](typography.md),
[colour](color-systems.md), [layout](layout-composition.md), [motion](motion-design.md).
