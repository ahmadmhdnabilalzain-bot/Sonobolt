import { listHtml } from '../pages-js/mixes.js';

export default {
  path: 'my-mixes',
  title: 'My mixes',
  description: 'Your mixes, and when each link closes.',
  css: `
.mx-top{display:grid;gap:24px;justify-items:start}
.mx-tools{margin-top:24px}
.mx-tools[hidden]{display:none}
.mx-tools .btn{min-height:44px}
.mx{margin-top:40px;max-width:760px;border-bottom:1px solid var(--line)}
.mx[hidden]{display:none}
.mx-r{display:grid;gap:16px;justify-items:start;padding:24px 0;border-top:1px solid var(--line);animation:mxin 240ms var(--out) both;animation-delay:calc(var(--i)*50ms)}
.mx-st{margin:0;font-size:21px;font-weight:500;line-height:1.25;letter-spacing:-.005em}
.mx-sum{margin:4px 0 0;font-size:15px;color:var(--mute)}
.mx .num{font-size:.84em}
.mx-r .btn{min-height:44px;padding:0 22px;font-size:16px}
.mx-note{margin:0;font-size:14px;color:var(--soft);grid-column:1/-1}
.mx-note[hidden]{display:none}
.mx-empty{margin-top:40px;max-width:760px;display:grid;gap:24px;justify-items:start;padding-top:24px;border-top:1px solid var(--line);animation:mxin 240ms var(--out) both}
.mx-empty[hidden]{display:none}
.mx-empty p{margin:0}
@keyframes mxin{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
@media (min-width:900px){
  .mx{margin-top:56px}
  .mx-r{grid-template-columns:1fr auto;align-items:center;gap:8px 32px;padding:28px 0}
  .mx-st{font-size:26px}
  .mx-sum{font-size:16px}
  .mx-note{grid-column:1/-1}
}`,
  script: '<script type="module" src="/js/mixes.js"></script>',
  body: `<div class="page">
<div class="mx-top">
<h1 class="h1"><span>My mixes</span></h1>
<p class="preview"><span><b>Preview.</b> Sample mixes. Accounts aren't built yet.</span></p>
</div>
<div class="mx-tools" data-tools hidden><button class="btn btn-line btn-sm" type="button">Show empty state</button></div>
<ul class="mx" data-list>${listHtml()}</ul>
<div class="mx-empty" data-empty hidden>
<p class="lede">No mixes yet. Bring the songs, and your first one will appear here.</p>
<a class="btn" href="/create/">Start a mix</a>
</div>
</div>`,
};
