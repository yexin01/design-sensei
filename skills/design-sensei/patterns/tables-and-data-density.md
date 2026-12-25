# Tables and data density playbook

Make dense information scannable: alignment, rhythm, sorting and filtering, bulk actions, and a plan for narrow screens.

`design-sensei` here is the launcher in SKILL.md: `${CLAUDE_SKILL_DIR}/scripts/design-sensei`.

## When to use / when not

- Use for tabular data: rows of the same kind compared by column (orders, users, logs, prices).
- Not for a few items with rich content (use a list or cards, see [cards and grids](cards-and-grids.md)) or for page layout. Never use `div` grids where a `table` is meant: screen readers lose rows and headers.
- Pricing plans compared feature by feature: see [pricing](pricing-and-comparison.md).

## Pick the approach

| Situation | Approach | Notes |
| --- | --- | --- |
| Project has a table or data-grid component | Extend it | Do not add a second |
| Static or small (under about 100 rows) | Semantic `table` plus CSS | Sorting with a button in the header |
| Sorting, filtering, pagination, selection | Headless table logic with your own markup, or the framework's grid | Server-side when the set is large |
| Thousands of rows in view | Virtualisation, or `content-visibility` with sizes | Keep header semantics and row counts |
| Spreadsheet-like editing and keyboard cell navigation | A maintained grid with `role="grid"` | Do not hand-build |

## Readability rules

- Align text left, numbers right (tabular numerals, same decimals), dates consistently. Header alignment matches its column.
- Units in the header ("Amount (EUR)"), not repeated in every cell.
- Row separation by hairline or very light zebra, not both; no full grid unless reading across is hard.
- Row height by density: 32-36 px compact with pointer, 44 px and up for touch; offer a density toggle if users differ.
- Truncate only where the full value is reachable (expand, detail, title is not enough on touch). Never truncate identifiers or money.
- Sticky header, and sticky first column when scrolling sideways; show a shadow only when scrolled.
- Status as word plus shape or icon, not colour alone. Keep one accent for actions.

```css
.table-wrap { overflow: auto; max-block-size: 70svh; }   /* <div class="table-wrap" tabindex="0" role="region" aria-label="Orders"> */
table { border-collapse: separate; border-spacing: 0; inline-size: 100%; }
th, td { padding: var(--space-2) var(--space-3); text-align: start; }
td.num, th.num { text-align: end; font-variant-numeric: tabular-nums; }
thead th { position: sticky; top: 0; background: var(--surface); }
```

A sticky header sticks to its nearest scrolling ancestor, and `overflow-x: auto` alone already makes the wrapper one: the header
then leaves the screen as the page scrolls. So the wrapper scrolls both ways within a height, or, when the table fits the width,
there is no wrapper and the page scrolls. The focusable, named region lets keyboard users scroll it.

## Sorting, filtering, selection

- Sort: a button inside the `th`, with `aria-sort` on the header and a visible arrow; say the default order.
- Filters, sort and page live in the URL so views are shareable and the back button works.
- Show the result count and active filters as removable chips; "clear all". Empty results are a state ([states](states-empty-loading-error.md)).
- Selection: checkbox column, header checkbox with indeterminate state; say "12 selected" and whether "all" means this page or everything.
- Bulk actions appear near the selection; destructive ones confirm with the count or give undo.
- Row actions: visible on focus and touch, not hover only. One primary action per row; rest in a menu with a named button.

## Narrow screens

Choose on purpose: horizontal scroll in a labelled, focusable region (keeps comparison); cards with "label: value" pairs (keeps
reading); or priority columns with a "choose columns" control. Never shrink type to fit. A scroll region needs
`tabindex="0"`, an accessible name and a visible cue that more exists.

## Search commands

```bash
design-sensei search "data table" --scope all --limit 6
design-sensei search "dashboard kpi" --category data-visualization,card-grid
design-sensei search "density" --scope docs
```

## Implementation steps

1. Name the comparison or lookup the person performs; order columns by it, identifier first.
2. Cut or collapse columns nobody uses; move detail to a row drawer.
3. Write semantic markup with `caption` (or an accessible name) and `th scope`.
4. Add alignment, numerals, sticky header, state and hover or focus row styles.
5. Add sort, filter, paging, selection with URL state and announced counts.
6. Stress: 0, 1, 10,000 rows; 60-character cells; negative and huge numbers; missing values shown as an em-dash character or "Not set" consistently.

## Accessibility and performance gates

- Headers associated (`scope`), sort state exposed, count changes announced politely.
- Everything reachable by keyboard; focus visible on rows and cells; targets 24 px.
- Text 4.5:1 including muted secondary lines; separators may be faint, controls not.
- Long lists bounded by paging or virtualisation; keep INP under 200 ms when sorting.
- Reduced motion: no row slide-in or reorder animation; apply at once.

## Common mistakes

- Centred numbers; mixed decimals; proportional digits that jitter.
- Hover-only actions; colour-only status.
- Filters lost on reload; "select all" that silently means one page.
- Twelve columns on a phone at 10 px.
- Table redrawn as cards where comparing rows was the point.

## Where to read more

- References: [design principles](../references/design-principles.md), [responsive design](../references/responsive-design.md), [accessibility](../references/accessibility.md).
- Related playbooks: [dashboards](dashboards-and-app-shells.md), [data visualization](data-visualization.md), [states](states-empty-loading-error.md).
- Patterns: [[astryx-responsive-layout-primitives]], [[astryx-kpi-stat-row]].
