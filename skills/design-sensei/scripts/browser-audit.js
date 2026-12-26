/*
 * Design Sensei browser audit. No dependencies, returns a JSON-serialisable object.
 *
 * The file is one expression that yields a promise, so evaluate it as it is:
 * Playwright:  const report = await page.evaluate(fs.readFileSync(path, "utf8"));
 * DevTools:    paste the file into the console (await the result)
 * Browser MCP tools: see "Run the browser audit" in references/critique-loop.md.
 *
 * Run it on the rendered page, at a phone width first. Scroll to the end and back before: content that fades in is not
 * there to measure until then. The audit moves the focus to each control and away again, so the page's own focus and blur
 * handlers run, always in pairs; it closes the dialogs that open meanwhile and names them ("closedDialogs"), restores focus,
 * selection and window scroll, and takes its stylesheet away again. It reads open shadow roots, not frames or closed ones.
 * "unverified" entries (their "reasons" say why) still need your eyes, as does what "skipped" and "notInspected" count. A
 * section that failed holds an "error", and its "summary" counts are null.
 */
(async () => {
  "use strict";
  const LIMIT = 25; // entries listed per finding; totals count everything found
  // Beyond these the audit would take too long on a large page. What they leave out is counted, never dropped.
  const MAX_ELEMENTS = 30000, MAX_TEXTS = 3000, MAX_TARGETS = 800, MAX_FOCUS = 100;
  const LETTERS = /[\p{L}\p{N}]/u;
  const NOT_TEXT = /^(script|style|noscript|option|title|desc)$/i;

  // A form field named "children" or "tagName" hides that property of its form, <img name="body"> hides
  // document.body, and a custom element can define its own: read through the DOM's prototypes instead.
  const native = (type, name) => {
    const d = Object.getOwnPropertyDescriptor(type.prototype, name);
    return Function.prototype.call.bind(d.get || d.value);
  };
  const [childNodes, parentElement, parentNode, textContent, contains, rootOf, position, append] =
    ["childNodes", "parentElement", "parentNode", "textContent", "contains", "getRootNode", "compareDocumentPosition", "appendChild"].map((name) => native(Node, name));
  const [localName, children, classList, shadowRoot, assignedSlot, previous, next, matches, attr, hasAttribute, rectOf, prepend] =
    ["localName", "children", "classList", "shadowRoot", "assignedSlot", "previousElementSibling", "nextElementSibling", "matches", "getAttribute", "hasAttribute", "getBoundingClientRect", "prepend"].map((name) => native(Element, name));
  const [scrollWidth, clientWidth, scrollLeft, scrollTop, scrollTo] = ["scrollWidth", "clientWidth", "scrollLeft", "scrollTop", "scrollTo"].map((name) => native(Element, name));
  const zoomOf = "currentCSSZoom" in Element.prototype ? native(Element, "currentCSSZoom") : () => 1;
  const ofDocument = (name, ...args) => native(Document, name)(document, ...args);
  const act = (el, name, options) => native([SVGElement, window.MathMLElement].find((type) => type && el instanceof type) || HTMLElement, name)(el, options);
  const animate = (el, frames, options) => native(Element, "animate")(el, frames, options);
  const hostOf = (node) => (node instanceof ShadowRoot ? node.host : null);
  const doc = ofDocument("documentElement");
  const body = ofDocument("body"); // an SVG document has none
  const root = body || doc;
  const vw = doc.clientWidth;
  const vh = window.innerHeight;
  const css = (el) => getComputedStyle(el);
  const px = (value) => parseFloat(value) || 0;
  const area = (left, top, right, bottom) => ({ left, top, right, bottom, width: right - left, height: bottom - top });
  const union = (a, b) => area(Math.min(a.left, b.left), Math.min(a.top, b.top), Math.max(a.right, b.right), Math.max(a.bottom, b.bottom));

  // ---- the tree as rendered ------------------------------------------------
  // an open shadow root stands in for its host's children, and slotted content sits at its slot
  const childNodesOf = (el) => (!shadowRoot(el) && el instanceof HTMLSlotElement && el.assignedNodes().length ? el.assignedNodes() : [...childNodes(shadowRoot(el) || el)]);
  const elements = []; // below root, in rendered order
  const textNodes = []; // [text node, the element whose style it takes]
  const unseen = new Set(); // elements past MAX_ELEMENTS that hold text
  let skipped = 0;
  const collect = (node, kept) => {
    for (const child of childNodesOf(node)) {
      if (child instanceof Element) {
        const room = elements.length < MAX_ELEMENTS;
        if (room) elements.push(child);
        else skipped++;
        collect(child, room);
      } else if (child instanceof Text) {
        if (kept) textNodes.push([child, node]);
        else if (LETTERS.test(textContent(child)) && !NOT_TEXT.test(localName(node))) unseen.add(node);
      }
    }
  };
  collect(root, true);
  const scopes = [document, ...elements.map(shadowRoot).filter(Boolean)];
  // those of the document leave out what is inside a shadow root
  const animations = () => scopes.flatMap((scope) => (scope === document ? ofDocument("getAnimations") : scope.getAnimations()));
  const up = (el) => assignedSlot(el) || parentElement(el) || hostOf(parentNode(el));
  const chain = (el) => {
    const out = [];
    for (let node = el; node; node = up(node)) out.push(node);
    return out;
  };
  const within = (outer, inner) => contains(outer, inner) || chain(inner).includes(outer);
  const query = (wanted) => elements.filter((el) => matches(el, wanted));
  const descendants = (el, limit, out = []) => { // the first of them
    for (const node of childNodesOf(el)) {
      if (out.length >= limit) break;
      if (node instanceof Element) descendants(node, limit, (out.push(node), out));
    }
    return out;
  };
  const siblings = (el, step, limit) => { // the nearest ones before or after it, each with what it starts with
    const out = [];
    for (let node = step(el); node && limit--; node = step(node)) out.push(node, ...descendants(node, 5));
    return out;
  };

  const selector = (el) => {
    const parts = [];
    for (let node = el; node && node !== body && parts.length < 3; node = parentElement(node)) {
      const tag = localName(node), id = attr(node, "id"), parent = parentElement(node);
      if (id) {
        parts.unshift(tag + "#" + id);
        break;
      }
      const cls = [...classList(node)].slice(0, 2).join(".");
      const same = parent ? [...children(parent)].filter((c) => localName(c) === tag) : [];
      parts.unshift(tag + (cls && "." + cls) + (same.length > 1 ? ":nth-of-type(" + (same.indexOf(node) + 1) + ")" : ""));
    }
    const path = parts.join(" > ") || localName(el);
    const host = hostOf(rootOf(el));
    return host ? selector(host) + " >>> " + path : path;
  };

  // overflow clips only what a box contains: an absolutely or fixed positioned one escapes a static (untransformed) parent
  const traps = (s) => s.transform !== "none" || s.perspective !== "none" || s.filter !== "none" || /paint|layout|strict|content/.test(s.contain) || /transform|perspective|filter/.test(s.willChange);
  const escapes = (position, s) => (position === "fixed" || (position === "absolute" && s.position === "static")) && !traps(s);
  // the overflow of <html>, and of <body> when <html> has none of its own, belongs to the viewport
  const viewportOverflow = (node) => node === doc || (node === body && css(doc).overflowX === "visible" && css(doc).overflowY === "visible");

  // Rendered (not display:none, hidden, skipped or in a closed <details>) and, unless perceived is false (assistive
  // technology still reads it), not transparent (unless that is asked for), collapsed or clipped away either.
  const shown = (el, perceived = true, transparent = false) => {
    let child = null;
    let position = css(el).position; // of the box that the next containing block has to hold
    for (const node of chain(el)) {
      const s = css(node);
      if (s.display === "none") return false;
      if (child && (s.contentVisibility === "hidden" || (localName(node) === "details" && !hasAttribute(node, "open") && localName(child) !== "summary"))) return false;
      if (perceived && !transparent && parseFloat(s.opacity) < 0.05) return false;
      if (perceived && child && s.display !== "contents" && !escapes(position, s)) {
        if (/hidden|clip/.test(s.overflowY) && !viewportOverflow(node) && rectOf(node).height <= 1) return false; // collapsed
        position = s.position;
      }
      if (perceived && (s.clip === "rect(0px, 0px, 0px, 0px)" || s.clipPath === "inset(50%)")) return false;
      child = node;
    }
    return css(el).visibility === "visible";
  };
  const onPage = (r) => r.right + window.scrollX > 0 && r.bottom + window.scrollY > 0;
  // and has a box of its own, larger than a 1px "screen reader only" one
  const visible = (el) => {
    const r = rectOf(el);
    return r.width > 1 && r.height > 1 && onPage(r) && shown(el);
  };
  // In the accessibility tree: a screen-reader-only clip still counts, aria-hidden and inert do not.
  const exposed = (el) => shown(el, false) && !chain(el).some((n) => attr(n, "aria-hidden") === "true" || hasAttribute(n, "inert"));

  const tally = (reasons = {}, unverified = 0) => ({ // what could not be measured, by reason
    add: (why, n = 1) => n && ((reasons[why] = (reasons[why] || 0) + n), (unverified += n)),
    report: () => ({ unverified, ...(unverified && { reasons }) }),
  });
  const frames = () => query("iframe, object, embed").filter(visible).length;

  // ---- horizontal overflow -------------------------------------------------
  const overflow = () => {
    const width = Math.max(doc.scrollWidth, root.scrollWidth);
    // a right-to-left (or vertical-rl) page grows to the left
    const flow = css(root);
    const leftward = flow.writingMode === "horizontal-tb" ? flow.direction === "rtl" : flow.writingMode.endsWith("-rl");
    const sticksOut = (left, right) => (leftward ? left + window.scrollX < -1 : right + window.scrollX > vw + 1);
    const clips = (el) => {
      let position = css(el).position;
      for (let p = up(el); p && p !== body && p !== doc; p = up(p)) {
        const s = css(p);
        if (s.display === "contents") continue;
        if (escapes(position, s)) continue;
        if (/auto|scroll|hidden|clip/.test(s.overflowX)) return true;
        position = s.position;
      }
      return false;
    };
    let offenders = [];
    const name = (el, left, w) => ({ selector: selector(el), right: Math.round(left + w), width: Math.round(w), ...(leftward && { left: Math.round(left) }) });
    if (width > vw + 1) {
      const found = new Set();
      for (const el of elements) {
        const r = rectOf(el);
        if (r.width === 0 || !sticksOut(r.left, r.right) || css(el).position === "fixed" || clips(el)) continue;
        found.add(el);
        if (!found.has(up(el))) offenders.push(name(el, r.left, r.width));
      }
      if (!offenders.length) {
        // nothing's box sticks out: look for content (a long word, say) spilling out of one that fits
        const spilling = elements.filter((el) => {
          const r = rectOf(el), w = scrollWidth(el);
          return w > clientWidth(el) + 1 && css(el).overflowX === "visible" && sticksOut(r.right - w, r.left + w) && !clips(el);
        });
        offenders = spilling.filter((el) => !spilling.some((o) => o !== el && within(el, o)))
          .map((el) => name(el, leftward ? rectOf(el).right - scrollWidth(el) : rectOf(el).left, scrollWidth(el)));
      }
    }
    return { documentWidth: width, viewportWidth: vw, overflows: width > vw + 1, offenders: offenders.slice(0, LIMIT), unexplained: width > vw + 1 && !offenders.length };
  };

  // ---- contrast ------------------------------------------------------------
  const make = (tag) => ofDocument("createElementNS", "http://www.w3.org/1999/xhtml", tag);
  const canvas = make("canvas");
  canvas.width = canvas.height = 1;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  const cache = new Map();
  const rgba = (value) => {
    // Let the browser convert any CSS colour (oklch, lab, color()) to sRGB.
    if (!cache.has(value)) {
      ctx.clearRect(0, 0, 1, 1);
      ctx.fillStyle = "rgba(0,0,0,0)";
      ctx.fillStyle = value;
      ctx.fillRect(0, 0, 1, 1);
      const d = ctx.getImageData(0, 0, 1, 1).data;
      cache.set(value, [d[0], d[1], d[2], d[3] / 255]);
    }
    return cache.get(value);
  };
  const composite = (top, under) => {
    const a = top[3] + under[3] * (1 - top[3]);
    if (!a) return [0, 0, 0, 0];
    return [0, 1, 2].map((i) => (top[i] * top[3] + under[i] * under[3] * (1 - top[3])) / a).concat(a);
  };
  const luminance = (c) => {
    const [r, g, b] = [0, 1, 2].map((i) => {
      const v = c[i] / 255;
      return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const ratio = (a, b) => {
    const [x, y] = [luminance(a), luminance(b)].sort((m, n) => n - m);
    return (x + 0.05) / (y + 0.05);
  };
  const hex = (c) => "#" + [0, 1, 2].map((i) => Math.round(c[i]).toString(16).padStart(2, "0")).join("");

  // What a colour comes to on this page.
  const drawnAs = (property, colour) => {
    const probe = make("span");
    probe.style.cssText = `display: none !important; color-scheme: inherit !important; ${property}: ${colour} !important`;
    append(doc, probe);
    const drawn = css(probe).getPropertyValue(property);
    probe.remove();
    return drawn;
  };
  const attempt = (step) => { try { return step(); } catch (error) { return error; } };
  const forcedColours = attempt(() => drawnAs("color", "rgb(1, 2, 3)") !== "rgb(1, 2, 3)") === true; // Windows contrast themes and the like

  // Read once per element during the contrast pass, which changes nothing on the page.
  const remember = (read, known = new Map()) => (node) => (known.has(node) ? known : known.set(node, read(node))).get(node);
  const MEDIA = /^(img|video|canvas|iframe|object|embed)$/;
  const SHAPES = /^(rect|circle|ellipse|path|polygon|polyline|line|image|use)$/;
  const pseudoLayer = (el, r) => ["::before", "::after"].some((which) => {
    const s = getComputedStyle(el, which);
    return !/^(none|normal)$/.test(s.content) && /absolute|fixed/.test(s.position) && parseFloat(s.width) >= r.width / 2 && parseFloat(s.height) >= r.height / 2 &&
      (rgba(s.backgroundColor)[3] > 0 || s.backgroundImage !== "none");
  });
  const COLOUR = /[a-z-]+\([^()]*\)/i; // computed colours are functions
  const shadowsOf = (value) => (value === "none" ? [] : value.split(/,\s*(?![^()]*\))/).map((shadow) => {
    const [x, y, blur, spread = 0] = (shadow.replace(COLOUR, "").match(/-?[\d.]+(?=px)/g) || []).map(Number);
    return { x, y, blur, spread, inset: shadow.includes("inset"), colour: (shadow.match(COLOUR) || ["black"])[0] };
  }));
  // an inset shadow can paint the whole box, as a border drawn that way does not
  const fills = (s, r) => shadowsOf(s.boxShadow).some(({ x, y, spread, inset }) => inset && (Math.abs(x) + spread >= r.width / 2 || Math.abs(y) + spread >= r.height / 2));
  // Why what is drawn differs from the computed colours, if it does.
  const altered = (s, r, alpha) => (s.mixBlendMode !== "normal" ? "blend mode" : s.filter !== "none" || (s.backdropFilter !== "none" && alpha < 0.999) ? "filter"
    : fills(s, r) ? "inset shadow" : null);
  // Elements whose colours are in motion: a reveal on scroll, a theme transition, a pulse.
  const recolouring = () => new Set(animations().filter((a) => a.playState === "running" && a.effect && !a.effect.pseudoElement &&
    a.effect.getKeyframes().some((frame) => Object.keys(frame).some((key) => /^(opacity|color|background|filter|fill|visibility)/.test(key)))).map((a) => a.effect.target));
  const box = remember((node) => {
    const s = css(node), r = rectOf(node), colour = rgba(s.backgroundColor), image = s.backgroundImage !== "none";
    return { r, contents: s.display === "contents", image, colour, paints: image || colour[3] > 0, opacity: parseFloat(s.opacity),
      altered: altered(s, r, colour[3]), covered: s.display !== "contents" && pseudoLayer(node, r) };
  });
  const stacking = remember((node) => { // null for a box in the flow
    if (matches(node, ":modal, :popover-open")) return Infinity; // the top layer
    const s = css(node);
    return s.position === "static" ? null : s.zIndex === "auto" ? 0 : parseInt(s.zIndex, 10);
  });
  const lineage = remember((node) => chain(node).reverse()); // from <html> down

  // The colour of a letter and of the background beside it, composited ancestor by ancestor so that the
  // opacity of a group fades its background as well as its text. A string says why they cannot be read.
  const paint = (el, ink, under, moving) => {
    let text = ink, behind = [0, 0, 0, 0];
    for (let node = el; node; node = up(node)) {
      if (moving.has(node)) return "colours are animating";
      const b = box(node);
      if (b.contents) continue; // no box, so no background and no opacity
      if (b.altered) return b.altered;
      if (b.image && behind[3] < 0.999) return "background image or gradient";
      text = composite(text, b.colour);
      behind = composite(behind, b.colour);
      text = [text[0], text[1], text[2], text[3] * b.opacity];
      behind = [behind[0], behind[1], behind[2], behind[3] * b.opacity];
    }
    return { fg: composite(text, under), bg: composite(behind, under) };
  };

  // ---- what else is drawn where the text is ---------------------------------
  const paints = (el) => {
    const r = rectOf(el);
    if (r.width <= 1 || r.height <= 1 || el === doc) return false;
    const s = css(el);
    return (MEDIA.test(localName(el)) || (el instanceof SVGElement && SHAPES.test(localName(el)) && s.fill !== "none") ||
      rgba(s.backgroundColor)[3] > 0.01 || s.backgroundImage !== "none" || s.backdropFilter !== "none" || pseudoLayer(el, r)) && shown(el);
  };
  const meets = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
  const inside = (t, r) => {
    const x = (t.left + t.right) / 2, y = (t.top + t.bottom) / 2;
    return x >= r.left && x <= r.right && y >= r.top && y <= r.bottom;
  };
  // Whether `other` is stacked below `ground`. Compares the two branches under their common ancestor by the level of the
  // outermost positioned box of each (negative, in flow, positioned, raised), then by document order.
  const isUnder = (other, ground) => {
    const a = lineage(other), b = lineage(ground);
    let i = 0;
    while (i < a.length && a[i] === b[i]) i++;
    if (i === a.length || i === b.length) return false; // one holds the other
    const level = (branch) => branch.slice(i).map(stacking).find((z) => z !== null) ?? -0.5;
    const x = level(a), y = level(b);
    return x < y || (x === y && Boolean(position(a[i], b[i]) & Node.DOCUMENT_POSITION_FOLLOWING));
  };
  // True when the background colour cannot be read off the ancestors: the text lies outside a coloured one,
  // or something that is not an ancestor (a sibling, a child layer, a picture) is drawn in the same place.
  const overlapped = (el, rects, painters) => {
    const own = new Set(chain(el));
    let ground = null; // the nearest opaque ancestor: what is wholly under it does not matter
    for (const node of own) {
      // the background of <html>, or else of <body>, covers the whole canvas
      if (node === doc || (node === body && !box(doc).paints)) break;
      const b = box(node);
      if (b.contents) continue;
      if (b.covered) return true;
      if (b.paints && !(node instanceof SVGElement)) {
        if (rects.some((t) => !inside(t, b.r))) return true;
        if (b.colour[3] >= 0.999 && !ground) ground = node;
      }
    }
    const around = rects.reduce(union);
    // latest in the document first: that is what lies on top, so a covered text is settled soonest
    for (let i = painters.length - 1; i >= 0; i--) {
      const { el: other, r } = painters[i];
      if (!meets(around, r) || !rects.some((t) => meets(t, r)) || own.has(other)) continue;
      if (within(el, other) && stacking(other) === null) continue;
      if (!(ground && !within(ground, other) && isUnder(other, ground))) return true;
    }
    return false;
  };

  const inkOf = (el, s, pseudo) => {
    const svg = el instanceof SVGElement;
    if (svg ? s.fill === "none" || s.fill.startsWith("url(") : s.webkitBackgroundClip === "text") return null;
    // the fill is the text's colour unless a page overrides it, but it does not tell what forced colours make of either
    const [r, g, b, a] = rgba(svg ? s.fill : forcedColours ? s.color : s.webkitTextFillColor);
    const alpha = a * (svg ? parseFloat(s.fillOpacity) : pseudo ? parseFloat(s.opacity) : 1);
    return alpha ? [r, g, b, alpha] : null;
  };

  // What a form control shows as text without a text node: [what to report, the pseudo-element that draws it].
  const typed = (el) => {
    const tag = localName(el);
    if (tag === "select") return el.selectedOptions[0] && [el.selectedOptions[0].label];
    if (tag !== "textarea" && (tag !== "input" || /^(hidden|checkbox|radio|range|color|image|file)$/.test(el.type))) return;
    if (/^(button|submit|reset)$/.test(el.type)) return [el.value || (el.type === "button" ? "" : el.type)];
    if (el.value) return ["(entered value)"]; // not echoed: it may be private
    if (/date|time|month|week/.test(el.type)) return ["(empty " + el.type + " field)"];
    return el.placeholder ? [el.placeholder, "::placeholder"] : null;
  };
  const contentBox = (el) => { // where that text is: inside the padding, which is where icons are put
    const s = css(el), r = rectOf(el), inset = (side) => px(s[`padding${side}`]) + px(s[`border${side}Width`]);
    return area(r.left + inset("Left"), r.top + inset("Top"), r.right - inset("Right"), r.bottom - inset("Bottom"));
  };

  const contrast = () => {
    const range = ofDocument("createRange");
    const textsOf = new Map(); // element -> its text nodes
    const painters = elements.filter(paints).map((el) => ({ el, r: rectOf(el) }));
    for (const [node, el] of textNodes) {
      if (!LETTERS.test(textContent(node)) || NOT_TEXT.test(localName(el))) continue;
      if (!textsOf.has(el)) textsOf.set(el, []);
      textsOf.get(el).push(node);
    }
    const boxesOf = (node) => (range.selectNodeContents(node), [...range.getClientRects()]);
    // [element, what to report, the boxes of its letters, pseudo-element]
    const texts = [...textsOf].map(([el, nodes]) => [el, textContent(nodes[0]).trim(), () => nodes.flatMap(boxesOf)]);
    for (const el of elements) {
      const [text, pseudo] = typed(el) || [""];
      if (LETTERS.test(text)) texts.push([el, text, () => [contentBox(el)], pseudo]);
    }
    const under = rgba(drawnAs("background-color", "Canvas")), moving = recolouring(); // the canvas is white, or dark in a dark colour scheme
    const failures = [], missed = tally();
    missed.add("inside a frame", frames());
    missed.add("past the element limit", unseen.size);
    let checked = 0, total = 0;
    for (const [el, text, boxes, pseudo] of texts) {
      const s = css(el);
      const own = rectOf(el);
      if (s.display !== "contents" && (own.width <= 1 || own.height <= 1)) continue;
      const rects = boxes().filter((r) => r.width > 1 && r.height > 1);
      if (!rects.some(onPage) || chain(el).some((n) => matches(n, ":disabled, [aria-disabled='true'], [inert]"))) continue;
      if (!shown(el)) { missed.add("transparent for now", Number(shown(el, true, true))); continue; } // it may still fade in
      if (checked >= MAX_TEXTS) { missed.add("past the text limit"); continue; }
      const style = pseudo ? getComputedStyle(el, pseudo) : s;
      const ink = inkOf(el, style, pseudo);
      let colours = ink ? paint(el, ink, under, moving) : "text colour cannot be read";
      if (localName(el) === "select" && (el.multiple || el.size > 1)) colours = "list box highlight";
      if (typeof colours !== "string" && overlapped(el, rects, painters)) colours = "something else is drawn there";
      if (typeof colours === "string") { missed.add(colours); continue; }
      const { fg, bg } = colours;
      const scale = el instanceof SVGElement && el.getScreenCTM() ? el.getScreenCTM().a : zoomOf(el);
      const size = parseFloat(s.fontSize) * scale;
      const required = size >= 24 || (size >= 18.66 && parseInt(s.fontWeight, 10) >= 700) ? 3 : 4.5;
      const value = ratio(fg, bg);
      const fails = value < required - 0.005;
      if (fails && (style.textShadow !== "none" || px(style.webkitTextStrokeWidth))) { missed.add("text shadow or outline"); continue; }
      checked++;
      if (fails && ++total <= LIMIT) failures.push({ selector: selector(el), text: text.slice(0, 40), ratio: Math.floor(value * 100) / 100, required, fg: hex(fg), bg: hex(bg) });
    }
    return { checked, total, ...missed.report(), failures };
  };

  // ---- tap targets (WCAG 2.2 SC 2.5.8) --------------------------------------
  const TARGETS = "a[href], button, input:not([type=hidden]), select, textarea, summary, [role=button], [role=link], [role=tab], [tabindex]:not([tabindex='-1'])";
  const labelsOf = (el) => (matches(el, "button, input, meter, output, progress, select, textarea") && el.labels ? [...el.labels] : []);

  const hitBox = (el) => {
    const r = rectOf(el);
    const label = labelsOf(el).map(rectOf).find((l) => l.width && l.height);
    return label && /^(checkbox|radio)$/.test(el.type) ? union(r, label) : r;
  };

  // where an absolutely positioned ::before or ::after is: the DOM has no rect for it
  const generatedBox = (el, s) => {
    const holder = chain(el).find((n) => css(n).position !== "static" || traps(css(n))) || doc;
    const from = rectOf(holder), move = new DOMMatrixReadOnly(s.transform), width = px(s.width), height = px(s.height);
    const [x = 0, y = 0] = s.translate === "none" ? [] : s.translate.split(" ").map((v, i) => (v.endsWith("%") ? (px(v) / 100) * (i ? height : width) : px(v)));
    const left = from.left + px(css(holder).borderLeftWidth) + px(s.left) + px(s.marginLeft) + move.e + x;
    const top = from.top + px(css(holder).borderTopWidth) + px(s.top) + px(s.marginTop) + move.f + y;
    return area(left, top, left + width, top + height);
  };
  // A small target's hit area also takes in what sticks out of it: its content (an image in a link), and absolutely
  // positioned children or generated boxes that cover it, the usual way to enlarge a target.
  const reach = (el, r) => {
    if (css(el).position !== "static" && css(el).overflow !== "visible") return r; // clipped to the box
    let all = r;
    const add = (s, b) => { // returns whether to look further inside
      const out = /absolute|fixed/.test(s.position);
      const covers = b.left <= r.left + 1 && b.top <= r.top + 1 && b.right >= r.right - 1 && b.bottom >= r.bottom - 1;
      const counts = s.pointerEvents !== "none" && s.visibility === "visible" && b.width > 0 && b.height > 0 && (!out || covers);
      if (counts) all = union(all, b);
      return counts || !out;
    };
    const walk = (node) => childNodesOf(node).forEach((child) => child instanceof Element && add(css(child), rectOf(child)) && walk(child));
    walk(el);
    for (const s of ["::before", "::after"].map((which) => getComputedStyle(el, which))) {
      if (!/^(none|normal)$/.test(s.content) && s.position === "absolute") add(s, generatedBox(el, s));
    }
    return all;
  };

  const inSentence = (el) => css(el).display === "inline" && parentElement(el) &&
    [...childNodes(parentElement(el))].some((n) => n instanceof Text && textContent(n).trim().length > 1);

  // a checkbox, radio button or slider as large as the browser makes it is exempt
  const sizedByBrowser = (el) => /^(checkbox|radio|range)$/.test(el.type) && css(el).appearance !== "none" && el.computedStyleMap &&
    ["width", "height"].every((name) => String(el.computedStyleMap().get(name)) === "auto");

  const tapTargets = () => {
    const targets = query(TARGETS).filter(visible).map((el) => ({ el, r: hitBox(el) }));
    const small = (r) => r.width < 23.5 || r.height < 23.5;
    const undersized = [];
    let spacingExempt = 0;
    for (const t of targets.slice(0, MAX_TARGETS).filter((t) => small(t.r))) {
      if (inSentence(t.el) || sizedByBrowser(t.el)) continue;
      const full = reach(t.el, t.r);
      if (!small(full)) continue;
      const cx = t.r.left + t.r.width / 2, cy = t.r.top + t.r.height / 2;
      // spacing exception: a 24px circle on the target touches no other target or undersized circle
      const crowded = targets.some((o) => {
        if (o === t || contains(o.el, t.el) || contains(t.el, o.el)) return false;
        const dx = Math.max(o.r.left - cx, 0, cx - o.r.right), dy = Math.max(o.r.top - cy, 0, cy - o.r.bottom);
        if (Math.hypot(dx, dy) < 12) return true;
        return small(o.r) && Math.hypot(o.r.left + o.r.width / 2 - cx, o.r.top + o.r.height / 2 - cy) < 24;
      });
      if (crowded) undersized.push({ selector: selector(t.el), width: Math.round(full.width), height: Math.round(full.height) });
      else spacingExempt++;
    }
    const checked = Math.min(targets.length, MAX_TARGETS);
    return { checked, skipped: targets.length - checked, total: undersized.length, spacingExempt, undersized: undersized.slice(0, LIMIT) };
  };

  // ---- images and layout shift ----------------------------------------------
  // Whether the box is known before the file arrives: true, false, or null where that cannot be told.
  const reserves = (img, s) => {
    const both = hasAttribute(img, "width") && hasAttribute(img, "height");
    const shaped = /\d/.test(s.aspectRatio); // "16 / 9" or "auto 4 / 3"; width and height attributes give one too
    // a broken image is restyled as its alt text, and without computedStyleMap the author's sizes cannot be read
    if (!img.computedStyleMap || (img.complete && !img.naturalWidth && attr(img, "alt"))) {
      return both || (img.style.width && img.style.height) || (shaped && (img.style.width || img.style.height)) ? true : null;
    }
    const map = img.computedStyleMap(), parent = parentElement(img) && css(parentElement(img));
    const given = (name) => !/^(auto|content|min-content|max-content|fit-content)$/.test(String(map.get(name)));
    const basis = parent && /flex/.test(parent.display) && given("flex-basis") && (parent.flexDirection.startsWith("column") ? "height" : "width");
    const width = basis === "width" || given("width"), height = basis === "height" || given("height");
    return (width && height) || (shaped && (width || height));
  };

  const images = () => {
    const list = query("img");
    const missingAlt = [], noReservedSpace = [], lazyAboveFold = [], missed = tally();
    for (const img of list) {
      const name = { selector: selector(img), src: (attr(img, "src") || "").slice(0, 80) };
      const decorative = /^\s*(presentation|none)\b/.test(attr(img, "role")) || chain(img).some((n) => attr(n, "aria-hidden") === "true");
      if (!hasAttribute(img, "alt") && !decorative && !named(img)) missingAlt.push(name);
      const r = rectOf(img);
      if (img.loading === "lazy" && visible(img) && r.top + window.scrollY < vh && r.left < vw && r.right > 0) lazyAboveFold.push(name);
      // nothing moves when an image that is not rendered, or is out of the flow, arrives
      const s = css(img);
      if (/absolute|fixed/.test(s.position) || chain(img).some((n) => css(n).display === "none")) continue;
      const known = reserves(img, s);
      if (known === false) noReservedSpace.push(name);
      if (known === null) missed.add("cannot tell whether CSS sizes it");
    }
    const unknown = missed.report();
    return { total: list.length, missingAlt: missingAlt.slice(0, LIMIT), noReservedSpace: noReservedSpace.slice(0, LIMIT), lazyAboveFold: lazyAboveFold.slice(0, LIMIT), ...(unknown.unverified && unknown) };
  };

  const layoutShift = () => new Promise((resolve) => {
    try {
      let score = 0;
      const add = (entries) => entries.forEach((e) => { if (!e.hadRecentInput) score += e.value; });
      const observer = new PerformanceObserver((list) => add(list.getEntries()));
      observer.observe({ type: "layout-shift", buffered: true });
      setTimeout(() => {
        add(observer.takeRecords());
        observer.disconnect();
        resolve(Math.round(score * 1000) / 1000);
      }, 150);
    } catch (error) {
      resolve(null);
    }
  });

  // ---- focus visibility (best effort) ---------------------------------------
  const seen = (colour) => (rgba(colour)[3] < 0.01 ? "" : colour);
  // the shadows that show: one without a colour, or without offset, blur and spread, draws nothing
  const cast = (value) => shadowsOf(value).filter(({ x, y, blur, spread, colour }) => (x || y || blur || spread > 0) && seen(colour));
  const effects = (value) => value.replace(/drop-shadow\(([a-z-]+\([^()]*\))[^()]*\)/gi, (all, colour) => seen(colour) && all)
    .replace(/none|(brightness|contrast|saturate|opacity)\(1\)|(blur|grayscale|sepia|invert|hue-rotate)\(0(px|deg)?\)/g, "").trim();
  const STILL = /^(none|matrix\(1, 0, 0, 1, 0, 0\)|1|0px|0deg)$/;
  // What an element or its generated box looks like, without what is there but cannot be seen: a transparent ring
  // cannot show where the focus is.
  const look = (node, which) => {
    const s = getComputedStyle(node, which);
    if (which && /^(none|normal)$/.test(s.content)) return null;
    const line = (name) => {
      const [width, style, colour] = ["Width", "Style", "Color"].map((part) => s[name + part]);
      return px(width) > 0 && style !== "none" && seen(colour) ? [width, style, colour] : null;
    };
    // forced colours draw this one in the colour of the text, whatever the style says
    const decoration = (!forcedColours || s.forcedColorAdjust === "none") && s.textDecorationColor;
    return [line("outline") && [line("outline"), s.outlineOffset], ["borderTop", "borderRight", "borderBottom", "borderLeft"].map(line),
      cast(s.boxShadow), seen(s.backgroundColor), s.backgroundImage !== "none" && [s.backgroundImage, s.backgroundPosition, s.backgroundSize],
      seen(s.color), s.fontWeight, cast(s.textShadow),
      s.textDecorationLine !== "none" && [s.textDecorationLine, s.textDecorationStyle, decoration, s.textDecorationThickness, s.textUnderlineOffset],
      s.display, s.visibility, s.opacity, s.clipPath, effects(s.filter), [s.transform, s.translate, s.scale, s.rotate].filter((value) => !STILL.test(value)),
      node instanceof SVGElement && [s.fill, s.stroke, s.strokeWidth], which && [s.content, s.width, s.height, s.top, s.right, s.bottom, s.left]];
  };
  // All that is drawn for a node, part by part, its place first; no parts for one that cannot be seen.
  const partsOf = (node) => (visible(node) ? [rectOf(node), ...look(node), look(node, "::before"), look(node, "::after")].map((part) => JSON.stringify(part)) : []);
  const snapshot = (nodes) => new Map(nodes.map((node) => [node, partsOf(node)]));
  const differing = (a, b) => [...Array(Math.max(a.length, b.length)).keys()].filter((part) => a[part] !== b[part]);
  // Scripts cannot read how the parts of these look, such as the thumb of a slider or the day in a date.
  const DRAWN_BY_BROWSER = "input:is([type=range], [type=color], [type=file], [type=date], [type=time], [type=month], [type=week], [type=datetime-local])";
  const MAX_DEPTH = 30; // boxes around a control: a change further out does not show where the focus is
  const SLOW_MS = 250; // what a script gets to do something about the focus, or a style to go away in
  const MAX_ROUND_MS = 10000; // whoever runs this may not wait for ever, and would then get none of the report
  const MAX_EFFECT_MS = 1000; // an animation that takes longer is no focus style but the page's own, such as the countdown of a message
  const sheetsOf = (scope) => (scope === document ? ofDocument("adoptedStyleSheets") : scope.adoptedStyleSheets);
  const activeIn = (scope) => (scope === document ? ofDocument("activeElement") : scope.activeElement);
  const openDialogs = () => scopes.flatMap((scope) => [...(scope === document ? ofDocument("querySelectorAll", "dialog[open]") : scope.querySelectorAll("dialog[open]"))]);
  const behindDialog = (el) => openDialogs().some((dialog) => matches(dialog, ":modal") && !chain(el).includes(dialog));
  const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  // Lets the page react: scripts often style the focus in a promise, or in the next frame. A tab in the background draws
  // none and slows its timers down, but still delivers messages.
  const nextFrame = () => new Promise((resolve) => {
    if (!ofDocument("hidden")) {
      requestAnimationFrame(() => setTimeout(resolve));
      setTimeout(resolve, 100);
    } else {
      const { port1, port2 } = new MessageChannel();
      port1.onmessage = () => (port1.close(), resolve());
      port2.postMessage(null);
    }
  });

  // Moves the focus without telling the page, except for what it leaves inside one of these.
  const quietly = (step, heard = []) => {
    const names = ["focus", "focusin", "blur", "focusout"];
    const stop = (event) => heard.some((el) => within(el, event.composedPath()[0])) || event.stopImmediatePropagation();
    names.forEach((name) => window.addEventListener(name, stop, true));
    try { step(); } finally { names.forEach((name) => window.removeEventListener(name, stop, true)); }
  };
  // A dialog that the focus has opened would lock the rest of the page: close it, whenever it is seen. That gives the focus
  // back to the control which opened it, so the page must not hear of it. All of them have shown up by the end of the first
  // round, which has tried every control: one that opens later is the page's own and stays.
  const OPENS_DIALOG = "a dialog opens when it gets the focus";
  const byFocus = new Set();
  const spot = (others) => openDialogs().filter((dialog) => !others.includes(dialog)).forEach((dialog) => byFocus.add(dialog));
  const shut = () => {
    const opened = openDialogs().filter((dialog) => byFocus.has(dialog));
    if (opened.length) quietly(() => {
      opened.forEach((dialog) => native(HTMLDialogElement, "close")(dialog));
      const active = activeIn(document);
      if (active && active !== body) attempt(() => act(active, "blur"));
    }, opened);
    return opened.length > 0;
  };
  const shutAll = async (look = () => {}) => {
    for (let round = 0; round < 3 && (look(), shut()); round++) await nextFrame(); // the page may answer by opening it once more
  };

  // One control and what may show that it has the focus.
  const UNSEEN = "not visible when focused";
  // a hidden checkbox or radio is drawn by its label or by an element beside it
  const standInsOf = (el) => (matches(el, "input") ? [el, ...labelsOf(el), ...siblings(el, next, 1)] : [el]);
  const near = (el) => [...new Set([...standInsOf(el), ...siblings(el, previous, 1), ...siblings(el, next, 1), ...chain(el).slice(1, 4), ...descendants(el, 10)])];
  // further away: any box around it, and what is beside one of the nearest
  const far = (el) => {
    const around = chain(el).slice(0, MAX_DEPTH);
    return [...new Set([...standInsOf(el), ...around, ...around.slice(0, 4).flatMap((node) => [...siblings(node, previous, 8), ...siblings(node, next, 8)]), ...descendants(el, 60)])];
  };
  const subject = (el) => {
    const standIns = standInsOf(el);
    const known = new Set(animations());
    // a date field, or the page, scrolls to what has the focus all the same: that moves everything, but shows nothing
    const scrolled = chain(el).map((node) => [node, scrollLeft(node), scrollTop(node)]);
    return {
      standIns,
      focus: () => act(el, "focus", { preventScroll: true, focusVisible: true }),
      problem: () => {
        if (activeIn(rootOf(el)) !== el || !matches(el, ":focus-visible")) return behindDialog(el) ? "behind an open dialog" : "could not be focused";
        return standIns.some(visible) ? null : UNSEEN;
      },
      // A ring may grow and an underline slide in: judge where they end, or half-way when they never do.
      settle: (nodes) => {
        for (const animation of animations()) {
          if (known.has(animation) || !animation.effect || !nodes.includes(animation.effect.target)) continue;
          const { iterations, delay, duration, endTime } = animation.effect.getComputedTiming();
          attempt(() => { // one that follows the scroll position has no end
            if (iterations === Infinity) animation.currentTime = delay + duration / 2;
            else if (endTime <= MAX_EFFECT_MS) animation.finish();
          });
        }
        for (const [node, left, top] of scrolled) if (scrollLeft(node) !== left || scrollTop(node) !== top) scrollTo(node, { left, top, behavior: "instant" });
      },
    };
  };

  // Each of these focuses a control and says whether something shows it: true, false, or why that cannot be told.
  // The first looks at once. Nothing else can run meanwhile, so whatever changes is due to the focus.
  const showsAtOnce = (el, dialogs) => {
    const { standIns, focus, problem, settle } = subject(el);
    const nodes = near(el), rest = snapshot(nodes);
    focus();
    const wrong = problem();
    settle(nodes);
    const lit = snapshot(nodes);
    act(el, "blur");
    if (wrong && wrong !== UNSEEN) return spot(dialogs), shut() ? OPENS_DIALOG : wrong;
    if (!standIns.some((node) => lit.get(node)?.length)) return false; // a script may show it a moment later
    if (nodes.some((node) => differing(rest.get(node), lit.get(node)).length)) return true;
    return matches(el, DRAWN_BY_BROWSER) && "a part that the browser draws may show it";
  };
  // each part of these elements that looked different in another snapshot, and what it was
  const of = (shot, node) => shot.get(node) || [];
  const changes = (before, now) => [...now.keys()].flatMap((node) => differing(of(before, node), of(now, node)).map((part) => ({ node, part, was: of(before, node)[part] })));

  // The second gives scripts the time to react, and the rest of the page as well. So a change counts only when it goes
  // away with the focus: news that arrive stay, a clock goes on. ``left`` finds what the first round has left behind: that
  // shows the focus too if it goes away with it. With "true" comes whether that had taken its time.
  const showsLater = async (el, left, react) => {
    const { standIns, focus, problem, settle } = subject(el);
    const before = far(el), rest = snapshot(before);
    focus();
    await react();
    const wrong = problem();
    const nodes = [...new Set([...before, ...far(el)])]; // with what the focus has added
    settle(nodes);
    const lit = snapshot(nodes);
    const opened = shut();
    const leave = async () => {
      await nextFrame();
      settle(nodes);
      return snapshot(nodes);
    };
    act(el, "blur");
    const first = await leave();
    if (opened) await shutAll();
    if (opened || wrong) return [opened ? OPENS_DIALOG : wrong];
    const touched = changes(rest, lit), earlier = left(lit);
    if (!touched.length && !earlier.length) return [false];
    let gone = await leave(), unsure = false;
    if (touched.some(({ node, part }) => part && of(gone, node)[part] === of(lit, node)[part])) {
      await pause(SLOW_MS); // a style may take its time to go
      gone = await leave();
    }
    for (const { node, part, was, slow } of [...earlier, ...touched]) {
      const now = of(lit, node)[part], after = of(gone, node)[part], still = of(first, node)[part] === after;
      if (after === was) return [true, slow];
      if (part === 0 || after === now || (!still && !standIns.includes(node))) continue; // moved, changed for good, never still
      if (still && standIns.includes(node)) return [true, slow]; // it shows the focus, and something else since: "required"
      unsure = "something around it keeps changing";
    }
    return [unsure];
  };

  // What a script does a moment after the focus came when that had gone again, and so it stays. It takes the focus once more to
  // end it, for as long as the script needs: a blur alone would be one too many for a page that counts them. This finds what
  // has changed by now and is still, and says how long to wait for it.
  const slowly = () => pause(SLOW_MS);
  const aftermath = async (tried, unlit, dialogs) => {
    const look = () => snapshot([...new Set(tried.flatMap(({ el, shows }) => (shows === false ? far : near)(el)))]);
    const atOnce = byFocus.size;
    await nextFrame();
    const soon = look();
    await slowly();
    await shutAll(() => spot(dialogs));
    const patient = byFocus.size > atOnce; // some dialog takes its time to open: any of the controls may be waiting for it
    const settled = look();
    await nextFrame();
    const now = look(), late = new Map(); // by element
    for (const { node, part, was } of changes(unlit, now)) {
      const same = (then) => of(then, node)[part] === of(now, node)[part];
      if (part && same(settled)) late.set(node, [...(late.get(node) || []), { node, part, was, slow: !same(soon) }]);
    }
    const known = (nodes) => nodes.flatMap((node) => late.get(node) || []);
    const left = (shot) => known([...shot.keys()]).filter(({ node, part, was }) => of(shot, node)[part] !== was); // a neighbour may have ended it by now
    return { known, left, patient };
  };

  const focusStyles = async () => {
    // Constructed, so that a CSP without unsafe-inline does not block it, and layered, so that its !important beats
    // the page's. It ends transitions and holds CSS animations still: then only focus changes what is drawn.
    const sheet = new CSSStyleSheet();
    sheet.replaceSync("@layer design-sensei-audit { *, *::before, *::after { transition: none !important; animation-play-state: paused !important; } }");
    let before = activeIn(document);
    while (before && shadowRoot(before) && activeIn(shadowRoot(before))) before = activeIn(shadowRoot(before));
    const held = before && before !== body && before !== doc && { focusVisible: matches(before, ":focus-visible"), preventScroll: true };
    const selection = window.getSelection();
    const picked = selection.rangeCount && [selection.anchorNode, selection.anchorOffset, selection.focusNode, selection.focusOffset];
    const x = window.scrollX, y = window.scrollY;
    const controls = query(TARGETS).filter((el) => !matches(el, ":disabled") && shown(el, false) && !chain(el).some((n) => hasAttribute(n, "inert")) &&
      (attr(el, "tabindex") !== "-1" || visible(el)));
    const noVisibleStyle = [], missed = tally(), dialogs = openDialogs();
    let checked = 0;
    const note = (el, result) => {
      if (typeof result === "string") missed.add(result);
      else checked++;
      if (result === false) noVisibleStyle.push({ selector: selector(el) });
    };
    // content-visibility: auto lays a block out only once something in it has focus, which would pass for a focus style
    const laidOut = elements.filter((el) => css(el).contentVisibility === "auto")
      .map((el) => animate(el, [{ contentVisibility: "visible" }], { fill: "forwards" }));
    try {
      for (const scope of scopes) sheetsOf(scope).push(sheet);
      if (held) act(before, "blur");
      const first = controls.slice(0, MAX_FOCUS), unlit = snapshot([...new Set(first.flatMap(far))]);
      const tried = first.map((el) => ({ el, shows: showsAtOnce(el, dialogs) }));
      const { known, left, patient } = await aftermath(tried, unlit, dialogs), end = performance.now() + MAX_ROUND_MS;
      for (const { el, shows } of tried) {
        const open = shows === false; // whether a script shows the focus
        if (!open) note(el, shows);
        if (!chain(el).includes(doc) || performance.now() > end) {
          if (open) note(el, chain(el).includes(doc) ? "no time was left for a second look" : "gone meanwhile");
          continue;
        }
        const nodes = near(el), late = known(nodes), react = patient || late.some(({ slow }) => slow) ? slowly : nextFrame;
        if (open) {
          let [result, slow] = await showsLater(el, left, react);
          // What blinks by itself may do so together with the focus once, hardly twice. And what seemed to come with the next
          // frame can have taken longer: the first of many controls had more time.
          if (result === true ? slow : late.length && react === nextFrame) [result] = await showsLater(el, left, slowly);
          note(el, result);
        } else if (left(snapshot(nodes)).length) {
          act(el, "focus", { preventScroll: true });
          await react();
          act(el, "blur");
          await shutAll();
        }
      }
    } finally {
      // each on its own, so that whatever fails leaves the page without the audit's stylesheet
      attempt(() => (held ? act(before, "focus", held) : rewind()));
      if (held && byFocus.size) { // this one may have opened a dialog once more
        await slowly();
        await shutAll();
        attempt(() => quietly(() => act(before, "focus", held)));
      }
      attempt(() => { // a text field brings its own selection back with the focus
        if (held && matches(before, "input, textarea")) return;
        if (!picked) selection.removeAllRanges();
        else if (contains(doc, picked[0])) selection.setBaseAndExtent(...picked);
      });
      laidOut.forEach((animation) => animation.cancel());
      window.scrollTo({ left: x, top: y, behavior: "instant" });
      void doc.offsetHeight; // apply the last blur and the returned focus while transitions are still off
      for (const scope of scopes) {
        const at = sheetsOf(scope).indexOf(sheet); // gone if the page has replaced its own meanwhile
        if (at >= 0) sheetsOf(scope).splice(at, 1);
      }
    }
    const skipped = Math.max(controls.length - MAX_FOCUS, 0);
    return { checked, ...missed.report(), skipped, total: noVisibleStyle.length, noVisibleStyle: noVisibleStyle.slice(0, LIMIT),
      ...(byFocus.size && { closedDialogs: [...byFocus].slice(0, LIMIT).map(selector) }) };
  };

  // The next Tab goes on from where the focus was last: make that the top of the page.
  const rewind = () => {
    const top = make("span");
    top.tabIndex = -1;
    top.style.cssText = "all: initial !important; position: fixed !important";
    prepend(doc, top);
    act(top, "focus", { preventScroll: true });
    top.remove();
    const trapped = activeIn(document); // by a dialog that keeps the focus to itself
    if (trapped && trapped !== body && trapped !== doc) act(trapped, "blur");
  };

  // ---- headings and accessible names ----------------------------------------
  // CSS generated words are part of a name; icon-font glyphs are not words
  const generated = (el, which) => (getComputedStyle(el, which).content.match(/"(.*[\p{L}\p{N}].*)"$/u) || ["", ""])[1];
  // the text of an element's content as assistive technology takes it
  const spoken = (el) => generated(el, "::before") + childNodesOf(el).map((node) => {
    if (node instanceof Text) return css(el).visibility === "visible" ? textContent(node) : "";
    if (!(node instanceof Element) || css(node).display === "none" || attr(node, "aria-hidden") === "true") return "";
    const title = node instanceof SVGElement && [...children(node)].find((c) => localName(c) === "title");
    const own = (attr(node, "aria-label") || "").trim() || (title && textContent(title)) || (localName(node) === "img" && attr(node, "alt"));
    return own || spoken(node) || attr(node, "title") || "";
  }).join("") + generated(el, "::after");

  const headings = () => {
    const found = query("h1, h2, h3, h4, h5, h6, [role=heading][aria-level]")
      .filter((h) => /^(heading)?$/.test(attr(h, "role") || "") && exposed(h))
      .map((h) => ({ level: Number(attr(h, "aria-level") || localName(h)[1]), text: (attr(h, "aria-label") || spoken(h)).trim().replace(/\s+/g, " ").slice(0, 60) }));
    const issues = [];
    const h1 = found.filter((h) => h.level === 1).length;
    if (h1 === 0) issues.push("no h1");
    if (h1 > 1) issues.push(h1 + " h1 elements");
    let previous = 0;
    for (const h of found) {
      if (previous && h.level > previous + 1) issues.push("h" + previous + " is followed by h" + h.level + " (" + h.text + ")");
      previous = h.level;
    }
    return { outline: found.slice(0, 60), issues };
  };

  const named = (el) => {
    const scope = rootOf(el);
    const byId = (id) => (scope === document ? ofDocument("getElementById", id) : scope.getElementById(id));
    const sources = (attr(el, "aria-labelledby") || "").split(/\s+/).map(byId).filter(Boolean);
    return sources.some((s) => (textContent(s) || attr(s, "alt") || attr(s, "aria-label") || "").trim()) || ["aria-label", "title"].some((name) => (attr(el, name) || "").trim());
  };

  const names = () => {
    // hidden from assistive technology and out of the tab order: nobody meets it without a name
    const unnamed = (el) => visible(el) && !named(el) && (attr(el, "tabindex") !== "-1" || exposed(el)) && !labelsOf(el).some((l) => spoken(l).trim());
    const controls = query("input:not([type=hidden]):not([type=submit]):not([type=reset]):not([type=button]):not([type=image]), select, textarea").filter(unnamed);
    const empty = query("a[href], button, [role=button], input[type=button], input[type=image]")
      .filter((el) => unnamed(el) && !(matches(el, "input") ? el.value || el.alt : spoken(el).trim()));
    const untitled = query("iframe").filter(unnamed);
    const list = (items) => items.slice(0, LIMIT).map((el) => ({ selector: selector(el) }));
    return { controlsWithoutLabel: list(controls), emptyButtonsOrLinks: list(empty), framesWithoutTitle: list(untitled) };
  };

  // ---- motion ----------------------------------------------------------------
  const motion = () => {
    const running = animations().filter((a) => a.playState === "running");
    const moving = [];
    let infinite = 0;
    for (const animation of running) {
      const effect = animation.effect;
      if (!effect || !effect.target) continue;
      const timing = effect.getComputedTiming();
      if (timing.iterations === Infinity) infinite++;
      const props = new Set();
      for (const frame of effect.getKeyframes()) Object.keys(frame).forEach((k) => props.add(k));
      const moves = [...props].filter((p) => /^(transform|translate|rotate|scale|left|top|right|bottom|width|height|margin|offsetDistance|backgroundPosition)/.test(p));
      if (moves.length) moving.push({ selector: selector(effect.target), properties: moves, infinite: timing.iterations === Infinity });
    }
    return {
      reducedMotion: matchMedia("(prefers-reduced-motion: reduce)").matches,
      running: running.length,
      infinite,
      moving: moving.slice(0, LIMIT),
      hint: "Run again with reduced motion emulated (Playwright: page.emulateMedia({ reducedMotion: 'reduce' }), then reload); anything still in 'moving' is unguarded. Script-driven rAF motion is not visible here.",
    };
  };

  // ---- fixed and sticky layers ------------------------------------------------
  const fixed = () => {
    // decorative backdrops (click-through, hidden from assistive tech or behind the content) do not cover anything
    const decorative = (el) => css(el).pointerEvents === "none" || parseInt(css(el).zIndex, 10) < 0 || chain(el).some((n) => attr(n, "aria-hidden") === "true");
    // a fixed layer beside the screen is a closed drawer; a sticky one may still scroll into it
    const beside = (el, r) => css(el).position === "fixed" && !meets(r, area(0, 0, vw, vh));
    const layers = elements.filter((el) => /fixed|sticky/.test(css(el).position) && visible(el) && !decorative(el))
      .map((el) => ({ el, r: rectOf(el) })).filter(({ el, r }) => !beside(el, r));
    const found = layers.map(({ el, r }) => ({
      selector: selector(el),
      position: css(el).position,
      viewportHeightShare: Math.round((Math.max(0, Math.min(r.bottom, vh) - Math.max(r.top, 0)) / vh) * 100) / 100,
      viewportWidthShare: Math.round((Math.max(0, Math.min(r.right, vw) - Math.max(r.left, 0)) / vw) * 100) / 100,
    }));
    const overlaps = [];
    for (let i = 0; i < layers.length; i++) {
      for (let j = i + 1; j < layers.length; j++) {
        const a = layers[i], b = layers[j];
        if (within(a.el, b.el) || within(b.el, a.el)) continue;
        if (meets(a.r, b.r)) overlaps.push([selector(a.el), selector(b.el)]);
      }
    }
    return { elements: found.slice(0, LIMIT), covering: found.filter((e) => e.viewportHeightShare * e.viewportWidthShare > 0.25), overlaps: overlaps.slice(0, LIMIT) };
  };

  // ---- fonts -------------------------------------------------------------------
  const fonts = async () => {
    const set = ofDocument("fonts");
    if (set) await Promise.race([set.ready, new Promise((r) => setTimeout(r, 2000))]);
    const faces = set ? [...set] : [];
    const describe = (f) => f.family.replace(/["']/g, "") + " " + f.weight + (f.style === "normal" ? "" : " " + f.style);
    const h1 = query("h1").find((el) => shown(el, false));
    return {
      loaded: [...new Set(faces.filter((f) => f.status === "loaded").map(describe))].slice(0, LIMIT),
      failed: [...new Set(faces.filter((f) => f.status === "error").map(describe))].slice(0, LIMIT),
      body: css(root).fontFamily,
      h1: h1 ? css(h1).fontFamily : null,
    };
  };

  const viewport = ofDocument("querySelector", "meta[name=viewport]");
  const report = {
    url: location.href,
    viewport: { width: vw, height: vh, meta: viewport ? attr(viewport, "content") : null },
    document: { lang: attr(doc, "lang") || null, title: ofDocument("title") || null },
  };
  const sections = { fonts, layoutShift, overflow, contrast, tapTargets, images, headings, names, motion, fixed, focus: focusStyles,
    notInspected: () => ({ frames: frames(), elements: skipped }) };
  // each on its own: one that fails says why, and the others still report
  for (const [key, run] of Object.entries(sections)) report[key] = await (async () => run())().catch((error) => ({ error: String(error) }));
  const count = (list) => list?.length ?? null;
  const { controlsWithoutLabel, emptyButtonsOrLinks, framesWithoutTitle } = report.names;
  report.summary = {
    overflow: report.overflow.overflows ?? null,
    lowContrast: report.contrast.total ?? null,
    smallTapTargets: report.tapTargets.total ?? null,
    imagesMissingAlt: count(report.images.missingAlt),
    imagesWithoutReservedSpace: count(report.images.noReservedSpace),
    noFocusStyle: report.focus.total ?? null,
    headingIssues: count(report.headings.issues),
    unnamedControls: controlsWithoutLabel ? controlsWithoutLabel.length + emptyButtonsOrLinks.length + framesWithoutTitle.length : null,
    movingAnimations: count(report.motion.moving),
    notInspected: skipped, // elements past the limit: nothing above covers them
  };
  const failed = Object.keys(sections).filter((key) => report[key]?.error);
  if (failed.length) report.summary.failedSections = failed;
  return report;
})()
