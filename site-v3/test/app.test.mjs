// The app's own pages (src/app, built by `node build.mjs --app` into the app's static/site/): English and Arabic say the
// same things, and every built page can run under the app's CSP, which allows only the page's own inline scripts by hash.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import * as copy from '../src/app/copy.mjs';

const OUT = path.resolve('../src/djai/lean/web/static/site');
const shape = (v) => (Array.isArray(v) ? v.map(shape) : typeof v === 'function' ? 'fn' : typeof v);

test('every English string has an Arabic one of the same kind, and the other way round', () => {
  for (const [group, { en, ar }] of Object.entries(copy)) {
    assert.deepEqual(Object.keys(ar).sort(), Object.keys(en).sort(), `keys of ${group}`);
    for (const k of Object.keys(en)) assert.deepEqual(shape(ar[k]), shape(en[k]), `${group}.${k}`);
  }
});

const pages = ['sign-up', 'sign-in', 'create', 'my-mixes', 'account'].flatMap((n) => [n, `ar/${n}`]);
for (const p of pages) {
  test(`built page ${p} runs under the app's CSP and points the right way`, () => {
    const file = path.join(OUT, p, 'index.html');
    assert.ok(fs.existsSync(file), `${file} is missing: run node build.mjs --app and commit the result`);
    const html = fs.readFileSync(file, 'utf8');
    const all = [...html.matchAll(/<script([^>]*)>([\s\S]*?)<\/script>/g)];
    // The living canvas: exactly one self-hosted module from /assets/w/ (script-src 'self'), empty, and the file must exist.
    const mods = all.filter(([, attrs]) => attrs);
    assert.equal(mods.length, 1, 'one module, the world');
    const src = /^ type="module" src="(\/assets\/w\/world-[A-Z0-9]+\.js)"$/.exec(mods[0][1]);
    assert.ok(src && mods[0][2] === '', `the world module tag: ${mods[0][1]}`);
    assert.ok(fs.existsSync(path.join(OUT, src[1].slice(1))), `${src[1]} is built`);
    const scripts = all.filter(([, attrs]) => !attrs);
    assert.equal(scripts.length, 2, 'the menu script and the page script, nothing else inline');
    for (const [, attrs, body] of scripts) {
      assert.equal(attrs, '', 'a plain inline script: the CSP hashes it, and a src or type would not match');
      assert.ok(!body.includes('{{SITE_URL}}'), 'the server fills the token in, which would change the hash');
    }
    assert.ok(!/\son[a-z]+="/.test(html.replace(/<script[\s\S]*?<\/script>/g, '')), 'no inline event handler');
    assert.match(html, p.startsWith('ar/') ? /<html lang="ar" dir="rtl">/ : /<html lang="en-GB" dir="ltr">/);
    assert.ok(!/href="\/(pricing|questions|about|terms|privacy|copyright|contact)\//.test(html), 'a marketing page is linked by the token, not by a path of this host');
    assert.ok(html.includes('{{SITE_URL}}/pricing/'));
    assert.ok(!/Under development|قيد التطوير/.test(html), 'no "under development" mark on the app pages (SONOBOLT_DEV_MARK=1 adds it to a preview build)');
    assert.ok(!/posthog|data-cz/i.test(html), 'no analytics on the pages that carry a customer\'s files and name');
  });
}
