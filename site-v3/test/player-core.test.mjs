// The player core against a fake <audio>, a fake document and a fake clock: no browser, no network.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createPlayer } from '../src/app/player/player.js';
import { createLoop } from '../src/app/player/loop.js';
import { createStallDetector } from '../src/app/player/health.js';
import { audibleTime, contextLatency, createLatencyProbe, toAnalysisTime, toElementTime } from '../src/app/player/clock.js';
import { probeRange } from '../src/app/player/probe.js';

const record = (durationS = 30) => ({ gamma: 1, scale: 1, duration_s: durationS, levels: { detail: { cols_per_s: 2, data: new Uint8Array(durationS * 2 * 6) } } });

function fakeAudio() {
  const l = {}, a = {
    paused: true, ended: false, currentTime: 0, duration: NaN, playbackRate: 1, src: '', readyState: 0, error: null,
    plays: [], pauses: 0, loads: 0,
    addEventListener: (t, f) => (l[t] ||= []).push(f), removeEventListener() {},
    fire: (t) => (l[t] || []).forEach((f) => f({})),
    play() { a.pauses === 0 && 0; return new Promise((res, rej) => a.plays.push({ res: () => { a.paused = false; a.fire('playing'); res(); }, rej })); },
    pause() { a.pauses++; a.paused = true; a.fire('pause'); },
    load() { a.loads++; },
  };
  return a;
}
const fakeDoc = () => { const l = {}; return { hidden: false, addEventListener: (t, f) => (l[t] ||= []).push(f), removeEventListener() {}, fire: (t) => (l[t] || []).forEach((f) => f()) }; };
const fakeRaf = () => { let n = 0; const q = new Map(); return { raf: (f) => { q.set(++n, f); return n; }, caf: (id) => q.delete(id), pending: () => q.size, run: () => { const e = [...q]; q.clear(); e.forEach(([, f]) => f(1)); } }; };
const make = (extra = {}) => { const audio = fakeAudio(), doc = fakeDoc(), r = fakeRaf(), p = createPlayer({ audio, doc, raf: r.raf, caf: r.caf, nav: {}, setTimer: () => 0, clearTimer() {}, ...extra }); return { audio, doc, r, p }; };

test('duration: NaN or Infinity from a stream falls back to the record, and the element wins once it knows', async () => {
  const { audio, p } = make();
  await p.load({ src: '/a', record: record(30) });
  assert.equal(p.duration, 30);
  audio.duration = Infinity; assert.equal(p.duration, 30);
  audio.duration = 29.5; assert.equal(p.duration, 29.5);
});

test('the picture is built from the record with no audio fetch: only src is written, never read for data', async () => {
  const { audio, p } = make();
  let reads = 0; Object.defineProperty(audio, 'src', { set() {}, get() { reads++; return ''; } });
  await p.load({ src: '/a', record: record() });
  assert.equal(reads, 0); assert.ok(p.track.record.levels.detail.n > 0);
});

test('generation guard: a pause that arrives while play() is pending wins, and no sound follows', async () => {
  const { audio, p } = make();
  await p.load({ src: '/a', record: record() });
  const states = []; p.on('state', (s) => states.push(s.playing));
  const started = p.play(), g = p.generation;
  p.pause();
  assert.ok(p.generation > g);
  audio.plays[0].res();                                   // the browser answers late
  assert.equal(await started, false);
  assert.equal(audio.paused, true, 'the late start was stopped again');
});

test('play(): AbortError is not an error, NotAllowedError becomes a playrejected event', async () => {
  const { audio, p } = make();
  const events = []; p.on('error', () => events.push('error')); p.on('playrejected', () => events.push('rejected'));
  let s = p.play(); audio.plays[0].rej(Object.assign(new Error('x'), { name: 'AbortError' })); assert.equal(await s, false);
  s = p.play(); audio.plays[1].rej(Object.assign(new Error('x'), { name: 'NotAllowedError' })); assert.equal(await s, false);
  s = p.play(); audio.plays[2].rej(Object.assign(new Error('x'), { name: 'EncodingError' })); assert.equal(await s, false);
  assert.deepEqual(events, ['rejected', 'error']);
});

test('track switch guard: A then B, A answers last, the player shows B', async () => {
  const { audio, p } = make();
  let resolveA, resolveB;
  const a = p.load({ src: '/a', loadRecord: () => new Promise((r) => { resolveA = r; }) });
  const b = p.load({ src: '/b', loadRecord: () => new Promise((r) => { resolveB = r; }) });
  resolveB(record(20)); assert.equal(await b, true);
  resolveA(record(99)); assert.equal(await a, false);
  assert.equal(audio.src, '/b'); assert.equal(p.duration, 20); assert.equal(p.track.src, '/b');
});

