---
title: "Base UI"
kind: component-library
summary: "@base-ui/react 1.10.0 unstyled accessible primitives: parts and render props, CSS enter and exit with data-starting-style, Drawer with snap points, Toast with a live region and F6, async Combobox, Preview Card limits and Motion integration."
source_ids: [base-ui]
pattern_ids: [base-css-enter-exit, base-swipe-drawer, base-stacked-toasts, base-async-combobox, base-preview-card, base-form-field-validation]
updated: "2026-12-24"
---

# Base UI

Base UI is MUI's unstyled component library for React (MIT, copyright Material-UI SAS). Version 1.10.0
(`base-ui:packages/react/package.json`); peer React 17, 18 or 19. It ships behaviour, ARIA and focus management; styling is
yours. Since July 2026 it is the default base of shadcn/ui.

## Model

- One subpath per component: `import { Drawer } from '@base-ui/react/drawer'`. Parts include `Root`, `Trigger`, `Portal`,
  `Positioner`, `Popup` (`base-ui:packages/react/src/drawer/index.parts.ts`).
- Composition uses a `render` prop (an element or a function), where Radix uses `asChild`.
- Components include accordion, autocomplete, combobox, dialog, drawer, field and form, menu, navigation menu, number
  field, OTP field, popover, preview card, scroll area, select, slider, tabs, toast, toolbar and tooltip
  (`base-ui:packages/react/src`).

## Animating open and close

`data-starting-style` marks the frame to transition from and `data-ending-style` the state to leave to. The docs prefer
CSS transitions because they can be reversed midway; `data-open` and `data-closed` serve keyframe animations. Base UI
keeps a closing popup mounted until its animations end, then fires `onOpenChangeComplete(false)`
(`base-ui:docs/src/app/(docs)/react/handbook/animation/page.mdx`,
`base-ui:packages/react/src/internals/useTransitionStatus.ts`). With Motion, make the component controlled, use
`keepMounted` on `Portal` with `AnimatePresence` and pass `render={<motion.div ... />}`; include `opacity` in the exit so
Base UI can tell when it has finished (same handbook page).

## Parts worth knowing

| Component | Facts | Source |
|---|---|---|
| Drawer | `swipeDirection` (default `down`), `snapPoints` (0 to 1 is a viewport fraction, above 1 is pixels), `snapPoint` with `onSnapPointChange`, `modal` (`false` or `'trap-focus'`), `disablePointerDismissal`, `VirtualKeyboardProvider`, `SwipeArea`, indent effect. CSS variables such as `--drawer-swipe-movement-y` and `--drawer-snap-point-offset` drive the styles. | `base-ui:docs/src/app/(docs)/react/components/drawer/page.mdx`, `base-ui:packages/react/src/drawer/root/DrawerRoot.tsx` |
| Toast | `Toast.Provider` (`timeout` 5000 ms, `limit` 3), `useToastManager()` or `createToastManager()` with `add`, `update`, `close`, `promise`; `priority: 'high'` adds an assertive `role="alert"` copy. The viewport is a `region` named "Notifications" with `aria-live="polite"`, F6 moves focus into it, and timers pause on hover, focus and window blur. | `base-ui:packages/react/src/toast/provider/ToastProvider.tsx`, `base-ui:packages/react/src/toast/viewport/ToastViewport.tsx` |
| Combobox | For server search pass `filter={null}`, keep the selected item in `items`, abort stale requests and announce loading or empty states with `Combobox.Status` and `Combobox.Empty`. | `base-ui:docs/src/app/(docs)/react/components/combobox/demos/async-single/css-modules/index.tsx` |
| Field and Form | `Field.Root` (`name`, `validate`, `validationMode`, `validationDebounceTime`) with `Label`, `Control`, `Description`, `Error` (`match` a `ValidityState` key); `Form` takes server `errors` by field name and `onFormSubmit`. | `base-ui:packages/react/src/field/root/FieldRoot.tsx`, `base-ui:packages/react/src/form/Form.tsx` |
| Preview Card | A hover preview for sighted pointer users only: touch, keyboard and screen readers do not get its content, so never put unique information in it. | `base-ui:docs/src/app/(docs)/react/components/preview-card/page.mdx` |

## Reduced motion

Base UI ships no animations of its own, so there is nothing to disable inside it; your transitions need a
`prefers-reduced-motion` rule. The only check found in the library is for the drawer's virtual-keyboard scrolling
(`base-ui:packages/react/src/drawer/virtual-keyboard-provider/DrawerVirtualKeyboardProvider.tsx`).

## Pitfalls

- A closing popup stays in the DOM until every finite animation on it finishes (infinite ones are ignored;
  `base-ui:packages/react/src/internals/useAnimationsFinished.ts`), so keep exits short.
- `transform` utilities on a positioned popup can fight the positioner; scale the `Popup`, not the `Positioner`.
- The drawer needs your styles to use the swipe variables, or swiping will not move it.

## When not to use

Plain links and buttons need no library. If the project is on Radix or React Aria and works, do not switch for its own
sake. For a ready-styled system choose shadcn/ui on top or a full design system.

## Licence and reuse

MIT (`base-ui:LICENSE`). Depend on `@base-ui/react`.

## Related

Patterns `base-css-enter-exit`, `base-swipe-drawer`, `base-stacked-toasts`, `base-async-combobox`, `base-preview-card`.
Recipes `base-ui-css-enter-exit`, `base-ui-drawer-snap-points`, `toast-feedback-accessible`.
