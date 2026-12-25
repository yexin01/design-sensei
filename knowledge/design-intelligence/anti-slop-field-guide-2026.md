---
title: "Anti-slop field guide 2026: generic-looking UI tells and fixes"
kind: guide
summary: "Cross-source guide to what currently reads as AI-made or template UI: the classic tells and the second-generation looks that replace them, each with detection, reason, fix and the sources that agree, plus disagreements and a short audit."
source_ids: [impeccable, hallmark, anthropic-frontend-design, taste-skill, taste-skill-classics, refero-skill, open-design, ibelick-skills, unslop, emil-skills]
pattern_ids: [generic-ui-tell-audit, tiered-design-gates, mirror-test-divergence, material-inventory, triage-before-redesign, surface-mode-ambition, colour-strategy-first]
updated: "2026-12-25"
---

# Anti-slop field guide

## How to use this

A tell is **evidence that a choice was made by default**, not proof that it is wrong. Judge in this order:

1. **The brief wins.** A look the user, brand or `DESIGN.md` asked for is not a tell (`impeccable:skill/SKILL.src.md`,
   `anthropic-frontend-design:skills/frontend-design/SKILL.md`).
2. **Ask what the choice says about this product.** If nothing, replace it with something that does.
3. **Do not swap one default for another.** The second table lists what models do when told to avoid the first.
4. **Triage before editing.** Leave a screen with no real problem alone and say so
   ([unslop](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/SKILL.md)).
5. **Tier findings.** Honesty and access failures block; style reflexes need a written reason; polish only gets reported
   (`hallmark:skills/hallmark/references/gates.md`; recipe `knowledge/implementation-recipes/tiered-design-review.md`).

The counter-moves before and after building are in `knowledge/design-intelligence/anti-slop-process-2026.md`.

## Source key

| Key | Source file |
| --- | --- |
| IC | `impeccable:skill/reference/craft-floor.md` |
| IN | `impeccable:skill/reference/new-work.md` |
| IR | `impeccable:crates/foundation/src/registry.rs` (detector rule names) |
| HG | `hallmark:skills/hallmark/references/gates.md` (numbers are gates) |
| AF | `anthropic-frontend-design:skills/frontend-design/SKILL.md` |
| TS | `taste-skill:skills/taste-skill/SKILL.md` |
| TC | `taste-skill-classics:skills/taste-skill-v2-experimental/SKILL.md` |
| RF | `refero-skill:skills/refero-design/references/anti-ai-slop.md` |
| OD | `open-design:craft/anti-ai-slop.md` |
| UB | `ibelick-skills:skills/baseline-ui/SKILL.md` |
| US | [unslop signs](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/references/signs.md) (CC BY 4.0, Damir Sokolovsky) |

## Classic tells: honesty and content (block)

| Tell | Detect | Why it reads generic or wrong | Do instead | Agree |
| --- | --- | --- | --- | --- |
| Invented metrics, testimonials, logo walls | a figure, quote or logo the user never supplied; "10,000+ teams" | it is false, and visitors learn to distrust the page | use supplied facts, a visible placeholder such as `[clinic count]`, or nothing | HG 46a; OD; TS; US |
| Placeholder people and startup clichés | Jane Doe, Acme, "seamless", "elevate", "unleash" | says nothing about the product | name what the product does, with real nouns | HG 19; OD; IR `marketing-buzzword` |
| Fake interface | styled `div` dashboards, drawn browser bars, fake "Sent" success states | pretends to be a product or a working form | a real screenshot, a working component, or an honest labelled sample | HG 47a, 47c, 70; TC; RF |
| Emoji or glyphs as icons | 🚀 in a feature card, `★` as a UI icon | renders differently everywhere and looks pasted in | one icon set in one stroke weight, or type | IC; HG 30a; OD; RF; US |

## Classic tells: colour and surface

