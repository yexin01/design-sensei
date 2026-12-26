"""Performance checks: layout shift, hero images, fonts, WebGL, pixel ratio and dependencies."""

from __future__ import annotations

import itertools
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import parse_qs, urlsplit

from .. import cssscan
from ..htmlscan import Node
from .common import MAX_CANDIDATES, Selector, closing, compound_matches, css_name, element_tag, inline_decls, inline_style, is_dom, matches, parse_selector, split_variants
from .context import Context
from .jsexpr import MAX_EXPRESSION, classes_of, object_entries
from .project import SourceFile

HEAVY_LIBS = ["three", "@react-three/fiber", "gsap", "framer-motion", "motion", "lenis", "@studio-freight/lenis", "ogl", "pixi.js", "@splinetool/react-spline"]
WEBGL_PACKAGES = re.compile(r"^(?:three(?:/.*)?|@react-three/.+|ogl|pixi\.js|@pixi/.+|shadergradient|@shadergradient/.+|@splinetool/.+|regl|babylonjs|@babylonjs/.+|vanta(?:/.*)?|cobe)$")
_WEBGL_CDN = re.compile(r"(?:^|/)(?:three|pixi|ogl|babylon|regl|vanta)(?:\.min|\.module)?\.js\b|/(?:three|ogl|pixi\.js|babylonjs|vanta|shadergradient)@|/ajax/libs/(?:three\.js|pixi\.js|babylonjs|vanta)/", re.IGNORECASE)
_HERO = re.compile(r"(?<![a-z])(?:hero|banner|masthead|jumbotron|splash)(?![a-z])", re.IGNORECASE)
_NOT_HERO = re.compile(r"logo|icon|avatar|badge|\.svg\b", re.IGNORECASE)
_PROBE = re.compile(r"\)$|test|probe|detect|support", re.IGNORECASE)
_TYPE_IMPORT = re.compile(r"""\bimport\s+type\b[^;'"]{0,500}?from\s*["']([^"']+)["']""")
_FONT_URL = re.compile(r"""https?://fonts\.googleapis\.com/(?:css2?|icon)\?(?:var\(--js-expr[\w$-]*\)|[^\s"'()<>])+""")  # ${...} reads as var()


# --- images -------------------------------------------------------------------

_AUTO = ("", "auto", "inherit", "initial", "unset", "fit-content", "min-content", "max-content")
# a utility that gives the box a height, or takes it out of the flow or off the screen
_PLACED = re.compile(r"^(?:aspect-|size-|h-(?!auto$|fit$|min$|max$)|inset-0$|absolute$|fixed$|hidden$|sr-only$)")
# prefixes of common utility classes: any other class that no rule mentions may be styled somewhere unseen
_UTILITY = re.compile(r"^-?(?:object|rounded|shadow|border|ring|outline|opacity|m[xytrblse]?|p[xytrblse]?|w|h|min|max|size|aspect|block|inline|flex|grid|"
                      r"absolute|relative|fixed|sticky|z|top|left|right|bottom|inset|transition|duration|ease|delay|scale|rotate|translate|filter|grayscale|"
                      r"blur|brightness|contrast|saturate|mix|bg|text|cursor|pointer|select|overflow|self|justify|items|col|row|order|hidden|visible|"
                      r"invisible|animate|will|transform|origin|drop|group|peer|shrink|grow|basis|float|clear|align|place|gap|space|backdrop|isolate|sr|not)(?:-|$)|\[")


def _reserves(decls: Dict[str, str]) -> bool:
    return ("aspect-ratio" in decls or decls.get("height", "") not in _AUTO or decls.get("position") in ("absolute", "fixed")
            or decls.get("display") == "none")


def _image_sizing_selectors(ctx: Context) -> Dict[str, List[Selector]]:
    """Selectors of rules that hold a box in place, indexed once by what their last part targets."""
    index = {}  # type: Dict[str, List[Selector]]
    for entry in ctx.entries:
        if entry.keyframes() or not _reserves({d.prop: d.value.strip().lower() for d in entry.rule.decls}):
            continue
        for text in entry.rule.selectors:
            selector = parse_selector(text)
            last = selector.compounds[-1]
            if not last.element and (last.classes or last.ids or last.tag):
                index.setdefault("." + sorted(last.classes)[0] if last.classes else "#" if last.ids else last.tag, []).append(selector)
    return index


