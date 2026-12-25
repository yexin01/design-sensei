---
title: "Material inventory, surface mode and divergent direction"
kind: recipe
summary: "Original recipe for the start of a design task: list material as real, pictures or absent, name the surface mode, diverge into three directions on named axes, run the mirror test and record the choice."
source_ids: [hallmark, impeccable, anthropic-frontend-design, emil-skills]
pattern_ids: [material-inventory, mirror-test-divergence, surface-mode-ambition]
updated: "2026-12-24"
---

# Material inventory and direction

## Goal

Decide what the page is made of and what it is for before choosing a look. It borrows the material and mirror-test idea from
`hallmark:skills/hallmark/references/flow.md`, the surface modes from `impeccable:skill/SKILL.src.md` and the divergence rule
from `emil-skills:skills/prototype/SKILL.md`; the template is original.

## When to use, when not to

Use it for new pages and full redesigns. Skip it when extending an established design system: inherit that system and only
resolve the new content and states.

## Prerequisites

The brief, any existing `DESIGN.md` or brand file, and the project's content sources. No packages.

## Steps

### 1. Inventory the material

```yaml
material:
  real:     [product screenshots (3), pricing table, 2 customer quotes with names and permission]
  pictures: [team photo: low resolution, usable at small size]
  absent:   [customer logos, usage numbers, case study]
rules:
  - never invent anything under absent
  - a section that needs absent material is cut, or shows a labelled placeholder such as [clinic count]
```

Ask one question covering every absent item that the design needs, plus audience, use and tone. Refuse vague tone words
such as "clean" or "modern" as answers; ask what the product should feel like and what it must not.

### 2. Name the surface mode

| Mode | The reader | Put ambition into |
| --- | --- | --- |
| persuade | decides or acts | a point of view, proof, one memorable moment |
| experience | is inside the work | the work and its choreography |
| operate | finishes a task | precision, states, density, familiar patterns |
| read | understands | type, structure, navigation |

Write one line: "operate: a dispatcher assigns jobs on a wide screen during a night shift". That sentence also settles light
or dark better than the category does.

### 3. Diverge on named axes

Sketch three directions, in words and an ASCII wireframe each. Each must differ on a different named axis.

```text
A  axis: composition  | real product screen fills the first viewport, copy in a narrow rail
B  axis: type voice   | the headline is the image; one serif, very large, data below in a table
C  axis: material     | the trade's own object (a schedule board) becomes the layout
```

If the product category alone would produce one of them, replace it. Three colour variants of one layout are not divergence.

### 4. Mirror test

For each direction ask: would a similar brief in this category get the same combination of layout, face, palette and
signature? If yes, change one decision and say which. Then check it is not merely the obvious opposite.

### 5. Choose and record

Pick one with two reasons tied to the audience and material. Record it in the task notes or `DESIGN.md`:

```text
Mode: operate. Direction C: the schedule board is the layout. Signature: the coloured shift lane.
Rejected: A (copies the category), B (slow to scan). Absent: logos, numbers (none shown).
```

Ask the user to confirm before a large build.

## Reduced motion

No motion is produced here. If the chosen direction relies on movement to explain something, write its static equivalent now.

## Verification checklist

- [ ] Every number, quote, logo and name in the design appears under `real`.
- [ ] The mode sentence names who, where and what they do next.
- [ ] The three directions differ on three different axes.
- [ ] The mirror test answer is written down with the change made.

## Upstream references

`hallmark:skills/hallmark/references/flow.md`, `impeccable:skill/reference/new-work.md`,
`anthropic-frontend-design:skills/frontend-design/SKILL.md` (two-pass plan and review),
`emil-skills:skills/prototype/SKILL.md`.

## Licence notes

MIT (`hallmark:LICENSE`, `emil-skills:LICENSE`), Apache-2.0 (`impeccable:LICENSE`,
`anthropic-frontend-design:skills/frontend-design/LICENSE.txt`). Ideas only; the template and wording are original.
