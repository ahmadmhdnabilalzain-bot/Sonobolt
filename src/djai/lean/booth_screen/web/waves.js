// The canvases: the playing decks' waveforms on one time line (the mix's), and the whole-song strips.
import { PARTS, barAt, deckTime, gain, lane } from './state.js';

export const PAPER = '#F4F4F2', MUTE = '#9A9A98', INK = '#0B0B0C', COPPER = '#E0915A';
export const DECK = ['#E0915A', '#6E9BF0', '#E6C36B', '#8FD3C1', '#D58FD3', '#9CCB6E'];
export const PART = { beat: '#F4F4F2', voice: '#6E9BF0', music: '#8FD3C1' };
const CHECKED = { off: '#E0605A', disputed: '#E6C36B', notJudged: '#77777A', ok: '#8FD3C1', unchecked: '#B8B8B6' };
export const SECTION = { intro: '#6E9BF0', verse: '#8FD3C1', prechorus: '#E6C36B', chorus: '#E0915A', bridge: '#D58FD3', instrumental: '#9A9A98', outro: '#7F8FB8', other: '#77777A' };
export const LETTERS = 'ABCDEFGHIJKLMNOP';
const SANS = '"Host Grotesk",system-ui,sans-serif';
export const WINDOW_S = 14;          // seconds of the mix across the lanes

// A canvas at the screen's own resolution; returns its context and its size in CSS pixels.
export function fit(canvas) {
  const ratio = window.devicePixelRatio || 1, w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== Math.round(w * ratio) || canvas.height !== Math.round(h * ratio)) {
    canvas.width = Math.round(w * ratio); canvas.height = Math.round(h * ratio);
  }
  const g = canvas.getContext('2d');
  g.setTransform(ratio, 0, 0, ratio, 0, 0);
  g.clearRect(0, 0, w, h);
  return [g, w, h];
}

const label = (g, s, x, y, colour = PAPER, size = 11, weight = 400) => {
  g.fillStyle = colour; g.font = `${weight} ${size}px ${SANS}`; g.fillText(s, x, y);
};

// The mix time of a mix bar (the inverse of barAt).
function timeOf(beats, bar) {
  const b = (bar - 1) * 4, i = Math.max(0, Math.min(beats.length - 2, Math.floor(b)));
  return beats[i] + (b - i) * (beats[i + 1] - beats[i]);
}

// What the grid check says of a bar of the song (counted from 1).
export function barState(check, bar) {
  if (!check || bar < 1 || bar > check.bars) return 'unchecked';
  return ['off', 'disputed', 'notJudged'].find((k) => check[k].includes(bar)) ?? 'ok';
}

// A line for every beat of the song where the record passes it, taller on the downbeat, with the song's bar number in the
// colour of what the check says of that bar.
function gridMark(g, check, song, from, to, x, y, h) {
  const beatOf = (t) => Math.floor((t - song.beat0) * song.bpm / 60 + 1e-6);
  const a = beatOf(Math.min(from, to)), b = beatOf(Math.max(from, to));
  if (a === b || b < 0) return;
  const down = b % 4 === 0, colour = CHECKED[barState(check, Math.floor(b / 4) + 1)];
  const tall = down ? h * 0.3 : 6;
  g.fillStyle = down ? colour : '#8a8a90';
  g.fillRect(x, y, down ? 2 : 1, tall);
  g.fillRect(x, y + h - tall, down ? 2 : 1, tall);
  if (down) label(g, `${b / 4 + 1}`, x + 4, y + 9, colour, 10, 600);
}

