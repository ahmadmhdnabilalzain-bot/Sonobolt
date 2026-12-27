// Draws the state of the mix (state.js) on one canvas, following the audio element's clock.
import { PARTS, OFF, gain, stateAt } from './state.js';
import { shifted, songList } from './list.js';

const INK = '#0B0B0C', PAPER = '#F4F4F2', MUTE = '#9A9A98', LINE = '#232325', RAISE = '#141416';
const DECK = ['#E0915A', '#6E9BF0', '#E6C36B', '#8FD3C1', '#D58FD3', '#9CCB6E'];
const PART = { drums: '#F4F4F2', bass: '#E0915A', voice: '#6E9BF0', melody: '#8FD3C1' };
const SANS = '"Host Grotesk",system-ui,sans-serif', MONO = '"Martian Mono",ui-monospace,monospace';
const WINDOW_S = 12, RPS = (100 / 3) / 60;   // seconds of waveform across the screen; a 33 1/3 record

const canvas = document.getElementById('screen');
const audio = document.getElementById('mix');
const seek = document.getElementById('seek');
const button = document.getElementById('play');
const clock = document.getElementById('clock');
const g = canvas.getContext('2d');
const data = await (await fetch('data.json')).json();
const end = data.beats[Math.ceil(data.bars * 4)] ?? data.beats.at(-1);
seek.max = end;
const used = new Set(data.plays.map((p) => p.deck));
// the whole file in memory, so that seeking works from any plain file server (no byte ranges needed)
audio.src = URL.createObjectURL(await (await fetch('mix.wav')).blob());

const library = songList(data, document.getElementById('songs'), document.getElementById('words'));
const rowOf = (no) => data.library.find((r) => r.no === no);
const SECTION = { intro: '#6E9BF0', verse: '#8FD3C1', prechorus: '#E6C36B', chorus: '#E0915A', bridge: '#D58FD3', instrumental: '#9A9A98', outro: '#6E9BF0', other: '#9A9A98' };

// Text cut with an ellipsis to fit a width.
function fitted(words, width, size) {
  g.font = `400 ${size}px ${SANS}`;
  let out = words;
  while (out.length > 1 && g.measureText(out).width > width) out = `${out.slice(0, -2).trimEnd()}…`;
  return out;
}

// A strip of the whole song: its sections, the place of the record and the scratch cues.
function overview(song, at, x, y, w) {
  const row = rowOf(song), length = row.seconds, bar = 240 / row.bpm;
  g.fillStyle = INK; g.fillRect(x, y, w, 8);
  for (const s of row.sections) {
    g.fillStyle = SECTION[s.label] ?? MUTE;
    g.fillRect(x + ((row.beat0 + s.start_bar * bar) / length) * w, y, Math.max(1, ((s.end_bar - s.start_bar) * bar / length) * w - 1), 8);
  }
  g.fillStyle = PAPER;
  for (const s of data.scratches) if (s.song === song) g.fillRect(x + (s.cue / length) * w, y - 2, 1, 12);
  g.fillRect(x + (at / length) * w - 1, y - 3, 3, 14);
}

// The scratch close up: the sound under the needle with the hand's place on it, then the record's path and the fader.
function scratchView(s, x, y, w, h) {
  const d = s.scratch.data, t = audio.currentTime;
  const to = d.zoom.from + d.zoom.peaks.length / data.zoomHz;
  const px = (seconds) => x + ((seconds - d.zoom.from) / (to - d.zoom.from)) * w;
  const soundH = h * 0.5, mid = y + soundH / 2;
  g.fillStyle = PART[s.scratch.part] ?? PAPER;
  for (let i = 0; i < w; i += 2) {
    const n = Math.floor((i / w) * d.zoom.peaks.length);
    const a = (d.zoom.peaks[n] / 255) * (soundH / 2 - 2);
    g.fillRect(x + i, mid - a, 1.4, 2 * a);
  }
  g.fillStyle = PAPER; g.fillRect(px(0), y, 1, soundH);
  g.fillStyle = s.scratch.open ? '#E0605A' : MUTE; g.fillRect(px(s.scratch.time - d.cue) - 1.5, y, 3, soundH);
  const top = y + soundH + 4, curveH = h - soundH - 14, n = d.record.length;
  const low = Math.min(...d.record), high = Math.max(...d.record, low + 1);
  const at = Math.floor((t - d.start) * data.curveHz);
  for (let i = 0; i < w; i++) {
    const k = Math.floor((i / w) * n);
    g.fillStyle = d.fader[k] ? PAPER : '#47474b';
    g.fillRect(x + i, top + curveH * (1 - (d.record[k] - low) / (high - low)), 1.5, 2);
    if (d.fader[k]) { g.fillStyle = '#E0915A'; g.fillRect(x + i, y + h - 6, 1, 5); }
  }
  g.fillStyle = PAPER; g.fillRect(x + (at / n) * w, top, 1, curveH + 10);
}

