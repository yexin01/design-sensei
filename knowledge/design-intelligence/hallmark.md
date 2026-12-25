---
title: "Hallmark: material inventory, mirror test and tiered gates"
kind: guide
summary: "Guide to Nutlope/hallmark: its pre-flight and shape steps, the floor, reflex and finish gate tiers with written waivers, fresh-context reviews, the redesign preservation rules, scripts that must not be run blindly, limits and licence."
source_ids: [hallmark]
pattern_ids: [tiered-design-gates, material-inventory, mirror-test-divergence, redesign-preservation-inventory, fresh-context-review-verdict]
updated: "2026-12-24"
---

# Hallmark

## What it is

An anti-generic design skill for coding agents, MIT, version 2.0.0 at the pin `04977e1` (`hallmark:skills/hallmark/SKILL.md`,
`hallmark:skills/hallmark/LICENSE`). The skill folder holds a flow, a gate list, reference files (craft, layout, direction,
imagery, brand research, redesign, reviews), 21 named page shapes, 50 themes, a library of 755 open-licensed photos and
Node scripts (`hallmark:skills/hallmark/references/`, `hallmark:skills/hallmark/scripts/`). Design Sensei reads the
documents; it does not run any script. `install-hook.mjs` adds a hook to `.claude/settings.json` that runs the linter after
file edits (`hallmark:skills/hallmark/scripts/install-hook.mjs`).

## Flow

From `hallmark:skills/hallmark/references/flow.md`, paraphrased:

1. **Pre-flight** the project (stack, existing tokens, brand files).
2. **Ask once** for material, audience, use and tone. "Clean and modern" is not accepted as a tone.
3. **Shape.** List the material as *real*, *pictures* or *absent*, so nothing is invented. Name the page's job. Apply the
   **mirror test**: would a neighbouring prompt in the same category produce this exact combination? If so, change one
   decision and say which. Pick a signature element.
4. Choose a direction (a dealt theme or a custom one), build the hero first and have a fresh context review it, then sweep
   the whole page with the linter, judged checks and a finish review.

A brand is never themed from memory: research fetches only the public homepage and same-origin CSS over HTTPS, refuses
private addresses, and a colour recalled from memory counts as a failure (`hallmark:skills/hallmark/references/brand-truth.md`).

## Gate tiers

`hallmark:skills/hallmark/references/gates.md` sorts every check into tiers:

| Tier | Meaning | Examples |
| --- | --- | --- |
| Floor | never waivable | invented metric or logo wall, fake "sent" state, content hidden at rest, no `:focus-visible`, missing reduced-motion fallback, `transition: all`, and four declared house rules: eyebrow labels, the screen budget (about 80 words a screen), middle-dot meta strings, tracked caps labels |
| Reflex | a model default; waivable in writing | cream paper with serif and terracotta, framework default palette, identical three-column icon cards, mono as decoration, gap rhythm under 120px |
| Finish | craft detail, reported, never blocking | straight quotes, three periods for an ellipsis, unbalanced display headings |

A waiver names the gate, gives guard evidence the linter can re-derive and a reason of at least 24 characters about this page;
past three waivers the pattern is treated as a house style that belongs in a design document. Before emitting, six axes
(philosophy, hierarchy, execution, specificity, restraint, variety) are scored 1 to 5 and anything under 3 forces a revision.

The idea that carries over is the split: a short list that may never be broken, a longer list that needs a written reason,
and polish that never blocks.

## Reviews

The thread that built a page is treated as its weakest reviewer. A finish review runs in a fresh context that sees only
screenshots and facts, opens with `recapture`, `rebuild`, `fix` or `ship` and gives at most eight ranked findings
(`hallmark:skills/hallmark/references/review-finish.md`). The hero review is shorter (`ship` or `fix`, up to five)
(`hallmark:skills/hallmark/references/review-hero.md`). Fixes go in one batch, then a recapture.

## Redesign

`hallmark:skills/hallmark/references/redesign.md` keeps, by default, the content (facts, claims and figures marked for
verification), the wiring (links, forms, handlers, routes, ids, test hooks, analytics) and the files (no deletion without an
approved file plan, no edited tests), plus the brand if the user wants it kept. Depth is chosen first (full, restyle or
polish), before-screenshots are captured, and the final review also answers what the old page did better.

## Strengths, limits and licence

Strengths: honesty rules that are testable; waivers make exceptions visible; reviewing screenshots from a clean context.
Limits: many gates encode taste (the word budget of about 80 per screen and the ban on eyebrows are the authors' house
rules); numbers such as the 120px section gap suit marketing pages, not dense applications; the linter is Node code that
reads and renders your files.

Licence: MIT (`hallmark:skills/hallmark/LICENSE`, also the repository root). The licences of the individual photos and theme
preview images were not reviewed; copy none of them without checking. This note paraphrases.

## Design Sensei use

Take the material inventory, the mirror test, the tier split, fresh-context review and the redesign preservation list. Do not
run upstream scripts or install its hook without the user's explicit request.
