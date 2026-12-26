---
title: "Popover menu anchored to its button with enter and exit transitions"
kind: recipe
summary: "A menu built from the popover attribute, placed with CSS anchor positioning and animated with @starting-style and allow-discrete, with light dismiss and Escape handled by the browser."
source_ids: [web-features]
pattern_ids: [popover-menu-starting-style, popover-anchor-tooltip]
updated: "2026-12-25"
---

# Popover menu anchored to its button

## Goal

A dropdown that sits under its button, flips upward if space runs out, fades in and out, closes on outside click or Escape, and needs no positioning library.

## When to use

- Menus, pickers and small disclosure panels tied to one control.
- A list of actions is a set of buttons or links, not `role="menu"`; add the ARIA menu pattern only if you implement its arrow-key behaviour yourself.
- Not for blocking questions: use a modal `dialog` (`knowledge/implementation-recipes/native-dialog-with-invoker-commands.md`).

## Prerequisites

- No packages. `popover` is Baseline newly available since 2025-01-27 (`popover`), anchor positioning since 2026-12-08 (`anchor-positioning`: Chrome 157, Firefox 162, Safari 27), `@starting-style` since 2024-08-06 (`starting-style`), `transition-behavior` since 2024-08-06. The `overlay` property is not Baseline, so in some engines the closing popover leaves the top layer before the fade ends.

## Steps

1. Connect button and panel with `popovertarget`. The browser toggles it and handles Escape and outside clicks. Escape
   puts focus back on the button; an outside click leaves focus wherever that click put it.
2. Name the button as an anchor and position the popover against it inside `@supports`; without support the popover shows centred, which is still usable.
3. Transition `opacity` and `translate` together with `display` and `overlay` using `allow-discrete`, and give the entry state in `@starting-style`.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Popover menu</title>
<style>
  body { font: 16px/1.5 system-ui, sans-serif; margin: 3rem; }
  #menu-button { anchor-name: --menu-button; }
  #menu { min-inline-size: 12rem; padding: .5rem; border: 1px solid #ccc; border-radius: 10px; list-style: none; }
  #menu button { inline-size: 100%; padding: .5rem; text-align: start; background: none; border: 0; }

  #menu {
    opacity: 0;
    translate: 0 -.5rem;
    transition: opacity .15s, translate .15s, overlay .15s allow-discrete, display .15s allow-discrete;
  }
  #menu:popover-open { opacity: 1; translate: 0 0; }
  @starting-style { #menu:popover-open { opacity: 0; translate: 0 -.5rem; } }

  @supports (position-area: block-end) {
    #menu {
      position-anchor: --menu-button;
      position-area: block-end span-inline-end;
      position-try-fallbacks: flip-block;
      margin: .25rem 0 0;
      inset: auto;
    }
  }
  @media (prefers-reduced-motion: reduce) { #menu { transition: none; translate: none; } }
</style>
</head>
<body>
  <button id="menu-button" popovertarget="menu">Options</button>
  <ul id="menu" popover>
    <li><button type="button" popovertarget="menu" popovertargetaction="hide">Rename</button></li>
    <li><button type="button" popovertarget="menu" popovertargetaction="hide">Duplicate</button></li>
    <li><button type="button" popovertarget="menu" popovertargetaction="hide">Delete</button></li>
  </ul>
</body>
</html>
```

For a tooltip, use the same anchor rules on an element with `popover="hint"` (Baseline newly available since 2026-12-14, `popover-hint`) and open it from focus and hover handlers; hint popovers do not close open `auto` popovers. Older engines treat an unknown value as `manual`, so also close it on blur and Escape yourself.

## Reduced-motion path

The media query removes the transition and the offset, so the menu appears and disappears instantly.

## Verification checklist

Lines marked (run) behaved as written when the page above ran in headless Chromium 159 on 2026-12-25; not run in Firefox
or Safari.

- [ ] Mouse and keyboard can both open and close the menu from its button.
- [ ] Escape, even from a menu item, closes it and puts focus back on the button (run).
- [ ] Clicking outside closes it without giving focus back to the button: it goes to the clicked control, or to `body`
  when the click hits nothing focusable (run).
- [ ] Near the bottom edge the menu flips above the button (run).
- [ ] Without anchor positioning the menu is still reachable and readable.

## Upstream references

web-features ids `popover`, `popover-hint`, `anchor-positioning`, `starting-style`, `transition-behavior`, `overlay`; MDN paths `Web/API/Popover_API` and `Web/CSS/CSS_anchor_positioning`.
