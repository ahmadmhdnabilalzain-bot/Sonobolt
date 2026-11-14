import { AED_PER_HOUR, MAX_HOURS } from './limits.js';
import { headTags, bodyTags, meta } from './seo.mjs';
// Page shell shared by every page: head, header, dropdown, phone sheet, footer.
import fs from 'node:fs';

const svgPath = (f) => fs.readFileSync(f, 'utf8').match(/<path[^>]*\sd="([^"]+)"/)[1];
const WORDMARK = svgPath('../docs/brand/kit/logo/svg/sonobolt-wordmark-currentcolor.svg');
export const WORDMARK_VIEW = fs.readFileSync('../docs/brand/kit/logo/svg/sonobolt-wordmark-currentcolor.svg', 'utf8').match(/viewBox="([^"]+)"/)[1];
export const WORDMARK_PATH = WORDMARK;
const VIEW = WORDMARK_VIEW;
export const SLIT = 'M60 0A48 48 0 0 0 12 48L36 44L60 46ZM36 96A48 48 0 0 0 84 48L60 52L36 50Z';
const CARET = '<svg viewBox="0 0 10 10" aria-hidden="true"><path d="M1.5 3.5 5 7l3.5-3.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';

// The product line (DJAI-277): what Sonobolt makes, one line each. Only the mix is available; the others are named and
// marked, never linked to a page that does not exist. Product names stay in Latin script on the Arabic pages.
export const PRODUCTS = {
  en: [
    ['Sonobolt Mix', 'Your songs, one continuous DJ set.', '/create/'],
    ['Sonobolt Studio', 'From an idea to a finished track.', null],
    ['Sonobolt Visuals', 'Lyric videos that move with the music.', null],
  ],
  ar: [
    ['Sonobolt Mix', 'أغانيك في مكس دي جي واحد متواصل.', '/create/'],
    ['Sonobolt Studio', 'من الفكرة إلى مقطوعة مكتملة.', null],
    ['Sonobolt Visuals', 'فيديوهات كلمات تتحرّك مع الموسيقى.', null],
  ],
};

export const NAV = {
  en: {
  products: PRODUCTS.en,
  support: [
    ['Questions', 'The mix, the price, your songs.', '/questions/'],
    ['Contact', 'support@sonobolt.com', '/contact/'],
    ['Refunds', 'When you owe nothing.', '/terms/#refunds'],
    ['Terms', 'The contract, in full.', '/terms/'],
    ['Privacy', 'What we keep, and for how long.', '/privacy/'],
    ['Copyright', 'Your rights, and notices to us.', '/copyright/'],
  ],
  },
  ar: {
    products: PRODUCTS.ar,
    support: [
      ['الأسئلة', 'المكس، والسعر، وأغانيك.', '/questions/'],
      ['تواصل معنا', '<bdi>support@sonobolt.com</bdi>', '/contact/'],
      ['الاسترداد', 'متى لا تدفع شيئاً.', '/ar/terms/#refunds'],
      ['الشروط', 'العقد كاملاً.', '/ar/terms/'],
      ['الخصوصية', 'ما نحتفظ به، وإلى متى.', '/ar/privacy/'],
      ['حقوق المؤلف', 'حقوقك، والإشعارات إلينا.', '/ar/copyright/'],
    ],
  },
};

// Words of the shell. Arabic pages get Arabic chrome and right-to-left layout.
const W = {
  en: { skip: 'Skip to content', home: 'Sonobolt, home', main: 'Main', product: 'Products', soon: 'Coming soon', company: 'Company', policies: 'Policies', pricing: 'Pricing', support: 'Support', about: 'About', signin: 'Sign in', start: 'Start a mix', menu: 'Open menu', close: 'Close menu', menus: 'Menus', mixes: 'My mixes', price: `AED ${AED_PER_HOUR} per hour of mix.`, dev: 'Under development', terms: 'Terms', privacy: 'Privacy', copyright: 'Copyright', refunds: 'Refunds', questions: 'Questions', contact: 'Contact', cookies: 'Cookie settings' },
  ar: { skip: 'تخطَّ إلى المحتوى', home: 'Sonobolt، الصفحة الرئيسية', main: 'التنقل الرئيسي', product: 'المنتجات', soon: 'قريباً', company: 'الشركة', policies: 'السياسات', pricing: 'الأسعار', support: 'الدعم', about: 'من نحن', signin: 'تسجيل الدخول', start: 'ابدأ مكس', menu: 'فتح القائمة', close: 'إغلاق القائمة', menus: 'القوائم', mixes: 'مكساتي', price: `${AED_PER_HOUR} درهماً لكل ساعة من المكس.`, dev: 'قيد التطوير', terms: 'الشروط', privacy: 'الخصوصية', copyright: 'حقوق المؤلف', refunds: 'الاسترداد', questions: 'الأسئلة', contact: 'تواصل معنا', cookies: 'إعدادات ملفات تعريف الارتباط' },
};
const AR_LEGAL = { '/terms/': '/ar/terms/', '/privacy/': '/ar/privacy/', '/copyright/': '/ar/copyright/', '/terms/#refunds': '/ar/terms/#refunds' };
const lx = (lang, u) => (lang === 'ar' && AR_LEGAL[u]) || u;

