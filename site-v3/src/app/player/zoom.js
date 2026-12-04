// Zoom: steps from the data's own resolution, a floor taken from the record, and the pointer's point held still.

/** Finest honest zoom: one stored column per pixel. Follows the record, so a record with 300 columns/s zooms twice as far as 150. */
export const maxPxPerSecond = (decoded) => decoded.finest.colsPerS;

/** Zoom that fits the whole track in `viewW` px (never beyond the floor). */
export const fitPxPerSecond = (decoded, viewW) => Math.min(maxPxPerSecond(decoded), Math.max(1e-6, viewW / Math.max(decoded.durationS, 1e-6)));

export function clampPxPerSecond(v, minPps, maxPps) {
  if (!Number.isFinite(v)) return minPps;
  return Math.min(maxPps, Math.max(minPps, v));
}

/** Discrete steps: the fit zoom, then each x2 up to the floor (the last step is the floor itself). */
export function zoomSteps(minPps, maxPps) {
  const steps = [];
  for (let v = minPps; v < maxPps; v *= 2) steps.push(v);
  steps.push(maxPps);
  return steps;
}

/** New scrollLeft after a zoom from oldPps to newPps that keeps the pixel at `anchorX` (from the viewport's left) still. */
export function anchoredScrollLeft({ scrollLeft, anchorX, oldPps, newPps, contentW, viewW }) {
  let s = Math.round(((scrollLeft + anchorX) * newPps) / oldPps - anchorX);
  if (Number.isFinite(contentW) && Number.isFinite(viewW)) s = Math.min(s, Math.max(0, contentW - viewW));
  return Math.max(0, s);
}

/** Where to anchor: the pointer if it is over the view, else the playhead if on screen, else the current section's centre, else the view's centre. */
export function zoomAnchorX({ pointerX = null, playheadX = null, sectionCenterX = null, viewW }) {
  const inView = (x) => Number.isFinite(x) && x >= 0 && x <= viewW;
  if (inView(pointerX)) return pointerX;
  if (inView(playheadX)) return playheadX;
  if (inView(sectionCenterX)) return sectionCenterX;
  return viewW / 2;
}
