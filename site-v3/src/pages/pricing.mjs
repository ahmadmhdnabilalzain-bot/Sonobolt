import { MAX_HOURS, AED_PER_HOUR, aed } from '../limits.js';
import { stage, stageHead } from './_stage.mjs';
import { icon } from '../icons.mjs';
// Pricing: the price, the price of each length (a line that grows with the length), what is included, how the final price
// is worked out (the page's own example as a receipt), when you pay nothing, and the 24-hour link. Facts as before (#268).
const ROWS = [1, 2, 3, 4, 6, 8].filter((h) => h <= MAX_HOURS).map((h) => [h, `${h} ${h === 1 ? 'hour' : 'hours'}`, aed(h * 60)]);
const INCLUDED = [
  ['file', 'One continuous DJ mix in a single file.'],
  ['list', 'A tracklist with the BPM, key and energy of every song.'],
  ['dial', 'Your choice of style, running order and shape, or leave those to us.'],
  ['link', 'A private download link, by email, open for 24 hours.'],
  ['shield', 'A new run or a refund if the mix is faulty.'],
];

export default {
  path: 'pricing',
  // Title and description: src/seo.mjs.
  sticky: true,
  current: 'pricing',
  head: stageHead('vinyl'),
  css: `
.pr-table{width:100%;border-collapse:collapse}
.pr-table th,.pr-table td{padding:0;border-top:1px solid var(--line);vertical-align:middle;font-weight:400}
.pr-table tbody tr:last-child>*{border-bottom:1px solid var(--line)}
.pr-table thead th{height:44px;font-size:15px;color:var(--mute);text-align:start}
.pr-table thead th:last-child,.pr-table td{text-align:end}
.pr-table tbody th{height:88px;text-align:start;font-size:20px;font-weight:500;color:var(--paper)}
.pr-table tbody th span{display:block}
.pr-bar{display:block;height:3px;margin-top:12px;width:calc(var(--f) * 100%);background:linear-gradient(90deg,var(--paper),rgba(244,244,242,.35));border-radius:2px;transform-origin:0 50%}
[dir=rtl] .pr-bar{transform-origin:100% 50%}
[data-rv].wait .pr-bar{transform:scaleX(0)}
[data-rv].in .pr-bar{transition:transform 1.1s var(--out) calc(240ms + var(--k) * 120ms)}
.pr-table td .num{font-size:26px;color:var(--paper)}
.pr-table td .aed{color:var(--mute);font-size:15px;margin-inline-end:8px}
.rcpt{display:grid;margin-top:20px}
.rcpt>div{display:flex;align-items:baseline;justify-content:space-between;gap:16px;padding:14px 0;border-top:1px solid var(--line)}
.rcpt>div:first-child{border-top:0;padding-top:0}
.rcpt>div:last-child{padding-bottom:0}
.rcpt dt{color:var(--mute);font-size:15px}
.rcpt dd{margin:0;font-family:var(--mono);font-size:18px;font-variant-numeric:tabular-nums;color:var(--paper)}
.rcpt .pay dd{font-size:24px}
.pr-note{margin-top:18px;color:var(--soft)}
.end{position:relative;display:flex;flex-wrap:wrap;gap:16px 28px;align-items:center;margin-top:96px;padding-top:40px}
.end::before{content:"";position:absolute;inset:0 0 auto 0;height:1px;background:var(--line);transform-origin:0 50%}
.end .link{display:inline-flex;align-items:center;min-height:44px}
@media (min-width:900px){
  .pr-table tbody th{height:104px;font-size:26px}
  .pr-table td .num{font-size:34px}
  .rcpt dd{font-size:20px}.rcpt .pay dd{font-size:30px}
  .end{margin-top:140px;padding-top:56px}
}`,
  body: `${stage({
    id: 'vinyl', motif: 'range', pos: '55% 70%',
    h1: `<h1 class="h1"><span>AED ${AED_PER_HOUR}</span> <span>per hour</span> <span>of mix.</span></h1>`,
    lede: `<p class="lede">Any length up to ${MAX_HOURS} hours. Always one file. No subscription.</p>`,
    cta: '<div class="stg-cta"><a class="btn" href="/create/" data-own-cta>Start a mix</a></div>',
  })}
<div class="pg-b">
<section class="sec" data-rv aria-labelledby="len">
<h2 class="h3 sec-h" id="len">${icon('clock')}The price of each length</h2>
<table class="pr-table">
<caption class="sr">Price by length of mix</caption>
<thead><tr><th scope="col">Length</th><th scope="col">Price</th></tr></thead>
<tbody>
${ROWS.map(([h, l, p], k) => `<tr><th scope="row"><span>${l}</span><i class="pr-bar" style="--f:${(h / MAX_HOURS).toFixed(3)};--k:${k}" aria-hidden="true"></i></th><td><span class="aed">AED</span><span class="num">${p}</span></td></tr>`).join('\n')}
</tbody>
</table>
</section>

<section class="sec" data-rv aria-labelledby="inc">
<h2 class="h3 sec-h" id="inc">${icon('file')}What's included</h2>
<ul class="rows">
${INCLUDED.map(([i, t]) => `<li>${icon(i)}<span>${t}</span></li>`).join('\n')}
</ul>
</section>

<section class="sec" data-rv aria-labelledby="how">
<h2 class="h3 sec-h" id="how">${icon('coin')}How the price is worked out</h2>
<div>
<p class="body">You see a quote before you order, and that quote is the most you can pay.</p>
<p class="body pr-note">The final price follows the length we deliver, by the minute. A three-hour order is quoted at AED ${aed(180)}. If the mix arrives at 2 hours 52 minutes, you pay AED ${aed(172)}. If it runs longer than you ordered, you still pay AED ${aed(180)}.</p>
<dl class="card rcpt" aria-label="The example above">
<div><dt>Quoted, 3 hours</dt><dd>AED ${aed(180)}</dd></div>
<div><dt>Delivered</dt><dd>2 h 52 min</dd></div>
<div class="pay"><dt>You pay</dt><dd>AED ${aed(172)}</dd></div>
</dl>
<p class="body pr-note">Nothing is added at checkout.</p>
</div>
</section>

<section class="sec" data-rv aria-labelledby="nopay">
<h2 class="h3 sec-h" id="nopay">${icon('shield')}When you don't pay</h2>
<div class="body">
<p>If a mix can't be made, or we decide not to deliver it, or we can't get your link to you, the order is cancelled and you owe nothing. Anything already collected for it comes back to you.</p>
</div>
</section>

<section class="sec" data-rv aria-labelledby="h24">
<h2 class="h3 sec-h" id="h24">${icon('link')}The 24 hours</h2>
<div class="body">
<p>Your link stays open for 24 hours from the moment we send it. After that the mix is deleted, and we keep no backup, so it can't be restored. To have it again, you would upload your songs and pay for a new mix.</p>
<p>Please download it when it arrives.</p>
<p>If the link doesn't work or the mix is faulty, that's on us, and you won't pay twice. <a class="link" href="/contact/">Tell us</a>, ideally before the link closes.</p>
</div>
</section>

<div class="end" data-rv>
<a class="btn" href="/create/" data-own-cta>Start a mix</a>
<a class="link" href="/questions/">More questions</a>
</div>
</div>`,
};
