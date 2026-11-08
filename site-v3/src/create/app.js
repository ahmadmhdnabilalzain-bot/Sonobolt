// Create a mix: one screen, real interaction, mock data. Nothing leaves the device. Nothing is charged.
// Words: docs/brand/copy/v3/APP-MICROCOPY.md. Motion: SITE-V3-BRIEF.md section 7. Process stays hidden.
import { Bars, Meter, mockShape, reduced, STYLE } from '../ui/parts.js';
import { MAX_HOURS } from '../limits.js';

const styleEl = document.createElement('style');
styleEl.textContent = STYLE;
document.head.append(styleEl);

const $ = (s, r = document) => r.querySelector(s);
const app = $('[data-app]');
const wait = (ms) => new Promise((r) => setTimeout(r, reduced() ? 0 : ms));
const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

const SAMPLES = ['Evening session 2', 'Rooftop take 4', 'Night drive edit', 'First light', 'Marina walk', 'Long table', 'Second wind', 'Desert camp 3', 'Slow turn', 'Villa intro', 'Last bus home', 'Dune road', 'After midnight 7', 'Open windows'];
const OK = /\.(mp3|wav|m4a|flac)$/i;
const KEYS = ['1A', '2A', '3A', '4A', '5A', '6A', '7A', '8A', '9A', '10A', '11A', '12A', '1B', '2B', '3B', '4B', '5B', '6B', '7B', '8B', '9B', '10B', '11B', '12B'];
const hash = (s) => { let x = 7; for (const c of s) x = (x * 31 + c.charCodeAt(0)) >>> 0; return x; };
const figures = (name) => { const h = hash(name); return { bpm: 96 + (h % 38), key: KEYS[h % 24], energy: 3 + (h >>> 5) % 8, secs: 170 + (h >>> 3) % 120 }; };
const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
const hm = (mins) => {
  const h = Math.floor(mins / 60), m = mins % 60;
  return [h ? `${h} ${h === 1 ? 'hour' : 'hours'}` : '', m ? `${m} minutes` : ''].filter(Boolean).join(' ');
};
const money = (mins) => { const t = (mins / 60) * 100; return Number.isInteger(t) ? String(t) : t.toFixed(2); };

const state = { tracks: [], mins: 30, style: 'dj', order: 'auto', move: 'Leave it to Sonobolt', request: '', uploading: false, name: '', email: '', cancelled: false, forceEnd: '' };
const SONGS_PER_HOUR = { dj: 27, full: 17 };

