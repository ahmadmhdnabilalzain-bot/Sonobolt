// What every deck and control is doing at one moment of the mix. Pure: no DOM.
// the controls of the three files a song is played from (DJAI-626)
export const PARTS = ['beat', 'voice', 'music'];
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

const GONE_STEP = 64;          // "gone" holds the song bars a play has passed, this many times a mix bar

// Song bars passed x mix bars into a play, and how many a mix bar there: by its "time", or along its own tempo where that
// rises or falls (the engine's own figures, in "gone"; past them it goes on at the last rate).
export function passed(play, x) {
  const { gone } = play;
  if (!gone) return { bars: x / (play.time || 1), rate: 1 / (play.time || 1) };
  const step = play.bars / (gone.length - 1);
  const i = Math.max(0, Math.min(gone.length - 2, Math.floor(x / step)));
  const rate = (gone[i + 1] - gone[i]) / step;
  return { bars: gone[i] + (x - i * step) * rate, rate };
}

// How many mix bars later than written the record is (a ride, a bend or a nudge, "late" [[mix bar, bars], ...]).
const lateness = (play, bar) => lane(play.late, bar, 0);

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
  const songBar = play.from + passed(play, x).bars;
  return song.beat0 + (songBar - 1) * BEATS * 60 / song.bpm;
}

const STOPPERS = { brake: 1, spinback: -4 };      // the record's speed as the hand takes it; both slow to 0 evenly

// The place of the record, and whether a spin-up, brake or spinback is running or has stopped it.
export function deckTime(play, song, written) {
  const bar = written - lateness(play, written);
  const up = play.spinup && play.spinup.beats / BEATS;
  if (up && bar < play.at + up) {          // from standstill: half as far behind at the start, on time when up to speed
    const u = Math.max(0, (bar - play.at) / up);
    return { time: passTime(play, song, play.at + up / 2 * (1 + u * u)), braking: 'spinup', stopped: false };
  }
  const kind = Object.keys(STOPPERS).find((k) => play[k]);
  if (!kind || bar < play[kind].at) return { time: passTime(play, song, bar), braking: false, stopped: false };
  const { at, beats, speed = -STOPPERS.spinback } = play[kind];
  const length = beats / BEATS;
  const u = Math.min(1, (bar - at) / length);
  const place = at + (kind === 'spinback' ? -speed : STOPPERS.brake) * length * (u - u * u / 2);
  return { time: passTime(play, song, place), braking: u < 1 ? kind : false, stopped: u >= 1 };
}

export const songTime = (play, song, bar) => deckTime(play, song, bar).time;

function gateShut(gate, bar) {
  if (!gate || bar < gate.at || bar >= gate.at + gate.beats / BEATS - 1e-9) return false;
  const every = gate.every / BEATS;
  return (bar - gate.at) / every % 1 >= gate.open - 1e-9;
}

const running = (item, bar) => !!item && bar >= item.at - 1e-9 && bar < item.at + item.beats / BEATS - 1e-9;

