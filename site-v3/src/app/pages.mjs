// The pages the app serves itself (sign up, sign in, create, my mixes), each in English and Arabic, rendered into the
// same shell as the marketing pages. build.mjs --app writes them into src/djai/lean/web/static/site/, where routes/public.py
// serves them on the app's own host, so every call the page script makes is same-origin.
import { MAX_HOURS, AED_PER_HOUR } from '../limits.js';
import { common, auth, create, mixes, account } from './copy.mjs';
import { auth as authCss, createCss, mixesCss, accountCss, docCss, worldCss, polish } from './css.mjs';

const NEXT = '?next=';
// The living canvas: one fixed canvas and a scrim behind every app page, driven by src/app/world/ (a self-hosted module).
const CANVAS = '<canvas class="world" id="world" aria-hidden="true"></canvas><div class="world-scrim" aria-hidden="true"></div>';
const worldTag = (src) => (src ? `<script type="module" src="${src}"></script>` : '');
// The shape of a list while it loads (css.mjs polish .sk): rows of bars where the rows will be. Hidden by the page script.
const skeleton = (label, rows = 3, extra = '') => `<div class="sk ${extra}" data-loading role="status" aria-label="${label}">${Array.from({ length: rows }, () => '<div class="sk-r"><span class="sk-b w1"></span><span class="sk-b"></span><span class="sk-b w3"></span></div>').join('')}</div>`;
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

const META = {
  en: {
    signup: ['Sign up', 'Create your account to start a mix.'],
    signin: ['Sign in', 'Sign in to Sonobolt.'],
    create: ['Start a mix', `Bring your songs. One mix, up to ${MAX_HOURS} hours long, in a single file. AED ${AED_PER_HOUR} per hour of mix.`],
    mixes: ['My mixes', 'Your mixes, and when each link closes.'],
    account: ['Your account', 'Your details, the Terms you accepted, and deleting your account.'],
    js: 'This screen needs JavaScript to read your songs.',
  },
  ar: {
    signup: ['إنشاء حساب', 'أنشئ حسابك لتبدأ مكس.'],
    signin: ['تسجيل الدخول', 'سجّل الدخول إلى Sonobolt.'],
    create: ['ابدأ مكس', `أحضِر أغانيك. مكس واحد حتى ${MAX_HOURS} ساعات في ملف واحد. ${AED_PER_HOUR} درهماً لكل ساعة من المكس.`],
    mixes: ['مكساتي', 'مكساتك، ومتى يُغلق رابط كل منها.'],
    account: ['حسابك', 'بياناتك، والشروط التي قبلتها، وحذف حسابك.'],
    js: 'تحتاج هذه الشاشة إلى JavaScript لقراءة أغانيك.',
  },
};

