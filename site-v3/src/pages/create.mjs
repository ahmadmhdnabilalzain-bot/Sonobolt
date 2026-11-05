// Create a mix. The screen is built by src/create/app.js; words from APP-MICROCOPY.md. No WebGL here.
const css = `
.app-page{padding-bottom:160px}
.ap{max-width:640px;transition:opacity 160ms linear}
.ap-head{display:grid;gap:14px;margin-bottom:28px}
.drop{display:grid;gap:12px;padding:0 0 4px;border-radius:20px;transition:box-shadow 160ms var(--out)}
.drop.over{box-shadow:0 0 0 1px var(--paper),0 0 0 8px rgba(244,244,242,.05)}
.drop-zip{height:88px;margin:0 calc(-1*var(--m));position:relative}
.drop-zip canvas{position:absolute;inset:0;width:100%;height:100%}
.drop-t{font-size:19px;font-weight:500;margin-top:6px}
.drop-b{display:flex;flex-wrap:wrap;gap:10px;margin:6px 0 4px}
.drop-b .btn{cursor:pointer}
.drop.compact .small{display:none}
.drop.compact .drop-t{display:none}
.up{display:grid;gap:6px;margin-top:20px}
.up-note{font-size:15px;color:var(--soft)}
.up-prog{color:var(--paper);min-height:22px;font-variant-numeric:tabular-nums;font-size:15px}
.up-x{justify-self:start;font-size:15px;min-height:44px}
.note-line{margin-top:16px;font-size:15px;color:var(--soft)}
.list-h{margin-top:24px;padding-bottom:10px;border-bottom:1px solid var(--line);color:var(--soft);font-size:15px;font-variant-numeric:tabular-nums}
.rows{display:block}
.row{display:grid;grid-template-rows:0fr;transition:grid-template-rows 240ms var(--out),opacity 160ms linear}
.row.in{grid-template-rows:1fr}
.row.out{transition-duration:160ms}
.row-in{overflow:hidden;min-height:0}
.row-b{display:grid;grid-template-columns:minmax(0,1fr) auto 32px;gap:4px 10px;align-items:center;padding:11px 0 10px;border-bottom:1px solid var(--line)}
.row-t{font-size:15px;font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;transform:translateX(8px);opacity:0;transition:transform 240ms var(--out),opacity 240ms var(--out)}
.row.in .row-t{transform:none;opacity:1}
.row-x{justify-self:end;width:32px;height:32px;position:relative;color:var(--mute);display:grid;place-items:center}
.row-x span{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.row-x::before,.row-x::after{content:"";position:absolute;width:12px;height:1.5px;background:currentColor;border-radius:1px;transform:rotate(45deg)}
.row-x::after{transform:rotate(-45deg)}
.row-x:hover{color:var(--paper)}
.row.refused .row-b{grid-template-columns:minmax(0,1fr) 32px}
.row.refused .row-f{grid-column:1/-1;grid-row:2;justify-content:flex-start;white-space:normal;flex-wrap:wrap}
.row.refused .row-x{grid-column:2;grid-row:1}
.row canvas{grid-column:1/-1;width:100%;height:18px;display:block}
.row-f{display:flex;gap:0 5px;min-height:18px;color:var(--soft);align-items:baseline;justify-content:flex-end;white-space:nowrap;font-size:11.5px}
.row-f span{opacity:0;transform:translateY(4px);transition:opacity 200ms linear,transform 200ms var(--out)}
.row-f.on span{opacity:1;transform:none}
.row-f.on span:nth-child(2){transition-delay:50ms}.row-f.on span:nth-child(3){transition-delay:100ms}.row-f.on span:nth-child(4){transition-delay:150ms}.row-f.on span:nth-child(5){transition-delay:200ms}.row-f.on span:nth-child(6){transition-delay:250ms}
.row-f .st{font-family:var(--sans);font-size:14px;color:var(--mute);white-space:normal}
.hd-cta{display:none}
.retry{font-family:var(--sans);font-size:14px;margin-left:6px;min-height:24px}
.rows.clip .row:nth-child(n+6){display:none}
.rows-all{display:block;font-size:15px;min-height:44px;margin-top:4px}
.prev-more{font-size:14px}
.stick{position:fixed;left:0;right:0;bottom:0;z-index:20;display:flex;align-items:center;justify-content:space-between;gap:14px;background:var(--ink);border-top:1px solid var(--line);padding:10px var(--m) max(10px,env(safe-area-inset-bottom));animation:trin 240ms var(--out)}
.stick-s{font-size:15px;font-weight:500;font-variant-numeric:tabular-nums}
.drop-zip canvas,.pin canvas{-webkit-mask-image:linear-gradient(90deg,transparent,#000 4%,#000 96%,transparent);mask-image:linear-gradient(90deg,transparent,#000 4%,#000 96%,transparent)}
.est{margin-top:10px}
.opts{display:grid;gap:30px;margin-top:40px}
.o{display:grid;gap:10px}
.o legend{padding:0;margin-bottom:6px;font-size:17px;font-weight:500}
.o .mz{margin:6px 0 0;max-width:none}
.mz-out{font-size:24px;font-weight:500;font-variant-numeric:tabular-nums;letter-spacing:-.01em}
.need{min-height:20px}
.quote{font-size:17px;font-weight:500}
.go2{display:flex;gap:14px;align-items:center;flex-wrap:wrap}
.go2 .link{min-height:44px}
.sum{display:grid;border-top:1px solid var(--line)}
.sum>div{display:flex;justify-content:space-between;gap:16px;padding:13px 0;border-bottom:1px solid var(--line);font-size:16px}
.sum dt{color:var(--mute)}
.total{font-size:clamp(40px,12vw,64px);line-height:1;font-weight:500;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.stages{display:grid;gap:0;margin-bottom:24px}
.stages li{display:grid;gap:2px;padding:12px 0;border-top:1px solid var(--line);color:var(--mute);transition:color 200ms linear}
.stages li b{font-weight:500;font-size:16px}
.stages li span{font-size:14px;display:none}
.stages li.on{color:var(--paper)}
.stages li.on span{display:block;color:var(--soft)}
.stages li.past{color:var(--soft)}
.quiet .row-b{opacity:.6}
.rows.gone{opacity:0;transition:opacity 400ms linear}
.rows.collapse .row{grid-template-rows:0fr;transition-duration:240ms}
.pin{position:fixed;left:0;right:0;bottom:0;z-index:20;background:rgba(11,11,12,.94);border-top:1px solid var(--line);padding:10px var(--m) max(10px,env(safe-area-inset-bottom));display:grid;grid-template-columns:1fr auto;gap:0 12px;align-items:center}
.pin canvas{grid-column:1/-1;width:calc(100% + 2*var(--m));margin:0 calc(-1*var(--m));height:84px;order:3}
.pin-l{font-size:15px;font-weight:500;transition:opacity 200ms linear;min-height:22px}
.pin-w{font-size:13px;color:var(--mute);min-height:44px;text-align:right}
.bar-end canvas{width:100%;height:96px;margin:12px 0 22px;display:block}
.done{display:grid;gap:18px;justify-items:start}
.done>.btn{width:100%}
.done-f{color:var(--soft);font-size:15px;font-variant-numeric:tabular-nums}
.linkrow{font-size:15px;color:var(--soft)}
.linkrow{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:2px}
.done .field{width:100%}
.sectm{margin-top:18px}
.tracks{width:100%}
.tracks li{display:grid;grid-template-columns:52px 1fr;gap:2px 8px;padding:10px 0;border-top:1px solid var(--line);animation:trin 200ms var(--out) both;animation-delay:calc(var(--i)*50ms)}
.tr-at{color:var(--mute);padding-top:3px}
.tr-n{font-size:15px;font-weight:500}
.tr-f{grid-column:2;color:var(--soft)}
@keyframes trin{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.dlg{background:var(--raise);color:var(--paper);border:1px solid var(--line);border-radius:20px;padding:24px;max-width:min(420px,calc(100vw - 40px));display:none;gap:14px}
.dlg[open]{display:grid;animation:trin 220ms var(--out)}
.dlg::backdrop{background:rgba(0,0,0,.6)}
.tools{margin-top:56px;border-top:1px solid var(--line);padding-top:14px;font-size:15px;color:var(--soft)}
.tools summary{cursor:pointer;min-height:44px;display:flex;align-items:center}
.tools-b{display:flex;flex-wrap:wrap;gap:8px;padding:6px 0 0}
@media (min-width:900px){
  .drop-zip{margin:0 0 4px}
  .pin{padding-left:max(var(--m),calc((100vw - 1440px)/2 + var(--m)));padding-right:max(var(--m),calc((100vw - 1440px)/2 + var(--m)))}
  .pin canvas{width:100%;margin:0}
  .row-b{grid-template-columns:minmax(0,1.1fr) minmax(0,1.3fr) 200px 32px;gap:16px}
  .row canvas{grid-column:2;grid-row:1;height:24px}
  .row-f{grid-column:3;grid-row:1;font-size:12px}
  .row-x{grid-column:4;grid-row:1}
  .done>.btn{width:auto}
  .tracks li{grid-template-columns:64px 1fr auto;align-items:baseline}
  .tr-f{grid-column:auto}
}
`;

export default {
  path: 'create',
  title: 'Start a mix',
  description: 'Bring your songs. One DJ mix, up to 8 hours long, in a single file. AED 100 per hour of mix.',
  css,
  body: `<div class="page app-page">
<section class="ap" data-app aria-live="off"><noscript><h1 class="h2">New mix</h1><p class="lede" style="margin-top:12px">This screen needs JavaScript to read your songs.</p></noscript></section>
<div class="ap" data-tools hidden></div>
</div>`,
  noFooter: true,
  head: '',
  script: '<script type="module" src="/js/create.js"></script>',
};
