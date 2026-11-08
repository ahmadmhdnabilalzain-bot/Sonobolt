// Clause 10 covers price, payment and refunds: /terms/#refunds lands on it. Clause 6 is /terms/#6.
import { legalPages } from './_md.mjs';

export default legalPages('terms', 'TERMS', {
  en: {"title":"Terms of Service","description":"The Sonobolt Terms of Service, in full."},
  ar: {"title":"شروط الخدمة","description":"شروط خدمة Sonobolt كاملةً."},
}, { alias: { 10: 'refunds' } });
