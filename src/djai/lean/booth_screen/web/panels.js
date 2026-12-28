// The deck panels and the mixer. They show what state.js says and nothing else; nothing here can be pressed, so nothing
// is drawn as a button.
import { PARTS, OFF, gain, loaded } from './state.js';
import { shifted } from './list.js';
import { DECK, LETTERS, PART, SECTION, overview } from './waves.js';

const el = (tag, cls, parent, text) => {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text != null) node.textContent = text;
  parent?.appendChild(node);
  return node;
};
// written only when it changed: most of a panel stands still between two beats
const say = (node, text) => { if (node.textContent !== text) node.textContent = text; };
const mark = (node, name, on) => { if (node.classList.contains(name) !== on) node.classList.toggle(name, on); };
const db = (v) => (v <= OFF ? 'off' : `${v > 0.5 ? '+' : ''}${(Math.round(v) || 0).toString()}`);
export const clockOf = (s) => `${Math.floor(Math.max(0, s) / 60)}:${String(Math.floor(Math.max(0, s) % 60)).padStart(2, '0')}`;
export const keyColour = (camelot) => (camelot ? `hsl(${(parseInt(camelot, 10) - 1) * 30} 55% ${camelot.endsWith('A') ? 66 : 76}%)` : '');

// Which of the three files of a song is what sounds: the full song, the instrumental, or beat and bass.
export function threeFiles(parts) {
  const on = (p) => parts[p] > -20;
  if (!on('beat')) return null;                        // the voice alone is none of the three
  if (on('voice') && on('music')) return 'full';
  if (!on('voice') && on('music')) return 'instrumental';
  return !on('voice') && !on('music') ? 'beat' : null;
}

// What the folder's grid check says of the song, in a few words.
export function gridSays(info) {
  const check = info.barCheck;
  if (!check) return { text: 'GRID not checked', ok: false };
  const parts = [check.off.length && `${check.off.length} off`, check.disputed.length && `${check.disputed.length} disputed`,
    check.notJudged.length && `${check.notJudged.length} not judged`].filter(Boolean);
  return { text: parts.length ? `GRID ${parts.join(', ')} of ${check.bars}` : `GRID ${check.bars} bars confirmed`, ok: !check.off.length };
}

function deckPanel(i, parent) {
  const root = el('article', 'deck', parent);
  root.style.setProperty('--deck', DECK[i]);
  const head = el('div', 'head', root);
  el('span', 'badge', head, `${i + 1}`);
  const names = el('div', 'cut', head);
  const title = el('div', 'title cut', names), artist = el('div', 'artist cut', names);
  const figures = el('div', 'figures', head);
  const bpm = el('div', 'bpm', figures), key = el('span', 'key', figures);
  const tempo = el('div', 'tempo mono', figures), phase = el('div', 'tempo mono', figures);
  const over = el('canvas', 'over', root);
  const times = el('div', 'times mono', root);
  const gone = el('span', null, times), place = el('span', 'cut', times), left = el('span', null, times);
  const pads = el('div', 'pads', root);
  const lampRow = el('div', 'lamps', root);
  const lamps = Object.fromEntries(['loop', 'roll', 'gate', 'reverse', 'sync', 'keylock', 'key', 'stop', 'comp', 'grid'].map((n) => [n, el('span', 'lamp', lampRow)]));
  const fx = el('div', 'fx', root);
  const units = [0, 1, 2].map(() => {
    const unit = el('div', 'unit', fx), line = el('div', null, unit);
    const name = el('span', 'cut', line), length = el('span', null, line);
    const strength = el('i', null, el('div', 'bar', unit));
    return { unit, name, length, strength };
  });
  const parts = el('div', 'parts', root);
  const three = { full: el('span', 'three', parts, 'FULL'), instrumental: el('span', 'three', parts, 'INSTRUMENTAL'), beat: el('span', 'three', parts, 'BEAT + BASS') };
  const levels = el('div', 'levels', parts);
  const level = Object.fromEntries(PARTS.map((p) => {
    const cell = el('div', null, levels, p);
    cell.style.setProperty('--c', PART[p]);
    return [p, el('i', null, el('div', 'bar', cell))];
  }));
  return { root, title, artist, bpm, key, tempo, phase, over, gone, place, left, pads, lamps, units, three, level, song: null };
}

function padsFor(panel, info) {
  const sections = info.sections || [];
  panel.pads.replaceChildren();
  panel.list = sections.map((s, k) => {
    const pad = el('div', 'pad', panel.pads);
    pad.style.setProperty('--c', SECTION[s.label] ?? '#9A9A98');
    el('b', 'cut', pad, `${LETTERS[k] ?? '•'} ${s.label}${s.number ? ` ${s.number}` : ''}`);
    el('span', 'cut', pad, `bar ${s.start_bar + 1}`);
    return pad;
  });
  if (!sections.length) el('div', 'pad', panel.pads).appendChild(el('span', null, null, 'sections: not known'));
}

