# Data visualization playbook

Choose the right chart or number, make it readable without hover, theme it from the project, give it a text or table equivalent, and keep the data honest, in any library.

`design-sensei` here is the launcher in SKILL.md: `${CLAUDE_SKILL_DIR}/scripts/design-sensei`.

## When to use / when not

- Use for dashboard sections, metric rows, reports and proof blocks that show real data.
- Not for decorative "fake dashboards" built from `div` rectangles, or charts of invented figures. Without data, leave the chart out or label it illustrative.
- A single number with context often beats a chart. A table often beats a chart when people need exact values ([tables](tables-and-data-density.md)).

## Choose the form from the question

| Question | Form | Avoid |
| --- | --- | --- |
| How much, compared across items | horizontal or vertical bars, zero baseline | truncated axis without saying so |
| Trend over time | line; area only for a single total | many crossing lines without labels |
| Part of a whole | stacked bar; donut only with 2-4 parts | many-slice pie, 3D |
| Distribution | histogram, box or dot strip | average alone |
| Relationship | scatter | dual y-axes |
| Actual against target | bar with target mark, or bullet | gauges and dials |
| Change at a glance | big number, delta with baseline, sparkline | a sparkline with no scale or period |

## Pick the library

| Situation | Pick | Notes |
| --- | --- | --- |
| Project already has a chart library | use it and apply the gates below | do not add a second |
| React with Astryx, or adopting it | [[astryx-charts-config-model]], [[astryx-kpi-stat-row]] (copy_with_attribution) | charts is published only as `@canary` and pins core (0.7.36 at the pin); marks are single-use per `Chart`; see [recipe](../../../knowledge/implementation-recipes/astryx-charts-dashboard-section.md) |
| A few simple bars or a sparkline | inline SVG or CSS, hand-written | keep a text equivalent |
| Custom or unusual forms | a maintained SVG or canvas library | check licence, bundle size, accessibility |

The catalog has only Astryx chart patterns; do not invent source ids for other libraries.

## Honest and readable

- State the unit, period and source in the title or subtitle; show when data was last updated.
- Bars start at zero; if a line axis does not, say so. One axis unit per chart.
- Label series directly where possible; legend in the reading order of the lines. Sort categories by value unless order means something.
- Gridlines faint and few; no chart borders, gradients or 3D; annotate the point that matters.
- Format with `Intl.NumberFormat` (compact, percent, currency) and `Intl.DateTimeFormat` for the locale; tabular numerals in tiles and axes.
- A delta needs a baseline ("vs last week"), a sign and a word; set whether up is good (error rate is not).

## Colour

- Categorical: at most about 6 distinguishable hues that also differ in lightness; group the rest as "Other".
- Sequential for ordered values, diverging with a neutral midpoint for above/below.
- Reserve red and green for status; add shape, dash or label so hue is never the only cue.
- Define series colours as tokens for both schemes ([colour](../references/color-systems.md)). Test dark mode: defaults often fail (the recipe measured a default purple at 2.53:1 on a dark surface).

## Accessible charts

1. Give the chart an accessible name and a one-sentence summary of what it shows (`figure` with `figcaption`, or `role="img"` with label on SVG).
2. Provide the data as a table (visible or toggle). Tooltips are supplemental, never the only way to read a value.
3. Interactive points must be keyboard reachable with visible focus, or the table must make interaction unnecessary.
4. Announce filter results politely; keep old chart while loading; show empty and error states ([states](states-empty-loading-error.md)).

```html
<figure>
  <figcaption>Orders per week, last 8 weeks (week 8 up 12% on week 7)</figcaption>
  <svg role="img" aria-label="Line chart of weekly orders; values in the table below">…</svg>
  <details><summary>View data</summary><table>…</table></details>
</figure>
```

## Search commands

```bash
design-sensei search "chart" --category data-visualization
design-sensei search "dashboard kpi" --scope all --limit 6
design-sensei search "data table chart accessibility" --scope docs
```

## Implementation steps

1. Write the question each chart answers; choose the form; cut charts that answer none.
2. Inspect the stack and tokens; pick the library.
3. Build the section: heading, KPI row, one main chart, table equivalent.
4. Apply colour, formatting and labels; then states.
5. Verify at 320 and 1440 px, light and dark, reduced motion, keyboard only, empty data, one point, thousands, negative and very large values.

## Accessibility and performance gates

- Text 4.5:1; marks and lines needed to understand 3:1 against their surface (WCAG 1.4.11).
- Reduced motion: final state, no growing marks or sliding ticks; entrance motion otherwise once and short.
- Reserve chart height (CLS at most 0.1); lazy-load chart code below the fold.
- Aggregate or use canvas beyond a few thousand marks; never block input (INP at most 200 ms).

## Common mistakes

- Rainbow series relying on a legend; donut of eleven slices.
- Charts readable only by hover; colour-only status.
- Hand-formatted numbers; unstated unit or period.
- Sharing one mark array between two Astryx charts; canary packages unpinned.
- Fake data presented as real.

## Where to read more

- Notes: [Astryx](../../../knowledge/components/astryx.md), [Astryx accessibility spec](../../../knowledge/components/astryx-accessibility-spec.md), [dark technical interfaces](../../../knowledge/design-styles/dark-technical-developer-tools.md).
- Related playbooks: [dashboards and app shells](dashboards-and-app-shells.md), [tables](tables-and-data-density.md), [cards and grids](cards-and-grids.md), [responsive layouts](responsive-layouts.md).
- References: [colour](../references/color-systems.md), [accessibility](../references/accessibility.md), [performance](../references/performance.md).
