// The account page: who is signed in, accepting a new Terms version, and deleting the account with a fresh emailed code
// (routes/auth.py). Also the public /account/delete page: signed out, it says how to delete.
import { account } from './copy.mjs';
import { LANG, C, $, call, problem, to, whoami, remember } from './api.js';

const A = account[LANG];
const root = $('[data-account-page]');
const part = (n) => $(`[data-${n}]`, root);
const digits = (s) => s.replace(/[٠-٩]/g, (d) => d.charCodeAt(0) - 1632).replace(/[۰-۹]/g, (d) => d.charCodeAt(0) - 1776);
const el = (tag, cls, text) => Object.assign(document.createElement(tag), { className: cls || '', textContent: text ?? '' });
const opened = {};
let me = null;

function details() {
  const a = me.account, dl = part('details');
  const row = (k, v, dir, extra) => {
    const dd = el('dd', '', v);
    if (dir) dd.dir = dir;
    if (extra) dd.append(el('span', 'mute', ` · ${extra}`));
    const d = document.createElement('div');
    d.append(el('dt', '', k), dd);
    return d;
  };
  dl.replaceChildren(row(A.rName, a.name, 'auto'), row(A.rEmail, a.email, 'ltr'), row(A.rPhone, a.phone, 'ltr', A.notVerified), row(A.rTerms, A.version(a.terms_version)));
}

// The acceptance tick shows the server's words (statements.py), the page's language first.
function statement(s) {
  const [a, b] = LANG === 'ar' ? ['ar', 'en'] : ['en', 'ar'];
  part('stmt').replaceChildren(...[a, b].map((l, i) => Object.assign(el('span', i ? 'other' : '', s[l]), { lang: l, dir: l === 'ar' ? 'rtl' : 'ltr' })));
}

function render() {
  const signed = !!(me && me.signed_in), onDelete = location.pathname.endsWith('/delete');
  part('loading').hidden = true;
  part('gate').hidden = signed || onDelete;
  part('in').hidden = !signed;
  part('delete').hidden = !signed && !onDelete;
  part('delete-in').hidden = !signed;
  part('out').hidden = signed;
  part('reaccept').hidden = !(signed && me.terms_current === false);
  if (signed) { details(); statement(me.statement.terms); }
}

root.querySelectorAll('[data-doc]').forEach((a) => ['click', 'auxclick'].forEach((ev) => a.addEventListener(ev, () => {
  opened[a.dataset.doc] = true;
  a.classList.add('done');
  if (opened.terms && opened.privacy) part('accept-box').disabled = false;
})));

part('accept-go').addEventListener('click', async () => {
  const err = part('accept-err');
  if (!(opened.terms && opened.privacy)) { err.textContent = A.mOpen; return; }
  if (!part('accept-box').checked) { err.textContent = A.mAccept; return; }
  const r = await call('/api/account/accept', { json: { statement_sha256: me.statement_sha256, platform: 'web' } });
  if (!r.ok) { err.textContent = problem(r); return; }
  err.textContent = '';
  me = r.body;
  render();
});

part('signout').addEventListener('click', async () => { await call('/api/auth/signout', { json: {} }); location.reload(); });

part('delete-start').addEventListener('click', async () => {
  const err = part('delete-err'), r = await call('/api/account/delete/start', { json: {} });
  if (!r.ok) { err.textContent = problem(r); return; }
  err.textContent = '';
  part('warn').textContent = A.deleteWarn(r.body.unfinished || 0, r.body.waiting || 0);
  part('delete-form').hidden = false;
  part('delete-start').hidden = true;
  $('[name=code]', part('delete-form')).focus();
});
part('delete-cancel').addEventListener('click', () => { part('delete-form').hidden = true; part('delete-start').hidden = false; part('delete-err').textContent = ''; });
part('delete-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const err = part('delete-err'), code = digits($('[name=code]', part('delete-form')).value).replace(/\D/g, '');
  if (code.length !== 6) { err.textContent = A.mCode; return; }
  const r = await call('/api/account/delete', { json: { code } });
  if (r.status === 400) { err.textContent = A.badCode; return; }
  if (!r.ok) { err.textContent = problem(r); return; }
  ['in', 'delete', 'gate'].forEach((n) => { part(n).hidden = true; });
  part('deleted').hidden = false;
  scrollTo({ top: 0 });
});

(async () => {
  if (remember()) return;
  me = await whoami();
  render();
  if (location.pathname.endsWith('/delete')) part('delete').scrollIntoView();
})();