function fillDeck(panel, data, i, s, d) {
  const scratching = s.scratch?.deck === i;
  const next = d || scratching ? null : loaded(data, i, s.bar);
  const no = scratching ? s.scratch.song : d ? d.song : next?.song;
  panel.root.hidden = !no;
  if (!no) return;
  const song = data.songs[no], info = song.info || {};
  if (panel.song !== no) {
    panel.song = no; panel.pad = -2;
    say(panel.title, info.title || `song ${no}`); say(panel.artist, info.artist || 'artist not known');
    panel.title.dir = panel.artist.dir = 'auto';
    padsFor(panel, info);
  }
  mark(panel.root, 'waiting', !d && !scratching);
  const time = scratching ? s.scratch.time : d ? d.time : next.time;
  const play = d && data.plays.find((p) => p.id === d.id);
  // a deck with sync off says its own tempo; any other says the mix's, as its song is heard
  const playing = d ? d.own ?? song.bpm * (play.time || 1) * (1 + d.tempo / 100) : song.bpm;
  say(panel.bpm, playing.toFixed(1));
  const camelot = info.camelot ? shifted(info.camelot, Math.round((d || next)?.key || 0)) : null;
  say(panel.key, camelot ? `${camelot}${info.key_weak ? '~' : ''}` : info.key || 'key ?');
  panel.key.style.background = keyColour(camelot);
  say(panel.tempo, d ? `${d.tempo >= 0 ? '+' : ''}${d.tempo.toFixed(1)} %` : 'loaded');
  say(panel.phase, d?.phase != null ? `${d.phase >= 0 ? '+' : ''}${d.phase.toFixed(0)} ms` : d?.effect || '');
  overview(panel.over, data, no, time);
  const length = info.seconds || song.peaks.beat.length / data.peaksPerSecond;
  say(panel.gone, clockOf(time)); say(panel.left, `-${clockOf(length - time)}`);
  const bar = (time - song.beat0) * song.bpm / 240;
  const sections = info.sections || [];
  const here = sections.findIndex((c) => bar >= c.start_bar && bar < c.end_bar);
  const section = sections[here];
  say(panel.place, next ? `starts in ${next.beats} beats` : [section ? `${section.label} ${section.number ?? ''} · bar ${Math.floor(bar) - section.start_bar + 1}/${section.end_bar - section.start_bar}` : `bar ${(bar + 1).toFixed(0)}`,
    d ? `${d.next.what} in ${d.next.beats} beats` : null].filter(Boolean).join('  ·  '));
  const lit = next ? -1 : here;
  if (panel.pad !== lit) {
    panel.pad = lit;
    (panel.list || []).forEach((pad, k) => { mark(pad, 'lit', k === lit); mark(pad, 'passed', lit >= 0 && k < lit); });
    // only eight pads fit: the row moves along with the song
    const from = Math.max(0, Math.min((panel.list?.length || 0) - 8, lit - 3));
    (panel.list || []).forEach((pad, k) => { pad.hidden = k < from || k >= from + 8; });
  }
  const lamp = (name, on, text) => { say(panel.lamps[name], text); mark(panel.lamps[name], 'on', !!on); };
  lamp('loop', d?.loop, d?.loop ? `LOOP ${d.loop} bar${d.loop === 1 ? '' : 's'}` : 'LOOP');
  lamp('roll', d?.roll, 'ROLL');
  lamp('gate', d?.gate, 'GATE');
  lamp('reverse', d?.reverse, 'REVERSE');
  lamp('sync', d && !d.effect && !d.bent && !d.own, d?.own ? 'SYNC OFF' : d?.bent ? 'BEND' : 'ON THE MIX BEAT');
  lamp('keylock', d && !d.braking && !d.stopped, 'KEY LOCK');
  lamp('key', d?.key, d?.key ? `KEY ${d.key > 0 ? '+' : ''}${d.key}` : 'KEY 0');
  lamp('stop', d?.braking || d?.stopped, d?.braking ? d.braking.toUpperCase() : d?.stopped ? 'STOPPED' : 'BRAKE');
  lamp('comp', d?.compressor, 'COMP');
  const grid = gridSays(info);
  lamp('grid', grid.ok, info.locked ? `${grid.text} · locked` : grid.text);
  panel.units.forEach((u, k) => {
    const item = d?.fx[k];
    mark(u.unit, 'on', !!item?.on);
    say(u.name, item ? item.name : `FX ${k + 1}`);
    say(u.length, !item ? '' : !item.on ? `bar ${Math.floor(item.at)}` : item.beats ? `${item.beats} beats` : '');
    u.strength.style.width = item?.amount == null ? '0' : `${Math.round(Math.min(1, item.amount) * 100)}%`;
  });
  const kind = d && !d.silent ? threeFiles(d.parts) : null;
  for (const [name, node] of Object.entries(panel.three)) mark(node, 'lit', name === kind);
  for (const p of PARTS) panel.level[p].style.width = `${d ? Math.round(Math.max(0, Math.min(1, (d.parts[p] + 36) / 36)) * 100) : 0}%`;
}

