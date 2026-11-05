// Reads the measured numbers in data/mix.js. No audio anywhere.
import * as D from '../data/mix.js';
const MIX = D.META;
const dec = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
export const M = MIX;
export const wfA = /* @__PURE__ */ dec(D.wfA);
export const wfB = /* @__PURE__ */ dec(D.wfB);
export const lvA = /* @__PURE__ */ dec(D.lvA);
export const lvB = /* @__PURE__ */ dec(D.lvB);
export const rdA = /* @__PURE__ */ dec(D.rdA);
export const rdB = /* @__PURE__ */ dec(D.rdB);
export const subEnv = /* @__PURE__ */ dec(D.subEnv);
export const subSig = /* @__PURE__ */ dec(D.subSig);
export const spec = /* @__PURE__ */ dec(D.spec);
const at = (a, x, stride = 1, ch = 0) => { const n = a.length / stride | 0, i = Math.max(0, Math.min(n - 1.001, x)), j = i | 0, f = i - j; return (a[j * stride + ch] * (1 - f) + a[(j + 1) * stride + ch] * f) / 255; };
export const DUR = MIX.dur;
// dB in the meter's range. deck 0 or 1.
export const level = (d, t) => at(d ? lvB : lvA, t * MIX.lvRate) * 60 - 60;
// One-bar measured level, dB. band 0 full, 1 low, 2 mid, 3 high.
export const ride = (d, band, t) => at(d ? rdB : rdA, t * MIX.rdRate, 4, band) * 60 - 60;
export const sub = (t) => at(subEnv, t * MIX.lvRate);
export const subRaw = (t) => at(subSig, t * MIX.lvRate) * 2 - 1;
export const beats = /* @__PURE__ */ (() => { const b = []; for (let i = 0; i + 1 < MIX.bars.length; i++) for (let k = 0; k < 4; k++) b.push(MIX.bars[i] + (MIX.bars[i + 1] - MIX.bars[i]) * k / 4); return b; })();
// Spectrogram 0..1: band 0 (30 Hz) to specBands-1 (16 kHz).
export const specAt = (t, band) => { const n = MIX.specBands, m = spec.length / n | 0, c = Math.min(m - 1, Math.max(0, t * MIX.specRate | 0)); return spec[c * n + band] / 255; };
