// The styles of the app pages, on top of site.css. Moved from the older create / my-mixes pages; the track rows lost
// their loudness bars (they were drawn from invented numbers) and the fixed progress bar became a line in the header.
import { formCss } from '../pages/_md.mjs';

// The living canvas behind every app page (src/app/world/). The words sit in flow above it; the scrim keeps them on ink.
// Phone: the world runs full screen behind the words (owner, 9 Nov 2026), quietening as the page scrolls into the reading
// (the canvas's opacity, set by the world). Desktop: the words own the reading side (left, or right in Arabic), the world the other.
// Until the first frame is drawn, and wherever WebGL is missing, the page is the plain ink it was.
export const worldCss = `.world{position:fixed;top:0;left:0;width:100%;height:100lvh;z-index:0;pointer-events:none;opacity:0}
.w-live .world{opacity:1;animation:w-in 300ms var(--out)}
@keyframes w-in{from{opacity:0}}
.world-scrim{position:fixed;inset:0;z-index:0;pointer-events:none;display:none;background:linear-gradient(180deg,rgba(11,11,12,.62) 0,rgba(11,11,12,.2) calc(var(--head) + 40px),rgba(11,11,12,.32) 38%,rgba(11,11,12,.72) 70%,rgba(11,11,12,.86) 100%)}
.w-live .world-scrim{display:block}
.world-scrim.hero{background:linear-gradient(180deg,rgba(11,11,12,.66) 0,rgba(11,11,12,.42) 36%,rgba(11,11,12,.08) 58%,rgba(11,11,12,.3) 100%)}
main{position:relative;z-index:1}
.w-live .ap-head h1,.w-live .auth h1,.w-live .mx-top h1{text-shadow:0 1px 24px rgba(11,11,12,.6)}
@media (min-width:900px){
  .world-scrim{background:linear-gradient(180deg,rgba(11,11,12,.5) 0,rgba(11,11,12,0) calc(var(--head) + 24px)),linear-gradient(90deg,rgba(11,11,12,.93) 0,rgba(11,11,12,.86) 600px,rgba(11,11,12,0) 1040px)}
  html[dir=rtl] .world-scrim{background:linear-gradient(180deg,rgba(11,11,12,.5) 0,rgba(11,11,12,0) calc(var(--head) + 24px)),linear-gradient(270deg,rgba(11,11,12,.93) 0,rgba(11,11,12,.86) 600px,rgba(11,11,12,0) 1040px)}
}
@media (prefers-reduced-motion:reduce){.w-live .world{animation:none}}
`;

export const auth = `${formCss}
.auth{display:grid;gap:28px;justify-items:start}
.auth .lede{margin:0}
.auth .form{width:100%}
.auth .note{font-size:14px;color:var(--soft);max-width:65ch}
.auth .docs{display:flex;flex-wrap:wrap;gap:10px}
.auth .docs a.done{box-shadow:inset 0 0 0 1px var(--paper)}
.auth .docs a{cursor:pointer}
.auth .stmt span{display:block}
.auth .stmt .other{margin-top:6px;color:var(--mute);font-size:14px}
.auth .tick input:disabled{opacity:.4;cursor:not-allowed}
.auth .field input.input{direction:ltr;text-align:start}
html[dir=rtl] .auth .field input.input{text-align:right}
.auth .code{letter-spacing:.4em;font-family:var(--mono);font-size:22px}
.auth .row2{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center}
.auth .row2 .link{min-height:44px;display:inline-flex;align-items:center}
.auth .name-input{direction:ltr}
.auth [hidden]{display:none}`;

