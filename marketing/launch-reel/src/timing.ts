// One clock for the whole reel: the music bed's beat grid (src/audio-map.json, made by tools/analyse_audio.py).
// Every cue is written in beats from the first frame; the video starts on the bed's second bar.
import map from './audio-map.json';

export const BEAT = map.beat; // seconds
export const BPM = 60 / map.beat;
export const T0 = map.downbeat0 + 4 * map.beat; // audio time of the first frame, in seconds
export const TOTAL_BEATS = 78; // last cue is beat 76 (the slam), then 2 beats to land on the logo
export const MUSIC = 'audio/music-2.mp3';

/** Linear sample of an envelope (0..1) at a video time in seconds; outside the file it is 0. */
export const level = (videoSec: number, which: 'env' | 'low' = 'env'): number => {
  const data = map[which];
  const i = (videoSec + T0) * map.hz;
  const a = Math.floor(i);
  if (a < 0 || a + 1 >= data.length) return 0;
  return data[a] + (data[a + 1] - data[a]) * (i - a);
};

/** Peak of an envelope over [fromSec, toSec), for waveform columns. */
export const peak = (fromSec: number, toSec: number, which: 'env' | 'low' = 'env'): number => {
  const data = map[which];
  const a = Math.max(0, Math.floor((fromSec + T0) * map.hz));
  const z = Math.min(data.length, Math.max(a + 1, Math.ceil((toSec + T0) * map.hz)));
  let m = 0;
  for (let i = a; i < z; i++) m = Math.max(m, data[i]);
  return m;
};

/** 0 before `start`, 1 after `start + len`, linear in between (all in beats). */
export const progress = (b: number, start: number, len: number): number => Math.min(1, Math.max(0, (b - start) / len));
