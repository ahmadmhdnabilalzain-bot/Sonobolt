// Static build for Cloudflare Pages: `node build.mjs` writes dist/. `node build.mjs --serve [port]` also serves it.
// No dependencies. The budget and copy checks below fail the build.
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const kit = path.join(here, '..', 'docs', 'brand', 'kit');
const dist = path.join(here, 'dist');
const CRITICAL_JS_LIMIT = 100 * 1024;

fs.rmSync(dist, { recursive: true, force: true });
fs.mkdirSync(path.join(dist, 'assets'), { recursive: true });
fs.mkdirSync(path.join(dist, 'fonts'), { recursive: true });
const copy = (from, to) => fs.cpSync(from, path.join(dist, to), { recursive: true });

for (const f of ['index.html', 'main.js', 'lock.js', '_headers', 'robots.txt']) copy(path.join(here, f), f);
for (const f of fs.readdirSync(path.join(here, 'fonts'))) copy(path.join(here, 'fonts', f), `fonts/${f}`);
for (const f of ['OFL-MartianMono.txt', 'OFL-HostGrotesk.txt']) copy(path.join(kit, 'fonts', f), `fonts/${f}`);
for (const f of ['logo/svg/sonobolt-wordmark-on-dark.svg', 'logo/svg/sonobolt-horizontal-on-dark.svg', 'app/web/favicon.svg', 'app/web/favicon-32.png', 'app/web/apple-touch-icon-180.png', 'app/web/icon-192.png', 'app/web/icon-512.png', 'social/open-graph-1200x630.png']) copy(path.join(kit, f), `assets/${path.basename(f)}`);
if (fs.existsSync(path.join(here, 'app'))) copy(path.join(here, 'app'), 'app');

// Brand tokens stay single-source: the kit's file, minus its TTF @font-face rules.
const tokens = fs.readFileSync(path.join(kit, 'tokens.css'), 'utf8').replace(/@font-face\s*{[^}]*}\s*/g, '');
fs.writeFileSync(path.join(dist, 'site.css'), tokens + fs.readFileSync(path.join(here, 'site.css'), 'utf8'));

fs.writeFileSync(path.join(dist, 'site.webmanifest'), JSON.stringify({
  name: 'Sonobolt', short_name: 'Sonobolt', start_url: '/', display: 'standalone', background_color: '#0B0B0C', theme_color: '#0B0B0C',
  icons: [{ src: '/assets/icon-192.png', sizes: '192x192', type: 'image/png' }, { src: '/assets/icon-512.png', sizes: '512x512', type: 'image/png' }],
}));

// Holding pages until the reviewed legal texts exist (docs/legal still has placeholders and no lawyer review).
const page = (title, body) => `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${title}: Sonobolt</title><meta name="description" content="${title} for Sonobolt."><meta name="robots" content="noindex"><meta name="theme-color" content="#0B0B0C">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="/site.css"></head>
<body><header class="top"><a class="brand" href="/" aria-label="Sonobolt home"><img src="/assets/sonobolt-wordmark-on-dark.svg" width="101" height="20" alt=""></a></header>
<main class="stub"><h1>${title}</h1><p>${body}</p><p><a href="/">Back to Sonobolt</a></p></main></body></html>`;
const hold = 'Not published yet. It will be here, in full, before orders open.';
fs.writeFileSync(path.join(dist, 'terms.html'), page('Terms', hold));
fs.writeFileSync(path.join(dist, 'privacy.html'), page('Privacy', hold));
fs.writeFileSync(path.join(dist, 'copyright.html'), page('Copyright', hold));
fs.writeFileSync(path.join(dist, '404.html'), page('Page not found', 'That address does not lead anywhere.'));

// Checks: docs/legal/RED-TEAM.md wording rules and the performance budget.
const visible = fs.readFileSync(path.join(dist, 'index.html'), 'utf8').replace(/<!--[\s\S]*?-->/g, '');
const banned = [/any hit/i, /first in the world/i, /smartest/i, /better than a dj/i, /\bvenues?\b/i, /\bstores?\b/i, /top dj/i, /testimonial/i];
for (const re of banned) if (re.test(visible)) throw new Error(`banned copy in index.html: ${re}`);
if (!/only music you have rights to/i.test(visible)) throw new Error('required rights wording is missing');
const gz = (f) => zlib.gzipSync(fs.readFileSync(path.join(dist, f))).length;
const critical = gz('main.js');
if (critical > CRITICAL_JS_LIMIT) throw new Error(`critical JS ${critical} B over budget`);
console.log(`built dist/: html ${gz('index.html')} B, css ${gz('site.css')} B, main.js ${critical} B, lock.js ${gz('lock.js')} B (gzip)`);

if (process.argv.includes('--serve')) {
  const port = +process.argv[process.argv.indexOf('--serve') + 1] || 4173;
  const types = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png', '.woff2': 'font/woff2', '.txt': 'text/plain', '.webmanifest': 'application/manifest+json' };
  http.createServer((req, res) => {
    let p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    if (p.endsWith('/')) p += 'index.html';
    let file = path.join(dist, path.normalize(p));
    if (!file.startsWith(dist)) { res.writeHead(403); return res.end(); }
    if (!fs.existsSync(file) && fs.existsSync(file + '.html')) file += '.html';
    let status = 200;
    if (!fs.existsSync(file)) { file = path.join(dist, '404.html'); status = 404; }
    const ext = path.extname(file);
    let body = fs.readFileSync(file);
    const headers = { 'Content-Type': types[ext] || 'application/octet-stream', 'Cache-Control': ext === '.woff2' ? 'public, max-age=31536000, immutable' : 'no-cache' };
    if (p === '/index.html') headers['Content-Security-Policy'] = fs.readFileSync(path.join(here, '_headers'), 'utf8').match(/Content-Security-Policy: (.*)/)[1].trim();
    if (/\.(html|css|js|svg|webmanifest)$/.test(ext)) { body = zlib.gzipSync(body); headers['Content-Encoding'] = 'gzip'; }
    res.writeHead(status, headers);
    res.end(body);
  }).listen(port, () => console.log(`http://localhost:${port}/`));
}
