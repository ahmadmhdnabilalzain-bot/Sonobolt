// Reads a song the customer picked, in this browser only: decoded with WebAudio from the File object. Nothing here sends
// anything anywhere; the order itself still uploads the files as before. No audio plays.
// Out: { dur, rate, lo, mid, hi }: the peak level of each 25 ms in three bands, 0..255 for -48..0 dBFS.
// Bands: a one-pole split at 200 Hz and 2.5 kHz. Gentle slopes (6 dB per octave), so the bands overlap: a picture of the song
// in the trade's colours, not a measurement for an engineer.
const RATE = 40;
const MAX_BYTES = 80 * 1048576;          // above this, the file is not decoded here (a phone's memory); its lane says less
let ctx = null;

const enc = (p) => Math.max(0, Math.min(255, Math.round((20 * Math.log10(p + 1e-9) + 48) / 48 * 255)));
const slice = () => new Promise((r) => setTimeout(r, 0));

export const decodable = (f) => !/\.zip$/i.test(f.name) && f.size <= MAX_BYTES;

export async function peaks(file) {
  ctx ||= new OfflineAudioContext(1, 1, 11025);          // decoded straight to 11 kHz by the browser: a quarter of the memory and the work
  const buf = await ctx.decodeAudioData(await file.arrayBuffer());
  const sr = buf.sampleRate, n = buf.length;
  const a = buf.getChannelData(0), b = buf.numberOfChannels > 1 ? buf.getChannelData(1) : a;
  const hop = Math.round(sr / RATE), m = Math.ceil(n / hop);
  const lo = new Uint8Array(m), mid = new Uint8Array(m), hi = new Uint8Array(m);
  const k1 = 1 - Math.exp(-2 * Math.PI * 200 / sr), k2 = 1 - Math.exp(-2 * Math.PI * 2500 / sr);
  let l1 = 0, l2 = 0, j = 0;
  // Time-sliced: about 3 ms of work, then the page draws a frame. A ten-minute song is ~6.6 M samples at 11 kHz.
  while (j < m) {
    const until = performance.now() + 3;
    for (; j < m && performance.now() < until; j++) {
      let pl = 0, pm = 0, ph = 0;
      for (let i = j * hop, e = Math.min(n, i + hop); i < e; i++) {
        const x = (a[i] + b[i]) * 0.5;
        l1 += k1 * (x - l1); l2 += k2 * (x - l2);
        const L = Math.abs(l1), M = Math.abs(l2 - l1), H = Math.abs(x - l2);
        if (L > pl) pl = L; if (M > pm) pm = M; if (H > ph) ph = H;
      }
      lo[j] = enc(pl); mid[j] = enc(pm); hi[j] = enc(ph);
    }
    if (j < m) await slice();
  }
  return { dur: n / sr, rate: RATE, lo, mid, hi };
}
