# Design principles

The visual fundamentals applied while building or reviewing any screen: hierarchy, spacing rhythm, alignment, density, optical
correction and depth, with a check for each.

## When to load this

Load it when laying out or reviewing a screen, before [typography](typography.md), [colour](color-systems.md) and
[layout](layout-composition.md). Values are starting points unless labelled standards. Project tokens and `DESIGN.md` outrank them.

## Hierarchy

Hierarchy is the order in which the eye moves. Build it on purpose.

1. Name the one focal element and the one primary action per view.
2. Make the winner differ on at least two channels: size, weight, colour, space, position. Size alone is the weakest.
3. Use 3 to 5 text roles with visible steps between neighbours. Make the step obvious (size ratio at least 1.2, or a weight jump).
   Many sizes within 10% of each other read as error.
4. Remove emphasis from competitors before adding it to the winner. If everything is bold, boxed or coloured, nothing is.
5. One filled primary button per local group; the rest outline or text.
6. **Squint test:** blur a screenshot. The focal element and primary action must be seen first, second.

| Channel | Useful contrast | Failure |
| --- | --- | --- |
| Size | ratio 1.2-1.5 between roles; display 3x body or more on persuade pages | near-identical sizes |
| Weight | 400 body against 600-700 emphasis | everything 500 |
| Colour | text, muted, accent: three measured tones | accent used for decoration |
| Space | isolate the focal element | focal element crowded by equals |
| Case | short uppercase labels, tracked | uppercase paragraphs |

Never rely on colour alone (WCAG 1.4.1).

## Spacing and rhythm

- One base unit (4 or 8 px) and a scale: 4, 8, 12, 16, 24, 32, 48, 64, 96, 128. Tokens only, no raw pixels.
- Three gap levels that grow outward: **local** (label to value) < **group** (between peers) < **section**. Proximity is the grouping
  signal; equal spacing everywhere destroys structure.
- More space above a heading than below it, so it belongs to what follows.
- Vary section padding deliberately: a tight proof strip between two generous sections gives the page a pulse.
- Set line heights in multiples of the base so vertical rhythm holds.

```css
:root {
  --space-1: .25rem; --space-2: .5rem; --space-3: .75rem; --space-4: 1rem; --space-6: 1.5rem;
  --space-8: 2rem; --space-12: 3rem; --space-16: 4rem; --space-24: 6rem;
}
```

## Alignment and grouping

- Group by space and alignment first, then a hairline, and only then a card. A container that adds nothing is noise.
- Few shared edges: one text edge, the column edges, baselines. Mixing left, centre and right in one block reads as accident.
- Left-align running text; centre only short single statements.
- Align icons to the text's cap height or centre, numbers to the right in columns, labels to their fields.

## Optical corrections

Mathematically centred is not visually centred.

- Triangles (play icons) and arrows need a nudge toward their pointed side.
- Large display type has side bearings; pull it a few hundredths of an em toward the edge and check by eye.
- Circles and rounded shapes look smaller than squares of equal size; give them slightly more.
- Text in buttons often sits low or high because of font metrics; adjust padding, or use
  `text-box: trim-both cap alphabetic` (Baseline newly 2026-08) with the padding as the fallback.
- **Concentric radii:** an inner rounded element inside padding needs `inner = outer - padding` (never negative). Matching radii at
  both levels looks wrong.

```css
.card { --pad: 8px; --r: 20px; border-radius: var(--r); padding: var(--pad); }
.card > img { border-radius: calc(var(--r) - var(--pad)); }
```

## Depth: one light source

Pick one direction for light (usually above) and keep every shadow consistent with it.

- Elevation is layered: a tight contact shadow plus a soft ambient one, both with a vertical offset. Zero-offset glows are decoration.
- Tint shadows toward the background hue instead of pure black on coloured grounds.
- Higher means larger offset and blur, lower opacity; keep two or three levels only.
- In dark themes shadows barely show: express elevation with lighter surfaces and hairlines.
- One edge language per surface: a border or a shadow, not both at full strength. Focus and error rings are not elevation.

## Density by surface mode

| Mode | Body size | Item gap | Containers |
| --- | --- | --- | --- |
| persuade, experience (density 1-3) | 17-20 px | 32-64 px | space only |
| read | 16-19 px, leading 1.55-1.7 | 24 px | space and hairlines |
| operate, balanced (4-7) | 15-16 px | 16-24 px | cards for related groups |
| operate, dense (8-10) | 13-14 px | 8-12 px | dividers and tonal bands, tabular numerals |

Dense means less chrome, not smaller hit areas: 24 px minimum (44 px touch).

## Consistency rules

- One token set for colour, type, spacing, radius, shadow, timing. A value that is not a token is a defect.
- One radius rule with meaning (control < card < sheet), one icon set, one easing family.
- One component behaves the same everywhere: hover, focus, pressed, disabled defined once.
- Name by role (`--text-muted`), not value (`--grey-600`).

## Restraint

Every element earns its place; delete one and see whether anything is lost. Spend boldness in one place and keep the rest quiet.
Decoration stays beneath text and never lowers measured contrast. When two options satisfy the brief, take the one with fewer parts.

## Checklist before saying done

- [ ] Focal element and primary action pass the squint test
- [ ] 3 to 5 type roles differing by more than size
- [ ] local < group < section holds at every width
- [ ] Shared edges; optical corrections and concentric radii applied
- [ ] One light source, one edge language, one radius rule, one icon set
- [ ] Empty, loading, error and long-text states keep the same hierarchy

## Common mistakes

- Equal spacing everywhere, then cards added to fix the lost grouping.
- Every element emphasised; arbitrary near-equal sizes (15, 17, 19 px).
- Same radius on a card and its inner image; heavy shadows with no direction.
- Dense UI built by shrinking type below 12 px instead of removing chrome.
- Shadow, border, gradient and glow on one surface.

## Related

Patterns: [[astryx-typography-scale]], [[astryx-theme-token-system]], [[astryx-responsive-layout-primitives]], [[style-minimalism]],
[[style-swiss-international-typographic]]. Notes: [minimalism](../../../knowledge/design-styles/minimalism.md),
[Swiss style](../../../knowledge/design-styles/swiss-international-typographic.md). The Astryx hierarchy and spacing records
(`astryx:docs/design/typography-hierarchy.md`, `astryx:docs/design/spatial-hierarchy.md`,
`astryx:docs/design/elevation-hierarchy.md`) are draft statements of intent behind several of these rules.
References: [art direction](art-direction.md), [layout](layout-composition.md), [accessibility](accessibility.md).