// --------------------------------------------------------------- views
const V = {
  new: () => `
<div class="ap-head">
<h1 class="h2" data-title>New mix</h1>
<p class="preview"><span><b>Preview.</b> Nothing leaves your device, nothing is charged, and the figures are samples. <button class="link prev-more" type="button" data-more-open>See other outcomes</button></span></p>
</div>
<div class="drop" data-drop>
<div class="drop-meter"><canvas data-drop-meter aria-hidden="true"></canvas></div>
<p class="drop-t" data-drop-t>Drop your songs here, or a zip of them.</p>
<div class="drop-b">
<label class="btn" tabindex="0" data-choose>Choose files<input class="sr" tabindex="-1" type="file" multiple accept=".mp3,.wav,.m4a,.flac,.zip,audio/*" data-file></label>
<button class="btn btn-line" type="button" data-samples>Use sample songs</button>
</div>
<p class="small">MP3, WAV, M4A or FLAC, up to 500 MB each.</p>
<p class="small">Only songs you have the rights to use this way. <a class="link" href="/questions/#rights">What this means</a></p>
</div>
<div class="up" data-up hidden>
<p class="up-note">Please keep this page open until the upload finishes. After that, you can leave.</p>
<p class="up-prog" data-up-prog aria-live="polite"></p>
<button class="link up-x" type="button" data-cancel>Cancel upload</button>
</div>
<p class="note-line" data-note hidden role="status"></p>
<div class="list-h" data-list-h hidden><p data-count></p></div>
<ul class="rows" data-rows></ul>
<button class="link rows-all" type="button" data-all hidden></button>
<p class="small est" data-est hidden>BPM, key and energy are our estimates.</p>
<form class="opts" id="opts" data-opts hidden novalidate>
<fieldset class="o"><legend class="lab">How long should it run?</legend>
<p class="small">Up to ${MAX_HOURS} hours. Always one file.</p>
<div class="mz"><canvas data-len-meter aria-hidden="true"></canvas><input type="range" min="15" max="${MAX_HOURS * 60}" step="15" value="${state.mins}" data-len aria-label="Length of the mix"></div>
<p class="mz-out" data-len-out></p>
<p class="small need" data-need></p>
<p class="quote" data-quote></p>
</fieldset>
<fieldset class="o"><legend class="lab">Style</legend>
<div class="chips"><label class="chip"><input type="radio" name="style" value="dj" checked><span>DJ mix</span></label><label class="chip"><input type="radio" name="style" value="full"><span>Full songs</span></label></div>
<p class="small" data-style-d>Songs are shortened and joined by transitions, one into the next.</p>
</fieldset>
<fieldset class="o"><legend class="lab">Running order</legend>
<div class="chips"><label class="chip"><input type="radio" name="order" value="auto" checked><span>Choose it for me</span></label><label class="chip"><input type="radio" name="order" value="keep"><span>Keep my order</span></label></div>
<p class="small" data-order-d>Sonobolt finds the order.</p>
</fieldset>
<fieldset class="o"><legend class="lab">How should it move?</legend>
<div class="chips">${['Leave it to Sonobolt', 'Build to a peak', 'Start high, end calm', 'Warm up, peak, cool down'].map((m, i) => `<label class="chip"><input type="radio" name="move" value="${m}"${i ? '' : ' checked'}><span>${m}</span></label>`).join('')}</div>
</fieldset>
<div class="field o"><label for="req">Anything else? Optional.</label><textarea class="area" id="req" maxlength="1000" placeholder="Tell us how it should feel." data-req></textarea><p class="err" data-req-err></p></div>
</form>
<div class="stick" data-stick hidden><p class="stick-s" data-stick-s></p><button class="btn" type="submit" form="opts" data-continue>Continue</button></div>`,

  confirm: () => {
    const n = state.tracks.filter((t) => t.state === 'ready').length;
    return `
<div class="ap-head"><h1 class="h2">Check your order.</h1></div>
<form class="opts" style="margin-top:0" data-order novalidate>
<div class="field"><label for="nm">Name</label><input class="input" id="nm" autocomplete="name" data-nm value="${esc(state.name)}"><p class="hint">For your invoice.</p><p class="err" data-nm-err></p></div>
<div class="field"><label for="em">Email</label><input class="input" id="em" type="email" inputmode="email" autocomplete="email" data-em value="${esc(state.email)}"><p class="hint">Your download link comes here, so please check it.</p><p class="err" data-em-err></p></div>
<dl class="sum">
<div><dt>Songs</dt><dd>${n}</dd></div>
<div><dt>Style</dt><dd>${state.style === 'dj' ? 'DJ mix' : 'Full songs'}</dd></div>
<div><dt>Length</dt><dd>${hm(state.mins)}</dd></div>
<div><dt>Order</dt><dd>${state.order === 'auto' ? 'Chosen by Sonobolt' : 'As you listed them'}</dd></div>
</dl>
<p class="total">AED ${money(state.mins)}</p>
<div style="display:grid;gap:8px">
<p class="small">You pay for the length delivered, never more than this. If we don’t deliver, you pay nothing.</p>
<p class="small">Your link opens for 24 hours once your mix is ready, and it’s the only copy.</p>
</div>
<div>
<h2 class="h3" style="margin-bottom:8px">Before we begin</h2>
<div><label class="tick"><input type="checkbox" data-t="rights"><span>I own or hold licences for every right in these songs that this mix and my use of it need, as set out in <a class="link" href="/terms/#6">clause 6 of the Terms</a>.</span></label><p class="err" data-t-err="rights"></p></div>
<div><label class="tick"><input type="checkbox" data-t="age"><span>I am 18 or older, or the age of majority where I live if that is higher.</span></label><p class="err" data-t-err="age"></p></div>
<div><label class="tick"><input type="checkbox" data-t="terms"><span>I accept the <a class="link" href="/terms/">Terms</a> and have read the <a class="link" href="/privacy/">Privacy Policy</a>.</span></label><p class="err" data-t-err="terms"></p></div>
</div>
<div class="go2"><button class="btn" type="submit">Place order</button><button class="link" type="button" data-back>Back</button></div>
<p class="small">Nothing is charged today. Your invoice shows as unpaid, and we’ll tell you before any invoice becomes payable.</p>
<p class="preview"><span><b>Preview.</b> Orders aren’t live yet, so this runs on sample data and starts nothing.</span></p>
</form>`;
  },

  making: () => `
<div class="ap-head">
<h1 class="h2" data-title>We’ll take it from here.</h1>
<p class="lede" data-lede>You can close this page. We’ll email your link when your mix is ready.</p>
<p class="small" data-time>Longer mixes take longer.</p>
</div>
<ol class="stages" data-stages></ol>
<ul class="rows quiet" data-rows></ul>
<div class="bar-end" data-endbar hidden></div>
<div class="after" data-after></div>
<div class="pin" data-pin><p class="pin-l" data-pin-l aria-live="polite"></p><button class="link pin-w" type="button" data-withdraw>Withdraw from contract here</button><canvas data-pin-meter aria-hidden="true"></canvas></div>
<dialog class="dlg" data-dlg><h2 class="h3">Stop this order?</h2><p class="small">This stops the mix, and you owe nothing for it. You can withdraw until the mix is delivered.</p><div class="go2"><button class="btn" type="button" data-dlg-yes>Confirm withdrawal</button><button class="btn btn-line" type="button" data-dlg-no>Keep my order</button></div></dialog>`,
};

