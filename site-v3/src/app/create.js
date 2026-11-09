// Create a mix, for real: songs, length and style go to POST /api/jobs with the ticks the Terms need (routes/orders.py),
// then the page follows the job (GET /api/jobs/{id}) to the download. With Stripe on, the order answer carries
// checkout_url and the page goes there; Stripe returns to /#job=… and the old order page forwards it here.
// Words: copy.mjs. Prices, limits and the tick wording: only from the server (/api/config, /api/quote).
import { create } from './copy.mjs';
import { Meter, reduced, world } from '../ui/parts.js';
import { LANG, C, $, esc, to, call, problem, whoami, remember, csrf } from './api.js';

const T = create[LANG];
const app = $('[data-app]');
const S = { cfg: null, files: [], preset: 'dj', move: '', request: '', qt: null, all: false, key: null, id: null, timer: 0, qtimer: 0, seq: 0 };
const OK = /\.(mp3|wav|m4a|flac|zip)$/i, JOB = /job=([0-9a-f]{32})/;
const size = (b) => (b >= 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`);
const isZip = (f) => /\.zip$/i.test(f.name);
const stmt = (s) => { const [a, b] = LANG === 'ar' ? ['ar', 'en'] : ['en', 'ar']; return `<span lang="${a}">${esc(s[a])}</span><span class="other" lang="${b}" dir="${b === 'ar' ? 'rtl' : 'ltr'}">${esc(s[b])}</span>`; };
const requestText = () => [S.move, S.request.trim()].filter(Boolean).join('. ');
const SITE = (document.querySelector('meta[name=site-url]') || {}).content || '';          // the marketing site, set by the server
const sign = (p) => `${to(p)}?next=/create/`;

function show(html, mount) {
  const swap = () => { app.innerHTML = html; app.style.opacity = 1; scrollTo({ top: 0, behavior: 'instant' }); mount && mount(); };
  if (reduced() || !app.firstElementChild || app.querySelector('noscript')) swap(); else { app.style.opacity = 0; setTimeout(swap, 160); }
}

// --------------------------------------------------------------- gates
const gate = () => (world({ view: 'calm' }), show(`<div class="ap-head"><h1 class="h2">${T.gateTitle}</h1><p class="lede">${T.gateLede}</p></div>
<div class="go2"><a class="btn" href="${sign('/sign-in/')}">${C.signIn}</a><a class="btn btn-line" href="${sign('/sign-up/')}">${C.signUp}</a></div>`));
const termsGate = () => show(`<div class="ap-head"><h1 class="h2">${T.termsGate}</h1></div><div class="go2"><a class="btn" href="/account">${T.termsGo}</a></div>`);

// --------------------------------------------------------------- new mix
function newView() {
  const c = S.cfg;
  world({ view: 'create', files: S.files.slice(), sent: [], job: null });          // each song becomes a lane, read in this browser
  show(`<div class="ap-head"><h1 class="h2">${T.title}</h1></div>
<div class="drop" data-drop>
<div class="drop-meter"><canvas data-drop-meter aria-hidden="true"></canvas></div>
<p class="drop-t" data-drop-t>${matchMedia('(hover:none)').matches ? T.dropTouch : T.drop}</p>
<div class="drop-b"><label class="btn" tabindex="0" data-choose>${T.choose}<input class="sr" tabindex="-1" type="file" multiple accept=".mp3,.wav,.m4a,.flac,.zip,audio/*" data-file></label></div>
<p class="small">${T.limits(c.max_file_mb, c.max_files, c.max_total_mb)}</p>
<p class="small">${T.rights} <a class="link" href="${SITE}${LANG === 'ar' ? '/ar' : ''}/terms/#6">${T.rightsLink}</a></p>
</div>
<p class="note-line" data-note hidden role="status"></p>
<div class="list-h" data-list-h hidden><p data-count></p></div>
<ul class="rows" data-rows></ul>
<button class="link rows-all" type="button" data-all hidden></button>
<div class="est" data-est hidden><p class="est-l" data-est-line aria-live="polite"></p><p class="small" data-est-note></p><div class="go2"><button class="btn btn-line" type="button" data-more>${T.more}</button></div></div>
<form class="opts" id="opts" data-opts hidden novalidate>
<fieldset class="o"><legend class="lab">${T.styleQ}</legend>
<div class="chips"><label class="chip"><input type="radio" name="style" value="dj" ${S.preset === 'dj' ? 'checked' : ''}><span>${T.dj}</span></label><label class="chip"><input type="radio" name="style" value="full" ${S.preset === 'full' ? 'checked' : ''}><span>${T.full}</span></label></div>
<p class="small" data-style-d></p>
</fieldset>
<fieldset class="o"><legend class="lab">${T.moveQ}</legend>
<div class="chips">${T.moves.map(([v, label]) => `<label class="chip"><input type="radio" name="move" value="${esc(v)}" ${S.move === v ? 'checked' : ''}><span>${label}</span></label>`).join('')}</div>
</fieldset>
<div class="field o"><label for="req">${T.reqQ}</label><textarea class="area" id="req" maxlength="950" placeholder="${esc(T.reqPh)}" data-req>${esc(S.request)}</textarea><p class="err" data-req-err></p></div>
</form>
<div class="stick" data-stick hidden><p class="stick-s" data-stick-s></p><button class="btn" type="submit" form="opts" data-continue>${T.cont}</button></div>`, mountNew);
}

function say(notes) { const n = $('[data-note]', app); n.hidden = !notes.length; n.textContent = notes.join(' '); }
function addFiles(list) {
  const c = S.cfg, notes = [];
  for (const f of list) {
    if (!OK.test(f.name)) { notes.push(T.badType(f.name)); continue; }
    if (f.size > c.max_file_mb * 1048576) { notes.push(T.tooBig(f.name, c.max_file_mb)); continue; }
    if (S.files.some((x) => x.name === f.name && x.size === f.size)) { notes.push(T.dup(f.name)); continue; }
    if (S.files.length >= c.max_files) { notes.push(T.tooMany(c.max_files)); break; }
    if (S.files.reduce((a, x) => a + x.size, f.size) > c.max_total_mb * 1048576) { notes.push(T.overTotal(c.max_total_mb)); continue; }
    S.files.push(f);
  }
  say(notes);
  refresh();
}

function rows() {
  const list = $('[data-rows]', app), clip = S.files.length > 5 && !S.all;
  list.replaceChildren();
  S.files.forEach((f, i) => {
    if (clip && i >= 5) return;
    const li = document.createElement('li');
    li.className = 'row';
    li.innerHTML = `<div class="row-b"><span class="row-t" dir="auto">${esc(f.name)}</span><span class="row-f num" dir="ltr">${isZip(f) ? T.zip : ''} ${size(f.size)}</span><button class="row-x" type="button" aria-label="${esc(T.remove(f.name))}"></button></div>`;
    li.querySelector('.row-x').addEventListener('click', () => { S.files.splice(S.files.indexOf(f), 1); refresh(); });
    list.append(li);
  });
  const all = $('[data-all]', app);
  all.hidden = S.files.length <= 5;
  all.textContent = S.all ? T.fewer : T.all(S.files.length);
}

function refresh() {
  if (!$('[data-opts]', app)) return;
  S.key = null;          // the order changed: it is a new order, so it gets a new key
  const n = S.files.length, bytes = S.files.reduce((a, f) => a + f.size, 0);
  world({ files: S.files.slice() });
  rows();
  $('[data-list-h]', app).hidden = !n;
  $('[data-count]', app).textContent = T.count(n, size(bytes));
  $('[data-opts]', app).hidden = !n;
  $('[data-drop]', app).classList.toggle('compact', n > 0);
  S.dropMeter.to(Math.min(0.62, (n / 28) * 0.62) + 0.02, 240);
  $('[data-style-d]', app).textContent = S.preset === 'dj' ? T.djD : T.fullD;
  $('[data-stick]', app).hidden = !n;
  $('[data-est]', app).hidden = !n;
  S.qt = null;
  describe();
  clearTimeout(S.qtimer);
  S.qtimer = setTimeout(estimate, 150);
}

// The length of the mix and its price. THE ONE FUNCTION TO SWAP when the server's estimate lands (pricing.py and /api/quote on
// claude/length-estimate-20261109, docs/LENGTH-ESTIMATE.md "API"): it must set S.qt = { quote: { minutes, total, ... } } for the
// current files and style. Until then: a stub. The length is a guess (songs times the server's average per song, from
// /api/config), and the price is the server's own quote for that length (POST /api/quote). A .zip counts one song per 5 MB.
// ponytail: stub; the real estimate replaces guessMinutes and this call.
const songsIn = (f) => (isZip(f) ? Math.max(1, Math.round(f.size / 5e6)) : 1);
const guessMinutes = () => {
  const c = S.cfg, per = S.preset === 'dj' ? c.song_estimate.dj_avg_minutes : c.song_estimate.full_avg_minutes;
  return Math.min(c.max_minutes, Math.max(c.min_minutes, Math.round(S.files.reduce((a, f) => a + songsIn(f), 0) * per)));
};
async function estimate() {
  const seq = ++S.seq, minutes = guessMinutes(), r = await call('/api/quote', { json: { preset: S.preset, hours: minutes / 60, clean: false, uploaded: S.files.length, song_minutes: [] } });
  if (seq !== S.seq || !$('[data-opts]', app)) return;
  S.qt = r.ok ? r.body : null;
  describe(r.ok ? '' : problem(r));
}
function describe(error = '') {
  const q = S.qt, n = S.files.length, zip = S.files.some(isZip);
  $('[data-est-line]', app).textContent = error || (q ? T.estLine(C.len(q.quote.minutes), q.quote.total) : '');
  $('[data-est-note]', app).textContent = zip ? `${T.estNote} ${T.estZip}` : T.estNote;
  $('[data-stick-s]', app).textContent = q ? T.stick(C.len(q.quote.minutes), q.quote.total) : '';
  $('[data-continue]', app).disabled = !q || (n < S.cfg.min_files && !zip);
}

function mountNew() {
  S.dropMeter = new Meter($('[data-drop-meter]', app), { p: 0.02, pad: 4 });
  const file = $('[data-file]', app), drop = $('[data-drop]', app);
  file.addEventListener('change', () => { addFiles(file.files); file.value = ''; });
  $('[data-choose]', app).addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); file.click(); } });
  $('[data-all]', app).addEventListener('click', () => { S.all = !S.all; rows(); const b = $('[data-all]', app); b.textContent = S.all ? T.fewer : T.all(S.files.length); });
  const opts = $('[data-opts]', app);
  $('[data-more]', app).addEventListener('click', () => file.click());
  opts.addEventListener('change', (e) => { const { name, value } = e.target; if (name === 'style') S.preset = value; if (name === 'move') S.move = value; refresh(); });
  const req = $('[data-req]', app);
  req.addEventListener('input', () => { S.request = req.value; $('[data-req-err]', app).textContent = req.value.length >= 950 ? T.reqMax : ''; S.key = null; });
  opts.addEventListener('submit', (e) => { e.preventDefault(); if (!$('[data-continue]', app).disabled) confirmView(); });
  refresh();
}

// --------------------------------------------------------------- check and place the order
function confirmView() {
  world({ view: 'confirm', sent: [] });
  const st = S.cfg.statements[S.preset], q = S.qt.quote;
  const tick = (k, html) => `<div><label class="tick"><input type="checkbox" data-t="${k}"><span>${html}</span></label><p class="err" data-t-err="${k}"></p></div>`;
  const docs = `<span class="doclinks"><a class="link" href="/terms${LANG === 'ar' ? '?lang=ar' : ''}" target="_blank" rel="noopener">${esc(LANG === 'ar' ? 'شروط الخدمة' : 'Terms of Service')}</a> · <a class="link" href="/privacy${LANG === 'ar' ? '?lang=ar' : ''}" target="_blank" rel="noopener">${esc(LANG === 'ar' ? 'سياسة الخصوصية' : 'Privacy Policy')}</a></span>`;
  show(`<div class="ap-head"><h1 class="h2">${T.checkH}</h1><p class="small" data-who></p></div>
<form class="opts" style="margin-top:0" data-order novalidate>
<dl class="sum">
<div><dt>${T.sSongs}</dt><dd>${S.files.some(isZip) ? S.files.length : C.songs(S.files.length)}</dd></div>
<div><dt>${T.sStyle}</dt><dd>${S.preset === 'dj' ? T.dj : T.full}</dd></div>
<div><dt>${T.sLen}</dt><dd dir="auto">${C.len(q.minutes)}</dd></div>
${S.move ? `<div><dt>${T.sMove}</dt><dd dir="auto">${esc((T.moves.find(([v]) => v === S.move) || [0, S.move])[1])}</dd></div>` : ''}
</dl>
<div><p class="small">${T.sTotal}</p><p class="total" dir="ltr">${esc(q.total)}</p></div>
<div style="display:grid;gap:8px"><p class="small">${T.pay(q.total)}</p><p class="small stmt">${stmt(S.cfg.statements[S.preset].delivery)}</p></div>
<div><h2 class="h3" style="margin-bottom:8px">${T.before}</h2>
${tick('rights', stmt(st.rights))}${tick('age', stmt(st.age))}${tick('residence', stmt(st.residence))}${tick('terms', `${stmt(st.terms)} ${docs}`)}</div>
<div class="sending" data-sending hidden><canvas class="prog" data-prog aria-hidden="true"></canvas><p class="small" data-sending-t role="status"></p></div>
<div class="go2"><button class="btn" type="submit" data-place>${T.place}</button><button class="link" type="button" data-back>${T.back}</button></div>
<p class="err" data-order-err role="alert"></p>
</form>`, mountConfirm);
}

function mountConfirm() {
  $('[data-who]', app).textContent = S.me ? T.toEmail(S.me.account.email) : '';
  $('[data-back]', app).addEventListener('click', newView);
  $('[data-order]', app).addEventListener('submit', (e) => { e.preventDefault(); place(); });
}

function place() {
  const form = $('[data-order]', app), err = $('[data-order-err]', app);
  let bad = null;
  ['rights', 'age', 'residence', 'terms'].forEach((k) => { const b = $(`[data-t="${k}"]`, app); $(`[data-t-err="${k}"]`, app).textContent = b.checked ? '' : T.ticks; if (!b.checked && !bad) bad = b; });
  if (bad) { bad.focus(); return; }
  const fd = new FormData();
  S.files.forEach((f) => fd.append('files', f, f.name));
  fd.append('preset', S.preset); fd.append('hours', String(S.qt.quote.minutes / 60));          // the estimate the customer saw; the price held is the quote for it fd.append('clean', '');
  ['rights', 'age', 'residence', 'terms'].forEach((k) => fd.append(k, '1'));
  fd.append('statements_sha256', S.cfg.statements_sha256[S.preset]);          // the wording this page showed (B6)
  fd.append('request', requestText());
  S.key = S.key || (crypto.randomUUID ? crypto.randomUUID() : `${Date.now().toString(36)}${Math.random().toString(36).slice(2)}0000000000`);          // one key per attempt; a retry reuses it
  const sending = $('[data-sending]', app), meter = new Meter($('[data-prog]', app), { p: 0, pad: 4 }), label = $('[data-sending-t]', app);
  const head = $('.ap-head h1', app), checkH = head.textContent;
  // While the songs travel, the screen is the upload alone: the title, one line and the world. The form comes back on a refusal.
  const lock = (on) => { form.querySelectorAll('input,button').forEach((n) => { n.disabled = on; }); sending.hidden = !on; app.classList.toggle('is-sending', on); head.textContent = on ? T.uploading : checkH; if (on) scrollTo({ top: 0, behavior: 'instant' }); world({ view: on ? 'upload' : 'confirm', sent: [] }); };
  err.textContent = ''; lock(true); label.textContent = T.upCount(0, S.files.length);
  const xhr = new XMLHttpRequest();
  xhr.open('POST', '/api/jobs');
  xhr.setRequestHeader('X-CSRF-Token', csrf());
  xhr.setRequestHeader('Idempotency-Key', S.key);
  // The files travel in one request, in order: each file's share is read from the bytes sent so far.
  const total = S.files.reduce((a, f) => a + f.size, 0);
  // Every byte sent, the answer not yet back: the server is checking the files (the malware scan, up to ~90 s on a cold start).
  const checking = (on) => { world({ checking: on }); if (on) { meter.set(1); label.textContent = T.checking; } };
  xhr.upload.onload = () => checking(true);
  xhr.upload.onprogress = (ev) => {
    if (!ev.lengthComputable) return;
    const p = ev.loaded / ev.total;
    if (p >= 1) { checking(true); return; }
    meter.set(p);
    let left = p * total;
    const sent = S.files.map((f) => { const v = Math.max(0, Math.min(1, left / f.size)); left -= f.size; return v; });
    world({ sent });          // each lane fills as its own bytes go, and locks when they are all there
    const line = T.upCount(sent.filter((v) => v >= 1).length, S.files.length);
    if (label.textContent !== line) label.textContent = line;          // only when a song is in: no layout on every tick
  };
  xhr.onerror = () => { checking(false); lock(false); err.textContent = C.net; };          // the key stays: a retry cannot make a second order
  xhr.onload = () => {
    checking(false);
    let body = {};
    try { body = JSON.parse(xhr.responseText); } catch (_) { /* not JSON */ }
    if (xhr.status === 201 && body.id) {
      S.key = null; S.files = [];
      location.hash = `job=${body.id}`;
      if (/^https:\/\//.test(body.checkout_url || '')) { location.href = body.checkout_url; return; }
      jobView(body.id);
      return;
    }
    lock(false);
    if (xhr.status < 500 && xhr.status !== 409) S.key = null;
    err.textContent = `${T.placeFail} ${problem({ status: xhr.status, body })}`;
    if (xhr.status === 401) err.insertAdjacentHTML('beforeend', ` <a class="link" href="${sign('/sign-in/')}">${C.signIn}</a>`);
    if (xhr.status === 428) err.insertAdjacentHTML('beforeend', ' <a class="link" href="/account">' + T.termsGo + '</a>');
  };
  requestAnimationFrame(() => setTimeout(() => xhr.send(fd)));          // the upload screen paints first; packing the files takes a moment
}

// --------------------------------------------------------------- following a job
function jobView(id) {
  S.id = id;
  world({ view: 'job', job: null, sent: [], checking: false });
  show(`<div class="ap-head"><h1 class="h2" data-title></h1><p class="lede" data-lede></p></div>
<div class="go2" data-actions></div><div class="after" data-after></div>
<dialog class="dlg" data-dlg><h2 class="h3">${T.withdrawQ}</h2><p class="small">${T.withdrawD}</p><div class="go2"><button class="btn" type="button" data-dlg-yes>${T.withdrawYes}</button><button class="btn btn-line" type="button" data-dlg-no>${T.withdrawNo}</button></div></dialog>`, () => {
    $('[data-dlg-no]', app).addEventListener('click', () => $('[data-dlg]', app).close());
    $('[data-dlg-yes]', app).addEventListener('click', withdraw);
    poll();
  });
}

async function poll() {
  clearTimeout(S.timer);
  const id = S.id, r = await call(`/api/jobs/${id}`);
  if (id !== S.id || !$('[data-title]', app)) return;
  if (r.status === 404) { paint(null); return; }
  if (!r.ok) { S.timer = setTimeout(poll, 4000); return; }
  paint(r.body);
  const s = r.body.state;
  if (s === 'uploading' || s === 'composing' || s === 'awaiting_payment') S.timer = setTimeout(poll, 2000);
  else if (s === 'held') S.timer = setTimeout(poll, 20000);
}

async function withdraw() {
  $('[data-dlg]', app).close();
  const r = await call(`/api/jobs/${S.id}/withdraw`, { method: 'POST' });
  if (r.ok) paint(r.body); else $('[data-lede]', app).textContent = problem(r);
  poll();
}

function paint(job) {
  world({ job });          // state only: the world shows the songs locked in, then the finished mix; never a progress meter
  const title = $('[data-title]', app), lede = $('[data-lede]', app), act = $('[data-actions]', app), after = $('[data-after]', app);
  const set = (t, l) => { title.textContent = t; lede.textContent = l || ''; };
  const btn = (html) => { act.innerHTML = html; };
  const again = `<a class="btn btn-line" href="${to('/create/')}">${T.another}</a><a class="link" href="${to('/my-mixes/')}">${T.mixes}</a>`;
  btn(''); after.replaceChildren();
  if (!job) { set(T.notFound, ''); btn(again); return; }
  if (job.expired) {
    set(T.goneT, T.gone(job.expires_at ? C.day(new Date(job.expires_at * 1000)) : '', job.retention_hours || 24));
    if (job.invoice) after.innerHTML = invoiceLink(job.invoice);
    btn(again); return;
  }
  const stop = `<button class="link" type="button" data-withdraw>${T.withdraw}</button>`;
  switch (job.state) {
    case 'awaiting_payment':
      set(T.awaiting, T.awaitingLede); btn(`<button class="btn" type="button" data-pay>${T.payNow}</button>${stop}`);
      $('[data-pay]', app).addEventListener('click', async () => {
        const r = await call(`/api/jobs/${S.id}/pay`, { method: 'POST' });
        if (r.ok && /^https:\/\//.test(r.body.checkout_url || '')) location.href = r.body.checkout_url; else lede.textContent = problem(r);
      });
      break;
    case 'uploading': case 'composing': set(T.inTitle, T.inLede); btn(stop); break;          // no percent, no stage: the songs are in, the mix is being made
    case 'held': set(T.held, T.heldLede); btn(stop); break;
    case 'failed': set(job.withdrawn ? T.withdrawn : T.failed, job.withdrawn ? '' : `${job.message || ''} ${T.failedLede}`.trim()); btn(again); break;
    case 'ready': ready(job); return;
    default: set(T.inTitle, T.inLede);
  }
  const w = $('[data-withdraw]', app);
  if (w) w.addEventListener('click', () => $('[data-dlg]', app).showModal());
}
const invoiceLink = (i) => `<p class="small"><a class="link" href="${esc(i.html_url)}" target="_blank" rel="noopener">${esc(T.invoice(i.number))}</a></p>`;

function ready(job) {
  const lede = job.expires_at ? T.readyLede(C.when(new Date(job.expires_at * 1000))) : T.readyMail;
  $('[data-title]', app).textContent = T.ready;
  $('[data-lede]', app).textContent = lede;
  const m = job.mix || {};
  $('[data-actions]', app).innerHTML = `<a class="btn" href="${esc(m.url)}?download=1" download>${T.dl}</a><a class="btn btn-line" href="${to('/my-mixes/')}">${T.mixes}</a>`;
  const tracks = (job.tracks || []).map((t, i) => `<li style="--i:${i}"><span class="tr-n" dir="auto">${esc(t.title)}</span><span class="num tr-f">${esc(T.tr(t.bpm, t.camelot, t.energy))}</span></li>`).join('');
  $('[data-after]', app).innerHTML = `<div class="done"><audio class="player" controls preload="none" src="${esc(m.url)}"></audio>
${job.invoice ? invoiceLink(job.invoice) : ''}
${tracks ? `<h2 class="h3 sectm">${T.track}</h2><ul class="tracks">${tracks}</ul><p class="small">${T.estimates}</p>` : ''}
${(job.notes || []).length ? `<h2 class="h3 sectm">${T.notes}</h2><p class="small" dir="auto">${esc(job.notes.join(' '))}</p>` : ''}</div>`;
}

// --------------------------------------------------------------- start
// Dropping files anywhere on the page adds them while the "new mix" screen is showing (bound once, whatever the screen).
const dropBox = () => $('[data-drop]', app);
addEventListener('dragover', (e) => { e.preventDefault(); dropBox()?.classList.add('over'); });
addEventListener('dragleave', (e) => { if (!e.relatedTarget) dropBox()?.classList.remove('over'); });
addEventListener('drop', (e) => { e.preventDefault(); if (dropBox()) { dropBox().classList.remove('over'); addFiles(e.dataTransfer.files); } });
(async () => {
  if (remember()) return;
  const [me, cfg] = await Promise.all([whoami(), call('/api/config')]);
  S.me = me; S.cfg = cfg.ok ? cfg.body : null;
  const hash = JOB.exec(location.hash);
  if (hash) { jobView(hash[1]); return; }
  if (!S.cfg) { show(`<div class="ap-head"><h1 class="h2">${T.title}</h1><p class="lede">${C.net}</p></div><div class="go2"><button class="btn" type="button" data-reload>${C.retry}</button></div>`, () => $('[data-reload]', app).addEventListener('click', () => location.reload())); return; }
  if (!me || !me.signed_in) gate();
  else if (me.terms_current === false) termsGate();
  else newView();
})();