test('a failed record load of the current track is reported, of a stale one is ignored', async () => {
  const { p } = make(); const errs = [];
  p.on('error', (e) => errs.push(e));
  const stale = p.load({ src: '/a', loadRecord: () => Promise.reject(new Error('late')) });
  const cur = p.load({ src: '/b', record: record() });
  assert.equal(await stale, false); assert.equal(await cur, true); assert.equal(errs.length, 0);
  assert.equal(await p.load({ src: '/c', loadRecord: () => Promise.reject(new Error('boom')) }), false); assert.equal(errs.length, 1);
});

test('seek clamps to [0, duration]', async () => {
  const { audio, p } = make(); await p.load({ src: '/a', record: record(30) });
  assert.equal(p.seek(-5), 0); assert.equal(p.seek(99), 30); assert.equal(p.seek(12.5), 12.5); assert.equal(audio.currentTime, 12.5); assert.equal(p.seek(NaN), 0);
});

test('hidden tab: no rAF is requested, the position still advances through timeupdate, ended runs the next-track callback', async () => {
  const { audio, doc, r, p } = make();
  await p.load({ src: '/a', record: record() });
  const times = []; let next = 0; p.on('time', (t) => times.push(t.t)); p.on('next', () => next++);
  const s = p.play(); audio.plays[0].res(); await s;                    // 'playing' starts the loop
  assert.equal(r.pending(), 1, 'one frame requested while visible');
  doc.hidden = true; doc.fire('visibilitychange');
  assert.equal(r.pending(), 0, 'the frame is cancelled when hidden');
  audio.currentTime = 4; audio.fire('timeupdate'); audio.currentTime = 5; audio.fire('timeupdate');
  assert.ok(times.includes(4) && times.includes(5)); assert.equal(r.pending(), 0, 'still no rAF');
  audio.fire('ended'); assert.equal(next, 1);
  doc.hidden = false; r.run();
});

test('exactly one rAF is ever pending, and visible timeupdates do not double-drive the loop', async () => {
  const { audio, r, p } = make(); await p.load({ src: '/a', record: record() });
  const times = []; p.on('time', (t) => times.push(t));
  const s = p.play(); audio.plays[0].res(); await s;
  const before = times.length;
  for (let i = 0; i < 5; i++) { audio.fire('timeupdate'); assert.equal(r.pending(), 1); }
  assert.equal(times.length, before, 'timeupdate adds nothing while frames are coming');
  r.run(); assert.equal(r.pending(), 1); assert.equal(times.length, before + 1);
});

test('stop settles once: pausing twice at the same time dispatches one final time event', async () => {
  const { audio, p } = make(); await p.load({ src: '/a', record: record() });
  const s = p.play(); audio.plays[0].res(); await s;
  let n = 0; p.on('time', () => n++);
  audio.currentTime = 7; audio.fire('pause'); audio.fire('pause');
  assert.equal(n, 1);
});

test('the audible time is shown, not the element time, once latency is known', async () => {
  const { audio, p } = make({ latency: () => 0.2 }); await p.load({ src: '/a', record: record() });
  const s = p.play(); audio.plays[0].res(); await s;
  let last; p.on('time', (t) => { last = t; });
  audio.currentTime = 10; audio.fire('seeked');
  assert.ok(Math.abs(last.audible - 9.8) < 1e-9); assert.equal(last.t, 10);
});

test('clock: stopped, before the latency has elapsed, after, and latency that is NaN or negative', () => {
  assert.equal(audibleTime({ t: 5, playing: false, outputLatency: 0.3 }), 5);
  assert.equal(audibleTime({ t: 2.1, playing: true, startPos: 2, outputLatency: 0.3 }), 2, 'held at the start, never backwards');
  assert.ok(Math.abs(audibleTime({ t: 3, playing: true, startPos: 2, outputLatency: 0.3 }) - 2.7) < 1e-12);
  for (const bad of [NaN, -1, Infinity, undefined]) assert.equal(audibleTime({ t: 3, playing: true, startPos: 0, outputLatency: bad }), bad === Infinity ? 3 : 3);
  assert.equal(audibleTime({ t: NaN, playing: true }), 0);
  assert.ok(Math.abs(contextLatency({ outputLatency: 0.12, baseLatency: 0.01 }) - 0.13) < 1e-12);
  assert.equal(contextLatency({ baseLatency: 0.01 }), 0.01); assert.equal(contextLatency(null), 0);
  const probe = createLatencyProbe({}); assert.equal(probe.get(), 0);
  const made = []; const probe2 = createLatencyProbe({ AudioContext: class { constructor() { made.push(this); this.outputLatency = 0.05; } close() { this.closed = true; } } });
  assert.equal(probe2.get(), 0.05); probe2.get(); assert.equal(made.length, 1, 'one context only'); probe2.close(); assert.ok(made[0].closed);
});