// Who runs Sonobolt, in English and Arabic on every page (Decree-Law 14/2023 Art 6(7)-(9); Law 15/2020 Art 25(1)).
// The words follow Terms 1.1 and 20.1; the address is the owner's decision of 8 November 2026 (CODE-CHANGES B10).
const ID = {
  en: `<div lang="en" dir="ltr"><p>Sonobolt is run by quotesdone technologies, a sole establishment, E Trader (Professional) licence no. 1633275 (Dubai DET). Botanica, Jumeirah Village Circle (JVC), Dubai, United Arab Emirates.</p><p><a href="mailto:info@sonobolt.com">info@sonobolt.com</a> · <a href="tel:+971567918605">+971 56 791 8605</a> · Complaints: <a href="mailto:support@sonobolt.com">support@sonobolt.com</a>. We aim to reply within 14 days.</p></div>`,
  ar: `<div lang="ar" dir="rtl"><p>تدير Sonobolt مؤسسةُ كوتس دن للتكنولوجيا (quotesdone technologies)، وهي مؤسسة فردية، رخصة تاجر (مهنية) رقم 1633275 (دائرة الاقتصاد والسياحة في دبي). بوتانيكا، قرية جميرا الدائرية (JVC)، دبي، الإمارات العربية المتحدة.</p><p><a href="mailto:info@sonobolt.com"><bdi>info@sonobolt.com</bdi></a> · <a href="tel:+971567918605" dir="ltr">+971 56 791 8605</a> · الشكاوى: <a href="mailto:support@sonobolt.com"><bdi>support@sonobolt.com</bdi></a>، ونسعى إلى الرد خلال 14 يوماً.</p></div>`,
};

// The analytics question (CODE-CHANGES B11). Built only when the build has a PostHog key; without one, nothing of PostHog reaches the page.
export const CZ = {
  en: { label: 'Analytics', ask: 'Can we measure how the site is used? Only if you accept, PostHog, a service outside the UAE, counts the pages you visit and the kind of device you use. Nothing you type or click is sent.', gpc: 'Your browser asks sites not to track you, so analytics stay off.', policy: 'Privacy Policy', href: '/privacy/#11', accept: 'Accept', reject: 'Reject', close: 'Close', on: 'Analytics are on.', off: 'Analytics are off.' },
  ar: { label: 'التحليلات', ask: 'هل تسمح لنا بقياس طريقة استخدام الموقع؟ إذا قبلت فقط، تحصي PostHog، وهي خدمة خارج دولة الإمارات، الصفحات التي تزورها ونوع الجهاز الذي تستخدمه. لا يُرسَل شيء مما تكتبه أو تنقر عليه.', gpc: 'يطلب متصفحك من المواقع عدم تتبّعك، لذلك تبقى التحليلات متوقفة.', policy: 'سياسة الخصوصية', href: '/ar/privacy/#11', accept: 'قبول', reject: 'رفض', close: 'إغلاق', on: 'التحليلات مفعّلة.', off: 'التحليلات متوقفة.' },
};
function consentBox(lang) {
  const t = CZ[lang];
  return `<section class="cz" data-cz hidden tabindex="-1" role="region" aria-label="${t.label}" data-on="${t.on}" data-off="${t.off}">
<p data-cz-ask>${t.ask} <a class="link" href="${t.href}">${t.policy}</a></p>
<p data-cz-gpc hidden>${t.gpc}</p>
<p class="cz-now" data-cz-now hidden></p>
<div class="cz-b" data-cz-btns><button class="btn btn-sm btn-line" type="button" data-cz-choice="reject">${t.reject}</button><button class="btn btn-sm btn-line" type="button" data-cz-choice="accept">${t.accept}</button></div>
<button class="link cz-x" type="button" data-cz-close hidden>${t.close}</button>
</section>`;
}

const panel = (key, items, soon) => `<div class="dd-set" data-set="${key}">${items.map(([t, s, h], i) => (h ? `<a class="dd-i" style="--i:${i}" href="${h}"><b>${t}</b><span>${s}</span></a>` : `<div class="dd-i dd-soon" style="--i:${i}"><b lang="en" dir="ltr">${t}<span class="pill" lang="${soon[1]}">${soon[0]}</span></b><span>${s}</span></div>`)).join('')}</div>`;

