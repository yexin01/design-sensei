"""The rule catalogue of ``design-sensei eval`` and the finding type.

Rule ids are stable: never renumber or reuse one. ``PERF-002``, ``MOT-002`` and ``MOT-003``
are deliberately unused. Severities: ``error`` (fails the run), ``warning`` (fails with
``--strict``), ``info`` (shown with ``--verbose``), ``advisory`` (heuristic style tells,
shown, never fails anything).
"""

from __future__ import annotations

from typing import Any, Dict, NamedTuple, Optional

ERROR, WARNING, INFO, ADVISORY = "error", "warning", "info", "advisory"
SEVERITIES = (ERROR, WARNING, INFO, ADVISORY)
CATEGORIES = ["accessibility", "motion", "performance", "responsive", "typography", "art-direction", "provenance", "technical", "ai-slop"]


class Rule(NamedTuple):
    id: str
    severity: str
    category: str
    description: str
    hint: str


def _table(category: str, rows) -> "list":
    return [Rule(rid, severity, category, description, hint) for rid, severity, description, hint in rows]


_RULES = (
    _table("accessibility", [
        ("A11Y-001", ERROR, "image without an alt attribute", "add alt text, or alt=\"\" for decorative images"),
        ("A11Y-002", WARNING, "focus outline removed with no visible focus replacement for those elements", "add a :focus-visible style (outline or box-shadow) that targets the same elements"),
        ("A11Y-003", WARNING, "<html> without a lang attribute", "add lang=\"en\" (or the page language)"),
        ("A11Y-004", WARNING, "click handler on a non-interactive element without role, tabindex and a key handler", "use <button>/<a>, or add role, tabindex=\"0\" and Enter/Space handlers"),
        ("A11Y-005", ERROR, "viewport settings block zooming", "remove user-scalable=no / maximum-scale=1"),
        ("A11Y-006", WARNING, "document without a <title>", "add a short, unique <title>"),
        ("A11Y-007", WARNING, "autoplaying media with sound (video not muted, or audio)", "add muted and controls, or do not autoplay"),
        ("A11Y-008", WARNING, "more than one <h1> in the document", "use one <h1> and a logical heading outline"),
        ("A11Y-009", WARNING, "document without an <h1>", "add one <h1> that names the page"),
        ("A11Y-010", WARNING, "heading level skipped", "step down one level at a time (h2 after h1)"),
        ("A11Y-011", WARNING, "form control without a label or accessible name", "add <label for=...>, wrap the control in a <label>, or set aria-label (a placeholder is not a label)"),
        ("A11Y-012", WARNING, "button without an accessible name", "add text, or aria-label for icon-only buttons"),
        ("A11Y-013", WARNING, "link without an accessible name", "add link text, or aria-label for icon-only links"),
        ("A11Y-014", WARNING, "<iframe> without a title", "add title=\"what the frame contains\""),
        ("A11Y-015", WARNING, "positive tabindex changes the natural focus order", "use tabindex=\"0\" or -1 and order the markup instead"),
        ("A11Y-016", WARNING, "text contrast below WCAG AA (computed from resolvable colours)", "raise contrast to 4.5:1 (3:1 for large text); try design-sensei contrast <fg> <bg>"),
        ("A11Y-017", INFO, "looping autoplay video without a pause control", "offer controls or a pause button (WCAG 2.2.2)"),
    ])
    + _table("motion", [
        ("MOT-001", WARNING, "movement without a prefers-reduced-motion alternative (error when reduced_motion is static_first)", "gate it behind @media (prefers-reduced-motion), motion-safe:, useReducedMotion or gsap.matchMedia"),
        ("MOT-004", WARNING, "animating a layout property", "animate transform and opacity instead"),
        ("MOT-005", WARNING, "transition on all properties", "list the properties (prefer transform and opacity)"),
        ("MOT-006", WARNING, "animation loop or instance without cleanup", "destroy/revert/cancel it on teardown"),
        ("MOT-007", WARNING, "smooth scrolling without a reduced-motion guard", "set scroll-behavior: auto under prefers-reduced-motion: reduce"),
        ("MOT-008", WARNING, "motion exceeds the configured motion_intensity (checked when it is 3 or lower)", "remove the looping or long animation, or raise motion_intensity deliberately"),
    ])
    + _table("performance", [
        ("PERF-001", WARNING, "<img> without reserved space (width and height, or aspect-ratio)", "set intrinsic dimensions or aspect-ratio to avoid layout shift"),
        ("PERF-003", WARNING, "more than 3 will-change declarations", "use will-change sparingly and only on elements about to animate"),
        ("PERF-004", WARNING, "more WebGL canvases than performance_budget.max_webgl_canvases", "share one renderer or lazy-mount canvases only while visible"),
        ("PERF-005", ERROR, "WebGL or a 3D library used while webgl_enabled is false", "remove the WebGL effect or enable it deliberately"),
        ("PERF-006", WARNING, "devicePixelRatio used without a cap", "cap it, for example Math.min(window.devicePixelRatio, 2)"),
        ("PERF-007", WARNING, "dependencies conflict with allowed_dependencies", "remove them or extend allowed_dependencies deliberately"),
        ("PERF-008", WARNING, "Google Fonts URL without display=swap", "add &display=swap to avoid invisible text"),
        ("PERF-009", WARNING, "likely hero (LCP) image is lazy-loaded", "remove loading=\"lazy\" from the first large image"),
        ("PERF-010", INFO, "likely hero image has no fetchpriority or preload hint", "add fetchpriority=\"high\" to the LCP image"),
        ("PERF-011", INFO, "web fonts from another origin without preconnect", "add <link rel=\"preconnect\"> for fonts.googleapis.com and fonts.gstatic.com"),
        ("PERF-012", INFO, "many web font families or weights requested", "load only the faces that are used (about two families, a few weights)"),
    ])
    + _table("responsive", [
        ("RESP-001", ERROR, "HTML document without a viewport meta tag", "add <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"),
        ("RESP-002", WARNING, "no responsive technique found in the styles", "use fluid sizing (clamp), media/container queries or a responsive grid"),
        ("RESP-003", INFO, "100vh without a dvh/svh fallback", "mobile browser chrome makes 100vh taller than the visible area; add 100dvh or 100svh"),
        ("RESP-004", WARNING, "form field text smaller than 16px (iOS zooms on focus)", "use at least 16px on inputs, selects and textareas"),
        ("RESP-005", WARNING, "touch target smaller than 24 by 24 CSS px (WCAG 2.2 SC 2.5.8)", "make the hit area at least 24px (44px is comfortable)"),
        ("RESP-006", INFO, "fixed width that overflows narrow screens", "use max-width with width: 100%, or a fluid value"),
    ])
    + _table("typography", [
        ("TYPO-001", WARNING, "more than 3 font families", "limit to a deliberate pairing (display + text + optional mono)"),
        ("TYPO-002", INFO, "many fixed px font sizes", "prefer rem and clamp() so text scales with user settings"),
        ("TYPO-003", WARNING, "@font-face without font-display", "add font-display: swap (or optional)"),
        ("TYPO-004", WARNING, "text smaller than 12px", "use at least 12px (0.75rem) for any readable text"),
    ])
    + _table("art-direction", [
        ("TYPO-005", INFO, "only default or reflex UI fonts are used (heuristic)", "an intentional type pairing is one of the strongest art-direction levers"),
        ("ART-001", INFO, "default Tailwind indigo/violet hex values used repeatedly (heuristic)", "check that the palette is a decision for this product, not a default"),
        ("ART-002", INFO, "no CSS custom properties (design tokens) found", "define colour, type and spacing tokens once and reuse them"),
        ("ART-003", INFO, "many hard-coded colours although the project defines colour tokens", "use var(--token) so themes stay consistent"),
        ("ART-004", INFO, "many large, arbitrary z-index values", "define a small z-index scale (or use isolation/dialog/popover)"),
    ])
    + _table("provenance", [
        ("PROV-001", WARNING, "code is credited to a catalog source but no notice, attribution or licence file covers it", "add THIRD_PARTY_NOTICES.md with the upstream copyright and license text"),
        ("PROV-002", WARNING, "code credited to, or loaded from, a source whose reuse class forbids copying", "confirm that only the idea was used and that the terms are followed"),
        ("PROV-003", INFO, "dependency on a source with special licence terms", "read the licence terms before shipping (design-sensei sources show <id>)"),
    ])
    + _table("technical", [
        ("TECH-001", WARNING, "debugger statement left in code", "remove it"),
        ("TECH-002", WARNING, "placeholder text (lorem ipsum) still present", "replace with real copy"),
        ("TECH-003", INFO, "several href=\"#\" placeholder links", "link somewhere real or use a button"),
        ("TECH-004", WARNING, "package.json could not be used (invalid JSON or unexpected shape)", "fix package.json; dependency checks were skipped"),
        ("TECH-005", INFO, "no color-scheme or dark-mode handling", "declare color-scheme (and support prefers-color-scheme if wanted)"),
        ("TECH-006", WARNING, "scan incomplete: files were skipped", "evaluate subdirectories separately"),
    ])
    + _table("ai-slop", [
        ("SLOP-001", ADVISORY, "default indigo/violet/purple gradient (heuristic)", "pick the accent for this brand; a flat colour is often stronger"),
        ("SLOP-002", ADVISORY, "gradient-clipped headline text (heuristic)", "use a solid ink colour and let size and type carry the headline"),
        ("SLOP-003", ADVISORY, "glassmorphism or glow applied in many places (heuristic)", "keep blur and glow for one surface that needs it"),
        ("SLOP-004", ADVISORY, "centred hero followed by three identical icon cards (heuristic)", "show the product or a specific story; vary the layout"),
        ("SLOP-005", ADVISORY, "one card recipe everywhere, or cards nested in cards (heuristic)", "separate with space, rules or type; reserve cards for real objects"),
        ("SLOP-006", ADVISORY, "emoji used as feature icons (heuristic)", "use one consistent icon set, or no icons"),
        ("SLOP-007", ADVISORY, "eyebrow label above nearly every heading (heuristic)", "drop the labels that add no information"),
        ("SLOP-008", ADVISORY, "the same accented-single-word headline pattern repeated (heuristic)", "emphasise at most one headline"),
        ("SLOP-009", ADVISORY, "coloured side-tab border on cards (heuristic)", "use spacing, a heading or a background tint instead"),
        ("SLOP-010", ADVISORY, "one spacing value used everywhere, no rhythm (heuristic)", "vary spacing to group related content"),
        ("SLOP-011", ADVISORY, "placeholder people, companies or invented statistics (heuristic)", "use real names and numbers you can defend, or remove them"),
        ("SLOP-012", ADVISORY, "an arrow appended to nearly every link (heuristic)", "keep arrows for the one primary action"),
        ("SLOP-013", ADVISORY, "hover effect that shifts layout (heuristic)", "change colour, shadow or transform; keep the box size"),
        ("SLOP-014", ADVISORY, "cream background, serif and terracotta accent: a common new default (heuristic, low confidence)", "keep it only if the brand asks for it"),
        ("SLOP-015", ADVISORY, "near-black background with acid/lime accent: a common new default (heuristic, low confidence)", "keep it only if the brand asks for it"),
    ])
)

RULES = {rule.id: rule for rule in _RULES}  # type: Dict[str, Rule]


class Finding(object):
    def __init__(self, code: str, level: str, category: str, path: str, line: int, message: str, hint: str = ""):
        self.code, self.level, self.category, self.path, self.line, self.message, self.hint = code, level, category, path, line, message, hint

    def as_dict(self) -> Dict[str, Any]:
        return {"rule": self.code, "severity": self.level, "category": self.category, "file": self.path, "line": self.line,
                "message": self.message, "hint": self.hint, "heuristic": self.category == "ai-slop",
                "code": self.code, "level": self.level, "path": self.path}  # the last three: names used by the first version


def make(rule_id: str, path: str, line: int, message: Optional[str] = None, hint: Optional[str] = None, severity: Optional[str] = None) -> Finding:
    rule = RULES[rule_id]
    return Finding(rule.id, severity or rule.severity, rule.category, path, max(1, line), message or rule.description, rule.hint if hint is None else hint)
