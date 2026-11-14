// The eight scenes, each a pure function of the beat `b` and the time `t` (seconds) from the first frame.
// Copy comes from the live site (site-v3/src): hero, product line, pricing and limits. Nothing here describes
// how a mix is made (DJAI-272). Beats per scene follow the bed's arrangement (see README.md).
import React from "react";
import { AbsoluteFill } from "remotion";
import { BODY, C, EXIT, MONO, SNAP, STACK, SYMBOL, WORDMARK } from "./brand";
import {
  Hud,
  MARGIN,
  Meter,
  Photo,
  rand,
  Roll,
  Scroll,
  Slices,
  Symbol,
  Type,
  Wordmark,
} from "./fx";
import { BEAT, level, progress } from "./timing";

export type SceneProps = { b: number; t: number };
type Scene = React.FC<SceneProps>;

const LIGHT_MUTED = "#55555A"; // text-muted, light theme
const at = (top: number, extra?: React.CSSProperties): React.CSSProperties => ({
  position: "absolute",
  left: MARGIN,
  right: MARGIN,
  top,
  ...extra,
});
const centred = (top: number): React.CSSProperties =>
  at(top, { textAlign: "center" });

// 0-20: places, the empty decks, the phone. Intro of the bed, no bass yet.
export const Hook: Scene = ({ b, t }) => {
  const photos: [string, number, number][] = [
    ["speakers", 0, 2],
    ["crowd", 2, 4],
    ["vinyl", 4, 8],
    ["console", 8, 12],
  ];
  const photo = photos.find(([, from, to]) => b >= from && b < to);
  const glitch =
    Math.pow(progress(b, 18, 2), 2) * 0.9 + (b >= 16 && b < 16.25 ? 0.35 : 0);
  const seam = b >= 18 ? 3 + EXIT(progress(b, 19.5, 0.5)) * 1920 : 0;
  return (
    <AbsoluteFill style={{ backgroundColor: C.ink }}>
      <Slices amount={glitch} seed={Math.floor(b * 4)}>
        {photo ? <Photo name={photo[0]} age={(b - photo[1]) * BEAT} /> : null}
        <Scroll
          t={t}
          y={1360}
          height={240}
          pxPerSec={220}
          bar={3}
          gap={3}
          past={C.muted}
          future={C.line}
          playhead={false}
        />
        <div style={at(660)}>
          <Type text="The villa." b={b} at={0} until={8} size={92} />
          <Type text="The rooftop." b={b} at={2} until={8} size={92} />
          <Type text="The desert camp." b={b} at={4} until={8} size={92} />
          <Type
            text={"Nobody at\nthe decks."}
            b={b}
            at={8}
            until={12}
            size={124}
          />
          <Type
            text={"Somebody always\nhas the phone."}
            b={b}
            at={12}
            until={16}
            size={100}
          />
          <Type
            text={"Put the\nphone down."}
            b={b}
            at={16}
            until={20}
            size={150}
          />
        </div>
      </Slices>
      <Hud t={t} />
      {seam > 0 ? (
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            top: 960 - seam / 2,
            height: seam,
            backgroundColor: C.paper,
          }}
        />
      ) : null}
    </AbsoluteFill>
  );
};

// Lockup geometry shared by the reveal and the end card: symbol over wordmark, sized to the frame.
const WM_H = 170;
const SYM_H = WM_H * STACK.symbol;
const Lockup: React.FC<{
  b: number;
  t: number;
  enterAt: number;
  symCentreY: number;
  symH?: number;
  lettersAt: number;
}> = ({ b, t, enterAt, symCentreY, symH = SYM_H, lettersAt }) => {
  const shown =
    b < lettersAt ? 0 : Math.min(8, Math.floor((b - lettersAt) / 0.125) + 1);
  const wmTop = symCentreY + SYM_H / 2 + STACK.gap * WM_H;
  return (
    <>
      <div
        style={{
          position: "absolute",
          left: 540 - (symH * SYMBOL.aspect) / 2,
          top: symCentreY - symH / 2,
        }}
      >
        <Symbol
          height={symH}
          enter={SNAP(progress(b, enterAt, 0.5))}
          slit={level(t, "low") * 4}
        />
      </div>
      <div
        style={{
          position: "absolute",
          left: 540 - (WM_H * WORDMARK.aspect) / 2,
          top: wmTop,
        }}
      >
        <Wordmark height={WM_H} shown={shown} />
      </div>
    </>
  );
};

