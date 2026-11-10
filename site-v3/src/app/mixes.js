// My mixes: the signed-in account's own jobs (GET /api/me/mixes), each with its real state, expiry and download link.
import { mixes } from './copy.mjs';
import { LANG, C, $, esc, to, call, problem, whoami, remember } from './api.js';
import { cache } from './ui.js';

const T = mixes[LANG];
const root = $('[data-mixes]');
const list = $('[data-list]', root), empty = $('[data-empty]', root), fail = $('[data-error]', root), gate = $('[data-gate]', root), acct = $('[data-account]', root);
const BUSY = ['awaiting_payment', 'uploading', 'composing'];
let timer = 0;

function status(j) {
  if (j.withdrawn) return T.withdrawn;
  if (j.state === 'awaiting_payment') return T.pay;
  if (j.state === 'uploading') return T.queued;
  if (j.state === 'composing') return T.making;          // no percent: the owner keeps the process private
  if (j.state === 'held') return T.held;
  if (j.state === 'failed') return T.failed;
  if (j.expired) return T.closed(C.day(new Date((j.expires_at || j.created_at) * 1000)));
  return j.expires_at ? T.open(C.when(new Date(j.expires_at * 1000))) : T.ready;
}

function row(j, i) {
  const inv = j.invoice, n = (j.tracks || []).length;
  const len = inv ? C.hm(inv.delivered_length || inv.requested_length || '') : '';
  const amount = inv ? (inv.status === 'void' ? '0' : inv.total_amount) : '';
  const open = `${to('/create/')}#job=${j.id}`;
  let act = `<a class="btn btn-line" href="${open}">${T.watch}</a>`;
  if (j.state === 'awaiting_payment') act = `<a class="btn" href="${open}">${T.payNow}</a>`;
  else if (j.state === 'ready' && !j.expired && j.mix && j.mix.url) act = `<a class="btn" href="${esc(j.mix.url)}?download=1" download data-dl>${T.dl}</a>`;
  else if (j.state === 'failed' || j.expired) act = `<a class="btn btn-line" href="${to('/create/')}">${T.again}</a>`;
  return `<li class="mx-r" style="--i:${Math.min(i, 8)}"><div class="mx-m"><p class="mx-st">${esc(status(j))}</p><p class="mx-sum" dir="auto">${esc(T.sum(len, n ? C.songs(n) : '', amount))}</p>${inv ? `<p class="mx-sum"><a class="link" href="${esc(inv.html_url)}" target="_blank" rel="noopener">${esc(T.invoice)} ${esc(inv.number)}</a></p>` : ''}</div>${act}</li>`;
}

function draw(mixes) {
  const all = mixes.slice().sort((a, b) => (b.created_at || 0) - (a.created_at || 0));
  $('[data-loading]', root).hidden = true;
  list.hidden = !all.length;
  empty.hidden = !!all.length;
  list.innerHTML = all.map(row).join('');
  return all;
}

// Stale-while-revalidate: the list this tab last saw is drawn at once (ui.js cache), then the server's answer replaces it.
// While the fresh one is on its way the list says it is busy; a failure keeps what is shown and offers a retry.
async function load() {
  clearTimeout(timer);
  list.setAttribute('aria-busy', 'true');
  const r = await call('/api/me/mixes');
  list.removeAttribute('aria-busy');
  fail.hidden = r.ok;
  if (!r.ok) { $('[data-loading]', root).hidden = true; fail.querySelector('[data-error-t]').textContent = r.status === 401 ? T.gate : `${T.error} ${problem(r)}`; return; }
  cache.set('mixes', r.body.mixes || []);
  const all = draw(r.body.mixes || []);
  if (all.some((j) => BUSY.includes(j.state))) timer = setTimeout(load, 5000);
}

(async () => {
  if (remember()) return;
  const seen = cache.get('mixes');
  if (seen) draw(seen);
  const me = await whoami();
  $('[data-loading]', root).hidden = true;
  if (!me || !me.signed_in) { cache.clear(); list.hidden = empty.hidden = true; gate.hidden = false; return; }
  $('[data-who]', acct).textContent = C.signedAs(me.account.name, me.account.email);
  acct.hidden = false;
  $('[data-signout]', acct).addEventListener('click', async () => { await call('/api/auth/signout', { json: {} }); location.reload(); });
  fail.querySelector('[data-retry]').addEventListener('click', load);
  load();
})();
