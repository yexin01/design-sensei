---
title: "Anthropic frontend-design skill: distinctive work and current tells"
kind: guide
summary: "Guide to the frontend-design skill in anthropics/skills: grounding design in the subject, the default clusters it warns about, the two-pass plan and self-critique, writing rules, quality floor, limits, and its per-skill Apache-2.0 licence."
source_ids: [anthropic-frontend-design]
pattern_ids: [mirror-test-divergence, material-inventory]
updated: "2026-12-25"
---

# frontend-design (Anthropic)

## What it is

A single short skill, 71 lines at the pin `719bc4d` of `anthropics/skills`
(`anthropic-frontend-design:skills/frontend-design/SKILL.md`). It asks the agent to work like a studio lead whose client has
rejected templated proposals. The licence sits in that folder (`anthropic-frontend-design:skills/frontend-design/LICENSE.txt`,
Apache-2.0); the repository has no root licence file, so treat other skills in the repository as separately licensed and
unreviewed.

## Principles (paraphrased)

- Ground the design in the subject. Decide one concrete subject, audience and job where the brief leaves them open.
- Lead the page with something only this subject could show. It names the stock alternative: an oversized statistic with its
  caption, supporting figures and a gradient accent.
- One or two type families, chosen deliberately; a clear scale; line length under 80 characters.
- Structure is information: borders, numbering, dividers and labels must encode something real. Number only real sequences.
- Motion that the user did not trigger is used sparingly, ideally one orchestrated moment. Fade-and-slide on every section
  and hover on every card read as generated.
- Where the brief states a preference, it overrides these.

## The clusters it names

Five looks it says AI output converges on:

1. warm cream background (near `#F4F1EA`), high-contrast serif, terracotta accent (near `#D97757`, which the skill notes is
   Anthropic's own accent);
2. near-black with one accent in vermilion or a sharp acid green;
3. a newspaper-like page: thin rules, square corners, tight columns;
4. a SaaS card kit: identical rounded cards, one radius, a faint shadow, gradient washes;
5. template chrome: tracked uppercase eyebrows, middle-dot meta strings, a word followed by a dash fragment, off-black
   backgrounds, tiny mono labels and arrows on links.

It also lists accenting one word in a headline, all-caps labels and unnecessary labels above content as the most common
typographic tells.

## Method

Plan in two passes. First a token plan (4 to 6 hex colours, type roles, a layout in prose with ASCII wireframes, principles),
then the plan is checked for fit with the brief: would you arrive somewhere similar for a similar prompt? Revise before building.
While building, watch CSS specificity, spend boldness in one place and remove one accessory at the end. The quality floor is
responsive layout, a focus indicator you can see and respect for reduced motion. Writing: the user's point of view, active voice, the same verb for an
action all the way through, errors that explain without apology, empty screens that invite action, sentence case.

## Limits

It is short and opinionated: no checklist to run, no detector, no framework guidance, and the cluster list is a dated
observation that will move. Its advice targets one-off pages more than product UI.

## Licence

Apache-2.0 per `anthropic-frontend-design:skills/frontend-design/LICENSE.txt`. Design Sensei's licence tooling only reads a
root licence file, so the catalog records this source as unverified and license-specific; this note paraphrases and copies
no text.

## Design Sensei use

The subject-first and two-pass method informs the direction step; the clusters feed
`knowledge/design-intelligence/anti-slop-field-guide-2026.md`, where they are compared with the other sources.
