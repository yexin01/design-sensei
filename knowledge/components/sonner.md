---
title: "Sonner"
kind: component-library
summary: "sonner 2.0.8 toasts for React: one Toaster plus a toast() function with success, error, loading, promise and custom; defaults, the live region and Alt+T hotkey, timer pausing, swipe dismissal and its blunt reduced-motion rule."
source_ids: [sonner, shadcn-ui]
pattern_ids: [sonner-toast-feedback]
updated: "2026-12-24"
---

# Sonner

A toast library for React by Emil Kowalski. MIT. Version 2.0.8, peer React 18 or 19 (`sonner:package.json`). shadcn's
`sonner` component wraps it for Radix and React Aria projects; Base UI projects there use Base UI's toast
(`shadcn-ui:skills/shadcn/SKILL.md`).

## API

Mount `<Toaster />` once and call `toast()` anywhere; `toast.success`, `info`, `warning`, `error`, `loading`, `message`,
`promise`, `custom` and `dismiss` are exported (`sonner:src/state.ts`, `sonner:src/index.tsx`).

## Defaults and behaviour

Read from `sonner:src/index.tsx`:

- lifetime 4000 ms, 3 visible toasts, position `bottom-right`;
- `loading` toasts and `duration: Infinity` never time out;
- timers pause while the stack is expanded (hover), while a pointer interacts, and while the document is hidden;
- the container is a `section` with `aria-live="polite"`, labelled "Notifications alt+T"; Alt+T is the default hotkey to
  focus it;
- swipe to dismiss with a distance threshold of 45 px or a velocity test.

## Reduced motion

`sonner:src/styles.css` sets `transition: none` and `animation: none` on toasts under `prefers-reduced-motion`. Toasts
appear and disappear instantly, which is acceptable; nothing else to configure.

## Accessibility pitfalls

- Every toast goes through the same polite region, including errors. Do not put the only report of a failed action in a
  toast; show the error inline next to the control as well.
- A 4 s toast with an action button is too short for keyboard and screen reader users. Lengthen `duration` or make the
  action available elsewhere (undo in the page).
- Render only one `<Toaster />`; two of them duplicate every toast.

## When not to use

Validation errors, confirmations that must be read, or anything needing a decision (use a dialog). On Base UI or React
Aria stacks, use the toast from that system unless you already depend on Sonner.

## Licence and reuse

MIT (`sonner:LICENSE.md`). Use the npm package.

## Related

Pattern `sonner-toast-feedback`. Recipe `toast-feedback-accessible`. Base UI's toast: `knowledge/components/base-ui.md`.
