---
title: "Recipe: add shadcn components safely with the CLI or MCP server"
kind: recipe
summary: "Read the project configuration, search and preview registry items, add them with a dry run first, review the diff and verify, using the CLI, the MCP server or the shadcn skill."
source_ids: [shadcn-ui]
pattern_ids: [shadcn-registry-agent-install]
updated: "2026-12-24"
---

# Recipe: add shadcn components safely

## Goal

Add a component that matches the project's base library and never overwrite local work by accident.

## When to use, and when not

Projects with `components.json`. In a project using another design system, do not initialise shadcn without asking.

## Prerequisites

`shadcn` 4.24.1 (`shadcn-ui:packages/shadcn/package.json`), Node, a clean git tree.

## Steps

1. Read the configuration: `npx shadcn@latest info --json`. Note `base`, `tailwindVersion`, aliases and icon library.
2. Find the item: `npx shadcn@latest search @shadcn -q "date"`, then `npx shadcn@latest view @shadcn/calendar`.
3. Preview: `npx shadcn@latest add calendar --dry-run`, and `--diff` for files that already exist.
4. Add: `npx shadcn@latest add calendar`. Use `--overwrite` only after reading the diff.
5. Docs for the base in use: `npx shadcn@latest docs calendar`.
6. Optional MCP server for Claude Code: `npx shadcn@latest mcp init --client claude` writes `.mcp.json`; the tools
   include search, view, examples, the add command and an audit checklist.

Pin the CLI version in CI (`npx shadcn@4.24.1`) so results are repeatable. Treat a third-party registry item (`@name/item`)
as something you are installing, not as inert source: `add` applies the files, package dependencies, environment variables,
CSS and Tailwind configuration the item declares (`shadcn-ui:apps/v4/content/docs/registry/api-reference.mdx`), and
installing a dependency can run that package's install scripts (npm runs them by default). Run `add --dry-run` first, check
every dependency and environment variable it lists, then read the code, which will run in your app.

## Reduced motion

The CLI adds code only. Check each added component for movement and add `motion-reduce:` utilities where it lacks them.

## Verification checklist

- [ ] `git diff` reviewed: new dependencies, environment variables, global CSS changes, no unexpected files.
- [ ] Imports and aliases resolve; type check passes.
- [ ] Keyboard and screen reader pass for the new component.

## Upstream references

`shadcn-ui:skills/shadcn/SKILL.md`, `shadcn-ui:skills/shadcn/cli.md`, `shadcn-ui:skills/shadcn/mcp.md`.

## Licence notes

shadcn is MIT. Check the licence of every third-party registry.
