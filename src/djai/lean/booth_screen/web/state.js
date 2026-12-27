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

// The engine's rule: from point to point by the shape the earlier one names, held outside them, the later value on a jump.
const SHAPES = { linear: (u) => u, scurve: (u) => u * u * (3 - 2 * u), slow: (u) => u * u, fast: (u) => u * (2 - u), hold: () => 0 };

export function lane(points, bar, fallback, hz = false) {
  if (!points || !points.length) return fallback;
  let before = null, after = null;
  for (const p of points) {
    if (p[0] <= bar + 1e-9) before = p;
    else { after = p; break; }
  }
  if (!before) return points[0][1];
  if (!after) return before[1];
  const u = SHAPES[before[2] || 'linear']((bar - before[0]) / (after[0] - before[0]));
  return hz ? before[1] * (after[1] / before[1]) ** u : before[1] + (after[1] - before[1]) * u;
}

// Where in its song (seconds) the passes of a play are at a mix bar: loops, reverse and roll.
function passTime(play, song, bar) {
  const { roll } = play;
  if (roll) {
    const a = roll.at, piece = roll.slice / BEATS;
    if (bar >= a - 1e-9 && bar < a + roll.beats / BEATS - 1e-9) {
      const into = (bar - a) - Math.floor((bar - a) / piece + 1e-9) * piece;
      return passTime({ ...play, roll: null }, song, a) + into / (play.time || 1) * BEATS * 60 / song.bpm;
    }
  }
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

const STOPPERS = { brake: 1, spinback: -4 };      // the record's speed as the hand takes it; both slow to 0 evenly

// The place of the record, and whether a brake or spinback is running or has stopped it.
export function deckTime(play, song, bar) {
  const kind = Object.keys(STOPPERS).find((k) => play[k]);
  if (!kind || bar < play[kind].at) return { time: passTime(play, song, bar), braking: false, stopped: false };
  const { at, beats } = play[kind];
  const length = beats / BEATS;
  const u = Math.min(1, (bar - at) / length);
  const place = at + STOPPERS[kind] * length * (u - u * u / 2);
  return { time: passTime(play, song, place), braking: u < 1 ? kind : false, stopped: u >= 1 };
}

export const songTime = (play, song, bar) => deckTime(play, song, bar).time;

function gateShut(gate, bar) {
  if (!gate || bar < gate.at || bar >= gate.at + gate.beats / BEATS - 1e-9) return false;
  const every = gate.every / BEATS;
  return (bar - gate.at) / every % 1 >= gate.open - 1e-9;
}

const running = (item, bar) => !!item && bar >= item.at - 1e-9 && bar < item.at + item.beats / BEATS - 1e-9;

function channel(data, play, bar) {
  const m = play.moves || {};
  const parts = Object.fromEntries(PARTS.map((p) => [p, lane(m[p], bar, 0)]));
  const partFx = {};
  for (const [control, points] of Object.entries(m)) {
    const [part, name] = control.split('.');
    if (!name) continue;
    const hz = name === 'hp' || name === 'lp';
    const v = lane(points, bar, hz ? null : OFF, hz);
    if (hz ? (name === 'hp' ? v > 21 : v < 19999) : v > OFF) (partFx[part] ||= []).push(name);
  }
  const deck = deckTime(play, data.songs[play.song], bar);
  const silent = deck.stopped || gateShut(play.gate, bar);
  return {
    id: play.id, song: play.song, ...deck, silent, parts, partFx,
    level: lane(m.level, bar, 0), low: lane(m.low, bar, 0), mid: lane(m.mid, bar, 0), high: lane(m.high, bar, 0),
    hp: lane(m.hp, bar, null, true), lp: lane(m.lp, bar, null, true),
    echo: lane(m.echo, bar, OFF), reverb: lane(m.reverb, bar, OFF),
    loop: play.loop || 0, key: play.key || 0, reverse: !!play.reverse,
    roll: running(play.roll, bar), gate: running(play.gate, bar),
    colour: (play.colour || []).filter((c) => running(c, bar)).map((c) => c.kind),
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
    if (!d || d.silent) return;
    const g = gain(d.level) * Math.max(...PARTS.map((p) => gain(d.parts[p])));
    if (i % 2) right += g; else left += g;
  });
  const balance = left + right > 0 ? (right - left) / (left + right) : 0;
  const master = Object.entries(data.master?.moves || {}).map(([control, points]) => {
    const hz = control === 'hp' || control === 'lp';
    return [control, lane(points, bar, hz ? null : 0, hz)];
  }).filter(([control, v]) => (control === 'hp' ? v > 21 : control === 'lp' ? v < 19999 : Math.abs(v) >= 0.5));
  const shots = data.shots.filter((h) => t >= h.start && t < h.end);
  return { master, shots, bar, beat: 1 + Math.floor(((bar - 1) * BEATS) % BEATS + 1e-6), bpm, decks, scratch, balance };
}
