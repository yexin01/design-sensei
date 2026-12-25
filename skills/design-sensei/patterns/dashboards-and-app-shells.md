# Dashboards and app shells playbook

Structure working software: navigation, sidebar, command palette, page headers, panels and URL state, built for repeated use.

`design-sensei` here is the launcher in SKILL.md: `${CLAUDE_SKILL_DIR}/scripts/design-sensei`.

## When to use / when not

- Use for admin tools, dashboards, consoles and editors. Surface mode: **operate**.
- Not for marketing pages, and not for making a dashboard look "exciting": no hero banners, entrance animations or giant decorative numbers.
- "Polish the dashboard" usually means hierarchy, spacing, table and state quality, not a new theme: triage first ([redesign](../references/redesign.md)).

## Start from the questions

Write the two or three questions this screen answers ("is anything on fire?", "what do I approve next?"). Those decide what is
first, largest and always visible. A grid of equal metric cards with sparklines answers none of them.

## Pick the shell

| Situation | Shell | Notes |
| --- | --- | --- |
| Few destinations (up to about 5) | top bar | keeps width for content |
| Many destinations, grouped | left sidebar, collapsible | labels, not icons alone; remember collapsed state |
| Deep hierarchy | sidebar plus breadcrumbs or tabs | one level of nesting visible at a time |
| Master and detail | list pane plus detail pane or drawer | the URL names the selected item |
| Expert, frequent actions | add a command palette | never the only path to an action |
| Existing design system shell | use it ([[astryx-app-shell-navigation]]) | extend rather than replace |

## Page anatomy

Page title (what and scope), primary action, filters and time range, then content in priority order. Put the number that needs a
decision first and give context: comparison period, target or trend with a stated baseline. Group related panels by space and
headings, not boxes around boxes. One grid; panel sizes follow importance.

## URL is state

- Selected tab, filters, sort, page, date range, open record and drawer belong in the URL (path or query).
- Back and forward work; a link reproduces the view; reload does not reset. Keep transient input (typing) local and write it on
  commit or debounce, replacing history rather than pushing each keystroke.
- After navigation, set the document title and move focus sensibly.

## Command palette

- Open with a documented shortcut and a visible button; do not steal browser or screen-reader keys.
- Combobox semantics: input owns a listbox, arrows move, Enter runs, Escape closes and restores focus. Use a headless primitive or
  a maintained command component.
- Group by navigate, create, act; show shortcuts; recent items first; say when nothing matches.
- **No open or close animation:** it is used constantly.

## Density and feedback

- Density dial 8-10: 13-14 px, tabular numerals, hairlines and tonal bands instead of cards, 32-40 px rows.
- Stable layout: data refresh must not move controls. Keep old data while refetching; show a "last updated" time.
- Every panel has its own loading, empty and error state ([states](states-empty-loading-error.md)); one failing panel does not blank the page.
- Destructive or irreversible actions: confirm naming the object, or undo.
- Notifications: toast for confirmations, inline for problems that need action.

## Search commands

```bash
design-sensei search "app shell sidebar" --category navigation
design-sensei search "dashboard kpi" --category data-visualization,card-grid
design-sensei search "dark developer tool" --category design-style --scope patterns
```

## Implementation steps

1. Inventory routes, roles, data sources and existing components; keep handlers, test ids and analytics ([redesign](../references/redesign.md)).
2. Sketch the first screen as regions with their questions; compare two arrangements before styling.
3. Build shell (nav, header, main landmarks, skip link), then one panel with all states, then reuse.
4. Move view state to the URL; add shortcuts and the palette last.
5. Verify at 1280 and 375, with a long account name, zero data, thousands of rows and slow responses.

## Accessibility and performance gates

- Landmarks and one `h1` per view; skip to main; focus not hidden under sticky header.
- Sidebar toggle has `aria-expanded`; mobile drawer is a modal dialog with focus return.
- Live updates announced sparingly; never every tick.
- Text 4.5:1 including muted metadata; chart marks and borders that carry meaning 3:1.
- Code-split routes and heavy charts; virtualise long lists; INP at most 200 ms on filter changes.

## Common mistakes

- Six equal cards with giant numbers and a decorative sparkline each.
- Icon-only sidebar with unexplained glyphs.
- Filters that reset on reload; tabs that are not links.
- Gradient and glass on work surfaces; fade-in on every panel.
- A palette that is the only way to do something.

## Where to read more

- References: [design principles](../references/design-principles.md), [accessibility](../references/accessibility.md), [performance](../references/performance.md), [component selection](../references/component-selection.md).
- Related playbooks: [tables](tables-and-data-density.md), [data visualization](data-visualization.md), [navigation](navigation.md), [dark mode](dark-mode-and-theming.md).
- Notes: [Astryx](../../../knowledge/components/astryx.md), [dark technical interfaces](../../../knowledge/design-styles/dark-technical-developer-tools.md).