export function decks(data, left, right) {
  const used = [...new Set(data.plays.map((p) => p.deck))].sort((a, b) => a - b);
  const panels = used.map((i) => ({ i, panel: deckPanel(i, i % 2 ? right : left) }));
  return (s) => {
    // a side shows the decks that sound; with none sounding, the one that comes next
    for (const [side, parity] of [[left, 0], [right, 1]]) {
      const mine = panels.filter((p) => p.i % 2 === parity);
      const live = mine.filter((p) => s.decks[p.i] || s.scratch?.deck === p.i);
      const soon = mine.map((p) => ({ p, next: loaded(data, p.i, s.bar) })).filter((x) => x.next).sort((a, b) => a.next.beats - b.next.beats)[0]?.p;
      const shown = new Set(live.length ? live : soon ? [soon] : []);
      mark(side, 'two', shown.size > 1);
      for (const p of mine) {
        if (shown.has(p)) fillDeck(p.panel, data, p.i, s, s.decks[p.i]);
        else p.panel.root.hidden = true;
      }
    }
  };
}

function knob(parent, name) {
  const box = el('div', 'knob', parent);
  const dial = el('i', null, box);
  const text = el('span', null, box);
  return (turn, value) => {
    dial.style.setProperty('--a', `${Math.round(-135 + 270 * Math.max(0, Math.min(1, turn)))}deg`);
    say(text, `${name} ${value}`);
  };
}

export function mixer(data, root) {
  const used = [...new Set(data.plays.map((p) => p.deck))];
  const order = used.filter((i) => i % 2 === 0).sort((a, b) => b - a).concat(used.filter((i) => i % 2).sort((a, b) => a - b));
  const channels = el('div', 'channels', root);
  const strips = order.map((i) => {
    const box = el('div', 'channel', channels);
    box.style.setProperty('--deck', DECK[i]);
    el('b', null, box, `${i + 1}`);
    const knobs = [knob(box, 'TRIM'), knob(box, 'HI'), knob(box, 'MID'), knob(box, 'LOW'), knob(box, 'FILTER')];
    const strip = el('div', 'strip', box);
    const meter = el('i', null, el('div', 'meter', strip));
    const fader = el('i', null, el('div', 'fader', strip));
    const value = el('span', 'readout mono', box);
    return { i, knobs, meter, fader, value };
  });
  const cross = el('div', 'cross', root);
  const handle = el('i', null, el('div', 'track', cross));
  const note = el('small', null, cross);
  const ontop = el('div', 'ontop', root);
  const eq = (v) => (v > 0 ? 0.5 + v / 24 : 0.5 + Math.max(v, -36) / 72);
  return (s) => {
    for (const c of strips) {
      const d = s.decks[c.i];
      const trim = d?.trim ?? 0;
      c.knobs[0](0.5 + trim / 24, db(trim));
      ['high', 'mid', 'low'].forEach((key, n) => c.knobs[n + 1](eq(d ? d[key] : 0), db(d ? d[key] : 0)));
      const hp = d?.hp, lp = d?.lp;
      const sweep = hp && hp > 21 ? Math.log(hp / 20) / Math.log(400) : lp && lp < 19999 ? -Math.log(20000 / lp) / Math.log(167) : 0;
      c.knobs[4](0.5 + sweep / 2, sweep > 0 ? `hp ${hp.toFixed(0)}` : sweep < 0 ? `lp ${lp.toFixed(0)}` : 'off');
      const level = d ? d.level : OFF;
      c.fader.style.bottom = `calc((100% - 12px) * ${Math.max(0, Math.min(1, (level + 40) / 46)).toFixed(3)})`;
      say(c.value, db(level));
      let loud = 0;
      if (d && !d.silent) {
        const n = Math.floor(d.time * data.peaksPerSecond);
        for (const p of PARTS) loud = Math.max(loud, ((data.songs[d.song].peaks[p][n] || 0) / 255) * gain(d.parts[p]) * gain(d.level));
      }
      c.meter.style.height = `${Math.round(Math.min(1, loud) * 100)}%`;
    }
    handle.style.left = `${Math.round((s.written ? s.written.side : (s.balance + 1) / 2) * 100)}%`;
    say(note, s.written ? 'crossfader, as written' : 'balance of the levels (no crossfader written)');
    const extra = [...s.shots.map((h) => `shot: ${h.part} of ${h.song}`), ...s.risers.map((k) => k),
      ...s.master.map(([control, v]) => `master ${control} ${v.toFixed(0)}`), ...s.masterColour.map((k) => `master ${k}`)];
    say(ontop, extra.join('  ·  '));
  };
}