let els = {};
function show(view) {
  app.style.opacity = 0;
  const swap = () => {
    app.innerHTML = V[view]();
    app.style.opacity = 1;
    scrollTo({ top: 0, behavior: 'instant' });
    ({ new: mountNew, confirm: mountConfirm, making: mountMaking })[view]();
  };
  if (reduced() || !app.firstElementChild || app.querySelector('noscript')) swap(); else setTimeout(swap, 160);
}

// --------------------------------------------------------------- track rows
function addRow(t, list = els.rows) {
  const row = document.createElement('li');
  row.className = 'row';
  row.innerHTML = `<div class="row-in"><div class="row-b">
<span class="row-t">${esc(t.name)}</span><div class="row-f num" data-f></div><button class="row-x" type="button" data-remove aria-label="Remove ${esc(t.name)}"><span>Remove</span></button><canvas aria-hidden="true"></canvas>
</div></div>`;
  list.append(row);
  t.el = row;
  t.bars = new Bars(row.querySelector('canvas'), t.shape);
  t.f = row.querySelector('[data-f]');
  row.querySelector('[data-remove]').addEventListener('click', () => removeRow(t));
  requestAnimationFrame(() => { row.classList.add('in'); t.bars.born(); });
  return t;
}
async function removeRow(t) {
  t.state = 'gone';
  t.el.classList.add('out');
  t.el.classList.remove('in');
  state.tracks = state.tracks.filter((x) => x !== t);
  refresh();
  await wait(160);
  t.el.remove();
}
function say(t, html) { t.f.innerHTML = html; t.f.classList.add('on'); }
function showFigures(t) {
  const f = t.fig;
  t.f.classList.remove('on');
  t.f.innerHTML = `<span title="Beats per minute: how fast the song moves.">${f.bpm} BPM</span><span>·</span><span title="The song’s musical key, in Camelot notation.">${f.key}</span><span>·</span><span title="How hard the song drives, from 1 to 10.">Energy ${f.energy}</span>`;
  requestAnimationFrame(() => requestAnimationFrame(() => t.f.classList.add('on')));
}