function lanePlay(data, play, t, g, x0, y, w, h) {
  const song = data.songs[play.song], info = song.info || {};
  const perPx = WINDOW_S / w, mid = y + h / 2, from = t - WINDOW_S / 2;
  const start = timeOf(data.beats, play.at), stop = timeOf(data.beats, play.at + play.bars);
  const moves = play.moves || {};
  let last = null;
  // every column asks the engine's own rule where the record is at that moment of the mix: loops, rolls, reverse and
  // brakes are drawn as they sound, and the beats of all lanes fall on the same pixels
  for (let px = 0; px < w; px += 2) {
    const tm = from + px * perPx;
    if (tm < start || tm >= stop) continue;
    const { bar } = barAt(data.beats, tm);
    const at = deckTime(play, song, bar);
    if (at.stopped) continue;
    const n = Math.floor(at.time * data.peaksPerSecond), level = gain(lane(moves.level, bar, 0));
    // back to front, so the beat stays visible under the rest
    for (const part of ['music', 'voice', 'beat']) {
      const loud = gain(lane(moves[part], bar, 0)) * level;
      const peak = song.peaks[part][n] || 0;
      const a = Math.min(1, (peak / 255) * loud) * (h / 2 - 2);
      if (a < 0.4) continue;
      g.fillStyle = PART[part];
      g.globalAlpha = tm < t ? 0.45 : 0.85;
      g.fillRect(x0 + px, mid - a, 1.6, 2 * a);
    }
    g.globalAlpha = 1;
    // where the record passes a section its letter and name, as on the pads; a cue point is a tick
    if (last != null && Math.abs(at.time - last) < 1) {
      gridMark(g, info.barCheck, song, last, at.time, x0 + px, y, h);
      (info.sections || []).forEach((c, k) => {
        const edge = song.beat0 + c.start_bar * 240 / song.bpm;
        if (edge > last && edge <= at.time) {
          g.fillStyle = SECTION[c.label] ?? MUTE; g.fillRect(x0 + px, y, 2, h);
          label(g, `${LETTERS[k] ?? '•'} ${c.label} ${c.number ?? ''}`, x0 + px + 5, y + h - 4, SECTION[c.label] ?? MUTE);
        }
      });
      for (const c of info.cues || []) {
        if (c.at > last && c.at <= at.time) { g.fillStyle = PAPER; g.fillRect(x0 + px - 1, y + h - 8, 3, 8); }
      }
    }
    last = at.time;
  }
  for (const [kind, item, colour] of [['loop', play.loop && { at: play.at, beats: play.bars * 4 }, 'rgba(110,155,240,0.16)'],
    ['roll', play.roll, 'rgba(224,145,90,0.24)'], ['gate', play.gate, 'rgba(0,0,0,0.4)'], ['brake', play.brake, 'rgba(224,96,90,0.24)'],
    ['spinback', play.spinback, 'rgba(224,96,90,0.24)']]) {
    if (!item) continue;
    const a = x0 + (timeOf(data.beats, item.at) - from) / perPx, b = x0 + (timeOf(data.beats, item.at + item.beats / 4) - from) / perPx;
    if (b < x0 || a > x0 + w) continue;
    g.fillStyle = colour; g.fillRect(a, y, b - a, h);
    label(g, kind === 'loop' ? `loop ${play.loop} bar${play.loop === 1 ? '' : 's'}` : kind, Math.max(a, x0 + 70) + 4, y + 12);
  }
}

const LABEL_H = 16;          // the strip of a scratch's lane that holds its words: nothing is drawn under them

// What a scratch's lane says about it, the most first: the first that fits the lane's width is drawn.
export function scratchWords(scratch) {
  const hand = `${scratch.stroke} · fader ${scratch.open ? 'open' : 'shut'}`;
  return [`SCRATCH · ${scratch.name} · ${scratch.part} · ${hand}`, `${scratch.name} · ${hand}`, `${scratch.name} · ${scratch.stroke}`,
    scratch.stroke];
}

