// Sign up and sign in: the same two calls the older account page makes (routes/auth.py). A code goes to the email,
// the code opens the session. Nothing is created before the Terms were opened and ticked and the code was entered.
import { auth } from './copy.mjs';
import { LANG, C, $, call, problem, to, whoami, remember } from './api.js';
import { cache } from './ui.js';

const A = auth[LANG];
const root = $('[data-auth]');
const mode = root.dataset.auth;
const form = $('[data-form]', root), codeCard = $('[data-code-card]', root), signed = $('[data-signed]', root);
const digits = (s) => s.replace(/[٠-٩]/g, (d) => d.charCodeAt(0) - 1632).replace(/[۰-۹]/g, (d) => d.charCodeAt(0) - 1776);
const EMAIL = /^[^@\s]+@[^@\s]+\.[^\s@.]{2,}$/;
const val = (n) => form.elements[n].value.trim();
let me = null, codeEmail = '';
const opened = {};

// Where the visitor goes after the code: only these, in the page's language.
const NEXT = ['/create/', '/my-mixes/', '/account'];
const next = () => { const n = new URLSearchParams(location.search).get('next'); return to(NEXT.includes(n) ? n : mode === 'signup' ? '/create/' : '/my-mixes/'); };

function view(which) {
  form.hidden = which !== 'form';
  codeCard.hidden = which !== 'code';
  signed.hidden = which !== 'signed';
  root.querySelectorAll('[data-hide-on-code]').forEach((n) => { n.hidden = which !== 'form'; });
  (which === 'code' ? $('[name=code]', codeCard) : null)?.focus({ preventScroll: true });
}

// The acceptance tick shows the server's words (statements.py), the page's language first.
function statement(s) {
  const out = $('[data-stmt]', root);
  if (!out || !s) return;
  const [a, b] = LANG === 'ar' ? ['ar', 'en'] : ['en', 'ar'];
  out.replaceChildren(...[a, b].map((l, i) => Object.assign(document.createElement('span'), { lang: l, dir: l === 'ar' ? 'rtl' : 'ltr', className: i ? 'other' : '', textContent: s[l] })));
}

whoami().then((m) => {
  me = m;
  if (m && m.signed_in) { $('[data-who]', root).textContent = C.signedAs(m.account.name, m.account.email); view('signed'); } else view('form');
  if (m) statement(m.statement && m.statement.terms);
});

// The Terms and the Privacy Policy must be opened (the server records it) before the box can be ticked.
root.querySelectorAll('[data-doc]').forEach((a) => ['click', 'auxclick'].forEach((ev) => a.addEventListener(ev, () => {
  opened[a.dataset.doc] = true;
  a.classList.add('done');
  if (form.elements.accept && opened.terms && opened.privacy) form.elements.accept.disabled = false;
})));
const dob = form.elements.dob;
if (dob) dob.max = new Date().toISOString().slice(0, 10);

// A field's own problem is said under that field (data-ferr, read out through its aria-describedby) and the focus goes to
// it; a refusal from the server, which belongs to no one field, goes in the form's line under the button.
function setErr(box, msg, field) {
  const slot = field && $(`[data-ferr="${field.name}"]`, form);
  (slot || box).textContent = msg;
  if (field) { field.setAttribute('aria-invalid', 'true'); field.focus(); }
}
function clear() {
  form.querySelectorAll('[aria-invalid]').forEach((n) => n.removeAttribute('aria-invalid'));
  form.querySelectorAll('[data-ferr]').forEach((n) => { n.textContent = ''; });
  $('[data-err]', form).textContent = '';
}
// Typing in a field marked wrong clears its mark at once; the full check runs again on the next send.
form.addEventListener('input', (e) => {
  const f = e.target;
  if (!f.hasAttribute || !f.hasAttribute('aria-invalid')) return;
  f.removeAttribute('aria-invalid');
  const slot = $(`[data-ferr="${f.name}"]`, form);
  if (slot) slot.textContent = '';
});

function check() {
  if (mode === 'signin') return EMAIL.test(val('email')) ? null : [A.mEmail, 'email'];
  if (!val('name')) return [A.mName, 'name'];
  if (digits(val('phone')).replace(/\D/g, '').length < 8) return [A.mPhone, 'phone'];
  if (!EMAIL.test(val('email'))) return [A.mEmail, 'email'];
  if (!val('dob')) return [A.mDob, 'dob'];
  if (!(opened.terms && opened.privacy)) return [A.mOpen, 'accept'];
  if (!form.elements.accept.checked) return [A.mAccept, 'accept'];
  return null;
}

function reason(res) {
  if (res.status === 403 && mode === 'signup' && !/could not be verified/.test(res.body.detail || '')) return A.under18;
  return problem(res);
}

async function send() {
  return mode === 'signup'
    ? call('/api/auth/signup', { json: { name: val('name'), phone: digits(val('phone')), email: val('email'), dob: val('dob'), accept: form.elements.accept.checked, statement_sha256: me && me.statement_sha256, platform: 'web' } })
    : call('/api/auth/signin', { json: { email: val('email') } });
}

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  clear();
  const bad = check();
  if (bad) { setErr($('[data-err]', form), bad[0], form.elements[bad[1]]); return; }
  const go = $('[type=submit]', form);
  go.disabled = true;
  const res = await send();
  go.disabled = false;
  if (!res.ok) { setErr($('[data-err]', form), reason(res)); return; }
  codeEmail = val('email');
  $('[data-sent]', codeCard).textContent = A.sent(codeEmail);
  $('[name=code]', codeCard).value = '';
  $('[data-code-err]', codeCard).textContent = '';
  view('code');
});

$('[data-code-form]', codeCard).addEventListener('submit', async (e) => {
  e.preventDefault();
  const err = $('[data-code-err]', codeCard), code = digits($('[name=code]', codeCard).value).replace(/\D/g, '');
  const box = $('[name=code]', codeCard);
  box.removeAttribute('aria-invalid');
  if (code.length !== 6) { err.textContent = A.mCode; box.setAttribute('aria-invalid', 'true'); box.focus(); return; }
  const go = $('[type=submit]', codeCard);
  go.disabled = true;
  const res = await call('/api/auth/verify', { json: { email: codeEmail, code, next: '/' } });
  go.disabled = false;
  if (res.status === 400) { err.textContent = A.badCode; box.setAttribute('aria-invalid', 'true'); box.select(); return; }
  if (res.status === 403 && !/could not be verified/.test(res.body.detail || '')) { err.textContent = A.refused; return; }
  if (!res.ok) { err.textContent = problem(res); return; }
  if (mode === 'signup') cache.set('welcome', 1);          // a new account: the Create page says it is ready, once
  location.assign(next());
});
$('[data-resend]', codeCard).addEventListener('click', async () => {
  const res = await send();
  $('[data-code-err]', codeCard).textContent = res.ok ? '' : reason(res);
});
$('[data-other]', codeCard).addEventListener('click', () => view('form'));
$('[data-signout]', root)?.addEventListener('click', async () => { await call('/api/auth/signout', { json: {} }); location.reload(); });
remember();