// One track's mock life: bytes, then reading. Bytes drive the bars, never a timer on the row itself.
async function uploadOne(t) {
  t.state = 'uploading';
  say(t, '<span class="st">Waiting</span>');
  const total = t.size || 6e6 + (hash(t.name) % 8e6);
  let sent = t.progress * total;
  while (sent < total && t.state === 'uploading' && !state.cancelled) {
    await wait(50);
    sent += (total / 26) * (0.5 + Math.random());
    t.progress = Math.min(1, sent / total);
    t.bars.bytes(t.progress);
    updateProgress();
    if (t.failAt && t.progress > t.failAt) {
      t.state = 'failed';
      t.failAt = 0;
      t.el.classList.add('refused');
      say(t, '<span class="st">The upload stopped. Check your connection and try again.</span> <button class="link retry" type="button">Try again</button>');
      t.f.querySelector('.retry').addEventListener('click', () => { t.state = 'queued'; t.el.classList.remove('refused'); queue([t]); });
      updateProgress();
      return;
    }
  }
  if (t.state === 'uploading') t.state = 'waiting';
}
async function readOne(t) {
  t.state = 'reading';
  say(t, '<span class="st">Reading this song</span>');
  t.bars.light(true);
  await wait(500 + (hash(t.name) % 400));
  if (t.state !== 'reading') return;
  t.bars.light(false);
  t.bars.toShape();
  await wait(280);
  showFigures(t);
  t.state = 'ready';
  refresh();
}

// A real queue: three upload at a time, one is read at a time. Rows arrive 50 ms apart, so it reads as a stream.
let uploadsNow = 0, reading = false;
async function queue(tracks) {
  state.cancelled = false;
  state.uploading = true;
  refresh();
  for (const t of tracks) {
    (async () => {
      while (uploadsNow >= 3 && !state.cancelled) await wait(60);
      if (state.cancelled || t.state === 'gone') return;
      uploadsNow++;
      await uploadOne(t);
      uploadsNow--;
      updateProgress();
      if (t.state !== 'waiting') return;
      say(t, '<span class="st">Waiting</span>');
      while (reading && t.state === 'waiting') await wait(40);
      if (t.state !== 'waiting') return;
      reading = true;
      await readOne(t);
      reading = false;
    })();
    await wait(50);
  }
}
function updateProgress() {
  if (!els.prog || !els.prog.isConnected) return;
  const live = state.tracks.filter((t) => t.state !== 'refused');
  const done = live.filter((t) => t.progress >= 1).length;
  const avg = live.length ? live.reduce((a, t) => a + t.progress, 0) / live.length : 0;
  els.prog.textContent = avg >= 0.995 ? 'Almost there. Large files take a moment.' : `${Math.round(avg * 100)}% · ${done} of ${live.length} songs`;
  const still = live.some((t) => t.state === 'uploading' || t.state === 'queued');
  if (state.uploading && !still) { state.uploading = false; refresh(); }
}

// --------------------------------------------------------------- new mix
function makeTrack(name, size, extra) {
  return { id: Math.random().toString(36).slice(2, 8), name, size, shape: mockShape(name), fig: figures(name), progress: 0, state: 'queued', ...extra };
}
function addFiles(list) {
  const fresh = [];
  for (const file of list) {
    const name = file.name;
    if (/\.zip$/i.test(name)) { note('This preview reads song files only. Zips open once uploads are live.'); continue; }
    if (!OK.test(name)) { refuseRow(`We can’t use ${name}. Please choose MP3, WAV, M4A or FLAC.`, name); continue; }
    fresh.push(makeTrack(name.replace(/\.[^.]+$/, ''), file.size));
  }
  start(fresh);
}
function start(fresh) {
  if (!fresh.length) return;
  state.tracks.push(...fresh);
  fresh.forEach((t) => addRow(t));
  refresh();
  queue(fresh);
}
function refuseRow(message, name) {
  const t = makeTrack(name, 0, { state: 'refused' });
  state.tracks.push(t);
  addRow(t);
  say(t, `<span class="st">${esc(message)}</span>`);
  t.el.querySelector('[data-remove] span').textContent = 'Dismiss';
  t.el.classList.add('refused');
  refresh();
}
function note(t) { els.note.hidden = false; els.note.textContent = t; }