export const createCss = `.app-page{padding-bottom:96px}
.ap{max-width:640px;transition:opacity 160ms linear}
.ap-head{display:grid;gap:14px;margin-bottom:28px}
.prog{width:calc(100% + 2*var(--m));margin:6px calc(-1*var(--m)) 0;height:28px}
.drop{display:grid;gap:12px;padding:0 0 4px;border-radius:20px;transition:box-shadow 160ms var(--out)}
.drop.over{box-shadow:0 0 0 1px var(--paper),0 0 0 8px rgba(244,244,242,.05)}
.drop-meter{height:28px;margin:0 calc(-1*var(--m));position:relative}
.drop-meter canvas{position:absolute;inset:0;width:100%;height:100%}
.drop-t{font-size:19px;font-weight:500;margin-top:6px}
.drop-b{display:flex;flex-wrap:wrap;gap:10px;margin:6px 0 4px}
.drop-b .btn{cursor:pointer}
.drop.compact .small,.drop.compact .drop-t{display:none}
.note-line{margin-top:16px;font-size:15px;color:var(--soft)}
.list-h{margin-top:24px;padding-bottom:10px;border-bottom:1px solid var(--line);color:var(--soft);font-size:15px;font-variant-numeric:tabular-nums}
.rows{display:block}
.row{animation:trin 200ms var(--out) both}
.row-b{display:grid;grid-template-columns:minmax(0,1fr) auto 44px;gap:4px 12px;align-items:center;padding:11px 0 10px;border-bottom:1px solid var(--line)}
.row-t{font-size:15px;font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.row-f{color:var(--soft);white-space:nowrap}
.row-x{justify-self:end;width:44px;height:44px;margin:-6px -6px -6px 0;position:relative;color:var(--mute);border-radius:12px}
.row-x::before,.row-x::after{content:"";position:absolute;inset:50% auto auto 50%;width:12px;height:1.5px;margin:-.75px 0 0 -6px;background:currentColor;border-radius:1px;transform:rotate(45deg)}
.row-x::after{transform:rotate(-45deg)}
.row-x:hover{color:var(--paper)}
.rows-all{display:block;font-size:15px;min-height:44px;margin-top:4px}
/* Sticks to the bottom of the screen while the form is on screen, and rests above the footer at the end of the page, so it never covers a field or the footer. */
.stick{position:sticky;bottom:0;z-index:20;display:flex;align-items:center;justify-content:space-between;gap:14px;background:var(--ink);border-top:1px solid var(--line);margin:32px calc(-1*var(--m)) 0;padding:10px var(--m) max(10px,env(safe-area-inset-bottom));animation:trin 240ms var(--out)}
.stick-s{font-size:15px;font-weight:500;font-variant-numeric:tabular-nums}
.opts{display:grid;gap:30px;margin-top:40px}
.o{display:grid;gap:10px}
.o legend{padding:0;margin-bottom:6px;font-size:17px;font-weight:500}
.est{display:grid;gap:10px;margin-top:28px;justify-items:start}
.est[hidden]{display:none}
.est-l{font-size:clamp(26px,7.4vw,40px);line-height:1.1;font-weight:500;letter-spacing:-.012em;font-variant-numeric:tabular-nums}
.go2{display:flex;gap:14px;align-items:center;flex-wrap:wrap}
.go2 .link{min-height:44px;display:inline-flex;align-items:center}
.sum{display:grid;border-top:1px solid var(--line)}
.sum>div{display:flex;justify-content:space-between;gap:16px;padding:13px 0;border-bottom:1px solid var(--line);font-size:16px}
.sum dt{color:var(--mute)}
.total{font-size:clamp(40px,12vw,64px);line-height:1;font-weight:500;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.stmt span{display:block}
.stmt .other,.tick .other{display:block;margin-top:6px;color:var(--mute);font-size:14px}
.tick span span{display:block}
.doclinks{display:block;margin-top:6px;font-size:14px}
.sending{display:grid;gap:10px}
/* Blocks below the first screen are laid out when they come near it: a page change lays out one screen, not the whole form. */
.opts>*,.tracks li,.sum>div{content-visibility:auto;contain-intrinsic-size:auto 64px}
.is-sending [data-order]>:not([data-sending]):not([data-order-err]){display:none!important}
.app-page{min-height:100svh}
.is-sending [data-who]{display:none}
.is-sending [data-sending-t]{font-size:19px;font-weight:500;color:var(--paper);font-variant-numeric:tabular-nums}
.done{display:grid;gap:18px;justify-items:start}
.player{width:100%;max-width:560px;height:44px}
.sectm{margin-top:18px}
.tracks{width:100%}
.tracks li{display:grid;gap:2px 8px;padding:10px 0;border-top:1px solid var(--line);animation:trin 200ms var(--out) both;animation-delay:calc(var(--i)*50ms)}
.tr-n{font-size:15px;font-weight:500;overflow-wrap:anywhere}
.tr-f{color:var(--soft)}
@keyframes trin{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.dlg{background:var(--raise);color:var(--paper);border:1px solid var(--line);border-radius:20px;padding:24px;max-width:min(420px,calc(100vw - 40px));display:none;gap:14px}
.dlg[open]{display:grid;animation:trin 220ms var(--out)}
.dlg::backdrop{background:rgba(0,0,0,.6)}
html[dir=rtl] .row-t,html[dir=rtl] .tr-n{text-align:start}
@media (min-width:900px){
  .drop-meter{margin:0 0 4px}
  .prog{width:100%;margin:6px 0 0}
  .row-b{grid-template-columns:minmax(0,1fr) 140px 44px;gap:16px}
  .tracks li{grid-template-columns:1fr auto;align-items:baseline}
  .stick{margin-inline:0;padding-inline:0}
}`;

