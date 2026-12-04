// The ruler, the grid density rules and the section lookup.
import test from 'node:test';
import assert from 'node:assert/strict';
import { gridLines, snapToBar, MIN_UNIT_PX, MIN_LINE_PX } from '../src/app/player/grid.js';
import { rulerTicks, formatTime } from '../src/app/player/ruler.js';
import { createSectionLookup } from '../src/app/player/sections.js';

const steady = (bpm, dur, perBar = 4) => { const beat = 60 / bpm, beats = [], bars = []; for (let i = 0; beat * i < dur; i++) { beats.push(beat * i); if (i % perBar === 0) bars.push(beat * i); } return { beats, bars }; };
// A drummer who speeds up from 100 to 140 BPM over the track.
const dynamic = (dur) => { const beats = [], bars = []; let t = 0, i = 0; while (t < dur) { beats.push(t); if (i % 4 === 0) bars.push(t); t += 60 / (100 + 40 * (t / dur)); i++; } return { beats, bars }; };

test('grid: at every zoom the drawn lines of a unit are at least the minimum apart, for a steady grid and a dynamic one', () => {
  for (const g of [steady(128, 240), dynamic(240)]) for (let pps = 0.5; pps <= 150; pps *= 1.3) {
    const lines = gridLines({ ...g, pps, t0: 0, t1: 240 });
    for (let i = 1; i < lines.length; i++) assert.ok(lines[i].x - lines[i - 1].x >= MIN_LINE_PX - 1e-9, `pps ${pps}: ${lines[i].x - lines[i - 1].x}px apart`);
    const bar = lines.filter((l) => l.tier === 'bar' || l.tier === 'beat');
    if (bar.length > 2) { const gaps = bar.slice(1).map((l, i) => l.x - bar[i].x).sort((a, b) => a - b); assert.ok(gaps[Math.floor(gaps.length * 0.1)] >= MIN_UNIT_PX * 0.5, `pps ${pps}: unit density`); }
  }
});

test('grid: zoomed far out a 128 BPM track draws bars, not 2000 beat lines; zoomed in it draws every beat', () => {
  const g = steady(128, 240);
  assert.ok(gridLines({ ...g, pps: 4, t0: 0, t1: 240 }).length < 120);
  assert.ok(gridLines({ ...g, pps: 4, t0: 0, t1: 240 }).every((l) => l.tier !== 'beat'));
  assert.ok(gridLines({ ...g, pps: 100, t0: 0, t1: 5 }).some((l) => l.tier === 'beat'));
});

test('grid: lines sit on the recorded beat times (a tempo change does not move them), and bars are a subset of drawn lines of tier bar', () => {
  const g = dynamic(120), set = new Set(g.beats);
  for (const l of gridLines({ ...g, pps: 80, t0: 0, t1: 120 })) assert.ok(set.has(l.t), 'on a recorded beat');
  const lines = gridLines({ ...g, pps: 10, t0: 0, t1: 120 }), barSet = new Set(g.bars);
  assert.ok(lines.filter((l) => l.tier === 'bar').every((l) => barSet.has(l.t)));
});

test('grid: labels only when there is room, and phrases are the heaviest tier', () => {
  const g = steady(120, 60), noLabel = gridLines({ ...g, pps: 5 }), wide = gridLines({ ...g, pps: 130 });
  assert.ok(noLabel.every((l) => !l.label));
  assert.equal(wide.find((l) => l.t === 0).label, '1');
  assert.match(wide.find((l) => l.tier === 'beat').label, /^\d+\.\d$/);
  const withPhrase = gridLines({ ...g, phrases: [{ start: 8 }], pps: 130 });
  assert.equal(withPhrase.find((l) => l.t === 8).tier, 'phrase');
  assert.deepEqual(gridLines({ pps: 10 }), []);
  assert.deepEqual(gridLines({ ...g, pps: 0 }), []);
});

test('snapToBar takes the nearest downbeat, within half a bar', () => {
  const bars = [0, 2, 4, 6];
  assert.equal(snapToBar(3.1, bars), 4); assert.equal(snapToBar(2.9, bars), 2); assert.equal(snapToBar(99, bars), 6); assert.equal(snapToBar(-3, bars), 0); assert.equal(snapToBar(5, []), 5);
});

test('ruler: tick pixels equal a high-precision reference, no pixel is set twice, and bad input gives an empty ruler', () => {
  for (const pps of [0.37, 1, 7.7, 44.1, 150]) {
    const ticks = rulerTicks({ durationS: 200, pps }), xs = new Set();
    for (const k of ticks) {
      assert.equal(k.x, Number((BigInt(k.ms) * BigInt(Math.round(pps * 1e6))) / 1000000000n), `tick ${k.ms} ms at ${pps} px/s`);
      assert.ok(!xs.has(k.x)); xs.add(k.x);
    }
    const major = ticks.filter((k) => k.major);
    if (major.length > 1) assert.ok((major[1].x - major[0].x) >= 70 - 1 || pps >= 150 || major[1].ms - major[0].ms >= 600000, `pps ${pps}`);
  }
  for (const bad of [0, NaN, Infinity, -5]) { assert.deepEqual(rulerTicks({ durationS: bad, pps: 10 }), []); assert.deepEqual(rulerTicks({ durationS: 10, pps: bad }), []); }
  assert.equal(formatTime(65, 5), '1:05'); assert.equal(formatTime(3725, 60), '1:02:05'); assert.equal(formatTime(1.5, 0.5), '0:01.5');
});

test('sections: equals a plain find on ordered lists, with a gap, and falls back on an unordered list', () => {
  const list = [{ start: 0, end: 10 }, { start: 10, end: 25 }, { start: 30, end: 40 }, { start: 40, end: 40 }, { start: 40, end: 90 }];
  const lk = createSectionLookup(list), find = (t) => list.find((s) => t >= s.start && t < s.end) || null;
  assert.ok(lk.ordered);
  for (let t = -2; t < 95; t += 0.37) assert.equal(lk.atTime(t), find(t), `t=${t}`);
  assert.equal(lk.atTime(NaN), null); assert.equal(lk.atTime(27), null);
  const bad = [{ start: 20, end: 30 }, { start: 0, end: 10 }], lb = createSectionLookup(bad);
  assert.equal(lb.ordered, false); assert.equal(lb.atTime(5), bad[1]); assert.ok(lb.stats.scans > 0);
  assert.equal(createSectionLookup([{ start: NaN, end: 1 }]).ordered, false);
});

test('sections: forward playback hits the cache, not the search', () => {
  const list = Array.from({ length: 40 }, (_, i) => ({ start: i * 10, end: (i + 1) * 10 })), lk = createSectionLookup(list);
  for (let i = 0; i < 1000; i++) lk.atTime(i * 0.4);
  assert.ok(lk.stats.searches <= 1, `searches ${lk.stats.searches}`);
  assert.ok(lk.stats.cacheHits >= 998);
});
