// Version B, "Timeline": the whole film is one mix timeline on the light ground. The camera zooms on the beat
// from a few transients to the full 4-hour file; every line is a cue the playhead reaches. The waveform
// carves itself into the symbol in the bed's first break, and the claim sits in the second break's silence.
// Bed: vaitsez "Dark - Dark Trap Beat" (music-1), from its first bar; 8-bar phrases, breaks on beats 26-30 and 58-62.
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
import { BODY, MONO, SNAP, STACK, SYMBOL, WORDMARK } from "../brand";
import { Hud, MARGIN, Roll, Symbol, Type, Wordmark } from "../fx";
import { ClockContext, progress } from "../timing";
import { clockB, L, Region, Timeline } from "./timeline";

const BEAT = clockB.BEAT;
const TOTAL = 72;
export const DURATION_B = Math.round(TOTAL * BEAT * 30);

const CUES: [number, string][] = [
  [8, "CUE 02"],
  [16, "CUE 03"],
  [20, "CUE 04"],
  [56, "CUE 07"],
];

/** The cue tag and its line, pinned above the timeline while the cue plays. */
const Cue: React.FC<{
  b: number;
  at: number;
  until: number;
  n: string;
  color?: string;
  children?: React.ReactNode;
}> = ({ b, at, until, n, color = L.ink, children }) =>
  b >= at && b < until ? (
    <div
      style={{ position: "absolute", left: MARGIN, right: MARGIN, top: 290 }}
    >
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 14,
          ...MONO,
          fontSize: 26,
          fontWeight: 600,
          letterSpacing: "0.06em",
          color,
        }}
      >
        <div style={{ width: 18, height: 18, backgroundColor: color }} />
        {`CUE ${n}`}
      </div>
      <div style={{ marginTop: 28 }}>{children}</div>
    </div>
  ) : null;

const WM_H = 170;
const SYM_H = WM_H * STACK.symbol;
const Lockup: React.FC<{
  b: number;
  t: number;
  lettersAt: number;
  symH: number;
  symCY: number;
}> = ({ b, t, lettersAt, symH, symCY }) => {
  const shown =
    b < lettersAt ? 0 : Math.min(8, Math.floor((b - lettersAt) / 0.125) + 1);
  return (
    <>
      <div
        style={{
          position: "absolute",
          left: 540 - (symH * SYMBOL.aspect) / 2,
          top: symCY - symH / 2,
        }}
      >
        <Symbol height={symH} slit={clockB.level(t, "low") * 4} color={L.ink} />
      </div>
      <div
        style={{
          position: "absolute",
          left: 540 - (WM_H * WORDMARK.aspect) / 2,
          top: symCY + SYM_H / 2 + STACK.gap * WM_H,
        }}
      >
        <Wordmark height={WM_H} shown={shown} color={L.ink} />
      </div>
    </>
  );
};

const Pill: React.FC<{ live: boolean }> = ({ live }) => (
  <div
    style={{
      ...BODY,
      fontSize: 24,
      fontWeight: 600,
      height: 48,
      padding: "0 22px",
      display: "flex",
      alignItems: "center",
      borderRadius: 999,
      whiteSpace: "nowrap",
      color: live ? L.bg : L.muted,
      backgroundColor: live ? L.ink : "transparent",
      boxShadow: live ? undefined : `inset 0 0 0 2px ${L.lineStrong}`,
    }}
  >
    {live ? "Available" : "Coming soon"}
  </div>
);

const PRODUCTS: [string, boolean, string][] = [
  ["Sonobolt Mix", true, "Your songs, one continuous DJ set."],
  ["Sonobolt Studio", false, "From an idea to a finished track."],
  ["Sonobolt Visuals", false, "Lyric videos that move with the music."],
];

