---
title: "URL as state and undo for destructive actions"
kind: recipe
summary: "Original vanilla TypeScript for keeping filters, sort and tabs in the URL with back-button support, and for delaying a destructive action so the user can undo it, with accessibility notes."
source_ids: [web-interface-guidelines, ibelick-skills]
pattern_ids: [url-as-state, destructive-action-undo]
updated: "2026-12-25"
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
  const go = (next: View, typing = false) => {
    const url = location.pathname + toSearch(next) + location.hash;
    // Replace while typing, and when nothing changed, so Back does not step through keystrokes or repeats.
    const same = url === location.pathname + location.search + location.hash;
    history[typing || same ? "replaceState" : "pushState"](null, "", url);
    apply();
  };
  // Call go.stop() when the view is removed, or every remount adds another listener.
  return Object.assign(go, { stop: () => removeEventListener("popstate", apply) });
}
```

Use real `<a href>` links for tabs and pages so they can be opened in a new tab. `toSearch` writes only the view's
parameters, so others on the address are dropped at the first change. Browsers can limit how often history is
rewritten: debounce the typing path (not tested here).

### 3. Delete with an undo window

```ts
export function deferredAction(commit: () => Promise<void>, ms = 8000) {
  let done = false;
  let left = ms;
  let started = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let resolve!: (result: "committed" | "undone") => void;
  let reject!: (error: unknown) => void;
  const finished = new Promise<"committed" | "undone">((ok, fail) => {
    resolve = ok;
    reject = fail;
  });
  const run = () => {
    done = true;
    // then(commit) also turns a synchronous throw into a rejection.
    Promise.resolve().then(commit).then(() => resolve("committed"), reject);
  };
  const resume = () => {
    if (done || timer !== undefined) return;
    started = Date.now();
    timer = setTimeout(run, left);
  };
  const pause = () => {
    if (done || timer === undefined) return;
    clearTimeout(timer);
    timer = undefined;
    left -= Date.now() - started;
  };
  const undo = () => {
    if (done) return false;
    done = true;
    clearTimeout(timer);
    resolve("undone");
    return true;
  };
  resume();
  return { undo, pause, resume, finished };
}
```

Remove the item from the list at once, show a message with an Undo button, and restore the item if `undo()` returns true or
`commit` rejects. Prefer a server-side soft delete with a restore endpoint: a delayed client call is lost if the page closes.

### 4. Announce it and keep Undo reachable

The message goes into a `role="status"` region that is already in the page:

```html
<div id="undo-messages" role="status" aria-atomic="false"></div>
```

```ts
export function deleteWithUndo(row: HTMLElement, name: string, commit: () => Promise<void>, ms = 8000) {
  const note = document.createElement("div");
  const text = document.createElement("span");
  const button = document.createElement("button");
  text.textContent = `${name} deleted. `;
  button.type = "button";
  button.textContent = "Undo";
  note.append(text, button);

  // A keyboard user's focus is on the row that is about to disappear, so give it to Undo.
  const byKeyboard = row.contains(document.activeElement) && document.activeElement!.matches(":focus-visible");
  const action = deferredAction(() => {
    button.remove(); // too late to undo
    return commit();
  }, ms);

  // The countdown stops while the message is hovered or holds focus.
  const hold = () => (note.matches(":hover, :focus-within") ? action.pause() : action.resume());
  for (const type of ["pointerenter", "pointerleave", "focusin", "focusout"]) note.addEventListener(type, hold);

  row.hidden = true;
  document.getElementById("undo-messages")!.append(note);
  if (byKeyboard) button.focus();

  button.addEventListener("click", () => {
    const hadFocus = note.contains(document.activeElement);
    if (!action.undo()) return;
    note.remove();
    row.hidden = false;
    if (hadFocus) row.querySelector("button")?.focus();
  });
  action.finished.then(
    (result) => {
      if (result !== "committed") return;
      row.remove();
      note.remove();
    },
    () => {
      row.hidden = false;
      text.textContent = `${name} was not deleted: the request failed. It is back in the list.`;
    },
  );
}
```

`row.hidden` keeps the item's place for Undo. If your rows set `display` in CSS, add `[hidden] { display: none !important; }`.

## Reduced motion

The toast may fade; do not slide it under `prefers-reduced-motion: reduce`. Its text must not depend on animation.

## Verification checklist

Lines marked (run) behaved as written in headless Chromium 159 on 2026-12-25, with the snippets in one module.

- [ ] Reload and share restore the same view; back and forward work (run).
- [ ] Invalid parameters fall back to defaults without errors (run).
- [ ] No secret or personal data appears in the URL. The code cannot check this: look at what people type into the search.
- [ ] Undo restores the item; a failed commit restores it and says that the request failed (run).
- [ ] Keyboard users reach Undo in time: focus moves to it and the countdown stops while it is there (run). With a
      screen reader: not verified.

## Upstream references

`web-interface-guidelines:command.md` (Navigation and State), `web-interface-guidelines:AGENTS.md`,
`ibelick-skills:skills/baseline-ui/SKILL.md`.

## Licence notes

MIT (`web-interface-guidelines:LICENSE`, `ibelick-skills:LICENSE`); rules paraphrased, code original.
