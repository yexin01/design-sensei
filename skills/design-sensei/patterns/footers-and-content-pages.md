# Footers and content pages playbook

Design reading surfaces (articles, docs, help, legal, long pages) and the footer that closes them: measure, wayfinding, rhythm and calm.

`design-sensei` here is the launcher in SKILL.md: `${CLAUDE_SKILL_DIR}/scripts/design-sensei`.

## When to use / when not

- Use for blog posts, documentation, changelogs, policies, about pages and site footers. The surface mode is **read**.
- Not for app shells ([dashboards](dashboards-and-app-shells.md)) or persuade openers ([hero sections](hero-sections.md)).
- Almost no motion here: the content is the point. No scroll hijacking, no reveal on every paragraph.

## Reading column

- Measure about 60-75 characters (`max-width: 55ch`), body 16-19 px, leading 1.55-1.7, paragraph spacing near one line.
- Left-aligned, ragged right; `hyphens: auto` with `lang` for narrow columns; `text-wrap: pretty` (check Baseline).
- Heading space above larger than below; a clear difference between levels by size and space, not only colour.
- Wide elements (code, tables, images) may break out of the text column in a named grid column, and must scroll inside themselves.

```css
.article { display: grid; grid-template-columns: [full-start] minmax(1rem, 1fr) [text-start] min(55ch, 100% - 2rem) [text-end] minmax(1rem, 1fr) [full-end]; }
.article > * { grid-column: text; }
.article > .wide { grid-column: full; }
```

## Wayfinding

| Need | Use |
| --- | --- |
| Where am I | breadcrumbs, current section highlighted, clear `h1` |
| What is here | table of contents for long pages, with the current section marked |
| Jump and share | anchored headings (`id` and `scroll-margin-top` under sticky headers) |
| Is it current | visible published and updated dates from real metadata |
| What next | previous and next, related pages chosen by relevance, not filler |

Do not add reading-time badges, progress bars or share rows unless someone asked for them.

## Details that make reading good

- Links look like links: underline in body text (`text-underline-offset`), visited state if it helps.
- Lists have real markers; quotes have attribution only when real.
- Code: monospace, copy button with a named label and announced confirmation, horizontal scroll not wrap, syntax colours that pass contrast.
- Images with captions, intrinsic size, `alt`; no autoplay video.
- Print: `@media print` hides navigation, expands collapsed content, keeps link targets visible.
- Theme selection and focus colours.

## Footers

A footer answers "what else is here and who runs this". Give it the weight it needs, not more.

- Small site: one line with name, the few real links, contact, legal. Do not pad into four columns.
- Large site: grouped link columns with headings, within `footer` and `nav aria-label="Footer"`.
- Include what the owner really has: privacy, terms, accessibility statement, status, language switcher, contact. Invent none; `href="#"` is a defect.
- Group socials as named links, not bare icons. Newsletter sign-up follows the [forms](forms-and-inputs.md) rules and says what is sent.
- On phones, stack with generous targets; accordions only if the list is long and headings stay readable.

## Search commands

```bash
design-sensei search "editorial reading typography" --category design-style --scope patterns
design-sensei search "table of contents scroll progress" --category scroll,navigation
design-sensei search "footer" --scope docs
```

## Implementation steps

1. Inventory content types: headings depth, code, tables, images, asides; design each once as tokens and base styles.
2. Set the measure grid and type scale, then heading rhythm, then wide elements.
3. Add wayfinding only as needed; generate anchors and table of contents from real headings.
4. Style the footer from the real link list.
5. Test with the longest heading, a code block wider than the screen, a huge table, an image-less page, print, 320 px and 200% zoom.

## Accessibility and performance gates

- Heading levels in order; one `h1`; landmarks `main`, `nav`, `footer`; skip link.
- Body contrast 4.5:1 in both schemes; do not use faint grey for footer links.
- Sticky table of contents must not cover focused content; keyboard reachable.
- Text first paints without waiting for script; fonts with fallback metrics; images below the fold lazy.
- `content-visibility: auto` with `contain-intrinsic-size` for very long pages (check Baseline); test find-in-page.

## Common mistakes

- Full-width lines of 150 characters; 14 px light grey body text.
- Fade-up on every paragraph; a progress bar nobody asked for.
- Fake dates or authors; link columns of placeholder pages.
- Code blocks that widen the whole page.
- Anchor targets hidden under a sticky header.

## Where to read more

- References: [typography](../references/typography.md), [accessibility](../references/accessibility.md), [layout](../references/layout-composition.md).
- Related playbooks: [navigation](navigation.md), [internationalization](internationalization-rtl-cjk.md), [icons and imagery](icons-and-imagery.md).
- Patterns: [[style-editorial]], [[style-swiss-international-typographic]].
