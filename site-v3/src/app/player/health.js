// A stream that keeps stalling should say so instead of showing the browser's spinner forever.
// Poll once a second; `hit()` is called for every `waiting` or `stalled` event. N rising seconds in a row = underrun.

export function createStallDetector({ onUnderrun, threshold = 10, setTimer = setInterval, clearTimer = clearInterval, periodMs = 1000 }) {
  let hits = 0, seen = 0, streak = 0, fired = false, timer = null;
  function poll() {
    if (hits > seen) { streak++; } else { streak = 0; fired = false; }
    seen = hits;
    if (streak >= threshold && !fired) { fired = true; onUnderrun({ seconds: streak }); }
  }
  return {
    hit() { hits++; },
    poll,
    /** Only count while playing: a paused element can legitimately report `waiting`. */
    start() { if (!timer) { seen = hits; streak = 0; fired = false; timer = setTimer(poll, periodMs); } },
    stop() { if (timer) { clearTimer(timer); timer = null; } streak = 0; },
    streak: () => streak,
  };
}