const authBody = (L, mode) => {
  const A = auth[L], Cm = common[L], p = (x) => (L === 'ar' ? '/ar' : '') + x, up = mode === 'signup';
  const [h0, h1] = up ? A.upTitle : A.inTitle;
  // Each field says what is wrong with it under itself (auth.js fills data-ferr, sets aria-invalid and moves the focus there).
  const field = (id, name, label, attrs = '', note = '') => `<div class="field"><label for="f-${id}">${label}</label><input class="input" id="f-${id}" name="${name}" aria-describedby="${note ? `n-${id} ` : ''}e-${id}" ${attrs}>${note ? `<p class="hint" id="n-${id}">${note}</p>` : ''}<p class="err" id="e-${id}" data-ferr="${name}"></p></div>`;
  const fields = up
    ? `<p class="note">${A.ip}</p>
${field('name', 'name', A.name, 'autocomplete="name" maxlength="120" dir="auto" required')}
${field('phone', 'phone', A.phone, 'type="tel" autocomplete="tel" inputmode="tel" maxlength="40" dir="ltr" placeholder="+971 50 123 4567" required', A.phoneNote)}
${field('email', 'email', A.email, 'type="email" autocomplete="email" maxlength="254" dir="ltr" required', A.emailNote)}
${field('dob', 'dob', A.dob, 'type="date" min="1900-01-01" autocomplete="bday" dir="ltr" required', A.dobNote)}
<p class="note" id="open-first">${A.openFirst}</p>
<div class="docs"><a class="btn btn-line btn-sm" data-doc="terms" target="_blank" rel="noopener" href="/api/auth/open/terms?lang=${L}">${A.openTerms}</a><a class="btn btn-line btn-sm" data-doc="privacy" target="_blank" rel="noopener" href="/api/auth/open/privacy?lang=${L}">${A.openPrivacy}</a></div>
<div class="tick-wrap"><label class="tick"><input type="checkbox" name="accept" disabled aria-describedby="open-first e-accept"><span class="stmt" data-stmt></span></label><p class="err" id="e-accept" data-ferr="accept"></p></div>`
    : field('email', 'email', A.email, 'type="email" autocomplete="email" maxlength="254" dir="ltr" required', A.emailNote);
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
<div class="field"><label for="f-code">${A.code}</label><input class="input code" id="f-code" name="code" inputmode="numeric" pattern="[0-9]*" autocomplete="one-time-code" maxlength="6" dir="ltr" required aria-describedby="e-code"><p class="err" id="e-code" data-code-err role="alert"></p></div>
<button class="btn" type="submit">${A.confirm}</button>
<div class="row2"><button class="link" type="button" data-resend>${A.resend}</button><button class="link" type="button" data-other>${A.other}</button></div>
</form></section>
<p class="alt" data-hide-on-code><a class="link" href="${p(up ? '/sign-in/' : '/sign-up/')}">${up ? A.toIn : A.toUp}</a></p>
</div></div>`;
};

const createBody = (L) => `<div class="page app-page">
<section class="ap" data-app data-page="create" aria-live="off">${skeleton(common[L].loading, 2, 'sk-c')}<noscript><style>.sk{display:none}</style><h1 class="h2">${create[L].title}</h1><p class="lede" style="margin-top:12px">${META[L].js}</p></noscript></section>
</div>`;

const mixesBody = (L) => {
  const M = mixes[L], Cm = common[L], p = (x) => (L === 'ar' ? '/ar' : '') + x;
  return `<div class="page" data-mixes>
<div class="mx-top"><h1 class="h1"><span>${M.title}</span></h1></div>
${skeleton(Cm.loading)}
<div class="mx-acct" data-account hidden><span data-who></span><a class="link" href="/account">${Cm.account}</a><button class="link" type="button" data-signout>${Cm.signOut}</button></div>
<div class="mx-gate" data-gate hidden><p class="lede">${M.gate}</p><div class="go2"><a class="btn" href="${p('/sign-in/')}${NEXT}/my-mixes/">${Cm.signIn}</a><a class="btn btn-line" href="${p('/sign-up/')}${NEXT}/my-mixes/">${Cm.signUp}</a></div></div>
<ul class="mx" data-list hidden></ul>
<div class="mx-empty" data-empty hidden><p class="lede">${M.empty}</p><a class="btn" href="${p('/create/')}">${Cm.startMix}</a></div>
<div class="mx-err" data-error hidden><p data-error-t></p><button class="btn btn-line" type="button" data-retry>${Cm.retry}</button></div>
</div>`;
};

// What a browser gets (with status 410) from an expired mix's link. Not a route of its own: routes/mixes.py reads it and
// fills {{HOURS}} and {{JOB}}. Both languages, no script.
const expiredPage = (world) => ({
  path: 'expired', lang: 'en', app: true, title: 'This mix is no longer available', description: 'This mix is no longer available.',
  css: `${worldCss}${authCss}\n.go2{display:flex;gap:14px;align-items:center;flex-wrap:wrap}\n.go2 .link{min-height:44px;display:inline-flex;align-items:center}\n.auth hr{width:100%;border:0;border-top:1px solid var(--line);margin:0}`,
  head: '<meta name="robots" content="noindex">', script: worldTag(world),
  body: `${CANVAS}<div class="page"><div class="auth">
<h1 class="h2">This mix is no longer available</h1>
<p class="lede">The {{HOURS}} hours have passed and the mix has been deleted. We keep no backup, so it cannot be restored. A new mix is a new order. Your invoice is kept.</p>
<div class="go2"><a class="btn" href="/create/">Make a new mix</a><a class="link" href="/api/jobs/{{JOB}}/invoice.html">View the invoice</a></div>
<hr>
<div lang="ar" dir="rtl" style="display:grid;gap:20px;justify-items:start">
<h2 class="h2">لم يعد هذا المكس متاحاً</h2>
<p class="lede">مرّت {{HOURS}} ساعة وحُذف المكس. لا نحتفظ بنسخة احتياطية، ولذلك لا يمكن استعادته. والمكس الجديد طلب جديد. وتُحفظ فاتورتك.</p>
<div class="go2"><a class="btn" href="/ar/create/">ابدأ مكس</a><a class="link" href="/api/jobs/{{JOB}}/invoice.html">عرض الفاتورة</a></div>
</div>
</div></div>`,
});

// The template for a legal document (compliance.page fills {{DOC_TITLE}}, {{DOC_ATTRS}}, {{DOC_DRAFT}}, {{DOC_BODY}}).
const docPage = (world) => ({
  path: 'doc', lang: 'en', app: true, title: '{{DOC_TITLE}}', description: 'Sonobolt',
  css: worldCss + docCss, head: '<meta name="robots" content="noindex">', script: worldTag(world),
  body: `${CANVAS}<div class="page"><div class="wrap-md">
{{DOC_DRAFT}}<article class="prose legal" {{DOC_ATTRS}}>
{{DOC_BODY}}
</article></div></div>`,
});

const accountBody = (L) => {
  const A = account[L], Cm = common[L], p = (x) => (L === 'ar' ? '/ar' : '') + x;
  return `<div class="page" data-account-page>
<h1 class="h1"><span>${A.title}</span></h1>
${skeleton(Cm.loading, 2)}
<section class="ac" data-gate hidden><p class="lede">${A.gate}</p><div class="go2"><a class="btn" href="${p('/sign-in/')}${NEXT}/account">${Cm.signIn}</a><a class="btn btn-line" href="${p('/sign-up/')}${NEXT}/account">${Cm.signUp}</a></div></section>
<section class="ac" data-in hidden>
<dl class="sum" data-details></dl>
<div class="ac-re" data-reaccept hidden>
<p class="small">${A.termsChanged}</p>
<div class="docs"><a class="btn btn-line btn-sm" data-doc="terms" target="_blank" rel="noopener" href="/api/auth/open/terms?lang=${L}">${A.openTerms}</a><a class="btn btn-line btn-sm" data-doc="privacy" target="_blank" rel="noopener" href="/api/auth/open/privacy?lang=${L}">${A.openPrivacy}</a></div>
<label class="tick"><input type="checkbox" data-accept-box disabled><span class="stmt" data-stmt></span></label>
<div class="go2"><button class="btn" type="button" data-accept-go>${A.acceptNew}</button></div>
<p class="err" data-accept-err role="alert"></p>
</div>
<div class="go2"><a class="btn" href="${p('/create/')}">${Cm.startMix}</a><a class="btn btn-line" href="${p('/my-mixes/')}">${Cm.myMixes}</a><button class="link" type="button" data-signout>${Cm.signOut}</button></div>
</section>
<section class="ac" data-delete hidden>
<h2 class="h3">${A.deleteTitle}</h2>
<p class="small">${A.deleteWhat}</p>
<p class="small">${A.keptTitle}</p>
<ul class="kept">${A.kept.map((k) => `<li class="small">${k}</li>`).join('')}</ul>
<p class="small" data-out hidden>${A.deleteOut}</p>
<div data-delete-in>
<button class="btn btn-line" type="button" data-delete-start>${A.deleteStart}</button>
<form class="form" data-delete-form novalidate hidden>
<p class="small" data-warn role="status"></p>
<div class="field"><label for="f-dcode">${A.code}</label><input class="input code" id="f-dcode" name="code" inputmode="numeric" pattern="[0-9]*" autocomplete="one-time-code" maxlength="6" dir="ltr" required></div>
<div class="go2"><button class="btn" type="submit">${A.deleteConfirm}</button><button class="link" type="button" data-delete-cancel>${A.cancel}</button></div>
</form>
<p class="err" data-delete-err role="alert"></p>
</div>
</section>
<section class="ac" data-deleted hidden><h2 class="h3">${A.deletedTitle}</h2><p class="small">${A.deletedText}</p><div class="go2"><a class="btn" href="${p('/create/')}">${Cm.startMix}</a></div></section>
</div>`;
};

// scripts: { signup, signin, create, mixes, account } as built JS. Every script is inline: the app's CSP allows only the page's own
// inline scripts, by hash (security.page_csp), so nothing is loaded from a file.
export default function appPages(scripts) {
  const out = [expiredPage(scripts.world), docPage(scripts.world)];
  for (const L of ['en', 'ar']) {
    const pre = L === 'ar' ? 'ar/' : '', other = L === 'ar' ? '' : '/ar';
    const page = (name, key, body, css, extra = {}) => ({
      path: pre + name, lang: L, app: true, alt: `${other}/${name}/`,
      title: META[L][key][0], description: esc(META[L][key][1]),
      css: `${worldCss}${css}\n${polish}`, body: CANVAS + body, script: `<script>${scripts[key]}</script>${worldTag(scripts.world)}`,
      head: '<meta name="site-url" content="{{SITE_URL}}"><meta name="robots" content="noindex">', ...extra,
    });
    out.push(page('sign-up', 'signup', authBody(L, 'signup'), authCss));
    out.push(page('sign-in', 'signin', authBody(L, 'signin'), authCss, { current: 'signin' }));
    // The full footer on the order page too: the Terms, Privacy and Copyright links belong on the screen where an order is placed.
    out.push(page('create', 'create', createBody(L), createCss));
    out.push(page('account', 'account', accountBody(L), accountCss));
    out.push(page('my-mixes', 'mixes', mixesBody(L), mixesCss));
  }
  return out;
}
