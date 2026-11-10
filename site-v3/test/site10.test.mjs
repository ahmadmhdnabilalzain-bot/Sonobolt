// npm test. The site upgrade of 10 November 2026 (docs/brand/SITE-10.md): the founder's credits as type with the
// "none connected" line, press-photo slots that vanish when their files are missing, the photographs' markup, the product
// line in the menus and the footer, no "Legal" label, no method words, and the hub's routine on one clock.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { render, NAV, PRODUCTS } from '../src/chrome.mjs';
import { bodyTags } from '../src/seo.mjs';
import { photo, photoInfo, press, webpSize } from '../src/photos.mjs';
import { credits, zaino, marquee, CREDITS, NONE_CONNECTED, body as aboutBody } from '../src/pages/about.mjs';
import { score, levels } from '../concepts/scenes/booth.js';
import { BEAT, BPM, kick } from '../concepts/lib/tempo.js';

const ASSETS = { css: '', nav: '', consent: '', fx: '/js/fx.js', journey: { entry: '/js/j/home.js' } };
const pages = [];
for (const f of fs.readdirSync('src/pages').filter((x) => x.endsWith('.mjs') && !x.startsWith('_'))) {
  const d = (await import(pathToFileURL(path.resolve('src/pages', f)).href)).default;
  const v = typeof d === 'function' ? d(ASSETS) : d;
  pages.push(...(Array.isArray(v) ? v : [v]));
}
const html = (p) => render(p, ASSETS);
const visible = (h) => h.replace(/<(script|style)[\s\S]*?<\/\1>/g, ' ').replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').replace(/\s+/g, ' ');
const page = (p) => pages.find((x) => x.path === p);
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'sb-press-'));
// A real WebP to stand in for a press photo: the smallest of the site's own photographs.
const SAMPLE = fs.readdirSync('assets/photos').filter((f) => f.endsWith('-480.webp')).map((f) => path.join('assets/photos', f))[0];

test('his credits are type, not logos, with the "none connected" line directly below', () => {
  const c = credits({ dir: tmp() });
  assert.doesNotMatch(c, /<img|<svg/, 'no image, mark or icon in the credits');
  for (const g of CREDITS) for (const [name] of g.items) assert.ok(c.includes(name), name);
  assert.ok(c.trim().endsWith(`<p class="small cr-no">${NONE_CONNECTED}</p>\n</div>`), 'the disclaimer closes the credits');
  for (const n of ['Panorama FM', 'Alula FM', 'MBC Group', 'Expo 2020 Dubai', 'FIFA World Cup 2022', 'MOTN Festival']) assert.ok(c.includes(n), n);
  assert.doesNotMatch(visible(html(page(''))), /Expo 2020|FIFA|Panorama|MBC/, 'never on the home page');
});

test('the credits are an editorial list, not a grid of tiles (DJAI-288)', () => {
  const c = credits({ dir: tmp() });
  for (const g of CREDITS) {
    assert.match(c, new RegExp(`<h3 class="cr-h num" id="cr-${g.id}">${g.h}</h3><ul class="cr-l">`), g.h);
    for (const [name, what, year] of g.items) {
      const row = c.match(new RegExp(`<li class="cr" data-rv style="--k:\\d+"><p class="cr-n">${name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}</p>(.*?)</li>`));
      assert.ok(row, `${name} is a row with its name first`);
      if (what) assert.ok(row[1].includes(`<p class="cr-w">${what}</p>`), `${name}: what he did`);
      if (year) assert.ok(row[1].includes(`<p class="cr-y num">${year}</p>`), `${name}: the year in Martian Mono`);
    }
  }
  const about = html(page('about'));
  assert.doesNotMatch(about, /class="(card|cr-wide|cr-t|pd-top)"|class="[^"]*\bcard\b/, 'no boxed tiles left on About');
  const m = marquee();
  assert.match(m, /^<div class="mq" aria-hidden="true">/, 'the marquee is decoration; the list is what is read');
  for (const g of CREDITS) for (const [name] of g.items) assert.equal(m.split(`<span>${name}</span>`).length - 1, 2, `${name} twice, for the loop`);
  const contact = html(page('contact')), pricing = html(page('pricing'));
  assert.doesNotMatch(contact.slice(contact.indexOf('<dl class="ct">'), contact.indexOf('</dl>')), /<svg|card/, 'contact rows carry no icon cards');
  assert.doesNotMatch(pricing, /class="card/);
});

