# Design QA

The evaluation protocol for finishing a Design Sensei task: a ten-category rubric, how to collect evidence for each, how to verify in a real browser, and the report to hand back.

Load it before a release, for a review or audit, or when asked for a score; an ordinary build closes with the block in
[SKILL.md](../SKILL.md) step 5. The browser procedure is useful at any time. The aim is evidence, not praise.

## Ground rules

1. Report what you measured and saw, with its source (command output, screenshot name, number). Label judgement as judgement.
2. **Never claim objective visual superiority.** Do not write "best", "stunning", "award-winning", "better than the original" or "looks professional". Taste is not measurable. Write instead: "matches the brief's editorial direction: serif display at 72 px, one accent, 12-column grid (screenshot 1280)" or "the hero is more distinctive than the previous version in these three listed respects".
3. Four statuses per category: **pass**, **concern** (works, with a named weakness), **fail** (blocks done), **not verified** (could not check; say why). Never report `pass` for something you did not check.
4. No total score. A fail in accessibility, responsive behaviour or technical correctness blocks "done" until fixed or explicitly accepted by the user.
5. `design-sensei eval` is a heuristic linter of source text. It computes contrast only for colour pairs it can resolve and cannot see rendered output, layout quality or taste. A clean run is not a pass.

## Run order