| Tell | Detect | Why generic | Do instead | Agree |
| --- | --- | --- | --- | --- |
| Framework indigo, violet and purple-to-blue gradients | `#6366f1`, `from-purple-500 to-blue-500`, untouched utility palette | the framework default, so every product looks alike | derive an accent from the product's world in OKLCH; one job per accent | HG 2a, 74; OD; RF; TS; UB; US |
| Gradient text | `background-clip: text` with a gradient | decoration in place of hierarchy | solid ink; weight or size | IC; IR `gradient-text`; HG 2a/2b; US |
| Glow, blobs and orbs | blurred circles behind the hero, zero-offset coloured shadows | light with no source or meaning | solid or textured surface from the subject; offset shadows | IC; IR `dark-glow`, `radial-halo`; HG 29; UB; US |
| Glass cards by default | `backdrop-filter` on every panel | effect, not material; often kills contrast | use blur only where content really passes behind | IC; US |
| Same radius and faint shadow everywhere | one radius token on all boxes, `rgba(0,0,0,.1)` | a kit look | a radius rule per size; border or shadow, not both | AF; IC |
| Pure black or white, grey text on colour | `#000`, `#fff`, grey body on a tinted panel | flat and hard to read | tint neutrals toward the accent; secondary text tinted, not grey | HG 7a, 41; IC; IR `gray-on-color` |

## Classic tells: layout and components

| Tell | Detect | Why generic | Do instead | Agree |
| --- | --- | --- | --- | --- |
| Icon tile + heading + text, times three | three equal columns, icon in a soft-cornered tile | the template feature section | vary sizes; show the feature working; a list or table for comparisons | IC; IR `icon-tile-stack`; HG 3; RF |
| Nested cards | a card inside a card | containment noise | one containment layer; use space and hairlines | IC; IR `nested-cards`; HG 4 |
| Side-stripe card | thick `border-left` accent on a rounded box | stock "callout" styling | a full border, a tint, or a leading label or icon | IC; IR `side-tab`; HG 3; OD; RF |
| Hero-metric block | giant number, small label, three stats, gradient accent | the default dashboard-landing hero | open on something only this subject could show | IC; AF; HG 46b |
| Stock page order | hero, three features, testimonials, pricing, FAQ, CTA | the model's first answer for any brief | plan from the content and the visitor's next decision | HG 8; OD |
| Centred everything | badge, heading, lede, two buttons, all on one axis | no point of view | an asymmetric or material-led composition, unless the brief is ceremonial | HG 6b; TC; US |

## Classic tells: type and labels

| Tell | Detect | Why generic | Do instead | Agree |
| --- | --- | --- | --- | --- |
| Default display face | Inter, Roboto, system face as the headline | no voice | choose a face from the subject; keep body readable | HG 1; IN; TC |
| Eyebrow or kicker above headings | small tracked label over each `h2` | announces what the heading already says | delete it; let section position carry the topic | IC; HG 54; AF; TS |
| Tracked uppercase micro-labels | `text-transform: uppercase; letter-spacing: .1em` | costume for "designed" | sentence case in the body face | HG 67; AF; TS |
| One accented word in a headline | italic, coloured or highlighted single word | the most common generated headline | set the whole line one way; break the line for emphasis | AF; HG 38i, 38iii; TS; RF |
| Section numbers without sequence | 01 / 02 / 03 on unrelated sections | fake order | number only real steps | IC; AF; TS |
| Mono as costume | monospace on labels and meta that are not code or figures | signals "technical" without content | mono for code, data and measurements | IC; HG 64 |

## Classic tells: chrome and motion

