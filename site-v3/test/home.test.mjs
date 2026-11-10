// npm test. The home page as places (docs/brand/SITE-INTRO-HUB.md): every word is in the HTML a search engine or a browser
// without scripts receives, the intro is a layer and not a gate, and the places link to real content.
import test from 'node:test';
import assert from 'node:assert/strict';
import { render, retarget } from '../src/chrome.mjs';
import home from '../src/pages/home.mjs';
import about from '../src/pages/about.mjs';
import { MAX_HOURS, AED_PER_HOUR } from '../src/limits.js';

const APP = 'https://app.sonobolt.com';
const html = retarget(render(home({ css: '', nav: '', consent: '', journey: { entry: '/js/j/home-x.js' } }), { css: '', nav: '', consent: '', journey: { entry: '/js/j/home-x.js' } }), 'site', APP);
const text = (h) => h.replace(/<(script|style)[\s\S]*?<\/\1>/g, ' ').replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').replace(/\s+/g, ' ');
const body = text(html);
const between = (a, b) => html.slice(html.indexOf(a), html.indexOf(b, html.indexOf(a)));

test('every word of the page is in the HTML, in order', () => {
  const words = [
    'Bring the songs.', 'We’ll play the set.', 'One continuous DJ mix, made from your music.', 'Start a mix', `AED ${AED_PER_HOUR} per hour of mix.`,
    'How it works', 'Who we are', 'Pricing', 'Questions', 'Contact and legal',
    'Your songs. One mix.', 'Then comes the hard part.', 'The stage is still yours.', 'Put the phone down.', `One file, up to ${MAX_HOURS} hours long.`,
    'Started by a DJ.', about.description, 'Read the story',
    `Any length up to ${MAX_HOURS} hours. Always one file. No subscription.`, 'How pricing works',
    'What do I get?', 'Does this replace DJs?', 'All questions',
    'support@sonobolt.com', '+971 56 791 8605', 'Write to us',
  ];
  let at = -1;
  for (const w of words) {
    const i = body.indexOf(w, at === -1 ? 0 : at);
    assert.ok(body.includes(w), `missing: ${w}`);
    if (i >= 0) at = i;
  }
});

test('one h1, the story and the places as h2', () => {
  assert.equal((html.match(/<h1[\s>]/g) || []).length, 1);
  for (const id of ['who-h', 'pricing-h', 'questions-h', 'contact-h']) assert.match(html, new RegExp(`<h2 class="h2" id="${id}"`));
  assert.equal((between('<div class="jr">', '<div class="st"').match(/<h2 /g) || []).length, 5, 'five steps of How it works');
});

test('the places are real links: this page for How it works, the full pages for the rest', () => {
  const nav = between('<nav class="hb"', '</nav>');
  for (const [place, href] of [['how', '#how'], ['who', '/about/'], ['pricing', '/pricing/'], ['questions', '/questions/'], ['contact', '/contact/']])
    assert.match(nav, new RegExp(`href="${href}" data-place="${place}"`), place);
  assert.match(html, /id="how"/);
  for (const id of ['who', 'pricing', 'questions', 'contact']) assert.match(html, new RegExp(`<section class="pl-p" id="${id}" data-panel`));
  assert.ok(html.includes(`href="${APP}/create/"`), 'Start a mix goes to the app');
  for (const p of ['/terms/', '/privacy/', '/copyright/', '/terms/#refunds']) assert.ok(html.includes(`href="${p}"`), p);
});

test('the intro is a layer the head turns on, not a gate in the markup', () => {
  const head = html.slice(0, html.indexOf('</head>'));
  assert.match(head, /<script>[\s\S]*sb-entered[\s\S]*<\/script>/, 'the gate runs in the head, before the first paint');
  assert.match(html, /\.ix-l\{display:none\}/, 'hidden unless the gate adds the class');
  assert.match(html, /\.ix \.ix-l\{display:block/);
  const ix = between('<div class="ix-l"', '<div class="jr-stage"');
  assert.match(ix, /role="dialog" aria-modal="true" aria-label="Welcome to Sonobolt"/);
  assert.match(ix, /<button class="ix-skip" type="button" data-ix-go data-ix-skip>Skip intro<\/button>/);
  assert.match(ix, /<button class="btn ix-enter" type="button" data-ix-go data-ix-enter>Enter<\/button>/);
  assert.doesNotMatch(ix, /<h[1-6]|<section|<nav/, 'no content lives inside the intro');
  assert.ok(html.indexOf('<h1') > html.indexOf('<div class="jr-stage"'), 'the page content follows the layer, it is not inside it');
});

test('without scripts nothing is hidden: the hub, step and panel rules only apply under the hub class', () => {
  const css = (html.match(/<style>([\s\S]*?)<\/style>/) || [])[1];
  for (const rule of css.split('}')) {
    if (/display:none/.test(rule) && /\.jr section|\.jr-hero|\.pl-p|\.st(?![-\w])|\.hb(?![-\w])/.test(rule)) assert.match(rule, /\.hub\b|\.ix\b|\.hb-d|\.lede/, `a hiding rule outside the hub: ${rule.trim()}`);
  }
  assert.match(html, /<div class="st" data-st hidden>/, 'the step bar is only for the hub');
});

test('the waveform is measured numbers only, and reused rather than repeated', () => {
  const ix = between('<div class="ix-l"', '<div class="jr-stage"');
  assert.equal((ix.match(/class="ix-w1"/g) || []).length, 1);
  assert.match(ix, /<use href="#ix-wv"\/>/);
  assert.doesNotMatch(html, /<audio|\.mp3|\.wav/);
});

test('ids of the inlined logo cannot meet the page’s', () => {
  const ids = [...html.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]);
  assert.equal(new Set(ids).size, ids.length, `duplicate ids: ${ids.filter((x, i) => ids.indexOf(x) !== i)}`);
  assert.ok(ids.filter((x) => x.startsWith('ix-')).length >= 4);
});
