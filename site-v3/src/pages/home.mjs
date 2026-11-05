// Home. Words: docs/brand/copy/v3/HOMEPAGE.md, arranged on the storyboard in SITE-V3-BRIEF.md. Changes are listed in README.md.
const css = `
.stage{position:fixed;left:0;top:0;width:100%;height:100lvh;z-index:0;opacity:0;transition:opacity 200ms linear;contain:strict;pointer-events:none}
.stage.on{opacity:1}
.film{position:relative;z-index:1;height:500lvh}
.hero{position:relative;height:100svh;min-height:560px;display:flex;flex-direction:column;justify-content:flex-end;padding:0 var(--m) max(28px,env(safe-area-inset-bottom))}
.hero-w{display:grid;gap:12px;justify-items:start;position:relative}
.hero-w::before{content:"";position:absolute;inset:-56px calc(-1*var(--m)) -76px calc(-1*var(--m));background:linear-gradient(to bottom,rgba(11,11,12,0),rgba(11,11,12,.95) 52px,rgba(11,11,12,.95) calc(100% - 64px),rgba(11,11,12,0));z-index:-1}
.hero .body{color:var(--soft);max-width:30em;margin-top:2px}
.hero .btn{margin-top:10px}
.scene{position:absolute;left:0;right:0;padding:44px var(--m)}
.scene .h2{margin-bottom:12px}
.scene .body{color:var(--soft)}
/* The words carry their own dark, so they stay readable over bright metal and move with the page. */
.veil{background:linear-gradient(to bottom,rgba(11,11,12,0),rgba(11,11,12,.93) 44px,rgba(11,11,12,.93) calc(100% - 44px),rgba(11,11,12,0))}
#yours{top:103lvh}
#drive{top:148lvh}
#party{top:195lvh}
#line{top:312lvh}
.lockbar{display:flex;align-items:center;gap:14px;margin-top:18px;min-height:52px}
.lockbtn{display:inline-flex;align-items:center;min-height:52px;padding:0 22px;border-radius:999px;background:var(--paper);color:var(--ink);font-weight:500;font-size:17px;transition-property:opacity,transform;transition-duration:120ms,120ms;transition-timing-function:var(--out);touch-action:manipulation}
.lockbtn:active{transform:scale(.96)}
.lockbtn.is-done{opacity:0;pointer-events:none}
.lockword{min-width:4.6em;color:var(--paper)}
.readout-rail{position:absolute;left:0;right:0;top:350lvh;height:150lvh;pointer-events:none}
.readout{position:sticky;top:calc(100svh - 60px);margin-left:var(--m);padding:6px 10px;width:max-content;color:var(--paper);background:rgba(11,11,12,.88);border-radius:8px}
.solid{position:relative;z-index:2;background:var(--ink);padding:0 var(--m)}
.solid::before,.solid::after{content:"";position:absolute;left:0;right:0;height:140px;pointer-events:none}
.solid::before{bottom:100%;background:linear-gradient(to bottom,rgba(11,11,12,0),var(--ink))}
.solid::after{top:100%;background:linear-gradient(to top,rgba(11,11,12,0),var(--ink))}
.s-in{max-width:calc(var(--max) - 2*var(--m));margin:0 auto}
.block{padding:60px 0 0}
.block:first-child{padding-top:64px}
.block .h2{margin-bottom:14px}
.founder .small{margin-top:14px}
.founder .link{display:inline-flex;align-items:center;min-height:44px;margin-top:4px}
.steps{display:grid;gap:30px;margin-top:26px}
.step h3{font-weight:500;font-size:21px;line-height:1.2;margin-bottom:6px}
.step p{color:var(--soft);font-size:17px}
.phone{margin-top:32px;border:1px solid var(--line);border-radius:28px;padding:18px;background:#0E0E10;overflow:hidden;contain:content}
.demo-h{font-weight:500;font-size:17px;margin-bottom:12px;min-height:26px;transition:opacity 200ms linear}
.demo-rows{display:grid;gap:2px;min-height:186px;align-content:start}
.mz canvas,.demo-zip{-webkit-mask-image:linear-gradient(90deg,transparent,#000 4%,#000 96%,transparent);mask-image:linear-gradient(90deg,transparent,#000 4%,#000 96%,transparent)}
.demo-z{min-height:58px}
.demo-end{display:grid;gap:10px;justify-items:start;padding:8px 0 2px;min-height:128px}
.demo-end p{font-size:14px;color:var(--mute)}
.pair{display:grid;gap:44px}
.band{display:block;width:calc(100% + 2*var(--m));max-width:none;margin:0 calc(-1*var(--m)) 40px;height:clamp(240px,62vw,620px);object-fit:cover;-webkit-mask-image:linear-gradient(to bottom,transparent,#000 32%,#000 68%,transparent);mask-image:linear-gradient(to bottom,transparent,#000 32%,#000 68%,transparent)}
.price{padding:60px 0 64px}
.price .h2{font-size:clamp(40px,12vw,96px);line-height:1.02;letter-spacing:-.025em}
.price .body{margin-top:14px;color:var(--soft)}
.price .btn{margin-top:24px}
.price .link{display:block;margin-top:12px;font-size:15px;width:max-content;min-height:44px;line-height:44px}
.close{position:relative;z-index:1;height:92lvh;display:flex;flex-direction:column;justify-content:flex-start;gap:18px;padding:calc(58lvh) var(--m) 0;align-items:flex-start}
.close .h2{font-size:clamp(40px,12vw,96px);line-height:1;letter-spacing:-.025em;white-space:nowrap}
.still{display:none}
html.stills .still{display:block;width:100%;height:auto;margin:0 0 20px;border-radius:0}
html.stills .film{height:auto}
html.stills .hero{height:auto;min-height:0;padding-top:var(--head)}
html.stills .hero-still{max-height:52svh;object-fit:cover;object-position:60% 20%;width:calc(100% + 2*var(--m));max-width:none;margin:0 calc(-1*var(--m)) 16px}
html.stills .scene{position:relative;top:auto;padding-top:56px;padding-bottom:0;background:none}
html.stills .readout-rail{position:relative;top:auto;height:auto}
html.stills .readout{position:static}
html.stills .lockbtn{display:none}
html.stills .close{height:auto;padding-top:64px}
html.stills .solid{margin-top:32px}
html.stills .stage{display:none}
.hud{position:fixed;left:8px;bottom:8px;z-index:50;background:rgba(0,0,0,.82);color:#fff;font:11px/1.35 ui-monospace,Menlo,monospace;padding:8px;border-radius:8px;white-space:pre;pointer-events:auto;max-width:calc(100vw - 16px);overflow:hidden}
@media (min-width:900px){
  .hero-w::before{display:none}
  .hero{justify-content:center;padding-bottom:0}
  .hero-w{width:min(50%,720px);gap:18px}
  .hero .body{font-size:20px}
  .hi{max-width:calc(var(--max) - 2*var(--m));margin:0 auto;width:100%}
  .scene{padding:60px 0}
  .scene-in{width:calc(100% - 2*var(--m));max-width:calc(var(--max) - 2*var(--m));margin:0 auto}
  .scene .col{max-width:500px}
  .veil{background:none}
  #yours .h2,#drive .h2,#party .h2,#line .h2{font-size:56px}
  .solid .block{padding-top:128px}
  .founder{display:grid;grid-template-columns:7fr 5fr;gap:48px;align-items:end}
  .how{display:grid;grid-template-columns:6fr 5fr;gap:72px;align-items:start}
  .how .phone{margin-top:0;position:sticky;top:calc(var(--head) + 32px)}
  .pair{grid-template-columns:repeat(3,1fr);gap:48px}
  .pair .h2{font-size:40px}
  .pair .body{font-size:18px}
  .price{padding:128px 0 160px}
  .close{justify-content:center;padding:0;height:100lvh}
  .close .s-in{width:calc(100% - 2*var(--m))}
  .close .s-in{width:100%}
  .step h3{font-size:24px}
  .step p{font-size:18px}
}
`;