test('stall detector: 9 rising seconds then a flat one does nothing; 10 rising fire once; it resets afterwards', () => {
  const fired = []; const d = createStallDetector({ onUnderrun: (x) => fired.push(x.seconds) });
  for (let i = 0; i < 9; i++) { d.hit(); d.poll(); } d.poll(); assert.equal(fired.length, 0); assert.equal(d.streak(), 0);
  for (let i = 0; i < 12; i++) { d.hit(); d.poll(); } assert.deepEqual(fired, [10]);
  d.poll(); for (let i = 0; i < 10; i++) { d.hit(); d.poll(); } assert.equal(fired.length, 2);
});

test('the player counts waiting and stalled events into the detector and reports an underrun', async () => {
  const ticks = []; const { audio, p } = make({ setTimer: (f) => { ticks.push(f); return ticks.length; }, clearTimer() {} });
  await p.load({ src: '/a', record: record() });
  const got = []; p.on('underrun', (u) => got.push(u));
  const s = p.play(); audio.plays[0].res(); await s;
  for (let i = 0; i < 10; i++) { audio.fire(i % 2 ? 'waiting' : 'stalled'); ticks[0](); }
  assert.equal(got.length, 1);
});

test('Media Session: metadata, action handlers, playback state and a position state that never has an unknown duration', async () => {
  const handlers = {}, calls = [];
  const mediaSession = { metadata: null, playbackState: 'none', setActionHandler: (n, f) => { if (n === 'stop') throw new Error('unsupported'); handlers[n] = f; }, setPositionState: (s) => calls.push(s) };
  const { audio, p } = make({ nav: { mediaSession }, win: { MediaMetadata: class { constructor(m) { Object.assign(this, m); } } } });
  await p.load({ src: '/a', record: record(30), metadata: { title: 'Mix', artist: 'Sonobolt' } });
  assert.equal(mediaSession.metadata.title, 'Mix');
  assert.deepEqual(Object.keys(handlers).sort(), ['nexttrack', 'pause', 'play', 'previoustrack', 'seekbackward', 'seekforward', 'seekto']);
  const s = p.play(); audio.plays[0].res(); await s;
  assert.equal(mediaSession.playbackState, 'playing');
  handlers.seekto({ seekTime: 12 }); assert.equal(audio.currentTime, 12);
  handlers.seekforward({}); assert.equal(audio.currentTime, 22);
  handlers.pause(); assert.equal(mediaSession.playbackState, 'paused');
  let skipped = 0; p.on('next', () => skipped++); handlers.nexttrack(); assert.equal(skipped, 1);
  assert.ok(calls.length > 0 && calls.every((c) => c.duration > 0 && c.position >= 0 && c.position <= c.duration));
});

test('loop: frames only while visible and running; destroy stops everything', () => {
  const doc = fakeDoc(), r = fakeRaf(), seen = [];
  const loop = createLoop({ onFrame: (_, src) => seen.push(src), doc, raf: r.raf, caf: r.caf, now: () => 0 });
  loop.start(); r.run(); r.run(); assert.deepEqual(seen, ['raf', 'raf']);
  loop.stop(); assert.equal(r.pending(), 0); loop.timeupdate(); assert.equal(seen.length, 2);
  loop.destroy();
});

test('range probe: 206 supported, 200 unsupported, throw or opaque unknown, always no-store', async () => {
  const seen = [];
  const f = (status, extra = {}) => async (url, init) => { seen.push(init); return { status, ...extra }; };
  assert.equal(await probeRange('/m', f(206)), 'supported');
  assert.equal(await probeRange('/m', f(200)), 'unsupported');
  assert.equal(await probeRange('/m', f(403)), 'unknown');
  assert.equal(await probeRange('/m', f(0, { type: 'opaque' })), 'unknown');
  assert.equal(await probeRange('/m', async () => { throw new Error('net'); }), 'unknown');
  assert.ok(seen.every((i) => i.cache === 'no-store' && i.headers.Range === 'bytes=0-1'));
});

test('playback lead: the record carries it, the player reports analysis time behind element time, seeks go the other way', async () => {
  const withLead = { ...record(30), playback_lead_ms: 50 };
  const { audio, p } = make();
  await p.load({ src: '/a', record: withLead });
  assert.equal(p.track.record.leadS, 0.05);
  const s = p.play(); audio.plays[0].res(); await s;
  let last; p.on('time', (t) => { last = t; });
  audio.currentTime = 10; audio.fire('seeked');
  assert.ok(Math.abs(last.analysis - 9.95) < 1e-9 && last.t === 10);
  assert.equal(toElementTime(9.95, 0.05), 10);
  assert.equal(toAnalysisTime(0.01, 0.05), 0, 'never before the start');
  for (const bad of [undefined, null, NaN, -20, 'x']) {
    const { p: q } = make(); await q.load({ src: '/a', record: { ...record(30), playback_lead_ms: bad } });
    assert.equal(q.track.record.leadS, 0, `lead ${bad} is ignored`);
  }
});
