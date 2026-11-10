// What search engines and link previews read: each marketing page's title and description, the canonical address, the
// language alternates, Open Graph, the structured data (JSON-LD) and the sitemap. One place, so titles stay unique and
// short, and each search phrase belongs to exactly one page (docs/SEO-AUDIT.md, "Keyword map").
//
// Addresses (DJAI-247). One build is served on both sonobolt.com and sonobolt.ae (one Pages project, no redirect by
// location), so each page has exactly one canonical address, written into the page itself: the English pages on
// sonobolt.com, the Arabic pages (/ar/...) on sonobolt.ae, the UAE's own domain. The language alternates point both ways
// (en on .com, ar on .ae, x-default on .com), and the same page on the other domain names that canonical, so the two
// domains never compete. SONOBOLT_AR_ORIGIN moves the Arabic pages (https://sonobolt.com puts everything on .com).
import { MAX_HOURS, AED_PER_HOUR } from './limits.js';

const origin = (name, fallback) => {
  const v = (process.env[name] || fallback || '').replace(/\/$/, '');
  if (v && !/^https:\/\/[a-z0-9.-]+$/.test(v)) throw new Error(`${name} must be an https origin such as https://sonobolt.com`);
  return v;
};
export const COM = 'https://sonobolt.com';
export const AR = origin('SONOBOLT_AR_ORIGIN', 'https://sonobolt.ae');

// Titles at most 60 characters, descriptions 110 to 160 and unique (the build refuses anything else). The words keep the
// site's voice; the search phrase each page owns is named beside it.
export const HEAD = {
  '': { // custom DJ mix from your own songs (UAE)
    title: 'Custom DJ mix from your own songs, UAE | Sonobolt',
    description: `Bring the songs. We'll play the set. Sonobolt turns your own songs into one continuous DJ mix, up to ${MAX_HOURS} hours in one file. AED ${AED_PER_HOUR} per hour of mix.`,
  },
  pricing: { // DJ mix price / cost, AED
    title: `DJ mix price in the UAE: AED ${AED_PER_HOUR} per hour | Sonobolt`,
    description: `AED ${AED_PER_HOUR} per hour of mix, worked out by the minute, up to ${MAX_HOURS} hours in one file. You see the most you can pay before you order. No subscription.`,
    crumb: 'Pricing', service: true,
  },
  questions: { // how many songs for a DJ mix, automix vs DJ mix, DJ mix licence UAE
    title: 'DJ mix questions: songs, price and rights | Sonobolt',
    description: 'How many songs an hour of DJ mix needs, how it differs from automix, what it costs, how long we keep your music, and which songs you can use.',
    crumb: 'Questions', type: 'FAQPage',
  },
  about: { // DJ Zaino, Sonobolt founder
    title: 'About Sonobolt, started by DJ Zaino in Dubai',
    description: 'Sonobolt was founded by Ahmad Al Zain, known on stage as DJ Zaino, a Dubai-based open-format DJ and music producer. His story, his stages and why he built it.',
    crumb: 'About', type: 'AboutPage', person: true,
  },
  contact: { // Sonobolt contact
    title: 'Contact Sonobolt: email, phone and address',
    description: 'Write to support@sonobolt.com or call +971 56 791 8605. Sonobolt is run by quotesdone technologies, Botanica, Jumeirah Village Circle, Dubai, UAE.',
    crumb: 'Contact', type: 'ContactPage',
  },
  terms: {
    title: 'Terms of Service | Sonobolt',
    description: 'The Sonobolt Terms of Service in full: your account, the songs you upload, the price by the minute, refunds, the 24-hour link and your consumer rights.',
    crumb: 'Terms of Service',
  },
  privacy: {
    title: 'Privacy Policy | Sonobolt',
    description: 'What Sonobolt keeps, why, and for how long: your account, orders and invoices, your songs (deleted once the mix is ready) and your rights over your data.',
    crumb: 'Privacy Policy',
  },
  copyright: {
    title: 'Copyright Policy and notices | Sonobolt',
    description: 'How to send Sonobolt a copyright notice, what it must contain, what we do when we receive one, and how a customer can send a counter-notice.',
    crumb: 'Copyright Policy',
  },
  'ar/terms': {
    title: 'شروط الخدمة | Sonobolt',
    description: 'شروط خدمة Sonobolt: حسابك، والأغاني التي ترفعها، والسعر بالدقيقة، والاسترداد، ورابط التنزيل المفتوح 24 ساعة، وحقوقك بموجب قانون حماية المستهلك في الإمارات.',
    crumb: 'شروط الخدمة',
  },
  'ar/privacy': {
    title: 'سياسة الخصوصية | Sonobolt',
    description: 'ما تحتفظ به Sonobolt، ولماذا، وإلى متى: حسابك وطلباتك وفواتيرك، وأغانيك التي تُحذف فور اكتمال المكس، وحقوقك في بياناتك.',
    crumb: 'سياسة الخصوصية',
  },
  'ar/copyright': {
    title: 'سياسة حقوق المؤلف | Sonobolt',
    description: 'كيف ترسل إلى Sonobolt إشعاراً بشأن حقوق المؤلف، وما الذي يجب أن يتضمنه، وما الذي نفعله عند استلامه، وكيف يرد العميل بإشعار مضاد.',
    crumb: 'سياسة حقوق المؤلف',
  },
  'contact/thanks': {
    title: 'Thanks for writing | Sonobolt',
    description: 'Thanks for writing to Sonobolt.',
    noindex: true,
  },
  404: {
    title: "This page isn't in the set | Sonobolt",
    description: "This page isn't in the set. Back to the start, the price, or the questions.",
    noindex: true,
  },
};

