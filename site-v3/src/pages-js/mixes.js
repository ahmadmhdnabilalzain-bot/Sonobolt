import { aed } from '../limits.js';
// My mixes, from sample data. The page build imports MIXES and rowHtml to put the rows in the HTML,
// so the list shows without JS. In the browser this adds Download, the empty-state control and the re-render.
export const MIXES = [
  { st: 'Mixing now', sum: ['3 hours', 81, aed(180)] },
  { st: 'In line', sum: ['2 hours', 54, '200'] },
  { st: 'One more look', sum: ['4 hours', 108, '400'] },
  { st: 'Open until 21:15 on 6 November', sum: ['2 hours', 52, '200'], btn: 'dl' },
  { st: 'Closes in 3 hours', sum: ['1 hour', 28, aed(60)], btn: 'dl' },
  { st: 'Closed on 3 November', sum: ['2 hours 52 minutes', 77, aed(172)], btn: 'again' },
  { st: 'Not delivered. You owe nothing.', sum: ['3 hours', 80, '0'], btn: 'again' },
];

const num = (s) => String(s).replace(/\d+(?:[.:]\d+)?/g, '<span class="num">$&</span>');
const BTN = {
  dl: '<button class="btn" type="button" data-dl>Download</button>',
  again: '<a class="btn btn-line" href="/create/">Make it again</a>',
};

export const rowHtml = (m, i) =>
  `<li class="mx-r" style="--i:${i}"><div class="mx-m"><p class="mx-st">${num(m.st)}</p><p class="mx-sum">${num(m.sum[0])} · ${num(m.sum[1])} songs · AED ${num(m.sum[2])}</p></div>${BTN[m.btn] || ''}<p class="mx-note" role="status" hidden></p></li>`;
export const listHtml = () => MIXES.map(rowHtml).join('');

if (typeof document !== 'undefined') {
  const list = document.querySelector('[data-list]'), empty = document.querySelector('[data-empty]'), tools = document.querySelector('[data-tools]');
  if (list) {
    tools.hidden = false;
    list.addEventListener('click', (e) => {
      const b = e.target.closest('[data-dl]');
      if (!b) return;
      const note = b.closest('li').querySelector('.mx-note');
      note.textContent = "This is a preview, so there's no file to download.";
      note.hidden = false;
    });
    const toggle = tools.querySelector('button');
    toggle.addEventListener('click', () => {
      const none = list.hidden === false;
      list.hidden = none;
      empty.hidden = !none;
      if (!none) list.innerHTML = listHtml();
      toggle.textContent = none ? 'Show sample mixes' : 'Show empty state';
    });
  }
}
