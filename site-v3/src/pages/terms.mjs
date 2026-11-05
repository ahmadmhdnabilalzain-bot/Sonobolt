import { legal, legalCss } from './_md.mjs';

export default {
  path: 'terms',
  title: 'Terms of Service',
  description: 'The Sonobolt Terms of Service, in full.',
  legal: true,
  css: legalCss,
  // Clause 10 covers price, payment and refunds: /terms/#refunds lands on it. Clause 6 is /terms/#6.
  body: legal('../docs/legal/TERMS.md', { alias: { 10: 'refunds' } }),
};
