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

// Bundles. Engine is split out and lazy, so it never blocks the words.
await build({
  entryPoints: { home: 'src/home/entry.js', rest: 'src/home/rest.js', create: 'src/create/app.js', mixes: 'src/pages-js/mixes.js', forms: 'src/pages-js/forms.js', speedcheck: 'speedcheck/speedcheck.js' },
  bundle: true, splitting: true, format: 'esm', minify: true, outdir: path.join(DIST, 'js'),
  chunkNames: '[name]-[hash]', target: 'es2021', legalComments: 'none', logLevel: 'warning',
});
const nav = (await transform(fs.readFileSync('src/nav.js', 'utf8'), { minify: true, target: 'es2019' })).code.trim();
const css = (await transform(fs.readFileSync('src/css/site.css', 'utf8'), { loader: 'css', minify: true })).code.trim();
const assets = { nav, css };

fs.cpSync('assets', path.join(DIST, 'assets'), { recursive: true });
fs.copyFileSync('src/_headers', path.join(DIST, '_headers'));
fs.copyFileSync('src/robots.txt', path.join(DIST, 'robots.txt'));

const pagesDir = 'src/pages';
const files = fs.readdirSync(pagesDir).filter((f) => f.endsWith('.mjs') && !f.startsWith('_'));
for (const f of files) {
  const mod = await import(pathToFileURL(path.resolve(pagesDir, f)).href);
  const pages = Array.isArray(mod.default) ? mod.default : [mod.default];
  for (const p of pages) {
    const html = render(p, assets);
    // Nothing in square brackets ever reaches a visitor.
    const brackets = html.replace(/<(script|style)[\s\S]*?<\/\1>/g, '').match(/\[[A-Z][A-Z :]{3,}\]/g);
    if (brackets) throw new Error(`placeholder in ${p.path}: ${brackets.join(' ')}`);
    const banned = html.replace(/<(script|style)[\s\S]*?<\/\1>/g, '').match(/\b(seamless|magic|journey|stems?)\b/gi);
    if (banned && !p.legal) throw new Error(`banned word in ${p.path}: ${banned.join(' ')}`);
    const out = path.join(DIST, p.path, 'index.html');
    fs.mkdirSync(path.dirname(out), { recursive: true });
    fs.writeFileSync(out, html);
  }
}
fs.copyFileSync(path.join(DIST, '404', 'index.html'), path.join(DIST, '404.html'));

// The budget, checked at every build. Fails the build where the brief says CI fails it.
const gz = (b) => gzipSync(b, { level: 9 }).length;
const home = fs.readFileSync(path.join(DIST, 'index.html'));
const inlineJs = [...home.toString().matchAll(/<script(?![^>]*src)[^>]*>([\s\S]*?)<\/script>/g)].map((m) => m[1]).join('');
const jsDir = path.join(DIST, 'js');
const chunks = fs.readdirSync(jsDir);
const homeEntry = fs.readFileSync(path.join(jsDir, 'home.js'));
const reach = new Set(['home.js']);
const walk = (n) => {
  const src = fs.readFileSync(path.join(jsDir, n), 'utf8');
  for (const m of src.matchAll(/["'`]\.\/([\w.-]+\.js)["'`]/g)) if (!reach.has(m[1]) && chunks.includes(m[1])) { reach.add(m[1]); walk(m[1]); }
};
walk('home.js');
const engineGz = [...reach].reduce((a, n) => a + gz(fs.readFileSync(path.join(jsDir, n))), 0);
const fontG = fs.statSync('assets/fonts/host-grotesk.woff2').size, fontM = fs.statSync('assets/fonts/martian-mono.woff2').size;
const firstView = gz(home) + fontG;
const report = { homeHtmlGz: gz(home), firstPaintInlineJsGz: gz(Buffer.from(inlineJs)), engineChunksGz: engineGz, fontGrotesk: fontG, fontMono: fontM, firstViewBeforeEngineGz: firstView, firstViewWithEngineGz: firstView + engineGz };
const limits = { firstPaintInlineJsGz: 6000 * 1.024, engineChunksGz: 110 * 1024, fontGrotesk: 45 * 1024, fontMono: 12 * 1024, firstViewBeforeEngineGz: 220 * 1024, firstViewWithEngineGz: 330 * 1024 };
for (const [k, v] of Object.entries(limits)) if (report[k] > v) throw new Error(`budget: ${k} ${report[k]} over ${v}`);
console.log(report, 'pages', files.length);
void homeEntry;

const i = process.argv.indexOf('--serve');
if (i > 0) {
  const port = +process.argv[i + 1] || 4320;
  const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.jpg': 'image/jpeg', '.woff2': 'font/woff2', '.png': 'image/png', '.txt': 'text/plain' };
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
