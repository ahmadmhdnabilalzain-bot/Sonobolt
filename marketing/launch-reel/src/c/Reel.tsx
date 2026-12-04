// Version C, "Record": the scenes on the beat grid of "Dark Trap Beat Atmosphere" (89 BPM), from its bar 14,
// so the bed's quiet bar, its build, its drop-out and its biggest drop (bar 21, beat 28 here) carry the cut.
// Exports the component and its length in frames at 30 fps for Root.tsx.
import React from "react";
import { Audio } from "@remotion/media";
import {
  AbsoluteFill,
  interpolate,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { C } from "../brand";
import { AudioMap, ClockContext, makeClock } from "../timing";
import map from "./audio-map.json";
import { Claim, End, Inside, Lineup, Open, Price, Reveal } from "./scenes";

const START_BAR = 14;
const TOTAL_BEATS = 46; // ends two beats into the bed's silent bar 25
const clock = makeClock(map as AudioMap, START_BAR);
const { BEAT, T0 } = clock;
export const DURATION_C = Math.round(TOTAL_BEATS * BEAT * 30);

const FLASH = 28; // the drop
const TAPE_STOP_SEC = 3.75; // the cleanest stop gesture in sfx-tapestop.mp3 starts here

/** A sound effect whose loudest moment (`lead` seconds into the file) lands on beat `at`. */
const Sfx: React.FC<{
  name: string;
  at: number;
  lead?: number;
  volume?: number;
  trim?: number;
  dur?: number;
}> = ({ name, at, lead = 0, volume = 1, trim = 0, dur }) => {
  const { fps } = useVideoConfig();
  return (
    <Sequence
      from={Math.round((at * BEAT - lead) * fps)}
      durationInFrames={dur ? Math.round(dur * fps) : undefined}
      layout="none"
    >
      <Audio
        src={staticFile(`audio/sfx-${name}.mp3`)}
        volume={volume}
        trimBefore={Math.round(trim * fps)}
      />
    </Sequence>
  );
};

export const ReelC: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const b = t / BEAT;
  const s = { b, t };
  return (
    <ClockContext.Provider value={clock}>
      <AbsoluteFill style={{ backgroundColor: C.ink }}>
        {b < 8 ? <Open {...s} /> : null}
        {b >= 8 && b < 16 ? <Inside {...s} /> : null}
        {b >= 16 && b < 24 ? <Price {...s} /> : null}
        {b >= 24 && b < 28 ? <Claim {...s} /> : null}
        {b >= 28 && b < 32 ? <Reveal {...s} /> : null}
        {b >= 32 && b < 40 ? <Lineup {...s} /> : null}
        {b >= 40 ? <End {...s} /> : null}
        {b >= FLASH && b < FLASH + 0.16 ? (
          <AbsoluteFill style={{ backgroundColor: C.paper }} />
        ) : null}

        <Audio
          src={staticFile("audio/music-3.mp3")}
          trimBefore={Math.round(T0 * fps)}
          volume={(f) =>
            interpolate(f / fps / BEAT, [44, 46], [0.95, 0], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            })
          }
        />
        <Sfx name="reverse-whoosh" at={8} lead={0.474} />
        <Sfx name="boom" at={8} volume={0.5} />
        <Sfx name="whoosh-2" at={12} lead={0.067} volume={0.6} />
        <Sfx name="whoosh-1" at={16} lead={0.213} volume={0.6} />
        <Sfx
          name="tapestop"
          at={23}
          lead={0.05}
          trim={TAPE_STOP_SEC}
          dur={0.8}
          volume={1}
        />
        <Sfx name="riser" at={28} lead={0.673} volume={0.6} />
        <Sfx name="boom" at={28} volume={0.9} />
        <Sfx name="whoosh-1" at={32} lead={0.213} volume={0.5} />
        {[34, 35, 36].map((at) => (
          <Sfx key={at} name="click" at={at} />
        ))}
        <Sfx name="whoosh-deep" at={40} lead={0.64} volume={0.6} />
        <Sfx name="boom" at={40} volume={0.45} />
      </AbsoluteFill>
    </ClockContext.Provider>
  );
};