const text = (s, x, y, { size = 13, colour = MUTE, font = SANS, align = 'left', weight = 400 } = {}) => {
  g.fillStyle = colour; g.font = `${weight} ${size}px ${font}`; g.textAlign = align; g.fillText(s, x, y);
};
const box = (x, y, w, h, fill, r = 8) => { g.fillStyle = fill; g.beginPath(); g.roundRect(x, y, w, h, r); g.fill(); };
const db = (v) => (v <= OFF ? 'off' : `${v > 0 ? '+' : ''}${v.toFixed(0)}`);

function waveform(i, d, s, x, y, w, h) {
  box(x, y, w, h, RAISE);
  text(`DECK ${i + 1}`, x + 10, y + 18, { colour: DECK[i], weight: 600 });
  const scratching = s.scratch && s.scratch.deck === i;
  if (!d && !scratching) return;
  const song = data.songs[scratching ? s.scratch.song : d.song];
  const centre = scratching ? s.scratch.time : d.time;
  const perPx = WINDOW_S / w;
  const mid = y + h / 2;
  if (scratching) {
    scratchView(s, x + 80, y + 4, w - 96, h - 8);
    text(`SCRATCH · ${s.scratch.name}`, x + 10, y + 36, { colour: PAPER, size: 12 });
    text(`${s.scratch.part} · ${s.scratch.stroke}`, x + 10, y + 52, { size: 12 });
    text(`drift ${s.scratch.drift >= 0 ? '+' : ''}${(s.scratch.drift * 1000).toFixed(0)} ms`, x + 10, y + 84, { size: 12 });
    text(`fader ${s.scratch.open ? 'OPEN' : 'shut'}`, x + 10, y + 68, { colour: s.scratch.open ? '#E0915A' : MUTE, size: 12 });
    return;
  }
  g.save(); g.beginPath(); g.rect(x, y, w, h); g.clip();
  const beat = 60 / song.bpm;
  for (let k = Math.ceil((centre - WINDOW_S / 2 - song.beat0) / beat); ; k++) {
    const px = x + w / 2 + (song.beat0 + k * beat - centre) / perPx;
    if (px > x + w) break;
    g.fillStyle = k % 4 ? LINE : '#47474b';
    g.fillRect(px, y, 1, h);
  }
  for (const m of scratching ? [] : d.marks) {
    const a = x + w / 2 + (m.from - centre) / perPx, b = x + w / 2 + (m.to - centre) / perPx;
    g.fillStyle = m.kind === 'gate' ? 'rgba(0,0,0,0.55)' : m.kind === 'roll' ? 'rgba(224,145,90,0.25)' : 'rgba(110,155,240,0.22)';
    g.fillRect(a, y, b - a, h);
    if (m.kind !== 'gate') { g.fillStyle = PAPER; g.fillRect(a, y, 1, h); g.fillRect(b, y, 1, h); text(m.kind, a + 4, y + h - 28, { colour: PAPER, size: 11 }); }
  }
  // drawn back to front, so bass and drums stay visible under the rest
  for (const part of ['melody', 'voice', 'bass', 'drums']) {
    const loud = scratching ? (s.scratch.part === 'mix' || part === s.scratch.part ? 1 : 0)
      : d.silent ? 0 : gain(d.parts[part]) * gain(d.level);
    const peaks = song.peaks[part];
    g.fillStyle = PART[part];
    g.globalAlpha = 0.75;
    for (let px = 0; px < w; px += 2) {
      const n = Math.floor((centre + (px - w / 2) * perPx) * data.peaksPerSecond);
      if (n < 0 || n >= peaks.length || !loud) continue;
      const a = Math.min(1, (peaks[n] / 255) * loud) * (h / 2 - 3);
      g.fillRect(x + px, mid - a, 1.4, 2 * a);
    }
    g.globalAlpha = 1;
  }
  const row = rowOf(d.song);
  for (const sec of row.sections) {
    const px = x + w / 2 + (song.beat0 + sec.start_bar * 4 * beat - centre) / perPx;
    if (px < x - 1 || px > x + w) continue;
    g.fillStyle = SECTION[sec.label] ?? MUTE; g.fillRect(px - 1, y, 2, h);
    text(`${sec.label} ${sec.number ?? ''}`, px + 5, y + h - 12, { colour: PAPER, size: 11 });
  }
  for (const m of row.marks) {
    const px = x + w / 2 + (m.at - centre) / perPx;
    if (px > x + w || px + m.length / perPx < x) continue;
    if (m.cue) {
      g.fillStyle = PAPER; g.beginPath(); g.moveTo(px - 5, y + 14); g.lineTo(px + 5, y + 14); g.lineTo(px, y + 22); g.fill();
      text(m.name, px + 7, y + 24, { colour: PAPER, size: 10 });
    } else {
      g.fillStyle = PART[m.part] ?? PAPER; g.fillRect(px, y + h - 7, Math.max(3, m.length / perPx), 4);
      g.fillRect(px, y + h - 12, 1.5, 9);
      text(m.name, px + 3, y + h - 10, { colour: PART[m.part] ?? PAPER, size: 10 });
    }
  }
  g.restore();
  g.fillStyle = DECK[i]; g.fillRect(x + w / 2 - 1, y, 2, h);
  overview(d.song, centre, x + 80, y + 4, w - 96);
}

