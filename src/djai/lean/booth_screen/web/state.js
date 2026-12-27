// What every deck and control is doing at one moment of the mix. Pure: no DOM.
export const PARTS = ['drums', 'bass', 'voice', 'melody'];
export const OFF = -60;
const BEATS = 4;

export const gain = (db) => (db <= OFF ? 0 : 10 ** (db / 20));

// Mix bar (counted from 1, fractional) and the tempo at time t, from the time of every beat.
export function barAt(beats, t) {
  let lo = 0, hi = beats.length - 2;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (beats[mid] <= t) lo = mid; else hi = mid - 1;
  }
  const length = beats[lo + 1] - beats[lo];
  return { bar: 1 + (lo + (t - beats[lo]) / length) / BEATS, bpm: 60 / length };
}

// The engine's rule: a straight line between points, held outside them, the later value on a jump.
export function lane(points, bar, fallback, hz = false) {
  if (!points || !points.length) return fallback;
  let before = null, after = null;
  for (const p of points) {
    if (p[0] <= bar + 1e-9) before = p;
    else { after = p; break; }
  }
  if (!before) return points[0][1];
  if (!after) return before[1];
  const u = (bar - before[0]) / (after[0] - before[0]);
  return hz ? before[1] * (after[1] / before[1]) ** u : before[1] + (after[1] - before[1]) * u;
}

// Where in its song (seconds) a play is at a mix bar.
export function songTime(play, song, bar) {
  const loop = play.loop || 0;
  let x = bar - play.at;
  let length = play.bars;
  if (loop) {
    const passStart = Math.floor(x / loop + 1e-9) * loop;
    length = Math.min(loop, play.bars - passStart);
    x -= passStart;
  }
  if (play.reverse) x = length - x;
  const songBar = play.from + x / (play.time || 1);
  return song.beat0 + (songBar - 1) * BEATS * 60 / song.bpm;
}

function channel(data, play, bar) {
  const m = play.moves || {};
  const parts = Object.fromEntries(PARTS.map((p) => [p, lane(m[p], bar, 0)]));
  return {
    id: play.id, song: play.song, time: songTime(play, data.songs[play.song], bar), parts,
    level: lane(m.level, bar, 0), low: lane(m.low, bar, 0), mid: lane(m.mid, bar, 0), high: lane(m.high, bar, 0),
    hp: lane(m.hp, bar, null, true), lp: lane(m.lp, bar, null, true),
    echo: lane(m.echo, bar, OFF), reverb: lane(m.reverb, bar, OFF),
    loop: play.loop || 0, key: play.key || 0, reverse: !!play.reverse,
  };
}

// The record under a written scratch: its place (seconds of the song), its speed and whether the fader is open.
export function record(s, t) {
  if (!s.moves) return { time: s.cue, open: true, speed: 0 };
  let at = s.moves.length ? s.moves[0].from : 0, speed = 0;
  for (const m of s.moves) {
    if (t < m.start) break;
    const u = Math.min(1, (t - m.start) / m.length);
    // a hand starts and ends at rest; the other shapes are drawn as a straight run
    const e = m.shape === 'hand' ? u * u * u * (u * (u * 6 - 15) + 10) : u;
    at = m.from + (m.to - m.from) * e;
    speed = u < 1 ? (m.to - m.from) / m.length : 0;
  }
  return { time: s.cue + at, speed, open: s.fader.some(([a, b]) => t >= a && t < b) };
}

export function stateAt(data, t) {
  const { bar, bpm } = barAt(data.beats, Math.max(0, t));
  const decks = Array.from({ length: data.decks }, () => null);
  for (const play of data.plays) {
    if (bar >= play.at - 1e-9 && bar < play.at + play.bars - 1e-9) decks[play.deck] = channel(data, play, bar);
  }
  let scratch = null;
  for (const s of data.scratches) {
    if (t < s.start || t >= s.end) continue;
    let deck = decks.findIndex((d) => d && d.song === s.song);
    if (deck < 0) deck = decks.findIndex((d) => !d);
    if (deck < 0) deck = 0;
    scratch = { deck, song: s.song, part: s.part, pattern: s.pattern, ...record(s, t) };
  }
  // the score has no crossfader: this is the balance of the channel levels, odd decks left, even decks right
  let left = 0, right = 0;
  decks.forEach((d, i) => {
    if (!d) return;
    const g = gain(d.level) * Math.max(...PARTS.map((p) => gain(d.parts[p])));
    if (i % 2) right += g; else left += g;
  });
  const balance = left + right > 0 ? (right - left) / (left + right) : 0;
  return { bar, beat: 1 + Math.floor(((bar - 1) * BEATS) % BEATS + 1e-6), bpm, decks, scratch, balance };
}
