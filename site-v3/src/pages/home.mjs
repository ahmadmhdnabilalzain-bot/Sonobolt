import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { build } from 'esbuild';
import { MAX_HOURS, AED_PER_HOUR, aed } from '../limits.js';
import { LEDE } from './about.mjs';
import { PRODUCTS } from '../chrome.mjs';
import { BEAT } from '../../concepts/lib/tempo.js';
import { GROUPS, qaCss, qaItem } from './questions.mjs';
// Home: the places hub (docs/brand/SITE-INTRO-HUB.md). One canvas behind the words, four scenes (Desk, Lock, Driver, Range).
// With scripts, the page is the hub: a first-visit intro, then the headline and five places, each opened in the page.
// Without scripts, and for search engines, every word below is in normal flow: the headline, the places as links, the five
// steps of How it works and the four places' summaries. The scenes run from concepts/journey.js; with reduced motion,
// Save-Data or no WebGL2, each place shows a still instead.

// One still per section, phone and wide, rendered from the scenes by tools/stills.mjs.
const STILLS = ['desk-hero', 'desk-meter', 'lock', 'driver', 'range', 'close'];
const still = (n, i) => {
  const a = i === 0 ? '' : 'data-';
  return `<div class="jr-still${i === 0 ? ' on' : ''}"><picture><source media="(min-aspect-ratio: 1/1)" ${a}srcset="/assets/scenes/${n}-wide.webp"><img ${a}src="/assets/scenes/${n}-phone.webp" alt="" decoding="async"${i === 0 ? ' fetchpriority="high"' : ''}></picture></div>`;
};

// The head's gate (src/intro.js): decides the hub and the intro before the first paint.
const gate = (await build({ stdin: { contents: "import { gate } from './intro.js'; gate();", resolveDir: path.resolve('src'), loader: 'js' }, bundle: true, write: false, format: 'iife', minify: true, target: 'es2019', legalComments: 'none', logLevel: 'warning' })).outputFiles[0].text.trim();

// The intro's waveform: the reference mix's measured peaks (concepts/data/mix.js, numbers only), both decks, 16 beats from
// bar 4, eight columns a beat. Two tones: every band, and the highs inside it. It scrolls at the mix's own tempo.
const MIX = await import(pathToFileURL(path.resolve('concepts/data/mix.js')).href);
const { META } = MIX, BEATS = 16, PER = 8, N = BEATS * PER;
const wf = [Buffer.from(MIX.wfA, 'base64'), Buffer.from(MIX.wfB, 'base64')];
const T0 = META.bars[4], T1 = META.bars[8];
const cols = Array.from({ length: N }, (_, i) => {
  const a = Math.floor((T0 + (T1 - T0) * i / N) * META.wfRate), b = Math.max(a + 1, Math.floor((T0 + (T1 - T0) * (i + 1) / N) * META.wfRate));
  let all = 0, hi = 0;
  for (const w of wf) for (let j = a; j < b; j++) { all = Math.max(all, w[j * 3], w[j * 3 + 1], w[j * 3 + 2]); hi = Math.max(hi, w[j * 3 + 2]); }
  return [all / 255, hi / 255];
});
const bars = (k, scale) => cols.map((c, i) => { const h = Math.max(1.5, c[k] * scale); return `M${i} ${(50 - h / 2).toFixed(1)}h.58v${h.toFixed(1)}h-.58z`; }).join('');
// Two copies side by side make the loop; the second reuses the first's paths.
const svgOpen = `<svg viewBox="0 0 ${N} 100" preserveAspectRatio="none" aria-hidden="true">`;
const WAVE = `${svgOpen}<g id="ix-wv"><path class="ix-w1" d="${bars(0, 96)}"/><path class="ix-w2" d="${bars(1, 62)}"/></g></svg>${svgOpen}<use href="#ix-wv"/></svg>`;
const LOOP_S = BEAT * BEATS;   // one loop of the strip, in seconds, on the site's one clock (124 BPM, concepts/lib/tempo.js)
// The same peaks, 64 of them as digits 0 to 9, for the Enter dive's waveform ring (concepts/dive.js).
const WF64 = Array.from({ length: 64 }, (_, i) => Math.round(Math.max(cols[i * 2][0], cols[i * 2 + 1][0]) * 9)).join('');