function refresh() {
  if (!els.rows || !els.rows.isConnected || !els.opts) return;
  const live = state.tracks.filter((t) => t.state !== 'refused');
  const ready = live.filter((t) => t.state === 'ready');
  const secs = ready.reduce((a, t) => a + t.fig.secs, 0);
  els.listH.hidden = !live.length;
  els.count.textContent = `${live.length} ${live.length === 1 ? 'song' : 'songs'} · about ${mmss(secs)}`;
  els.est.hidden = !ready.length;
  els.opts.hidden = !live.length;
  els.up.hidden = !state.uploading;
  els.title.textContent = state.uploading ? 'Bringing your songs in.' : 'New mix';
  els.dropBox.classList.toggle('compact', live.length > 0);
  els.dropMeter.to(Math.min(0.62, (live.length / 28) * 0.62) + 0.02, 240);
  const n = live.length, per = SONGS_PER_HOUR[state.style];
  const needed = Math.max(2, Math.ceil((state.mins / 60) * per));
  els.lenOut.textContent = hm(state.mins);
  els.need.textContent = needed > n ? `Add about ${needed - n} more songs, or choose a shorter mix.` : `This length needs about ${needed} songs. You have ${n}.`;
  els.quote.textContent = `AED ${money(state.mins)}. That’s the most you’ll pay.`;
  els.lenMeter.to((state.mins - 15) / 465, 90);
  els.stick.hidden = !live.length;
  els.stickS.textContent = `${hm(state.mins)} · AED ${money(state.mins)}`;
  const doneAll = ready.length === live.length && live.length > 5;
  els.rows.classList.toggle('clip', doneAll && !state.showAll);
  els.all.hidden = !doneAll;
  els.all.textContent = state.showAll ? 'Show fewer' : `Show all ${live.length} songs`;
  els.cont.disabled = state.uploading || ready.length < live.length || ready.length < 2 || needed > n;
}

