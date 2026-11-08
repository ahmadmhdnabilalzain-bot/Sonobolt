// npm test (from site-v3). The legal renderer: drafting notes never reach a reader (CODE-CHANGES B4).
import test from 'node:test';
import assert from 'node:assert/strict';
import { md } from '../src/pages/_md.mjs';

test('HTML comments are stripped, on their own line, inline and across lines', () => {
  const { html } = md('# T\n\n<!-- OPERATOR. internal -->\n1.1 Run by us. <!-- note --> End.\n\n<!-- a\nb -->\nAfter.\n');
  assert.doesNotMatch(html, /<!--|&lt;!--|OPERATOR|note|internal/);
  assert.match(html, /1\.1 Run by us.\s+End\./);
  assert.match(html, /After\./);
});

test('an unclosed comment fails instead of printing or hiding text', () => {
  assert.throws(() => md('# T\n\n<!-- never closed\nText\n'), /unclosed/);
});

test('Arabic headings get anchors, numbered ones keep their clause number', () => {
  const { html } = md('# عنوان\n\n## 10. السعر\n\n## ملاحظات\n', { lang: 'ar' });
  assert.match(html, /<h2 id="10">/);
  assert.match(html, /<h2 id="ملاحظات">/);
});

test('an unfilled placeholder reads as to be confirmed, in the page language', () => {
  assert.match(md('x [HOSTING PROVIDER] y').html, /to be confirmed/);
  assert.match(md('x [HOSTING PROVIDER] y', { lang: 'ar' }).html, /يُحدَّد قبل الإطلاق/);
});
