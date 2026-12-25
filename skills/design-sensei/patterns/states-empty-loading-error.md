# Empty, loading and error states playbook

Design every state a screen can be in, not only the full one: nothing yet, nothing found, loading, partial, offline, failed, forbidden and recovered.

`design-sensei` here is the launcher in SKILL.md: `${CLAUDE_SKILL_DIR}/scripts/design-sensei`.

## When to use / when not

- Use for any component that reads or writes data, depends on permissions or the network, or renders a list.
- Not for static marketing content, apart from image and form states.
- States are part of the component: build them with it, not after.

## Inventory first

| State | Show | Offer |
| --- | --- | --- |
| First use (never had data) | what this area is for, in one line, and what it will hold | the action that creates the first item; optional sample data labelled as sample |
| Empty result (filters, search) | what was searched; nothing matched | clear filters, adjust query, create |
| Cleared (done, inbox zero) | that there is nothing left to do | where to go next, or nothing |
| Loading | structure of what is coming | cancel, if long |
| Partial | what arrived, what did not | retry for the failed part |
| Error | what failed, in the person's terms, and whether their work is safe | retry, alternative, contact with an error id |
| Offline or stale | that data may be old, with the time | keep reading; queue writes if supported |
| No permission | that access is restricted, not that it is broken | request access, switch account |
| Gone (deleted, 404) | it is not here | search, parent page, restore if possible |

Do not show an empty state while loading, or "No results" before the first response.

## Pick the loading treatment

| Wait | Treatment |
| --- | --- |
| Under about 300 ms | show nothing extra; a flashed spinner reads as a glitch |
| About 0.3 to 2 s, known shape | skeleton that matches the final layout |
| Longer, unknown shape or one action | spinner with a label inside the control or region |
| Long with measurable progress | determinate bar, step text, cancel |
| Refetch with data on screen | keep old data, add a quiet indicator; never collapse to a spinner |

A skeleton must be the size of the content: line height, not font size; the usual number of rows; the same padding. Render the real
component in a loading mode when you can, so they cannot drift. Animate shimmer with `transform` or opacity only, and stop it under
reduced motion.

## Optimistic updates

Apply the change at once when failure is rare and reversible (like, reorder, rename). Keep the previous value, show a subtle pending
mark, and on failure roll back **and say so** with a retry. Do not be optimistic for payments, deletion without undo, or anything
irreversible.

## Errors and recovery

1. Put the error where the failure happened: field, row, panel, page. A toast alone for a lost submission is not enough.
2. Say what happened and what to do; no apology theatre, no blame, no stack trace. Add a short id for support.
3. Keep the person's input. Retry must not duplicate writes (idempotent or deduplicated).
4. Retry automatically with backoff only for safe reads; show the manual button after.
5. Error boundaries around independent regions so one widget cannot blank the screen.
6. Focus and announce: `role="alert"` for blocking errors, `role="status"` for the rest; move focus when the error replaces the content.

```html
<section aria-labelledby="inv-h" aria-busy="false">
  <h2 id="inv-h">Invoices</h2>
  <p role="alert">Couldn't load invoices. Your data is safe.</p>
  <button type="button">Try again</button>
</section>
```

## Search commands

```bash
design-sensei search "loading skeleton empty error state" --scope docs
design-sensei search "button pending" --category button
design-sensei search "page transition" --category page-transition
```

## Implementation steps

1. List the data sources and actions of the screen; for each, fill the state table.
2. Make the states reachable in development (fixtures, a query parameter, a mock) so they can be reviewed and screenshotted.
3. Reserve dimensions so switching states does not shift the page.
4. Write the copy with the same verbs as the buttons (see [copy](copy-and-microcopy.md)).
5. Test slow network, offline, 401, 403, 404, 500, timeout and an empty array.
6. Stress with worst-case data: long names, one item, thousands (see [critique loop](../references/critique-loop.md)).

## Accessibility and performance gates

- Loading regions use `aria-busy`; completion and counts are announced once, not per row.
- Skeletons are hidden from assistive technology (`aria-hidden`) and the region has a text status.
- Contrast holds for muted placeholder text; the empty-state action is a real button or link.
- No layout shift between skeleton and content (CLS at most 0.1).
- Illustrations are decorative (`alt=""`) and lightweight; do not lazy-load the main message.

## Common mistakes

- A centred spinner for a whole page that replaces content already there.
- "Something went wrong" with no next step; "Error: undefined".
- An empty state with a big illustration and no action.
- Rolling back an optimistic change silently.
- Permission errors presented as crashes; success toasts that vanish before they can be read.

## Where to read more

- References: [accessibility](../references/accessibility.md), [performance](../references/performance.md), [critique loop](../references/critique-loop.md).
- Related playbooks: [forms](forms-and-inputs.md), [tables](tables-and-data-density.md), [dashboards](dashboards-and-app-shells.md), [copy](copy-and-microcopy.md), [microinteractions](microinteractions.md).