const Film: React.FC<{ b: number; t: number }> = ({ b, t }) => {
  const s = { b, t };
  const X = (beat: number) => beat * BEAT;
  const regions: Region[] = [
    { from: X(48) - 2, to: X(48) + 9.25, label: "Mix", live: true },
    { from: X(48) + 9.75, to: X(48) + 21, label: "Studio", live: false },
    { from: X(48) + 21.5, to: X(48) + 32.75, label: "Visuals", live: false },
  ];
  const inverted = b >= 58 && b < 63;
  const flash = b >= 31 && b < 31.16;
  const bg = inverted || flash ? L.ink : L.bg;
  const fg = inverted ? L.bg : L.ink;

  // The carve: in the break the band grows to fill the frame and the symbol closes around it.
  const carve = b >= 26 && b < 31;
  const grow = SNAP(progress(b, 26, 2));
  const close = SNAP(progress(b, 27, 3.5));
  const settle = SNAP(progress(b, 32, 0.5));

  return (
    <AbsoluteFill style={{ backgroundColor: bg }}>
      {b < 31 || (b >= 40 && b < 64) ? (
        <Hud t={t} color={inverted ? L.muted : L.lineStrong} />
      ) : null}

      {b < 26 ? <Timeline {...s} y={1020} height={440} cues={CUES} /> : null}
      {carve ? (
        <Timeline
          {...s}
          y={1020 + (960 - 1020) * grow}
          height={440 + 1500 * grow}
          clipScale={60 + (5.5 - 60) * close}
        />
      ) : null}
      {b >= 40 && b < 56 ? (
        <Timeline
          {...s}
          y={1180}
          height={300}
          regions={b >= 48 ? regions : []}
        />
      ) : null}
      {b >= 56 && b < 64 ? (
        <Timeline
          {...s}
          y={1180}
          height={360}
          cues={CUES}
          ink={fg}
          ground={bg}
        />
      ) : null}

      <Cue b={b} at={0} until={8} n="01">
        <Type
          text={"Bring the\nsongs."}
          b={b}
          at={0}
          size={124}
          color={L.ink}
        />
      </Cue>
      <Cue b={b} at={8} until={16} n="02">
        <Type
          text={"We’ll play\nthe set."}
          b={b}
          at={8}
          size={124}
          color={L.ink}
        />
      </Cue>
      <Cue b={b} at={16} until={20} n="03">
        <Type
          text={"One continuous DJ mix,\nmade from your music."}
          b={b}
          at={16}
          size={70}
          color={L.ink}
        />
      </Cue>
      <Cue b={b} at={20} until={26} n="04">
        <Type text="One file." b={b} at={20} size={124} color={L.ink} />
        <Type
          text="Up to 4 hours."
          b={b}
          at={22}
          size={70}
          color={L.muted}
          style={{ marginTop: 18 }}
        />
      </Cue>
      {b >= 20 && b < 26 ? (
        <div
          style={{
            position: "absolute",
            right: MARGIN,
            top: 1330,
            ...MONO,
            fontSize: 64,
            fontWeight: 600,
            color: L.ink,
          }}
        >
          04:00:00
        </div>
      ) : null}

      {flash ? null : b >= 31 && b < 40 ? (
        <>
          {b < 32 ? (
            <div
              style={{
                position: "absolute",
                left: 540 - (528 * SYMBOL.aspect) / 2,
                top: 960 - 264,
              }}
            >
              <Symbol height={528} color={L.ink} />
            </div>
          ) : (
            <Lockup
              {...s}
              lettersAt={32.25}
              symH={528 + (SYM_H - 528) * settle}
              symCY={960 + (720 - 960) * settle}
            />
          )}
          <Timeline {...s} y={1390} height={90} ruler={false} />
        </>
      ) : null}

      <Cue b={b} at={40} until={48} n="05">
        <Type text="AED" b={b} at={40} size={72} weight={500} color={L.ink} />
        <Roll
          value="99"
          b={b}
          at={40}
          size={460}
          color={L.ink}
          style={{ marginLeft: -16 }}
        />
        <Type
          text="per hour of mix."
          b={b}
          at={40.5}
          until={44}
          size={64}
          color={L.ink}
        />
        <Type
          text="Charged per minute."
          b={b}
          at={44}
          until={46}
          size={64}
          color={L.ink}
        />
        <Type text="No subscription." b={b} at={46} size={64} color={L.ink} />
      </Cue>
      {b >= 40.5 && b < 44 ? (
        <svg
          width={1080}
          height={1920}
          style={{ position: "absolute", inset: 0 }}
        >
          <path
            d={`M140 1428v22h${3600 * 0.22}v-22`}
            fill="none"
            stroke={L.ink}
            strokeWidth={3}
          />
          <text
            x={140 + 1800 * 0.22}
            y={1492}
            textAnchor="middle"
            style={{ ...MONO, fontSize: 26, fontWeight: 600 }}
            fill={L.ink}
          >
            1 hour
          </text>
        </svg>
      ) : null}

      <Cue b={b} at={48} until={56} n="06">
        {PRODUCTS.map(([name, live, line], i) =>
          b >= 48 + i * 2 ? (
            <div key={name} style={{ marginBottom: 34 }}>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                }}
              >
                <Type
                  text={name}
                  b={b}
                  at={48 + i * 2}
                  size={64}
                  color={L.ink}
                />
                {b >= 48.5 + i * 2 ? <Pill live={live} /> : null}
              </div>
              <Type
                text={line}
                b={b}
                at={48.5 + i * 2}
                size={36}
                font="body"
                color={L.muted}
                style={{ marginTop: 10 }}
              />
            </div>
          ) : null,
        )}
      </Cue>

      <Cue b={b} at={56} until={58} n="07">
        <Type
          text={"Made in\nthe UAE."}
          b={b}
          at={56}
          size={124}
          color={L.ink}
        />
      </Cue>
      <Cue b={b} at={58} until={63} n="08" color={L.bg}>
        <Type
          text={"A first\nfor the\nregion."}
          b={b}
          at={58}
          size={140}
          color={L.bg}
        />
      </Cue>

      {b >= 64 ? (
        <>
          <Lockup {...s} lettersAt={64} symH={SYM_H} symCY={640} />
          {b >= 65 ? (
            <div
              style={{
                position: "absolute",
                left: 0,
                right: 0,
                top: 1130,
                display: "flex",
                justifyContent: "center",
              }}
            >
              <div
                style={{
                  ...BODY,
                  fontSize: 40,
                  fontWeight: 600,
                  color: L.bg,
                  backgroundColor: L.ink,
                  borderRadius: 999,
                  padding: "26px 60px",
                }}
              >
                Start a mix
              </div>
            </div>
          ) : null}
          <Type
            text="sonobolt.com"
            b={b}
            at={65.5}
            size={38}
            weight={500}
            color={L.muted}
            style={{
              position: "absolute",
              left: 0,
              right: 0,
              top: 1280,
              textAlign: "center",
            }}
          />
          <Timeline {...s} y={1440} height={70} ruler={false} />
        </>
      ) : null}
    </AbsoluteFill>
  );
};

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

