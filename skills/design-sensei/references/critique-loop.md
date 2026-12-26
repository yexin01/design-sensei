# Critique loop

How to judge your own interface: tiered gates, a capture-critique-revise loop with an end, a fresh-context verdict, a worst-case
data stress test, and what the closing report may claim.

## When to load this

Load it at step 5, and for any "review this" or "why does this look off" request. In a review-only request, report and change
nothing. The scored ten-category rubric and browser procedure live in [design QA](design-qa.md); this file is the loop around it.

## Gates

| Tier | Rule | Examples |
| --- | --- | --- |
| **Floor** | unwaivable; a failure blocks "done" | keyboard reachable and visible focus; 4.5:1 text; 3:1 for the focus indicator and for what identifies a control or its state; accessible names; reduced-motion path; zoom not blocked; no invented metrics, quotes or logos; links, forms and handlers still work; LCP element not lazy or hidden; media space reserved; GPU effects have a static layer; empty, loading, error, long-text and 320 px states hold; licence class respected |
| **Reflex** | a default; fix it or waive it with a one-line reason | [anti-slop](anti-slop.md) tells; more than one action accent; mixed radius rules; a second component, token or animation system; a new dependency; motion without a purpose |
| **Finish** | advisory; report, do not block | optical alignment; tabular numerals; balanced headings; themed selection, caret and scrollbars; consistent quotes and ellipses |

