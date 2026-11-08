// Builds site-v3/dist: a static site, no framework. Node 20+, esbuild. `node build.mjs [--serve PORT]`.
import { build, transform } from 'esbuild';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { gzipSync } from 'node:zlib';
import { pathToFileURL } from 'node:url';
import { render } from './src/chrome.mjs';

const DIST = 'dist';
fs.rmSync(DIST, { recursive: true, force: true });
fs.mkdirSync(DIST, { recursive: true });

// Bundles for the interactive pages: create a mix, my mixes, forms.
await build({
  entryPoints: { create: 'src/create/app.js', mixes: 'src/pages-js/mixes.js', forms: 'src/pages-js/forms.js' },
  bundle: true, splitting: true, format: 'esm', minify: true, outdir: path.join(DIST, 'js'),
  chunkNames: '[name]-[hash]', target: 'es2021', legalComments: 'none', logLevel: 'warning',
});
// The home page's scenes (concepts/journey.js): split so each scene, and each measured array it reads, is its own chunk.
// 'mix:<name>' resolves to one array of concepts/data/mix.js, decoded at load; 'mix:spec40' is the 40 bands Desk's analyser shows.
const MIX = await import(pathToFileURL(path.resolve('concepts/data/mix.js')).href);
const spec40 = (() => { const a = Buffer.from(MIX.spec, 'base64'), nb = MIX.META.specBands, m = a.length / nb | 0, o = Buffer.alloc(m * 40); for (let i = 0; i < m; i++) for (let c = 0; c < 40; c++) o[i * 40 + c] = a[i * nb + Math.round(c * (nb - 1) / 39)]; return o.toString('base64'); })();
const mix = { name: 'mix', setup(b) {
  b.onResolve({ filter: /^mix:/ }, (a) => ({ path: a.path.slice(4), namespace: 'mix' }));
  b.onLoad({ filter: /.*/, namespace: 'mix' }, (a) => {
    const v = a.path === 'spec40' ? spec40 : MIX[a.path];
    if (v == null) throw new Error('no measured array ' + a.path);
    return { loader: 'js', contents: a.path === 'META' ? `export default ${JSON.stringify(v)};` : `export default Uint8Array.from(atob(${JSON.stringify(v)}), (c) => c.charCodeAt(0));` };
  });
} };
const jr = await build({
  entryPoints: { home: 'concepts/journey.js' }, bundle: true, splitting: true, format: 'esm', minify: true, outdir: path.join(DIST, 'js', 'j'),
  entryNames: '[name]-[hash]', chunkNames: '[name]-[hash]', target: 'es2021', legalComments: 'none', logLevel: 'warning', metafile: true, plugins: [mix],
});
// No module preloads: on a slow line they took bandwidth from the words and the hero still (Lighthouse mobile LCP 2.2 s with, 1.3 s without).
const outs = jr.metafile.outputs, url = (f) => '/' + path.relative(DIST, f).split(path.sep).join('/');
const journey = { entry: url(Object.keys(outs).find((f) => outs[f].entryPoint === 'concepts/journey.js')) };
for (const f of Object.keys(outs)) console.log('journey', url(f), fs.statSync(f).size, 'gz', gzipSync(fs.readFileSync(f)).length);

const nav = (await transform(fs.readFileSync('src/nav.js', 'utf8'), { minify: true, target: 'es2019' })).code.trim();
const css = (await transform(fs.readFileSync('src/css/site.css', 'utf8'), { loader: 'css', minify: true })).code.trim();
const assets = { nav, css, journey, consent: '' };

fs.cpSync('assets', path.join(DIST, 'assets'), { recursive: true });
fs.copyFileSync('src/_headers', path.join(DIST, '_headers'));
fs.copyFileSync('src/robots.txt', path.join(DIST, 'robots.txt'));

const pagesDir = 'src/pages';
const files = fs.readdirSync(pagesDir).filter((f) => f.endsWith('.mjs') && !f.startsWith('_'));
const all = [];
for (const f of files) {
  const mod = await import(pathToFileURL(path.resolve(pagesDir, f)).href);
  const def = typeof mod.default === 'function' ? mod.default(assets) : mod.default;
  all.push(...(Array.isArray(def) ? def : [def]));
}

