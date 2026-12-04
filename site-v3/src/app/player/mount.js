// The player on a page: waveform, ruler and grid, section strip, playhead, click-to-seek and pointer-anchored zoom.
// `mountPlayer({ host, audio, src, record })` -> the player plus { zoomBy, destroy }. The page owns the surrounding controls.
import { createPlayer } from './player.js';
import { createPyramid } from './pyramid.js';
import { createWaveformView } from './view.js';
import { createLatencyProbe, toElementTime } from './clock.js';
import { createSectionLookup } from './sections.js';
import { gridLines } from './grid.js';
import { rulerTicks } from './ruler.js';
import { anchoredScrollLeft, clampPxPerSecond, fitPxPerSecond, maxPxPerSecond, zoomAnchorX } from './zoom.js';
import { parseWaveform } from './waveform-data.js';
import { prepareCanvas } from './canvas.js';

const RULER_H = 22, WAVE_H = 120;

export function mountPlayer({ host, audio, src, record, sections = [], metadata, win = window, doc = document }) {
  const decoded = parseWaveform(record), pyramid = createPyramid(decoded), lookup = createSectionLookup(sections);
  const latency = createLatencyProbe(win);
  const player = createPlayer({ audio, doc, win, nav: win.navigator, latency: () => latency.get() });
  const scroller = doc.createElement('div');
  scroller.className = 'sbp-scroll';
  scroller.style.cssText = 'position:relative;overflow-x:auto;overflow-y:hidden;touch-action:pan-x';
  const overlay = doc.createElement('canvas');          // ruler, grid and section tint: one canvas the width of the viewport, redrawn on scroll
  overlay.style.cssText = `position:sticky;left:0;display:block;height:${RULER_H}px;pointer-events:none`;
  const playhead = doc.createElement('div');
  playhead.className = 'sbp-playhead';
  playhead.style.cssText = `position:absolute;top:0;bottom:0;left:0;width:2px;background:#fff;will-change:transform;pointer-events:none;z-index:2`;
  playhead.setAttribute('data-playhead', '');
  const label = doc.createElement('div');
  label.setAttribute('data-section', '');
  host.append(scroller, label);
  scroller.append(overlay);

  const viewW = () => scroller.clientWidth || 800;
  const minPps = fitPxPerSecond(decoded, viewW()), maxPps = maxPxPerSecond(decoded);
  let pps = minPps;
  const wave = createWaveformView({ host: scroller, pyramid, pxPerSecond: pps, heightCss: WAVE_H, win, doc });
  wave.content.append(playhead);
  wave.content.setAttribute('data-wave', '');

  function drawOverlay() {
    const w = viewW(), s = scroller.scrollLeft, dpr = win.devicePixelRatio || 1, ctx = prepareCanvas(overlay, w, RULER_H, dpr);
    ctx.clearRect(0, 0, w, RULER_H);
    ctx.font = '10px ui-monospace, monospace'; ctx.fillStyle = '#9aa'; ctx.strokeStyle = '#678';
    const t0 = s / pps, t1 = (s + w) / pps;
    for (const k of rulerTicks({ durationS: decoded.durationS, pps, t0, t1 })) {
      const x = k.x - s; if (x < -50 || x > w + 50) continue;
      ctx.beginPath(); ctx.moveTo(x + 0.5, k.major ? 8 : 15); ctx.lineTo(x + 0.5, RULER_H); ctx.stroke();
      if (k.label) ctx.fillText(k.label, x + 3, 10);
    }
    ctx.strokeStyle = 'rgba(255,255,255,.35)';
    for (const l of gridLines({ beats: decoded.beats, bars: decoded.bars, phrases: decoded.phrases, pps, t0, t1 })) {
      const x = l.x - s; ctx.lineWidth = l.tier === 'phrase' ? 2 : 1; ctx.beginPath(); ctx.moveTo(x + 0.5, l.tier === 'beat' ? 17 : 12); ctx.lineTo(x + 0.5, RULER_H); ctx.stroke();
      if (l.label) { ctx.fillStyle = '#cde'; ctx.fillText(l.label, x + 3, 21); ctx.fillStyle = '#9aa'; }
    }
  }
  scroller.addEventListener('scroll', drawOverlay, { passive: true });

  let lastLabel = null;
  player.on('time', ({ analysis }) => {
    const x = analysis * pps;
    playhead.style.transform = `translate3d(${x}px,0,0)`;
    playhead.setAttribute('data-t', analysis.toFixed(3));
    const s = scroller.scrollLeft, w = viewW();
    if (player.playing && (x > s + w * 0.92 || x < s)) scroller.scrollLeft = Math.max(0, x - w * 0.1);          // follow the playhead
    const sec = lookup.atTime(analysis), name = sec ? sec.label || sec.name || '' : '';
    if (name !== lastLabel) { lastLabel = name; label.textContent = name; }
  });

  /** Zoom by `factor`, keeping the pixel at anchorX (default: pointer-less rule) fixed. */
  function zoomTo(next, anchorX) {
    const target = clampPxPerSecond(next, minPps, maxPps);
    if (target === pps) return pps;
    const old = pps, s = scroller.scrollLeft;
    pps = target;
    wave.setZoom(pps);
    scroller.scrollLeft = anchoredScrollLeft({ scrollLeft: s, anchorX, oldPps: old, newPps: pps, contentW: Math.ceil(decoded.durationS * pps), viewW: viewW() });
    drawOverlay();
    return pps;
  }
  const zoomBy = (factor, anchorX) => zoomTo(pps * factor, anchorX ?? zoomAnchorX({ playheadX: audio.currentTime * pps - scroller.scrollLeft, viewW: viewW() }));
  scroller.addEventListener('wheel', (e) => {
    if (!(e.ctrlKey || e.metaKey)) return;
    e.preventDefault();
    const r = scroller.getBoundingClientRect();
    zoomBy(e.deltaY < 0 ? 1.25 : 0.8, zoomAnchorX({ pointerX: e.clientX - r.left, viewW: viewW() }));
  }, { passive: false });
  wave.content.addEventListener('pointerdown', (e) => {
    const r = wave.content.getBoundingClientRect();
    player.seek(toElementTime((e.clientX - r.left) / pps, decoded.leadS));
  });

  player.load({ src, record, metadata });
  drawOverlay();
  return Object.assign(player, { zoomBy, pxPerSecond: () => pps, view: wave, scroller, destroy() { latency.close(); wave.destroy(); scroller.remove(); label.remove(); } });
}