1. Project checks: build, type-check, lint, tests (the project's own commands from `package.json`).
2. `design-sensei eval <project-dir>` (`design-sensei` is the launcher path written in SKILL.md). Options: `--verbose` (info findings), `--json`, `--format github|sarif`, `--fail-on warning`, `--select`/`--ignore`, `--rules`. Exit 1 means an error (or a warning when asked to fail on warnings). For one colour pair: `${CLAUDE_SKILL_DIR}/scripts/design-sensei contrast '#777' '#fff'`.
3. Browser verification (below).
4. Score the ten categories, write the report.

## The rubric

Codes are `design-sensei eval` rule ids; "partial" means the linter covers a thin slice.

### 1. Art direction

- Check: the brief from step 2 (audience, style, type, colour, layout, surfaces, motion) is visible in the result; tokens exist and are used; one primary style and at most one supporting influence.
- Evidence: the written brief; token definitions (`:root` custom properties, Tailwind theme, DESIGN.md); screenshots at 1280 and 375.
- Pass: every brief decision can be pointed at in code and in a screenshot. Concern: one decision drifted or is applied inconsistently. Fail: no recognisable direction, or contradicts the brief.
- Automated: partial, info only. ART-002 (no tokens), ART-003 (colours bypass tokens), ART-004 (z-index), TYPO-005 (default fonts).

### 2. Visual differentiation

- Check against the tells and the two guess tests in [anti-slop](anti-slop.md), both generations. See also [[taste-skill-anti-generic-ui-checklist]] and [[taste-skill-redesign-audit-protocol]].
- Evidence: list each tell found or ruled out, with a screenshot reference; on a new persuade or experience page, note the one major decision deliberately changed from the default.
- Pass: no unexplained tells (heuristic). Concern: tells present with a stated reason, or direction rests on one trick. Fail: reads as the default template.
- Automated: partial. SLOP-001..015 flag common AI-default patterns (advisory heuristics, never failures); ART-001.
- State differentiation relative to the brief or the previous version, never in absolute terms. Operate and read screens, and work
  inside an existing system, are meant to be predictable: judge them on consistency with the system.

### 3. Typography and hierarchy

- Check: a deliberate pairing (display + text, optional mono), a defined scale, readable line length (about 45-75 characters, heuristic), visible hierarchy in the first screen, `font-display` set, no invisible text while fonts load, no fake bold/italic.
- Evidence: computed `font-family`, sizes and line-heights of h1/h2/body/caption (browser evaluate); squint test on the screenshot (is the order of importance clear?).
- Pass: scale and pairing are consistent across sections. Concern: more than one off-scale size or three-plus families. Fail: hierarchy unreadable or body text below legible size.
- Automated: TYPO-001..004 (families, `px` sizes, `font-display`, text under 12 px), A11Y-010 (heading order), PERF-008, PERF-011, PERF-012 (font loading). See [typography](typography.md).

### 4. Layout consistency

- Check: one grid and spacing scale, aligned edges, consistent radii/borders/shadows, section rhythm, no overlap or clipping, consistent component states.
- Evidence: full-page screenshots; a count of distinct padding/gap values from computed styles; list of off-scale values.
- Pass: spacing comes from the scale and alignment holds. Concern: a few off-scale values or one misaligned section. Fail: arbitrary spacing, overlaps, clipped content. See [layout composition](layout-composition.md).
- Automated: partial (ART-003, ART-004, SLOP-005, SLOP-010).

### 5. Responsive behaviour

- Check: no horizontal scroll, reflow at 320 px, sensible in-between widths, touch targets, hover alternatives, dvh/svh, heavy effects gated. Details: [responsive design](responsive-design.md).
- Evidence: screenshots at 375, 768, 1280, 1920; `scrollWidth` vs `clientWidth` per width.
- Pass: all four widths composed with no overflow. Concern: awkward at an in-between width. Fail: overflow, clipped or unreachable content, desktop-only interactions.
- Automated: RESP-001..006 (viewport, technique, `100vh`, field text under 16 px, targets under 24 px, fixed widths), A11Y-005 (zoom blocked).

### 6. Motion quality

- Check: tempo and easing match the brief; transform/opacity only; stagger and duration within bands; entrances do not replay needlessly; reduced-motion alternative exists and toggles live; one animation system; cleanup on unmount. Bands: [motion principles](../../../knowledge/animations/motion-principles-for-ui.md), [motion design](motion-design.md).
- Evidence: frame screenshots at intervals through an animation; DevTools Performance trace for long frames; emulated `prefers-reduced-motion` screenshots; count of live `ScrollTrigger`s after a route change (should return to 0).
- Pass: purposeful and complete static alternative. Concern: motion works but is decorative or crowded. Fail: no reduced-motion path, layout-property animation, content invisible until script runs, scroll hijacking.
- Automated: MOT-001 (movement without a reduced-motion path, judged per rule and per file; error when `static_first`), MOT-004 (layout property), MOT-005 (`transition: all`), MOT-006 (cleanup), MOT-007 (smooth scroll), MOT-008 (exceeds `motion_intensity`).

### 7. Accessibility

- Check everything in [accessibility](accessibility.md): semantics, keyboard, focus, contrast, target size, reduced motion, canvas alternatives, forced colors.
- Evidence: keyboard walk notes; accessibility-tree snapshot; measured contrast ratios; axe or Lighthouse accessibility output if available.
- Pass: no violations found, with the checks you ran listed. Concern: minor issues with a plan. Fail: unreachable controls, missing names, contrast below 4.5:1 / 3:1, trapped focus, no reduced-motion path.
- Automated: A11Y-001..017 (alt, focus outline, `lang`/title/headings, clicks on non-interactive elements, zoom, media, labels and names, tabindex, computed contrast). Focus order and contrast over images are not automated.

### 8. Performance

- Check: Core Web Vitals "good" thresholds (LCP at or under 2.5 s, INP at or under 200 ms, CLS at or under 0.1) and the project's `performance_budget` (`initial_js_kb`, `lcp_ms`, `cls`, `max_webgl_canvases`); number of live WebGL canvases; DPR cap; offscreen pause; image dimensions; fonts; dependency count. See [performance](performance.md).
- Evidence: Lighthouse or a performance trace; network request list with transfer sizes (JS total, largest assets); canvas count; throttled-CPU frame behaviour. Lab numbers are not field numbers: say "lab".
- Pass: within budget, measured. Concern: over budget on one metric or not measured on a mid-range device. Fail: LCP/CLS well outside thresholds, unbounded render loops, multiple full-viewport canvases.
- Automated: PERF-001, PERF-003..012 (dimensions, hero loading, fonts, `will-change`, canvases, WebGL when disabled, pixel ratio, dependencies). `initial_js_kb`, `lcp_ms` and `cls` must be measured; eval cannot.

### 9. Source provenance

- Check: every borrowed pattern traces to a source id; reuse class respected ([source usage](source-usage.md)); notices kept; no copied media; new dependencies listed.
- Evidence: list of pattern ids and source ids used with their reuse class (`design-sensei sources show <id>`); `THIRD_PARTY_NOTICES.md` entries; `package.json` diff.
- Pass: each borrowed item has id, class and notice. Concern: attribution incomplete. Fail: code copied from `reimplement_only`, `reference_only` or `verify_first` sources; media reused; licence terms ignored.
- Automated: PROV-001 (a comment credits a source, no notice file), PROV-002 (credits or loads a source whose class forbids copying), PROV-003 (dependency with special terms). Uncredited copying is invisible to it.

### 10. Technical correctness

- Check: build, types, lint and tests pass; no console errors or hydration warnings; no failed network requests; no duplicate component or animation system; no leaked listeners or GPU resources; no lorem or unlabelled filler (labelled slots are listed as open items).
- Evidence: command exit codes and tail of output; console and network logs from the browser; route-change teardown check.
- Pass: all green and logs clean. Concern: warnings left with an explanation. Fail: broken build, console errors, 404 assets, leftover `debugger`, lorem ipsum.
- Automated: TECH-001..006 (`debugger`, lorem ipsum, `href="#"`, unreadable `package.json`, color scheme, incomplete scan).

## Browser verification procedure

Use the session's browser tool (Playwright or Chrome DevTools MCP, or a headless-browser skill). Start the app with the project's own dev command; keep screenshots outside the repository.

1. Load, let fonts and the first animation settle, read console and network: every error and non-2xx request.
2. Run the audit at 375 and 1280: `scripts/browser-audit.js` in this skill's folder returns JSON (overflow, contrast, tap targets, images, focus styles, headings, names, running animations, fixed layers, fonts). Evaluate the file in the page: Playwright `page.evaluate(source)`; tools that want a function, send `() => ` plus the file. Start from `summary`; `unverified` contrast still needs eyes, `notInspected` counts frames and elements it did not enter, `skipped` counts what a limit left out, and its focus checks call `focus()`, so page handlers run.
3. At 375, 768, 1280, 1920: screenshot viewport and full page, check `scrollWidth > clientWidth`, scroll every section (scroll-triggered content must appear).
4. Emulate `prefers-reduced-motion: reduce`, reload, repeat 375 and 1280 (the audit's `motion.moving` should be empty), and toggle it live once. Also `forced-colors: active` and dark scheme if designed.
5. Keyboard: Tab from the top with real key presses; record focus at key points; open and close every modal or menu.
6. Fallbacks: make `getContext('webgl'/'webgl2')` return null and reload (static layer, no error); disable JavaScript once (content still present).
7. Performance: Lighthouse or a trace on a mobile profile; record LCP, CLS, INP/TBT, JS transfer size, `canvas` count; throttle CPU and scroll.
8. Screenshot hover, focus, active, disabled and error states. Compare with the brief, fix, re-run the affected steps and record the changes.

### When no browser tool exists

Say so in the first line of the report. Run steps 1-2 of "Run order"; read markup and CSS for semantics, tokens, breakpoints and reduced-motion branches; check contrast of token pairs with `design-sensei contrast`; check every WebGL or animation path has a fallback. Mark responsive behaviour, motion quality, performance and the visual half of art direction **not verified**, list the checks the user should do (four widths, reduced motion, keyboard, console), and never describe how it "looks". A headless Chrome binary can take still screenshots, not interaction or animation.

## Report template

```markdown
## Design QA: <project / page>

Config: design_variance N, motion_intensity N, visual_density N, reduced_motion respect|static_first, webgl_enabled bool
Tools used: <build/test commands>, design-sensei eval, <browser tool or "no browser tool: visual checks not performed">

| Category | Status | Evidence | Notes / follow-up |
| --- | --- | --- | --- |
| Art direction | pass | brief + tokens in src/styles/tokens.css; screenshots 1280/375 | ... |
| Visual differentiation | concern | tells checked: ...; one deliberate change: ... | ... |
| Typography and hierarchy | | | |
| Layout consistency | | | |
| Responsive behaviour | | screenshots 375/768/1280/1920; no overflow | |
| Motion quality | | | |
| Accessibility | | keyboard walk; axe: 0 violations; contrast table | |
| Performance | | lab LCP x s, CLS x, JS x kB (mobile profile) | |
| Source provenance | | patterns: <ids> / sources: <ids> (reuse class) | |
| Technical correctness | | build ok; console clean | |

eval: N errors, N warnings (codes: ...). Fixed: ... Remaining: ...
```

Follow the table with the report block from [SKILL.md](../SKILL.md) step 5 (dependencies, not verified, waivers, open items).

## Checklist before reporting

- [ ] Project build, types, lint and tests run; results quoted
- [ ] `design-sensei eval` run and every error resolved or explained
- [ ] Each of the ten categories has a status backed by evidence or marked not verified
- [ ] Four widths inspected, or the gap is stated
- [ ] No superlatives; differences described against the brief or previous version
- [ ] Dependencies, sources and licence classes listed

## Common mistakes

- Reporting `pass` from a clean `eval` alone.
- Checking one width, or only the first screen.
- Reviewing a page before fonts and animations settled.
- Testing reduced motion by reading code instead of emulating it.
- Judging contrast by eye on glass or animated backgrounds.
- Silencing a finding (`design-sensei-ignore RULE-ID` on that or the previous line) without saying why, instead of fixing the cause.
- Describing the result as "premium", "modern" or "stunning" with no criteria.

## Related

References: [accessibility](accessibility.md), [responsive design](responsive-design.md), [performance](performance.md), [motion design](motion-design.md), [source usage](source-usage.md), [component selection](component-selection.md).
Patterns: [[taste-skill-anti-generic-ui-checklist]], [[taste-skill-redesign-audit-protocol]], [[webgl-effect-fallback-and-reduced-motion]], [[gsap-match-media-reduced-motion]].
Notes: [scroll storytelling test protocol](../../../knowledge/animations/scroll-storytelling.md), [Taste Skill](../../../knowledge/design-intelligence/taste-skill.md), [Astryx accessibility spec](../../../knowledge/components/astryx-accessibility-spec.md) (test-layer guidance).
