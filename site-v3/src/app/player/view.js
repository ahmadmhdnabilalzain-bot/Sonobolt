// The scrollable waveform: canvases of at most 1000 CSS px, and only the ones near the viewport exist.
import { aggregate } from './aggregate.js';
import { drawChunk } from './paint.js';
import { prepareCanvas, watchDpr } from './canvas.js';

export const CHUNK_PX = 1000;
export const OVERSCAN = 1.5;            // viewport widths kept mounted on each side
export const SCROLL_STEP = 100;         // px of scroll before the mounted set is looked at again

/** Indices of the chunks that touch [visStart, visEnd), for a track `total` px wide cut into `chunkW` pieces. */
export function visibleChunks(total, chunkW, visStart, visEnd) {
  if (!(total > 0) || !(chunkW > 0) || !(visEnd > visStart)) return [];
  const first = Math.max(0, Math.floor(visStart / chunkW)), last = Math.min(Math.ceil(total / chunkW) - 1, Math.ceil(visEnd / chunkW) - 1);
  const out = [];
  for (let i = first; i <= last; i++) out.push(i);
  return out;
}

/** The mounted window for a scroll position: the viewport plus `OVERSCAN` widths on both sides. */
export const mountedWindow = (scrollLeft, viewW) => [scrollLeft - OVERSCAN * viewW, scrollLeft + viewW + OVERSCAN * viewW];

/**
 * host: an element that scrolls horizontally. The view fills it with one content div `total` px wide.
 * pyramid: createPyramid(...). Returns { setZoom, redraw, mounted, destroy }.
 */
export function createWaveformView({ host, pyramid, pxPerSecond, heightCss = 120, colours, win = window, doc = document }) {
  const content = doc.createElement('div');
  content.style.cssText = 'position:relative;height:' + heightCss + 'px';
  host.appendChild(content);
  const live = new Map();                 // chunk index -> canvas
  let pps = pxPerSecond, lastScroll = -Infinity, dpr = win.devicePixelRatio || 1;
  const totalPx = () => Math.ceil(pyramid.decoded.durationS * pps);

  function paint(i, canvas) {
    const x0 = i * CHUNK_PX, w = Math.min(CHUNK_PX, totalPx() - x0);
    if (w <= 0) return;
    const ctx = prepareCanvas(canvas, w, heightCss, dpr);
    drawChunk(ctx, aggregate(pyramid.levelFor(pps), pps, x0, w), w, heightCss, colours);
    canvas.style.left = x0 + 'px';
  }

  function sync(force) {
    const s = host.scrollLeft;
    if (!force && Math.abs(s - lastScroll) < SCROLL_STEP) return;
    lastScroll = s;
    const [a, b] = mountedWindow(s, host.clientWidth || 1000), want = new Set(visibleChunks(totalPx(), CHUNK_PX, a, b));
    for (const [i, c] of live) if (!want.has(i)) { c.remove(); live.delete(i); }
    for (const i of want) {
      if (live.has(i)) continue;
      const c = doc.createElement('canvas');
      c.style.cssText = 'position:absolute;top:0';
      content.appendChild(c); live.set(i, c); paint(i, c);
    }
  }

  const onScroll = () => sync(false);
  host.addEventListener('scroll', onScroll, { passive: true });
  const stopDpr = watchDpr((d) => { dpr = d; redraw(); }, win);

  function redraw() { content.style.width = totalPx() + 'px'; for (const [i, c] of live) paint(i, c); sync(true); }
  content.style.width = totalPx() + 'px';
  sync(true);

  return {
    setZoom(next) { pps = next; for (const [, c] of live) c.remove(); live.clear(); content.style.width = totalPx() + 'px'; sync(true); },
    redraw,
    mounted: () => live.size,
    content,
    destroy() { host.removeEventListener('scroll', onScroll); stopDpr(); content.remove(); live.clear(); },
  };
}
