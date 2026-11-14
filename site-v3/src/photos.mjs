// Photographs at build time (assets/photos/photos.json, made by tools/photos.py) and the press photos of DJ Zaino
// (assets/press/, his own, added by hand). Each slot is written only when its files exist: a missing photo leaves no
// frame, no placeholder text and no broken image, and the section around it still reads as complete.
import fs from 'node:fs';
import path from 'node:path';

const DIR = 'assets/photos';
let MAN = { sources: [], out: {} };
try { MAN = JSON.parse(fs.readFileSync(path.join(DIR, 'photos.json'), 'utf8')); } catch { /* no manifest: no photos */ }

const has = (f) => { try { return fs.statSync(f).size > 0; } catch { return false; } };
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');

// The source record and the encoded sizes of one photo, or null when any of its files is missing.
export function photoInfo(id, dir = DIR, man = MAN) {
  const src = man.sources.find((s) => s.id === id), out = man.out?.[id];
  if (!src || !out) return null;
  for (const w of out.widths) for (const e of ['avif', 'webp']) if (!has(path.join(dir, `${id}-${w}.${e}`))) return null;
  return { ...src, ...out };
}

// <picture>: AVIF, then WebP, at each width; width and height set (no layout shift); the blurred placeholder under it
// until it loads. sizes: the layout width it is drawn at. eager: the page's largest image (fetched first, not faded in).
export function photo(id, { sizes = '100vw', cls = '', eager = false, alt, dir = DIR, man = MAN } = {}) {
  const p = photoInfo(id, dir, man);
  if (!p) return '';
  const set = (e) => p.widths.map((w) => `/assets/photos/${id}-${w}.${e} ${w}w`).join(', ');
  const mid = p.widths.includes(960) ? 960 : p.widths[p.widths.length - 1];
  const h = Math.round((p.h * mid) / p.w);
  return `<picture class="ph${cls ? ' ' + cls : ''}" style="background-image:url(${p.ph})"><source type="image/avif" srcset="${set('avif')}" sizes="${sizes}"><source type="image/webp" srcset="${set('webp')}" sizes="${sizes}"><img src="/assets/photos/${id}-${mid}.webp" width="${mid}" height="${h}" alt="${esc(alt ?? p.alt)}" decoding="async"${eager ? ' fetchpriority="high"' : ' loading="lazy" data-fade'}></picture>`;
}

// The <link rel=preload> for a page's first photo, so it is fetched with the HTML and not after the CSS.
export function preload(id, sizes, dir = DIR, man = MAN) {
  const p = photoInfo(id, dir, man);
  if (!p) return '';
  return `<link rel="preload" as="image" type="image/avif" imagesrcset="${p.widths.map((w) => `/assets/photos/${id}-${w}.avif ${w}w`).join(', ')}" imagesizes="${sizes}" fetchpriority="high">`;
}

// Width and height of a WebP file, read from its header (VP8, VP8L or VP8X), so a press photo needs no manifest.
export function webpSize(buf) {
  if (buf.toString('ascii', 0, 4) !== 'RIFF' || buf.toString('ascii', 8, 12) !== 'WEBP') return null;
  const k = buf.toString('ascii', 12, 16);
  if (k === 'VP8X') return { w: 1 + buf.readUIntLE(24, 3), h: 1 + buf.readUIntLE(27, 3) };
  if (k === 'VP8L') { const b = buf.readUInt32LE(21); return { w: 1 + (b & 0x3fff), h: 1 + ((b >> 14) & 0x3fff) }; }
  if (k === 'VP8 ') return { w: buf.readUInt16LE(26) & 0x3fff, h: buf.readUInt16LE(28) & 0x3fff };
  return null;
}

// A press photo (assets/press/<name>.webp), or '' when the file is not there or is not a readable WebP.
export function press(name, alt, { cls = '', dir = 'assets/press', eager = false } = {}) {
  const f = path.join(dir, `${name}.webp`);
  if (!has(f)) return '';
  const s = webpSize(fs.readFileSync(f));
  if (!s) return '';
  return `<picture class="ph press${cls ? ' ' + cls : ''}"><img src="/assets/press/${name}.webp" width="${s.w}" height="${s.h}" alt="${esc(alt)}" decoding="async"${eager ? ' fetchpriority="high"' : ' loading="lazy" data-fade'}></picture>`;
}