// 20-32: the drop. The symbol lands huge, settles into the lockup, the wordmark cuts in.
export const Logo: Scene = ({ b, t }) => {
  const settle = SNAP(progress(b, 22, 0.5));
  return (
    <AbsoluteFill style={{ backgroundColor: C.ink }}>
      <Lockup
        b={b}
        t={t}
        enterAt={20}
        symH={560 + (SYM_H - 560) * settle}
        symCentreY={900 + (740 - 900) * settle}
        lettersAt={22.25}
      />
      {b >= 24 ? (
        <div
          style={{
            ...centred(1230),
            display: "flex",
            justifyContent: "center",
            alignItems: "center",
            gap: 22,
          }}
        >
          <svg width={36} height={40}>
            {[0, 1, 2].map((k) => {
              const h = 8 + level(t - k * 0.07) * 32;
              return (
                <rect
                  key={k}
                  x={k * 13}
                  y={40 - h}
                  width={9}
                  height={h}
                  fill={C.paper}
                />
              );
            })}
          </svg>
          <Type
            text="Now playing."
            b={b}
            at={24}
            size={52}
            color={C.muted}
            weight={500}
          />
        </div>
      ) : null}
    </AbsoluteFill>
  );
};

// 32-40: songs arrive, one strip per eighth note, then pull together into one.
const STRIPS = 12;
const BARS = 138;
const songShape = (i: number, k: number) => {
  const pos = k / BARS;
  const edge = Math.min(1, pos / 0.08, (1 - pos) / 0.1);
  return (
    edge *
    (0.55 + 0.45 * rand(i, Math.floor(k / 23))) *
    (0.3 + 0.7 * rand(i, k))
  );
};
export const Songs: Scene = ({ b, t }) => {
  const collapse = SNAP(progress(b, 39.5, 0.5));
  const latest = Math.floor((b - 32.5) / 0.5);
  return (
    <AbsoluteFill style={{ backgroundColor: C.ink }}>
      <Hud t={t} />
      <Type
        text={"Bring the\nsongs."}
        b={b}
        at={32}
        size={124}
        style={at(300)}
      />
      <svg
        width={1080}
        height={1920}
        style={{ position: "absolute", inset: 0 }}
      >
        {Array.from({ length: STRIPS }, (_, i) => {
          const start = 32.5 + i * 0.5;
          if (b < start) return null;
          const x =
            (i % 2 ? 1 : -1) * (1 - SNAP(progress(b, start, 0.25))) * 1100;
          const y0 = 660 + i * 64;
          const y = y0 + (960 - y0) * collapse;
          const fill = i === latest && collapse === 0 ? C.paper : C.muted;
          return (
            <g key={i} transform={`translate(${x} ${y})`}>
              <text
                x={MARGIN}
                y={9}
                style={{ ...MONO, fontSize: 24, fontWeight: 500 }}
                fill={C.dim}
              >
                {String(i + 1).padStart(2, "0")}
              </text>
              {Array.from({ length: BARS }, (_, k) => {
                const h = Math.max(3, songShape(i, k) * 52);
                return (
                  <rect
                    key={k}
                    x={160 + k * 6}
                    y={-h / 2}
                    width={3.5}
                    height={h}
                    fill={fill}
                  />
                );
              })}
            </g>
          );
        })}
      </svg>
    </AbsoluteFill>
  );
};

// 40-56: one continuous waveform: the bed itself, scrolling past the playhead. Then the file and its length.
const hms = (sec: number) =>
  [3600, 60, 1]
    .map((u) => String(Math.floor(sec / u) % 60).padStart(2, "0"))
    .join(":");
export const TheSet: Scene = ({ b, t }) => (
  <AbsoluteFill style={{ backgroundColor: C.ink }}>
    <Hud t={t} />
    <Scroll t={t} y={960} height={380} />
    <Type
      text={"We’ll play\nthe set."}
      b={b}
      at={40}
      until={48}
      size={124}
      style={at(300)}
    />
    <Type
      text={"One continuous DJ mix,\nmade from your music."}
      b={b}
      at={42}
      until={48}
      size={46}
      font="body"
      color={C.muted}
      style={at(1250)}
    />
    <Type text="One file." b={b} at={48} size={124} style={at(300)} />
    <Type
      text={"Up to 4 hours.\nIt plays straight through."}
      b={b}
      at={50}
      size={46}
      font="body"
      color={C.muted}
      style={at(1250)}
    />
    {b >= 50 ? (
      <div
        style={{
          ...at(1190),
          ...MONO,
          fontSize: 30,
          fontWeight: 500,
          letterSpacing: "0.04em",
          color: C.dim,
        }}
      >
        {`${hms(4 * 3600 * progress(b, 50, 4))} / 04:00:00`}
      </div>
    ) : null}
  </AbsoluteFill>
);

