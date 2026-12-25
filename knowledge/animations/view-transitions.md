---
title: "View Transitions, same-document and cross-document"
kind: animation
summary: "The native View Transition API for single-page updates and the @view-transition at-rule for multi-page sites, with shared-element naming, reduced-motion handling, limits and Baseline status."
source_ids: [web-features]
pattern_ids: [same-document-view-transition, shared-element-morph-view-transition-name, cross-document-view-transition-mpa]
updated: "2026-12-24"
---

# View Transitions

## What they are

The browser captures the old state, lets you change the DOM, captures the new state and animates between the two snapshots using pseudo-elements (`::view-transition-group()`, `-old()`, `-new()`). Elements that carry a matching `view-transition-name` morph; everything else cross-fades as `root`. For separate documents the `@view-transition { navigation: auto }` at-rule does the same across a same-origin navigation.

## Status (pinned web-features data)

| Feature | web-features id | Baseline |
|---|---|---|
| Same-document `startViewTransition` | `view-transitions` | newly 2025-10-14 (Chrome 111, Firefox 144, Safari 18) |
| Cross-document `@view-transition` | `cross-document-view-transitions` | newly 2026-12-08 (Chrome 126, Firefox 162, Safari 18.2) |
| `view-transition-class` | `view-transition-class` | newly 2025-10-14 |
| `:active-view-transition` | `active-view-transition` | newly 2026-01-13 |
| Element-scoped transitions | `view-transitions-element-scoped` | not Baseline |

## Rules

- Feature-detect `document.startViewTransition` and run the update directly when it is missing.
- A `view-transition-name` must be unique among rendered elements at capture time, or the transition is skipped. Set names just before the transition and remove them after for repeated items.
- Style many similar groups with `view-transition-class`.
- The page is frozen on the snapshot while the update runs. Keep the update synchronous and fast; fetch data first, then call `startViewTransition`.
- Move focus to the new content and announce route changes yourself; the API does neither.

## Reduced motion

Skip the transition, or keep it and override the pseudo-element animations to none, inside `prefers-reduced-motion: reduce`. For documents, nest `@view-transition { navigation: none }` in the media query.

## When not to use

Frequent small updates (typing, hover), interactions the user must be able to interrupt, and very large pages where snapshot memory matters. React and framework routers have their own integration points; check the framework's documentation before calling the DOM API from a component.

## Recipes and patterns

`knowledge/implementation-recipes/native-view-transition-same-document.md` and `native-cross-document-view-transition.md` (both tested in Chromium 159). Patterns: `same-document-view-transition`, `shared-element-morph-view-transition-name`, `cross-document-view-transition-mpa`. References: MDN paths `Web/API/View_Transition_API` and `Web/CSS/@view-transition`.
