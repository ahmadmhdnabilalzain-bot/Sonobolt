// Search metadata (src/seo.mjs) and the site checklist (DJAI-271): every marketing page has a short, unique title and
// description, an absolute canonical, language alternates that point both ways, structured data that parses, a share
// card, alt text on every image and one h1; the sitemap and robots.txt; the 404 and thank-you pages stay out of search.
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
    assert.match(h, new RegExp(`rel="canonical" href="https://sonobolt.com/${p.path ? p.path + '/' : ''}"`));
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

test('the 404 and thank-you pages are never indexed, and nothing points crawlers at them', () => {
  for (const k of ['404', 'contact/thanks']) {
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

test('with sonobolt.ae (DJAI-247): each domain is its own canonical, .ae is the UAE version, .com the default', async () => {
  const { execFileSync } = await import('node:child_process');
  const probe = `import('./src/seo.mjs').then(({ headTags, sitemap, robots }) => { const p = { path: 'terms', alt: '/ar/terms/' };
    console.log(JSON.stringify({ head: headTags(p), map: sitemap([p]), robots: robots('') })); })`;
  const run = (origin) => JSON.parse(execFileSync(process.execPath, ['--input-type=module', '-e', probe], { env: { ...process.env, SONOBOLT_SITE_ORIGIN: origin, SONOBOLT_UAE_ORIGIN: 'https://sonobolt.ae' }, encoding: 'utf8' }));
  const com = run('https://sonobolt.com'), ae = run('https://sonobolt.ae');
  assert.match(com.head, /rel="canonical" href="https:\/\/sonobolt\.com\/terms\/"/);
  assert.match(ae.head, /rel="canonical" href="https:\/\/sonobolt\.ae\/terms\/"/);
  for (const h of [com.head, ae.head]) {
    for (const [l, u] of [['en', 'https://sonobolt.com/terms/'], ['ar', 'https://sonobolt.com/ar/terms/'], ['en-AE', 'https://sonobolt.ae/terms/'], ['ar-AE', 'https://sonobolt.ae/ar/terms/'], ['x-default', 'https://sonobolt.com/terms/']]) {
      assert.ok(h.includes(`hreflang="${l}" href="${u}"`), `${l} in ${h}`);
    }
  }
  assert.match(ae.map, /<loc>https:\/\/sonobolt\.ae\/terms\/<\/loc>/);
  assert.match(ae.robots, /Sitemap: https:\/\/sonobolt\.ae\/sitemap\.xml/);
});
