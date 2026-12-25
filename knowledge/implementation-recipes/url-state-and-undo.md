---
title: "URL as state and undo for destructive actions"
kind: recipe
summary: "Original vanilla TypeScript for keeping filters, sort and tabs in the URL with back-button support, and for delaying a destructive action so the user can undo it, with accessibility notes."
source_ids: [web-interface-guidelines, ibelick-skills]
pattern_ids: [url-as-state, destructive-action-undo]
updated: "2026-12-24"
---

# URL as state and undo

## Goal

Views should survive reload, sharing and the back button, and destructive actions should be recoverable. The rules come from
`web-interface-guidelines:command.md` and `ibelick-skills:skills/baseline-ui/SKILL.md`; the code is original.

## When to use, when not to

Put filters, sort, search, tabs, pagination and open detail panels in the URL. Keep secrets, personal data and half-typed
drafts out of it. Use undo for cheap, reversible deletes; use a confirmation dialog when the action cannot be undone
(payments, account deletion, sending mail).

## Prerequisites

A browser with the History API. In a router framework use its search-parameter API instead. No packages.

## Steps

### 1. Parse with defaults, serialise without them

```ts
export type View = { q: string; sort: "newest" | "name"; page: number };
const DEFAULT: View = { q: "", sort: "newest", page: 1 };

export function parseView(search: string): View {
  const p = new URLSearchParams(search);
  const page = Number(p.get("page"));
  return {
    q: p.get("q") ?? DEFAULT.q,
    sort: p.get("sort") === "name" ? "name" : DEFAULT.sort,
    page: Number.isInteger(page) && page > 0 ? page : DEFAULT.page,
  };
}

export function toSearch(view: View): string {
  const p = new URLSearchParams();
  if (view.q) p.set("q", view.q);
  if (view.sort !== DEFAULT.sort) p.set("sort", view.sort);
  if (view.page !== DEFAULT.page) p.set("page", String(view.page));
  const s = p.toString();
  return s ? `?${s}` : "";
}
```

### 2. Sync with history

```ts
export function bindView(render: (v: View) => void) {
  const apply = () => render(parseView(location.search));
  addEventListener("popstate", apply);
  apply();
  return (next: View, typing = false) => {
    // Replace while typing so the back button does not step through every keystroke.
    history[typing ? "replaceState" : "pushState"](null, "", location.pathname + toSearch(next));
    apply();
  };
}
```

Use real `<a href>` links for tabs and pages so they can be opened in a new tab.

### 3. Delete with an undo window

```ts
export function deferredAction(commit: () => Promise<void>, ms = 8000) {
  let done = false;
  let resolve!: (result: "committed" | "undone") => void;
  let reject!: (error: unknown) => void;
  const finished = new Promise<"committed" | "undone">((ok, fail) => {
    resolve = ok;
    reject = fail;
  });
  const timer = setTimeout(() => {
    done = true;
    commit().then(() => resolve("committed"), reject);
  }, ms);
  const undo = () => {
    if (done) return false;
    done = true;
    clearTimeout(timer);
    resolve("undone");
    return true;
  };
  return { undo, finished };
}
```

Remove the item from the list at once, show a message with an Undo button, and restore the item if `undo()` returns true or
`commit` rejects. Prefer a server-side soft delete with a restore endpoint: a delayed client call is lost if the page closes.

### 4. Announce it

Put the message in a `role="status"` region that already exists in the page, keep the Undo button reachable by keyboard, and
do not let it disappear before it can be reached (pause the timer while it is focused or hovered).

## Reduced motion

The toast may fade; do not slide it under `prefers-reduced-motion: reduce`. Its text must not depend on animation.

## Verification checklist

- [ ] Reload and share restore the same view; back and forward work.
- [ ] Invalid parameters fall back to defaults without errors.
- [ ] No secret or personal data appears in the URL.
- [ ] Undo restores the item; a failed commit restores it and says why.
- [ ] Keyboard and screen reader users can reach Undo in time.

## Upstream references

`web-interface-guidelines:command.md` (Navigation and State), `web-interface-guidelines:AGENTS.md`,
`ibelick-skills:skills/baseline-ui/SKILL.md`.

## Licence notes

MIT (`web-interface-guidelines:LICENSE`, `ibelick-skills:LICENSE`); rules paraphrased, code original.