A waiver states the gate and the reason tied to this brief ("two radius values: status chips are round so they do not read as
buttons"). A reason that
would fit any project is not a reason. Floor items cannot be waived; if the user insists on one, say what breaks and for whom.

## Capture

Use a browser tool if the session has one. Scroll to the end and back, so that what fades in on scroll is there, and let fonts and
animations settle. Then capture:

1. 375 and 1280 px full page (768 and 1920 before finishing).
2. The states you built: hover, focus, open menu or dialog, empty, loading, error.
3. Reduced motion at 375 and 1280; dark scheme if it exists.
4. Console and failed requests.

Also run the audit below at 375 and 1280. Stop any server you started once the captures are done.

Without a browser, read the code for the same items and say the visual half is **not verified**. Do not describe how it looks.

### Run the browser audit

[scripts/browser-audit.js](../scripts/browser-audit.js) runs inside the page and returns JSON. Its `summary` counts are measured evidence
for the Floor: horizontal overflow, low contrast, small tap targets, missing alt, missing focus style, heading order, unnamed
controls and animations that move. A `null` count means that check failed, so it is **not verified**; so is everything under
`unverified` (`transparent for now` is text that had not faded in: scroll through and run it again). It is a long file of code: do not
open or paste it, let the tool load it by its full path.

- Playwright script: `await page.evaluate(fs.readFileSync(path, "utf8"))`.
- Playwright MCP, the tool that runs code:

```js
async (page) => {
  const tag = await page.addScriptTag({ path, type: "text/plain" }); // loads the text, runs nothing
  const source = await tag.evaluate((el) => { const s = el.textContent; el.remove(); return s; });
  return page.evaluate(source);
}
```

- Chrome DevTools MCP: `evaluate_script` with `sourcePath` and `format: "script"`. It reads files of its workspace only: copy the
  file into the project first and delete the copy afterwards.
- Another tool that evaluates a file or an expression: give it the file as it is; it is one expression that yields a promise.

## Critique

Look at the screenshots **before** rereading your code, so intent does not fill the gaps the screen leaves. In this order:

1. **Five seconds:** what is this, what should I do? Blur the image: are focal element and primary action still first?
2. **Brief:** is each decision visible? Name the ones that drifted.
3. **Sameness** (new persuade and experience pages): would this screenshot pass for a competitor's page? Name one choice a
   stranger could not predict.
4. **Structure:** grouping by space, alignment edges, rhythm, line length, orphaned items, empty halves.
5. **States and widths:** clipping, overflow, awkward 768, overlapping sticky bars.
6. **Details:** the Finish tier.

Write findings as `location: problem → change`, ranked by cost to the user. Batch the fixes, apply them once, recapture the same
views and check each fix in its screenshot. Verify that nothing else moved.

## Stop condition

Stop when all of these hold, or after **three rounds**:

- no Floor failure;
- every Reflex finding is fixed or waived with a reason;
- on a new persuade or experience page, you can name one choice a stranger could not predict from the category (if not, change
  structure, type or imagery: tidying will not help). Operate and read screens, and work inside an existing system, are meant to
  be predictable;
- the last round produced only Finish items.

After three rounds, stop and report what remains. A further round that resolves nothing is churn: the problem is usually the
direction, so say that and propose going back to step 2.

## Fresh-context reviewer

The author cannot see their own assumptions. Give a reviewer (the `design-reviewer` agent, `/design-sensei:review`, or a new
session) only the brief, the screenshots, the file list and the measured numbers. Leave out your reasoning, what you tried and what
you are proud of. Ask for:

1. A first line with one verdict: **ship** (nothing blocking), **fix** (listed findings, direction holds), **rebuild** (the first
   screen or the direction fails) or **recapture** (a screenshot is missing or wrong).
2. At most **8 findings**, ranked, one line each: gate or defect, location, change.
3. No edits.

The cap forces ranking; twenty findings hide the three that matter. Treat the verdict as evidence: fix what you agree with, say why
you disagree with the rest. One fix round, then one re-check of the same findings. With no separate context or no screenshots,
run the critique yourself and label it self-review.

## Stress test with worst-case data

Demo data is chosen to look good. Replace it at the data boundary (fixture, props, mock), not by editing markup, with values a real
user could produce or the schema allows. Put the demo data back afterwards. A review changes no file: feed the values in from the
browser (answer the request yourself, or edit the text in the open page), or read the code for what would break.

| Value | Try |
| --- | --- |
| Names, titles | very long, very short (two letters), no spaces (email, URL, hash), apostrophes and accents |
| Missing | no avatar, no description, optional fields all empty |
| Counts | 0, 1 ("1 members" is a bug), 1,000,000, negative, very large currency |
| Lists | empty, one item, several hundred |
| Scripts | German or Finnish length (about 35% longer is a fair stress), Arabic or Hebrew with `dir="rtl"`, CJK without spaces |
| Media | broken image, portrait where landscape expected, huge file |
| Conditions | slow network, request error, offline, expired session |
| Settings | 200% zoom, user text spacing, forced colours, 320 px |

Fix with `min-width: 0` on flex children, `overflow-wrap: anywhere` for unbreakable strings, `tabular-nums`, reserved space, and
clamped lines only with a way to read the rest (`-webkit-line-clamp` with `display: -webkit-box; -webkit-box-orient: vertical;
overflow: hidden`). Details: [states](../patterns/states-empty-loading-error.md).

## Closing report

Use the report block in [SKILL.md](../SKILL.md), step 5. Only list as verified what you ran or saw. A clean `design-sensei eval` verifies source patterns, not appearance, contrast or
behaviour. Avoid "beautiful", "polished" or "premium": name the checkable change instead.

## Checklist before saying done

- [ ] Floor checked item by item; unverified items listed
- [ ] Screenshots judged before code; fixes recaptured
- [ ] Loop ended by the stop condition, not by fatigue
- [ ] Reviewer verdict recorded, or self-review labelled
- [ ] Worst-case data tried or listed as not done

## Common mistakes

- Reviewing code and calling it a visual review.
- Fixing one finding at a time and recapturing forever.
- Giving the reviewer your rationale, which buys agreement.
- Reporting a check as passed because nothing looked wrong in one screenshot.
- Stress testing with nonsense strings no user would type.

## Related

References: [design QA](design-qa.md), [anti-slop](anti-slop.md), [redesign](redesign.md), [accessibility](accessibility.md),
[performance](performance.md). Patterns: [[taste-skill-redesign-audit-protocol]], [[webgl-effect-fallback-and-reduced-motion]].
