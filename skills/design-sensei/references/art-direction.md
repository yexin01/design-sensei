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
| **absent** | nobody has it: testimonials, user counts, customer logos, photography | leave a labelled slot, design around it, or ask |

Never invent metrics, quotes, people, logos or awards. A fabricated "4,000 teams" reads as fact once shipped and it is the owner
who answers for it. Demo data in an app mock is fine when it is visibly demo data. The inventory also rules directions out:
phone snapshots of uneven quality rule out a full-bleed photography direction; a detailed, real schedule makes it a strong hero.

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

1. Write **2 or 3 directions** that differ in at least two of: structure (what the first screen is), type voice, colour strategy,
   imagery source, density. Changing only the hue is one direction, not three.
2. Three lines each, plus an ASCII wireframe when layout is open:

```text
A  Booking board          B  Glaze sample wall        C  Documentary
[ name        Book ]      [ full-field colour     ]   [ full-bleed hands photo ]
[ SAT 3   10:00  4 ]      [ tile tile tile tile   ]   [ one line of type       ]
[ SAT 10  10:00  0 ]      [ tile = one workshop   ]   [ dates below the fold   ]
[ SAT 17  10:00  9 ]      [ price on the tile     ]   [                        ]
```

3. Choose one against the inventory, the mode and the audience, and write the reason. Note what you rejected.
4. **The sameness test.** Give yourself the same category with a different name and place. If you would produce this plan again, it
   came from the category, not the brief. Change the part that is generic and say what changed. Then the **swap test**: put a
   competitor's name on your headline and layout; if nothing feels wrong, it is not specific yet.

Why this is mandatory: the first direction that comes to mind is the average of everything seen for that category. Writing a second
and third forces the choice to be a choice.

## Colour strategy before colours

| Strategy | Shape | Fits |
| --- | --- | --- |
| Restrained | tinted neutrals plus one accent with one job | operate, read, most product UI |
| Committed | one colour owns whole regions (often 30-60%) | persuade, brand-led sites |
| Full palette | 3 or 4 named roles used consistently | categories, data-rich brand pages |
| Drenched | the surface is the colour; text and controls sit on it | campaign, experience, a single hero |

Decide light or dark from one sentence about the use scene: "A ward nurse reads this at 3am beside sleeping patients" forces dark
and low glare. "A buyer compares plans at a desk in daylight" forces nothing; choose by brand. Never pick from the category
("developer tool, so dark"). Values and ramps: [colour](color-systems.md).

## The brief template

Keep it in task notes and show the filled version in your summary. One line per row with a reason.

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
exist. Committed strategy: a glaze-green field (`oklch(0.42 0.105 150)`, `#135C2C`; off-white on it 7.55:1) sampled from one pot,
near-white reading area (`#FBFCFA`), a raspberry action colour (`#942D66`, 7.22:1 on it) so booking never blends into the field. One sturdy
grotesque with tabular numerals; no script, no paper texture.

**2. On-call incident dashboard.** Operate; variance 3, density 8, motion 2. One direction is mostly fixed by the task, so
diverge on information architecture: list-first, timeline-first or service-map-first. Chosen: list-first, severity as shape plus
colour, cool tinted neutrals, a single deep-teal accent for actions, system UI font, no entrance motion at all. Sameness test
passes because the row layout follows this team's escalation steps.

**3. Touring electronic festival.** Experience and persuade; variance 9. Drenched cobalt (`#1D44B9`, off-white 7.58:1) with a
yellow action (`#F5E05D`, 6.09:1 on the field); the lineup set as huge condensed type is the whole composition; no photography.
Rejected: the dark neon club look, because every rave site has it.

**4. Night-shift reading app for nurses.** Read; dark forced by the scene. Deep plum ground (`#1D1120`, not black) with soft
off-white text (15.25:1) and a pale blue link colour (`#7EC8F2`, 9.91:1). Large body type, generous leading, no motion, warm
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
| Motion | hover and focus only | a few reveals, at most one scroll moment | scroll scenes with a purpose each |
| Density | one idea per screen | 2-3 columns | 4+ per row, dividers instead of cards |

High variance with high density: keep data regions plain. High motion with high density: animate only state changes. `webgl_enabled:
false` removes shader and 3D options before you choose.

## Picking a style

Search by mood and product words, not framework names: `design-sensei search "<mood words>" --category design-style --limit 5`.
Read the top notes (fit, poor fit, typical mistakes), reject any whose poor fit matches, then pick one primary and at most one
supporting influence. A style note is vocabulary for a direction you already have, not a substitute for having one. The 40 styles
are indexed in [the style index](../../../knowledge/design-styles/README.md). If the brief names a design system (Material, shadcn,
a company system), that is the style: one system per project.

## Brief to implementation

Write tokens before components. If the project has no token file, offer a `DESIGN.md` ([[design-md-spec]],
[format note](../../../knowledge/design-intelligence/design-md-format.md)); do not create one unasked. Re-read the brief after
tokens, type, layout and surfaces; if a decision stopped fitting, change it deliberately, not just the CSS.

## Generic-AI-tells checklist

The tiered list and the test behind it are in [anti-slop](anti-slop.md). Short form: could someone guess this look from the
category alone, or from "the category, but not the usual cliche"? Then it is not decided yet.

## Checklist before saying done

- [ ] Inventory written; nothing invented
- [ ] Surface mode named; ambition and density match it
- [ ] Two or three directions, one chosen with a reason, sameness and swap tests done
- [ ] Colour strategy and scheme decided before hex values; tokens exist and components read them
- [ ] One accent role, one radius rule, one edge language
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
