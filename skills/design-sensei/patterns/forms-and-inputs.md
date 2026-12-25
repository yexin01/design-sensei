# Forms and inputs playbook

Design forms people can finish: the right field types, labels that stay, validation that helps and submit flows that never lose work.

`design-sensei` here is the launcher in SKILL.md: `${CLAUDE_SKILL_DIR}/scripts/design-sensei`.

## When to use / when not

- Use for sign-up, sign-in, checkout, settings, search, filters, multi-step flows and any field.
- Not for data entry grids at scale (see [tables](tables-and-data-density.md)) or marketing sections with one email field only, where the rules below still apply but layout follows [hero sections](hero-sections.md).
- Forms are operate surfaces: decoration and entrance animation get in the way.

## Pick the approach

| Situation | Approach | Notes |
| --- | --- | --- |
| Project has a form library (react-hook-form, Formik, native framework actions) | Keep it; style and restructure | Never swap libraries for a visual change |
| A few fields, one purpose | Native `form` with constraint validation | Progressive enhancement: works before script |
| Choose one of up to about 5 | Radio group or segmented control | All options visible |
| Choose one of many, searchable | Combobox from a headless primitive | Hand-built comboboxes usually fail keyboard and screen readers |
| Short fixed list | Native `select` | Best on mobile; style the closed control |
| Dates | Native `input type="date"` or a maintained picker that accepts typing | Never a calendar-only picker for birth dates |
| Long task | Multi-step with a visible step list and saved progress | One topic per step; allow going back without loss |
| Settings | Sections that save independently, or one page with a sticky unsaved-changes bar | Say which model applies |

## Structure and layout

- One column. Side-by-side only for pairs that read as one (expiry and CVC, city and postcode).
- Label above the field. Placeholder shows an example format, never the label. Help text sits between label and field.
- Width hints at the expected answer: a postcode field is short.
- Group with `fieldset` and `legend`; order as the person thinks, not as the database stores.
- Ask only what is needed; drop or defer the rest. Prefill what you know. In one flow never ask twice (WCAG 3.3.7).

```html
<label for="email">Email (required)</label>
<input id="email" name="email" type="email" autocomplete="email" inputmode="email"
       aria-describedby="email-hint" required>
<p id="email-hint">We send the receipt here.</p>
```

Correct `type`, `inputmode`, `autocomplete` and `enterkeyhint` open the right keyboard and let password managers work. Turn off
spellcheck for emails, codes and usernames. Never block paste.

## Validation and errors

1. Validate when the person leaves a field or submits, not on the first keystroke. After an error, re-check as they type so it clears at once.
2. Style invalid fields with `:user-invalid` (check Baseline) or your own touched state, so untouched fields are not red.
3. Message anatomy: what is wrong, then how to fix it, next to the field: "Card number is 16 digits; you entered 15."
4. `aria-invalid="true"` and `aria-describedby` to the message; on failed submit focus the first invalid field, or a summary with links.
5. Server errors keep every typed value. Never clear a password field's neighbours or the whole form.
6. Colour is not enough: add text and an icon.

## Submit and states

- Keep submit enabled until the request starts; then keep its width, show progress, set `aria-busy`, block duplicates. A natively
  `disabled` button drops focus: prefer `aria-disabled` while pending.
- Success is visible and announced (`role="status"`); the verb carries through: "Publish" then "Published".
- Warn before leaving with unsaved changes; autosave long text and say when it saved.
- Destructive submits need a confirm that names the object, or an undo window.
- Sign-in and recovery: allow paste, managers and passkeys; no puzzle without an alternative (WCAG 3.3.8).

## Search commands

```bash
design-sensei search "form input validation" --scope docs
design-sensei search "toggle otp confirm" --category button
design-sensei search "micro interaction" --category button,animation --reduced-motion-safe
```

## Implementation steps

1. List every field with its source, whether it is required, and its validation rule; delete fields you cannot justify.
2. Write semantic markup with labels and names; confirm it submits without script if the stack allows.
3. Add client validation that mirrors the server; the server stays the authority.
4. Build all states: rest, hover, focus, filled, disabled, read-only, invalid, pending, success, server error.
5. Style focus, error and selection from tokens; control edges 3:1; input text 16 px or larger on touch.
6. Test keyboard only, autofill, a password manager, the on-screen keyboard, long input and a failing network.

## Accessibility and performance gates

- Every control has a visible label and accessible name; groups have legends; required fields are marked in text.
- Errors are announced and focusable; status messages use a live region that exists before it changes.
- Targets 24 px minimum, 44 on touch; labels of checkboxes and radios are part of the target.
- Do not validate on each keystroke with a network call; debounce. Keep handlers light (INP).
- Reduced motion: no shaking error animations.

## Common mistakes

- Placeholder as label; a red border with no message.
- Disabled submit that gives no reason; "Invalid input".
- Two-column forms that break the tab order; custom selects that cannot be typed into.
- Clearing the form on error; rejecting spaces in card or phone numbers instead of formatting them.
- Name split into rigid first and last fields that reject real names.

## Where to read more

- References: [accessibility](../references/accessibility.md), [responsive design](../references/responsive-design.md), [component selection](../references/component-selection.md).
- Related playbooks: [states](states-empty-loading-error.md), [copy and microcopy](copy-and-microcopy.md), [microinteractions](microinteractions.md), [internationalization](internationalization-rtl-cjk.md).
- Patterns: [[react-bits-micro-spring-controls]] (license_review_required), [[astryx-button-family]].