function mountNew() {
  els = {
    rows: $('[data-rows]', app), listH: $('[data-list-h]', app), count: $('[data-count]', app), est: $('[data-est]', app), opts: $('[data-opts]', app),
    up: $('[data-up]', app), prog: $('[data-up-prog]', app), title: $('[data-title]', app), note: $('[data-note]', app), dropBox: $('[data-drop]', app),
    stick: $('[data-stick]', app), stickS: $('[data-stick-s]', app), all: $('[data-all]', app), lenOut: $('[data-len-out]', app), need: $('[data-need]', app), quote: $('[data-quote]', app), cont: $('[data-continue]', app),
  };
  els.dropMeter = new Meter($('[data-drop-meter]', app), { p: 0.02, pad: 4 });
  els.lenMeter = new Meter($('[data-len-meter]', app), { p: (state.mins - 15) / 465, pad: 22, knob: true });
  // On touch screens nobody drops files on an iPhone.
  if (matchMedia('(hover:none)').matches) $('[data-drop-t]', app).textContent = 'Your songs, or a zip of them.';
  const file = $('[data-file]', app), drop = els.dropBox;
  file.addEventListener('change', () => { addFiles(file.files); file.value = ''; });
  $('[data-choose]', app).addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); file.click(); } });
  $('[data-samples]', app).addEventListener('click', () => {
    const have = new Set(state.tracks.map((t) => t.name));
    start(SAMPLES.filter((s) => !have.has(s)).map((s) => makeTrack(s)));
  });
  const onOver = (ev) => { ev.preventDefault(); if (drop.isConnected) drop.classList.add('over'); };
  addEventListener('dragover', onOver);
  addEventListener('dragleave', (ev) => { if (!ev.relatedTarget && drop.isConnected) drop.classList.remove('over'); });
  addEventListener('drop', (ev) => {
    ev.preventDefault();
    drop.classList.remove('over');
    if (ev.dataTransfer && ev.dataTransfer.files.length && els.dropBox.isConnected) addFiles(ev.dataTransfer.files);
  });
  $('[data-cancel]', app).addEventListener('click', () => {
    state.cancelled = true;
    state.uploading = false;
    state.tracks.filter((t) => t.state !== 'ready' && t.state !== 'refused').forEach(removeRow);
    note('Upload cancelled. No mix was started and you owe nothing.');
    refresh();
  });
  els.all.addEventListener('click', () => { state.showAll = !state.showAll; refresh(); });
  $('[data-more-open]', app).addEventListener('click', () => { const t = $('[data-tools] details'); t.open = true; t.scrollIntoView({ behavior: 'smooth', block: 'center' }); });
  const len = $('[data-len]', app);
  len.addEventListener('input', () => { state.mins = +len.value; refresh(); });
  const desc = {
    style: { dj: 'Songs are shortened and joined by transitions, one into the next.', full: 'Every song plays whole, joined to the next.' },
    order: { auto: 'Sonobolt finds the order.', keep: 'Your songs play as you listed them.' },
  };
  els.opts.addEventListener('change', (e) => {
    const { name, value } = e.target;
    if (name === 'style') { state.style = value; $('[data-style-d]', app).textContent = desc.style[value]; refresh(); }
    if (name === 'order') { state.order = value; $('[data-order-d]', app).textContent = desc.order[value]; }
    if (name === 'move') state.move = value;
  });
  const req = $('[data-req]', app);
  req.value = state.request;
  req.addEventListener('input', () => { state.request = req.value; $('[data-req-err]', app).textContent = req.value.length >= 1000 ? 'Please keep this under 1,000 characters.' : ''; });
  els.opts.addEventListener('submit', (e) => { e.preventDefault(); if (!els.cont.disabled) show('confirm'); });
  // Songs already added stay when you come back.
  const had = state.tracks.filter((t) => t.state === 'ready');
  state.tracks = had;
  had.forEach((t) => { addRow(t); t.bars.progress = 1; t.bars.toShape(-1e9); showFigures(t); });
  refresh();
  mountTools();
}

function mountTools() {
  const box = $('[data-tools]');
  box.hidden = false;
  box.innerHTML = `<details class="tools"><summary>Other outcomes</summary><div class="tools-b">
<button class="btn btn-line btn-sm" type="button" data-tool="refused">A refused file</button>
<button class="btn btn-line btn-sm" type="button" data-tool="stop">An upload that stops</button>
<button class="btn btn-line btn-sm" type="button" data-tool="held">One more look</button>
<button class="btn btn-line btn-sm" type="button" data-tool="failed">A mix that can’t be made</button>
</div></details>`;
  box.onclick = (e) => {
    const k = e.target.dataset && e.target.dataset.tool;
    if (!k) return;
    if (k === 'refused') refuseRow('We can’t use party-invite.pdf. Please choose MP3, WAV, M4A or FLAC.', 'party-invite.pdf');
    if (k === 'stop') start([makeTrack('Harbour lights', 0, { failAt: 0.62 })]);
    if (k === 'held' || k === 'failed') {
      if (state.tracks.filter((t) => t.state === 'ready').length < 2) state.tracks = SAMPLES.slice(0, 6).map((s) => makeTrack(s, 0, { state: 'ready', progress: 1 }));
      state.forceEnd = k;
      show('making');
    }
  };
}

