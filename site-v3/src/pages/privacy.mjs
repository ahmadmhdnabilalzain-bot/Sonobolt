import { legal, legalCss } from './_md.mjs';

export default {
  path: 'privacy',
  title: 'Privacy Policy',
  description: 'What Sonobolt keeps, why, and for how long.',
  legal: true,
  css: legalCss,
  body: legal('../docs/legal/PRIVACY.md'),
};