test('photographs are never retouched: no blur patch, and the tool refuses one (DJAI-288)', () => {
  const man = JSON.parse(fs.readFileSync('assets/photos/photos.json', 'utf8'));
  for (const s of man.sources) assert.ok(!s.blur, `${s.id} lists a blur`);
  assert.match(fs.readFileSync('tools/photos.py', 'utf8'), /no retouching/);
  assert.doesNotMatch(fs.readFileSync('tools/photos.py', 'utf8'), /GaussianBlur\(radius=W/);
});

test('a missing press photo leaves no slot, no placeholder and no broken image', () => {
  const dir = tmp();
  assert.equal(press('zaino-portrait', 'x', { dir }), '');
  assert.match(zaino({ dir }), /^<div class="zn">/, 'the section without its photo column');
  assert.doesNotMatch(credits({ dir }), /cr-with|cr-ph/);
  const about = aboutBody({ dir });
  assert.doesNotMatch(about, /zaino-portrait|zaino-expo2020|<img[^>]*src=""/);
  assert.doesNotMatch(visible(about), /placeholder|photo (here|coming)|portrait|TBD|TODO|lorem/i);
  fs.writeFileSync(path.join(dir, 'zaino-portrait.webp'), 'not a webp');
  assert.equal(press('zaino-portrait', 'x', { dir }), '', 'an unreadable file is treated as missing');
});

test('a press photo that is there drops into its slot, sized, lazy and described', () => {
  const dir = tmp();
  fs.copyFileSync(SAMPLE, path.join(dir, 'zaino-portrait.webp'));
  fs.copyFileSync(SAMPLE, path.join(dir, 'zaino-expo2020.webp'));
  const { w, h } = webpSize(fs.readFileSync(SAMPLE));
  const z = zaino({ dir });
  assert.match(z, /^<div class="zn zn-with">/);
  assert.ok(z.includes(`<img src="/assets/press/zaino-portrait.webp" width="${w}" height="${h}" alt="Ahmad Al Zain, DJ Zaino" decoding="async" loading="lazy" data-fade>`));
  assert.match(credits({ dir }), /<li class="cr cr-with" data-rv style="--k:0"><p class="cr-n">Expo 2020 Dubai<\/p>[\s\S]*?<picture class="ph press cr-ph"><img src="\/assets\/press\/zaino-expo2020\.webp"[^>]*alt="DJ Zaino on stage at Expo 2020 Dubai"/);
});

test('the photographs: AVIF then WebP at every width, sized, the first fetched first and the rest lazy', () => {
  const man = JSON.parse(fs.readFileSync('assets/photos/photos.json', 'utf8'));
  for (const s of man.sources) {
    assert.ok(photoInfo(s.id), `${s.id} has all its files`);
    for (const k of ['page', 'author', 'licence', 'alt']) assert.ok(s[k], `${s.id}.${k}`);
    assert.match(fs.readFileSync('assets/photos/CREDITS.md', 'utf8'), new RegExp(s.page.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')));
  }
  const lazy = photo('crowd'), eager = photo('decks', { eager: true, alt: '' });
  assert.match(lazy, /<source type="image\/avif" srcset="[^"]*crowd-480\.avif 480w[^"]*crowd-2400\.avif 2400w"/);
  assert.match(lazy, /<img src="\/assets\/photos\/crowd-960\.webp" width="960" height="\d+" alt="[^"]+" decoding="async" loading="lazy" data-fade>/);
  assert.match(eager, /fetchpriority="high"/);
  assert.doesNotMatch(eager, /loading="lazy"|data-fade/);
  assert.equal(photo('nothing-here'), '');
  assert.equal(photo('decks', { dir: tmp() }), '', 'missing files: no slot');
  for (const p of ['about', 'pricing', 'questions', 'contact']) {
    const h = html(page(p));
    assert.match(h.slice(0, h.indexOf('</head>')), /<link rel="preload" as="image" type="image\/avif" imagesrcset=/, `${p} fetches its stage photo with the HTML`);
    assert.equal((h.match(/fetchpriority="high"/g) || []).length, 2, `${p}: the preload and its one stage photo`);
  }
});

test('the product line: the mix is a link, the coming products are named and never linked, Pricing stays its own tab', () => {
  for (const lang of ['en', 'ar']) {
    const [mix, ...soon] = PRODUCTS[lang];
    assert.equal(mix[2], '/create/');
    for (const s of soon) assert.equal(s[2], null);
    assert.ok(!NAV[lang].products.some(([, , h]) => h === '/pricing/'), 'Pricing is not a product');
  }
  for (const p of [page('pricing'), page('ar/terms')]) {
    const h = html(p), ft = h.slice(h.indexOf('<footer'));
    for (const n of ['Sonobolt Studio', 'Sonobolt Visuals']) {
      assert.ok(h.includes(n), n);
      assert.doesNotMatch(h, new RegExp(`<a [^>]*>(<[^>]+>)*${n}`), `${n} is not a link`);
    }
    assert.match(h, /<a class="tab" href="\/pricing\/"/, 'Pricing tab');
    assert.match(ft, /Coming soon|قريباً/);
    assert.match(ft, p.lang === 'ar' ? /<h2>السياسات<\/h2>/ : /<h2>Policies<\/h2>/);
  }
  const ld = JSON.parse(bodyTags(page('pricing')).match(/ld\+json">([\s\S]*?)<\/script>/)[1]);
  const services = ld['@graph'].filter((n) => n['@type'] === 'Service');
  assert.deepEqual(services.map((s) => s.name), ['Sonobolt Mix'], 'structured data names only the product on sale');
});

test('no page labels anything "Legal" (DJAI-279); the documents keep their own titles', () => {
  for (const p of pages) {
    const h = html(p), chrome = h.slice(0, h.indexOf('<main')) + h.slice(h.indexOf('</main>'));
    assert.doesNotMatch(visible(chrome), /\bLegal\b|الشؤون القانونية/, `${p.path}: chrome`);
  }
  assert.doesNotMatch(visible(html(page(''))), /Contact and legal/);
  assert.match(visible(html(page('terms'))), /Terms of Service/);
});

test('no method words in what a visitor reads (DJAI-272): outcomes only', () => {
  const METHOD = /\b(algorithms?|neural|machine learning|artificial intelligence|AI|beat-?match\w*|time-?stretch\w*|stem separation|separat\w+ (vocals|stems)|models?|BPM matching|tempo (is|gets) (matched|changed))\b/;
  for (const p of pages.filter((x) => !x.legal)) assert.doesNotMatch(visible(html(p)), METHOD, p.path);
  const home = html(page(''));
  const intro = home.slice(home.indexOf('<div class="ix-l"'), home.indexOf('<div class="jr-stage"'));
  assert.match(intro, /<p class="ix-cap" aria-hidden="true">Two songs\. One mix\.<\/p>/);
  assert.doesNotMatch(visible(intro), /BPM|\d+\.\d/, 'the intro states no tempo');
  assert.match(visible(home), /Sonobolt makes the handover\./);
});

test('the inner pages: one stage each, an instrument tied to a scene, sections that land, the motion script deferred', () => {
  const MOTIF = { about: 'driver', pricing: 'range', questions: 'lock', contact: 'meter', terms: 'line', 'ar/terms': 'line', 404: 'line' };
  for (const [p, m] of Object.entries(MOTIF)) {
    const h = html(page(p));
    assert.equal((h.match(/<div class="stg[ "]/g) || []).length, 1, p);
    assert.match(h, new RegExp(`<canvas class="motif" data-motif="${m}"></canvas>`), p);
    assert.match(h, /<script type="module" src="\/js\/fx\.js"><\/script>/, `${p} loads the motion module`);
    assert.match(h, /<div class="amb" aria-hidden="true">/, `${p} has the two lights`);
  }
  assert.doesNotMatch(html(page('')), /src="\/js\/fx\.js"|class="amb"/, 'the home page has its own world');
  assert.match(html(page('ar/terms')), /<nav class="toc" aria-label="المحتويات">/, 'the Arabic documents get the same contents rail');
});

test('the hub plays a written routine on one clock: moves land on the grid, nothing random', () => {
  assert.equal(BPM, 124);
  assert.deepEqual(score(12.3), score(12.3), 'the same moment twice is the same picture');
  assert.equal(kick(0), 1);
  assert.ok(kick(BEAT * 0.99) < 0.01, 'the kick has died away before the next beat');
  // A 16-bar handover from A to B: the crossfader starts on A and lands on B on bar 8, beat 3 (beat 30 of the phrase).
  const at = (beat) => score(beat * BEAT + 1e-6);
  assert.equal(at(0).xf, -1);
  assert.equal(at(30).xf, 1);
  assert.equal(at(18).xf > -1 && at(18).xf < 0, true, 'gliding towards the middle on bars 5 and 6');
  // The bass swap lands on the downbeat of bar 7 (beat 24) and is done half a beat later.
  assert.ok(at(23.9).low[0] === 0); assert.equal(at(24.5).low[0], -1);
  assert.equal(at(23.9).low[1], -1); assert.equal(at(24.5).low[1], 0);
  // The filter sweep opens over the phrase, and the incoming fader rises on bar 3 (beats 8 to 10).
  assert.ok(at(4).hi[1] <= -0.99 && at(18).hi[1] > -0.6 && at(31.9).hi[1] > -0.02);
  assert.ok(at(8).fader[1] < 1e-9); assert.ok(Math.abs(at(10).fader[1] - 0.84) < 1e-9);
  // Then mirrored: B hands back to A.
  assert.equal(at(32 + 30).xf, -1);
  // Levels follow the beat: higher on it than just before the next.
  const t = 20 * BEAT; const [on] = levels(score(t), t), [off] = levels(score(t + BEAT * 0.9), t + BEAT * 0.9);
  assert.ok(on > off);
});