// The kit's logo reveal (docs/brand/kit/motion/logo-reveal.svg), inline: its own style dropped (it would style every svg on
// the page) for scoped rules below, and its ids prefixed so they cannot meet the page's.
const REVEAL = fs.readFileSync('../docs/brand/kit/motion/logo-reveal.svg', 'utf8')
  .replace(/<style>[\s\S]*?<\/style>/, '')
  .replace(/id="([a-z])"/g, 'id="ix-$1"').replace(/#([a-z])\b/g, '#ix-$1');

const CHEV = (d) => `<svg viewBox="0 0 10 10" aria-hidden="true"><path d="${d === 'l' ? 'M6.5 1.5 3 5l3.5 3.5' : 'M3.5 1.5 7 5 3.5 8.5'}" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>`;

// The places. href is where the place lives without scripts: How it works is on this page, the rest are their full pages.
const PLACES = [
  ['how', 'How it works', 'From your songs to one mix.', '#how'],
  ['who', 'Who we are', 'Started by a DJ.', '/about/'],
  ['pricing', 'Pricing', `AED ${AED_PER_HOUR} per hour of mix.`, '/pricing/'],
  ['questions', 'Questions', 'The mix, the price, your songs.', '/questions/'],
  ['contact', 'Contact', 'support@sonobolt.com', '/contact/'],
];
const num = (i) => String(i + 1).padStart(2, '0');
const placeRow = ([id, name, line, href], i) => `<li class="hb-a" style="--i:${i + 5}"><a class="hb-i" href="${href}" data-place="${id}"><span class="num">${num(i)}</span><b>${name}</b><span class="hb-d">${line}</span>${CHEV('r')}</a></li>`;

// A place's panel: its number and name, a way back, its words.
const panel = (id, body) => {
  const i = PLACES.findIndex((p) => p[0] === id);
  return `<section class="pl-p" id="${id}" data-panel aria-labelledby="${id}-h">
<div class="pl-top"><p class="num pl-k">${num(i)} · ${PLACES[i][1]}</p><button class="btn btn-sm btn-line pl-x" type="button" data-back>${CHEV('l')}Places</button></div>
${body}
</section>`;
};
const pick = (q) => { for (const g of GROUPS) for (const [k, a] of g.q) if (k === q) return qaItem(k, a); throw new Error('no question ' + q); };
const QUESTIONS = ['What do I get?', 'How long can a mix be?', 'How much does it cost?', 'Does this replace DJs?', 'How long do you keep my songs?'];
const hours = Array.from({ length: MAX_HOURS }, (_, k) => k + 1);

export default (assets) => ({
  path: '',
  title: 'Sonobolt. Bring the songs. We’ll play the set.',
  description: `One continuous DJ mix, made from your music. AED ${AED_PER_HOUR} per hour of mix.`,
  head: [
    `<script>${gate}</script>`,
    '<link rel="preload" as="image" href="/assets/scenes/desk-hero-phone.webp" media="(max-aspect-ratio: 1/1)" fetchpriority="high">',
    '<link rel="preload" as="image" href="/assets/scenes/desk-hero-wide.webp" media="(min-aspect-ratio: 1/1)" fetchpriority="high">',
  ].join('\n'),
  css: `
.jr-stage{position:fixed;inset:0 0 auto 0;height:100lvh;z-index:0;pointer-events:none;background:var(--ink)}
#gl{position:absolute;inset:0;width:100%;height:100%;opacity:0;transition:opacity 200ms var(--out)}
.jr-still{position:absolute;inset:0;opacity:0;transition:opacity 150ms linear}
.jr-still.on{opacity:1}
.jr-still img{width:100%;height:100%;object-fit:cover}
.jr-live #gl,.ix-hold #gl{opacity:1}
.jr-live .jr-still{opacity:0;transition:opacity 300ms linear,visibility 0s 300ms;visibility:hidden}
.ix-hold:not(.jr-live):not(.jr-still-mode) .jr-still{visibility:hidden}
.jr-still-mode #gl{display:none}
.jr{position:relative;z-index:1;pointer-events:none}
.jr section{min-height:112lvh;display:flex;flex-direction:column;padding:calc(var(--head) + 40px) var(--m) 40px;max-width:var(--max);margin:0 auto}
.jr .jr-hero{min-height:100svh;padding-top:calc(var(--head) + 40px);padding-bottom:max(16px,env(safe-area-inset-bottom))}
.jr .low{justify-content:flex-end;padding-bottom:calc(max(36px,env(safe-area-inset-bottom)) + 8lvh)}
.jr .jr-close{min-height:100lvh;justify-content:center}
.jr .words{position:relative;max-width:48rem;pointer-events:auto}
.jr .words::before{content:"";position:absolute;z-index:-1;inset:-44px calc(-1 * var(--m));background:radial-gradient(farthest-side at 36% 50%,rgba(11,11,12,.86),rgba(11,11,12,.6) 60%,rgba(11,11,12,0));pointer-events:none}
.jr .h1{font-size:min(6rem,calc((100vw - 2 * var(--m)) * .118))}
.jr .h2{margin-bottom:12px}
.jr .lede{margin-top:12px;color:var(--paper)}
.jr .btn{margin-top:28px}
.jr .small{margin-top:12px;color:var(--soft)}
.jr .body{color:var(--paper)}
.jr h1,.jr h2,.jr .body,.jr .lede,.jr .small{text-shadow:0 0 22px rgba(11,11,12,.7),0 1px 2px rgba(11,11,12,.6)}
.jr-hud{position:fixed;left:8px;bottom:8px;z-index:50;margin:0;padding:8px 10px;border-radius:8px;background:rgba(11,11,12,.86);color:var(--paper);font:500 11px/1.45 var(--mono);pointer-events:none;white-space:pre}

/* The start: the button and its price side by side when they fit. */
.hb-cta{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px;margin-top:24px}
.jr .hb-cta .btn,.jr .hb-cta .small{margin:0}

/* The places. Phone: rows at the bottom, in thumb reach. */
.hb{position:relative;margin-top:auto;padding-top:24px;pointer-events:auto}
.hb::before{content:"";position:absolute;z-index:-1;inset:-24px calc(-1 * var(--m)) calc(-1 * max(16px,env(safe-area-inset-bottom)));background:linear-gradient(to top,rgba(11,11,12,.9),rgba(11,11,12,.7) 70%,rgba(11,11,12,0));pointer-events:none}
.hb-list{border-top:1px solid var(--line)}
.hb-i{position:relative;display:grid;grid-template-columns:36px 1fr auto;align-items:center;column-gap:4px;min-height:52px;border-bottom:1px solid var(--line);text-decoration:none;-webkit-tap-highlight-color:transparent;transition:background-color 100ms}
.hb-i:active{background:var(--press)}
.hb-i .num{color:var(--mute);transition:color 120ms}
.hb-i b{font-weight:500;font-size:17px;line-height:1.25;color:var(--paper)}
.hb-i .hb-d{display:none}
.hb-i svg{width:12px;height:12px;color:var(--mute);transition:transform 120ms var(--out),color 120ms}
.hb-i::before{content:"";position:absolute;left:0;right:0;top:-1px;height:1px;background:var(--paper);transform:scaleX(0);transform-origin:left;transition:transform 120ms var(--out)}
.hb-i:hover::before,.hb-i:focus-visible::before{transform:none}
.hb-i:hover .num,.hb-i:focus-visible .num{color:var(--paper)}
.hb-i:hover svg,.hb-i:focus-visible svg{transform:translateX(4px);color:var(--paper)}

/* The intro: a layer, shown only when the head's gate says so (never without scripts). */
.ix-l{display:none}
.ix .ix-l{display:block;position:fixed;inset:0 0 auto 0;height:100lvh;z-index:70;background:var(--ink);overflow:hidden;--wh:min(176px,22lvh)}
.ix-band{position:absolute;left:0;right:0;top:calc(50% - var(--wh) / 2);height:var(--wh);transition:transform 240ms var(--in-out)}
.ix-wave{position:absolute;inset:0 auto 0 0;width:400vw;display:flex;animation:ixscroll ${LOOP_S.toFixed(3)}s linear infinite;will-change:transform}
.ix-wave svg{width:200vw;height:100%;flex:none}
.ix-w1{fill:var(--mute);opacity:.55}
.ix-w2{fill:var(--paper)}
@keyframes ixscroll{to{transform:translateX(-50%)}}
.ix-past{position:absolute;inset:0 50% 0 0;background:linear-gradient(to right,var(--ink),rgba(11,11,12,.62) 30%,rgba(11,11,12,.55))}
.ix-band::after{content:"";position:absolute;inset:0 0 0 auto;width:20%;background:linear-gradient(to left,var(--ink),rgba(11,11,12,0))}
.ix-line{position:absolute;left:calc(50% - 1px);top:calc(50% - var(--wh) / 2 - 16px);width:2px;height:calc(var(--wh) + 32px);background:var(--paper);transition:transform 240ms var(--in-out) 120ms}
.ix-mark{position:absolute;left:0;right:0;bottom:calc(50% + var(--wh) / 2 + 40px);display:flex;justify-content:center;transition:opacity 120ms var(--in-out),transform 120ms var(--in-out)}
.ix-mark svg{width:min(240px,62vw);height:auto;fill:var(--paper);overflow:visible}
.ix-mark .a,.ix-mark .b{animation:ixa 240ms var(--out) both}
.ix-mark .b{animation-name:ixb}
@keyframes ixa{from{transform:translate(12px)}}
@keyframes ixb{from{transform:translate(-12px)}}
.ix-mark #ix-w>*{animation:ixc 1ms calc(240ms + var(--i) * 30ms) backwards}
@keyframes ixc{from{opacity:0}}
.ix-cap{position:absolute;left:var(--m);right:var(--m);top:calc(50% + var(--wh) / 2 + 20px);text-align:center;color:var(--mute);transition:opacity 120ms var(--in-out)}
.ix-ctl{position:absolute;left:0;right:0;top:calc(50% + var(--wh) / 2 + 64px);display:flex;justify-content:center;transition:opacity 120ms var(--in-out),transform 120ms var(--in-out)}
.ix-enter{min-width:160px;animation:ixin 240ms var(--out) 720ms both}
@keyframes ixin{from{opacity:0;transform:translateY(8px)}}
.ix-skip{position:absolute;top:max(6px,env(safe-area-inset-top));inset-inline-end:calc(var(--m) - 12px);min-height:44px;padding:0 12px;font-size:15px;font-weight:500;color:var(--soft);border-radius:999px;transition:color 120ms,opacity 120ms var(--in-out)}
.ix-skip:hover{color:var(--paper)}
.ix-dot{position:absolute;left:calc(50% - 48px);top:calc(50% - 48px);width:96px;height:96px;border-radius:50%;background:radial-gradient(circle,var(--paper) 0 3px,rgba(244,244,242,.42) 5px,rgba(244,244,242,.12) 18px,rgba(244,244,242,0) 48px);transform:scale(0);transition:transform 120ms var(--out) 240ms}
.ix-dive .ix-dot{transform:none}
.ix-dive .ix-band{transform:scaleY(0)}
.ix-dive .ix-line{transform:scaleY(.012)}
.ix-dive .ix-mark,.ix-dive .ix-ctl{opacity:0;transform:translateY(-8px)}
.ix-dive .ix-cap,.ix-dive .ix-skip{opacity:0}
.ix-cut .ix-l{visibility:hidden}
.ix-fade .ix-l{opacity:0;transition:opacity 240ms var(--in-out)}

/* The hub (scripts on). The steps and panels are shown one at a time; the hero stays in place, so the footer stays below. */
.hub .jr section:not(.jr-hero){display:none}
.hub .jr section.on{display:flex;position:fixed;inset:0;height:100svh;min-height:0;z-index:2;padding-bottom:calc(88px + env(safe-area-inset-bottom))}
.hub .jr section.on.jr-close{justify-content:flex-end}
.hub .jr section.on .words{animation:stin 240ms var(--out) both}
@keyframes stin{from{opacity:0;transform:translateY(12px)}}
.hb-open .jr-hero{visibility:hidden}
.hb-open{overflow:hidden}
.hb-wait .hb-a{opacity:0;transform:translateY(12px)}
.hb-wait .hb{opacity:0}
.hb-in .hb{transition:opacity 240ms var(--out) 120ms}
.hb-in .hb-a{transition:opacity 240ms var(--out),transform 240ms var(--out);transition-delay:calc(var(--i) * 40ms)}
.hb-leave .jr,.hb-leave .pl,.hb-leave .st{opacity:0;transition:opacity 120ms var(--in-out)}
html:not(.hub) [data-back]{display:none}

/* How it works: the step bar. */
.st{position:fixed;left:0;right:0;bottom:0;z-index:20;display:flex;align-items:center;gap:8px;padding:12px var(--m) max(12px,env(safe-area-inset-bottom));background:rgba(11,11,12,.92);border-top:1px solid var(--line)}
/* Focus moved by the page (a heading, the intro) is not a control: no ring there. */
.jr [tabindex="-1"]:focus,.pl [tabindex="-1"]:focus,.ix-l:focus{outline:none}
.st .btn{min-height:44px}
.st-x svg,.pl-x svg{width:12px;height:12px;margin-inline-end:6px}
.st-n{flex:1;text-align:center;color:var(--soft)}
.st-b{width:44px;height:44px;border-radius:999px;display:grid;place-items:center;box-shadow:inset 0 0 0 1px #3A3A3D;color:var(--paper);transition:box-shadow 120ms,opacity 120ms;-webkit-tap-highlight-color:transparent}
.st-b svg{width:14px;height:14px}
.st-b:hover{box-shadow:inset 0 0 0 1px var(--paper)}
.st-b[aria-disabled=true]{opacity:.38;cursor:default}

/* The places' panels. Without scripts: sections in flow, after How it works. */
.pl{position:relative;z-index:1;background:var(--ink)}
.pl-p{max-width:var(--max);margin:0 auto;padding:64px var(--m);border-top:1px solid var(--line)}
.pl-top{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:44px;margin-bottom:24px}
.pl-k{color:var(--mute)}
.pl-x{min-height:44px}
.pl-p .h2{max-width:20ch}
.pl-p .lede{margin-top:16px}
.pl-b{margin-top:16px;color:var(--soft)}
.pl-b p+p{margin-top:12px}
.pl-more{margin-top:24px}
.pl-more .link,.pl-links a{display:inline-flex;align-items:center;min-height:44px}
.pl-end{display:flex;flex-wrap:wrap;align-items:center;gap:16px 24px;margin-top:32px}
.pl-t{width:100%;max-width:440px;border-collapse:collapse;margin-top:24px}
.pl-t th,.pl-t td{height:48px;border-top:1px solid var(--line);font-weight:400;text-align:start;vertical-align:middle}
.pl-t tr:last-child>*{border-bottom:1px solid var(--line)}
.pl-t td{text-align:end}
.pl-t .num{font-size:16px;color:var(--paper)}
.pl-t .aed{color:var(--mute);font-size:14px;margin-inline-end:8px}
.pl-p .qa-list{margin-top:16px}
.pl-dl{display:grid;gap:20px;margin-top:24px}
.pl-dl dt{font-size:14px;color:var(--mute);margin-bottom:2px}
.pl-dl dd{margin:0}
.pl-dl a{display:inline-flex;align-items:center;min-height:44px;font-size:19px}
.pl-links{display:flex;flex-wrap:wrap;gap:0 24px;margin-top:20px;padding-top:8px;border-top:1px solid var(--line)}
.pl-links a{color:var(--soft);text-decoration:none;transition:color 120ms}
.pl-links a:hover{color:var(--paper)}
${qaCss}
.hub .pl{position:static;background:none}
.hub .pl-p{display:none}
.hub .pl-p.on{display:block;position:fixed;z-index:20;left:0;right:0;bottom:0;max-height:min(72svh,640px);overflow-y:auto;overscroll-behavior:contain;padding:16px var(--m) calc(32px + env(safe-area-inset-bottom));background:var(--ink);border-top:1px solid var(--line);border-radius:20px 20px 0 0;animation:plin 240ms var(--out) 120ms both}
.hub .pl-p.on.off{animation:plout 120ms var(--in-out) both}
.hub .pl-p.on .pl-top{position:sticky;top:-16px;margin:-16px calc(-1 * var(--m)) 16px;padding:16px var(--m) 8px;background:var(--ink);z-index:1}
@keyframes plin{from{opacity:0;transform:translateY(24px)}}
@keyframes plout{to{opacity:0;transform:translateY(24px)}}

@media (min-width:900px){
  .jr section{padding-top:calc(var(--head) + 72px)}
  .jr .jr-hero{padding-top:calc(var(--head) + 104px);padding-bottom:56px;display:grid;grid-template-columns:minmax(0,1fr) minmax(320px,400px);grid-template-rows:auto 1fr;column-gap:64px;align-items:start}
  .jr-hero .words{grid-row:1/3}
  .hb{grid-column:2;grid-row:1/3;margin:0;padding:0;align-self:end}
  /* The headline fits its own column (the places take 400 px and the gap 64): between 900 and 1200 px it used to run under them. */
  .jr .jr-hero .h1{font-size:min(6rem,calc((100vw - 2 * var(--m) - 464px) / 8.4))}
  .hb::before{inset:-48px -48px -40px -48px;background:radial-gradient(farthest-side at 60% 60%,rgba(11,11,12,.88),rgba(11,11,12,.62) 64%,rgba(11,11,12,0))}
  .hb-i{grid-template-columns:44px 1fr auto;grid-template-rows:auto auto;min-height:80px;padding:14px 0;row-gap:2px}
  .hb-i .num{grid-row:1/3;align-self:start;padding-top:5px}
  .hb-i b{font-size:20px}
  .hb-i .hb-d{display:block;grid-column:2;font-size:15px;color:var(--mute);line-height:1.35}
  .hb-i svg{grid-column:3;grid-row:1/3}
  .ix .ix-l{--wh:min(220px,24lvh)}
  .ix-wave{width:200vw}
  .ix-wave svg{width:100vw}
  .ix-mark svg{width:340px}
  .st{padding:16px var(--m) 24px}
  .hub .jr section.on{padding-bottom:128px}
  .pl-p{padding:96px var(--m)}
  .hub .pl-p.on{top:var(--head);right:auto;width:min(560px,42vw);max-height:none;padding:40px var(--m) 56px;border-top:0;border-right:1px solid var(--line);border-radius:0;animation-name:plside}
  .hub .pl-p.on.off{animation-name:plsideout}
  .hub .pl-p.on .pl-top{top:-40px;margin-top:-40px;padding-top:40px}
  @keyframes plside{from{opacity:0;transform:translateX(-24px)}}
  @keyframes plsideout{to{opacity:0;transform:translateX(-24px)}}
}
@media (max-height:640px) and (max-width:899px){
  .jr .jr-hero{padding-top:calc(var(--head) + 24px)}
  .jr .jr-hero .lede{display:none}
  .hb-cta{margin-top:16px}
}
/* The dive's canvas (concepts/dive.js): over the intro's ink, fading in as the line folds into its point. */
.ix-fly{position:absolute;inset:0;width:100%;height:100%;opacity:0;animation:ixfly 220ms var(--out) forwards}
@keyframes ixfly{to{opacity:1}}
/* The scene loader: five bars on the beat (124 BPM), shown only when a scene keeps the visitor waiting. */
.jr-ld{position:absolute;left:50%;top:calc(50% + 40px);display:flex;gap:4px;align-items:center;height:20px;transform:translateX(-50%);opacity:0;transition:opacity 240ms var(--out)}
.jr-ld i{width:3px;height:100%;border-radius:2px;background:var(--paper);transform:scaleY(.25);animation:jrld .484s var(--in-out) infinite alternate;animation-delay:calc(var(--k,0) * 60ms)}
.jr-ld i:nth-child(2){--k:1}.jr-ld i:nth-child(3){--k:2}.jr-ld i:nth-child(4){--k:3}.jr-ld i:nth-child(5){--k:4}
@keyframes jrld{to{transform:scaleY(1)}}
.jr-wait .jr-ld{opacity:.85}
/* The product line under the start (wide screens; on a phone it lives in the menu and in Who we are). */
.hb-pl{display:none}
.hb-pl li{display:flex;align-items:center;gap:8px;font-size:14px;color:var(--mute)}
.hb-pl li.on{color:var(--paper)}
.pl-pd{display:grid;gap:0;margin-top:24px;border-top:1px solid var(--line)}
.pl-pd li{padding:12px 0;border-bottom:1px solid var(--line)}
.pl-pd p{margin:0;display:flex;align-items:center;gap:8px}
.pl-pd b{font-weight:500}
.pl-links{font-size:15px}
@media (min-width:900px) and (max-height:760px){.hb-i{min-height:64px;padding:8px 0}.jr .jr-hero{padding-top:calc(var(--head) + 56px)}}
@media (min-width:900px) and (min-height:720px){.hb-pl{display:flex;flex-wrap:wrap;gap:8px 20px;margin-top:28px;pointer-events:auto}}
@media (prefers-reduced-motion:reduce){.jr-stage #gl,.jr-stage .jr-still{transition:none}.ix-wave{animation:none}.jr-ld i{animation:none;transform:scaleY(.6)}}
`,
  body: `<div class="ix-l" role="dialog" aria-modal="true" aria-label="Welcome to Sonobolt" tabindex="-1" data-wf="${WF64}">
<button class="ix-skip" type="button" data-ix-go data-ix-skip>Skip intro</button>
<div class="ix-band" aria-hidden="true"><div class="ix-wave">${WAVE}</div><i class="ix-past"></i></div>
<i class="ix-line" aria-hidden="true"></i><i class="ix-dot" aria-hidden="true"></i>
<div class="ix-mark">${REVEAL}</div>
<p class="ix-cap" aria-hidden="true">Two songs. One mix.</p>
<div class="ix-ctl"><button class="btn ix-enter" type="button" data-ix-go data-ix-enter>Enter</button></div>
</div>
<div class="jr-stage" aria-hidden="true"><canvas id="gl"></canvas>${STILLS.map(still).join('')}<div class="jr-ld"><i></i><i></i><i></i><i></i><i></i></div></div>
<div class="jr">
<section data-s class="jr-hero"><div class="words">
<h1 class="h1"><span class="hb-a" style="--i:0">Bring the songs.</span><span class="hb-a" style="--i:1">We’ll play the set.</span></h1>
<p class="lede hb-a" style="--i:2">One continuous DJ mix, made from your music.</p>
<div class="hb-cta hb-a" style="--i:3"><a class="btn" href="/create/" data-own-cta data-go="create">Start a mix</a><p class="small">AED ${AED_PER_HOUR} per hour of mix.</p></div>
<ul class="hb-pl hb-a" style="--i:4" aria-label="Products">${PRODUCTS.en.map(([n, , h]) => `<li${h ? ' class="on"' : ''}>${n}<span class="pill${h ? ' pill-on' : ''}">${h ? 'Available' : 'Coming soon'}</span></li>`).join('')}</ul>
</div>
<nav class="hb" aria-label="Places"><ol class="hb-list">
${PLACES.map(placeRow).join('\n')}
</ol></nav>
</section>
<section data-s class="low" id="how"><div class="words">
<h2 class="h2">Your songs. One mix.</h2>
<p class="body">The whole DJ mix, first bar to last. No hands on the faders.</p>
</div></section>
<section data-s><div class="words">
<h2 class="h2">Then comes the hard part.</h2>
<p class="body">Two songs, one room, a few bars to share it. Sonobolt makes the handover.</p>
</div></section>
<section data-s class="low"><div class="words">
<h2 class="h2">The stage is still yours.</h2>
<p class="body">Sonobolt is for the hours when nobody is at the decks.</p>
</div></section>
<section data-s><div class="words">
<h2 class="h2">Put the phone down.</h2>
<p class="body">One file, up to ${MAX_HOURS} hours long. It plays straight through.</p>
</div></section>
<section data-s class="jr-close"><div class="words">
<h2 class="h2">Bring the songs.</h2>
<a class="btn" href="/create/" data-own-cta data-go="create">Start a mix</a>
<p class="small">AED ${AED_PER_HOUR} per hour of mix.</p>
</div></section>
</div>
<div class="st" data-st hidden>
<button class="btn btn-sm btn-line st-x" type="button" data-back>${CHEV('l')}Places</button>
<p class="st-n num" aria-hidden="true"><span data-st-n>01</span> / 05</p>
<p class="sr" aria-live="polite" data-st-say></p>
<button class="st-b" type="button" data-prev aria-label="Previous step">${CHEV('l')}</button>
<button class="st-b" type="button" data-next aria-label="Next step">${CHEV('r')}</button>
</div>
<div class="pl">
${panel('who', `<h2 class="h2" id="who-h">Started by a DJ.</h2>
<p class="lede">${LEDE}</p>
<div class="body pl-b"><p>On stage, a DJ brings the energy and reads the crowd. Sonobolt is for the hours outside it, and for music that is yours to use: your own recordings and compositions, and tracks you have commissioned or licensed.</p>
<p>You bring the songs. They come back as one continuous mix, in one file.</p></div>
<ul class="pl-pd">${PRODUCTS.en.map(([n, l, h]) => `<li><p><b>${n}</b>${h ? '' : '<span class="pill">Coming soon</span>'}</p><p class="small">${l}</p></li>`).join('')}</ul>
<p class="pl-more"><a class="link" href="/about/">Read the story</a></p>`)}
${panel('pricing', `<h2 class="h2" id="pricing-h">AED ${AED_PER_HOUR} per hour of mix.</h2>
<p class="lede">Any length up to ${MAX_HOURS} hours. Always one file. No subscription.</p>
<table class="pl-t"><caption class="sr">Price by length of mix</caption><tbody>
${hours.map((h) => `<tr><th scope="row">${h} ${h === 1 ? 'hour' : 'hours'}</th><td><span class="aed">AED</span><span class="num">${aed(h * 60)}</span></td></tr>`).join('')}
</tbody></table>
<div class="body pl-b"><p>You see a quote before you order, and that quote is the most you can pay. The final price follows the length we deliver, by the minute.</p></div>
<div class="pl-end"><a class="btn" href="/create/" data-go="create">Start a mix</a><a class="link" href="/pricing/">How pricing works</a></div>`)}
${panel('questions', `<h2 class="h2" id="questions-h">Questions</h2>
<div class="qa-list">
${QUESTIONS.map(pick).join('\n')}
</div>
<p class="pl-more"><a class="link" href="/questions/">All questions</a></p>`)}
${panel('contact', `<h2 class="h2" id="contact-h">Contact</h2>
<dl class="pl-dl">
<div><dt>Email</dt><dd><a class="link" href="mailto:support@sonobolt.com">support@sonobolt.com</a></dd></div>
<div><dt>Phone</dt><dd><a class="link num" href="tel:+971567918605">+971 56 791 8605</a></dd></div>
<div><dt>Company</dt><dd class="body">quotesdone technologies, Botanica, Jumeirah Village Circle (JVC), Dubai, United Arab Emirates</dd></div>
</dl>
<p class="pl-more"><a class="link" href="/contact/">Write to us</a></p>
<ul class="pl-links"><li><a href="/terms/">Terms</a></li><li><a href="/privacy/">Privacy</a></li><li><a href="/copyright/">Copyright</a></li><li><a href="/terms/#refunds">Refunds</a></li></ul>`)}
</div>`,
  script: `<script type="module" src="${assets.journey.entry}"></script>`,
});
