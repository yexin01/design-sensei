# Internationalization, RTL and CJK playbook

Build layouts and type that survive translation, right-to-left scripts and CJK text, instead of an English layout with the words swapped.

`design-sensei` here is the launcher in SKILL.md: `${CLAUDE_SKILL_DIR}/scripts/design-sensei`.

## When to use / when not

- Use when a product has or will have locales beyond one English audience, or the content is Arabic, Hebrew, Persian, Urdu, Chinese, Japanese or Korean.
- Not for translating copy yourself for production: provide structure and keys; a fluent person reviews the words.
- Extend the project's i18n library and locale files; do not add a second one.

## Foundations (all locales)

- `lang` on `<html>`, `dir="rtl"` for right-to-left, and `lang` on foreign passages.
- All strings in resource files; full sentences with placeholders, never concatenated fragments; the library's plural rules (not `count + " items"`).
- Format dates, numbers, currency and lists with `Intl.DateTimeFormat`, `NumberFormat`, `ListFormat`; never hand-built.
- Leave room: German, Finnish and others run about 35% longer (rule of thumb); short labels can double. No fixed widths on text.
- Keep names flexible: one "full name" field unless the product really needs parts.
- `translate="no"` on brand names, code and identifiers.

## Right to left

Fix direction first, then design. An LTR layout with Arabic words reads as broken.

- Logical properties everywhere: `margin-inline-start`, `padding-inline-end`, `inset-inline-start`, `text-align: start`,
  `border-start-start-radius`; Tailwind `ms-*`, `me-*`, `ps-*`, `pe-*`, `start-*`, `end-*`.
- The whole composition mirrors: sidebar, progress bars, steppers, back arrows, action order.
- Mirror only icons that imply direction (arrows, chevrons, reply, send). Not media controls, clocks, checkmarks, logos or Latin-containing art.
- Mixed text: wrap user content, Latin words, numbers and signed values in `<bdi>` (`<bdi dir="ltr">+12%</bdi>`) so signs and
  punctuation do not jump. Emails, URLs, phone numbers and codes stay `dir="ltr"` inputs.
- Pick one digit system (Western or Arabic-Indic) per screen.
- Arabic script: never letter-space, no fake italic, more leading (about 1.6-1.8 body); choose a family drawn for the script,
  not a system fallback behind a Latin face.

```css
[dir="rtl"] .icon-directional { transform: scaleX(-1); }
```

## Chinese, Japanese, Korean

- Set the specific `lang` (`zh-Hans`, `zh-Hant`, `ja`, `ko`): shared Han code points render with different glyphs per language.
- Name a script family in the stack and check it loads; system fallback per glyph mixes weights.
- Line height about 1.5-1.8; no italic, no letter spacing on body; headings can be 600-700.
- Line breaking: Korean `word-break: keep-all` with `overflow-wrap: anywhere` for long strings; Japanese and Chinese
  `line-break: strict`; short headings `text-wrap: balance`.
- Fonts are large: subset by unicode range or use a service; show fallback text while loading.
- Full-width punctuation for Chinese and Japanese; keep punctuation style consistent per locale.
- IME composition: ignore Enter and Escape while `event.isComposing`.

## Search commands

```bash
design-sensei search "rtl cjk international typography" --scope all --limit 6
design-sensei search "IME composition keyboard" --scope docs
```

## Implementation steps

1. Inventory locales, scripts and the existing i18n setup.
2. Replace physical CSS properties with logical ones; grep for `left`, `right`, `ml-`, `mr-`, `text-left`.
3. Externalise strings; add plural and format handling.
4. Choose script fallbacks and load only what each locale needs.
5. Test with a pseudo-locale (long, accented text), then real RTL and CJK samples supplied by a fluent person.
6. Screenshot every changed screen in `dir="rtl"` and one CJK locale at 375 and 1280.

## Accessibility and performance gates

- Screen readers pick voices from `lang`; wrong `lang` is a failure.
- Reading and focus order follow direction without DOM reordering.
- Contrast and target sizes unchanged per locale.
- No layout shift from late script fonts; budget their bytes per locale.
- If nobody fluent reviewed it, report language correctness as not verified.

## Common mistakes

- `transform: scaleX(-1)` on whole containers (mirrors text).
- Mirroring the play button or a clock.
- Letter spacing on Arabic from an uppercase-label style; fake italic on CJK.
- Concatenated sentences; English plural logic.
- Flag icons as language switchers: a flag is not a language; write the language's own name.

## Where to read more

- References: [typography](../references/typography.md), [accessibility](../references/accessibility.md), [responsive design](../references/responsive-design.md).
- Related playbooks: [copy](copy-and-microcopy.md), [forms](forms-and-inputs.md), [icons and imagery](icons-and-imagery.md), [navigation](navigation.md).
- Patterns: [[astryx-accessibility-spec-contracts]].
