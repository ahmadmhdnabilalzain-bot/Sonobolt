// Builds site-v3/dist: a static site, no framework. Node 20+, esbuild. `node build.mjs [--serve PORT]`.
import { build, transform } from 'esbuild';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { gzipSync } from 'node:zlib';
import { pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';
import { render, retarget } from './src/chrome.mjs';
import { check as checkSeo, sitemap, robots } from './src/seo.mjs';
import appPages from './src/app/pages.mjs';

// Two builds from one source. `node build.mjs` is the marketing site (dist/, Cloudflare Pages). `node build.mjs --app` writes the
// pages the app serves itself (sign up, sign in, create, my mixes) into the app's static folder; the output is committed, because
// the app image copies src/ and has no Node. Marketing links to the app host use SONOBOLT_APP_URL (default: the local dev server).
const APP_URL = (process.env.SONOBOLT_APP_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
if (!/^https?:\/\/[^/\s"]+$/.test(APP_URL)) throw new Error('SONOBOLT_APP_URL must be an origin such as https://app.sonobolt.com');
const APP_OUT = path.resolve('../src/djai/lean/web/static/site');
const minifyShell = async () => ({
  nav: (await transform(fs.readFileSync('src/nav.js', 'utf8'), { minify: true, target: 'es2019' })).code.trim(),
  css: (await transform(fs.readFileSync('src/css/site.css', 'utf8'), { loader: 'css', minify: true })).code.trim(),
});

// The icons (docs/brand/kit/app/web), the link-preview card (docs/brand/kit/social) and the web manifest, for both builds.
const KIT = '../docs/brand/kit';
function icons(assetsDir) {
  fs.mkdirSync(path.join(assetsDir, 'icons'), { recursive: true });
  for (const f of ['favicon-16.png', 'favicon-32.png', 'apple-touch-icon-180.png', 'icon-192.png', 'icon-512.png']) fs.copyFileSync(path.join(KIT, 'app/web', f), path.join(assetsDir, 'icons', f));
  fs.copyFileSync(path.join(KIT, 'social/open-graph-1200x630.png'), path.join(assetsDir, 'og.png'));
  fs.writeFileSync(path.join(assetsDir, 'site.webmanifest'), JSON.stringify({
    name: 'Sonobolt', short_name: 'Sonobolt', start_url: '/', display: 'standalone', background_color: '#0B0B0C', theme_color: '#0B0B0C',
    icons: [{ src: '/assets/icons/icon-192.png', sizes: '192x192', type: 'image/png' }, { src: '/assets/icons/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' }],
  }) + '\n');
}

// The home page's scenes (concepts/journey.js): split so each scene, and each measured array it reads, is its own chunk.
// 'mix:<name>' resolves to one array of concepts/data/mix.js, decoded at load; 'mix:spec40' is the 40 bands Desk's analyser shows.
const MIX = await import(pathToFileURL(path.resolve('concepts/data/mix.js')).href);
const spec40 = (() => { const a = Buffer.from(MIX.spec, 'base64'), nb = MIX.META.specBands, m = a.length / nb | 0, o = Buffer.alloc(m * 40); for (let i = 0; i < m; i++) for (let c = 0; c < 40; c++) o[i * 40 + c] = a[i * nb + Math.round(c * (nb - 1) / 39)]; return o.toString('base64'); })();
// DJAI-272: of the reference transition's measured facts, only what a scene draws is shipped. The rest (where the swap,
// the echo and the handover fall, each song's own tempo, the loudness figures) describes how the join was made.
const META_SHIPPED = ['dur', 'bars', 'wfRate', 'lvRate', 'rdRate', 'specRate', 'specBands', 'meetBpm', 'alignMs'];
const metaShipped = Object.fromEntries(META_SHIPPED.map((k) => { if (MIX.META[k] == null) throw new Error('mix META has no ' + k); return [k, MIX.META[k]]; }));
const mix = { name: 'mix', setup(b) {
  b.onResolve({ filter: /^mix:/ }, (a) => ({ path: a.path.slice(4), namespace: 'mix' }));
  b.onLoad({ filter: /.*/, namespace: 'mix' }, (a) => {
    const v = a.path === 'spec40' ? spec40 : a.path === 'META' ? metaShipped : MIX[a.path];
    if (v == null) throw new Error('no measured array ' + a.path);
    return { loader: 'js', contents: a.path === 'META' ? `export default ${JSON.stringify(v)};` : `const s = atob(${JSON.stringify(v)}), a = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) a[i] = s.charCodeAt(i); export default a;` };
  });
} };
// DJAI-272: nothing that leaves this build names how a mix is made. Every text file written (pages, scripts, robots,
// headers) is read back: no model, library, provider or dataset name, and no source map. Legal pages included.
const METHOD_NAMES = /roformer|demucs|mdx-?net|cnn14|\bpanns|whisper|beat[ _-]?this|madmom|librosa|essentia|allin1|basic[ _-]?pitch|audiobox|mvsep|runpod|musdb|audioset|rubberband|pyloudnorm|veracity/i;
const HTML_ONLY = /\bGPU\b|\bcritic\b|\bcuda\b|\bpytorch\b|\btorch\b/i;          // three.js speaks of WebGPU in its own code
function checkShipped(dir) {
  const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]));
  for (const f of walk(dir)) {
    if (/\.map$/i.test(f)) throw new Error(`source map in the build: ${f}`);
    if (!/\.(html|js|mjs|css|txt|json|xml|svg|webmanifest)$|_headers$|_redirects$/i.test(f)) continue;
    const text = fs.readFileSync(f, 'utf8'), m = text.match(METHOD_NAMES) || (/\.html$/i.test(f) && text.replace(/<(script|style)[\s\S]*?<\/\1>/g, '').match(HTML_ONLY));
    if (m) throw new Error(`method word "${m[0]}" in ${f}`);
    if (/sourceMappingURL/.test(text)) throw new Error(`source map link in ${f}`);
  }
}

if (process.argv.includes('--app')) {
  const built = await build({
    entryPoints: { auth: 'src/app/auth.js', create: 'src/app/create.js', mixes: 'src/app/mixes.js', account: 'src/app/account.js' },
    bundle: true, format: 'iife', minify: true, write: false, outdir: 'out', target: 'es2021', legalComments: 'none', logLevel: 'warning',
  });
  const js = Object.fromEntries(built.outputFiles.map((f) => [path.basename(f.path, '.js'), f.text.trim()]));
  // The living canvas behind the app pages (src/app/world/): self-hosted ES modules under /assets/w/, allowed by script-src 'self'.
  // three.js and each scene's data are their own chunks, fetched only when the page runs live.
  const W_OUT = path.join(APP_OUT, 'assets', 'w');
  const wb = await build({
    entryPoints: { world: 'src/app/world/world.js' }, bundle: true, splitting: true, format: 'esm', minify: true, write: false,
    // legalComments 'eof': three.js's MIT notice (its one @license comment) must travel with the copy we ship; no other comment does.
    nodePaths: ['concepts/node_modules'], outdir: W_OUT, entryNames: '[name]-[hash]', chunkNames: '[name]-[hash]', target: 'es2021', legalComments: 'eof', logLevel: 'warning', metafile: true, plugins: [mix],
  });
  const worldEntry = '/assets/w/' + path.basename(Object.keys(wb.metafile.outputs).find((f) => wb.metafile.outputs[f].entryPoint === 'src/app/world/world.js'));
  for (const [k, v] of Object.entries(js)) if (/<\/script|\{\{SITE_URL\}\}/i.test(v)) throw new Error(`script ${k} would break the page or its CSP hash`);
  const assets = { ...(await minifyShell()), journey: null, consent: '' };
  fs.rmSync(APP_OUT, { recursive: true, force: true });
  fs.mkdirSync(path.join(APP_OUT, 'assets', 'fonts'), { recursive: true });
  for (const f of ['host-grotesk.woff2', 'martian-mono.woff2']) fs.copyFileSync(path.join('assets/fonts', f), path.join(APP_OUT, 'assets/fonts', f));
  fs.copyFileSync('assets/favicon.svg', path.join(APP_OUT, 'assets/favicon.svg'));
  icons(path.join(APP_OUT, 'assets'));
  fs.mkdirSync(W_OUT, { recursive: true });
  for (const f of wb.outputFiles) { fs.writeFileSync(f.path, f.text); console.log('world', path.basename(f.path), f.contents.length, 'gz', gzipSync(f.contents).length); }
  // The wordmark in ink, for the printable invoice (a white page; an <img> cannot take currentColor).
  fs.writeFileSync(path.join(APP_OUT, 'assets/wordmark-ink.svg'), fs.readFileSync('../docs/brand/kit/logo/svg/sonobolt-wordmark-currentcolor.svg', 'utf8').replace(/currentColor/g, '#0B0B0C'));
  // The invoice's letterhead (invoices.LOGO): the horizontal lockup for a dark ground, on the invoice's near-black band.
  fs.copyFileSync('../docs/brand/kit/logo/svg/sonobolt-horizontal-on-dark.svg', path.join(APP_OUT, 'assets/sonobolt-horizontal-on-dark.svg'));
  for (const p of appPages({ signup: js.auth, signin: js.auth, create: js.create, mixes: js.mixes, account: js.account, world: worldEntry })) {
    const html = retarget(render(p, assets), 'app');
    if ([...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].some((m) => m[1].includes('{{SITE_URL}}'))) throw new Error(`site token inside a script of ${p.path}: the CSP hash would not match`);
    if (/<!--/.test(html.replace(/<(script|style)[\s\S]*?<\/\1>/g, ''))) throw new Error(`HTML comment in ${p.path}`);
    const out = path.join(APP_OUT, p.path, 'index.html');
    fs.mkdirSync(path.dirname(out), { recursive: true });
    fs.writeFileSync(out, html);
    console.log('app page', p.path, html.length);
  }
  checkShipped(APP_OUT);
  process.exit(0);
}

const DIST = 'dist';
fs.rmSync(DIST, { recursive: true, force: true });
fs.mkdirSync(DIST, { recursive: true });

const jr = await build({
  entryPoints: { home: 'concepts/journey.js' }, bundle: true, splitting: true, format: 'esm', minify: true, outdir: path.join(DIST, 'js', 'j'),
  entryNames: '[name]-[hash]', chunkNames: '[name]-[hash]', target: 'es2021', legalComments: 'eof', logLevel: 'warning', metafile: true, plugins: [mix],          // eof: three.js's MIT notice
});
// No module preloads: on a slow line they took bandwidth from the words and the hero still (Lighthouse mobile LCP 2.2 s with, 1.3 s without).
const outs = jr.metafile.outputs, url = (f) => '/' + path.relative(DIST, f).split(path.sep).join('/');
const journey = { entry: url(Object.keys(outs).find((f) => outs[f].entryPoint === 'concepts/journey.js')) };
for (const f of Object.keys(outs)) console.log('journey', url(f), fs.statSync(f).size, 'gz', gzipSync(fs.readFileSync(f)).length);

// The inner pages' motion (src/fx.js): photo fade-in, sections landing, each page's instrument. One small module, deferred.
const fxb = await build({ entryPoints: { fx: 'src/fx.js' }, bundle: true, format: 'esm', minify: true, outdir: path.join(DIST, 'js'), entryNames: '[name]-[hash]', target: 'es2021', legalComments: 'none', logLevel: 'warning', metafile: true });
const fx = url(Object.keys(fxb.metafile.outputs).find((f) => f.endsWith('.js')));
console.log('fx', fx, fs.statSync(path.join(DIST, fx)).size, 'gz', gzipSync(fs.readFileSync(path.join(DIST, fx))).length);

const assets = { ...(await minifyShell()), journey, fx, consent: '' };

// The photo manifest and credits stay in the source; the encoded photos are copied.
fs.cpSync('assets', path.join(DIST, 'assets'), { recursive: true, filter: (f) => !/photos[\\/](photos\.json|CREDITS\.md)$/.test(f) });
// Stripe Checkout's branding_settings (payments.py, settings stripe_logo_url / stripe_icon_url) fetch these by URL: PNG, at
// least 128 px, under 512 KB. The logo is the ink lockup for the light page; the icon (favicon) is the square app icon.
for (const [from, to] of [['logo/png/horizontal/sonobolt-horizontal-on-light-1280w.png', 'sonobolt-logo-stripe.png'], ['app/web/icon-512.png', 'sonobolt-icon-stripe.png']]) {
  const src = path.join('../docs/brand/kit', from);
  if (fs.statSync(src).size >= 512 * 1024) throw new Error(`${src} is over Stripe's 512 KB limit`);
  fs.copyFileSync(src, path.join(DIST, 'assets', to));
}
fs.copyFileSync('src/_headers', path.join(DIST, '_headers'));
fs.writeFileSync(path.join(DIST, 'robots.txt'), robots(fs.readFileSync('src/robots.txt', 'utf8')));
icons(path.join(DIST, 'assets'));

const pagesDir = 'src/pages';
const files = fs.readdirSync(pagesDir).filter((f) => f.endsWith('.mjs') && !f.startsWith('_'));
const all = [], source = new Map();
for (const f of files) {
  const mod = await import(pathToFileURL(path.resolve(pagesDir, f)).href);
  const def = typeof mod.default === 'function' ? mod.default(assets) : mod.default;
  for (const p of Array.isArray(def) ? def : [def]) {
    all.push(p);
    const ar = (p.path || '').startsWith('ar/'), name = (p.path || '').replace(/^ar\//, '').toUpperCase();
    source.set(p, [path.join(pagesDir, f), ...(p.legal ? [`src/legal/${name}${ar ? '.ar' : ''}.md`] : [])]);
  }
}
// Titles at most 60 characters, descriptions 110 to 160, none repeated (src/seo.mjs).
checkSeo(all);
// The sitemap's lastmod is the day the page's own source last changed in git (none when git cannot say).
const changed = (p) => { try { return execFileSync('git', ['log', '-1', '--format=%cs', '--', ...source.get(p)], { encoding: 'utf8' }).trim(); } catch (_) { return ''; } };
fs.writeFileSync(path.join(DIST, 'sitemap.xml'), sitemap(all, changed));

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
  const html = retarget(render(p, assets), 'site', APP_URL);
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
// Cloudflare Pages serves 404.html, with status 404, for any address it does not have. /404/ itself would answer 200.
fs.renameSync(path.join(DIST, '404', 'index.html'), path.join(DIST, '404.html'));
fs.rmdirSync(path.join(DIST, '404'));
// Old marketing addresses of the pages that now live on the app host.
fs.writeFileSync(path.join(DIST, '_redirects'), ['create', 'sign-in', 'sign-up', 'my-mixes'].flatMap((n) => [`/${n}/ ${APP_URL}/${n}/ 302`, `/${n} ${APP_URL}/${n}/ 302`]).join('\n') + '\n');
console.log('app url', APP_URL);
checkShipped(DIST);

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
