// The reel: scenes placed on the beat grid, the music bed and the sound effects.
// Scenes are listed latest first so that, while a bolt cut runs, the outgoing scene sits on top of the next.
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
import { C } from "./brand";
import { BoltOut } from "./fx";
import {
  Claim,
  End,
  Hook,
  Logo,
  Price,
  Products,
  Songs,
  TheSet,
} from "./scenes";
import { BEAT, MUSIC, progress, T0 } from "./timing";

const FLASHES = [12, 76]; // the drop and the final slam: a white flash each
const FLASH_BEATS = 0.16;

/** A sound effect whose loudest moment (`lead` seconds into the file) lands on beat `at`. */
const Sfx: React.FC<{
  name: string;
  at: number;
  lead?: number;
  volume?: number;
}> = ({ name, at, lead = 0, volume = 1 }) => {
  const { fps } = useVideoConfig();
  return (
    <Sequence from={Math.round((at * BEAT - lead) * fps)} layout="none">
      <Audio src={staticFile(`audio/sfx-${name}.mp3`)} volume={volume} />
    </Sequence>
  );
};

export const Reel: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const b = t / BEAT;
  const s = { b, t };
  const bolt = (start: number) => progress(b, start, 0.5);

  return (
    <AbsoluteFill style={{ backgroundColor: C.ink }}>
      {b >= 68 ? <End {...s} /> : null}
      {b >= 60 && b < 68.5 ? (
        <BoltOut p={bolt(68)}>
          <Claim {...s} />
        </BoltOut>
      ) : null}
      {b >= 48 && b < 60 ? <Products {...s} /> : null}
      {b >= 44 && b < 48.5 ? (
        <BoltOut p={bolt(48)}>
          <Price {...s} />
        </BoltOut>
      ) : null}
      {b >= 32 && b < 44 ? <TheSet {...s} /> : null}
      {b >= 24 && b < 32 ? <Songs {...s} /> : null}
      {b >= 12 && b < 24.5 ? (
        <BoltOut p={bolt(24)}>
          <Logo {...s} />
        </BoltOut>
      ) : null}
      {b < 12 ? <Hook {...s} /> : null}
      {FLASHES.some((f) => b >= f && b < f + FLASH_BEATS) ? (
        <AbsoluteFill style={{ backgroundColor: C.paper }} />
      ) : null}

      <Audio
        src={staticFile(MUSIC)}
        trimBefore={Math.round(T0 * fps)}
        volume={(f) =>
          interpolate(f / fps / BEAT, [76.5, 78], [0.9, 0], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          })
        }
      />
      <Sfx name="glitch" at={10} volume={0.5} />
      <Sfx name="riser" at={12} lead={0.673} volume={0.6} />
      <Sfx name="boom" at={12} volume={0.8} />
      <Sfx name="whoosh-1" at={24} lead={0.213} volume={0.7} />
      <Sfx name="reverse-whoosh" at={44} lead={0.474} volume={1} />
      <Sfx name="boom" at={44} volume={0.45} />
      <Sfx name="whoosh-2" at={48} lead={0.067} volume={0.6} />
      {[48, 50, 52].map((at) => (
        <Sfx key={at} name="click" at={at} volume={1} />
      ))}
      <Sfx name="glitch" at={59} volume={0.45} />
      <Sfx name="boom" at={60} volume={0.8} />
      <Sfx name="whoosh-deep" at={68} lead={0.64} volume={0.6} />
      <Sfx name="boom" at={76} volume={0.9} />
    </AbsoluteFill>
  );
};
