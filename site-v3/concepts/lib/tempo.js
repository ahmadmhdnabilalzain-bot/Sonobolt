// One clock for every moving thing on the site: the intro's dive, the desk, the inner pages' instruments, the loaders.
// 124 beats a minute, four beats a bar, phrases of eight bars. Moves start on a beat and land on a beat; nothing is random.
// Pure maths, no three.js and no DOM, so the inner pages' small script can share it with the scenes.
export const BPM = 124;
export const BEAT = 60 / BPM;            // seconds
export const BAR = BEAT * 4;
export const PHRASE = BAR * 8;

const clamp01 = (x) => Math.min(1, Math.max(0, x));
// Beats since t = 0, and where in the beat we are (0 on the beat, rising to 1 just before the next).
export const beats = (t) => t / BEAT;
export const phase = (t) => { const b = t / BEAT; return b - Math.floor(b); };
// The kick: a sharp hit on every beat that dies away. 1 on the beat, near 0 by the next.
export const kick = (t, decay = 7) => Math.exp(-phase(t) * decay);
// The off-beat hat: a short tick halfway between beats.
export const hat = (t) => { const p = (phase(t) + .5) % 1; return Math.exp(-p * 18); };
// Smooth in and out, for moves that start and land on the grid.
export const ease = (x) => { x = clamp01(x); return x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
// A move from beat a to beat b (counted from the start of a cycle of n beats): 0 before, 1 after, eased between.
export const move = (t, a, b, n = Infinity) => { const x = n === Infinity ? beats(t) : beats(t) % n; return ease((x - a) / (b - a)); };
