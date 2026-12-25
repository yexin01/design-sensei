---
title: "Anti-slop process 2026: moves that prevent generic design"
kind: guide
summary: "Process counter-techniques to generic UI, drawn across sources: divergence before commitment, material inventory, surface modes, colour strategy, tiered gates, isolated critique, fresh-context verdicts, redesign inventory, data stress, triage and script basics."
source_ids: [impeccable, hallmark, anthropic-frontend-design, emil-skills, taste-skill, taste-skill-classics, open-design, unslop]
pattern_ids: [mirror-test-divergence, material-inventory, surface-mode-ambition, colour-strategy-first, isolated-dual-critique, fresh-context-review-verdict, redesign-preservation-inventory, rendered-page-verification]
updated: "2026-12-25"
---

# Anti-slop process

The tells are in `knowledge/design-intelligence/anti-slop-field-guide-2026.md`. Lists of banned looks only push a model to
the next default. These process moves change how the decision is made.

## Order of work

1. **Triage.** Decide the depth before designing: nothing to change, targeted fixes, restyle, or full redesign.
2. **Inventory** the material and, for redesigns, everything that must survive.
3. **Name the surface mode** and the reader's next action.
4. **Diverge,** then commit to one direction with written reasons.
5. **Choose strategy, then values** (colour, type, layout, motion).
6. **Build,** then check the rendered page with worst-case data.
7. **Review with a fresh mind,** fix once, re-check, and report what was not verified.

## Moves

### Triage: do not change a good screen

Heavy problems get a full pass; light ones get polish that keeps palette, type and layout; no problems means a short list of
optional refinements ([unslop](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/SKILL.md)).
Refinement preserves; redesign replaces (`impeccable:skill/SKILL.src.md`).

### Material inventory

List every piece of content as **real**, **pictures** or **absent**: product shots, data, quotes, logos, team, numbers.
Design for what exists. Absent items are asked for, shown as labelled placeholders, or their section is cut; never invent
metrics, testimonials or customer logos (`hallmark:skills/hallmark/references/flow.md`,
`open-design:craft/anti-ai-slop.md`, `taste-skill:skills/taste-skill/SKILL.md`).

### Surface mode

| Mode | Reader | Ambition goes into |
| --- | --- | --- |
| Persuade | decides or acts | a point of view, proof, one memorable moment |
| Experience | is inside the work | the work itself, choreography with purpose |
| Operate | finishes a task | precision, density, states, known patterns |
| Read | understands | typography, structure, navigation |

(`impeccable:skill/SKILL.src.md`.) A dashboard is not improved by landing-page boldness.

### Divergence before commitment

Produce at least three directions that differ on a **named axis** (composition, type voice, colour strategy, imagery),
not three recolourings, then choose and say why (`impeccable:skill/reference/new-work.md`,
`emil-skills:skills/prototype/SKILL.md`). Set aside the page you would make anyway
(`hallmark:skills/hallmark/references/direction.md`). Run the **mirror test**: would a similar brief in this category get
the same combination? A review of the plan, held up to the brief ahead of the code, catches the same drift
(`anthropic-frontend-design:skills/frontend-design/SKILL.md`). For a tiny change to an established system, skip this and
inherit the system.

### Colour strategy before colours

| Strategy | Accent share | Fits |
| --- | --- | --- |
| restrained | neutrals plus one accent, rarely | product UI, documents |
| committed | one saturated colour, roughly 30 to 60 percent | brand pages |
| full palette | three or four named roles | data, editorial, campaigns |
| drenched | the surface is the colour | posters, launches |

(`impeccable:skill/reference/new-work.md`; `hallmark:skills/hallmark/references/craft.md` calls them postures.) Decide light
or dark from where and how the screen is viewed, not from the category.

### Tiered gates

Three tiers prevent both sloppiness and dogma (`hallmark:skills/hallmark/references/gates.md`):

- **Floor:** honesty, access and breakage. Never waived.
- **Reflex:** default-looking choices. Allowed with a written, page-specific reason.
- **Finish:** polish. Reported, never blocking.

### Isolated critique and fresh eyes

- Run a design assessment and a mechanical assessment **separately** (two sub-agents if available), finish the judgement
  before reading the tool output, then merge. Say so if isolation was impossible (`impeccable:skill/reference/critique.md`).
- For the last check, give a reviewer only screenshots and facts, with no build history. It answers `recapture`, `rebuild`,
  `fix` or `ship` with a few ranked findings (`hallmark:skills/hallmark/references/review-finish.md`,
  `impeccable:skill/agents/impeccable-finish-reviewer.md`).
- Fix in one batch and re-capture; repeat at most once without new evidence. The thread that built a page is its weakest
  judge.

### Redesign preservation inventory

Before changing an existing page, record what must not change silently: URLs and ids, navigation labels, form fields, legal
text, the logo, links, handlers, analytics and test hooks, claims and figures (to verify, not to rewrite), and SEO elements.
Take before screenshots. Afterwards, diff against the list and ask what the old page did better
(`hallmark:skills/hallmark/references/redesign.md`,
`taste-skill-classics:skills/taste-skill-v2-experimental/SKILL.md` section 11).

### Worst-case data stress test

Keep the component and swap the data: very long and very short names, CJK and Arabic strings, emoji, unbreakable addresses
and URLs, zero, one, thousands of items, negative and missing numbers; check at 320px, the real container width, 200 percent
zoom, dark mode and right-to-left (`emil-skills:skills/break-ui/SKILL.md`). Then check loading, empty, error, populated and
edge states (`open-design:craft/state-coverage.md`). Recipe: `knowledge/implementation-recipes/worst-case-data-stress-test.md`.

### Scripts and directions: the minimum

- Set `lang` and `dir`; use `dir="auto"` for user text and `<bdi>` around names and numbers in mixed text.
- Use logical properties (`margin-inline-start`, `inset-inline-start`, `text-align: start`); mirror directional icons only,
  never logos, photos or media controls (`open-design:craft/rtl-and-bidi.md`,
  [unslop rtl](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/references/rtl.md)).
- Arabic: no letter spacing or synthetic italics, looser leading. CJK: a font drawn for the script, more leading than Latin,
  zero tracking, `word-break: keep-all` for Korean and `line-break: strict` for Japanese and Chinese
  (`open-design:craft/typography.md`,
  [unslop cjk](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/references/cjk.md)).
- Ask a native reader to review before shipping.

## Limits

The moves cost time and tokens; scale them to the job. A one-line fix needs none of them beyond not inventing content and
checking the render. None of them replaces testing with real users.
