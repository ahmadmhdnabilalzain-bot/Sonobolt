// Search metadata (src/seo.mjs) and the site checklist (DJAI-271): every marketing page has a short, unique title and
// description, an absolute canonical, language alternates that point both ways, structured data that parses, a share
// card, alt text on every image and one h1; the sitemap and robots.txt; the 404 page stays out of search, and the contact page has no form that cannot send.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { HEAD, check, headTags, bodyTags, sitemap, robots, meta } from '../src/seo.mjs';
import { render } from '../src/chrome.mjs';

// Every marketing page, as the build loads them (the home page with a stand-in for its bundled scenes).
const ASSETS = { css: '', nav: '', consent: '', journey: { entry: '/js/j/home.js' } };
const pages = [];
for (const f of fs.readdirSync('src/pages').filter((x) => x.endsWith('.mjs') && !x.startsWith('_'))) {
  const d = (await import(pathToFileURL(path.resolve('src/pages', f)).href)).default;
  const v = typeof d === 'function' ? d(ASSETS) : d;
  pages.push(...(Array.isArray(v) ? v : [v]));
}
const html = (p) => render(p, ASSETS);

test('titles at most 60 characters, descriptions 110 to 160, none repeated', () => {
  check(pages);
  assert.throws(() => check([{ path: 'x', title: 'a'.repeat(61), description: 'b'.repeat(120) }]), /title is 61/);
  assert.throws(() => check([{ path: 'x', title: 'a', description: 'b'.repeat(120) }, { path: 'y', title: 'a', description: 'c'.repeat(120) }]), /same title/);
});

test('every marketing page has its metadata in one place', () => {
  for (const p of pages) assert.ok(HEAD[p.path || ''], `HEAD['${p.path}'] is missing`);
});

test('canonical is absolute, alternates are absolute and reciprocal, structured data parses', () => {
  const alt = (p) => [...headTags(p).matchAll(/hreflang="([^"]+)" href="([^"]+)"/g)].map((m) => [m[1], m[2]]);
  for (const p of pages) {
    const h = headTags(p);
    if (meta(p).noindex) { assert.match(h, /name="robots" content="noindex"/); continue; }
    const domain = p.lang === 'ar' ? 'https://sonobolt.ae' : 'https://sonobolt.com';          // DJAI-247: Arabic on .ae
    assert.ok(h.includes(`rel="canonical" href="${domain}/${p.path ? p.path + '/' : ''}"`), `canonical of ${p.path}`);
    const ld = JSON.parse(bodyTags(p).match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1]);
    assert.ok(ld['@graph'].some((n) => n['@type'] === 'Organization' && n.legalName === 'quotesdone technologies'));
    for (const [, u] of alt(p)) assert.match(u, /^https:\/\//);
    if (p.alt) {
      const other = pages.find((q) => `/${q.path}/` === p.alt);
      assert.deepEqual(alt(other).map(([l]) => l).sort(), alt(p).map(([l]) => l).sort(), `alternates of ${p.path} and ${other.path}`);
    }
  }
});

test('the questions page carries every question as FAQPage data, as plain text', () => {
  const q = pages.find((p) => p.path === 'questions');
  const ld = JSON.parse(bodyTags(q).match(/ld\+json">([\s\S]*?)<\/script>/)[1]);
  const faq = ld['@graph'].find((n) => n['@type'] === 'FAQPage');
  assert.equal(faq.mainEntity.length, q.faq.length);
  for (const e of faq.mainEntity) assert.ok(!/[<>]/.test(e.acceptedAnswer.text), e.name);
});

test('the sitemap lists the indexable pages only, and robots.txt names it', () => {
  const xml = sitemap(pages);
  assert.ok(!xml.includes('/404/'));
  assert.equal((xml.match(/<url>/g) || []).length, pages.filter((p) => !meta(p).noindex).length);
  assert.match(robots('User-agent: *\n'), /\nSitemap: https:\/\/sonobolt\.com\/sitemap\.xml\n$/);
});

test('every page has its title, description, share card and image text in the HTML itself', () => {
  for (const p of pages) {
    const h = html(p), m = meta(p);
    assert.equal(h.match(/<title>([^<]*)<\/title>/)[1], m.title, p.path);
    assert.ok(h.includes(`<meta name="description" content="${m.description}">`), p.path);
    assert.match(h, /<meta property="og:image" content="https:\/\/sonobolt\.com\/assets\/og\.png">/);
    assert.match(h, /<meta name="twitter:card" content="summary_large_image">/);
    assert.equal((h.match(/<h1[\s>]/g) || []).length, 1, `one h1 on ${p.path}`);
    for (const img of h.match(/<img\b[^>]*>/g) || []) assert.match(img, /\salt="[^"]*"/, `alt on ${img} (${p.path})`);
  }
});

test('the contact page offers email and phone, clickable, and no form (nothing would send it)', () => {
  const h = html(pages.find((p) => p.path === 'contact'));
  assert.ok(!/<form\b/.test(h) && h.includes('href="mailto:support@sonobolt.com"') && h.includes('href="tel:+971567918605"'));
});

test('the 404 page is never indexed, and nothing points crawlers at it', () => {
  for (const k of ['404']) {
    const p = pages.find((q) => q.path === k);
    assert.match(html(p), /<meta name="robots" content="noindex">/);
    assert.ok(!html(p).includes('rel="canonical"'));
    assert.ok(!sitemap(pages).includes(`/${k}/`));
  }
});

test('the phone menu button is labelled in the page language, both ways', () => {
  const ar = html(pages.find((p) => p.path === 'ar/terms'));
  assert.match(ar, /class="burger" aria-label="فتح القائمة" data-open="فتح القائمة" data-close="إغلاق القائمة"/);
});

test('both domains serve one build and never compete: English canonical on .com, Arabic on .ae, alternates both ways', () => {
  const en = headTags(pages.find((p) => p.path === 'terms')), ar = headTags(pages.find((p) => p.path === 'ar/terms'));
  for (const h of [en, ar]) {
    for (const [l, u] of [['en', 'https://sonobolt.com/terms/'], ['ar', 'https://sonobolt.ae/ar/terms/'], ['x-default', 'https://sonobolt.com/terms/']]) {
      assert.ok(h.includes(`hreflang="${l}" href="${u}"`), `${l} in ${h}`);
    }
  }
  assert.match(ar, /rel="canonical" href="https:\/\/sonobolt\.ae\/ar\/terms\/"/);
  const xml = sitemap(pages);
  assert.ok(xml.includes('<loc>https://sonobolt.ae/ar/terms/</loc>') && xml.includes('<loc>https://sonobolt.com/pricing/</loc>'));
  assert.ok(!xml.includes('<loc>https://sonobolt.com/ar/') && !xml.includes('<loc>https://sonobolt.ae/pricing/'), 'each page once, at its canonical address');
});
