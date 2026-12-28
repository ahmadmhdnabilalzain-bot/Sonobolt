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

const COLUMNS = [['no', 'No'], ['title', 'Title'], ['artist', 'Artist'], ['bpm', 'BPM'], ['camelot', 'Key'], ['wave', 'Overview'],
  ['energy', 'Energy'], ['seconds', 'Time'], ['goes', 'Goes with']];
const SORTED_AS = { wave: 'seconds', goes: 'fit' };

const cell = (row, column) => {
  if (column === 'camelot') return row.camelot ? `${row.camelot}${row.key_weak ? '~' : ''}` : row.key || '?';
  if (column === 'seconds') return `${Math.floor(row.seconds / 60)}:${String(Math.round(row.seconds % 60)).padStart(2, '0')}`;
  if (column === 'bpm') return row.bpm == null ? '?' : `${row.bpm}`;
  return row[column] ?? '–';
};

// Every word typed has to be somewhere in the number, title, artist or key.
export function matches(row, query) {
  const hay = [row.no, row.title, row.artist, row.camelot, row.key].filter(Boolean).join(' ').toLowerCase();
  return query.toLowerCase().split(/\s+/).filter(Boolean).every((w) => hay.includes(w));
}

const element = (tag, textContent, attributes = {}) => {
  const node = document.createElement(tag);
  if (textContent != null) node.textContent = textContent;
  for (const [k, v] of Object.entries(attributes)) node.setAttribute(k, v);
  return node;
};

export function songList(data, table, panel, search, waveOf) {
  let order = 'no', down = false, chosen = null, shown = '';
  const colours = table.appendChild(element('colgroup'));
  for (const [column] of COLUMNS) colours.appendChild(element('col', null, { class: column }));
  const head = table.createTHead().insertRow();
  for (const [column, label] of COLUMNS) {
    const button = element('button', label, { type: 'button' });
    button.addEventListener('click', () => { const by = SORTED_AS[column] ?? column; down = order === by && !down; order = by; shown = ''; });
    head.appendChild(element('th', null, ['artist', 'wave', 'energy', 'goes'].includes(column) ? { class: 'wide' } : {})).appendChild(button);
  }
  const body = table.createTBody();
  search.addEventListener('input', () => { shown = ''; });

  function words(song, seconds) {
    panel.replaceChildren(element('h2', `${song.title || `Song ${song.no}`}${song.artist ? ` · ${song.artist}` : ''}`, { dir: 'auto' }));
    for (const note of song.warnings) panel.appendChild(element('p', note, { class: 'warn', dir: 'auto' }));
    if (!song.sections.length) panel.appendChild(element('p', 'Sections: not known. Words: not known.'));
    const line = seconds == null ? null : currentLine(song, seconds);
    const bar = seconds == null ? null : barOf(song, seconds) - 1;
    for (const s of song.sections) {
      const here = bar != null && bar >= s.start_bar && bar < s.end_bar;
      const title = `${s.label}${s.number ? ` ${s.number}` : ''} · bars ${s.start_bar + 1}-${s.end_bar}${s.certainty ? ` · ${s.certainty}` : ''}`;
      panel.appendChild(element('h3', title, here ? { class: 'now' } : {}));
      if (!s.lines.length) panel.appendChild(element('p', s.unmatched ? 'sung, words not matched' : 'words: not known', { class: 'mute' }));
      for (const x of s.lines) {
        panel.appendChild(element('p', x.from === 'reference' ? x.text : `${x.text}  (heard)`, { dir: 'auto', class: x === line ? 'line now' : 'line' }));
      }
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
    const key = `${order}|${down}|${search.value}|${lead?.song}|${playing.map((d) => d.song).join(',')}|${chosen}|${table.clientWidth}`;
    if (key !== shown) {
      const rows = data.library.filter((r) => matches(r, search.value)).map((r) => {
        const goes = lead && r.no !== lead.song ? [keyGoes(leadKey, r.camelot) && 'key', tempoGoes(state.bpm, r.bpm) && 'tempo'].filter(Boolean) : [];
        const deck = playing.filter((d) => d.song === r.no).map((d) => d.deck).join(' ');
        return { ...r, deck, goes: deck ? `on deck ${deck}` : goes.join(' + '), fit: deck ? 3 : goes.length };
      });
      const waves = [];
      body.replaceChildren(...sorted(rows, order, order === 'fit' ? !down : down).map((row) => {
        const tr = element('tr', null, { tabindex: '0', class: [row.no === chosen && 'chosen', row.deck && 'on', row.fit === 2 && 'fits'].filter(Boolean).join(' ') });
        for (const [column] of COLUMNS) {
          const td = tr.appendChild(element('td', column === 'wave' || column === 'goes' ? null : cell(row, column), column === 'title' || column === 'artist' ? { dir: 'auto' } : {}));
          if (['artist', 'wave', 'energy', 'goes'].includes(column)) td.className = 'wide';
          if (column === 'camelot' && row.camelot) td.style.color = `hsl(${(parseInt(row.camelot, 10) - 1) * 30} 60% 72%)`;
          if (column === 'goes') td.appendChild(element('small', row.goes));
          if (column === 'wave') waves.push([row.no, td.appendChild(element('canvas'))]);
        }
        const open = () => { chosen = chosen === row.no ? null : row.no; shown = ''; };
        tr.addEventListener('click', open);
        tr.addEventListener('keydown', (e) => { if (e.key === 'Enter') open(); });
        return tr;
      }));
      // only songs the mix uses have their waveform in the screen's data; the others show none
      for (const [no, canvas] of waves) {
        const w = canvas.clientWidth, picture = w ? waveOf(no, w, 18) : null;
        if (!picture) continue;
        canvas.width = picture.width; canvas.height = picture.height;
        canvas.getContext('2d').drawImage(picture, 0, 0);
      }
      shown = key;
    }
    // the chosen song, else the one that leads now; the current line is lit only for a song on a deck
    const song = data.library.find((r) => r.no === (chosen ?? lead?.song));
    if (!song) return;
    const on = playing.find((d) => d.song === song.no);
    const seconds = on ? on.time : null;
    const where = `${song.no}|${seconds == null ? '' : currentLine(song, seconds)?.at}|${seconds == null ? '' : Math.floor(barOf(song, seconds))}`;
    if (panel.dataset.mark !== where) { words(song, seconds); panel.dataset.mark = where; }
  };
}
