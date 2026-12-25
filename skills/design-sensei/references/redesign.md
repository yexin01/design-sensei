# Redesign and polish

How to improve an existing screen without breaking it: decide how much it needs, record what must survive, change it in ordered
passes, and prove nothing was lost.

## When to load this

Load it for "make this look better", "redesign", "polish", "modernise" or "it looks generated" on code that already works. For a
new page use [art direction](art-direction.md).

## Triage first

Look at the screen (screenshot, or read it) before planning changes. Not every screen needs a redesign, and a good screen changed
is a regression the owner did not ask for.

| Verdict | Signs | Do |
| --- | --- | --- |
| **Leave it** | hierarchy clear, consistent spacing and tokens, states present, nothing on the Floor fails | say so; offer at most the Finish items |
| **Polish** | structure works; spacing, type, colour or states are inconsistent | fix in place; no restructuring |
| **Restyle** | layout works, visual identity is generic or incoherent | new tokens, type and surfaces on the same structure |
| **Rebuild** | hierarchy or flow is wrong, or the screen cannot be made accessible as built | new composition, same content and wiring; agree the plan first |

The verb in the request is a ceiling: "polish" never becomes a rebuild. If polish cannot solve the problem, say so and propose the
deeper option.

## Preservation inventory

Before editing, list what the screen does, not how it looks. Any item lost is a failure, however good the result looks.

- Routes, links and anchors (`href`, `to`, `id` targets).
- Forms: field `name`, `type`, `autocomplete`, validation, submit target, hidden fields.
- Event handlers and the data calls they make; loading and error branches.
- Test hooks (`data-testid`, roles and labels that tests query).
- Analytics: event calls, tracking attributes, third-party tags.
- Accessibility behaviour already present: labels, focus management, live regions, keyboard shortcuts.
- Content: every fact, price, date, claim and legal line. SEO: title, meta, headings, structured data.
- Feature flags, permission checks, translation keys.

Collect them mechanically **before the first edit**, keeping the values: a count of attribute names cannot show a renamed field,
link or test id.

```bash
inventory() {
  grep -rhoiE "\b(href|to|src|action|method|name|id|type|autocomplete|data-[a-z-]+)=(\"[^\"]*\"|'[^']*'|\{[^}]*\}?)|\bon[a-z]+=(\"[^\"]*\"|'[^']*'|\{[^}]*\}?)?|addEventListener\([^,)]*" "$@" | sort | uniq -c
}
inventory <files> > ../keep.before     # after the change: > ../keep.after, then diff the two and explain every line
```

For HTML, or a saved DOM from before and after, also run the script in
[the preservation recipe](../../../knowledge/implementation-recipes/redesign-preservation-audit.md)
(`read recipe:redesign-preservation-audit --full`): it names every lost link, field, id, hook, handler and heading. Neither sees
listeners added at run time, so exercise the controls in the running page. Run existing tests before the first edit so later
failures are yours to fix, and never edit a test to make a redesign pass.

## Ordered passes

Take a single dimension per pass and apply it to the entire screen. Fixing everything in one component at once hides which change helped and
produces local taste instead of a system.

| # | Pass | Check |
| --- | --- | --- |
| 0 | Floor failures | access, broken or missing states, overflow, invented or unverifiable content |
| 1 | Spacing | one scale; groups closer inside than between |
| 2 | Colour | neutrals from one ramp, one action accent, state colours, contrast |
| 3 | Icons | one set, one stroke and size; no emoji as icons |
| 4 | Copy | labels are verbs that say what happens; errors say how to fix; no invented claims |
| 5 | Type | few sizes and weights from a scale; measure; tabular numerals |
| 6 | Layout | hierarchy, alignment edges, grouping, responsive order |
| 7 | Details | radius rule, borders or shadows, focus, states, empty and error |
| 8 | Visuals | imagery, illustration, charts, decoration that earns its place |
| 9 | Motion | only where it explains a change; reduced-motion path |

Order matters: spacing and colour are cheap and reveal whether layout is really the problem. Finish as soon as the screen reads
right. Copy changes that alter meaning need the owner's approval; never reword legal or consent text.

## Keep the system

Read values from the project's tokens and components. A brand the project states (logo, named colour, font file) stays. A framework
default nobody chose is not a brand and may change; say that you changed it. Do not add a second component library, animation
library or icon set.

## Evidence

Capture the same widths and states before and after, then answer: what did the old version do better? Name anything a user could
find, read or do before that is now harder. Restore it or say why it went.

Report with the five-line close in [SKILL.md](../SKILL.md), step 5, not a second template: the verdict and passes go under
`Changed`, `Kept: links n/n, fields n/n, handlers n/n, hooks n/n` under `Verified`, and dropped items, claims to check and copy
proposals under `Open`.

## Checklist before saying done

- [ ] Triage verdict stated; depth does not exceed the request
- [ ] Inventory taken before editing and compared after
- [ ] Existing tests, types and lint pass unchanged
- [ ] Passes applied across the screen in order
- [ ] Before and after captured at the same sizes, or gap stated

## Common mistakes

- Rewriting a component and silently losing a handler, a field name or a test id.
- Redesigning a screen that only needed contrast and spacing.
- Replacing a recognised brand colour with a personal preference.
- Adding sections, stats or testimonials the old page did not have.
- Judging by the new screenshot alone, without the old one beside it.

## Related

References: [anti-slop](anti-slop.md), [critique loop](critique-loop.md), [design principles](design-principles.md),
[accessibility](accessibility.md). Patterns: [[taste-skill-redesign-audit-protocol]]
([note](../../../knowledge/design-intelligence/taste-skill.md)).
