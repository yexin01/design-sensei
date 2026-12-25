# Copy and microcopy playbook

Words are part of the design: labels, buttons, headings, empty states and errors that say exactly what happens, in the person's language.

`design-sensei` here is the launcher in SKILL.md: `${CLAUDE_SKILL_DIR}/scripts/design-sensei`.

## When to use / when not

- Use whenever an interface adds or changes visible text, or a design looks generic partly because its words are.
- Not for long-form marketing or content writing as the main task; propose copy, and let the owner decide.
- Never invent facts, numbers, quotes, guarantees or legal text. Never reword consent, terms or disclaimers without approval. In a redesign, list every changed line, before and after.

## Principles

1. Write what the person needs to decide or do next, in their words, not the system's ("notifications", not "webhook subscriptions").
2. One job per string. A heading names, a button acts, help text explains.
3. Specific beats clever: "Export 24 invoices as CSV" over "Download".
4. Sentence case unless the brand has another rule, applied everywhere.
5. No hype verbs (supercharge, unlock, elevate), no exclamation by default, no greeting as a screen title.
6. Test the swap: if the headline fits a competitor unchanged, it says nothing about this product.

## Verb continuity

Use one name for an action from button to confirmation, so people recognise that it ran.

| Step | Text |
| --- | --- |
| Button | Publish |
| Confirm | Publish "Autumn menu"? |
| Pending | Publishing... |
| Success | Published |
| Undo | Unpublish |
| Error | Couldn't publish. Check your connection and try again. |

Use the typographic ellipsis character in real interfaces. Destructive confirmations name the object and the consequence: "Delete
3 projects? Their files are removed and this can't be undone." The confirm button repeats the verb ("Delete 3 projects"), not "Yes".

## Error messages

Anatomy: what happened, why if known and useful, what to do now; keep what they typed.

| Weak | Better |
| --- | --- |
| Invalid input | Enter a date after today. |
| Error 500 | We couldn't save this. Your text is still here. Try again, or copy it. |
| Upload failed | "photo.heic" is 14 MB. The limit is 10 MB. |

No apologies stacked on apologies, no blame, no jargon or codes without a human sentence; put the id small for support.

## Placeholder and sample content

- No lorem ipsum, "Your headline here" or "Jane Doe" left in delivered UI.
- Where material is absent, show an honestly labelled slot ("Add a customer quote") or remove the section.
- Sample data in a demo is plausible, varied and marked as sample.
- Placeholder attributes show format examples, never replace labels.

## Small things

- Real quotes, apostrophes, dashes and ellipsis; non-breaking space between number and unit ("10 MB").
- Plurals handled by the locale's rules, not "item(s)".
- Links describe their destination; no bare "click here" or "learn more" where several appear.
- Toggle labels name the thing, not the state ("Email updates", not "Turn on email updates").
- Loading says what is loading when more than a moment.

## Search commands

```bash
design-sensei search "editorial tone microcopy" --scope docs
design-sensei search "taste copy anti generic" --scope all --limit 5
```

## Implementation steps

1. Collect the strings on the screen (grep the files, include `aria-label`, `alt`, titles, toasts, errors).
2. List the person's task and nouns in their language; fix vocabulary so one thing has one name.
3. Rewrite headings and buttons first; then errors and empty states; then helper text.
4. Keep strings translatable: full sentences, no concatenation, room for 35% growth ([internationalization](internationalization-rtl-cjk.md)).
5. Present a before and after table for approval where meaning changes.

## Accessibility and performance gates

- Accessible name contains the visible label.
- Status changes are announced once; error text is linked to its field.
- Plain language for instructions; avoid idioms that translate poorly.
- Do not put text in images.

## Common mistakes

- "Submit", "Get started", "Learn more" everywhere.
- "Publish" button that produces a "Success!" toast about something else.
- Apologetic, vague errors; jargon from the database in the UI.
- Three-part slogans and "not just X, it's Y".
- Silently rewriting the owner's claims.

## Where to read more

- References: [anti-slop](../references/anti-slop.md), [redesign](../references/redesign.md), [accessibility](../references/accessibility.md).
- Related playbooks: [forms](forms-and-inputs.md), [states](states-empty-loading-error.md), [internationalization](internationalization-rtl-cjk.md).
- Patterns: [[taste-skill-anti-generic-ui-checklist]].
