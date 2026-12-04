// One animation loop. While the tab is visible a single requestAnimationFrame drives the picture; while it is hidden
// (frames stop) the media element's `timeupdate` (about 4 a second) is the only driver, so progress, the next-track logic
// and the section label keep working with the window minimised or the phone locked.

export function createLoop({ onFrame, doc = document, raf = (f) => requestAnimationFrame(f), caf = (id) => cancelAnimationFrame(id), now = () => performance.now() }) {
  let id = 0, running = false, settledAt = NaN;
  const hidden = () => !!doc.hidden;
  const frame = (ts) => { id = 0; if (!running) return; onFrame(ts ?? now(), 'raf'); if (running && !hidden() && !id) id = raf(frame); };
  const arm = () => { if (running && !hidden() && !id) id = raf(frame); };
  const onVis = () => { if (hidden()) { if (id) { caf(id); id = 0; } onFrame(now(), 'visibility'); } else arm(); };
  doc.addEventListener('visibilitychange', onVis);
  return {
    start() { running = true; settledAt = NaN; arm(); },
    stop() { running = false; if (id) { caf(id); id = 0; } },
    /** Wire to the element's `timeupdate`: drives the loop's work only while hidden (when frames are not coming). */
    timeupdate() { if (running && hidden()) onFrame(now(), 'timeupdate'); },
    /** The one settle event after a stop; a second call with the same time does nothing. */
    settle(t, fn) { if (settledAt === t) return false; settledAt = t; fn(t); return true; },
    isRunning: () => running,
    frameRequested: () => id !== 0,
    destroy() { this.stop(); doc.removeEventListener('visibilitychange', onVis); },
  };
}
