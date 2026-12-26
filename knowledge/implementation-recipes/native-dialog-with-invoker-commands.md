---
title: "Modal dialog with enter and exit transitions and invoker commands"
kind: recipe
summary: "A native modal dialog opened with commandfor and command, animated in and out with @starting-style and allow-discrete, with a small script fallback for browsers without invoker commands."
source_ids: [web-features]
pattern_ids: [dialog-enter-exit-discrete, invoker-commands-declarative-controls]
updated: "2026-12-25"
---

# Modal dialog with transitions and invoker commands

## Goal

A confirm dialog with a fading backdrop and a small scale-in, opened and closed by buttons without click handlers where the browser supports it.

## When to use

- Short, blocking decisions. The browser handles focus containment, the inert page behind, and Escape.
- Not for large forms or navigation; use a page or a side panel.

## Prerequisites

- No packages. `dialog` is Baseline widely available (`dialog`). Invoker commands are Baseline newly available since 2025-12-12 (`invoker-commands`: Chrome 135, Firefox 144, Safari 26.2). `closedby` for light dismiss is newly available since 2026-12-14 (`dialog-closedby`). `overlay` is not Baseline.

## Steps

1. Use `commandfor` and `command="show-modal"` or `command="close"`.
2. Add the fallback below for older engines. It only runs when the property is missing.
3. Transition the dialog and its `::backdrop` with `display` and `overlay` set to `allow-discrete`.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dialog</title>
<style>
  body { font: 16px/1.5 system-ui, sans-serif; margin: 3rem; }
  dialog { border: 1px solid transparent; /* forced colours draw it: no shadow or backdrop edge there */
    border-radius: 14px; padding: 1.5rem; max-inline-size: 24rem;
    opacity: 0; scale: .96;
    transition: opacity .2s, scale .2s, overlay .2s allow-discrete, display .2s allow-discrete; }
  dialog[open] { opacity: 1; scale: 1; }
  @starting-style { dialog[open] { opacity: 0; scale: .96; } }
  dialog::backdrop { background: rgb(0 0 0 / 0);
    transition: background-color .2s, overlay .2s allow-discrete, display .2s allow-discrete; }
  dialog[open]::backdrop { background: rgb(0 0 0 / .5); }
  @starting-style { dialog[open]::backdrop { background: rgb(0 0 0 / 0); } }
  @media (prefers-reduced-motion: reduce) { dialog, dialog::backdrop { transition: none; scale: 1; } }
</style>
</head>
<body>
  <button commandfor="confirm" command="show-modal">Delete project</button>
  <dialog id="confirm" aria-labelledby="confirm-title">
    <h2 id="confirm-title">Delete project?</h2>
    <p>This removes all files.</p>
    <button commandfor="confirm" command="close">Cancel</button>
    <button commandfor="confirm" command="close">Delete</button>
  </dialog>
  <script>
    if (!('commandForElement' in HTMLButtonElement.prototype)) {
      document.addEventListener('click', (event) => {
        const button = event.target.closest('button[commandfor]');
        if (!button) return;
        const target = document.getElementById(button.getAttribute('commandfor'));
        const command = button.getAttribute('command');
        if (command === 'show-modal') target.showModal();
        else if (command === 'close') target.close();
      });
    }
  </script>
</body>
</html>
```

To tell the two closing buttons apart, listen for the dialog's `command` event or set `value` on the buttons and read `dialog.returnValue`.

## Reduced-motion path

The media query removes the transitions and the scale, so the dialog appears instantly.

## Verification checklist

- [ ] Opening puts focus inside the dialog; closing gives it back to the trigger.
- [ ] Escape closes it.
- [ ] With the fallback path (delete the property check) buttons still work.
- [ ] The dialog has an accessible name.

## Upstream references

web-features ids `dialog`, `dialog-closedby`, `invoker-commands`, `starting-style`, `overlay`; MDN paths `Web/HTML/Element/dialog` and `Web/API/Invoker_Commands_API`.