function platter(i, d, s, x, y, w, h) {
  box(x, y, w, h, RAISE);
  const scratching = s.scratch && s.scratch.deck === i;
  text(`DECK ${i + 1}`, x + 14, y + 24, { colour: DECK[i], size: 15, weight: 600 });
  const title = scratching ? `song ${s.scratch.song}` : d ? `song ${d.song}` : 'empty';
  text(title, x + w - 14, y + 24, { colour: d || scratching ? PAPER : MUTE, align: 'right' });
  const r = Math.min(w / 2 - 20, h * 0.29), cx = x + w / 2, cy = y + 40 + r;
  g.fillStyle = '#050506'; g.beginPath(); g.arc(cx, cy, r, 0, 7); g.fill();
  g.strokeStyle = LINE; g.lineWidth = 1;
  for (let k = 0.45; k < 1; k += 0.11) { g.beginPath(); g.arc(cx, cy, r * k, 0, 7); g.stroke(); }
  g.fillStyle = d || scratching ? DECK[i] : LINE; g.beginPath(); g.arc(cx, cy, r * 0.3, 0, 7); g.fill();
  if (d || scratching) {
    const angle = (scratching ? s.scratch.time : d.time) * RPS * 2 * Math.PI - Math.PI / 2;
    g.strokeStyle = PAPER; g.lineWidth = 3; g.beginPath();
    g.moveTo(cx + Math.cos(angle) * r * 0.3, cy + Math.sin(angle) * r * 0.3);
    g.lineTo(cx + Math.cos(angle) * r * 0.97, cy + Math.sin(angle) * r * 0.97); g.stroke();
  }
  if (!d) return;
  // what the song is: title if the folder has one, key as it sounds now, time gone and left, place in its section
  const row = rowOf(d.song);
  const at = Math.max(0, Math.min(row.seconds, d.time));
  const clockOf = (v) => `${Math.floor(v / 60)}:${String(Math.floor(v % 60)).padStart(2, '0')}`;
  const bar = (at - row.beat0) * row.bpm / 240;
  const section = row.sections.find((c) => bar >= c.start_bar && bar < c.end_bar);
  text(fitted(row.title ?? 'title not known', w - 28, 11), x + 14, y + h - 24, { size: 11 });
  text(`${row.camelot ? shifted(row.camelot, d.key) + (row.key_weak ? '~' : '') : 'key ?'}  ${clockOf(at)} -${clockOf(row.seconds - at)}`, x + w - 14, y + h - 8, { size: 11, font: MONO, align: 'right' });
  if (section) text(`${section.label} ${section.number ?? ''} bar ${Math.floor(bar) - section.start_bar + 1}/${section.end_bar - section.start_bar}`, x + 14, y + 42, { size: 11, colour: SECTION[section.label] ?? MUTE });
  const song = data.songs[d.song];
  const songBar = 1 + (d.time - song.beat0) / (240 / song.bpm);
  const flags = [`bar ${songBar.toFixed(1)}`, d.loop && `loop ${d.loop}`, d.key && `key ${d.key > 0 ? '+' : ''}${d.key}`, d.reverse && 'reverse', d.roll && 'roll', d.gate && 'gate', d.braking,
    d.stopped && 'stopped', d.compressor && 'compressor', ...d.colour];
  text(flags.filter(Boolean).join('  ·  '), cx, cy + r + 22, { font: MONO, size: 12, colour: PAPER, align: 'center' });
  const phase = d.effect ? `  ·  ${d.effect}` : d.phase == null ? '' : `  ·  phase ${d.phase >= 0 ? '+' : ''}${d.phase.toFixed(0)} ms`;
  text(`tempo ${d.tempo >= 0 ? '+' : ''}${d.tempo.toFixed(1)} %${phase}`, cx, cy + r + 38, { font: MONO, size: 11, align: 'center' });
  text(`${d.next.what} in ${d.next.beats} beats`, cx, cy + r + 54, { font: MONO, size: 11, colour: DECK[i], align: 'center' });
  const ahead = row.marks.filter((m) => m.at > d.time + 0.05).slice(0, 2);
  if (ahead.length) text(fitted(`next: ${ahead.map((m) => `${m.name} (bar ${m.bar})`).join(', ')}`, w - 20, 10), cx, cy + r + 70, { size: 10, align: 'center' });
  const top = cy + r + 90, bottom = y + h - 58, step = (w - 28) / PARTS.length;
  PARTS.forEach((p, k) => {
    const px = x + 14 + k * step + step / 2 - 8, v = d.parts[p];
    box(px, top, 16, bottom - top, INK, 4);
    const u = Math.max(0, Math.min(1, (v + 36) / 42));
    if (v > OFF) box(px, bottom - u * (bottom - top), 16, u * (bottom - top), PART[p], 4);
    text(p, px + 8, bottom + 15, { align: 'center', size: 12 });
    if (d.partFx[p]) text(d.partFx[p].join(' '), px + 8, top - 4, { align: 'center', size: 10, colour: PART[p] });
  });
}

