---
title: "Recipe: add shadcn components safely with the CLI or MCP server"
kind: recipe
summary: "Read the project configuration, search and preview registry items, add them with a dry run first, review the diff and verify, using the CLI, the MCP server or the shadcn skill."
source_ids: [shadcn-ui]
pattern_ids: [shadcn-registry-agent-install]
updated: "2026-12-25"
---

# Recipe: add shadcn components safely

## Goal

Add a component that matches the project's base library and never overwrite local work by accident.

## When to use, and when not

Projects with `components.json`. In a project using another design system, do not initialise shadcn without asking.

## Prerequisites

`shadcn` 4.24.1 (`shadcn-ui:packages/shadcn/package.json`), Node, a clean git tree, and network access to
`ui.shadcn.com`: without it even `info --json` failed.

## Steps

1. Read the configuration: `npx shadcn@latest info --json`. Note `base`, `tailwindVersion`, aliases and icon library.
2. Find the item: `npx shadcn@latest search @shadcn -q "date"`, then `npx shadcn@latest view @shadcn/calendar`.
3. Preview: `npx shadcn@latest add calendar --dry-run`, and `--diff` for files that already exist.
4. Add: `npx shadcn@latest add calendar`. Use `--overwrite` only after reading the diff. For a file that exists,
   `add` asks first; with no answer it keeps your file and still exits 0, so check the result rather than the exit code.
5. Docs for the base in use: `npx shadcn@latest docs calendar`.
6. Optionally, add the MCP server to Claude Code: `npx shadcn@latest mcp init --client claude` writes `.mcp.json`; the tools
   include search, view, examples, the add command and an audit checklist. It also adds `shadcn` to your dev
   dependencies, and the written config runs `shadcn@latest`: edit it to a fixed version.

Pin the CLI version in CI (`npx shadcn@4.24.1`) so results are repeatable. Treat a third-party registry item
(`@name/item`) like a new dependency, not as inert source: `add` applies the files, npm packages, environment variables,
CSS and Tailwind configuration the item declares (`shadcn-ui:apps/v4/content/docs/registry/api-reference.mdx`), package
install scripts run when dependencies are installed (npm runs them by default), and an item can write files outside your
components folder and append variables to `.env.local`. Run `add --dry-run` first, read the file, dependency and
environment variable lists and the files themselves (`--view`), then add.

## Reduced motion

The CLI adds code only. Check each added component for movement and add `motion-reduce:` utilities where it lacks them.

## Verification checklist

- [ ] `git status` and `git diff` reviewed: new dependencies, environment variables, global CSS changes, no unexpected
      files (new files are untracked, so `git diff` alone misses them). Check `.env.local`, which git usually ignores.
- [ ] Imports and aliases resolve; type check passes.
- [ ] Keyboard and screen reader pass for the new component.

Run on 2026-12-25 with the published `shadcn` 4.24.1 against a small local stand-in registry: `info --json`, `view`,
`add` with `--dry-run`, `--diff` and `--overwrite`, an item with an npm dependency, a variable and a file outside the
components folder, `mcp init --client claude` and the MCP tool list. Not verified: anything served by `ui.shadcn.com`
(`search @shadcn`, `view`, `docs` and `add calendar`), type check and screen reader pass.

## Upstream references

`shadcn-ui:skills/shadcn/SKILL.md`, `shadcn-ui:skills/shadcn/cli.md`, `shadcn-ui:skills/shadcn/mcp.md`.

## Licence notes

shadcn is MIT. Check the licence of every third-party registry.
