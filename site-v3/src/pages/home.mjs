import { MAX_HOURS, AED_PER_HOUR } from '../limits.js';
// Home: one canvas behind the words, four scenes in a row (Desk, Lock, Driver, Range), then the close.
// The scenes run from concepts/journey.js. With reduced motion, Save-Data or no WebGL2, each section shows a still instead.
// Words are real text in normal flow: they paint first and scroll with the page whatever the canvas does.

// One still per section, phone and wide, rendered from the scenes by tools/stills.mjs.
const STILLS = ['desk-hero', 'desk-meter', 'lock', 'driver', 'range', 'close'];
const still = (n, i) => {
  const a = i === 0 ? '' : 'data-';
  return `<div class="jr-still${i === 0 ? ' on' : ''}"><picture><source media="(min-aspect-ratio: 1/1)" ${a}srcset="/assets/scenes/${n}-wide.webp"><img ${a}src="/assets/scenes/${n}-phone.webp" alt="" decoding="async"${i === 0 ? ' fetchpriority="high"' : ''}></picture></div>`;
};

export default (assets) => ({
  path: '',
  title: 'Sonobolt. Bring the songs. We’ll play the set.',
  description: `One continuous DJ mix, made from your music. AED ${AED_PER_HOUR} per hour of mix.`,
  head: [
    '<link rel="preload" as="image" href="/assets/scenes/desk-hero-phone.webp" media="(max-aspect-ratio: 1/1)" fetchpriority="high">',
    '<link rel="preload" as="image" href="/assets/scenes/desk-hero-wide.webp" media="(min-aspect-ratio: 1/1)" fetchpriority="high">',
  ].join('\n'),
  css: `
.jr-stage{position:fixed;inset:0 0 auto 0;height:100lvh;z-index:0;pointer-events:none;background:var(--ink)}
#gl{position:absolute;inset:0;width:100%;height:100%;opacity:0;transition:opacity 200ms var(--out)}
.jr-still{position:absolute;inset:0;opacity:0;transition:opacity 150ms linear}
.jr-still.on{opacity:1}
.jr-still img{width:100%;height:100%;object-fit:cover}
.jr-live #gl{opacity:1}
.jr-live .jr-still{opacity:0;transition:opacity 300ms linear,visibility 0s 300ms;visibility:hidden}
.jr-still-mode #gl{display:none}
.jr{position:relative;z-index:1;pointer-events:none}
.jr section{min-height:112lvh;display:flex;flex-direction:column;padding:calc(var(--head) + 40px) var(--m) 40px;max-width:var(--max);margin:0 auto}
.jr .jr-hero{min-height:100lvh;padding-top:calc(var(--head) + 64px)}
.jr .low{justify-content:flex-end;padding-bottom:calc(max(36px,env(safe-area-inset-bottom)) + 8lvh)}
.jr .jr-close{min-height:100lvh;justify-content:center}
.jr .words{position:relative;max-width:48rem;pointer-events:auto}
.jr .words::before{content:"";position:absolute;z-index:-1;inset:-44px calc(-1 * var(--m));background:radial-gradient(farthest-side at 36% 50%,rgba(11,11,12,.86),rgba(11,11,12,.6) 60%,rgba(11,11,12,0));pointer-events:none}
.jr .h1{font-size:min(6rem,calc((100vw - 2 * var(--m)) * .118))}
.jr .h2{margin-bottom:12px}
.jr .lede{margin-top:16px;color:var(--paper)}
.jr .btn{margin-top:28px}
.jr .small{margin-top:12px;color:var(--soft)}
.jr .body{color:var(--paper)}
.jr h1,.jr h2,.jr .body,.jr .lede,.jr .small{text-shadow:0 0 22px rgba(11,11,12,.7),0 1px 2px rgba(11,11,12,.6)}
.jr-hud{position:fixed;left:8px;bottom:8px;z-index:50;margin:0;padding:8px 10px;border-radius:8px;background:rgba(11,11,12,.86);color:var(--paper);font:500 11px/1.45 var(--mono);pointer-events:none;white-space:pre}
@media (min-width:900px){
  .jr section{padding-top:calc(var(--head) + 72px)}
  .jr .jr-hero{padding-top:calc(var(--head) + 104px)}
}
@media (prefers-reduced-motion:reduce){.jr-stage #gl,.jr-stage .jr-still{transition:none}}
`,
  body: `<div class="jr-stage" aria-hidden="true"><canvas id="gl"></canvas>${STILLS.map(still).join('')}</div>
<div class="jr">
<section data-s class="jr-hero"><div class="words">
<h1 class="h1"><span>Bring the songs.</span><span>We’ll play the set.</span></h1>
<p class="lede">One continuous DJ mix, made from your music.</p>
<a class="btn" href="/create/" data-own-cta>Start a mix</a>
<p class="small">AED ${AED_PER_HOUR} per hour of mix.</p>
</div></section>
<section data-s class="low"><div class="words">
<h2 class="h2">Your songs. One mix.</h2>
<p class="body">The whole DJ mix, first bar to last. No hands on the faders.</p>
</div></section>
<section data-s><div class="words">
<h2 class="h2">Then comes the hard part.</h2>
<p class="body">Two songs, one room, a few bars to share it. Sonobolt sets the tempo and builds the transition between them.</p>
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
<a class="btn" href="/create/" data-own-cta>Start a mix</a>
<p class="small">AED ${AED_PER_HOUR} per hour of mix.</p>
</div></section>
</div>`,
  script: `<script type="module" src="${assets.journey.entry}"></script>`,
});
