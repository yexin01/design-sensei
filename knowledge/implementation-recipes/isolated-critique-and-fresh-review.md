---
title: "Isolated critique and fresh-context review"
kind: recipe
summary: "Original recipe for a two-assessor design critique run in separate contexts, followed by a fresh-context reviewer that sees only screenshots and facts and returns recapture, rebuild, fix or ship."
source_ids: [impeccable, hallmark]
pattern_ids: [isolated-dual-critique, fresh-context-review-verdict]
updated: "2026-12-25"
---

# Isolated critique and fresh-context review

## Goal

Stop the builder's own story from colouring the judgement. One assessor judges the design, another measures it, and a last
reviewer who never saw the build decides whether it ships. The structure follows `impeccable:skill/reference/critique.md`
and `hallmark:skills/hallmark/references/review-finish.md`; the prompts and rules below are original.

## When to use, when not to

Use it for a new page, a redesign or before a release. Skip it for a one-line fix. It costs two or three extra agent runs, so
mention that and get agreement before doing it in a metered setting.

## Prerequisites

A way to start isolated sub-agents (or separate sessions), a browser that can take screenshots, and a rendered page. No packages.

## Steps

### 1. Capture evidence

Save full-page screenshots at 390 and 1440px wide, plus one with reduced motion emulated and one with realistic long data.
Name them after the width and state. A missing or blank capture invalidates the review.

### 2. Assessor A: design judgement

Give it the screenshots, the brief and the audience. No tool output. Prompt:

```text
Judge this screen for its stated audience and job. First: could this page belong to any other product? Say what is specific.
Then: hierarchy, one primary action, grouping, copy clarity, states you can see, motion you can infer. Rank at most eight
findings P0-P3, each with where it is and what you would do. Name what must not be lost. Do not fix anything.
```

### 3. Assessor B: measurement

In a separate context give the running page and the scanner from
`knowledge/implementation-recipes/tiered-design-review.md`. Prompt:

```text
Report only measured facts: contrast pairs, console errors, failed requests, keyboard order, focus visibility, horizontal
scroll at 320px, 200 percent zoom, reduced-motion behaviour, scanner hits with file and line. No opinions about taste.
```

### 4. Merge

Read A completely before B. Merge findings; where A and B disagree, say so. If only one context was available, start the
report with "single-context review" and why. A tool hit that A judged intentional is a note, not an automatic defect.

### 5. Fix in one batch

Fix P0 and P1, then re-capture the same views.

### 6. Fresh-context verdict

Start a new reviewer that gets only the new screenshots, the brief and what must not change. Not the diff, not your
reasoning. Prompt:

```text
You did not build this. From the screenshots only, answer with one first word: recapture, rebuild, fix or ship.
Then at most eight ranked findings, one line each. A direction you would not have chosen is not a finding.
Say what must not be weakened while fixing.
```

- `recapture`: evidence is missing or wrong; recapture and stop.
- `rebuild`: the first viewport fails the idea; go back to direction.
- `fix`: apply one batch, recapture, and ask once more.
- `ship`: report remaining notes and stop.

Unattended, run one fix round. With a person watching, a second is reasonable; past that, show the remaining findings and let
them decide.

## Reduced motion

Step 1 includes a capture with `prefers-reduced-motion: reduce`, and assessor B checks that no movement remains that the page
needs to be understood.

## Verification checklist

- [ ] A did not see B's output, and the final reviewer saw no build history.
- [ ] Every finding names a place and a change.
- [ ] The report states degraded or missing isolation, and what was not tested.
- [ ] At most one unattended fix round ran.

## Upstream references

Isolation, degraded-run marker and severity levels: `impeccable:skill/reference/critique.md`. Verdict words:
`hallmark:skills/hallmark/references/review-finish.md`, `impeccable:skill/agents/impeccable-finish-reviewer.md`.

## Licence notes

Apache-2.0 (`impeccable:LICENSE`) and MIT (`hallmark:LICENSE`); only the structure is borrowed and all prompts are original.
