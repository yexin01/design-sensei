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
 * images, gradients or overlapping layers, for example) still need your eyes.
 */
(async () => {
  "use strict";
  const LIMIT = 25;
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
  const collect = (node) => {
    for (const child of childNodesOf(node)) {
      if (elements.length >= 8000) return;
      if (child.nodeType === 1) {
        elements.push(child);
        collect(child);
      } else if (child.nodeType === 3) textNodes.push([child, node]);
    }
  };
  collect(root);
  const all = elements.slice(0, 6000);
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

  // Perceivable: not display:none, hidden, skipped, inside a closed <details>, transparent or clipped away.
  const shown = (el) => {
    let child = null;
    const flows = !/absolute|fixed/.test(css(el).position);
    for (const node of chain(el)) {
      const s = css(node);
      if (s.display === "none" || parseFloat(s.opacity) < 0.05) return false;
      if (child && flows && /hidden|clip/.test(s.overflowY) && s.display !== "contents" && rectOf(node).height <= 1) return false; // collapsed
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
    const traps = (s) => s.transform !== "none" || s.perspective !== "none" || s.filter !== "none" || /paint|layout|strict|content/.test(s.contain) || /transform|perspective|filter/.test(s.willChange);
    // overflow clips only what an element contains: an absolutely positioned descendant escapes a static one
    const clips = (el) => {
      let position = css(el).position;
      for (let p = up(el); p && p !== document.body && p !== doc; p = up(p)) {
        const s = css(p);
        if (s.display === "contents") continue;
        if ((position === "fixed" || (position === "absolute" && s.position === "static")) && !traps(s)) continue;
        if (/auto|scroll|hidden|clip/.test(s.overflowX)) return true;
        position = s.position;
      }
      return false;
    };
    let offenders = [];
    const name = (el, right, w) => ({ selector: selector(el), right: Math.round(right), width: Math.round(w) });
    if (width > vw + 1) {
      const found = new Set();
      for (const el of all) {
        const r = rectOf(el);
        if (r.width === 0 || r.right <= vw + 1 || css(el).position === "fixed" || clips(el)) continue;
        found.add(el);
        if (!found.has(up(el))) offenders.push(name(el, r.right, r.width));
      }
      if (!offenders.length) {
        // nothing's box sticks out: look for content (a long word, say) spilling out of one that fits
        const spilling = all.filter((el) => el.scrollWidth > el.clientWidth + 1 && css(el).overflowX === "visible" && rectOf(el).left + el.scrollWidth > vw + 1 && !clips(el));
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

  // The colour of a letter and of the background beside it, composited ancestor by ancestor so that the
  // opacity of a group fades its background as well as its text. null over a background image.
  const paint = (el, ink) => {
    let text = ink, behind = [0, 0, 0, 0];
    for (const node of chain(el)) {
      const s = css(node);
      if (s.display === "contents") continue; // no box, so no background and no opacity
      if (s.backgroundImage !== "none" && behind[3] < 0.999) return null;
      const colour = rgba(s.backgroundColor);
      const opacity = parseFloat(s.opacity);
      text = composite(text, colour);
      behind = composite(behind, colour);
      text = [text[0], text[1], text[2], text[3] * opacity];
      behind = [behind[0], behind[1], behind[2], behind[3] * opacity];
    }
    const white = [255, 255, 255, 1];
    return { fg: composite(text, white), bg: composite(behind, white) };
  };

  // ---- what else is drawn where the text is ---------------------------------
  const MEDIA = /^(img|video|canvas|iframe|object|embed)$/;
  const SHAPES = /^(rect|circle|ellipse|path|polygon|polyline|line|image|use)$/;
  const pseudoLayer = (el, r) => ["::before", "::after"].some((which) => {
    const s = getComputedStyle(el, which);
    return !/^(none|normal)$/.test(s.content) && /absolute|fixed/.test(s.position) && parseFloat(s.width) >= r.width / 2 && parseFloat(s.height) >= r.height / 2 &&
      (rgba(s.backgroundColor)[3] > 0 || s.backgroundImage !== "none");
  });
  const painters = all.map((el) => ({ el, r: rectOf(el) })).filter(({ el, r }) => {
    if (r.width <= 1 || r.height <= 1 || el === doc) return false;
    const s = css(el);
    const paints = MEDIA.test(el.localName) || (el.ownerSVGElement && SHAPES.test(el.localName) && s.fill !== "none") ||
      rgba(s.backgroundColor)[3] > 0.01 || s.backgroundImage !== "none" || pseudoLayer(el, r);
    return paints && shown(el);
  });
  const meets = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
  // stacking level of one side of the tree, innermost element first: negative, in flow, positioned, raised
  const level = (branch) => {
    for (let i = branch.length - 1; i >= 0; i--) {
      const s = css(branch[i]);
      if (s.position !== "static") return s.zIndex === "auto" ? 0 : parseInt(s.zIndex, 10);
    }
    return -0.5;
  };
  const isUnder = (other, ground) => {
    const mine = chain(ground), theirs = chain(other);
    const common = theirs.find((n) => mine.includes(n));
    const a = theirs.slice(0, theirs.indexOf(common)), b = mine.slice(0, mine.indexOf(common));
    if (!a.length || !b.length) return false;
    const x = level(a), y = level(b);
    return x < y || (x === y && Boolean(a[a.length - 1].compareDocumentPosition(b[b.length - 1]) & Node.DOCUMENT_POSITION_FOLLOWING));
  };
  // True when the background colour cannot be read off the ancestors: the text lies outside a coloured one,
  // or something that is not an ancestor (a sibling, a child layer, a picture) is drawn in the same place.
  const overlapped = (el, rects) => {
    const own = chain(el);
    let ground = null; // the nearest opaque ancestor: what is wholly under it does not matter
    for (const node of own) {
      if (node === document.body || node === doc) break;
      const s = css(node);
      if (s.display === "contents") continue;
      const alpha = rgba(s.backgroundColor)[3];
      const r = rectOf(node);
      if (pseudoLayer(node, r)) return true;
      if ((alpha > 0 || s.backgroundImage !== "none") && !(node instanceof SVGElement)) {
        const outside = (t) => {
          const x = (t.left + t.right) / 2, y = (t.top + t.bottom) / 2;
          return x < r.left || x > r.right || y < r.top || y > r.bottom;
        };
        if (rects.some(outside)) return true;
        if (alpha >= 0.999 && !ground) ground = node;
      }
    }
    return painters.some(({ el: other, r }) => {
      if (!rects.some((t) => meets(t, r)) || own.includes(other)) return false;
      if (within(el, other) && css(other).position === "static") return false;
      return !(ground && !within(ground, other) && isUnder(other, ground));
    });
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
    for (const [node, el] of textNodes) {
      if (!/[\p{L}\p{N}]/u.test(node.textContent) || /^(script|style|noscript|option|title|desc)$/i.test(el.localName)) continue;
      if (!textsOf.has(el)) textsOf.set(el, []);
      textsOf.get(el).push(node);
    }
    const failures = [];
    let checked = 0, total = 0, unverified = frames.length;
    for (const [el, nodes] of textsOf) {
      if (checked >= 3000) break;
      const s = css(el);
      const box = rectOf(el);
      if (s.display !== "contents" && (box.width <= 1 || box.height <= 1)) continue;
      const rects = nodes.flatMap((node) => {
        range.selectNodeContents(node);
        return [...range.getClientRects()];
      }).filter((r) => r.width > 1 && r.height > 1);
      if (!rects.some(onPage) || !shown(el) || chain(el).some((n) => n.matches(":disabled, [aria-disabled='true'], [inert]"))) continue;
      const ink = inkOf(el, s);
      const colours = ink && paint(el, ink);
      if (!colours || overlapped(el, rects)) {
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
    const targets = query(TARGETS).filter(visible).slice(0, 800).map((el) => ({ el, r: hitBox(el) }));
    const small = (t) => t.r.width < 23.5 || t.r.height < 23.5;
    const undersized = [];
    let spacingExempt = 0;
    for (const t of targets.filter(small)) {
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
    return { checked: targets.length, total: undersized.length, spacingExempt, undersized: undersized.slice(0, LIMIT) };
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
    for (const el of query(TARGETS).filter((e) => !e.disabled && visible(e)).slice(0, 100)) {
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
    return { checked, unverified, total: noVisibleStyle.length, noVisibleStyle: noVisibleStyle.slice(0, LIMIT) };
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
    const layers = all.filter((el) => /fixed|sticky/.test(css(el).position) && visible(el) && !decorative(el)).map((el) => ({ el, r: rectOf(el) }));
    const elements = layers.map(({ el, r }) => ({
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
    return { elements: elements.slice(0, LIMIT), covering: elements.filter((e) => e.viewportHeightShare * e.viewportWidthShare > 0.25), overlaps: overlaps.slice(0, LIMIT) };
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
    notInspected: { frames: frames.length },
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
  };
  return report;
})()