export const ReelB: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  return (
    <ClockContext.Provider value={clockB}>
      <Film b={t / BEAT} t={t} />
      <Audio
        src={staticFile("audio/music-1.mp3")}
        trimBefore={Math.round(clockB.T0 * fps)}
        volume={(f) =>
          interpolate(f / fps / BEAT, [TOTAL - 1.5, TOTAL], [0.85, 0], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          })
        }
      />
      {[0, 8, 16, 40, 48, 50, 52, 56].map((at) => (
        <Sfx key={at} name="click" at={at} />
      ))}
      <Sfx name="whoosh-1" at={8} lead={0.213} volume={0.5} />
      <Sfx name="whoosh-1" at={16} lead={0.213} volume={0.5} />
      <Sfx name="whoosh-deep" at={20.5} lead={0.64} volume={0.7} />
      <Sfx name="riser" at={31} lead={0.673} volume={0.6} />
      <Sfx name="boom" at={31} volume={0.85} />
      <Sfx name="reverse-whoosh" at={40} lead={0.474} />
      <Sfx name="whoosh-2" at={44} lead={0.067} volume={0.5} />
      <Sfx name="whoosh-2" at={58} lead={0.067} volume={0.6} />
      <Sfx name="boom" at={63} volume={0.85} />
    </ClockContext.Provider>
  );
};