// The close view of a scratch in its deck's lane: the sound under the needle, the record's path and the fader.
function scratchLane(data, s, t, g, x, top, w, full) {
  const y = top + LABEL_H, h = full - LABEL_H;
  const d = s.scratch.data, to = d.zoom.from + d.zoom.peaks.length / data.zoomHz;
  g.fillStyle = INK; g.fillRect(x, top, w, full);
  const half = w * 0.42, mid = y + h / 2;
  g.fillStyle = PART[s.scratch.part] ?? PAPER;
  for (let i = 0; i < half; i += 2) {
    const a = (d.zoom.peaks[Math.floor((i / half) * d.zoom.peaks.length)] / 255) * (h / 2 - 3);
    g.fillRect(x + i, mid - a, 1.4, 2 * a);
  }
  const needle = x + ((s.scratch.time - d.cue - d.zoom.from) / (to - d.zoom.from)) * half;
  g.fillStyle = s.scratch.open ? '#E0605A' : MUTE; g.fillRect(needle - 1.5, y, 3, h);
  const left = x + half + 12, wide = w - half - 16, n = d.record.length;
  const low = Math.min(...d.record), high = Math.max(...d.record, low + 1);
  for (let i = 0; i < wide; i++) {
    const k = Math.floor((i / wide) * n);
    g.fillStyle = d.fader[k] ? PAPER : '#55555a';
    g.fillRect(left + i, y + 4 + (h - 14) * (1 - (d.record[k] - low) / (high - low)), 1.5, 2);
    if (d.fader[k]) { g.fillStyle = COPPER; g.fillRect(left + i, y + h - 5, 1, 4); }
  }
  g.fillStyle = PAPER; g.fillRect(left + (Math.floor((t - d.start) * data.curveHz) / n) * wide, y, 1, h);
  const words = scratchWords(s.scratch);
  g.font = `600 11px ${SANS}`;                                  // as it is drawn, so that it is measured as it is drawn
  const said = words.find((text) => g.measureText(text).width <= w - 12) ?? words[words.length - 1];
  label(g, said, x + 6, top + 12, PAPER, 11, 600);
}

// One lane for every deck that sounds now (and no other), one playhead through all of them.
export function lanes(canvas, data, s, t) {
  const [g, w, h] = fit(canvas);
  const on = s.decks.map((d, i) => (d || s.scratch?.deck === i ? i : null)).filter((i) => i != null);
  if (!on.length) { label(g, 'No deck is playing here.', 12, h / 2, MUTE, 13); return; }
  const each = h / on.length, perPx = WINDOW_S / w, from = t - WINDOW_S / 2;
  const first = Math.max(0, Math.floor((barAt(data.beats, Math.max(0, from)).bar - 1) * 4));
  for (let k = first; k < data.beats.length; k++) {
    const px = (data.beats[k] - from) / perPx;
    if (px > w) break;
    g.fillStyle = k % 4 ? '#202024' : '#3a3a40';          // the mix's own beats, faint, through all lanes
    g.fillRect(px, 0, 1, h);
  }
  on.forEach((i, row) => {
    const y = row * each;
    g.save(); g.beginPath(); g.rect(0, y, w, each); g.clip();
    if (s.scratch?.deck === i) scratchLane(data, s, t, g, 0, y + 1, w, each - 2);
    else for (const play of data.plays) if (play.deck === i) lanePlay(data, play, t, g, 0, y + 2, w, each - 4);
    g.fillStyle = DECK[i]; g.fillRect(0, y + 2, 4, each - 4);
    g.fillStyle = INK; g.fillRect(8, y + each / 2 - 10, 20, 20);
    label(g, `${i + 1}`, 14, y + each / 2 + 5, DECK[i], 14, 600);
    // the playhead, lane by lane: the close view of a scratch has its own
    if (s.scratch?.deck !== i) { g.fillStyle = PAPER; g.fillRect(w / 2 - 1, y, 2, each); }
    g.restore();
    if (row) { g.fillStyle = INK; g.fillRect(0, y - 1, w, 2); }
  });
}

const strips = new Map();