// --------------------------------------------------------------- confirm
function mountConfirm() {
  const form = $('[data-order]', app);
  $('[data-tools]').hidden = true;
  $('[data-back]', app).addEventListener('click', () => show('new'));
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    let bad = null;
    const fail = (sel, msg, el) => { $(sel, app).textContent = msg; if (msg && !bad) bad = el; };
    const nm = $('[data-nm]', app), em = $('[data-em]', app);
    state.name = nm.value.trim(); state.email = em.value.trim();
    fail('[data-nm-err]', state.name ? '' : 'Please enter your name for the invoice.', nm);
    fail('[data-em-err]', /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(state.email) ? '' : 'Please check your email address. Your download link comes here.', em);
    const msgs = { rights: 'Please confirm your rights in these songs.', age: 'Please confirm your age.', terms: 'Please accept the Terms.' };
    for (const k of Object.keys(msgs)) {
      const box = $(`[data-t="${k}"]`, app);
      fail(`[data-t-err="${k}"]`, box.checked ? '' : msgs[k], box);
    }
    if (bad) { bad.focus(); return; }
    show('making');
  });
}

// --------------------------------------------------------------- making the mix
// Each stage owns a band of the progress line. Inside a band it creeps on the clock, slowing toward the band's
// end. It never passes into the next band until the server says so, and never goes back. No percentage.
function mountMaking() {
  $('[data-tools]').hidden = true;
  const ready = state.tracks.filter((t) => t.state === 'ready');
  const n = ready.length;
  const stages = [
    ['Songs received', `All ${n} are in.`],
    ['Getting to know your songs', 'Every song, start to finish.'],
    state.order === 'auto' ? ['Finding the order', 'Where it opens, and where it goes.'] : ['Following your order', 'The way you listed it.'],
    ['Mixing', 'The set is coming together.'],
    ['Final check', 'One last pass, first bar to last. This part is software.'],
  ];
  const list = $('[data-stages]', app), rows = $('[data-rows]', app), pinL = $('[data-pin-l]', app), pin = $('[data-pin]', app);
  list.innerHTML = stages.map(([a, b]) => `<li><b>${a}</b><span>${b}</span></li>`).join('');
  ready.forEach((t) => { addRow(t, rows); t.bars.progress = 1; t.bars.toShape(-1e9); showFigures(t); t.el.querySelector('[data-remove]').remove(); });
  const meter = new Meter($('[data-pin-meter]', app), { p: 0.02, pad: 4 });
  const zone = [0.16, 0.32, 0.5, 0.82, 0.97];
  let dead = false, creep = 0;
  const dlg = $('[data-dlg]', app);
  const endWith = (title, body) => {
    clearInterval(creep);
    $('[data-title]', app).textContent = title;
    $('[data-lede]', app).textContent = body;
    $('[data-time]', app).hidden = true;
    $('[data-withdraw]', app).hidden = true;
    pinL.textContent = '';
    list.hidden = true;
    rows.classList.add('gone');
    $('[data-after]', app).innerHTML = '<a class="btn" href="/create/">Start a mix</a>';
  };
  $('[data-withdraw]', app).addEventListener('click', () => dlg.showModal());
  $('[data-dlg-no]', app).addEventListener('click', () => dlg.close());
  $('[data-dlg-yes]', app).addEventListener('click', () => {
    dlg.close();
    dead = true;
    meter.partTo_(1, 400);
    endWith('Order withdrawn. You owe nothing.', '');
  });
  const setStage = async (i) => {
    list.querySelectorAll('li').forEach((li, k) => { li.classList.toggle('on', k === i); li.classList.toggle('past', k < i); });
    pinL.style.opacity = 0;
    await wait(200);
    pinL.textContent = stages[i][0];
    pinL.style.opacity = 1;
    clearInterval(creep);
    const from = i ? zone[i - 1] : 0.02, to = zone[i];
    let p = from;
    meter.to(p, 300);
    creep = setInterval(() => { p += (to - p) * 0.09; meter.to(p, 300); }, 300);
  };
  (async () => {
    for (let i = 0; i < stages.length; i++) {
      if (dead) return;
      await setStage(i);
      await wait(i === 3 ? 2400 : 1500);
      if (dead) return;
      if (state.forceEnd === 'held' && i === 4) {
        clearInterval(creep);
        $('[data-title]', app).textContent = 'One more look.';
        $('[data-lede]', app).textContent = 'Our check flagged parts of this mix, so one of our team is reviewing it before it goes further. They use it only to judge its quality.';
        $('[data-time]', app).textContent = 'If nobody has decided within 24 hours, we decline and delete the mix, and you owe nothing.';
        pinL.textContent = 'One more look';
        list.hidden = true;
        state.forceEnd = '';
        return;
      }
      if (state.forceEnd === 'failed' && i === 3) {
        state.forceEnd = '';
        dead = true;
        meter.partTo_(1, 400);
        endWith('This mix could not be made.', 'You owe nothing. The fault was on our side, and your invoice is void. Your songs have been deleted, so a new mix starts with a new upload.');
        return;
      }
    }
    clearInterval(creep);
    readyView(ready, meter, pin);
  })();
}

