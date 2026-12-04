// The playhead shows what the listener hears. The element's currentTime runs ahead of the sound by the output path
// (a speaker is ~10 ms, Bluetooth 100-250 ms), so the picture shows currentTime minus that, and never trails the sound.
// Only for drawing: never feed this back into a seek or a resume.

const clean = (v) => (Number.isFinite(v) && v > 0 ? v : 0);

/** Audible position. While playing, held at the start until the latency has elapsed, so the playhead never jumps back. */
export function audibleTime({ t, playing, startPos = 0, outputLatency = 0 }) {
  if (!Number.isFinite(t)) return 0;
  if (!playing) return t;
  const lat = clean(outputLatency);
  return Math.max(startPos, t - lat);
}

/** The analysis timeline (where the grid, sections and waveform were measured) for a time on the element's timeline. */
export const toAnalysisTime = (elementT, leadS = 0) => Math.max(0, elementT - clean(leadS));
/** The element time at which the sound measured at `analysisT` is played. Seeks use this. */
export const toElementTime = (analysisT, leadS = 0) => analysisT + clean(leadS);

/** outputLatency + baseLatency of an AudioContext, 0 where the browser does not say (Safari has no outputLatency). */
export const contextLatency = (ctx) => (ctx ? clean(ctx.outputLatency) + clean(ctx.baseLatency) : 0);

/**
 * A probe: one idle AudioContext (never connected to anything) that is only asked how long the output path is.
 * Created on the first call after a user gesture; `get()` is 0 until then or where there is no AudioContext.
 */
export function createLatencyProbe(win = typeof window !== 'undefined' ? window : {}) {
  let ctx = null, tried = false;
  return {
    get() {
      if (!tried) {
        tried = true;
        try { const AC = win.AudioContext || win.webkitAudioContext; if (AC) ctx = new AC({ latencyHint: 'playback' }); } catch (_) { ctx = null; }
      }
      return contextLatency(ctx);
    },
    close() { try { if (ctx) ctx.close(); } catch (_) { /* nothing to close */ } ctx = null; },
  };
}