export const accountCss = `${formCss}
.ac{margin-top:40px;max-width:640px;display:grid;gap:20px;justify-items:start}
.ac[hidden],.ac [hidden]{display:none}
.ac .sum{width:100%;display:grid;border-top:1px solid var(--line)}
.ac .sum>div{display:flex;justify-content:space-between;gap:16px;padding:13px 0;border-bottom:1px solid var(--line);font-size:16px}
.ac .sum dt{color:var(--mute)}
.ac-re{display:grid;gap:14px;justify-items:start;border:1px solid var(--line);border-radius:14px;padding:16px 18px;background:var(--raise)}
.docs{display:flex;flex-wrap:wrap;gap:10px}
.docs a{cursor:pointer}
.docs a.done{box-shadow:inset 0 0 0 1px var(--paper)}
.stmt span{display:block}
.stmt .other{margin-top:6px;color:var(--mute);font-size:14px}
.tick input:disabled{opacity:.4;cursor:not-allowed}
.kept{display:grid;gap:8px;padding-inline-start:18px;list-style:disc}
.code{letter-spacing:.4em;font-family:var(--mono);font-size:22px}
.go2{display:flex;gap:14px;align-items:center;flex-wrap:wrap}
.go2 .link{min-height:44px;display:inline-flex;align-items:center}
.ac .form{max-width:440px;width:100%;margin-top:14px}
.ac [data-delete-in]{display:grid;gap:14px;justify-items:start;width:100%}`;

// The template of every document the app serves as a page of its own: the Terms, Privacy and Copyright texts, and the
// receipts of a takedown notice. The app (compliance.page) puts the text in; same design as the site's own legal pages.
export const docCss = `.legal{margin-top:40px;max-width:68ch}
.legal h1{font-weight:500;font-size:clamp(2rem,8vw,3.2rem);line-height:1.08;letter-spacing:-.015em;margin:0 0 8px}
.legal h2{scroll-margin-top:calc(var(--head) + 16px)}
.legal blockquote{margin:0 0 14px;padding-inline-start:16px;border-inline-start:1px solid #3A3A3D;color:var(--soft)}
.legal a{text-decoration-color:#55555A}
.legal form{display:grid;gap:14px;max-width:560px;margin:0 0 28px}
.legal label{font-size:15px;font-weight:500;color:var(--paper)}
.legal label.tick{font-weight:400;color:var(--soft)}
.legal input[type=text],.legal input[type=email],.legal input[type=tel],.legal textarea{width:100%;min-height:52px;padding:0 16px;border-radius:14px;border:1px solid #2E2E31;background:var(--raise);font-size:17px;color:var(--paper)}
.legal textarea{padding:14px 16px;min-height:112px;resize:vertical;line-height:1.4}
.legal input:focus,.legal textarea:focus{outline:none;border-color:var(--paper);box-shadow:0 0 0 1px var(--paper)}
.legal button{display:inline-flex;align-items:center;justify-content:center;min-height:52px;padding:0 28px;border-radius:999px;background:var(--paper);color:var(--ink);font-weight:500;font-size:17px}
.legal button:active{transform:scale(.96)}
.draft{display:flex;gap:10px;align-items:baseline;font-size:14px;color:var(--soft);border:1px solid var(--line);border-radius:12px;padding:10px 14px;background:var(--raise);max-width:65ch;margin:0 0 28px}
.draft b{font-weight:500;color:var(--paper);flex:none}`;

export const mixesCss =`.mx-top{display:grid;gap:24px;justify-items:start}
.mx-acct{margin-top:20px;display:flex;flex-wrap:wrap;gap:6px 18px;align-items:center;font-size:15px;color:var(--soft)}
.mx-acct .link{min-height:44px;display:inline-flex;align-items:center}
.mx-acct[hidden]{display:none}
.mx{margin-top:40px;max-width:760px;border-bottom:1px solid var(--line)}
.mx[hidden]{display:none}
.mx-r{display:grid;gap:16px;justify-items:start;padding:24px 0;border-top:1px solid var(--line);animation:mxin 240ms var(--out) both;animation-delay:calc(var(--i)*50ms)}
.mx-st{margin:0;font-size:21px;font-weight:500;line-height:1.25;letter-spacing:-.005em}
.mx-sum{margin:4px 0 0;font-size:15px;color:var(--mute)}
.mx-sum .link{min-height:44px;display:inline-flex;align-items:center}
.mx-r .btn{min-height:44px;padding:0 22px;font-size:16px}
.mx-empty,.mx-gate,.mx-err{margin-top:40px;max-width:760px;display:grid;gap:24px;justify-items:start;padding-top:24px;border-top:1px solid var(--line);animation:mxin 240ms var(--out) both}
.mx-empty[hidden],.mx-gate[hidden],.mx-err[hidden]{display:none}
.mx-empty p,.mx-gate p,.mx-err p{margin:0}
.go2{display:flex;gap:14px;align-items:center;flex-wrap:wrap}
@keyframes mxin{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
@media (min-width:900px){
  .mx{margin-top:56px}
  .mx-r{grid-template-columns:1fr auto;align-items:center;gap:8px 32px;padding:28px 0}
  .mx-st{font-size:26px}
  .mx-sum{font-size:16px}
}`;