function knob(label, value, x, y, turn, colour, shown) {
  g.strokeStyle = LINE; g.lineWidth = 4; g.beginPath(); g.arc(x, y, 17, 0.75 * Math.PI, 2.25 * Math.PI); g.stroke();
  const a = 0.75 * Math.PI + Math.max(0, Math.min(1, turn)) * 1.5 * Math.PI;
  g.strokeStyle = colour; g.lineWidth = 3; g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(a) * 17, y + Math.sin(a) * 17); g.stroke();
  text(label, x - 26, y + 4, { align: 'right', size: 11 });
  text(shown ?? value, x + 26, y + 4, { size: 11, font: MONO, colour: PAPER });
}

function mixer(s, x, y, w, h) {
  box(x, y, w, h, RAISE);
  const order = [...s.decks.keys()].filter((i) => i % 2 === 0).reverse().concat([...s.decks.keys()].filter((i) => i % 2));
  const step = w / order.length;
  order.forEach((i, k) => {
    const d = s.decks[i], cx = x + k * step + step / 2;
    text(`${i + 1}`, cx, y + 22, { colour: DECK[i], size: 16, weight: 600, align: 'center' });
    [['HI', 'high'], ['MID', 'mid'], ['LOW', 'low']].forEach(([label, key], n) => {
      const v = d ? d[key] : 0;                                   // centre of the knob = 0 dB
      knob(label, v, cx, y + 52 + n * 44, v > 0 ? 0.5 + v / 24 : 0.5 + Math.max(v, -36) / 72, DECK[i], db(v));
    });
    const hp = d?.hp, lp = d?.lp;
    const sweep = hp && hp > 21 ? Math.log(hp / 20) / Math.log(400) : lp && lp < 19999 ? -Math.log(20000 / lp) / Math.log(167) : 0;
    knob('FLT', 0, cx, y + 184, 0.5 + sweep / 2, DECK[i], sweep > 0 ? `hp ${hp.toFixed(0)}` : sweep < 0 ? `lp ${lp.toFixed(0)}` : '–');
    const top = y + 216, bottom = y + h - 92;
    g.fillStyle = INK; g.fillRect(cx - 2, top, 4, bottom - top);
    const level = d ? d.level : OFF;
    const u = Math.max(0, Math.min(1, (level + 40) / 46));
    box(cx - 20, bottom - u * (bottom - top) - 7, 40, 14, d ? PAPER : LINE, 4);
    let meter = 0;
    if (d && !d.silent) {
      const n = Math.floor(d.time * data.peaksPerSecond);
      for (const p of PARTS) meter = Math.max(meter, ((data.songs[d.song].peaks[p][n] || 0) / 255) * gain(d.parts[p]) * gain(d.level));
    }
    const m = Math.min(1, meter);
    g.fillStyle = m > 0.9 ? '#E0605A' : DECK[i]; g.fillRect(cx + 27, bottom - m * (bottom - top), 5, m * (bottom - top));
    text(db(level), cx, bottom + 22, { align: 'center', font: MONO, size: 11, colour: PAPER });
    const sends = d ? [d.echo > OFF && `echo ${db(d.echo)}`, d.reverb > OFF && `verb ${db(d.reverb)}`].filter(Boolean) : [];
    text(sends.join('  '), cx, bottom + 38, { align: 'center', size: 11, colour: DECK[i] });
  });
  const master = (data.level[Math.floor(audio.currentTime * data.levelHz)] || 0) / 255;
  g.fillStyle = INK; g.fillRect(x + w - 16, y + 34, 6, h - 80);
  g.fillStyle = master > 0.9 ? '#E0605A' : PAPER; g.fillRect(x + w - 16, y + 34 + (1 - master) * (h - 80), 6, master * (h - 80));
  text('MIX', x + w - 13, y + 24, { align: 'center', size: 10 });
  const left = x + 40, right = x + w - 40, cy = y + h - 30;
  g.fillStyle = INK; g.fillRect(left, cy - 2, right - left, 4);
  box(left + ((s.balance + 1) / 2) * (right - left) - 9, cy - 14, 18, 28, PAPER, 4);
  text('crossfader · drawn from the levels (the score has none)', x + w / 2, y + h - 6, { align: 'center', size: 11 });
}