StyleConstants = Dict[str, Dict[str, Optional[Set[str]]]]  # per file: what the objects it keeps in constants set
_OBJECT_CONSTANT = re.compile(r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)[^=;{]{0,200}=\s*(?=\{)")  # with or without a type
_NAME_ALONE = re.compile(r"\{?\s*([A-Za-z_$][\w$]*)\s*\}?$")
# style.height = h, style = other, { style = {} }, Object.assign(style, ...)
_SET_AGAIN = re.compile(r"(\b(?:const|let|var)\s+)?(?<![\w$.])([A-Za-z_$][\w$]*)(?:\??\.[\w$]+|\[[^\]\n]{0,80}\])*\s*=(?![=>])|\bObject\.assign\(\s*([\w$]+)")
_PARAMETERS = re.compile(r"\bfunction\b[^(){};]{0,80}\(([^()]{0,400})\)|\(([^()]{0,400})\)\s*(?::[^=(){};]{0,80})?=>|(?<![\w$])([A-Za-z_$][\w$]*)\s*=>")


def _style_constants(source: SourceFile) -> Dict[str, Optional[Set[str]]]:
    """The properties set by each object that a constant of this file stands for; None when they cannot all be read, when it is set
    again or filled in later, or when a parameter has the same name."""
    code, out = source.scan.code, {}  # type: str, Dict[str, Optional[Set[str]]]
    for m in _SET_AGAIN.finditer(code):
        if not m.group(1):
            out[m.group(2) or m.group(3)] = None
    for m in _PARAMETERS.finditer(code):
        out.update(dict.fromkeys(re.findall(r"[A-Za-z_$][\w$]*", m.group(m.lastindex or 0))))
    for m in _OBJECT_CONSTANT.finditer(code):
        known = out.get(m.group(1), set())  # the same name in two components of a file: whatever either of them sets
        if known is None:
            continue
        text = code[m.end():m.end() + MAX_EXPRESSION]
        entries = object_entries(text[:closing(text, 0)])
        keys = None if entries is None else [key for key, _ in entries]
        out[m.group(1)] = None if keys is None or None in keys else known | {css_name(key) for key in keys if key}
    return out


def _sized_inline(source: SourceFile, node: Node, constants: StyleConstants) -> bool:
    """Does the inline style, or a constant of this file that it stands for, set the size or the place? Yes when it cannot be read."""
    style = inline_style(node)
    sets = set(style.computed)
    if style.opaque:
        if source.rel not in constants:
            constants[source.rel] = _style_constants(source)
        named = [_NAME_ALONE.match(a.value or "") for a in node.attrs if a.name.lower().endswith("style")]
        kept = constants[source.rel].get(named[0].group(1)) if len(named) == 1 and named[0] else None
        if kept is None:
            return True
        sets |= kept
    return bool(sets & {"height", "block-size", "aspect-ratio", "position"}) or _reserves({d.prop: d.value.strip().lower() for d in style.decls})


def _held(ctx: Context, source: SourceFile, node: Node, index: Dict[str, List[Selector]], constants: StyleConstants, loose: bool) -> bool:
    """Does a utility, an inline style or a rule give this element a height, or take it out of the flow? ``loose``: what is
    around the element is written somewhere else, so any rule for such an element may be about this one."""
    tokens = ctx.tokens(node)
    if any(_PLACED.match(split_variants(t)[1]) for t in tokens) or _sized_inline(source, node, constants):
        return True
    classes = set(tokens)
    found = [s for key in [node.lname, "#"] + ["." + c for c in classes] for s in index.get(key, ())[:MAX_CANDIDATES + 1]]
    # with more candidates than that, the benefit of the doubt: pages times rules must stay linear
    return len(found) > MAX_CANDIDATES or any(matches(node, selector, classes, ctx.tokens) or loose and compound_matches(node, selector.compounds[-1], classes)
                                              for selector in found)


def _sizes_images(token: str) -> bool:
    return "img" in token and "[" in token


def _images(ctx: Context) -> None:
    if ctx.project.partial_styles:  # the size may be in a stylesheet that was not read
        return
    sizing = _image_sizing_selectors(ctx)
    defined = {c for entry in ctx.entries for text in entry.rule.selectors for part in parse_selector(text).compounds for c in part.classes}
    by_class = {}  # type: Dict[str, bool]  # does a class of this file size the images inside, as [&_img]:h-full does?
    constants = {}  # type: StyleConstants
    for source, node in ctx.nodes():
        if node.lname != "img" or not is_dom(node, source.dialect) or node.spread or node.in_svg or node.has("hidden"):
            continue
        if node.has("width") and node.has("height"):
            continue
        near = [node] + [n for n in itertools.islice(node.ancestors(), 3) if n.lname != "template"]
        loose = len(near) == 1 and not source.is_document  # returned by a component, or kept in a constant
        if loose and source.rel not in by_class:
            by_class[source.rel] = any(map(_sizes_images, (t for n in source.scan.nodes for t in ctx.tokens(n))))
        if any(classes_of(n).opaque or element_tag(n, source.dialect) is None for n in near[:3]):
            continue  # computed classes, or a component that may frame the image
        if any(t not in defined and not _UTILITY.match(split_variants(t)[1]) for n in near[:2] for t in ctx.tokens(n)):
            continue  # a class nothing here defines
        if loose and by_class[source.rel] or any(map(_sizes_images, (t for n in near[1:] for t in ctx.tokens(n)))) or any(_held(ctx, source, n, sizing, constants, loose) for n in near):
            continue
        ctx.add("PERF-001", source.rel, node.line)


def _hero_image(ctx: Context, source: SourceFile, images: List[Node]) -> Optional[Node]:
    def labelled(node: Node) -> bool:
        return any(_HERO.search(" ".join(ctx.tokens(n)) + " " + (n.static("id") or "")) for n in [node] + list(node.ancestors()))

    def small(node: Node) -> bool:
        width = node.static("width") or ""
        return width.isdigit() and int(width) < 400

    images = [n for n in images if not _NOT_HERO.search(" ".join(ctx.tokens(n) + [n.static("src") or "", n.static("alt") or ""]))]
    for node in images:
        if not small(node) and (labelled(node) or _HERO.search((node.static("src") or "").rsplit("/", 1)[-1])):
            return node
    if source.is_document and images:
        first = images[0]
        width = first.static("width") or ""
        early = not any(n.lname in ("h2", "h3") and n.line < first.line for n in source.scan.nodes)
        in_top = any(a.lname in ("header", "main") for a in first.ancestors())
        if early and in_top and width.isdigit() and int(width) >= 800:
            return first
    return None


def _heroes(ctx: Context) -> None:
    for source in ctx.scripted():
        images = [n for n in source.scan.nodes if (n.lname == "img" and is_dom(n, source.dialect)) or (n.name == "Image" and "next/image" in source.text)]
        hero = _hero_image(ctx, source, images)
        if hero is None or hero.spread:
            continue
        lazy = (hero.static("loading") or "").lower() == "lazy"
        hinted = (hero.static("fetchpriority", "fetchPriority") or "").lower() == "high" or hero.has("priority")
        if lazy:
            ctx.add("PERF-009", source.rel, hero.line)
        elif not hinted and source.is_document:
            preloaded = any((n.static("rel") or "") == "preload" and (n.static("as") or "") == "image" for n in source.scan.find("link"))
            if not preloaded:
                ctx.add("PERF-010", source.rel, hero.line)
        elif not hinted and hero.name == "Image":
            ctx.add("PERF-010", source.rel, hero.line, "hero <Image> without the priority prop")


# --- fonts ----------------------------------------------------------------------

def font_requests(ctx: Context) -> List[Tuple[SourceFile, int, str]]:
    """Google Fonts stylesheet URLs that the project actually loads (not ones in comments)."""
    out = []  # type: List[Tuple[SourceFile, int, str]]
    for source in ctx.sources:
        if source.dialect is not None:
            for node in source.scan.find("link"):
                href = node.static("href") or ""
                if "preconnect" in (node.static("rel") or "") or "dns-prefetch" in (node.static("rel") or ""):
                    continue
                for url in _FONT_URL.findall(href):
                    out.append((source, node.line, url))
            for _, line, value in source.scan.strings:
                if not any(o[0] is source and o[1] == line for o in out):
                    out.extend((source, line, url) for url in _FONT_URL.findall(value) if source.dialect in ("js", "jsx"))
        for sheet in source.sheets:
            stack = [sheet.root]
            while stack:
                block = stack.pop()
                stack.extend(block.children)
                for name, params, line in block.statements:
                    if name == "import":
                        out.extend((source, line, url) for url in _FONT_URL.findall(params))
    return out


def _fonts(ctx: Context) -> None:
    requests = [(source.rel, line, url.replace("&amp;", "&")) for source, line, url in font_requests(ctx)]
    for rel, line, url in requests:
        # icon fonts are better off without: while one loads, "swap" shows the name of each icon as text
        asked = [name for spec in parse_qs(urlsplit(url).query).get("family", []) for name in spec.split("|")]
        if asked and all(name.startswith(("Material Icons", "Material Symbols")) for name in asked):
            continue
        # a URL put together at run time is not all here; display=block and auto are choices someone wrote
        if not re.search("[?&]display=|\\$\\{|\\{\\{|…|[?=&](?:var\\(--js-expr[\\w$-]*\\))?$", url):
            ctx.add("PERF-008", rel, line)
    for page in ctx.per_page(requests):
        families = set()  # type: Set[str]
        weights = set()  # type: Set[Tuple[str, str]]
        for _, _, url in page:
            for spec in parse_qs(urlsplit(url).query).get("family", []):
                for part in spec.split("|"):
                    name, _, axes = part.partition(":")
                    if "var(" in name:  # filled in at run time
                        continue
                    families.add(name)
                    values = axes.split("@")[-1] if axes else "400"
                    weights.update((name, v) for v in re.split(r"[;,]", values) if v)
        if len(families) > 2 or len(weights) > 6:
            ctx.add("PERF-012", page[0][0], page[0][1], "%d web font families and %d styles requested" % (len(families), len(weights)), once=True)
    for source in ctx.scripted():
        if not source.is_document:
            continue
        links = list(source.scan.find("link"))
        loads = [n for n in links if "fonts.googleapis.com/css" in (n.static("href") or "") and "preconnect" not in (n.static("rel") or "")]
        if loads and not any("preconnect" in (n.static("rel") or "") and re.search(r"fonts\.(?:googleapis|gstatic)\.com", n.static("href") or "") for n in links):
            ctx.add("PERF-011", source.rel, loads[0].line)


# --- rendering cost ---------------------------------------------------------------

def _will_change(ctx: Context) -> None:
    found = []  # type: List[Tuple[str, int]]
    for entry, d in ctx.declarations():
        if d.prop == "will-change" and d.value.strip().lower() != "auto" and not entry.keyframes():
            found.append((entry.source.rel, d.line))
    for source, node in ctx.nodes():
        found.extend((source.rel, d.line) for d in inline_decls(node) if d.prop == "will-change" and d.value != "auto")
        found.extend((source.rel, node.line) for u in (split_variants(t)[1] for t in ctx.tokens(node)) if u.startswith("will-change-") and u != "will-change-auto")
    for page in ctx.per_page(found):
        if len(page) > 3:
            ctx.add("PERF-003", page[3][0], page[3][1], "%d will-change declarations on one page or file" % len(page), once=True)


def _webgl(ctx: Context, dependencies: Set[str]) -> None:
    disabled = ctx.config.get("webgl_enabled") is False
    canvases = []  # type: List[Tuple[str, int, str]]
    evidence = []  # type: List[Tuple[str, int, str]]
    for source in ctx.scripted():
        scan = source.scan
        receivers = set()  # type: Set[str]
        contexts, renderers = [], []  # type: List[Tuple[str, int, str]], List[Tuple[str, int, str]]
        for offset, line, value in scan.strings:
            if value in ("webgl", "webgl2", "experimental-webgl"):
                m = re.search(r"([\w$.\]\)]*?)\??\.getContext\(\s*$", source.text[max(0, offset - 60):offset])
                # a context taken from a throwaway or a test canvas only asks whether WebGL works
                if m and m.group(1) not in receivers and not _PROBE.search(m.group(1)):
                    receivers.add(m.group(1))
                    contexts.append((source.rel, line, "getContext(%s)" % value))
        for first, block in scan.code_blocks:
            lines = cssscan.Lines(block, first)
            for m in re.finditer(r"\bnew\s+(?:THREE\.)?WebGLRenderer\s*\(|\bnew\s+PIXI\.Application\s*\(|\bVANTA\.\w+\s*\(", block):
                renderers.append((source.rel, lines.at(m.start()), m.group(0).rstrip("( ")))
        canvases.extend(renderers if len(renderers) >= len(contexts) else contexts)  # a renderer and the context it is given are one canvas
        types = {m.group(1) for m in _TYPE_IMPORT.finditer(source.text)}
        imported = [(spec, line) for spec, line in scan.imports if WEBGL_PACKAGES.match(spec) and spec not in types]
        specs = {spec for spec, _ in scan.imports}
        for node in scan.nodes:
            if (node.name == "Canvas" and "@react-three/fiber" in specs) or node.name in ("ShaderGradientCanvas", "Spline"):
                canvases.append((source.rel, node.line, "<%s>" % node.name))
            if node.lname == "script" and _WEBGL_CDN.search(node.static("src") or ""):
                evidence.append((source.rel, node.line, "script %s" % node.static("src")))
        evidence.extend((source.rel, line, "import of %s" % spec) for spec, line in imported[:1])
    if disabled:
        reported = set()  # type: Set[str]
        for path, line, what in evidence + canvases:
            if path not in reported:
                reported.add(path)
                ctx.add("PERF-005", path, line, "%s while webgl_enabled is false" % what)
        libs = sorted(d for d in dependencies if WEBGL_PACKAGES.match(d))
        if libs and not reported:
            ctx.add("PERF-005", "package.json", 1, "3D libraries are dependencies while webgl_enabled is false: %s" % ", ".join(libs), severity="warning")
        return
    budget = (ctx.config.get("performance_budget") or {}).get("max_webgl_canvases", 1)
    for page in ctx.per_page(canvases) if isinstance(budget, int) else ():
        if len(page) > budget:
            ctx.add("PERF-004", page[budget][0], page[budget][1], "%d WebGL canvases on one page or file (budget %d)" % (len(page), budget), once=True)


def _pixel_ratio(ctx: Context) -> None:
    """A renderer or a WebGL canvas sized at whatever the screen's pixel ratio is. Other uses of the value are fine."""
    for source in ctx.scripted():
        code = source.scan.code
        if "devicePixelRatio" not in code:
            continue
        names = ["devicePixelRatio"] + [m.group(1) for m in re.finditer(r"\b(\w+)\s*=\s*(?:window\.)?devicePixelRatio(?:\s*\|\|\s*1)?\s*(?:[;,\n]|$)", code)]
        ratio = r"(?:window\.)?(?:%s)\b" % "|".join(map(re.escape, names[:8]))
        used = r"setPixelRatio\(\s*RATIO(?:\s*\|\|\s*1)?\s*\)|\bdpr\s*:\s*RATIO"
        if re.search(r"""\bWebGLRenderer\b|getContext\(\s*["'](?:experimental-)?webgl""", source.text):
            used += r"|\.(?:width|height)\s*=\s*[^;\n]{0,80}RATIO"
        for node in source.scan.nodes:
            dpr = node.attr("dpr")
            if dpr is not None and re.match(r"\s*%s(?:\s*\|\|\s*1)?\s*$" % ratio, dpr.value or ""):
                ctx.add("PERF-006", source.rel, node.line)
        for first, block in source.scan.code_blocks:
            lines = cssscan.Lines(block, first)
            for m in re.finditer(used.replace("RATIO", ratio), block):
                ctx.add("PERF-006", source.rel, lines.at(m.start()))


# --- package.json ------------------------------------------------------------------

def read_dependencies(ctx: Context, above: Optional[Path] = None) -> Set[str]:
    """Names in package.json "dependencies"; problems with the evaluated project's file become findings, never crashes."""
    path = (above or ctx.project.base) / "package.json"
    if not path.is_file():
        return set()
    problem, data = "", None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, ValueError, RecursionError):
        problem = "package.json is not readable JSON"
    deps = data.get("dependencies") if isinstance(data, dict) else None
    if not problem and not isinstance(data, dict):
        problem = "package.json is not a JSON object"
    elif deps is not None and not isinstance(deps, dict):
        problem = "\"dependencies\" in package.json is not an object"
    if problem and above is None:
        ctx.add("TECH-004", "package.json", 1, problem)
    return set(str(k) for k in deps) if isinstance(deps, dict) else set()


def _allowed_dependencies(ctx: Context, deps: Set[str]) -> None:
    heavy = sorted(d for d in deps if d in HEAVY_LIBS)
    allowed = ctx.config.get("allowed_dependencies", "minimal")
    message = ""
    if isinstance(allowed, list):
        extra = sorted(d for d in heavy if d not in allowed)
        if extra:
            message = "dependencies not in allowed_dependencies: %s" % ", ".join(extra)
    elif allowed == "none" and heavy:
        message = "animation/3D libraries present but allowed_dependencies is none: %s" % ", ".join(heavy)
    elif allowed == "minimal" and len(heavy) > 3:
        message = "%d heavy animation/3D libraries (%s)" % (len(heavy), ", ".join(heavy))
    if message:
        ctx.add("PERF-007", "package.json", 1, message)


def check(ctx: Context) -> None:
    deps = read_dependencies(ctx)
    _images(ctx)
    _heroes(ctx)
    _fonts(ctx)
    _will_change(ctx)
    _webgl(ctx, deps)
    _pixel_ratio(ctx)
    _allowed_dependencies(ctx, deps)
