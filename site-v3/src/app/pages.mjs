// The pages the app serves itself (sign up, sign in, create, my mixes), each in English and Arabic, rendered into the
// same shell as the marketing pages. build.mjs --app writes them into src/djai/lean/web/static/site/, where routes/public.py
// serves them on the app's own host, so every call the page script makes is same-origin.
import { MAX_HOURS, AED_PER_HOUR } from '../limits.js';
import { common, auth, create, mixes } from './copy.mjs';
import { auth as authCss, createCss, mixesCss } from './css.mjs';

const NEXT = '?next=';
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

const META = {
  en: {
    signup: ['Sign up', 'Create your account to start a mix.'],
    signin: ['Sign in', 'Sign in to Sonobolt.'],
    create: ['Start a mix', `Bring your songs. One mix, up to ${MAX_HOURS} hours long, in a single file. AED ${AED_PER_HOUR} per hour of mix.`],
    mixes: ['My mixes', 'Your mixes, and when each link closes.'],
    js: 'This screen needs JavaScript to read your songs.',
  },
  ar: {
    signup: ['إنشاء حساب', 'أنشئ حسابك لتبدأ مكس.'],
    signin: ['تسجيل الدخول', 'سجّل الدخول إلى Sonobolt.'],
    create: ['ابدأ مكس', `أحضِر أغانيك. مكس واحد حتى ${MAX_HOURS} ساعات في ملف واحد. ${AED_PER_HOUR} درهماً لكل ساعة من المكس.`],
    mixes: ['مكساتي', 'مكساتك، ومتى يُغلق رابط كل منها.'],
    js: 'تحتاج هذه الشاشة إلى JavaScript لقراءة أغانيك.',
  },
};

const authBody = (L, mode) => {
  const A = auth[L], Cm = common[L], p = (x) => (L === 'ar' ? '/ar' : '') + x, up = mode === 'signup';
  const [h0, h1] = up ? A.upTitle : A.inTitle;
  const field = (id, name, label, attrs = '', note = '') => `<div class="field"><label for="f-${id}">${label}</label><input class="input" id="f-${id}" name="${name}" ${attrs}>${note ? `<p class="hint" id="n-${id}">${note}</p>` : ''}</div>`;
  const fields = up
    ? `<p class="note">${A.ip}</p>
${field('name', 'name', A.name, 'autocomplete="name" maxlength="120" dir="auto" required')}
${field('phone', 'phone', A.phone, 'type="tel" autocomplete="tel" inputmode="tel" maxlength="40" dir="ltr" placeholder="+971 50 123 4567" required aria-describedby="n-phone"', A.phoneNote)}
${field('email', 'email', A.email, 'type="email" autocomplete="email" maxlength="254" dir="ltr" required aria-describedby="n-email"', A.emailNote)}
${field('dob', 'dob', A.dob, 'type="date" min="1900-01-01" autocomplete="bday" dir="ltr" required aria-describedby="n-dob"', A.dobNote)}
<p class="note" id="open-first">${A.openFirst}</p>
<div class="docs"><a class="btn btn-line btn-sm" data-doc="terms" target="_blank" rel="noopener" href="/api/auth/open/terms?lang=${L}">${A.openTerms}</a><a class="btn btn-line btn-sm" data-doc="privacy" target="_blank" rel="noopener" href="/api/auth/open/privacy?lang=${L}">${A.openPrivacy}</a></div>
<div class="tick-wrap"><label class="tick"><input type="checkbox" name="accept" disabled aria-describedby="open-first"><span class="stmt" data-stmt></span></label></div>`
    : field('email', 'email', A.email, 'type="email" autocomplete="email" maxlength="254" dir="ltr" required aria-describedby="n-email"', A.emailNote);
  return `<div class="page"><div class="auth" data-auth="${mode}">
<h1 class="h1"><span>${h0}</span> <span>${h1}</span></h1>
${up ? `<p class="lede" data-hide-on-code>${A.upLede}</p>` : ''}
<div class="form" data-signed hidden><p class="lede" data-who></p><div class="row2"><a class="btn" href="${p('/create/')}">${A.go}</a><button class="link" type="button" data-signout>${Cm.signOut}</button></div></div>
<form class="form" data-form novalidate>
${fields}
<button class="btn" type="submit">${A.send}</button>
<p class="err" data-err role="alert"></p>
</form>
<section class="form" data-code-card hidden>
<h2 class="h3">${A.enterCode}</h2><p class="small" data-sent></p>
<form class="form" data-code-form novalidate>
<div class="field"><label for="f-code">${A.code}</label><input class="input code" id="f-code" name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" dir="ltr" required></div>
<button class="btn" type="submit">${A.confirm}</button>
<div class="row2"><button class="link" type="button" data-resend>${A.resend}</button><button class="link" type="button" data-other>${A.other}</button></div>
<p class="err" data-code-err role="alert"></p>
</form></section>
<p class="alt" data-hide-on-code><a class="link" href="${p(up ? '/sign-in/' : '/sign-up/')}">${up ? A.toIn : A.toUp}</a></p>
</div></div>`;
};

