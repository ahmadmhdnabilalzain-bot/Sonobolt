// Helpers for the inner pages. Not a page: files starting with _ are not built.
// md(): the small subset of markdown the legal documents use, rendered at build time.
// formCss: shared by sign up, sign in and contact.
import fs from 'node:fs';

const TBC = { en: '(to be confirmed before launch)', ar: '(يُحدَّد قبل الإطلاق)' };
// Facts the owner has already given us. Empty this object and every placeholder becomes TBC.
export const FILL = {
  'APP NAME': 'Sonobolt',
  COMPANY: 'quotesdone technologies',
  EMAIL: '[support@sonobolt.com](mailto:support@sonobolt.com)',
  PHONE: '[+971 56 791 8605](tel:+971567918605)',
};

const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const slug = (s) => s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '') || 'h';

function inline(s) {
  const keep = [];
  s = s.replace(/`([^`]+)`/g, (_, c) => `\u0000${keep.push(`<code>${esc(c)}</code>`) - 1}\u0000`);
  s = esc(s)
    .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, t, u) => `<a href="${u}">${t}</a>`)
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/(^|[\s(])\*([^*\s][^*]*)\*(?=[\s).,;:]|$)/g, '$1<em>$2</em>');
  return s.replace(/\u0000(\d+)\u0000/g, (_, i) => keep[+i]);
}

const cells = (l) => l.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim());

// Returns { html, title, left } where left lists every placeholder that stayed unresolved.
export function md(src, { alias = {}, lang = 'en' } = {}) {
  const left = [];
  // Drafting notes in <!-- --> are for us, never for a reader (CODE-CHANGES B4).
  src = src.replace(/<!--[\s\S]*?-->/g, '');
  if (src.includes('<!--')) throw new Error('unclosed <!-- in a legal document');
  src = src.replace(/\[([A-Z][A-Z ]{2,})\]/g, (m, k) => {
    if (FILL[k]) return FILL[k];
    left.push(m);
    return TBC[lang];
  });
  const lines = src.replace(/\r/g, '').split('\n');
  const out = [];
  const used = new Set();
  let title = '';
  for (let i = 0; i < lines.length; ) {
    const l = lines[i];
    let m;
    if (!l.trim()) { i++; continue; }
    if ((m = l.match(/^(#{1,4})\s+(.*)$/))) {
      const n = m[1].length;
      if (n === 1) { title = m[2]; i++; continue; }
      const num = m[2].match(/^(\d+)\.\s/);
      let id = num ? num[1] : slug(m[2]);
      while (used.has(id)) id += '-x';
      used.add(id);
      const extra = alias[id] ? `<span id="${alias[id]}"></span>` : '';
      out.push(`<h${n} id="${id}">${extra}${inline(m[2])}</h${n}>`);
      i++;
    } else if (/^\|/.test(l)) {
      const rows = [];
      while (i < lines.length && /^\|/.test(lines[i])) rows.push(cells(lines[i++]));
      const [head, , ...body] = rows;
      out.push(`<div class="tw" tabindex="0" role="region" aria-label="${lang === 'ar' ? 'جدول' : 'Table'}"><table><thead><tr>${head.map((c) => `<th scope="col">${inline(c)}</th>`).join('')}</tr></thead><tbody>${body.map((r) => `<tr>${r.map((c) => `<td>${inline(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`);
    } else if (/^[-*]\s/.test(l)) {
      const it = [];
      while (i < lines.length && /^[-*]\s/.test(lines[i])) it.push(lines[i++].replace(/^[-*]\s+/, ''));
      out.push(`<ul>${it.map((t) => `<li>${inline(t)}</li>`).join('')}</ul>`);
    } else if (/^\d+\.\s/.test(l)) {
      const it = [];
      while (i < lines.length && /^\d+\.\s/.test(lines[i])) it.push(lines[i++].replace(/^\d+\.\s+/, ''));
      out.push(`<ol>${it.map((t) => `<li>${inline(t)}</li>`).join('')}</ol>`);
    } else if (/^>/.test(l)) {
      const it = [];
      while (i < lines.length && /^>/.test(lines[i])) it.push(lines[i++].replace(/^>\s?/, ''));
      out.push(`<blockquote><p>${it.map(inline).join('<br>')}</p></blockquote>`);
    } else if (/^---+$/.test(l.trim())) {
      out.push('<hr>');
      i++;
    } else {
      const p = [];
      while (i < lines.length && lines[i].trim() && !/^(#{1,4}\s|\||[-*]\s|\d+\.\s|>|---+$)/.test(lines[i])) p.push(lines[i++]);
      out.push(`<p>${inline(p.join(' '))}</p>`);
    }
  }
  return { html: out.join('\n'), title, left };
}

const UI = {
  en: { draft: '<b>Draft.</b> Pending final legal review before launch.', other: 'ar', name: 'العربية', read: 'اقرأ هذه الصفحة بالعربية' },
  ar: { draft: '<b>مسودة.</b> بانتظار المراجعة القانونية النهائية قبل الإطلاق.', other: 'en', name: 'English', read: 'Read this page in English' },
};

// One legal page from one document. The reader sees the draft note while the documents are unreviewed.
// opts.lang: 'en' or 'ar'; opts.alt: the same document in the other language.
export function legal(file, opts = {}) {
  const lang = opts.lang || 'en', ui = UI[lang];
  const { html, title, left } = md(fs.readFileSync(file, 'utf8'), opts);
  if (left.length) console.warn(`${file}: unresolved placeholders -> ${[...new Set(left)].join(' ')}`);
  const sw = opts.alt ? `<p class="lang-sw"><a class="link" href="${opts.alt}" hreflang="${ui.other}" lang="${ui.other}" aria-label="${ui.read}">${ui.name}</a></p>` : '';
  return `<div class="page"><div class="wrap-md">
${sw}<h1 class="h2 page-h">${inline(title)}</h1>
<p class="preview"><span>${ui.draft}</span></p>
<div class="prose legal">
${html}
</div></div></div>`;
}

// Each legal document in English and Arabic: [{ path: name, ... }, { path: 'ar/' + name, ... }].
export function legalPages(name, file, opts = {}) {          // titles and descriptions: src/seo.mjs
  const en = '/' + name + '/', ar = '/ar/' + name + '/';
  return [
    { path: name, legal: true, css: legalCss, alt: ar, body: legal(`src/legal/${file}.md`, { ...opts, lang: 'en', alt: ar }) },
    { path: 'ar/' + name, lang: 'ar', legal: true, css: legalCss, alt: en, body: legal(`src/legal/${file}.ar.md`, { ...opts, lang: 'ar', alt: en }) },
  ];
}

export const legalCss = `.legal{margin-top:40px;max-width:68ch}
.lang-sw{font-size:15px;margin:-12px 0 8px}
.lang-sw a{display:inline-flex;align-items:center;min-height:44px}
.legal h2{scroll-margin-top:calc(var(--head) + 16px)}
.legal .tw{overflow-x:auto;margin:0 0 20px;border-radius:4px}
.legal table{display:table;min-width:560px;margin:0}
.legal blockquote{margin:0 0 14px;padding-inline-start:16px;border-inline-start:1px solid #3A3A3D}
.legal blockquote p{margin:0}
.legal hr{border:0;border-top:1px solid var(--line);margin:32px 0}
.legal a{text-decoration-color:#55555A}`;

export const formCss = `.form{display:grid;gap:20px;max-width:440px}
.form .field input.input[aria-invalid=true],.form .field textarea[aria-invalid=true]{border-color:var(--paper);box-shadow:0 0 0 1px var(--paper)}
.form .btn{width:100%}
.tick-wrap{display:grid;gap:4px}
.tick input[aria-invalid=true]{border-color:var(--paper);box-shadow:0 0 0 1px var(--paper)}
.result{max-width:440px;display:grid;gap:12px;border:1px solid #3A3A3D;border-radius:14px;padding:16px 18px}
.result[hidden],.form[hidden]{display:none}
.result p{margin:0}
.result a.link{display:inline-flex;align-items:center;min-height:44px}
.result.in{animation:rin 240ms var(--out) both}
@keyframes rin{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.alt{margin-top:28px}
.alt a{display:inline-flex;align-items:center;min-height:44px}`;