// The whole song: its sections as a coloured band over its waveform, cue points lettered. Drawn once per song and size.
function strip(data, no, w, h) {
  const key = `${no}|${w}|${h}`;
  if (strips.has(key)) return strips.get(key);
  const song = data.songs[no], info = song.info || {};
  const canvas = document.createElement('canvas'), ratio = window.devicePixelRatio || 1;
  canvas.width = Math.round(w * ratio); canvas.height = Math.round(h * ratio);
  const g = canvas.getContext('2d'); g.setTransform(ratio, 0, 0, ratio, 0, 0);
  const length = info.seconds || song.peaks.beat.length / data.peaksPerSecond;
  const top = 12, body = h - top - 3, mid = top + body / 2;
  for (let px = 0; px < w; px += 1) {
    const a = Math.floor((px / w) * length * data.peaksPerSecond), b = Math.floor(((px + 1) / w) * length * data.peaksPerSecond);
    let peak = 0;
    for (let n = a; n < b; n += 4) for (const p of PARTS) peak = Math.max(peak, song.peaks[p][n] || 0);
    const t = (px / w) * length;
    const bar = (t - song.beat0) * song.bpm / 240;
    const section = (info.sections || []).find((c) => bar >= c.start_bar && bar < c.end_bar);
    const colour = section ? SECTION[section.label] ?? MUTE : '#5c5c62';
    g.fillStyle = colour;
    const amp = (peak / 255) * (body / 2);
    g.fillRect(px, mid - amp, 1, 2 * amp);
    g.fillRect(px, h - 3, 1, 3);
  }
  {
    // the sections' letters, the same as on the pads; one that would sit on the last is left to its colour
    let free = 0;
    (info.sections || []).forEach((c, k) => {
      const x = Math.min(w - 11, ((song.beat0 + c.start_bar * 240 / song.bpm) / length) * w);
      if (x < free) return;
      g.fillStyle = PAPER; g.fillRect(x, 0, 11, 11); g.fillRect(x, 0, 1, h);
      label(g, LETTERS[k] ?? '•', x + 2, 9, INK, 9, 600);
      free = x + 14;
    });
    g.fillStyle = PAPER;
    for (const c of info.cues || []) g.fillRect((c.at / length) * w, h - 7, 1, 4);
  }
  strips.set(key, canvas);
  return canvas;
}

// The small overview of a row of the list: any song of the folder, in the mix or not.
export function rowStrip(row, w, h) {
  const canvas = document.createElement('canvas'), ratio = window.devicePixelRatio || 1;
  canvas.width = Math.round(w * ratio); canvas.height = Math.round(h * ratio);
  const g = canvas.getContext('2d'); g.setTransform(ratio, 0, 0, ratio, 0, 0);
  const n = row.wave?.length;
  for (let px = 0; n && px < w; px++) {
    const bar = ((px / w) * row.seconds - row.beat0) * row.bpm / 240;
    const section = row.sections.find((c) => bar >= c.start_bar && bar < c.end_bar);
    g.fillStyle = section ? SECTION[section.label] ?? MUTE : '#5c5c62';
    const amp = (row.wave[Math.floor((px / w) * n)] / 255) * (h / 2);
    g.fillRect(px, h / 2 - amp, 1, Math.max(1, 2 * amp));
  }
  return canvas;
}

// A deck's overview: the strip, what is behind dimmed, and the place of the record.
export function overview(canvas, data, no, time) {
  const [g, w, h] = fit(canvas);
  if (!w) return;
  const song = data.songs[no], length = song.info?.seconds || song.peaks.beat.length / data.peaksPerSecond;
  g.drawImage(strip(data, no, w, h), 0, 0, w, h);
  const x = Math.max(0, Math.min(w, (time / length) * w));
  g.fillStyle = 'rgba(11,11,12,0.55)'; g.fillRect(0, 12, x, h - 15);
  g.fillStyle = PAPER; g.fillRect(x - 1, 0, 2, h);
}
