---
title: "Recipe: draw an SVG with Anime.js v5"
kind: recipe
summary: "Stroke-by-stroke SVG drawing with createDrawable and stagger, scoped to one container for cleanup, showing the finished drawing when reduced motion is requested."
source_ids: [animejs]
pattern_ids: [anime-svg-line-draw]
updated: "2026-12-24"
---

# Recipe: draw an SVG with Anime.js v5

## Goal

Draw a diagram or logo once, path by path.

## When to use, and when not

Short, meaningful drawings. CSS `stroke-dashoffset` with `pathLength="1"` is enough for a single checkmark.

## Prerequisites

`animejs` 5.1.0 (`animejs:package.json`). Stroked paths (`fill: none`) with class `draw`.

## Steps

1. `npm install animejs`.
2. Code (React; the same calls work in plain JavaScript):

```tsx
'use client'
import { useEffect, useRef } from 'react'
import { animate, createDrawable, createScope, stagger, utils } from 'animejs'

export function Diagram() {
  const root = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const scope = createScope({
      root,
      mediaQueries: { reducedMotion: '(prefers-reduced-motion: reduce)' },
    }).add((self) => {
      if (self!.matches.reducedMotion) {
        utils.set(createDrawable('.draw'), { draw: '0 1' })  // set the end state: revert() restores '0 0'
        return
      }
      animate(createDrawable('.draw'), {
        draw: ['0 0', '0 1'],
        duration: 1200,
        delay: stagger(150),
        ease: 'inOut(2)',
      })
    })
    return () => { scope.revert() }
  }, [])

  return (
    <div ref={root}>
      <svg viewBox="0 0 200 60" role="img" aria-label="Request flows from client to server">
        <path className="draw" fill="none" stroke="currentColor" strokeWidth="2" d="M10 30 H90" />
        <path className="draw" fill="none" stroke="currentColor" strokeWidth="2" d="M90 30 L80 22 M90 30 L80 38" />
        <path className="draw" fill="none" stroke="currentColor" strokeWidth="2" d="M110 10 H190 V50 H110 Z" />
      </svg>
    </div>
  )
}
```

## Reduced motion

The reduced branch sets every path to fully drawn and animates nothing. It cannot simply return: when the preference changes
during a visit, the scope reverts the drawable, and the revert leaves `stroke-dasharray` at a zero-length draw, so an early
`return` blanks the diagram (checked in Chromium with `animejs` 5.1.0 by switching the preference on a loaded page).

## Verification checklist

- [ ] With reduced motion the whole drawing is visible, both on load and after switching the preference on an open page.
- [ ] Under React strict mode double mounting the drawing still ends complete. `revert()` leaves dash attributes behind,
      so do not reuse the same SVG nodes for a static copy.
- [ ] The SVG has a text alternative.

## Upstream references

`animejs:src/svg/drawable.js`, `animejs:src/scope/scope.js`.

## Licence notes

Anime.js is MIT. The code above is original.
