// Device pixel ratio: round the bitmap to whole device pixels, then scale by the bitmap's real ratio, not by dpr.
// At 1.25 or 2.625 the browser truncates a fractional size, and scaling by dpr leaves the last column half drawn.

export const bitmapSize = (cssPx, dpr) => Math.max(1, Math.round(cssPx * (dpr > 0 ? dpr : 1)));

/** Size the canvas and return a context whose units are CSS px. */
export function prepareCanvas(canvas, cssW, cssH, dpr) {
  canvas.width = bitmapSize(cssW, dpr);
  canvas.height = bitmapSize(cssH, dpr);
  canvas.style.width = cssW + 'px';
  canvas.style.height = cssH + 'px';
  const ctx = canvas.getContext('2d');
  ctx.setTransform(canvas.width / cssW, 0, 0, canvas.height / cssH, 0, 0);
  return ctx;
}

/** Calls `onChange(newDpr)` when the ratio changes (browser zoom, window moved to another screen). Returns a stop function. */
export function watchDpr(onChange, win = window) {
  if (!win.matchMedia) return () => {};
  let mq = null, stopped = false;
  const arm = () => {
    mq = win.matchMedia(`(resolution: ${win.devicePixelRatio || 1}dppx)`);
    mq.addEventListener('change', fire, { once: true });
  };
  const fire = () => { if (stopped) return; onChange(win.devicePixelRatio || 1); arm(); };
  arm();
  return () => { stopped = true; if (mq) mq.removeEventListener('change', fire); };
}
