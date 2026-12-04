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

const FLASHES = [20, 96]; // the drop and the final slam: a white flash each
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
      {b >= 88 ? <End {...s} /> : null}
      {b >= 76 && b < 88.5 ? (
        <BoltOut p={bolt(88)}>
          <Claim {...s} />
        </BoltOut>
      ) : null}
      {b >= 64 && b < 76 ? <Products {...s} /> : null}
      {b >= 56 && b < 64.5 ? (
        <BoltOut p={bolt(64)}>
          <Price {...s} />
        </BoltOut>
      ) : null}
      {b >= 40 && b < 56 ? <TheSet {...s} /> : null}
      {b >= 32 && b < 40 ? <Songs {...s} /> : null}
      {b >= 20 && b < 32.5 ? (
        <BoltOut p={bolt(32)}>
          <Logo {...s} />
        </BoltOut>
      ) : null}
      {b < 20 ? <Hook {...s} /> : null}
      {FLASHES.some((f) => b >= f && b < f + FLASH_BEATS) ? (
        <AbsoluteFill style={{ backgroundColor: C.paper }} />
      ) : null}

      <Audio
        src={staticFile(MUSIC)}
        trimBefore={Math.round(T0 * fps)}
        volume={(f) =>
          interpolate(f / fps / BEAT, [96.5, 98], [0.9, 0], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          })
        }
      />
      <Sfx name="glitch" at={18} volume={0.5} />
      <Sfx name="riser" at={20} lead={0.673} volume={0.6} />
      <Sfx name="boom" at={20} volume={0.8} />
      <Sfx name="whoosh-1" at={32} lead={0.213} volume={0.7} />
      <Sfx name="reverse-whoosh" at={56} lead={0.474} volume={1} />
      <Sfx name="boom" at={56} volume={0.45} />
      <Sfx name="whoosh-2" at={64} lead={0.067} volume={0.6} />
      {[64, 66, 68].map((at) => (
        <Sfx key={at} name="click" at={at} volume={1} />
      ))}
      <Sfx name="glitch" at={75} volume={0.45} />
      <Sfx name="boom" at={76} volume={0.8} />
      <Sfx name="whoosh-deep" at={88} lead={0.64} volume={0.6} />
      <Sfx name="boom" at={96} volume={0.9} />
    </AbsoluteFill>
  );
};