// Who runs Sonobolt, as in the footer (chrome.mjs ID) and the invoices: Terms 1.1 and 20.1.
const ORG = {
  '@type': 'Organization', '@id': `${COM}/#org`, name: 'Sonobolt', url: `${COM}/`,
  legalName: 'quotesdone technologies', logo: `${COM}/assets/icons/icon-512.png`, image: `${COM}/assets/og.png`,
  email: 'info@sonobolt.com', telephone: '+971567918605', slogan: 'Sound, finished.',
  address: { '@type': 'PostalAddress', streetAddress: 'Botanica, Jumeirah Village Circle (JVC)', addressLocality: 'Dubai', addressCountry: 'AE' },
  identifier: { '@type': 'PropertyValue', propertyID: 'Dubai DET E Trader (Professional) licence', value: '1633275' },
  areaServed: { '@type': 'Country', name: 'United Arab Emirates' },
  contactPoint: [{ '@type': 'ContactPoint', contactType: 'customer support', email: 'support@sonobolt.com', telephone: '+971567918605', areaServed: 'AE', availableLanguage: ['English', 'Arabic'] }],
  founder: { '@id': `${COM}/about/#founder` },
};
const PERSON = {
  '@type': 'Person', '@id': `${COM}/about/#founder`, name: 'Ahmad Al Zain', alternateName: 'DJ Zaino',
  jobTitle: 'Founder', description: 'Dubai-based open-format DJ and music producer.', worksFor: { '@id': `${COM}/#org` },
};
const SITE = { '@type': 'WebSite', '@id': `${COM}/#site`, name: 'Sonobolt', url: `${COM}/`, inLanguage: ['en', 'ar'], publisher: { '@id': `${COM}/#org` } };
const SERVICE = {
  '@type': 'Service', '@id': `${COM}/#service`, name: 'Sonobolt DJ mix', serviceType: 'Custom DJ mix from your own songs',
  description: `One continuous DJ mix made from the songs you upload, up to ${MAX_HOURS} hours, in one file, with a tracklist.`,
  provider: { '@id': `${COM}/#org` }, areaServed: { '@type': 'Country', name: 'United Arab Emirates' },
  offers: {
    '@type': 'Offer', url: `${COM}/pricing/`, priceCurrency: 'AED', price: AED_PER_HOUR, availability: 'https://schema.org/InStock',
    eligibleRegion: { '@type': 'Country', name: 'United Arab Emirates' },
    priceSpecification: { '@type': 'UnitPriceSpecification', price: AED_PER_HOUR, priceCurrency: 'AED', unitCode: 'HUR', unitText: 'hour of mix', referenceQuantity: { '@type': 'QuantitativeValue', value: 1, unitCode: 'HUR' } },
  },
};

const plain = (html) => html.replace(/<[^>]+>/g, '').replace(/&amp;/g, '&').replace(/\s+/g, ' ').trim();
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
const at = (o, p) => `${o}/${p ? p + '/' : ''}`;
const lang = (p) => (p.lang === 'ar' ? 'ar' : 'en');
const host = (l) => (l === 'ar' ? AR : COM);          // the canonical domain of a language
const canon = (p) => at(host(lang(p)), p.path);
// The page's own path and its other-language path, both without slashes ('' for the home page).
const paths = (p) => ({ self: p.path || '', alt: p.alt ? p.alt.replace(/^\/|\/$/g, '') : null });

// The language alternates of a page: only real translations (the legal pages today; the marketing pages are English only).
function alternates(p) {
  const { self, alt } = paths(p), l = lang(p);
  const by = { [l]: self };
  if (alt != null) by[l === 'en' ? 'ar' : 'en'] = alt;
  const out = [];
  for (const [k, v] of Object.entries(by)) out.push([k, at(host(k), v)]);
  if (out.length > 1) out.push(['x-default', at(COM, by.en ?? self)]);
  return out.length > 1 ? out : [];
}

// A page's search metadata: its HEAD entry, or (a page added elsewhere and not yet listed) its own title and description.
export const meta = (p) => HEAD[p.path || ''] || { title: p.title, description: p.description };

