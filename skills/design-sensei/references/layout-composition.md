# Layout and composition

Grids, asymmetry, section rhythm, the first screen, image treatment and deliberate grid-breaking, tuned by surface mode and dials.

## When to load this

Load it when deciding page structure (step 2) and building sections (step 4). Fluid behaviour: [responsive design](responsive-design.md).
Grouping, scale and hierarchy: [design principles](design-principles.md). Values are starting points.

## Start from the content shape

Ask what the content is before choosing a layout: a sequence (stack or timeline), a comparison (table), a collection of equals
(grid), a collection with priority (bento or lead-plus-list), a narrative (column), a workspace (panes). The layout should make that
shape visible; a layout that would hold any content is a template.

| Decision | Options | Dials |
| --- | --- | --- |
| Grid | 12-column symmetric, asymmetric spans (7/5, 8/4), fractional, modular | variance 1-3 symmetric; 4-7 asymmetric; 8-10 fractional or off-grid |
| Section layouts | 2-3 (low), 3-4 per 8 sections (mid), never repeat back to back (high) | `design_variance` |
| Containers | space and hairlines, cards, tonal bands | `visual_density` |
| Section padding | 80-160 px airy, 64-96 balanced, 24-48 dense | `visual_density` |
| Grid breaks | none, one, coordinated | `design_variance` |

Variance 8-10 with density 8-10: keep data regions on a plain grid and spend the experiment elsewhere. Variance 4 or higher needs a
stated single-column order under 768 px.

## Grid systems

Define tokens first: columns (12 wide, 8 mid, 4 narrow), gutter (16-32 px), margin, maximum width (about 1100-1280 px for content),
baseline.

```css
.page { display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); column-gap: var(--space-6); }
.lead { grid-column: 1 / span 7; }
.aside { grid-column: 9 / span 4; }          /* column 8 left empty on purpose */
.tiles { display: grid; gap: var(--space-6); grid-template-columns: repeat(auto-fit, minmax(min(100%, 18rem), 1fr)); }
@media (max-width: 47.99rem) { .page > * { grid-column: 1 / -1; } }
```

- `minmax(0, 1fr)` stops long words blowing out tracks. `subgrid` aligns nested titles and actions across cards (check Baseline).
- Named lines or areas (`full`, `content`, `wide`) let one element bleed while text stays on measure.
- Astryx ships Stack, intrinsic Grid, Layout and Section primitives ([[astryx-responsive-layout-primitives]],
  [note](../../../knowledge/components/astryx.md)); no marketing sections.

## Alignment systems

Choose one and hold it across the page: a shared left text edge; a two-column editorial offset (heading in columns 1-4, body in
6-11); or a centred axis for short statements only. Elements align to a column edge, a baseline or a shared offset. An element
aligned to nothing looks dropped.

## Asymmetry and whitespace

- Asymmetric splits give direction; alternate them across sections rather than mirroring the same one.
- Macro space says "new idea"; micro space says "related". Keep micro < group < section.
- Empty columns are intentional; do not fill them with decoration.
- Constrain text to 60-70 characters inside a wider container.
- Do not centre long content; centre at most one short statement per section.

## Bento

For 6 to 8 self-contained ideas where size signals priority ([[style-bento-layouts]],
[note](../../../knowledge/design-styles/bento-layouts.md)). Four columns from about 1024 px, two from 600 px, one below; lead tile
2x2; tile count equals content count; one gap and radius; DOM order equals reading order; a clickable tile is one link. Not a 3x2
grid of equal icon cards. Sources: [[vengeance-ui-bento-grids]], [[react-bits-bento-and-card-grids]] (license_review_required).

## Breaking the grid

1. Build the aligned layout first.
2. Break it in one place per section, with a reason: an image bleeding past the container, a heading overlapping a photo, an element
   hanging in the gutter.
3. Anchor the break to a column edge or baseline so it reads as intended.
4. Keep DOM order as reading order; move with placement, not `order`; test tabbing.
5. Plan the mobile layout of each break, usually by removing it.

## Section rhythm

Vary layout, tone and density so the page has a pulse: dense proof after an airy opening, a full-bleed image or colour field every
few screens of text. At most two alternating image-text sections in a row. A product page often runs: action-bearing header,
opening, proof, a few feature sections, one deep dive on the main workflow, pricing, questions, closing action, footer; drop any
section the inventory cannot fill truthfully.

## The first screen

- Within one viewport: what this is, why it matters to this person, what to do next.
- One visual weight: a real product view, a photograph, type, data or a background field, not all of them.
- Archetypes: the product doing its job; a real artefact from the subject (schedule, menu, spec sheet, map); image-led with a text
  panel; type-led; data-led; object-led (3D with static fallback). Centred headline over a gradient is the default, not an archetype.
- `min-height: 100dvh` or less so the next section peeks. Keep the primary action above the fold on phones.
- Detail: [hero sections](../patterns/hero-sections.md).

## Image treatment

| Topic | Rule |
| --- | --- |
| Shift | width, height or `aspect-ratio`; `object-fit: cover` in a fixed box |
| Loading | LCP eager with `fetchpriority="high"`; below fold `loading="lazy"`; `srcset`/`sizes` |
| Consistency | one grade across photos; do not fake it with CSS filters |
| Crops | choose them; `<picture>` for mobile art direction |
| Text on image | scrim or panel; measure the worst region |
| Truth | real screenshots and photos, never `div` mock-ups presented as the product |
| Alt | describe content or purpose; empty for decoration |

## Checklist before saying done

- [ ] Layout matches the shape of the content
- [ ] Grid tokens used; one alignment system; no floating elements
- [ ] First screen passes the three questions at 375 and 1280
- [ ] Section layouts vary within the dial band
- [ ] Every grid break has a reason, anchor and mobile plan
- [ ] DOM order equals reading order; no horizontal scroll at 320 px
- [ ] Images sized with correct loading hints

## Common mistakes

- Everything centred, three equal cards, repeated.
- A grid drawn as decoration over a layout that ignores it.
- Bento with filler tiles or desktop spans surviving on phones.
- `order` or dense flow that changes visual order away from the DOM.
- Hero taller than the screen with the action below the fold.
- Uniform padding everywhere, or random padding with no scale.

## Related

Patterns: [[astryx-responsive-layout-primitives]], [[astryx-card-and-grid-collections]], [[style-bento-layouts]],
[[fancy-stacking-cards]], [[style-editorial]], [[style-swiss-international-typographic]], [[style-product-led-saas]].
Notes: [editorial](../../../knowledge/design-styles/editorial.md), [product-led SaaS](../../../knowledge/design-styles/product-led-saas.md),
[stacking cards recipe](../../../knowledge/implementation-recipes/fancy-stacking-cards-scroll.md).
References: [art direction](art-direction.md), [design principles](design-principles.md), [typography](typography.md),
[colour](color-systems.md), [responsive design](responsive-design.md), [performance](performance.md).