function header(current, lang) {
  const w = W[lang], nav = NAV[lang];
  const cur = (k) => (current === k ? ' aria-current="page"' : '');
  const acc = (id, label, items, i) => `<li><button class="sheet-row" style="--i:${i}" data-acc aria-expanded="false" aria-controls="acc-${id}">${label}${CARET}</button><div class="acc" id="acc-${id}"><div>${items.map(([t, s, h]) => (h ? `<a href="${h}">${t}<small>${s}</small></a>` : `<p class="soon">${t}<span class="pill">${w.soon}</span><small>${s}</small></p>`)).join('')}</div></div></li>`;
  return `<a class="skip" href="#main">${w.skip}</a>
<header class="hd"><div class="hd-in">
<a class="wm" href="/" aria-label="${w.home}"><svg viewBox="${VIEW}" aria-hidden="true"><path d="${WORDMARK}"/></svg></a>
<nav class="tabs" aria-label="${w.main}">
<a class="tab" href="/create/" data-panel="product">${w.product}${CARET}</a>
<a class="tab" href="/pricing/"${cur('pricing')}>${w.pricing}</a>
<a class="tab" href="/questions/" data-panel="support">${w.support}${CARET}</a>
<a class="tab" href="/about/"${cur('about')}>${w.about}</a>
</nav>
<a class="signin" href="/sign-in/"${cur('signin')}>${w.signin}</a>
<a class="btn btn-sm hd-cta" href="/create/">${w.start}</a>
<button class="burger" aria-label="${w.menu}" data-open="${w.menu}" data-close="${w.close}" aria-expanded="false" aria-controls="sheet"><i></i><i></i></button>
</div>
<div class="dd" aria-label="${w.menus}"><div class="dd-bg"></div>${panel('product', nav.products, [w.soon, lang])}${panel('support', nav.support, [w.soon, lang])}</div>
</header>
<div class="dim" aria-hidden="true"></div>
<div class="sheet" id="sheet" data-menu>
<ul class="sheet-list">
${acc('product', w.product, nav.products, 0)}
<li><a class="sheet-row" style="--i:1" href="/pricing/">${w.pricing}</a></li>
${acc('support', w.support, nav.support, 2)}
<li><a class="sheet-row" style="--i:3" href="/about/">${w.about}</a></li>
</ul>
<div class="sheet-foot">
<div class="sheet-links"><a href="/sign-in/">${w.signin}</a><a href="/my-mixes/">${w.mixes}</a></div>
<a class="btn" href="/create/">${w.start}</a>
<p class="small">${w.price}</p>
</div>
</div>`;
}

// slim: only who runs Sonobolt, cookie settings and the language, for screens that keep the full footer away (create a mix).
function footer(lang, alt, consent, slim, fix = (s) => s) {
  const w = W[lang], other = lang === 'ar' ? 'en' : 'ar';
  // A page with no copy in the other language links to the Arabic Terms, and says so.
  const sw = alt ? [alt, other === 'ar' ? 'العربية' : 'English'] : ['/ar/terms/', 'الشروط بالعربية'];
  const legal = `<div class="ft-legal">
<div class="ft-id">${ID[lang]}${ID[other]}</div>
<p class="ft-base"><span dir="ltr">© 2026 quotesdone technologies</span>${consent ? `<a href="${lx(lang, '/privacy/')}" data-cz-open>${w.cookies}</a>` : ''}<a href="${sw[0]}" hreflang="${other}" lang="${other}">${sw[1]}</a></p>
</div>`;
  if (slim) return `<footer class="ft ft-slim"><div class="ft-in">${legal}</div></footer>`;
  const col = (h, items) => `<div><h2>${h}</h2><ul>${items.map(([t, u]) => `<li>${u ? `<a href="${u}">${t}</a>` : `<span class="soon">${t}<span class="pill">${w.soon}</span></span>`}</li>`).join('')}</ul></div>`;
  return `<footer class="ft"><div class="ft-in">
<div class="ft-mark"><svg viewBox="0 0 96 96" aria-hidden="true"><path d="${SLIT}"/></svg><span lang="en" dir="ltr">Sonobolt. Sound, finished.</span></div>
${fix(`<div class="ft-cols">
${col(w.product, PRODUCTS[lang].map(([t, , u]) => [`<span lang="en" dir="ltr">${t}</span>`, u]))}
${col(w.company, [[w.about, '/about/'], [w.pricing, '/pricing/'], [w.questions, '/questions/'], [w.contact, '/contact/'], [w.mixes, '/my-mixes/']])}
${col(w.policies, [[w.terms, lx(lang, '/terms/')], [w.privacy, lx(lang, '/privacy/')], [w.copyright, lx(lang, '/copyright/')], [w.refunds, lx(lang, '/terms/#refunds')]])}
</div>`)}
${legal}
</div></footer>`;
}

