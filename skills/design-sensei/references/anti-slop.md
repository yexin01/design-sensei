# Anti-slop

The defaults that make an interface read as generated, grouped by how seriously to treat them, and the test that catches the ones
no list contains.

## When to load this

Load it before choosing a direction, again when critiquing screenshots, and whenever a user says "this looks AI-made". These are
defaults to overrule with a reason, not banned styles: every look here is right for some brief. A project's brand or `DESIGN.md`
that asks for one of them wins.

## The principle

A look is generic when it can be predicted without seeing the brief. For a new persuade or experience page, test twice (operate
and read screens, and work inside an existing system, are meant to be predictable):

1. **Category guess.** Given only the product category, would a stranger predict this palette, type and layout?
2. **Category plus avoidance.** Told "not the usual one for this category", would they predict this instead?

If either answer is yes, the design is not decided yet. Both matter: the first catches the old defaults, the second catches the
"tasteful" replacements that became defaults once everyone learned to avoid the old ones. Fix by going back to the brief and the
[material inventory](art-direction.md): the subject's own words, objects, data and use scene are what a stranger cannot guess.

## Floor: never waivable

These mislead people, so no art direction justifies them.

- Invented metrics, ratings, user counts, testimonials, names, awards or customer logos.
- Fake product screenshots built from boxes and presented as the product.
- Controls that look interactive and do nothing; `href="#"` shipped as navigation.
- Text that cannot be read: low-contrast grey on tinted fills, type over busy imagery without a scrim.
- Placeholder copy (lorem ipsum, "Your headline here") left in a delivered page.

## Reflex: first-generation tells

- Indigo, violet or purple-to-pink gradients; gradient-filled headline text; blurred blobs behind a centred headline.
- One typeface at default sizes, hierarchy made only by bold.
- Centred hero, then three identical icon-title-text cards, then a testimonial strip, then a gradient call-to-action band.
- Glass, glow or soft shadow on every container, so nothing stands out.
- An announcement chip over the headline that carries no news.
- Stock-icon rows, emoji used as icons, sparkle glyphs for "AI".

## Reflex: second-generation tells

The replacements that now read just as automatic.

| Tell | Why it reads as default | Ask instead |
| --- | --- | --- |
| Warm cream ground, high-contrast serif, terracotta accent | became the "tasteful" answer for any human-sounding brief | what colours does this subject actually have? |
| Near-black with one acid or neon accent, glowing edges | the reflex "developer" or "serious tech" look | does the use scene call for dark at all? |
| Hairline broadsheet: rules everywhere, zero radius, dense columns | editorial costume on non-editorial content | is there editorial structure to express? |
| Tracked all-caps eyebrow above every heading | ornament that repeats the heading | can the heading carry it alone? |
| One headline word in another colour, italic or weight | a focal trick with no meaning | what does the whole sentence need? |
| `·`-separated meta lines; "WORD / fragment" labels | filler that looks like data | is this real information, and is it one item? |
| Arrows appended to every link and button | decoration posing as affordance | does the label already say what happens? |
| Monospace on labels and metadata that are not code | "technical" costume | is this code, a figure or a measurement? |
| Reflex fonts (see below) | chosen because they feel chosen | what made this face right here? |

**Reflex fonts.** Faces that models reach for when told to avoid Inter or Arial (for example Fraunces, Playfair Display, Instrument
Serif, Space Grotesk, DM Sans, Outfit) are fine when the brand or the content calls for them. They fail when the only reason is
that they look designed. Method: [typography](typography.md).

## Reflex: structural and interaction tells

- Icon in a rounded tile stacked above a title, repeated in a grid.
- A coloured bar down one side of a rounded card or callout.
- Cards inside cards; a card where space and a heading would group the content.
- The same corner radius on chips and panels alike; an identical faint shadow under every box.
- Opening with an oversized figure, a caption, a few secondary numbers and a splash of accent colour.
- Numbered section markers (01, 02, 03) on content that is not a sequence.
- Every section fading up on scroll; cards that lift on hover but cannot be clicked.
- Content invisible until script or an observer runs.
- Hover effects that change size and move neighbours.

## Copy tells

- Verbs that promise without saying: supercharge, unlock, elevate, streamline, revolutionise.
- Headlines that would fit a competitor unchanged.
- "Not just X, it is Y" constructions and three-part slogan rhythm.
- Exclamation marks and greetings ("Welcome back, Sam!") as screen titles.
- Buttons labelled "Submit", "Learn more" or "Get started" when a specific verb exists.

Writing rules: [copy and microcopy](../patterns/copy-and-microcopy.md).

## Finish: advisory

Perfectly uniform section padding (no pulse); several near-identical greys; icons from two sets; default browser selection, caret
and scrollbar colours against a themed page; straight quotes and three dots where typographic ones belong.

## How to apply it

1. During divergence, strike any direction that is mostly this list.
2. During critique, name each tell you find with a screenshot location.
3. Fix or waive. A waiver is one line in the closing report: `Waived: centred hero, single short statement, variance 2`.
4. Do not fix a tell by substituting its nearest neighbour (cream for white-plus-serif, blobs for grain). Change a structural
   decision: what leads the first screen, how content is grouped, where colour lives.

## Checklist before saying done

- [ ] Both guess tests answered for the chosen direction
- [ ] No Floor item present
- [ ] Each remaining Reflex item has a reason tied to this brief
- [ ] Headline, labels and buttons would not fit a competitor unchanged

## Common mistakes

- Treating the list as complete; new defaults appear, the two-guess test still applies.
- Treating it as law and removing a look the brand actually owns.
- Passing the list while the page still has no idea: absence of tells is not design.

## Related

References: [art direction](art-direction.md), [critique loop](critique-loop.md), [redesign](redesign.md), [typography](typography.md),
[colour](color-systems.md). Patterns: [[taste-skill-anti-generic-ui-checklist]]
([note](../../../knowledge/design-intelligence/taste-skill.md)); tiers and tests here are Design Sensei's own guidance.
Longer treatment: the [field guide](../../../knowledge/design-intelligence/anti-slop-field-guide-2026.md) (each tell with
detection, the sources that agree and where they disagree) and the
[process moves](../../../knowledge/design-intelligence/anti-slop-process-2026.md).
