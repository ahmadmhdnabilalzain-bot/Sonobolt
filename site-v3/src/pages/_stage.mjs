// The top of an inner page (docs/brand/SITE-10.md): the title and lede over a graded photo, with the page's instrument drawn
// over the photo by src/fx.js. Without the photo's files the stage is the quiet version: no frame, the instrument over ink.
// The photo is the page's largest image, so it is fetched first (preload) and never faded in.
import { photo, preload, photoInfo } from '../photos.mjs';

export const STAGE_SIZES = '100vw';

// h1: the page's h1 element; lede, cta: HTML; id: a photo in assets/photos; motif: driver | range | lock | meter | line;
// pos: the photo's object-position (what stays in frame on a phone).
export function stage({ h1, lede = '', cta = '', id = null, motif = 'line', pos = '50% 50%' }) {
  const pic = id ? photo(id, { sizes: STAGE_SIZES, eager: true, alt: '' }) : '';
  return `<div class="stg${pic ? '' : ' stg-q'}"${pic ? ` style="--pos:${pos}"` : ''}>
<div class="stg-m" aria-hidden="true">${pic}<canvas class="motif" data-motif="${motif}"></canvas></div>
<div class="stg-in">
${h1}
${lede}
${cta}
</div>
</div>`;
}

// The <head> line that fetches the stage photo with the HTML.
export const stageHead = (id) => (id && photoInfo(id) ? preload(id, STAGE_SIZES) : '');