// The pages the app serves (build.mjs --app) and the marketing pages live on two hosts, so every link between them is
// absolute. A marketing page links to the app host (SONOBOLT_APP_URL, a build setting); an app page links to the
// marketing site with a token the app fills in when it serves the page (routes/public.py), so one build fits every host.
export const APP_PATHS = ['/create/', '/sign-in/', '/sign-up/', '/my-mixes/'];
const isApp = (u) => APP_PATHS.some((p) => u.replace(/^\/ar/, '').startsWith(p));
export function retarget(html, mode, appUrl = '') {
  return html.replace(/(<script[\s\S]*?<\/script>)|href="(\/[^"]*)"/g, (m, script, u) => {
    if (script || u.startsWith('/assets/') || u.startsWith('/api/')) return m;
    if (mode === 'site') return isApp(u) ? `href="${appUrl}${u}"` : m;
    return isApp(u) ? m : `href="{{SITE_URL}}${u}"`;
  });
}

// page: { path, title, description, current, body, css, script, head, noFooter (slim footer only), lang, alt, sticky (the phone's
// bottom "Start a mix" bar) }
// lang 'ar' renders right to left with Arabic chrome; alt is the same page in the other language.
export function render(page, assets) {
  const lang = page.lang || 'en', other = lang === 'ar' ? 'en' : 'ar';
  const consent = Boolean(assets.consent);
  // A page the app serves, in Arabic: the app's own links stay in Arabic (/ar/create/ ...).
  const fix = (s) => (page.app && lang === 'ar' ? s.replace(/href="\/(create|sign-in|sign-up|my-mixes)\//g, 'href="/ar/$1/') : s);
  // Marketing pages take their title, description, canonical, alternates and structured data from seo.mjs. The app's pages
  // (noindex, on the app host) keep relative alternates, which their script reads to remember the language (app/api.js).
  const m = page.app ? page : meta(page);
  return `<!doctype html>
<html lang="${lang === 'ar' ? 'ar' : 'en-GB'}" dir="${lang === 'ar' ? 'rtl' : 'ltr'}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>${m.title}</title>
<meta name="description" content="${m.description}">
<meta name="theme-color" content="#0B0B0C">
<meta name="color-scheme" content="dark">
<meta property="og:title" content="${m.title}">
<meta property="og:description" content="${m.description}">
<meta property="og:type" content="website">
${page.app ? '' : headTags(page)}
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/assets/icons/favicon-32.png" sizes="32x32" type="image/png">
<link rel="icon" href="/assets/icons/favicon-16.png" sizes="16x16" type="image/png">
<link rel="apple-touch-icon" href="/assets/icons/apple-touch-icon-180.png">
<link rel="manifest" href="/assets/site.webmanifest">
${page.app && page.alt ? `<link rel="alternate" hreflang="${lang}" href="/${page.path ? page.path + '/' : ''}"><link rel="alternate" hreflang="${other}" href="${page.alt}"><link rel="alternate" hreflang="x-default" href="${lang === 'en' ? '/' + page.path + '/' : page.alt}">` : ''}
<link rel="preload" href="/assets/fonts/host-grotesk.woff2" as="font" type="font/woff2" crossorigin>
${page.app || !page.path ? '' : '<script>document.documentElement.classList.add(\'fx\');setTimeout(function(){var r=document.documentElement;if(!r.classList.contains(\'fx-on\'))r.classList.remove(\'fx\')},4000)</script>'}
${page.head || ''}
<style>${assets.css}${page.css || ''}</style>
</head>
<body>
${page.app ? '' : `${page.path ? '<div class="amb" aria-hidden="true"><i></i><i></i></div>' : ''}<div class="grain" aria-hidden="true"></div><i class="np" aria-hidden="true"></i>`}
${fix(header(page.current, lang))}
${page.app && process.env.SONOBOLT_DEV_MARK !== '1' ? '' : `<div class="dev"><div class="dev-in"><p class="dev-chip"><i aria-hidden="true"></i>${W[lang].dev}</p></div></div>`}
<main id="main" tabindex="-1">
${page.body}
</main>
${page.sticky ? `<div class="mcta" data-mcta hidden><p class="mcta-p">${W[lang].price}</p><a class="btn" href="/create/">${W[lang].start}</a></div>` : ''}
${footer(lang, page.alt, consent, page.noFooter, fix)}
${consent ? consentBox(lang) : ''}
<script>${assets.nav}</script>
${consent ? `<script>${assets.consent}</script>` : ''}
${!page.app && page.path && assets.fx ? `<script type="module" src="${assets.fx}"></script>` : ''}
${page.script || ''}
${page.app ? '' : bodyTags(page) + '\n'}</body>
</html>
`;
}
