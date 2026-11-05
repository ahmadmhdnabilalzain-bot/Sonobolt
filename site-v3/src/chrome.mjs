// Page shell shared by every page: head, header, dropdown, phone sheet, footer.
import fs from 'node:fs';

const svgPath = (f) => fs.readFileSync(f, 'utf8').match(/<path[^>]*\sd="([^"]+)"/)[1];
const WORDMARK = svgPath('../docs/brand/kit/logo/svg/sonobolt-wordmark-currentcolor.svg');
export const WORDMARK_VIEW = fs.readFileSync('../docs/brand/kit/logo/svg/sonobolt-wordmark-currentcolor.svg', 'utf8').match(/viewBox="([^"]+)"/)[1];
export const WORDMARK_PATH = WORDMARK;
const VIEW = WORDMARK_VIEW;
export const SLIT = 'M60 0A48 48 0 0 0 12 48L36 44L60 46ZM36 96A48 48 0 0 0 84 48L60 52L36 50Z';
const CARET = '<svg viewBox="0 0 10 10" aria-hidden="true"><path d="M1.5 3.5 5 7l3.5-3.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';

export const NAV = {
  product: [
    ['Start a mix', 'Sample data only, for now.', '/create/'],
    ['Pricing', 'AED 100 per hour of mix.', '/pricing/'],
    ['Concept prototypes', 'Desk, Lock, Driver and Range.', '/#concepts'],
  ],
  support: [
    ['Questions', 'The mix, the price, your songs.', '/questions/'],
    ['Contact', 'support@sonobolt.com', '/contact/'],
    ['Refunds', 'When you owe nothing.', '/terms/#refunds'],
    ['Terms', 'The contract, in full.', '/terms/'],
    ['Privacy', 'What we keep, and for how long.', '/privacy/'],
    ['Copyright', 'Your rights, and notices to us.', '/copyright/'],
  ],
};

const panel = (key, items) => `<div class="dd-set" data-set="${key}">${items.map(([t, s, h], i) => `<a class="dd-i" style="--i:${i}" href="${h}"><b>${t}</b><span>${s}</span></a>`).join('')}</div>`;

function header(current) {
  const cur = (k) => (current === k ? ' aria-current="page"' : '');
  const acc = (id, label, items, i) => `<li><button class="sheet-row" style="--i:${i}" data-acc aria-expanded="false" aria-controls="acc-${id}">${label}${CARET}</button><div class="acc" id="acc-${id}"><div>${items.map(([t, s, h]) => `<a href="${h}">${t}<small>${s}</small></a>`).join('')}</div></div></li>`;
  return `<a class="skip" href="#main">Skip to content</a>
<header class="hd"><div class="hd-in">
<a class="wm" href="/" aria-label="Sonobolt, home"><svg viewBox="${VIEW}" aria-hidden="true"><path d="${WORDMARK}"/></svg></a>
<nav class="tabs" aria-label="Main">
<a class="tab" href="/#concepts" data-panel="product">Product${CARET}</a>
<a class="tab" href="/pricing/"${cur('pricing')}>Pricing</a>
<a class="tab" href="/questions/" data-panel="support">Support${CARET}</a>
<a class="tab" href="/about/"${cur('about')}>About</a>
</nav>
<a class="signin" href="/sign-in/"${cur('signin')}>Sign in</a>
<a class="btn btn-sm hd-cta" href="/create/">Start a mix</a>
<button class="burger" aria-label="Open menu" aria-expanded="false" aria-controls="sheet"><i></i><i></i></button>
</div>
<div class="dd" aria-label="Menus"><div class="dd-bg"></div>${panel('product', NAV.product)}${panel('support', NAV.support)}</div>
</header>
<div class="dim" aria-hidden="true"></div>
<div class="sheet" id="sheet" data-menu>
<ul class="sheet-list">
${acc('product', 'Product', NAV.product, 0)}
<li><a class="sheet-row" style="--i:1" href="/pricing/">Pricing</a></li>
${acc('support', 'Support', NAV.support, 2)}
<li><a class="sheet-row" style="--i:3" href="/about/">About</a></li>
</ul>
<div class="sheet-foot">
<div class="sheet-links"><a href="/sign-in/">Sign in</a><a href="/my-mixes/">My mixes</a></div>
<a class="btn" href="/create/">Start a mix</a>
<p class="small">AED 100 per hour of mix.</p>
</div>
</div>`;
}

function footer() {
  const col = (h, items) => `<div><h2>${h}</h2><ul>${items.map(([t, u]) => `<li><a href="${u}">${t}</a></li>`).join('')}</ul></div>`;
  return `<footer class="ft"><div class="ft-in">
<div class="ft-mark"><svg viewBox="0 0 96 96" aria-hidden="true"><path d="${SLIT}"/></svg><span>Sonobolt. Sound, finished.</span></div>
<div class="ft-cols">
${col('Product', [['Start a mix', '/create/'], ['Pricing', '/pricing/'], ['My mixes', '/my-mixes/']])}
${col('Support', [['Questions', '/questions/'], ['Contact', '/contact/'], ['About', '/about/']])}
${col('Legal', [['Terms', '/terms/'], ['Privacy', '/privacy/'], ['Copyright', '/copyright/'], ['Refunds', '/terms/#refunds']])}
</div>
<div class="ft-legal"><p>quotesdone technologies, Dubai, UAE. <a href="mailto:support@sonobolt.com">support@sonobolt.com</a> · <a href="tel:+971567918605">+971 56 791 8605</a></p><p>© 2026 quotesdone technologies</p></div>
</div></footer>`;
}

// page: { path, title, description, current, body, css, script, head, noFooter }
export function render(page, assets) {
  const fav = '/assets/favicon.svg';
  return `<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>${page.title}</title>
<meta name="description" content="${page.description}">
<meta name="theme-color" content="#0B0B0C">
<meta property="og:title" content="${page.title}">
<meta property="og:description" content="${page.description}">
<meta property="og:type" content="website">
<link rel="icon" href="${fav}" type="image/svg+xml">
<link rel="preload" href="/assets/fonts/host-grotesk.woff2" as="font" type="font/woff2" crossorigin>
${page.head || ''}
<style>${assets.css}${page.css || ''}</style>
</head>
<body>
${header(page.current)}
<div class="dev"><div class="dev-in"><p class="dev-chip"><i aria-hidden="true"></i>Under development</p></div></div>
<main id="main" tabindex="-1">
${page.body}
</main>
${page.noFooter ? '' : footer()}
<script>${assets.nav}</script>
${page.script || ''}
</body>
</html>
`;
}