const stills = (name, alt) => `<img class="still ${name === 'hero' ? 'hero-still' : ''}" data-still="${name}" alt="${alt}" width="856" height="1200">`;

const body = `
<div class="stage" id="stage" aria-hidden="true"><canvas id="zip" style="display:block;width:100%;height:100%"></canvas></div>
<div class="film">
<section class="hero" data-scene="hero">
${stills('hero', 'A black metal zip pull on a zip with one copper side and one blue side, closing into one white line.')}
<div class="hi"><div class="hero-w" data-hero-words>
<h1 class="h1"><span>Bring the songs.</span><span>We’ll play the set.</span></h1>
<p class="body">Sonobolt turns your songs into one continuous DJ mix, up to 8 hours long, in a single file.</p>
<a class="btn" href="/create/" data-own-cta>Start a mix</a>
<p class="small">AED 100 per hour of mix.</p>
</div></div>
</section>
<section class="scene veil" id="yours"><div class="scene-in"><div class="col"><h2 class="h2">Your songs. One mix.</h2></div></div></section>
<section class="scene veil" id="drive"><div class="scene-in"><div class="col">
${stills('macro', 'Close view of polished copper teeth and black woven tape, with thin lit bars.')}
<h2 class="h2">Somebody always has the phone.</h2>
<p class="body">Nobody wants the whole song. So the phone goes round the car, and every time it changes hands, the music stops.</p>
</div></div></section>
<section class="scene veil" id="party"><div class="scene-in"><div class="col">
<h2 class="h2">Somebody always misses the party.</h2>
<p class="body">No DJ booked, no mixer rented, so the job falls to whoever is nearest the speaker. At the villa, on the rooftop, out at the desert camp, that person spends the night choosing the next song.</p>
<div class="lockbar"><span class="num lockword" data-lockword aria-live="polite">Apart</span><button class="lockbtn" data-lockbtn type="button">Tap to close it.</button></div>
</div></div></section>
<div class="readout-rail" aria-hidden="true"><p class="readout num"><span data-readout>00:00</span> of 40:43</p></div>
<section class="scene veil" id="line"><div class="scene-in"><div class="col">
${stills('seam', 'The closed zip, seen straight on: one solid white line with fine bars on each side.')}
<h2 class="h2">Put the phone down.</h2>
<p class="body">One file holds the whole night. Every song, every transition, up to 8 hours long. Press play once.</p>
</div></div></section>
</div>

<div class="solid" data-solid><div class="s-in">
<section class="block founder">
<div>
<h2 class="h2">Started by a DJ. For the hours with no DJ.</h2>
<p class="body mute" style="color:var(--soft)">On stage, a DJ brings the energy and reads the crowd. No file does that. DJ Zaino founded Sonobolt for everywhere else.</p>
</div>
<div>
<p class="small">As an artist: Expo 2020 Dubai. MOTN Festival. Power Hour, daily on Panorama FM.</p>
<a class="link" href="/about/">Read his story</a>
</div>
</section>

<section class="block how" id="how">
<div>
<h2 class="h2">Three steps. One of them is ours.</h2>
<ol class="steps">
<li class="step"><h3>1. Bring your songs.</h3><p>Upload your song files, about 27 for each hour of DJ mix. Choose how long it runs and how it moves, or leave that to us.</p></li>
<li class="step"><h3>2. We take it from here.</h3><p>The running order, the timing, every transition. You can close the page, and we’ll email you when your mix is ready.</p></li>
<li class="step"><h3>3. Press play.</h3><p>Your mix arrives as a private link. Download it within 24 hours and keep the file.</p></li>
</ol>
</div>
<div class="phone" data-demo aria-label="The Sonobolt screens, playing with sample songs" role="group">
<p class="demo-h" data-demo-h aria-live="off">New mix</p>
<div class="demo-rows" data-demo-rows></div>
<div class="demo-z" data-demo-zip></div>
<div class="demo-end" data-demo-end></div>
</div>
</section>

<section class="block" id="get">
<img class="band" src="/assets/stills/band-p.webp" srcset="/assets/stills/band-p.webp 600w, /assets/stills/band-d.webp 1440w" sizes="100vw" alt="Close view of the closed zip: polished teeth on black woven tape, with thin lit bars." loading="lazy" decoding="async" width="1440" height="620">
<div class="pair">
<div><h2 class="h2">One link. One file.</h2><p class="body" style="color:var(--soft)">Your whole mix in a single download, and a list of every song in it.</p></div>
<div><h2 class="h2">No mix leaves unchecked.</h2><p class="body" style="color:var(--soft)">Software checks the timing, the level and every transition of each finished mix, and reworks it where it can. A mix that still fails goes to one of our team, not to you. If we don’t deliver it, you don’t pay, and if it arrives faulty, we run it again or refund you.</p></div>
<div><h2 class="h2">We don’t keep your music.</h2><p class="body" style="color:var(--soft)">Your songs are deleted as soon as your mix is ready. The mix itself is deleted 24 hours after we send your link. There are no public pages and no sharing, and your music is never used to train AI.</p></div>
</div>
</section>

<section class="price" id="price">
<h2 class="h2">AED 100 per hour of mix.</h2>
<div data-minizip></div>
<p class="body">No subscription, nothing added at checkout, and nothing to pay if we don’t deliver.</p>
<a class="btn" href="/create/" data-own-cta>Start a mix</a>
<a class="link" href="/pricing/">See how pricing works</a>
</section>
</div></div>

<section class="close" data-scene="close"><div class="s-in hi">
${stills('close', 'The zip fully closed and white, with the Sonobolt pull at rest.')}
<h2 class="h2">Bring the songs.</h2>
<a class="btn" style="margin-top:18px" href="/create/" data-own-cta>Start a mix</a>
</div></section>
`;

export default {
  path: '.',
  title: 'Sonobolt: one continuous DJ mix, made from your songs',
  description: 'Bring the songs. We’ll play the set. One DJ mix, up to 8 hours long, in a single file. AED 100 per hour of mix.',
  css,
  body,
  head: '<link rel="modulepreload" href="/js/home.js">',
  script: '<script type="module" src="/js/home.js"></script>',
};