// PostHog (CODE-CHANGES B11, B12): only with a project key at build time. Without one, no banner, no script, nothing of PostHog on any page.
// The consent is stored with the Privacy Policy version, so a new version asks again. Events are sent only from the site's own pages.
const PH_KEY = process.env.SONOBOLT_POSTHOG_KEY || '', PH_HOST = process.env.SONOBOLT_POSTHOG_HOST || '';
if (PH_KEY) {
  if (!/^phc_[A-Za-z0-9]+$/.test(PH_KEY)) throw new Error('SONOBOLT_POSTHOG_KEY must look like phc_...');
  if (!/^https:\/\/(eu|us)\.i\.posthog\.com$/.test(PH_HOST)) throw new Error('SONOBOLT_POSTHOG_HOST must be https://eu.i.posthog.com or https://us.i.posthog.com, the region the DPA names');
  const v = (fs.readFileSync('src/legal/PRIVACY.md', 'utf8').match(/^Version (\S+?)\.?\s/m) || [])[1];
  if (!v) throw new Error('no Version line in src/legal/PRIVACY.md');
  const pages = all.map((p) => (p.path ? `/${p.path}/` : '/')).filter((p) => p !== '/404/');
  const cz = JSON.stringify({ key: PH_KEY, host: PH_HOST, v, pages }).replace(/</g, '\\u003c');
  const src = fs.readFileSync('src/consent.js', 'utf8').replace(/__CZ__/g, () => cz);
  const out = await build({ stdin: { contents: src, resolveDir: 'src', loader: 'js' }, bundle: true, write: false, format: 'iife', minify: true, target: 'es2019', legalComments: 'none', logLevel: 'warning' });
  assets.consent = out.outputFiles[0].text.trim();
}
console.log('posthog', PH_KEY ? `on, ${PH_HOST}` : 'off (no key)');

for (const p of all) {
  const html = render(p, assets);
  // Nothing in square brackets ever reaches a visitor.
  const brackets = html.replace(/<(script|style)[\s\S]*?<\/\1>/g, '').match(/\[[A-Z][A-Z :]{3,}\]/g);
  if (brackets) throw new Error(`placeholder in ${p.path}: ${brackets.join(' ')}`);
  const banned = html.replace(/<(script|style)[\s\S]*?<\/\1>/g, '').match(/\b(seamless|magic|journey|stems?)\b/gi);
  if (banned && !p.legal) throw new Error(`banned word in ${p.path}: ${banned.join(' ')}`);
  // Drafting notes never reach a reader (CODE-CHANGES B4). md() strips them; this catches any other route.
  const visible = html.replace(/<(script|style)[\s\S]*?<\/\1>/g, '');
  if (/<!--|&lt;!--/.test(visible)) throw new Error(`HTML comment in ${p.path}`);
  if (!PH_KEY && /posthog/i.test(visible.replace(/<main[\s\S]*?<\/main>/, ''))) throw new Error(`PostHog outside the page text in ${p.path} without a key`);
  const out = path.join(DIST, p.path, 'index.html');
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, html);
}
fs.copyFileSync(path.join(DIST, '404', 'index.html'), path.join(DIST, '404.html'));

console.log('pages', files.length);

const i = process.argv.indexOf('--serve');
if (i > 0) {
  const port = +process.argv[i + 1] || 4320;
  const types = { '.html': 'text/html; charset=utf-8', '.json': 'application/json', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.jpg': 'image/jpeg', '.woff2': 'font/woff2', '.png': 'image/png', '.txt': 'text/plain' };
  http.createServer((req, res) => {
    let p = decodeURIComponent(req.url.split('?')[0]);
    if (p.endsWith('/')) p += 'index.html';
    let f = path.join(DIST, path.normalize(p));
    if (!fs.existsSync(f) && fs.existsSync(f + '/index.html')) f += '/index.html';
    fs.readFile(f, (e, d) => {
      if (e) { res.writeHead(404, { 'content-type': types['.html'] }); res.end(fs.readFileSync(path.join(DIST, '404.html'))); return; }
      const ext = path.extname(f);
      const accept = String(req.headers['accept-encoding'] || '');
      const zip = accept.includes('gzip') && !['.woff2', '.webp', '.jpg', '.png'].includes(ext);
      res.writeHead(200, { 'content-type': types[ext] || 'application/octet-stream', 'cache-control': 'no-store', ...(zip ? { 'content-encoding': 'gzip' } : {}) });
      res.end(zip ? gzipSync(d) : d);
    });
  }).listen(port, () => console.log(`http://localhost:${port}/`));
}