// The loop, roll and gate of a play as stretches of its song (seconds), for marks on the waveform.
export function marks(play, song) {
  const barS = BEATS * 60 / song.bpm / (play.time || 1);
  const at = (bar) => passTime({ ...play, roll: null, reverse: false, loop: 0 }, song, bar);
  const out = [];
  if (play.loop) { const from = at(play.at); out.push({ kind: 'loop', from, to: from + play.loop * barS }); }
  if (play.roll) {
    const from = passTime({ ...play, roll: null }, song, play.roll.at);
    out.push({ kind: 'roll', from, to: from + play.roll.slice / BEATS * barS });
  }
  if (play.gate) {
    const every = play.gate.every / BEATS;
    for (let k = 0; k < Math.floor(play.gate.beats / play.gate.every + 1e-6); k++) {
      const shut = passTime(play, song, play.gate.at + (k + play.gate.open) * every);
      out.push({ kind: 'gate', from: shut, to: shut + (1 - play.gate.open) * every * barS });
    }
  }
  return out;
}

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
  if (parts.beat <= OFF) parts.music = OFF;              // the engine's rule: there is no music without its beat
  const deck = deckTime(play, data.songs[play.song], bar);
  const silent = deck.stopped || gateShut(play.gate, bar);
  return {
    id: play.id, song: play.song, ...deck, silent, parts, partFx, marks: marks(play, data.songs[play.song]),
    level: lane(m.level, bar, 0), low: lane(m.low, bar, 0), mid: lane(m.mid, bar, 0), high: lane(m.high, bar, 0),
    hp: lane(m.hp, bar, null, true), lp: lane(m.lp, bar, null, true),
    echo: lane(m.echo, bar, OFF), reverb: lane(m.reverb, bar, OFF),
    loop: play.loop || 0, key: play.key || 0, reverse: !!play.reverse,
    roll: running(play.roll, bar), gate: running(play.gate, bar),
    colour: (play.colour || []).filter((c) => running(c, bar)).map((c) => (c.part ? `${c.kind} on ${c.part}` : c.kind)),
    compressor: !!play.compressor, trim: play.trim_db || 0, fx: effects(play, bar),
  };
}

// The effects of a deck as the score writes them: those running now, then the next ones to come. An amount or a length
// the score does not write is null, never a default made up here.
export function effects(play, bar) {
  const items = [...(play.colour || []), ...(play.fx || [])];
  const made = (item, on) => {
    const amount = Array.isArray(item.amount) ? lane(item.amount, bar, null) : item.amount;
    const name = String(item.kind).split('.').pop().replaceAll('_', ' ');
    return { name: item.part ? `${name} · ${item.part}` : name, amount: amount ?? null, beats: item.beats ?? null, on, at: item.at };
  };
  const out = items.filter((c) => running(c, bar)).map((c) => made(c, true));
  for (const [send, name] of [['echo', 'echo'], ['reverb', 'reverb']]) {
    const v = lane(play.moves?.[send], bar, OFF);
    if (v > OFF) out.push({ name, amount: Math.min(1, (v - OFF) / -OFF), beats: send === 'echo' ? play.echo_beats ?? null : null, on: true, at: bar });
  }
  return [...out, ...items.filter((c) => c.at > bar + 1e-9).sort((a, b) => a.at - b.at).map((c) => made(c, false))];
}

// What a deck with nothing playing has on it next: the play that starts on it soonest.
export function loaded(data, deck, bar) {
  const next = data.plays.filter((p) => p.deck === deck && p.at > bar + 1e-9).sort((a, b) => a.at - b.at)[0];
  return next ? { id: next.id, song: next.song, beats: Math.ceil((next.at - bar) * BEATS - 1e-6), time: songTime(next, data.songs[next.song], next.at), key: next.key || 0 } : null;
}

// The written crossfader at a mix bar (0 = only its first deck side, 1 = only the other), or null when none runs.
export function crossfader(data, bar) {
  for (const line of data.crossfader || []) {
    const a = data.plays.find((p) => p.id === line.a), b = data.plays.find((p) => p.id === line.b);
    const on = (p) => p && bar >= p.at - 1e-9 && bar < p.at + p.bars - 1e-9;
    if (!on(a) && !on(b)) continue;
    const points = line.curve === 'blend' ? line.points : line.points.map(([x, v]) => [x, v, 'hold']);
    const side = lane(points, bar, 0);
    return { side: a && a.deck % 2 ? 1 - side : side, decks: [a?.deck, b?.deck] };
  }
  return null;
}

// The record under a scratch, from the turntable's own curve: its place (seconds of the song), speed and the fader.
export function record(s, t, hz = 200) {
  const last = s.record.length - 1;
  const i = Math.max(0, Math.min(last, Math.floor((t - s.start) * hz)));
  const at = s.record[i] / 1000;
  const speed = (s.record[Math.min(last, i + 1)] - s.record[i]) / 1000 * hz;
  // drift: the record against where it would be had it played on from the cue
  return { time: s.cue + at, speed, drift: at - (i / hz), open: !!s.fader[i], stroke: speed > 0.05 ? 'forward' : speed < -0.05 ? 'back' : 'held' };
}