function graph(p, m) {
  // The full Organization and WebSite on the pages about the company (home, about, contact); the others name it by its @id,
  // which keeps every inner page's HTML small.
  const full = !p.path || ['about', 'contact'].includes(p.path);
  const url = canon(p), nodes = full ? [ORG, SITE] : [{ '@type': 'Organization', '@id': ORG['@id'], name: ORG.name, url: ORG.url, legalName: ORG.legalName }];
  const page = { '@type': m.type || 'WebPage', '@id': `${url}#page`, url, name: m.title, description: m.description, inLanguage: lang(p), isPartOf: { '@id': `${COM}/#site` }, publisher: { '@id': `${COM}/#org` } };
  if (p.path) {
    const home = lang(p) === 'ar' ? 'الرئيسية' : 'Home';
    nodes.push({ '@type': 'BreadcrumbList', '@id': `${url}#crumbs`, itemListElement: [
      { '@type': 'ListItem', position: 1, name: home, item: `${COM}/` },
      { '@type': 'ListItem', position: 2, name: m.crumb || m.title, item: url },
    ] });
    page.breadcrumb = { '@id': `${url}#crumbs` };
  }
  if (!p.path || m.service) { nodes.push(SERVICE); page.about = { '@id': `${COM}/#service` }; }
  if (!p.path || m.person) nodes.push(PERSON);
  if (m.type === 'FAQPage' && p.faq) page.mainEntity = p.faq.map(([q, a]) => ({ '@type': 'Question', name: plain(q), acceptedAnswer: { '@type': 'Answer', text: plain(a) } }));
  nodes.push(page);
  return JSON.stringify({ '@context': 'https://schema.org', '@graph': nodes }).replace(/</g, '\\u003c');
}

// Pre-rendering (Speculation Rules, Chromium; other browsers ignore it): an inner page is rendered in the background once
// the pointer rests on its link (moderate: about 200 ms of hover, or pointer-down on touch), so the click shows it at once.
// The home page is only fetched: rendering it would start its WebGL scenes unseen.
const SPECULATE = JSON.stringify({
  prerender: [{ where: { and: [{ href_matches: '/*' }, { not: { href_matches: '/' } }, { not: { selector_matches: '[download],[target=_blank]' } }] }, eagerness: 'moderate' }],
  prefetch: [{ where: { href_matches: '/' }, eagerness: 'moderate' }],
});

// The <head> lines for one marketing page (render() in chrome.mjs adds them after the description).
export function headTags(p) {
  const m = meta(p), url = canon(p), l = lang(p);
  const tags = [
    m.noindex ? '<meta name="robots" content="noindex">' : `<link rel="canonical" href="${url}">`,
    ...(m.noindex ? [] : alternates(p).map(([h, u]) => `<link rel="alternate" hreflang="${h}" href="${u}">`)),
    `<meta property="og:url" content="${url}">`,
    '<meta property="og:site_name" content="Sonobolt">',
    `<meta property="og:locale" content="${l === 'ar' ? 'ar_AE' : 'en_GB'}">`,
    `<meta property="og:image" content="${COM}/assets/og.png">`,
    '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">',
    '<meta property="og:image:alt" content="Sonobolt">',
    '<meta name="twitter:card" content="summary_large_image">',
  ];
  return tags.join('\n');
}

// What goes at the end of <body>: the structured data and the pre-rendering rules. Search engines read JSON-LD anywhere in
// the page; at the end it does not delay the first paint.
export function bodyTags(p) {
  const m = meta(p);
  return [m.noindex ? '' : `<script type="application/ld+json">${graph(p, m)}</script>`, `<script type="speculationrules">${SPECULATE}</script>`].filter(Boolean).join('\n');
}

// Checks the build runs over every marketing page: titles at most 60 characters, descriptions 110 to 160, none repeated.
export function check(pages) {
  const seen = { title: new Map(), description: new Map() }, bad = [];
  for (const p of pages) {
    const m = meta(p), where = `/${p.path ? p.path + '/' : ''}`;
    if ([...m.title].length > 60) bad.push(`${where}: title is ${[...m.title].length} characters (at most 60)`);
    const n = [...m.description].length;
    if (!m.noindex && (n < 110 || n > 160)) bad.push(`${where}: description is ${n} characters (110 to 160)`);
    for (const k of ['title', 'description']) {
      if (seen[k].has(m[k])) bad.push(`${where}: same ${k} as ${seen[k].get(m[k])}`);
      seen[k].set(m[k], where);
    }
  }
  if (bad.length) throw new Error('search metadata:\n  ' + bad.join('\n  '));
}

// sitemap.xml: every indexable marketing page, with its language alternates. lastmod: when its source last changed.
export function sitemap(pages, lastmod = () => '') {
  const rows = pages.filter((p) => !meta(p).noindex).map((p) => {
    const alts = alternates(p).map(([h, u]) => `<xhtml:link rel="alternate" hreflang="${h}" href="${esc(u)}"/>`).join('');
    const lm = lastmod(p);
    return `<url><loc>${esc(canon(p))}</loc>${lm ? `<lastmod>${lm}</lastmod>` : ''}${alts}</url>`;
  });
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n${rows.join('\n')}\n</urlset>\n`;
}

// One sitemap for both domains, served on both: it lists each page at its canonical address (Search Console accepts the
// .ae entries once both domain properties are verified by the same account, docs/SEO-OWNER.md).
export const robots = (base) => `${base.trimEnd()}\n\nSitemap: ${COM}/sitemap.xml\n`;