function draw() {
  const ratio = window.devicePixelRatio || 1, W = canvas.clientWidth, H = canvas.clientHeight;
  if (canvas.width !== Math.round(W * ratio) || canvas.height !== Math.round(H * ratio)) {
    canvas.width = Math.round(W * ratio); canvas.height = Math.round(H * ratio);
  }
  g.setTransform(ratio, 0, 0, ratio, 0, 0);
  g.clearRect(0, 0, W, H);
  const t = audio.currentTime, s = stateAt(data, t), pad = 12, n = data.decks;
  // a deck the mix never uses gets a thin lane
  let top = pad;
  s.decks.forEach((d, i) => {
    const waveH = used.has(i) ? Math.max(48, Math.min(128, (H * 0.34) / used.size)) : 28;
    waveform(i, d, s, pad, top, W - 2 * pad, waveH);
    top += waveH + 6;
  });
  top += 6;
  const h = H - top - pad;
  // odd decks left of the mixer, even decks right, as on a table
  const sides = [...s.decks.keys()].filter((i) => i % 2 === 0).reverse();
  const others = [...s.decks.keys()].filter((i) => i % 2);
  const mixerW = Math.max(W * 0.34, n * 124), deckW = (W - mixerW - pad * (n + 2)) / n;
  let x = pad;
  for (const i of sides) { platter(i, s.decks[i], s, x, top, deckW, h); x += deckW + pad; }
  mixer(s, x, top, mixerW, h); x += mixerW + pad;
  for (const i of others) { platter(i, s.decks[i], s, x, top, deckW, h); x += deckW + pad; }
  const extra = [...s.shots.map((h) => `shot: ${h.part} of song ${h.song}`),
    ...s.master.map(([control, v]) => `master ${control} ${v.toFixed(0)}`), ...s.masterColour.map((k) => `master ${k}`)];
  clock.textContent = [`bar ${Math.floor(s.bar)}.${s.beat}  ${s.bpm.toFixed(1)} BPM  ${t.toFixed(1)} s`, ...extra].join('  ·  ');
  seek.value = t;
  button.textContent = audio.paused ? 'Play' : 'Pause';
  document.body.dataset.bar = s.bar.toFixed(3);
  library(s);
  requestAnimationFrame(draw);
}

button.addEventListener('click', () => (audio.paused ? audio.play() : audio.pause()));
seek.addEventListener('input', () => { audio.currentTime = Number(seek.value); });
await document.fonts.ready;
draw();
