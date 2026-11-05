const ROWS = [
  ['1 hour', '100'], ['2 hours', '200'], ['3 hours', '300'], ['4 hours', '400'], ['6 hours', '600'], ['8 hours', '800'],
];

export default {
  path: 'pricing',
  title: 'Pricing',
  description: 'AED 100 per hour of mix. Any length up to 8 hours, always one file.',
  current: 'pricing',
  script: '<script type="module" src="/js/rest.js"></script>',
  css: `
.pr-top{display:grid;gap:28px;justify-items:start}
.pr-top .lede{margin:0}
.pr-cta{display:grid;justify-items:start}
[data-minizip]:not(:empty){margin-top:16px}
.pr-end .link{display:inline-flex;align-items:center;min-height:44px}
.pr-table{width:100%;max-width:640px;border-collapse:collapse;margin-top:56px}
.pr-table th,.pr-table td{text-align:left;font-weight:400;padding:0;height:56px;border-top:1px solid var(--line);vertical-align:middle}
.pr-table thead th{height:44px;font-size:15px;color:var(--mute)}
.pr-table tbody tr:last-child>*{border-bottom:1px solid var(--line)}
.pr-table td{text-align:right;font-size:20px}
.pr-table td .num{font-size:20px;color:var(--paper)}
.pr-table td .aed{color:var(--mute);font-size:15px;margin-right:8px}
.pr-table thead th:last-child{text-align:right}
.pr-table tbody th{font-size:20px;color:var(--paper);font-weight:500}
.pr-row{display:grid;gap:16px;padding-top:32px;border-top:1px solid var(--line)}
.pr-row+.pr-row{margin-top:48px}
.pr-row p{margin:0}
.pr-row p+p{margin-top:14px}
.pr-list{display:grid;border-top:1px solid var(--line)}
.pr-list li{padding:14px 0;border-bottom:1px solid var(--line)}
.pr-end{margin-top:64px;display:grid;gap:24px;justify-items:start}
@media (min-width:900px){
  .pr-top{gap:36px}
  .pr-table{margin-top:96px}
  .pr-table td,.pr-table td .num,.pr-table tbody th{font-size:26px}
  .pr-table thead th{font-size:16px}
  .pr-table th,.pr-table td{height:72px}
  .pr-row{grid-template-columns:5fr 7fr;gap:48px;padding-top:40px}
  .pr-row+.pr-row{margin-top:64px}
  .pr-row>div{max-width:60ch}
  .pr-list li{padding:18px 0}
  .pr-end{margin-top:96px}
}`,
  body: `<div class="page">
<div class="pr-top">
<h1 class="h1"><span>AED 100</span> <span>per hour</span> <span>of mix.</span></h1>
<p class="lede">Any length up to 8 hours. Always one file. No subscription.</p>
<div class="pr-cta">
<a class="btn" href="/create/" data-own-cta>Start a mix</a>
<div data-minizip></div>
</div>
</div>

<table class="pr-table">
<caption class="sr">Price by length of mix</caption>
<thead><tr><th scope="col">Length</th><th scope="col">Price</th></tr></thead>
<tbody>
${ROWS.map(([l, p]) => `<tr><th scope="row">${l}</th><td><span class="aed">AED</span><span class="num">${p}</span></td></tr>`).join('\n')}
</tbody>
</table>

<section class="sect pr-row" aria-labelledby="inc">
<h2 class="h3" id="inc">What's included</h2>
<ul class="pr-list">
<li>One continuous DJ mix in a single file.</li>
<li>A tracklist with the BPM, key and energy of every song.</li>
<li>Your choice of style, running order and shape, or leave those to us.</li>
<li>A private download link, by email, open for 24 hours.</li>
<li>A new run or a refund if the mix is faulty.</li>
</ul>
</section>

<section class="pr-row" aria-labelledby="how">
<h2 class="h3" id="how">How the price is worked out</h2>
<div class="body">
<p>You see a quote before you order, and that quote is the most you can pay.</p>
<p>The final price follows the length we deliver, by the minute. A three-hour order is quoted at AED 300. If the mix arrives at 2 hours 52 minutes, you pay AED 286.67. If it runs longer than you ordered, you still pay AED 300.</p>
<p>Nothing is added at checkout.</p>
</div>
</section>

<section class="pr-row" aria-labelledby="nopay">
<h2 class="h3" id="nopay">When you don't pay</h2>
<div class="body">
<p>If a mix can't be made, or we decide not to deliver it, or we can't get your link to you, the order is cancelled and you owe nothing. Anything already collected for it comes back to you.</p>
</div>
</section>

<section class="pr-row" aria-labelledby="h24">
<h2 class="h3" id="h24">The 24 hours</h2>
<div class="body">
<p>Your link stays open for 24 hours from the moment we send it. After that the mix is deleted, and we keep no backup, so it can't be restored. To have it again, you would upload your songs and pay for a new mix.</p>
<p>Please download it when it arrives.</p>
<p>If the link doesn't work or the mix is faulty, that's on us, and you won't pay twice. <a class="link" href="/contact/">Tell us</a>, ideally before the link closes.</p>
</div>
</section>

<div class="pr-end">
<a class="link" href="/questions/">More questions</a>
<a class="btn" href="/create/">Start a mix</a>
</div>
</div>`,
};