// 56-64: the price, on the light ground, over the bed's twelfth bar played twice.
export const Price: Scene = ({ b }) => (
  <AbsoluteFill style={{ backgroundColor: C.paper }}>
    <Type
      text="AED"
      b={b}
      at={56}
      size={84}
      weight={500}
      color={C.ink}
      style={at(470)}
    />
    <Roll
      value="99"
      b={b}
      at={56}
      size={740}
      color={C.ink}
      style={at(560, { left: MARGIN - 24 })}
    />
    <Type
      text="per hour of mix."
      b={b}
      at={57}
      size={76}
      color={C.ink}
      style={at(1330)}
    />
    <Type
      text="Charged per minute."
      b={b}
      at={60}
      size={46}
      font="body"
      color={LIGHT_MUTED}
      style={at(1450)}
    />
    <Type
      text="No subscription."
      b={b}
      at={61}
      size={46}
      font="body"
      color={LIGHT_MUTED}
      style={at(1512)}
    />
  </AbsoluteFill>
);

// 64-76: the product line, as the site lists it. One available, two coming. The build-up breaks it apart.
const PRODUCTS: [string, boolean, string][] = [
  ["Sonobolt Mix", true, "Your songs, one continuous DJ set."],
  ["Sonobolt Studio", false, "From an idea to a finished track."],
  ["Sonobolt Visuals", false, "Lyric videos that move with the music."],
];
export const Products: Scene = ({ b, t }) => (
  <AbsoluteFill style={{ backgroundColor: C.ink }}>
    <Slices
      amount={Math.pow(progress(b, 72, 4), 3) * 0.9}
      seed={Math.floor(b * 4)}
    >
      <Hud t={t} />
      <Type
        text="Products"
        b={b}
        at={64}
        size={30}
        weight={500}
        color={C.dim}
        style={at(400, { ...MONO, letterSpacing: "0.04em" })}
      />
      {PRODUCTS.map(([name, live, line], i) => {
        const start = 64 + i * 2;
        if (b < start) return null;
        return (
          <div key={name} style={at(480 + i * 290)}>
            <div
              style={{
                height: 2,
                width: `${SNAP(progress(b, start, 0.25)) * 100}%`,
                backgroundColor: C.lineStrong,
              }}
            />
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                marginTop: 40,
              }}
            >
              <Type text={name} b={b} at={start} size={74} />
              {b >= start + 0.5 ? (
                <div
                  style={{
                    ...BODY,
                    fontSize: 26,
                    fontWeight: 600,
                    height: 54,
                    padding: "0 24px",
                    display: "flex",
                    alignItems: "center",
                    borderRadius: 999,
                    whiteSpace: "nowrap",
                    color: live ? C.ink : C.muted,
                    backgroundColor: live ? C.paper : "transparent",
                    boxShadow: live
                      ? undefined
                      : `inset 0 0 0 2px ${C.lineStrong}`,
                  }}
                >
                  {live ? "Available" : "Coming soon"}
                </div>
              ) : null}
            </div>
            <Type
              text={line}
              b={b}
              at={start + 0.5}
              size={38}
              font="body"
              color={C.muted}
              style={{ marginTop: 22 }}
            />
          </div>
        );
      })}
    </Slices>
  </AbsoluteFill>
);

// 76-88: the full beat lands. Where it comes from, and the owner's claim, set plainly.
export const Claim: Scene = ({ b, t }) => (
  <AbsoluteFill style={{ backgroundColor: C.paper }}>
    <Type
      text={"Made in\nthe UAE."}
      b={b}
      at={76}
      until={82}
      size={150}
      color={C.ink}
      style={at(430)}
    />
    <Type
      text={"A first\nfor the\nregion."}
      b={b}
      at={82}
      size={150}
      color={C.ink}
      style={at(430)}
    />
    <Meter t={t} y={1490} height={250} color={C.ink} />
  </AbsoluteFill>
);

// 88-98: the end card. The bed drops out on beats 94-95: only the mark stays. Beat 96 slams it all back.
export const End: Scene = ({ b, t }) => {
  const words = b < 94 || b >= 96;
  return (
    <AbsoluteFill style={{ backgroundColor: C.ink }}>
      <Lockup b={b} t={t} enterAt={88} symCentreY={600} lettersAt={88.5} />
      {words ? (
        <>
          <Type
            text={"Bring the songs.\nWe’ll play the set."}
            b={b}
            at={90}
            size={60}
            weight={500}
            style={centred(1040)}
          />
          {b >= 92 ? (
            <div
              style={{
                ...centred(1250),
                display: "flex",
                justifyContent: "center",
              }}
            >
              <div
                style={{
                  ...BODY,
                  fontSize: 40,
                  fontWeight: 600,
                  color: C.ink,
                  backgroundColor: C.paper,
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
            at={92.5}
            size={38}
            weight={500}
            color={C.muted}
            style={centred(1400)}
          />
        </>
      ) : null}
    </AbsoluteFill>
  );
};
