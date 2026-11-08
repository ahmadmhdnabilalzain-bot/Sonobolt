// Longest mix the order page offers, in hours. One source for every page and the order screen.
// ponytail: must equal the app's cap (src/djai/lean/web). Raise both together once a host renders longer mixes in time.
export const MAX_HOURS = 4;

// Price per hour of mix, in AED, worked out by the minute (owner's decision, 8 November 2026). No VAT is charged.
export const AED_PER_HOUR = 99;
// The price of a length in minutes, as shown: whole dirhams when exact, otherwise two decimals.
export const aed = (mins) => { const t = Math.round(mins * AED_PER_HOUR * 100 / 60) / 100; return Number.isInteger(t) ? String(t) : t.toFixed(2); };
