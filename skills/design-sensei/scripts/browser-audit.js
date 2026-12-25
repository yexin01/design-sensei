/*
 * Design Sensei browser audit. No dependencies, returns a JSON-serialisable object.
 *
 * Playwright:  const report = await page.evaluate(fs.readFileSync(path, "utf8"));
 * DevTools:    paste the file into the console (the result is a promise; await it)
 * Tools that want a function (browser MCP "evaluate"): send `() => ` + this file.
 *
 * Run it on the rendered page, at a phone width first. It moves focus to each control
 * and back, so the page's own focus and blur handlers run; it restores focus and scroll
 * position and removes the one style element it adds. It reads open shadow roots, not
 * frames or closed ones. It reports what it can measure; "unverified" entries (text over
 * images, gradients or overlapping layers, for example) still need your eyes, and so does
 * what "skipped" and "notInspected" count on very large pages.
 */
(async () => {
  "use strict";
  const LIMIT = 25; // entries listed per finding; totals count everything found
  // Beyond these the audit would take too long on a large page. What they leave out is counted, never dropped.
  const MAX_ELEMENTS = 30000, MAX_TEXTS = 3000, MAX_TARGETS = 800, MAX_FOCUS = 100;
  const LETTERS = /[\p{L}\p{N}]/u;
  const NOT_TEXT = /^(script|style|noscript|option|title|desc)$/i;
  const doc = document.documentElement;
  const root = document.body || doc; // an SVG document has no body
  const vw = doc.clientWidth;
  const vh = window.innerHeight;
  const css = (el) => getComputedStyle(el);
  const rectOf = (el) => el.getBoundingClientRect();

  // ---- the tree as rendered ------------------------------------------------
  // an open shadow root stands in for its host's children, and slotted content sits at its slot
  const childNodesOf = (node) => {
    if (node.shadowRoot) return [...node.shadowRoot.childNodes];
    if (node.localName === "slot" && node.assignedNodes().length) return node.assignedNodes();
    return [...node.childNodes];
  };
  const elements = []; // below root, in rendered order
  const textNodes = []; // [text node, the element whose style it takes]
  const unseen = new Set(); // elements past MAX_ELEMENTS that hold text
  let skipped = 0;
  const collect = (node, kept) => {
    for (const child of childNodesOf(node)) {
      if (child.nodeType === 1) {
        const room = elements.length < MAX_ELEMENTS;
        if (room) elements.push(child);
        else skipped++;
        collect(child, room);
      } else if (child.nodeType === 3) {
        if (kept) textNodes.push([child, node]);
        else if (LETTERS.test(child.textContent) && !NOT_TEXT.test(node.localName)) unseen.add(node);
      }
    }
  };
  collect(root, true);
  const up = (node) => node.assignedSlot || node.parentElement || (node.parentNode && node.parentNode.host) || null;
  const chain = (el) => {
    const out = [];
    for (let node = el; node && node.nodeType === 1; node = up(node)) out.push(node);
    return out;
  };
  const within = (outer, inner) => {
    if (outer.contains(inner)) return true;
    if (!inner.getRootNode().host && !inner.assignedSlot) return false;
    return chain(inner).includes(outer);
  };
  const query = (wanted) => elements.filter((el) => el.matches(wanted));
  const renderedText = (el) => childNodesOf(el).map((n) => (n.nodeType === 3 ? n.textContent : n.nodeType === 1 ? renderedText(n) : "")).join("");
  const renderedElements = (el) => childNodesOf(el).filter((n) => n.nodeType === 1).flatMap((n) => [n, ...renderedElements(n)]);

  const selector = (el) => {
    const parts = [];
    for (let node = el; node && node.nodeType === 1 && node !== document.body && parts.length < 3; node = node.parentElement) {
      let part = node.tagName.toLowerCase();
      if (node.id) {
        parts.unshift(part + "#" + node.id);
        break;
      }
      const cls = [...node.classList].slice(0, 2).join(".");
      if (cls) part += "." + cls;
      const same = node.parentElement ? [...node.parentElement.children].filter((c) => c.tagName === node.tagName) : [];
      if (same.length > 1) part += ":nth-of-type(" + (same.indexOf(node) + 1) + ")";
      parts.unshift(part);
    }
    const path = parts.join(" > ") || el.tagName.toLowerCase();
    const host = el.getRootNode().host;
    return host ? selector(host) + " >>> " + path : path;
  };

  // overflow clips only what a box contains: an absolutely or fixed positioned one escapes a static (untransformed) parent
  const traps = (s) => s.transform !== "none" || s.perspective !== "none" || s.filter !== "none" || /paint|layout|strict|content/.test(s.contain) || /transform|perspective|filter/.test(s.willChange);
  const escapes = (position, s) => (position === "fixed" || (position === "absolute" && s.position === "static")) && !traps(s);
  // the overflow of <html>, and of <body> when <html> has none of its own, belongs to the viewport
  const viewportOverflow = (node) => node === doc || (node === document.body && css(doc).overflowX === "visible" && css(doc).overflowY === "visible");

  // Perceivable: not display:none, hidden, skipped, inside a closed <details>, transparent or clipped away.
  const shown = (el) => {
    let child = null;
    let position = css(el).position; // of the box that the next containing block has to hold
    for (const node of chain(el)) {
      const s = css(node);
      if (s.display === "none" || parseFloat(s.opacity) < 0.05) return false;
      if (child && s.display !== "contents" && !escapes(position, s)) {
        if (/hidden|clip/.test(s.overflowY) && !viewportOverflow(node) && rectOf(node).height <= 1) return false; // collapsed
        position = s.position;
      }
      if (s.clip === "rect(0px, 0px, 0px, 0px)" || s.clipPath === "inset(50%)") return false;
      if (child && (s.contentVisibility === "hidden" || (node.localName === "details" && !node.open && child.localName !== "summary"))) return false;
      child = node;
    }
    return css(el).visibility !== "hidden";
  };
  const onPage = (r) => r.right + window.scrollX > 0 && r.bottom + window.scrollY > 0;
  // and has a box of its own, larger than a 1px "screen reader only" one
  const visible = (el) => {
    const r = rectOf(el);
    return r.width > 1 && r.height > 1 && onPage(r) && shown(el);
  };

  // ---- horizontal overflow -------------------------------------------------
  const overflow = () => {
    const width = Math.max(doc.scrollWidth, root.scrollWidth);
    const clips = (el) => {
      let position = css(el).position;
      for (let p = up(el); p && p !== document.body && p !== doc; p = up(p)) {
        const s = css(p);
        if (s.display === "contents") continue;
        if (escapes(position, s)) continue;
        if (/auto|scroll|hidden|clip/.test(s.overflowX)) return true;
        position = s.position;
      }
      return false;
    };
    let offenders = [];
    const name = (el, right, w) => ({ selector: selector(el), right: Math.round(right), width: Math.round(w) });
    if (width > vw + 1) {
      const found = new Set();
      for (const el of elements) {
        const r = rectOf(el);
        if (r.width === 0 || r.right <= vw + 1 || css(el).position === "fixed" || clips(el)) continue;
        found.add(el);
        if (!found.has(up(el))) offenders.push(name(el, r.right, r.width));
      }
      if (!offenders.length) {
        // nothing's box sticks out: look for content (a long word, say) spilling out of one that fits
        const spilling = elements.filter((el) => el.scrollWidth > el.clientWidth + 1 && css(el).overflowX === "visible" && rectOf(el).left + el.scrollWidth > vw + 1 && !clips(el));
        offenders = spilling.filter((el) => !spilling.some((o) => o !== el && within(el, o))).map((el) => name(el, rectOf(el).left + el.scrollWidth, el.scrollWidth));
      }
    }
    return { documentWidth: width, viewportWidth: vw, overflows: width > vw + 1, offenders: offenders.slice(0, LIMIT), unexplained: width > vw + 1 && !offenders.length };
  };

  // ---- contrast ------------------------------------------------------------
  const canvas = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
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

  // Read once per element during the contrast pass, which changes nothing on the page.
  const remember = (read) => {
    const known = new Map();
    return (node) => {
      if (!known.has(node)) known.set(node, read(node));
      return known.get(node);
    };
  };
  const MEDIA = /^(img|video|canvas|iframe|object|embed)$/;
  const SHAPES = /^(rect|circle|ellipse|path|polygon|polyline|line|image|use)$/;
  const pseudoLayer = (el, r) => ["::before", "::after"].some((which) => {
    const s = getComputedStyle(el, which);
    return !/^(none|normal)$/.test(s.content) && /absolute|fixed/.test(s.position) && parseFloat(s.width) >= r.width / 2 && parseFloat(s.height) >= r.height / 2 &&
      (rgba(s.backgroundColor)[3] > 0 || s.backgroundImage !== "none");
  });
  const box = remember((node) => {
    const s = css(node), r = rectOf(node);
    return { r, contents: s.display === "contents", image: s.backgroundImage !== "none", colour: rgba(s.backgroundColor), opacity: parseFloat(s.opacity),
      covered: s.display !== "contents" && pseudoLayer(node, r) };
  });
  const stacking = remember((node) => { // null for a box in the flow
    const s = css(node);
    return s.position === "static" ? null : s.zIndex === "auto" ? 0 : parseInt(s.zIndex, 10);
  });
  const depth = remember((node) => {
    let n = 0;
    for (let p = up(node); p && p.nodeType === 1; p = up(p)) n++;
    return n;
  });

  // The colour of a letter and of the background beside it, composited ancestor by ancestor so that the
  // opacity of a group fades its background as well as its text. null over a background image.
  const paint = (el, ink) => {
    let text = ink, behind = [0, 0, 0, 0];
    for (let node = el; node && node.nodeType === 1; node = up(node)) {
      const b = box(node);
      if (b.contents) continue; // no box, so no background and no opacity
      if (b.image && behind[3] < 0.999) return null;
      text = composite(text, b.colour);
      behind = composite(behind, b.colour);
      text = [text[0], text[1], text[2], text[3] * b.opacity];
      behind = [behind[0], behind[1], behind[2], behind[3] * b.opacity];
    }
    const white = [255, 255, 255, 1];
    return { fg: composite(text, white), bg: composite(behind, white) };
  };

  // ---- what else is drawn where the text is ---------------------------------
  const paints = (el) => {
    const r = rectOf(el);
    if (r.width <= 1 || r.height <= 1 || el === doc) return false;
    const s = css(el);
    return (MEDIA.test(el.localName) || (el.ownerSVGElement && SHAPES.test(el.localName) && s.fill !== "none") ||
      rgba(s.backgroundColor)[3] > 0.01 || s.backgroundImage !== "none" || pseudoLayer(el, r)) && shown(el);
  };
  const meets = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
  // Whether `other` is stacked below `ground`. Compares the two branches under their common ancestor by the level of the
  // outermost positioned box of each (negative, in flow, positioned, raised), then by document order.
  const isUnder = (other, ground) => {
    let a = other, b = ground, x = -0.5, y = -0.5;
    const climbA = () => {
      x = stacking(a) ?? x;
      a = up(a);
    };
    const climbB = () => {
      y = stacking(b) ?? y;
      b = up(b);
    };
    while (depth(a) > depth(b)) climbA();
    while (depth(b) > depth(a)) climbB();
    if (a === b) return false; // one holds the other
    while (up(a) !== up(b)) {
      climbA();
      climbB();
    }
    x = stacking(a) ?? x;
    y = stacking(b) ?? y;
    return x < y || (x === y && Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING));
  };
  // True when the background colour cannot be read off the ancestors: the text lies outside a coloured one,
  // or something that is not an ancestor (a sibling, a child layer, a picture) is drawn in the same place.
  const overlapped = (el, rects, painters) => {
    const own = new Set();
    let ground = null; // the nearest opaque ancestor: what is wholly under it does not matter
    for (let node = el; node && node.nodeType === 1; node = up(node)) {
      own.add(node);
    }
    for (const node of own) {
      if (node === document.body || node === doc) break;
      const b = box(node);
      if (b.contents) continue;
      if (b.covered) return true;
      if ((b.colour[3] > 0 || b.image) && !(node instanceof SVGElement)) {
        const outside = (t) => {
          const x = (t.left + t.right) / 2, y = (t.top + t.bottom) / 2;
          return x < b.r.left || x > b.r.right || y < b.r.top || y > b.r.bottom;
        };
        if (rects.some(outside)) return true;
        if (b.colour[3] >= 0.999 && !ground) ground = node;
      }
    }
    const around = { left: Math.min(...rects.map((t) => t.left)), top: Math.min(...rects.map((t) => t.top)),
      right: Math.max(...rects.map((t) => t.right)), bottom: Math.max(...rects.map((t) => t.bottom)) };
    // latest in the document first: that is what lies on top, so a covered text is settled soonest
    for (let i = painters.length - 1; i >= 0; i--) {
      const { el: other, r } = painters[i];
      if (!meets(around, r) || !rects.some((t) => meets(t, r)) || own.has(other)) continue;
      if (within(el, other) && stacking(other) === null) continue;
      if (!(ground && !within(ground, other) && isUnder(other, ground))) return true;
    }
    return false;
  };

  const inkOf = (el, s) => {
    if (el instanceof SVGElement) {
      if (s.fill === "none" || s.fill.startsWith("url(")) return null;
      const c = rgba(s.fill);
      return [c[0], c[1], c[2], c[3] * parseFloat(s.fillOpacity)];
    }
    if (s.webkitBackgroundClip === "text") return null;
    const fill = rgba(s.webkitTextFillColor); // the colour unless a page overrides it
    return fill[3] === 0 ? null : fill;
  };

  const frames = query("iframe, object, embed").filter(visible);

  const contrast = () => {
    const range = document.createRange();
    const textsOf = new Map(); // element -> its text nodes
    const painters = elements.filter(paints).map((el) => ({ el, r: rectOf(el) }));
    for (const [node, el] of textNodes) {
      if (!LETTERS.test(node.textContent) || NOT_TEXT.test(el.localName)) continue;
      if (!textsOf.has(el)) textsOf.set(el, []);
      textsOf.get(el).push(node);
    }
    const failures = [];
    let checked = 0, total = 0, unverified = frames.length + unseen.size;
    for (const [el, nodes] of textsOf) {
      const s = css(el);
      const own = rectOf(el);
      if (s.display !== "contents" && (own.width <= 1 || own.height <= 1)) continue;
      const rects = nodes.flatMap((node) => {
        range.selectNodeContents(node);
        return [...range.getClientRects()];
      }).filter((r) => r.width > 1 && r.height > 1);
      if (!rects.some(onPage) || !shown(el) || chain(el).some((n) => n.matches(":disabled, [aria-disabled='true'], [inert]"))) continue;
      const ink = checked < MAX_TEXTS && inkOf(el, s); // past the limit: counted, not judged
      const colours = ink && paint(el, ink);
      if (!colours || overlapped(el, rects, painters)) {
        unverified++;
        continue;
      }
      checked++;
      const { fg, bg } = colours;
      const scale = el instanceof SVGElement && el.getScreenCTM() ? el.getScreenCTM().a : 1;
      const size = parseFloat(s.fontSize) * scale;
      const large = size >= 24 || (size >= 18.66 && parseInt(s.fontWeight, 10) >= 700);
      const required = large ? 3 : 4.5;
      const value = ratio(fg, bg);
      if (value < required - 0.005) {
        total++;
        if (failures.length < LIMIT) {
          failures.push({ selector: selector(el), text: nodes[0].textContent.trim().slice(0, 40), ratio: Math.floor(value * 100) / 100, required, fg: hex(fg), bg: hex(bg) });
        }
      }
    }
    return { checked, total, unverified, failures };
  };

  // ---- tap targets (WCAG 2.2 SC 2.5.8) --------------------------------------
  const TARGETS = "a[href], button, input:not([type=hidden]), select, textarea, summary, [role=button], [role=link], [role=tab], [tabindex]:not([tabindex='-1'])";

  const hitBox = (el) => {
    let r = rectOf(el);
    const label = el.labels && el.labels[0];
    if (label && /^(checkbox|radio)$/.test(el.type)) {
      const l = rectOf(label);
      const left = Math.min(r.left, l.left), top = Math.min(r.top, l.top);
      r = { left, top, right: Math.max(r.right, l.right), bottom: Math.max(r.bottom, l.bottom) };
      r.width = r.right - r.left;
      r.height = r.bottom - r.top;
    }
    return r;
  };

  const inSentence = (el) => css(el).display === "inline" && el.parentElement &&
    [...el.parentElement.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim().length > 1);

  const tapTargets = () => {
    const targets = query(TARGETS).filter(visible).map((el) => ({ el, r: hitBox(el) }));
    const small = (t) => t.r.width < 23.5 || t.r.height < 23.5;
    const undersized = [];
    let spacingExempt = 0;
    for (const t of targets.slice(0, MAX_TARGETS).filter(small)) {
      if (inSentence(t.el)) continue;
      const cx = t.r.left + t.r.width / 2, cy = t.r.top + t.r.height / 2;
      // spacing exception: a 24px circle on the target touches no other target or undersized circle
      const crowded = targets.some((o) => {
        if (o === t || o.el.contains(t.el) || t.el.contains(o.el)) return false;
        const dx = Math.max(o.r.left - cx, 0, cx - o.r.right), dy = Math.max(o.r.top - cy, 0, cy - o.r.bottom);
        if (Math.hypot(dx, dy) < 12) return true;
        return small(o) && Math.hypot(o.r.left + o.r.width / 2 - cx, o.r.top + o.r.height / 2 - cy) < 24;
      });
      if (crowded) undersized.push({ selector: selector(t.el), width: Math.round(t.r.width), height: Math.round(t.r.height) });
      else spacingExempt++;
    }
    const checked = Math.min(targets.length, MAX_TARGETS);
    return { checked, skipped: targets.length - checked, total: undersized.length, spacingExempt, undersized: undersized.slice(0, LIMIT) };
  };

  // ---- images and layout shift ----------------------------------------------
  const images = () => {
    const list = query("img");
    const missingAlt = [], noReservedSpace = [], lazyAboveFold = [];
    for (const img of list) {
      const name = { selector: selector(img), src: (img.getAttribute("src") || "").slice(0, 80) };
      if (!img.hasAttribute("alt") && img.getAttribute("role") !== "presentation" && !img.closest("[aria-hidden='true']")) missingAlt.push(name);
      if (css(img).display === "none") continue;
      const attributes = img.hasAttribute("width") && img.hasAttribute("height");
      const styled = css(img).aspectRatio !== "auto" && !css(img).aspectRatio.startsWith("auto ") || (img.style.width && img.style.height);
      if (!attributes && !styled && css(img).position !== "absolute") noReservedSpace.push(name);
      if (img.loading === "lazy" && visible(img) && rectOf(img).top < vh) lazyAboveFold.push(name);
    }
    return { total: list.length, missingAlt: missingAlt.slice(0, LIMIT), noReservedSpace: noReservedSpace.slice(0, LIMIT), lazyAboveFold: lazyAboveFold.slice(0, LIMIT) };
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
  const focusStyles = () => {
    const scopes = [document.head || root, ...elements.map((el) => el.shadowRoot).filter(Boolean)];
    const sheets = scopes.map((scope) => {
      const sheet = document.createElementNS(doc.namespaceURI, "style");
      sheet.textContent = "*, *::before, *::after { transition: none !important; }";
      return scope.appendChild(sheet);
    });
    let before = document.activeElement;
    while (before && before.shadowRoot && before.shadowRoot.activeElement) before = before.shadowRoot.activeElement;
    const x = window.scrollX, y = window.scrollY;
    if (before && before.blur) before.blur();
    const PROPS = ["outlineStyle", "outlineWidth", "outlineColor", "boxShadow", "borderColor", "borderWidth", "backgroundColor", "color", "textDecorationLine", "textDecorationThickness"];
    const snap = (el) => {
      const values = [];
      for (const [node, pseudo] of [[el, null], [el, "::after"], [el, "::before"], [up(el) || el, null]]) {
        const s = getComputedStyle(node, pseudo);
        values.push(PROPS.map((p) => (p.startsWith("outline") && p !== "outlineStyle" && s.outlineStyle === "none" ? "" : s[p])).join("|"));
      }
      return values.join("||");
    };
    const noVisibleStyle = [];
    let checked = 0, unverified = 0;
    const controls = query(TARGETS).filter((e) => !e.disabled && visible(e));
    for (const el of controls.slice(0, MAX_FOCUS)) {
      const resting = snap(el);
      el.focus({ preventScroll: true, focusVisible: true });
      if (el.getRootNode().activeElement !== el || !el.matches(":focus-visible")) {
        unverified++;
      } else {
        checked++;
        if (snap(el) === resting && css(el).outlineStyle !== "auto") noVisibleStyle.push({ selector: selector(el) });
      }
      el.blur();
    }
    sheets.forEach((sheet) => sheet.remove());
    if (before && before.focus && before !== document.body) before.focus({ preventScroll: true });
    window.scrollTo(x, y);
    const skipped = Math.max(controls.length - MAX_FOCUS, 0);
    return { checked, unverified, skipped, total: noVisibleStyle.length, noVisibleStyle: noVisibleStyle.slice(0, LIMIT) };
  };

  // ---- headings and accessible names ----------------------------------------
  const headings = () => {
    const found = query("h1, h2, h3, h4, h5, h6, [role=heading][aria-level]")
      .filter((h) => css(h).display !== "none" && css(h).visibility !== "hidden")
      .map((h) => ({ level: Number(h.getAttribute("aria-level") || h.tagName[1]), text: renderedText(h).trim().replace(/\s+/g, " ").slice(0, 60) }));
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
    const ids = (el.getAttribute("aria-labelledby") || "").split(/\s+/).filter(Boolean);
    const scope = el.getRootNode().getElementById ? el.getRootNode() : document;
    if (ids.some((id) => (scope.getElementById(id) || {}).textContent?.trim())) return true;
    if ((el.getAttribute("aria-label") || "").trim() || (el.getAttribute("title") || "").trim()) return true;
    return false;
  };

  const names = () => {
    const controls = query("input:not([type=hidden]):not([type=submit]):not([type=reset]):not([type=button]):not([type=image]), select, textarea")
      .filter((el) => visible(el) && !named(el) && ![...(el.labels || [])].some((l) => l.textContent.trim()));
    const empty = query("a[href], button, [role=button], input[type=button], input[type=image]").filter((el) => {
      if (!visible(el) || named(el) || renderedText(el).trim() || (el.tagName === "INPUT" && (el.value || el.alt))) return false;
      return !renderedElements(el).some((c) => c.matches("img[alt], svg title, [aria-label]") && (c.getAttribute("alt") || c.getAttribute("aria-label") || c.textContent || "").trim());
    });
    const untitled = query("iframe").filter((el) => visible(el) && !named(el));
    const list = (items) => items.slice(0, LIMIT).map((el) => ({ selector: selector(el) }));
    return { controlsWithoutLabel: list(controls), emptyButtonsOrLinks: list(empty), framesWithoutTitle: list(untitled) };
  };

  // ---- motion ----------------------------------------------------------------
  const motion = () => {
    const running = (document.getAnimations ? document.getAnimations() : []).filter((a) => a.playState === "running");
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
    const decorative = (el) => css(el).pointerEvents === "none" || parseInt(css(el).zIndex, 10) < 0 || el.closest("[aria-hidden='true']");
    const layers = elements.filter((el) => /fixed|sticky/.test(css(el).position) && visible(el) && !decorative(el)).map((el) => ({ el, r: rectOf(el) }));
    const found = layers.map(({ el, r }) => ({
      selector: selector(el),
      position: css(el).position,
      viewportHeightShare: Math.round((Math.max(0, Math.min(r.bottom, vh) - Math.max(r.top, 0)) / vh) * 100) / 100,
      viewportWidthShare: Math.round((Math.min(r.width, vw) / vw) * 100) / 100,
    }));
    const overlaps = [];
    for (let i = 0; i < layers.length; i++) {
      for (let j = i + 1; j < layers.length; j++) {
        const a = layers[i], b = layers[j];
        if (within(a.el, b.el) || within(b.el, a.el)) continue;
        if (a.r.left < b.r.right - 1 && b.r.left < a.r.right - 1 && a.r.top < b.r.bottom - 1 && b.r.top < a.r.bottom - 1) overlaps.push([selector(a.el), selector(b.el)]);
      }
    }
    return { elements: found.slice(0, LIMIT), covering: found.filter((e) => e.viewportHeightShare * e.viewportWidthShare > 0.25), overlaps: overlaps.slice(0, LIMIT) };
  };

  // ---- fonts -------------------------------------------------------------------
  const fonts = async () => {
    if (document.fonts && document.fonts.ready) await Promise.race([document.fonts.ready, new Promise((r) => setTimeout(r, 2000))]);
    const faces = document.fonts ? [...document.fonts] : [];
    const describe = (f) => f.family.replace(/["']/g, "") + " " + f.weight + (f.style === "normal" ? "" : " " + f.style);
    const h1 = query("h1")[0];
    return {
      loaded: [...new Set(faces.filter((f) => f.status === "loaded").map(describe))].slice(0, LIMIT),
      failed: [...new Set(faces.filter((f) => f.status === "error").map(describe))].slice(0, LIMIT),
      body: css(root).fontFamily,
      h1: h1 ? css(h1).fontFamily : null,
    };
  };

  const viewport = document.querySelector("meta[name=viewport]");
  const report = {
    url: location.href,
    viewport: { width: vw, height: vh, meta: viewport ? viewport.content : null },
    document: { lang: doc.lang || null, title: document.title || null },
    fonts: await fonts(),
    layoutShift: await layoutShift(),
    overflow: overflow(),
    contrast: contrast(),
    tapTargets: tapTargets(),
    images: images(),
    headings: headings(),
    names: names(),
    motion: motion(),
    fixed: fixed(),
    focus: focusStyles(),
    notInspected: { frames: frames.length, elements: skipped },
  };
  report.summary = {
    overflow: report.overflow.overflows,
    lowContrast: report.contrast.total,
    smallTapTargets: report.tapTargets.total,
    imagesMissingAlt: report.images.missingAlt.length,
    imagesWithoutReservedSpace: report.images.noReservedSpace.length,
    noFocusStyle: report.focus.total,
    headingIssues: report.headings.issues.length,
    unnamedControls: report.names.controlsWithoutLabel.length + report.names.emptyButtonsOrLinks.length + report.names.framesWithoutTitle.length,
    movingAnimations: report.motion.moving.length,
    notInspected: skipped, // elements past the limit: nothing above covers them
  };
  return report;
})()