| Tell | Detect | Why generic | Do instead | Agree |
| --- | --- | --- | --- | --- |
| Middle-dot meta strings | `Fast · Simple · Secure` | a filler rhythm | a sentence, or separate real facts with layout | HG 63; AF |
| Arrow on every link or button | `Learn more →` repeated | reflex punctuation | name the action and object; keep arrows for direction | HG 63; AF; TS |
| Decorative dots and pulses | pulsing "live" dot, blinking cursor on static text | implies live state that does not exist | show status only when it is real | HG 63; IR `pulsing-dot`, `blinking-cursor`; TC; US |
| Uniform scroll reveals and hover lifts | every section fades up, every card scales | movement without reason | one authored moment; animate state changes | AF; IC; HG 11; US |
| Em dashes and slogan cadence in UI copy | "Not just a tool - a partner." | reads as generated prose | plain sentences; one idea each | IR `em-dash-overuse`, `aphoristic-cadence`; TC |

## Second-generation slop

Told to avoid purple gradients, models converge on a new set. Change **one axis first** (usually the accent) and say why.

| Cluster | Detect | Why it is now a default | Do instead | Agree |
| --- | --- | --- | --- | --- |
| Warm paper, high-contrast serif, terracotta | cream near `#F4F1EA`, serif display, clay or brass accent | the standard "tasteful" answer; AF notes one such accent is Anthropic's own | a paper and accent taken from the product's material; or a saturated or cool scheme with a reason | AF; IN; HG 65; TC; RF |
| Near-black with one acid accent | `#0b0b0b`, neon green or vermilion, glow | the "developer" default | let the physical setting of use settle the theme, light or dark | AF; IN; RF; IR `dark-glow` |
| Broadsheet | hairlines, zero radius, dense columns, italic serif, mono labels | editorial costume on non-editorial content | use editorial structure only for real articles and data | AF; IN |
| Template chrome | tracked eyebrow, middle-dot meta, `WORD - fragment`, mono captions, arrow links | looks designed, says nothing | remove; keep only information | AF; HG 63, 67 |
| Flat ink and hard shadows | saturated blocks, black borders, `4px 4px 0` | neobrutalism as a reflex | only when the brand truly wants it | IN; IC |
| Reflex typefaces | Fraunces, Playfair Display, Instrument Serif, Space Grotesk, DM Sans and others reused from brief to brief | swapping Inter for the next default | pick from the subject and its real references; record the choice | IN |

**Mirror test** (`hallmark:skills/hallmark/references/flow.md`): would a neighbouring brief in this category get the same
combination? If yes, change one decision and say which. Impeccable adds that a look guessable from the category plus "avoid
the obvious" is still guessable (`impeccable:skill/reference/new-work.md`).

## Where sources disagree (decide, then write it down)

| Question | Positions |
| --- | --- |
| Eyebrows | Impeccable and Hallmark ban them; the classic Taste Skill allows one per three sections |
| All-caps | Hallmark bans tracked caps labels; Open Design requires tracking of at least 0.06em on any caps |
| Dark mode | Refero: light unless asked. Impeccable: decide from the viewing scene |
| Arrows and icons | Refero offers Unicode arrows as icon substitutes; Hallmark and AF object to arrows glued to links, IC to glyph icons |
| Status dots | unslop allows a live dot as a signature; Hallmark bans decorative dots |
| Looping motion | the Stitch `taste-design` skill recommends perpetual micro-interactions; most others ask for one purposeful moment |
| Heading case | Vercel's guidelines ask Title Case; AF, Hallmark and unslop prefer sentence case |

## Five-minute audit

1. **Squint:** is the most important thing still dominant when the page is blurred?
2. **Swap:** put another product's name on it. If nothing else would need to change, it is generic.
3. **Count:** eyebrows, accented words, arrows, middle dots, identical cards, accent uses per viewport.
4. **Verify claims:** every number, quote and logo traces to the user.
5. **Stress:** long, empty and translated data (`knowledge/implementation-recipes/worst-case-data-stress-test.md`).
6. **Report** as blocking, needs-a-reason or note, with file and line; leave everything outside the request as it was.

## Limits

These are observations by skill authors in late 2026, not measured user research, and tastes move quickly: a banned look
can be right for one brand and the next default will appear. Rules that protect honesty and access are durable; the style
tells are not. Re-check the pins before relying on a specific number.