// What a deck shows besides its controls: how far its tempo and key are from the song's own, how far its beat is from
// the mix's, and what the score does to it next.
function facts(data, play, bar, bpm, deck) {
  const { time } = deck;
  const effect = deck.braking || (deck.stopped && 'stopped') || (deck.roll && 'roll') || (deck.gate && 'gate') || null;
  const song = data.songs[play.song];
  // how fast the record runs now: its tempo, times what a bend or a ride takes from it or adds to it
  const own = passed(play, bar - lateness(play, bar) - play.at).rate;
  const push = 1 - (lateness(play, bar + 1e-3) - lateness(play, bar - 1e-3)) / 2e-3;
  const each = play.time || 1;
  const tempo = (bpm * own * push / song.bpm - 1) * 100;
  let phase = null;
  if (each === 1 && !play.reverse && !effect) {
    const off = (time - song.beat0) * song.bpm / 60 - (bar - 1) * BEATS - (play.from - play.at) * BEATS;
    phase = (off - Math.round(off)) * 60 / bpm * 1000;
  }
  const changes = [];
  for (const [control, points] of Object.entries(play.moves || {})) {
    for (let k = 0; k < points.length; k++) {
      const next = points[k + 1];
      if (points[k][0] > bar + 1e-6 && ((points[k - 1] && points[k - 1][1] !== points[k][1]) || (next && next[1] !== points[k][1]))) {
        changes.push([points[k][0], control]);
      }
    }
  }
  for (const what of ['roll', 'gate', 'brake', 'spinback']) if (play[what] && play[what].at > bar) changes.push([play[what].at, what]);
  for (const c of play.colour || []) if (c.at > bar) changes.push([c.at, c.kind]);
  changes.push([play.at + play.bars, 'end']);
  changes.sort((x, y) => x[0] - y[0]);
  // "own": the tempo of a deck with sync off, there; "bent": the hand is on the platter now
  return { tempo, phase, effect, own: play.bpm ? bpm * own : null, bent: Math.abs(push - 1) > 1e-4, next: { beats: Math.ceil((changes[0][0] - bar) * BEATS - 1e-6), what: changes[0][1] } };
}

export function stateAt(data, t) {
  const { bar, bpm } = barAt(data.beats, Math.max(0, t));
  const decks = Array.from({ length: data.decks }, () => null);
  for (const play of data.plays) {
    if (bar >= play.at - 1e-9 && bar < play.at + play.bars - 1e-9) {
      const deck = channel(data, play, bar);
      decks[play.deck] = { ...deck, ...facts(data, play, bar, bpm, deck) };
    }
  }
  let scratch = null;
  for (const s of data.scratches) {
    if (t < s.start || t >= s.end) continue;
    let deck = decks.findIndex((d) => d && d.song === s.song);
    if (deck < 0) deck = decks.findIndex((d) => !d);
    if (deck < 0) deck = 0;
    scratch = { deck, song: s.song, part: s.part, name: s.name, data: s, ...record(s, t, data.curveHz) };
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
    const send = control === 'echo' || control === 'reverb';
    return [control, lane(points, bar, hz ? null : send ? OFF : 0, hz)];
  }).filter(([control, v]) => (control === 'hp' ? v > 21 : control === 'lp' ? v < 19999
    : control === 'echo' || control === 'reverb' ? v > OFF : Math.abs(v) >= 0.5));
  const masterColour = (data.master?.colour || []).filter((c) => running(c, bar)).map((c) => c.kind);
  const shots = data.shots.filter((h) => t >= h.start && t < h.end);
  const risers = (data.effects || []).filter((e) => bar >= e.at - e.beats / BEATS && bar < e.at + e.beats / BEATS).map((e) => e.kind);
  return { master, masterColour, shots, risers, written: crossfader(data, bar), bar, beat: 1 + Math.floor(((bar - 1) * BEATS) % BEATS + 1e-6), bpm, decks, scratch, balance };
}
