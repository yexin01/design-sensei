---
title: "Web Interface Guidelines: a mechanical UI review list"
kind: guide
summary: "Guide to vercel-labs/web-interface-guidelines: the review command and its sixteen rule areas, the MUST, SHOULD and NEVER rules in AGENTS.md, numbers worth checking, the conflicts with other style sources, and licence."
source_ids: [web-interface-guidelines]
pattern_ids: [url-as-state, destructive-action-undo, form-error-recovery]
updated: "2026-12-24"
---

# Web Interface Guidelines

## What it is

A compact MIT list of interface rules from Vercel Labs at the pin `434b7f9` (`web-interface-guidelines:README.md`,
`web-interface-guidelines:LICENSE`). Two forms matter: `web-interface-guidelines:command.md`, a review command that reads
files and reports findings as `file:line` grouped by file, and `web-interface-guidelines:AGENTS.md`, the same ground as
MUST, SHOULD and NEVER rules for agents writing UI. `web-interface-guidelines:install.sh` copies the command into agent
configuration folders; do not run it from the clone.

## Areas in the review command

Accessibility, focus states, forms, animation, typography, content handling, images, performance, navigation and state,
touch and interaction, safe areas, dark mode, locale, hydration safety, hover states and content and copy.

## Rules worth enforcing

- **Forms** (`web-interface-guidelines:command.md`): never block paste; keep submit enabled until the request starts, then
  show a spinner; errors sit next to fields and focus moves to the first; correct `autocomplete`, `type` and `inputmode`;
  warn before losing unsaved changes.
- **State and navigation:** filters, tabs, pagination and open panels live in the URL; navigation uses real links; destructive
  actions need confirmation or an undo window.
- **Motion:** respect `prefers-reduced-motion`; animate `transform` and `opacity`; never `transition: all`; animations are
  interruptible; anything autoplaying longer than five seconds needs a pause control.
- **Text and content:** real ellipsis and curly quotes, non-breaking spaces where needed, `tabular-nums` for figures,
  `text-wrap: balance` on headings, `min-width: 0` on flex children that truncate, designed empty states.
- **Loading:** image dimensions set, lazy loading below the fold, priority on the main image, lists over 50 items
  virtualised, no layout reads during render.
- **Platform:** `color-scheme: dark` and `theme-color` in dark mode, `Intl` formatters for dates and numbers,
  `translate="no"` for names, safe-area insets, `overscroll-behavior: contain` in modals.
- **AGENTS.md extras** (`web-interface-guidelines:AGENTS.md`): hit targets at least 24px (44px on mobile), mobile inputs at
  least 16px, never disable zoom, optimistic updates with rollback, nested radius no larger than the parent's, APCA preferred
  over WCAG 2 contrast.

## Conflicts to decide per project

- It asks for Title Case (Chicago) in headings and buttons; the Anthropic skill, Hallmark and unslop prefer sentence case.
- APCA preference: WCAG 2 ratios remain the conformance requirement in most audits, so check both if you adopt APCA.
- It is web-first and React flavoured; it says nothing about visual distinctiveness.

## Licence and use

MIT, "Copyright (c) 2025 Vercel Labs" (`web-interface-guidelines:LICENSE`). Design Sensei paraphrases it: the list is a good
floor for review, not a style guide. See `knowledge/design-intelligence/anti-slop-field-guide-2026.md` for how it sits with
the other sources.
