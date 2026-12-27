// Draws the state of the mix (state.js) on one canvas, following the audio element's clock.
import { PARTS, OFF, gain, stateAt } from './state.js';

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
  g.save(); g.beginPath(); g.rect(x, y, w, h); g.clip();
  const beat = 60 / song.bpm;
  for (let k = Math.ceil((centre - WINDOW_S / 2 - song.beat0) / beat); ; k++) {
    const px = x + w / 2 + (song.beat0 + k * beat - centre) / perPx;
    if (px > x + w) break;
    g.fillStyle = k % 4 ? LINE : '#47474b';
    g.fillRect(px, y, 1, h);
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
  g.restore();
  g.fillStyle = DECK[i]; g.fillRect(x + w / 2 - 1, y, 2, h);
  if (scratching) text(`SCRATCH · ${s.scratch.part} · ${s.scratch.pattern ? `${s.scratch.pattern} (its moves are not in the receipt)` : `fader ${s.scratch.open ? 'OPEN' : 'shut'}`}`, x + w - 10, y + 18, { colour: PAPER, align: 'right' });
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
  const song = data.songs[d.song];
  const songBar = 1 + (d.time - song.beat0) / (240 / song.bpm);
  const flags = [`bar ${songBar.toFixed(1)}`, d.loop && `loop ${d.loop}`, d.key && `key ${d.key > 0 ? '+' : ''}${d.key}`, d.reverse && 'reverse', d.roll && 'roll', d.gate && 'gate', d.braking,
    d.stopped && 'stopped', ...d.colour];
  text(flags.filter(Boolean).join('  ·  '), cx, cy + r + 22, { font: MONO, size: 12, colour: PAPER, align: 'center' });
  const top = cy + r + 36, bottom = y + h - 26, step = (w - 28) / PARTS.length;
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
    ...s.master.map(([control, v]) => `master ${control} ${v.toFixed(0)}`)];
  clock.textContent = [`bar ${Math.floor(s.bar)}.${s.beat}  ${s.bpm.toFixed(1)} BPM  ${t.toFixed(1)} s`, ...extra].join('  ·  ');
  seek.value = t;
  button.textContent = audio.paused ? 'Play' : 'Pause';
  document.body.dataset.bar = s.bar.toFixed(3);
  requestAnimationFrame(draw);
}

button.addEventListener('click', () => (audio.paused ? audio.play() : audio.pause()));
seek.addEventListener('input', () => { audio.currentTime = Number(seek.value); });
await document.fonts.ready;
draw();
