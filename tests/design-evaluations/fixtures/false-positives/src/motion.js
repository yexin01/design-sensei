const query = window.matchMedia("(prefers-reduced-motion: reduce)");

export function start(canvas) {
  if (query.matches) return () => {};
  let frame = 0;
  const context = canvas.getContext("2d");
  const ratio = Math.min(window.devicePixelRatio || 1, 2);
  function tick() {
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    frame = requestAnimationFrame(tick);
  }
  tick();
  document.querySelector("#top").scrollIntoView({ block: "start" });
  return () => cancelAnimationFrame(frame);
}

export const focusLater = (el) => requestAnimationFrame(() => el.focus());
