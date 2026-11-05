// /speedcheck/: labelled as a test. Real engine, real film path, real scroll. See speedcheck/speedcheck.js.
const screens = Array.from({ length: 5 }, () => '').join('');
export default {
  path: 'speedcheck',
  title: 'Speed check',
  description: 'Logs real frame times on this device.',
  noFooter: true,
  head: '<meta name="robots" content="noindex">',
  css: `
.stage{position:fixed;left:0;top:0;width:100%;height:100lvh;z-index:0;opacity:0;transition:opacity 200ms linear;pointer-events:none}
.stage.on{opacity:1}
.film{position:relative;z-index:1;height:620lvh}
.sc{position:relative;z-index:3;padding:calc(var(--head) + 8px) var(--m) 16px;background:rgba(11,11,12,.86);display:grid;gap:10px}
.sc h1{font-size:21px;font-weight:500}
.sc pre{font:12px/1.4 var(--mono);white-space:pre-wrap;margin:0;min-height:88px;color:var(--paper)}
.sc-b{display:flex;flex-wrap:wrap;gap:8px}
.sc textarea{width:100%;height:120px;background:var(--raise);border:1px solid var(--line);border-radius:10px;font:11px var(--mono);padding:8px}
body.running .sc{opacity:.2;pointer-events:none}
.sc small{color:var(--mute);font-size:13px}
`,
  body: `
<div class="stage" id="stage" aria-hidden="true"><canvas id="zip" style="display:block;width:100%;height:100%"></canvas></div>
<div class="film">
<section class="sc">
<h1>Speed check</h1>
<small>A test, not the site. Turn Low Power Mode off. Press a button, then send the copied result. Desktop numbers don’t prove phone numbers.</small>
<div class="sc-b">
<button class="btn btn-sm" data-manual type="button">Swipe test, 30 s</button>
<button class="btn btn-sm btn-line" data-auto type="button">Auto scroll, 20 s</button>
<button class="btn btn-sm btn-line" data-soak type="button">Soak, 10 min</button>
<button class="btn btn-sm btn-line" data-copy type="button" disabled>Copy result</button>
</div>
<pre data-out aria-live="polite">No run yet.</pre>
<textarea data-result readonly hidden aria-label="Result as JSON"></textarea>
</section>
<div data-readout hidden>00:00</div>
${screens}
</div>
<div data-solid style="position:relative;z-index:2;background:var(--ink);height:60lvh"></div>
<section data-scene="close" style="position:relative;z-index:1;height:100lvh"></section>
`,
  script: '<script type="module" src="/js/speedcheck.js"></script>',
};
