// Nothing rebuilds at runtime. One shader, compiled once. Quality is canvas size only: DPR 2, 1.6, 1.3.
// Changes happen only when the page is at rest. A steady 33 ms frame is a 30 Hz lock and is left alone.
const STEPS = [2, 1.6, 1.3];

export function verdict(d) {
  if (d.length < 40) return 'wait';
  const s = [...d].sort((a, b) => a - b);
  const p50 = s[s.length >> 1], p95 = s[Math.floor(s.length * 0.95)];
  const steady = s[Math.floor(s.length * 0.9)] - s[Math.floor(s.length * 0.1)] < 6;
  if (p50 > 28 && p50 < 38 && steady) return 'locked30';
  if (p95 > 24 && !steady) return 'drop';
  if (p50 > 40) return 'drop';
  return 'ok';
}

export function watch(film, giveUp) {
  let step = 0, last = 0, moved = 0, samples = [];
  const onRaf = (t) => {
    if (last) samples.push(t - last);
    last = t;
    if (samples.length > 240) samples.shift();
    if (performance.now() - moved < 200) requestAnimationFrame(onRaf);
    else rest();
  };
  let active = false;
  const rest = () => {
    active = false; last = 0;
    if (verdict(samples) === 'drop') {
      step++;
      if (step >= STEPS.length) { giveUp(); return; }
      film.setDprCap(STEPS[step]);
    }
    samples = [];
  };
  addEventListener('scroll', () => {
    moved = performance.now();
    if (!active) { active = true; requestAnimationFrame(onRaf); }
  }, { passive: true });
}

if (typeof process !== 'undefined' && process.argv && process.argv[1] && process.argv[1].endsWith('quality.js')) {
  const fill = (v, j = 0) => Array.from({ length: 60 }, (_, i) => v + (i % 2 ? j : -j));
  console.assert(verdict(fill(33.3, 0.4)) === 'locked30', 'steady 33 ms is a lock');
  console.assert(verdict(fill(16.7, 0.4)) === 'ok', '60 fps stays');
  console.assert(verdict(fill(26, 12)) === 'drop', 'uneven and over budget drops');
  console.assert(verdict([16, 16]) === 'wait', 'too few samples waits');
  console.log('quality self-check done');
}
