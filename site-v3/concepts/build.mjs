// Bundles each concept and writes its page. node build.mjs [name...]. Needs esbuild from site-v3/node_modules.
import { build } from 'esbuild';
import fs from 'node:fs';
import { gzipSync } from 'node:zlib';
const all = ['desk', 'driver', 'range', 'lock'];
const names = process.argv.slice(2).length ? process.argv.slice(2) : all;
const WM = fs.readFileSync('../../docs/brand/kit/logo/svg/sonobolt-wordmark-currentcolor.svg', 'utf8');
const wmPath = WM.match(/<path[^>]*\sd="([^"]+)"/)[1], wmView = WM.match(/viewBox="([^"]+)"/)[1];
const css = fs.readFileSync('lib/page.css', 'utf8');
const screens = {
  hero: `<h1>Bring the songs. We'll play the set.</h1><p class="lede">One continuous DJ mix, made from your music.</p><a class="btn" href="#">Start a mix</a><p class="note">AED 100 per hour of mix.</p>`,
  two: `<h2>Your songs. One mix.</h2><p>The whole DJ mix, first bar to last. No hands on the faders.</p>`,
  three: `<h2>Then comes the hard part.</h2><p>Two songs, one room, a few bars to share it. Done badly, everyone hears it. Done well, nobody does.</p>`,
  four: `<h2>Put the phone down.</h2><p>One file, up to 8 hours long. It plays straight through.</p><a class="btn" href="#">Start a mix</a>`,
};
for (const n of names) {
  const place = JSON.parse(fs.readFileSync(`${n}/place.json`, 'utf8'));
  const html = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>Sonobolt concept: ${n}</title><meta name="theme-color" content="#0B0B0C"><link rel="preload" href="../../assets/fonts/host-grotesk.woff2" as="font" type="font/woff2" crossorigin><style>${css}</style></head><body class="${n}">
<canvas id="gl" aria-hidden="true"></canvas>
<header><a class="wm" href="#" aria-label="Sonobolt, home"><svg viewBox="${wmView}" aria-hidden="true"><path fill="currentColor" d="${wmPath}"/></svg></a><button class="menu" aria-label="Menu"><i></i><i></i></button></header>
<main>${Object.entries(screens).map(([k, v]) => `<section data-screen="${k}" class="${place[k] || ''}"><div class="words">${v}</div></section>`).join('\n')}</main>
<script type="module" src="./bundle.js"></script></body></html>`;
  fs.writeFileSync(`${n}/index.html`, html);
  await build({ entryPoints: [`${n}/main.js`], bundle: true, minify: true, format: 'esm', target: 'es2021', outfile: `${n}/bundle.js`, logLevel: 'warning' });
  const d = fs.readFileSync(`${n}/bundle.js`);
  console.log(n, 'bundle', d.length, 'gz', gzipSync(d).length);
}