// On every app page (pages.mjs), after its own styles: the shared pieces of ui.js and the finish the pages share.
export const polish = `
/* Skeleton: the shape of what is loading, in the place it will appear. Still under prefers-reduced-motion (site.css). */
.sk{max-width:760px;margin-top:40px;border-bottom:1px solid var(--line)}
.sk-r{display:grid;gap:12px;padding:24px 0;border-top:1px solid var(--line)}
.sk-b{display:block;height:14px;width:min(240px,55%);border-radius:7px;background:linear-gradient(90deg,var(--raise) 0%,var(--raise2) 45%,var(--raise) 90%) 0 0/300% 100%;animation:skw 1.4s linear infinite}
.sk-b.w1{height:22px;width:min(340px,75%);border-radius:9px}
.sk-b.w3{width:min(140px,35%)}
.sk-c{border:0;margin-top:0}
.sk-c .sk-r{border:0;padding:0 0 28px}
h1 .sk-b,.lede .sk-b{display:inline-block;vertical-align:middle}
@keyframes skw{from{background-position:100% 0}to{background-position:-200% 0}}
/* Toast (ui.js): above the home indicator, never under the bottom bar of the order page. */
.toast{position:fixed;z-index:45;inset-inline:12px;bottom:max(12px,env(safe-area-inset-bottom));margin-inline:auto;max-width:460px;display:flex;align-items:center;gap:12px;padding:8px 8px 8px 16px;border-radius:16px;background:var(--raise2);border:1px solid #2E2E31;box-shadow:0 24px 64px rgba(0,0,0,.5);font-size:15px;color:var(--soft);transform:translateY(calc(100% + 32px));transition:transform 280ms var(--out)}
html[dir=rtl] .toast{padding:8px 16px 8px 8px}
.toast.on{transform:none}
.toast p{flex:1;min-width:0;margin:0;overflow-wrap:anywhere}
.toast .btn{min-height:44px;flex:none}
/* Between the app's pages, and between the screens of one page (ui.js swapView): a short cross-fade the browser draws.
   The header holds still. Off under prefers-reduced-motion. */
@view-transition{navigation:auto}
.hd{view-transition-name:hd}
::view-transition-old(root),::view-transition-new(root){animation-duration:180ms;animation-timing-function:cubic-bezier(.16,1,.3,1)}
@media (prefers-reduced-motion:reduce){@view-transition{navigation:none}::view-transition-group(*),::view-transition-old(*),::view-transition-new(*){animation:none!important}}
/* The withdraw question as a bottom sheet on phones (ui.js sheet: swipe down to close). */
@media (max-width:599px){
  .dlg{margin:auto 0 0;width:100%;max-width:none;border-radius:24px 24px 0 0;border-bottom:0;padding:30px 20px max(20px,env(safe-area-inset-bottom));touch-action:none}
  .dlg::before{content:"";justify-self:center;width:36px;height:5px;border-radius:3px;background:#3A3A3D;margin:-14px 0 6px}
  .dlg[open]{animation:sheetin 300ms var(--out)}
  .dlg .go2{display:grid}
  .dlg .btn{width:100%}
}
@keyframes sheetin{from{transform:translateY(100%)}to{transform:none}}
/* Landscape phones: keep text and buttons clear of the notch and rounded corners. */
.page{padding-left:max(var(--m),env(safe-area-inset-left));padding-right:max(var(--m),env(safe-area-inset-right))}
/* Figures that change (prices, lengths, times, percentages) keep their width. */
.mx-sum,.sum dd,.row-f,.tr-f,.est-l,.total,.stick-s{font-variant-numeric:tabular-nums}
.mx-st,.ap-head .lede,.auth .lede{text-wrap:balance}
/* Continuous (squircle) corners where the browser draws them; the radius grows so the curve reads the same size. */
@supports (corner-shape:squircle){
  .input,.area,.ac-re,.result,.toast,.drop{corner-shape:squircle;border-radius:24px}
  .dlg{corner-shape:squircle;border-radius:32px}
  @media (max-width:599px){.dlg{border-radius:36px 36px 0 0}}
}`;
