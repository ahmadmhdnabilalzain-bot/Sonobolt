// npm test. Who sees the home page's intro, how Enter and Skip are remembered, and which place a fragment opens
// (src/intro.js, docs/brand/SITE-INTRO-HUB.md).
import test from 'node:test';
import assert from 'node:assert/strict';
import { shouldIntro, hasEntered, markEntered, placeFromHash, gate, SEEN_KEY, PLACES } from '../src/intro.js';

const store = (init = {}) => { const m = new Map(Object.entries(init)); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), m }; };
const broken = { getItem() { throw new Error('SecurityError'); }, setItem() { throw new Error('QuotaExceededError'); } };
const first = { path: '/', hash: '', search: '', referrer: '', host: 'sonobolt.com', entered: false };

test('a first visit to / plays the intro', () => {
  assert.equal(shouldIntro(first), true);
  assert.equal(shouldIntro({ ...first, path: '/index.html' }), true);
  assert.equal(shouldIntro({ ...first, referrer: 'https://instagram.com/sonobolt' }), true, 'a social link is still a first visit');
});

test('a returning visitor goes straight in', () => {
  assert.equal(shouldIntro({ ...first, entered: true }), false);
});

test('deep links go straight in: any page but /, and any place fragment', () => {
  for (const path of ['/pricing/', '/about/', '/questions/', '/terms/', '/ar/terms/']) assert.equal(shouldIntro({ ...first, path }), false, path);
  for (const hash of ['#pricing', '#how', '#who', '#questions', '#contact', '#anything']) assert.equal(shouldIntro({ ...first, hash }), false, hash);
  assert.equal(shouldIntro({ ...first, hash: '#' }), true, 'an empty fragment is no deep link');
});

test('a visitor already on the site, or arriving from a search result, goes straight in', () => {
  assert.equal(shouldIntro({ ...first, referrer: 'https://sonobolt.com/pricing/' }), false);
  for (const r of ['https://www.google.com/', 'https://www.google.ae/search?q=dj+mix', 'https://www.bing.com/search?q=x', 'https://duckduckgo.com/', 'https://search.yahoo.com/', 'https://yandex.ru/', 'https://www.baidu.com/', 'https://www.ecosia.org/', 'https://search.brave.com/'])
    assert.equal(shouldIntro({ ...first, referrer: r }), false, r);
  assert.equal(shouldIntro({ ...first, referrer: 'not a url' }), true, 'an unreadable referrer counts as none');
});

test('?intro forces it (checks and screenshots), ?nointro turns it off', () => {
  assert.equal(shouldIntro({ ...first, entered: true, search: '?intro' }), true);
  assert.equal(shouldIntro({ ...first, search: '?nointro' }), false);
  assert.equal(shouldIntro({ ...first, path: '/pricing/', search: '?intro' }), false, 'only the home page has one');
});

test('Enter and Skip are remembered, and blocked storage never throws', () => {
  const s = store();
  assert.equal(hasEntered(s), false);
  assert.equal(markEntered(s), true);
  assert.equal(s.m.get(SEEN_KEY), '1');
  assert.equal(hasEntered(s), true);
  assert.equal(hasEntered(broken), false);
  assert.equal(markEntered(broken), false);
  assert.equal(hasEntered(null), false);
  assert.equal(markEntered(undefined), false);
});

test('a fragment names a place only when it is one', () => {
  for (const p of PLACES) assert.equal(placeFromHash('#' + p), p);
  assert.deepEqual(PLACES, ['how', 'who', 'pricing', 'questions', 'contact']);
  for (const h of ['', '#', '#top', '#main', '#job=abc', '#pricing-x', null, undefined]) assert.equal(placeFromHash(h), null, String(h));
});

// The head's gate, against a stand-in window.
function fakeWindow({ path = '/', hash = '', search = '', referrer = '', storage = store() } = {}) {
  const classes = new Set(), on = {}, won = {};
  const w = {
    location: { pathname: path, hash, search, host: 'sonobolt.com' },
    document: { referrer, documentElement: { classList: { add: (...c) => c.forEach((x) => classes.add(x)), remove: (...c) => c.forEach((x) => classes.delete(x)), contains: (c) => classes.has(c) } }, addEventListener: (t, f) => { on[t] = f; } },
    addEventListener: (t, f) => { won[t] = f; },
    get localStorage() { if (storage === 'throw') throw new Error('blocked'); return storage; },
  };
  return { w, classes, on, won };
}

test('the gate: hub always, intro on a first visit, and nothing breaks with storage blocked', () => {
  let f = fakeWindow();
  assert.equal(gate(f.w), true);
  assert.deepEqual([...f.classes].sort(), ['hub', 'ix']);
  f = fakeWindow({ storage: store({ [SEEN_KEY]: '1' }) });
  assert.equal(gate(f.w), false);
  assert.deepEqual([...f.classes], ['hub']);
  f = fakeWindow({ storage: 'throw' });
  assert.equal(gate(f.w), true, 'unknown counts as new');
  f = fakeWindow({ hash: '#pricing' });
  assert.equal(gate(f.w), false);
});

test('the gate: Enter or Skip before the page script has run lets the visitor in and remembers it', () => {
  const s = store(), f = fakeWindow({ storage: s });
  gate(f.w);
  f.on.click({ target: { closest: (sel) => (sel === '[data-ix-go]' ? {} : null) } });
  assert.equal(f.classes.has('ix'), false);
  assert.equal(s.m.get(SEEN_KEY), '1');
});

test('the gate: if the page script never arrives, the plain page comes back at load', () => {
  const f = fakeWindow();
  gate(f.w);
  f.won.load();
  assert.equal(f.classes.size, 0);
  const g = fakeWindow();
  gate(g.w);
  g.w.__sbHub = true; g.won.load();
  assert.deepEqual([...g.classes].sort(), ['hub', 'ix'], 'the hub keeps its classes once it runs');
});
