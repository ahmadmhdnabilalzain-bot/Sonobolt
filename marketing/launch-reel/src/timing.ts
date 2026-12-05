// The beat clock: a music bed's grid and envelopes (an audio-map JSON made by tools/analyse_audio.py).
// Each version of the reel makes its own clock and provides it through ClockContext, so the shared
// effects in fx.tsx follow whichever bed is playing. Every cue is written in beats from the first frame.
import { createContext, useContext } from "react";
import mapA from "./audio-map-a.json";

export type AudioMap = {
  beat: number;
  downbeat0: number;
  hz: number;
  env: number[];
  low: number[];
};

export type Clock = ReturnType<typeof makeClock>;

/** A clock whose first frame sits on bar `startBar` of the bed described by `m`. */
export const makeClock = (m: AudioMap, startBar: number) => {
  const T0 = m.downbeat0 + 4 * startBar * m.beat; // audio time of the first frame, in seconds

  /** Linear sample of an envelope (0..1) at a video time in seconds; outside the file it is 0. */
  const level = (videoSec: number, which: "env" | "low" = "env"): number => {
    const data = m[which];
    const i = (videoSec + T0) * m.hz;
    const a = Math.floor(i);
    if (a < 0 || a + 1 >= data.length) return 0;
    return data[a] + (data[a + 1] - data[a]) * (i - a);
  };

  /** Peak of an envelope over [fromSec, toSec), for waveform columns. */
  const peak = (
    fromSec: number,
    toSec: number,
    which: "env" | "low" = "env",
  ): number => {
    const data = m[which];
    const a = Math.max(0, Math.floor((fromSec + T0) * m.hz));
    const z = Math.min(
      data.length,
      Math.max(a + 1, Math.ceil((toSec + T0) * m.hz)),
    );
    let p = 0;
    for (let i = a; i < z; i++) p = Math.max(p, data[i]);
    return p;
  };

  return { BEAT: m.beat, BPM: 60 / m.beat, T0, level, peak };
};

// Version A: "Dark Trap Lazy Beat Instrumental", re-edited bar by bar into bed-a.wav (tools/build_bed.py)
// so slow-reading frames hold longer; it starts on a downbeat.
const A = makeClock(mapA, 0);
export const { BEAT, BPM, T0, level, peak } = A;
export const TOTAL_BEATS = 98; // last cue is beat 96 (the slam), then 2 beats to land on the logo
export const MUSIC = "audio/bed-a.wav";

export const ClockContext = createContext<Clock>(A);
export const useClock = () => useContext(ClockContext);

/** 0 before `start`, 1 after `start + len`, linear in between (all in beats). */
export const progress = (b: number, start: number, len: number): number =>
  Math.min(1, Math.max(0, (b - start) / len));
