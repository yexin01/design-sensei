# Pricing and comparison playbook

Present plans and options so people can tell which one is theirs, what it costs, and what they give up, without tricks.

`design-sensei` here is the launcher in SKILL.md: `${CLAUDE_SKILL_DIR}/scripts/design-sensei`.

## When to use / when not

- Use for pricing pages, plan pickers, product comparison and upgrade dialogs.
- Not for checkout fields ([forms](forms-and-inputs.md)) or large data tables ([tables](tables-and-data-density.md)).
- Prices, limits and features come from the owner or the code. Never invent them, and never invent a "most popular" claim, a discount or a countdown.

## Choose the shape

Start from the question the buyer asks ("what would 12 people cost?", "which plan has the audit log?") and answer it first, in
their units. Three boxed cards with the middle one bordered is the category default: take it only when the plans really differ in
a few lines each; a single table with plans as columns, or an estimator, often says more.

| Situation | Shape | Notes |
| --- | --- | --- |
| 2-4 plans, a few differences | Plan columns with the difference stated | Show "everything in X, plus" only when true |
| Many features across plans | Comparison table with sticky header and first column | Group rows; hide nothing behind hover |
| Usage-based | Estimator or worked examples ("500 orders a month is about X") | Show the formula |
| One product, one price | A single clear offer with what is included and terms | Do not fake tiers |
| Self-serve vs contact sales | Say which plan needs a call and why | A "Contact us" with no range frustrates |

## Content that must be visible

- Price, currency, billing period and unit ("per editor per month, billed yearly").
- Tax and fee treatment, trial length, what happens at the end, cancellation terms.
- The limits that actually force an upgrade.
- What is not included, when it would surprise someone.

## Layout rules

- Emphasise no plan unless there is a stated reason (fits most teams per your data), and never more than one. Emphasis by border, position or size, not by dimming others to illegibility.
- Align plan names, prices, actions and first features across columns (grid rows or `subgrid`, check Baseline).
- Each plan has one action with a specific verb ("Start Team trial"), and the same label after click.
- Billing toggle: a real radio group or switch; both periods' totals visible or recalculated without layout shift; state the saving as an amount, computed from the prices.
- Phones: stack plans with the recommended or cheapest first by intent, or offer a plan selector above a single comparison column. Do not shrink four columns.
- Use tabular numerals for prices; group thousands with `Intl.NumberFormat` and the right currency.

```js
new Intl.NumberFormat(locale, { style: "currency", currency: "EUR" }).format(amount);
```

## Honesty rules

- No pre-checked add-ons, no hidden fees appearing at checkout, no confirm-shaming decline links.
- Countdown timers and "3 left" only when they are real and server-driven.
- Strike-through "was" prices only if they were actually charged.
- Comparison with competitors needs a dated source; otherwise leave it out.

## Search commands

```bash
design-sensei search "pricing comparison" --scope docs
design-sensei search "bento card" --category card-grid
design-sensei search "number animation price toggle" --category typography,animation
```

## Implementation steps

1. Get the plan data from the product (config, billing API) rather than retyping it.
2. Write the one-line "who it is for" per plan in the customer's words.
3. Choose columns or table; define the mobile form before styling.
4. Build the table semantically: `th scope="col"` for plans, `th scope="row"` for features; use text ("Included", "Not included") with any tick icon.
5. Add the billing toggle with URL state if useful; recompute totals; announce the change politely.
6. Check with the longest currency (for example `12.345,00 CHF`), a free plan, a custom plan and 200% zoom.

## Accessibility and performance gates

- Ticks and crosses have text alternatives; meaning never by colour alone.
- Toggle and actions reachable by keyboard with visible focus and 24 px targets.
- Prices readable at 4.5:1, including the "per month" line.
- Price changes without layout shift; no animation that hides the value under reduced motion.
- Do not render prices only client-side if search or first paint depends on them.

## Common mistakes

- Three identical cards, centre one glowing, feature lists that repeat each other.
- "Unlimited" with a hidden limit; feature names nobody understands with no explanation.
- A yearly toggle that shows a monthly figure without saying it is billed yearly.
- Invented badges, logos or savings.
- A comparison table that scrolls sideways with no sticky labels.

## Where to read more

- References: [anti-slop](../references/anti-slop.md), [layout](../references/layout-composition.md), [accessibility](../references/accessibility.md).
- Related playbooks: [tables](tables-and-data-density.md), [forms](forms-and-inputs.md), [copy](copy-and-microcopy.md), [internationalization](internationalization-rtl-cjk.md).
- Patterns: [[style-product-led-saas]], [[astryx-card-and-grid-collections]].
