// Reads the measured numbers in data/mix.js. No audio anywhere.
// Each array is its own module, 'mix:<name>', made by build.mjs from data/mix.js, so a scene's chunk carries only what it reads.
// 'mix:spec40' is the 40 bands Desk's analyser shows, picked from the 96 at build time.
import META from 'mix:META';

export const M = META;
export const DUR = META.dur;
// Linear read of a byte array at fractional index x, 0..1.
export const at = (a, x, stride = 1, ch = 0) => { const n = a.length / stride | 0, i = Math.max(0, Math.min(n - 1.001, x)), j = i | 0, f = i - j; return (a[j * stride + ch] * (1 - f) + a[(j + 1) * stride + ch] * f) / 255; };
export const beats = /* @__PURE__ */ (() => { const b = []; for (let i = 0; i + 1 < META.bars.length; i++) for (let k = 0; k < 4; k++) b.push(META.bars[i] + (META.bars[i + 1] - META.bars[i]) * k / 4); return b; })();