async function readyView(tracks, meter, pin) {
  // Progress completes. All rows collapse into one long bar: the whole mix.
  meter.to(1.04, 900);
  await wait(900);
  $('[data-withdraw]', app).hidden = true;
  $('[data-stages]', app).hidden = true;
  $('[data-time]', app).hidden = true;
  const rows = $('[data-rows]', app);
  rows.classList.add('collapse');
  await wait(240);
  rows.hidden = true;
  $('[data-title]', app).textContent = 'Your mix is ready.';
  const when = new Date(Date.now() + 864e5);
  const time = when.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
  const date = when.toLocaleDateString('en-GB', { day: 'numeric', month: 'long' });
  $('[data-lede]', app).textContent = `This is the only copy. Your link is open until ${time} on ${date}.`;
  const bar = $('[data-endbar]', app);
  bar.hidden = false;
  bar.innerHTML = '<canvas aria-hidden="true"></canvas>';
  const whole = new Bars(bar.querySelector('canvas'), tracks.flatMap((t) => t.shape.filter((_, i) => i % 3 === 0)));
  whole.progress = 1;
  whole.toShape(-1e9);
  whole.born();
  pin.hidden = true;
  const mins = state.mins;
  const list = tracks.map((x, i) => `<li style="--i:${i}"><span class="tr-at num">${mmss((mins * 60 * i) / tracks.length)}</span><span class="tr-n">${esc(x.name)}</span><span class="num tr-f">${x.fig.bpm} BPM · ${x.fig.key} · Energy ${x.fig.energy}</span></li>`).join('');
  $('[data-after]', app).innerHTML = `
<div class="done">
<p class="done-f">mix.mp3 · ${hm(mins)} · ${tracks.length} songs</p>
<button class="btn" type="button" data-dl>Download your mix</button>
<p class="small" data-dl-n hidden role="status">This is a preview, so there’s no file to download.</p>
<div class="field"><label>Your private link</label><div class="linkrow"><span>sonobolt.com/m/sample-preview</span><button class="btn btn-line btn-sm" type="button" data-copy>Copy link</button></div><p class="hint">Anyone with this link can open your mix, so please treat it like a password.</p></div>
<p class="small">AED ${money(mins)}.</p>
<h2 class="h3 sectm">Tracklist</h2>
<ul class="tracks">${list}</ul>
<p class="small">BPM, key and energy are our estimates. Key is in Camelot notation.</p>
<h2 class="h3 sectm">About this mix</h2>
<p class="small" style="color:var(--soft)">Our check found nothing to flag.</p>
<p class="small">Checked by software. This is an estimate, not a review by a person.</p>
<a class="btn btn-line" href="/my-mixes/">My mixes</a>
<p class="preview"><span><b>Preview.</b> Sample data. No mix was made.</span></p>
</div>`;
  $('[data-dl]', app).addEventListener('click', () => { $('[data-dl-n]', app).hidden = false; });
  const copy = $('[data-copy]', app);
  copy.addEventListener('click', () => { copy.textContent = 'Copied'; setTimeout(() => { copy.textContent = 'Copy link'; }, 1600); });
}

show('new');
