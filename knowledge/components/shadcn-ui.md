---
title: "shadcn/ui"
kind: component-library
summary: "shadcn 4.24.1: copy-in components with Base UI as the default base since July 2026, the CLI, MCP server and official skills, the Base registry's drawer, command, chart, sidebar and toast, and the review each added file still needs."
source_ids: [shadcn-ui]
pattern_ids: [shadcn-registry-agent-install, shadcn-command-palette, shadcn-app-sidebar, shadcn-themed-charts]
updated: "2026-12-24"
---

# shadcn/ui

shadcn/ui is not an installed component library. The CLI copies component source into your project, and you own it after
that. MIT, copyright shadcn. CLI package `shadcn` 4.24.1 (`shadcn-ui:packages/shadcn/package.json`).

## Bases

`init --base` accepts `base` (Base UI), `radix`, `aria` (React Aria) or `ui-sdk` (`shadcn-ui:skills/shadcn/cli.md`). Since
July 2026 new projects default to Base UI; existing Radix projects are still supported
(`shadcn-ui:apps/v4/content/docs/changelog/2026-07-base-ui-default.mdx`). The base changes APIs: Base UI and UI SDK use a
`render` prop where Radix uses `asChild`, and the toast differs. Read the project's `base` with `npx shadcn@latest info`
before writing code (`shadcn-ui:skills/shadcn/SKILL.md`, `shadcn-ui:skills/shadcn/rules/base-vs-radix.md`).

Two recent changes matter when reading older code: components import `cn` from the `cn` package rather than
`@/lib/utils` (September 2026, `shadcn-ui:apps/v4/content/docs/changelog/2026-09-cn.mdx`), and Base projects get a Base UI
`toast` component (`toast.add()`), while Radix and React Aria projects use `sonner`
(`shadcn-ui:skills/shadcn/SKILL.md`).

## Agent tooling

| Tool | How | Source |
|---|---|---|
| CLI | `add` (with `--dry-run`, `--diff`, `--view`), `search`, `view`, `docs`, `info --json` | `shadcn-ui:skills/shadcn/cli.md` |
| MCP server | `npx shadcn@latest mcp init --client claude` writes `.mcp.json`; tools list, search, view, give examples and the add command, plus an audit checklist | `shadcn-ui:skills/shadcn/mcp.md`, `shadcn-ui:packages/shadcn/src/mcp/index.ts` |
| Skill | `npx skills add shadcn/ui` | `shadcn-ui:apps/v4/content/docs/(root)/skills.mdx` |

The skill's rules that agents break most: compose existing components, use semantic colour tokens, `gap-*` instead of
`space-y-*`, give every Dialog, Sheet and Drawer a title, and never guess a registry name
(`shadcn-ui:skills/shadcn/SKILL.md`). Registry items are third-party code: read every added file before committing.

## Selected components in the Base registry

| Component | Built on | Facts |
|---|---|---|
| `drawer` | `@base-ui/react/drawer` | Default `swipeDirection` `down`; `snapPoints` supported; transitions use `data-starting-style` and `data-ending-style` (`shadcn-ui:apps/v4/registry/bases/base/ui/drawer.tsx`). |
| `command` | `cmdk` | Palette primitive, placed inside `Dialog` (`shadcn-ui:apps/v4/registry/bases/base/ui/command.tsx`). |
| `chart` | Recharts 3.8.0 | `ChartContainer config` turns each key into `--color-<key>` (`shadcn-ui:apps/v4/registry/bases/base/ui/chart.tsx`). Pass `accessibilityLayer` to the chart for keyboard and screen reader support (`shadcn-ui:apps/v4/content/docs/components/base/chart.mdx`). |
| `sidebar` | Sheet on mobile | Cmd or Ctrl plus B toggles; open state stored in a `sidebar_state` cookie for 7 days (`shadcn-ui:apps/v4/registry/bases/base/ui/sidebar.tsx`). |
| `toast` | `@base-ui/react/toast` | `ToastPrimitive.createToastManager()` (`shadcn-ui:apps/v4/registry/bases/base/ui/toast.tsx`). |

## Reduced motion

In the Base registry's `ui/` folder only one file uses `motion-reduce` or `prefers-reduced-motion`; the drawer and most
overlays animate regardless. Add a `motion-reduce:transition-none` utility or a media query where movement is large, and
check the CSS generated for your style.

## When not to use

A project that already has a mature component library should not gain a second one. If the team cannot maintain copied
code (security fixes are manual, apply with `--diff`), prefer a versioned package such as Base UI alone or Astryx.

## Licence and reuse

MIT (`shadcn-ui:LICENSE.md`): the code you copy into your project keeps the notice requirement. Third-party registries have
their own licences; check each before adding.

## Related

Patterns `shadcn-registry-agent-install`, `shadcn-command-palette`, `shadcn-app-sidebar`, `shadcn-themed-charts`. Recipes
`shadcn-cli-mcp-agent-install`, `shadcn-command-palette`.
