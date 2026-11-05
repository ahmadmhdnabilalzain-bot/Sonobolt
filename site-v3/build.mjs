// Builds site-v3/dist: a static site, no framework. Node 20+, esbuild. `node build.mjs [--serve PORT]`.
import { build, transform } from 'esbuild';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { gzipSync } from 'node:zlib';
import { pathToFileURL } from 'node:url';
import { spawnSync } from 'node:child_process';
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

// The four concept prototypes (Desk, Lock, Driver, Range): built by concepts/build.mjs, copied to dist/concepts/<name>/.
// Only each page and its bundle go to dist. Clips, stills and tools stay in the repo.
const concepts = ['desk', 'lock', 'driver', 'range'];
const cb = spawnSync(process.execPath, ['build.mjs', ...concepts], { cwd: 'concepts', stdio: 'inherit' });
if (cb.status !== 0) throw new Error('concepts build failed');
for (const n of concepts) {
  fs.mkdirSync(path.join(DIST, 'concepts', n), { recursive: true });
  for (const f of ['index.html', 'bundle.js']) fs.copyFileSync(path.join('concepts', n, f), path.join(DIST, 'concepts', n, f));
}
console.log('pages', files.length, 'concepts', concepts.length);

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