const createBody = (L) => `<div class="page app-page">
<section class="ap" data-app data-page="create" aria-live="off"><noscript><h1 class="h2">${create[L].title}</h1><p class="lede" style="margin-top:12px">${META[L].js}</p></noscript></section>
</div>`;

const mixesBody = (L) => {
  const M = mixes[L], Cm = common[L], p = (x) => (L === 'ar' ? '/ar' : '') + x;
  return `<div class="page" data-mixes>
<div class="mx-top"><h1 class="h1"><span>${M.title}</span></h1></div>
<p class="small" data-loading style="margin-top:24px">${Cm.loading}</p>
<div class="mx-acct" data-account hidden><span data-who></span><a class="link" href="/account">${Cm.account}</a><button class="link" type="button" data-signout>${Cm.signOut}</button></div>
<div class="mx-gate" data-gate hidden><p class="lede">${M.gate}</p><div class="go2"><a class="btn" href="${p('/sign-in/')}${NEXT}/my-mixes/">${Cm.signIn}</a><a class="btn btn-line" href="${p('/sign-up/')}${NEXT}/my-mixes/">${Cm.signUp}</a></div></div>
<ul class="mx" data-list hidden></ul>
<div class="mx-empty" data-empty hidden><p class="lede">${M.empty}</p><a class="btn" href="${p('/create/')}">${Cm.startMix}</a></div>
<div class="mx-err" data-error hidden><p data-error-t></p><button class="btn btn-line" type="button" data-retry>${Cm.retry}</button></div>
</div>`;
};

// scripts: { signup, signin, create, mixes } as built JS. Every script is inline: the app's CSP allows only the page's own
// inline scripts, by hash (security.page_csp), so nothing is loaded from a file.
export default function appPages(scripts) {
  const out = [];
  for (const L of ['en', 'ar']) {
    const pre = L === 'ar' ? 'ar/' : '', other = L === 'ar' ? '' : '/ar';
    const page = (name, key, body, css, extra = {}) => ({
      path: pre + name, lang: L, app: true, alt: `${other}/${name}/`,
      title: META[L][key][0], description: esc(META[L][key][1]),
      css, body, script: `<script>${scripts[key]}</script>`,
      head: '<meta name="site-url" content="{{SITE_URL}}"><meta name="robots" content="noindex">', ...extra,
    });
    out.push(page('sign-up', 'signup', authBody(L, 'signup'), authCss));
    out.push(page('sign-in', 'signin', authBody(L, 'signin'), authCss, { current: 'signin' }));
    out.push(page('create', 'create', createBody(L), createCss, { noFooter: true }));
    out.push(page('my-mixes', 'mixes', mixesBody(L), mixesCss));
  }
  return out;
}
