/*
 * Design Sensei browser audit. No dependencies, returns a JSON-serialisable object.
 *
 * Playwright:  const report = await page.evaluate(fs.readFileSync(path, "utf8"));
 * DevTools:    paste the file into the console (the result is a promise; await it)
 * Tools that want a function (browser MCP "evaluate"): send `() => ` + this file.
 *
 * Run it on the rendered page, at a phone width first. It moves focus and restores
 * it, and changes nothing else. It reports what it can measure; "unverified" entries
 * (text over images or gradients, for example) still need your eyes.
 */
(async () => {
  "use strict";
  const LIMIT = 25;
  const doc = document.documentElement;
  const vw = doc.clientWidth;
  const vh = window.innerHeight;
  const all = [...document.body.querySelectorAll("*")].slice(0, 6000);
  const css = (el) => getComputedStyle(el);
  const rectOf = (el) => el.getBoundingClientRect();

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
    return parts.join(" > ") || el.tagName.toLowerCase();
  };

  // Rendered and perceivable: not display:none, hidden, fully transparent or a 1px "screen reader only" box.
  const visible = (el) => {
    const r = rectOf(el);
    if (r.width <= 1 || r.height <= 1) return false;
    for (let node = el; node && node.nodeType === 1; node = node.parentElement) {
      const s = css(node);
      if (s.display === "none" || s.visibility === "hidden" || parseFloat(s.opacity) < 0.05) return false;
      if (s.clip === "rect(0px, 0px, 0px, 0px)" || s.clipPath === "inset(50%)") return false;
    }
    return r.right + window.scrollX > 0 && r.bottom + window.scrollY > 0;
  };

  // ---- horizontal overflow -------------------------------------------------
  const overflow = () => {
    const width = Math.max(doc.scrollWidth, document.body.scrollWidth);
    const clips = (el) => {
      for (let p = el.parentElement; p && p !== document.body && p !== doc; p = p.parentElement) {
        if (/auto|scroll|hidden|clip/.test(css(p).overflowX)) return true;
      }
      return false;
    };
    const offenders = [];
    const found = new Set();
    if (width > vw + 1) {
      for (const el of all) {
        const r = rectOf(el);
        if (r.width === 0 || r.right <= vw + 1 || css(el).position === "fixed" || clips(el)) continue;
        found.add(el);
        if (!found.has(el.parentElement)) offenders.push({ selector: selector(el), right: Math.round(r.right), width: Math.round(r.width) });
      }
    }
    return { documentWidth: width, viewportWidth: vw, overflows: width > vw + 1, offenders: offenders.slice(0, LIMIT) };
  };

  // ---- contrast ------------------------------------------------------------
  const canvas = document.createElement("canvas");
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
  const over = (top, under) => [0, 1, 2].map((i) => top[i] * top[3] + under[i] * (1 - top[3])).concat(1);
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

  const backgroundOf = (el) => {
    const layers = [];
    for (let node = el; node && node.nodeType === 1; node = node.parentElement) {
      const s = css(node);
      if (s.backgroundImage !== "none") return null;
      const colour = rgba(s.backgroundColor);
      if (colour[3] > 0) layers.push(colour);
      if (colour[3] >= 0.999) break;
    }
    let out = [255, 255, 255, 1];
    for (let i = layers.length - 1; i >= 0; i--) out = over(layers[i], out);
    return out;
  };

  const onMedia = (el) => {
    const r = rectOf(el);
    const x = r.left + Math.min(r.width / 2, 40);
    const y = r.top + r.height / 2;
    if (x < 0 || y < 0 || x > vw || y > vh) return false;
    const stack = document.elementsFromPoint(x, y);
    for (const below of stack.slice(stack.indexOf(el) + 1)) {
      if (el.contains(below)) continue;
      if (/^(IMG|VIDEO|CANVAS|PICTURE|IFRAME)$/.test(below.tagName)) return true;
      if (rgba(css(below).backgroundColor)[3] >= 0.999) return false;
    }
    return false;
  };

  const contrast = () => {
    const failures = [];
    const seen = new Set();
    let checked = 0, total = 0, unverified = 0;
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let text = walker.nextNode(); text && checked < 3000; text = walker.nextNode()) {
      const el = text.parentElement;
      if (!el || seen.has(el) || !/[\p{L}\p{N}]/u.test(text.textContent) || /^(SCRIPT|STYLE|NOSCRIPT|OPTION)$/.test(el.tagName)) continue;
      seen.add(el);
      if (!visible(el) || el.closest(":disabled, [aria-disabled='true'], [inert]")) continue;
      const s = css(el);
      const bg = backgroundOf(el);
      const clipped = s.webkitBackgroundClip === "text" || rgba(s.webkitTextFillColor)[3] === 0;
      if (!bg || clipped || onMedia(el)) {
        unverified++;
        continue;
      }
      checked++;
      let fg = rgba(s.color);
      let opacity = 1;
      for (let node = el; node && node.nodeType === 1; node = node.parentElement) opacity *= parseFloat(css(node).opacity);
      fg = over([fg[0], fg[1], fg[2], fg[3] * opacity], bg);
      const size = parseFloat(s.fontSize);
      const large = size >= 24 || (size >= 18.66 && parseInt(s.fontWeight, 10) >= 700);
      const required = large ? 3 : 4.5;
      const value = ratio(fg, bg);
      if (value < required - 0.005) {
        total++;
        if (failures.length < LIMIT) {
          failures.push({ selector: selector(el), text: text.textContent.trim().slice(0, 40), ratio: Math.floor(value * 100) / 100, required, fg: hex(fg), bg: hex(bg) });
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
    const targets = [...document.querySelectorAll(TARGETS)].filter(visible).slice(0, 800).map((el) => ({ el, r: hitBox(el) }));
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
    const list = [...document.images];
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
    const sheet = document.createElement("style");
    sheet.textContent = "*, *::before, *::after { transition: none !important; }";
    document.head.appendChild(sheet);
    const before = document.activeElement, x = window.scrollX, y = window.scrollY;
    if (before && before.blur) before.blur();
    const PROPS = ["outlineStyle", "outlineWidth", "outlineColor", "boxShadow", "borderColor", "borderWidth", "backgroundColor", "color", "textDecorationLine", "textDecorationThickness"];
    const snap = (el) => {
      const values = [];
      for (const [node, pseudo] of [[el, null], [el, "::after"], [el, "::before"], [el.parentElement, null]]) {
        const s = getComputedStyle(node, pseudo);
        values.push(PROPS.map((p) => (p.startsWith("outline") && p !== "outlineStyle" && s.outlineStyle === "none" ? "" : s[p])).join("|"));
      }
      return values.join("||");
    };
    const noVisibleStyle = [];
    let checked = 0, unverified = 0;
    for (const el of [...document.querySelectorAll(TARGETS)].filter((e) => !e.disabled && visible(e)).slice(0, 100)) {
      const resting = snap(el);
      el.focus({ preventScroll: true, focusVisible: true });
      if (document.activeElement !== el || !el.matches(":focus-visible")) {
        unverified++;
      } else {
        checked++;
        if (snap(el) === resting && css(el).outlineStyle !== "auto") noVisibleStyle.push({ selector: selector(el) });
      }
      el.blur();
    }
    sheet.remove();
    if (before && before.focus && before !== document.body) before.focus({ preventScroll: true });
    window.scrollTo(x, y);
    return { checked, unverified, total: noVisibleStyle.length, noVisibleStyle: noVisibleStyle.slice(0, LIMIT) };
  };

  // ---- headings and accessible names ----------------------------------------
  const headings = () => {
    const found = [...document.querySelectorAll("h1, h2, h3, h4, h5, h6, [role=heading][aria-level]")]
      .filter((h) => css(h).display !== "none" && css(h).visibility !== "hidden")
      .map((h) => ({ level: Number(h.getAttribute("aria-level") || h.tagName[1]), text: h.textContent.trim().replace(/\s+/g, " ").slice(0, 60) }));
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
    if (ids.some((id) => (document.getElementById(id) || {}).textContent?.trim())) return true;
    if ((el.getAttribute("aria-label") || "").trim() || (el.getAttribute("title") || "").trim()) return true;
    return false;
  };

  const names = () => {
    const controls = [...document.querySelectorAll("input:not([type=hidden]):not([type=submit]):not([type=reset]):not([type=button]):not([type=image]), select, textarea")]
      .filter((el) => visible(el) && !named(el) && ![...(el.labels || [])].some((l) => l.textContent.trim()));
    const empty = [...document.querySelectorAll("a[href], button, [role=button], input[type=button], input[type=image]")].filter((el) => {
      if (!visible(el) || named(el) || el.textContent.trim() || (el.tagName === "INPUT" && (el.value || el.alt))) return false;
      return ![...el.querySelectorAll("img[alt], svg title, [aria-label]")].some((c) => (c.getAttribute("alt") || c.getAttribute("aria-label") || c.textContent || "").trim());
    });
    const frames = [...document.querySelectorAll("iframe")].filter((el) => visible(el) && !named(el));
    const list = (items) => items.slice(0, LIMIT).map((el) => ({ selector: selector(el) }));
    return { controlsWithoutLabel: list(controls), emptyButtonsOrLinks: list(empty), framesWithoutTitle: list(frames) };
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
        if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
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
    const h1 = document.querySelector("h1");
    return {
      loaded: [...new Set(faces.filter((f) => f.status === "loaded").map(describe))].slice(0, LIMIT),
      failed: [...new Set(faces.filter((f) => f.status === "error").map(describe))].slice(0, LIMIT),
      body: css(document.body).fontFamily,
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
