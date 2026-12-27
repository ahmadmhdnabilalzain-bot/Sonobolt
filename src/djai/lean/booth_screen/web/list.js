// The song list and the open song's sections and words. The sorting and matching rules are pure; `songList` draws them.
const BEATS = 4;
const TEMPO_NEAR = 0.06;      // within 6 % counts as the same tempo, directly or at half or double time

export function shifted(camelot, semitones) {
  const n = parseInt(camelot, 10);
  return `${((((n - 1 + 7 * semitones) % 12) + 12) % 12) + 1}${camelot.slice(-1)}`;
}

// Same key, a step round the wheel, or relative major or minor.
export function keyGoes(a, b) {
  if (!a || !b) return null;
  const steps = Math.abs(parseInt(a, 10) - parseInt(b, 10)) % 12;
  return Math.min(steps, 12 - steps) + (a.slice(-1) === b.slice(-1) ? 0 : 1) <= 1;
}

export function tempoGoes(mixBpm, bpm) {
  return [1, 2, 0.5].some((k) => Math.abs(mixBpm / (bpm * k) - 1) <= TEMPO_NEAR);
}

export function sorted(rows, column, down = false) {
  const value = (r) => (column === 'camelot' && r.camelot ? parseInt(r.camelot, 10) * 2 + (r.camelot.endsWith('B') ? 1 : 0) : r[column]);
  return [...rows].sort((a, b) => {
    const x = value(a), y = value(b);
    if (x == null || y == null) return (x == null) - (y == null);      // not known goes last, either way
    return (x < y ? -1 : x > y ? 1 : 0) * (down ? -1 : 1);
  });
}

export const barOf = (song, seconds) => 1 + (seconds - song.beat0) * song.bpm / 60 / BEATS;

// The line being sung at a place in the song: the last one that has started.
export function currentLine(song, seconds) {
  let found = null;
  for (const section of song.sections) for (const line of section.lines) if (line.at <= seconds + 0.05) found = line;
  return found;
}

const COLUMNS = [['no', 'Song'], ['title', 'Title'], ['bpm', 'BPM'], ['camelot', 'Key'], ['seconds', 'Length'], ['bars', 'Bars'],
  ['lufs', 'LUFS'], ['drums', 'Drums %'], ['confidence', 'Grid'], ['deck', 'On deck']];

const cell = (row, column) => {
  if (column === 'camelot') return row.camelot ? `${row.key ?? ''} ${row.camelot}${row.key_weak ? '~' : ''}`.trim() : 'not known';
  if (column === 'seconds') return `${Math.floor(row.seconds / 60)}:${String(Math.round(row.seconds % 60)).padStart(2, '0')}`;
  if (column === 'deck') return row.deck ?? '';
  return row[column] ?? 'not known';
};

const element = (tag, textContent, attributes = {}) => {
  const node = document.createElement(tag);
  if (textContent != null) node.textContent = textContent;
  for (const [k, v] of Object.entries(attributes)) node.setAttribute(k, v);
  return node;
};

export function songList(data, table, panel) {
  let order = 'no', down = false, chosen = null, shown = '';
  const head = table.createTHead().insertRow();
  for (const [column, label] of COLUMNS) {
    const button = element('button', label, { type: 'button' });
    button.addEventListener('click', () => { down = order === column && !down; order = column; shown = ''; });
    head.appendChild(element('th')).appendChild(button);
  }
  const body = table.createTBody();

  function words(song, seconds) {
    panel.replaceChildren(element('h2', `Song ${song.no}${song.title ? ` · ${song.title}` : ''}`, { dir: 'auto' }));
    for (const note of song.warnings) panel.appendChild(element('p', note, { class: 'warn', dir: 'auto' }));
    if (!song.sections.length) panel.appendChild(element('p', 'Sections: not known. Words: not known.'));
    const line = seconds == null ? null : currentLine(song, seconds);
    const bar = seconds == null ? null : barOf(song, seconds) - 1;
    for (const s of song.sections) {
      const here = bar != null && bar >= s.start_bar && bar < s.end_bar;
      const title = `${s.label}${s.number ? ` ${s.number}` : ''} · bars ${s.start_bar + 1}-${s.end_bar}${s.certainty ? ` · ${s.certainty}` : ''}${s.camelot ? ` · ${s.camelot}` : ''}`;
      panel.appendChild(element('h3', title, here ? { class: 'now' } : {}));
      if (!s.lines.length) panel.appendChild(element('p', s.unmatched ? 'sung, words not matched' : 'words: not known', { class: 'mute' }));
      for (const x of s.lines) {
        panel.appendChild(element('p', x.from === 'reference' ? x.text : `${x.text}  (heard)`, { dir: 'auto', class: x === line ? 'line now' : 'line' }));
      }
    }
    if (song.marks.length) {
      panel.appendChild(element('h3', 'Cue points and scratch sounds'));
      for (const m of song.marks) panel.appendChild(element('p', `bar ${m.bar} · ${m.name}`, { dir: 'auto', class: 'mute' }));
    }
    // only the panel scrolls: scrollIntoView would pull the whole page down from the decks
    const lit = panel.querySelector('p.now');
    if (lit) {
      const off = lit.getBoundingClientRect().top - panel.getBoundingClientRect().top;
      if (off < 0 || off > panel.clientHeight - lit.offsetHeight) panel.scrollTop += off - panel.clientHeight / 2;
    }
  }

  return function update(state) {
    const playing = state.decks.map((d, i) => d && { ...d, deck: i + 1, g: d.silent ? -99 : d.level }).filter(Boolean)
      .sort((a, b) => b.g - a.g);
    const lead = playing[0];
    const leadRow = lead && data.library.find((r) => r.no === lead.song);
    const leadKey = leadRow?.camelot && shifted(leadRow.camelot, data.plays.find((p) => p.id === lead.id).key || 0);
    const rows = data.library.map((r) => ({ ...r, deck: playing.filter((d) => d.song === r.no).map((d) => d.deck).join(' ') || null }));
    const key = `${order}|${down}|${lead?.song}|${rows.map((r) => r.deck).join(',')}|${chosen}`;
    if (key !== shown) {
      body.replaceChildren(...sorted(rows, order, down).map((row) => {
        const tr = element('tr', null, { tabindex: '0', class: row.no === chosen ? 'chosen' : '' });
        for (const [column] of COLUMNS) tr.appendChild(element('td', cell(row, column), column === 'title' ? { dir: 'auto' } : {}));
        if (lead && row.no !== lead.song) {
          const marks = [keyGoes(leadKey, row.camelot) && 'key', tempoGoes(state.bpm, row.bpm) && 'tempo'].filter(Boolean);
          if (marks.length) tr.firstChild.appendChild(element('small', ` goes: ${marks.join(' + ')}`));
        }
        const open = () => { chosen = chosen === row.no ? null : row.no; shown = ''; };
        tr.addEventListener('click', open);
        tr.addEventListener('keydown', (e) => { if (e.key === 'Enter') open(); });
        return tr;
      }));
      shown = key;
    }
    // the chosen song, else the one that leads now; the current line is lit only for a song on a deck
    const song = data.library.find((r) => r.no === (chosen ?? lead?.song));
    if (!song) return;
    const on = playing.find((d) => d.song === song.no);
    const seconds = on ? on.time : null;
    const mark = `${song.no}|${seconds == null ? '' : currentLine(song, seconds)?.at}|${seconds == null ? '' : Math.floor(barOf(song, seconds))}`;
    if (panel.dataset.mark !== mark) { words(song, seconds); panel.dataset.mark = mark; }
  };
}
