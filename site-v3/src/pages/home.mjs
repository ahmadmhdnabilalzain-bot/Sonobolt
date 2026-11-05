// Home: an index while the site is under development. Four concept prototypes and the working pages.
import { WORDMARK_PATH, WORDMARK_VIEW } from '../chrome.mjs';

const CONCEPTS = [
  ['Desk', '/concepts/desk/', 'A DJ mixer in close-up. Faders, knobs and meters move by themselves from a real mix.'],
  ['Lock', '/concepts/lock/', 'Two songs as waveforms, running to one line until their beats meet.'],
  ['Driver', '/concepts/driver/', 'The sound leaves through a speaker cone.'],
  ['Range', '/concepts/range/', 'A whole set, seen as a landscape.'],
];
const PAGES = [
  ['Create a mix', '/create/', 'Sample data only. Nothing is uploaded or charged.'],
  ['Pricing', '/pricing/', 'AED 100 per hour of mix.'],
  ['Questions', '/questions/', ''],
  ['About', '/about/', ''],
  ['Terms', '/terms/', ''],
  ['Privacy', '/privacy/', ''],
  ['Copyright', '/copyright/', ''],
  ['Contact', '/contact/', ''],
];

export default {
  path: '',
  title: 'Sonobolt. Under development.',
  description: 'Sonobolt is under development. Four concept prototypes and the working pages.',
  css: `
.ix-top{display:grid;gap:24px;justify-items:start}
.ix-wm{height:clamp(40px,11vw,88px);width:auto;fill:var(--paper)}
.ix-top .lede{margin:0}
.ix-sec{margin-top:64px;display:grid;gap:20px}
.ix-sec h2{font-size:15px;font-weight:400;color:var(--mute)}
.ix-list{display:grid;border-top:1px solid var(--line)}
.ix-list a{display:grid;gap:4px;padding:18px 0;border-bottom:1px solid var(--line);text-decoration:none;min-height:56px;transition:background-color 120ms}
.ix-list b{font-weight:500;font-size:21px;letter-spacing:-.005em}
.ix-list span{color:var(--mute);font-size:15px;text-wrap:pretty}
.ix-list a:hover b{text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:.2em}
.ix-note{max-width:60ch}
@media (min-width:900px){
  .ix-sec{margin-top:96px;grid-template-columns:4fr 8fr;gap:48px}
  .ix-list b{font-size:26px}
  .ix-list span{font-size:16px}
  .ix-list a{grid-template-columns:1fr 2fr;align-items:baseline;gap:32px;padding:22px 0}
}`,
  body: `<div class="page">
<div class="ix-top">
<h1 class="ix-h"><svg class="ix-wm" viewBox="${WORDMARK_VIEW}" role="img" aria-label="Sonobolt"><path d="${WORDMARK_PATH}"/></svg></h1>
<p class="lede">Under development. One continuous DJ mix, made from your songs. The site is still being built, and this page lists what exists so far.</p>
</div>

<section class="ix-sec" id="concepts" aria-labelledby="ix-c">
<div><h2 id="ix-c">Four concept prototypes</h2><p class="small ix-note">Each runs on the measured levels of one real mix. There is no sound in them.</p></div>
<div class="ix-list">
${CONCEPTS.map(([n, h, t]) => `<a href="${h}"><b>${n}</b><span>${t}</span></a>`).join('\n')}
</div>
</section>

<section class="ix-sec" id="pages" aria-labelledby="ix-p">
<div><h2 id="ix-p">Pages</h2></div>
<div class="ix-list">
${PAGES.map(([n, h, t]) => `<a href="${h}"><b>${n}</b><span>${t}</span></a>`).join('\n')}
</div>
</section>
</div>`,
};
