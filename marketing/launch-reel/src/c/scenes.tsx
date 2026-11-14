// Version C, "Record": the scenes and the devices they share. Dark, slow, a trailer: few words, long holds,
// hard cuts on the downbeats. Every scene is a pure function of the beat `b` and time `t` from the first frame;
// the shared effects read the bed through ClockContext (set in ./Reel.tsx). Copy is the site's (site-v3/src).
import React from "react";
import { AbsoluteFill, interpolateColors } from "remotion";
import { BODY, C, SNAP, STACK, SYMBOL, WORDMARK } from "../brand";
import { MARGIN, Photo, Roll, Type, Wordmark } from "../fx";
import { progress, useClock } from "../timing";

export type SceneProps = { b: number; t: number };
type Scene = React.FC<SceneProps>;

const W = 1080;
const H = 1920;
const centred = (top: number): React.CSSProperties => ({
  position: "absolute",
  left: MARGIN,
  right: MARGIN,
  top,
  textAlign: "center",
});

// The record turns once a bar, and stops with the tape on beats 23-24 (the bed drops out there).
const STOP_AT = 23;
const STOP_BEATS = 1;
/** Turns of the record at beat `b`: 1/4 turn a beat, decelerating to rest over the stop. */
export const turns = (b: number): number => {
  const rate = 0.25;
  if (b < STOP_AT) return b * rate;
  const x = Math.min(1, (b - STOP_AT) / STOP_BEATS);
  return STOP_AT * rate + (rate * STOP_BEATS * (1 - Math.pow(1 - x, 3))) / 3;
};

/** The symbol, upright (the brand never rotates it), as SVG paths in a box of `h` px centred on (cx, cy). */
const SymbolAt: React.FC<{
  cx: number;
  cy: number;
  h: number;
  split?: number;
  slit?: number;
  fill?: string;
}> = ({ cx, cy, h, split = 0, slit = 0, fill = C.paper }) => {
  const s = h / 96;
  return (
    <g transform={`translate(${cx - 48 * s} ${cy - 48 * s}) scale(${s})`}>
      <path
        d={SYMBOL.top}
        fill={fill}
        transform={`translate(0 ${-slit - split / s})`}
      />
      <path
        d={SYMBOL.bottom}
        fill={fill}
        transform={`translate(0 ${slit + split / s})`}
      />
    </g>
  );
};

/**
 * The symbol's seam alone: its two stepped edges as hairlines, parted by `slit` (symbol units). The brand
 * forbids doubling the mark, so the grid repeats this motif, never the symbol itself.
 */
const SeamAt: React.FC<{
  cx: number;
  cy: number;
  h: number;
  slit?: number;
  stroke: string;
}> = ({ cx, cy, h, slit = 0, stroke }) => {
  const s = h / 96;
  return (
    <g
      transform={`translate(${cx - 48 * s} ${cy - 48 * s}) scale(${s})`}
      fill="none"
      stroke={stroke}
      strokeWidth={6}
      strokeLinejoin="miter"
    >
      <polyline
        points="12,48 36,44 60,46"
        transform={`translate(0 ${-2 - slit})`}
      />
      <polyline
        points="36,50 60,52 84,48"
        transform={`translate(0 ${2 + slit})`}
      />
    </g>
  );
};

const RINGS = [
  "Bring the songs · We’ll play the set · ",
  "One continuous DJ mix, made from your music · ",
  "One file, up to 4 hours · It plays straight through · ",
  "AED 99 per hour of mix · Charged per minute · ",
  "Started by a DJ · Made in the UAE · ",
];

/**
 * A record seen from above, made of type: grooves that light up with the bed, rings of the site's lines turning
 * once a bar, the symbol as its label, and a tonearm. `rings` and `arm` let it build in, one ring at a time.
 */
const Record: React.FC<{
  id: string;
  b: number;
  t: number;
  cx: number;
  cy: number;
  r: number;
  rings?: number;
  arm?: boolean;
  text?: boolean;
  label?: boolean;
}> = ({
  id,
  b,
  t,
  cx,
  cy,
  r,
  rings = RINGS.length,
  arm = true,
  text = true,
  label = true,
}) => {
  const { level } = useClock();
  const fs = Math.max(18, r * 0.055);
  const ringR = RINGS.map((_, i) => r * (0.92 - i * 0.12));
  const grooves = Array.from(
    { length: 34 },
    (_, i) => r * (0.34 + (i / 33) * 0.64),
  );
  return (
    <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>
      <defs>
        {ringR.map((rr, i) => (
          <path
            key={i}
            id={`${id}-ring-${i}`}
            d={`M ${cx - rr} ${cy} a ${rr} ${rr} 0 1 1 ${2 * rr} 0 a ${rr} ${rr} 0 1 1 ${-2 * rr} 0`}
          />
        ))}
      </defs>
      <circle
        cx={cx}
        cy={cy}
        r={r}
        fill={C.ink}
        stroke={C.line}
        strokeWidth={2}
      />
      <g transform={`rotate(${turns(b) * 360} ${cx} ${cy})`}>
        {grooves.map((gr, i) => (
          <circle
            key={i}
            cx={cx}
            cy={cy}
            r={gr}
            fill="none"
            strokeWidth={1.5}
            stroke={interpolateColors(
              level(t - (gr / r) * 0.3),
              [0, 0.6, 1],
              [C.line, C.lineStrong, C.paper],
            )}
          />
        ))}
        {text
          ? RINGS.slice(0, rings).map((line, i) => {
              const circ = 2 * Math.PI * ringR[i];
              const reps = Math.max(
                1,
                Math.round(circ / (line.length * fs * 0.62)),
              );
              return (
                <text
                  key={i}
                  style={{
                    fontFamily: "Martian Mono",
                    fontStretch: "75%",
                    fontSize: fs,
                    fontWeight: 500,
                  }}
                  fill={i === 0 ? C.paper : C.muted}
                  dy={fs * 0.35}
                >
                  <textPath
                    href={`#${id}-ring-${i}`}
                    textLength={circ * 0.995}
                    lengthAdjust="spacing"
                  >
                    {line.repeat(reps)}
                  </textPath>
                </text>
              );
            })
          : null}
      </g>
      <circle
        cx={cx}
        cy={cy}
        r={r * 0.24}
        fill={C.ink}
        stroke={C.lineStrong}
        strokeWidth={2}
      />
      {label ? (
        <SymbolAt cx={cx} cy={cy} h={r * 0.3} slit={level(t, "low") * 3} />
      ) : null}
      {arm ? (
        <g stroke={C.paper} strokeWidth={3} fill="none">
          <circle cx={cx + r * 0.98} cy={cy - r * 0.98} r={18} fill={C.ink} />
          <path
            d={`M ${cx + r * 0.98} ${cy - r * 0.98} L ${cx + r * 0.9} ${cy + r * 0.2} L ${cx + r * 0.66} ${cy + r * 0.5}`}
          />
          <rect
            x={cx + r * 0.66 - 14}
            y={cy + r * 0.5 - 22}
            width={28}
            height={44}
            fill={C.paper}
            transform={`rotate(38 ${cx + r * 0.66} ${cy + r * 0.5})`}
          />
        </g>
      ) : null}
    </svg>
  );
};

// 0-8: the record builds from nothing, ring by ring, in the bed's quiet bar; the promise underneath.
export const Open: Scene = ({ b, t }) => (
  <AbsoluteFill style={{ backgroundColor: C.ink }}>
    <Record
      id="open"
      b={b}
      t={t}
      cx={540}
      cy={820}
      r={440}
      rings={Math.min(RINGS.length, Math.floor(b / 0.5) + 1)}
      arm={b >= 2}
    />
    <Type
      text="Bring the songs."
      b={b}
      at={4}
      size={72}
      style={centred(1340)}
    />
    <Type
      text="We’ll play the set."
      b={b}
      at={6}
      size={72}
      color={C.muted}
      style={centred(1430)}
    />
  </AbsoluteFill>
);

/**
 * The symbol's two pieces as one CSS path in frame pixels: `h` tall, centred on (cx, cy), the top piece shifted by
 * (dxTop, -slit) and the bottom by (-dxTop, slit). Written out from SYMBOL's absolute M/A/L commands.
 */
const symbolClip = (
  cx: number,
  cy: number,
  h: number,
  dxTop: number,
  slit: number,
): string => {
  const s = h / 96;
  const X = (v: number, dx: number) => (cx + (v - 48) * s + dx).toFixed(1);
  const Y = (v: number, dy: number) => (cy + (v - 48) * s + dy).toFixed(1);
  const R = (48 * s).toFixed(1);
  const a = dxTop;
  const top = `M${X(60, a)} ${Y(0, -slit)}A${R} ${R} 0 0 0 ${X(12, a)} ${Y(48, -slit)}L${X(36, a)} ${Y(44, -slit)}L${X(60, a)} ${Y(46, -slit)}Z`;
  const bottom = `M${X(36, -a)} ${Y(96, slit)}A${R} ${R} 0 0 0 ${X(84, -a)} ${Y(48, slit)}L${X(60, -a)} ${Y(52, slit)}L${X(36, -a)} ${Y(50, slit)}Z`;
  return `path('${top}${bottom}')`;
};

/** A huge symbol used as a window onto one of the site's photos; its pieces slide in and its slit breathes. */
const Window: React.FC<{
  b: number;
  t: number;
  photo: string;
  since: number;
  enter: number;
}> = ({ b, t, photo, since, enter }) => {
  const { level, BEAT } = useClock();
  const h = 1040;
  const slit = (1 + level(t, "low") * 4) * (h / 96);
  return (
    <AbsoluteFill
      style={{ clipPath: symbolClip(540, 800, h, (1 - enter) * 1300, slit) }}
    >
      <Photo name={photo} age={(b - since) * BEAT} brightness={1} />
    </AbsoluteFill>
  );
};

// 8-16: the bed's first hit opens the window. What you get, in two lines.
export const Inside: Scene = ({ b, t }) => (
  <AbsoluteFill style={{ backgroundColor: C.ink }}>
    {b < 12 ? (
      <Window
        b={b}
        t={t}
        photo="crowd"
        since={8}
        enter={SNAP(progress(b, 8, 0.5))}
      />
    ) : (
      <Window b={b} t={t} photo="speakers" since={12} enter={1} />
    )}
    <Type
      text={"One continuous DJ mix,\nmade from your music."}
      b={b}
      at={8.5}
      until={12}
      size={56}
      weight={500}
      style={centred(1390)}
    />
    <Type
      text={"One file. Up to 4 hours."}
      b={b}
      at={12.5}
      size={56}
      weight={500}
      style={centred(1390)}
    />
  </AbsoluteFill>
);

// 16-24: the record rises like a sun over the price; on beat 23 the bed drops out and the record stops.
export const Price: Scene = ({ b, t }) => (
  <AbsoluteFill style={{ backgroundColor: C.ink }}>
    <Record id="price" b={b} t={t} cx={540} cy={250} r={500} arm={false} />
    <Type
      text="AED"
      b={b}
      at={16}
      size={64}
      weight={500}
      style={{ position: "absolute", left: MARGIN, top: 830 }}
    />
    <Roll
      value="99"
      b={b}
      at={16}
      size={400}
      style={{ position: "absolute", left: MARGIN - 14, top: 900 }}
    />
    <Type
      text="per hour of mix."
      b={b}
      at={18}
      size={64}
      style={{ position: "absolute", left: MARGIN, top: 1310 }}
    />
    <Type
      text="Charged per minute. No subscription."
      b={b}
      at={20}
      size={40}
      font="body"
      color={C.muted}
      style={{ position: "absolute", left: MARGIN, right: MARGIN, top: 1405 }}
    />
  </AbsoluteFill>
);

// 24-28: the silent bar. Where it comes from, and the owner's claim, said quietly.
const LABEL = { cx: 540, cy: 560, h: 120 };
export const Claim: Scene = ({ b }) => (
  <AbsoluteFill style={{ backgroundColor: C.ink }}>
    <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>
      <SymbolAt {...LABEL} />
    </svg>
    <Type
      text="Made in the UAE."
      b={b}
      at={24}
      size={64}
      weight={500}
      color={C.muted}
      style={centred(790)}
    />
    <Type
      text={"A first for\nthe region."}
      b={b}
      at={26}
      size={124}
      style={centred(900)}
    />
  </AbsoluteFill>
);

// 28-32: the drop. The label grows to fill the frame, splits along its slit, and the wordmark cuts in between.
const WM_LOGO = 150;
export const Reveal: Scene = ({ b, t }) => {
  const { level } = useClock();
  const grow = SNAP(progress(b, 28, 0.4));
  const split = SNAP(progress(b, 29, 0.5)) * 360;
  const shown =
    b < 29.25 ? 0 : Math.min(8, Math.floor((b - 29.25) / 0.125) + 1);
  return (
    <AbsoluteFill style={{ backgroundColor: C.ink }}>
      <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>
        <SymbolAt
          cx={540}
          cy={LABEL.cy + (960 - LABEL.cy) * grow}
          h={LABEL.h + (1500 - LABEL.h) * grow}
          split={split}
          slit={level(t, "low") * 1.5}
        />
      </svg>
      <div
        style={{
          position: "absolute",
          left: 540 - (WM_LOGO * WORDMARK.aspect) / 2,
          top: 960 - WM_LOGO / 2,
        }}
      >
        <Wordmark height={WM_LOGO} shown={shown} />
      </div>
    </AbsoluteFill>
  );
};

// 32-40: the frame fills with the symbol's seam; each one opens with the bass, a wave from the centre out. The line-up.
const PRODUCTS: [string, boolean][] = [
  ["Sonobolt Mix", true],
  ["Sonobolt Studio", false],
  ["Sonobolt Visuals", false],
];
export const Lineup: Scene = ({ b, t }) => {
  const { level } = useClock();
  const cols = 5;
  const rows = 9;
  return (
    <AbsoluteFill style={{ backgroundColor: C.ink }}>
      <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>
        {Array.from({ length: cols * rows }, (_, k) => {
          const c = k % cols;
          const r = Math.floor(k / cols);
          const dist = Math.hypot(c - (cols - 1) / 2, r - (rows - 1) / 2);
          if (b < 32 + dist * 0.12) return null;
          const v = level(t - dist * 0.04, "low");
          return (
            <SeamAt
              key={k}
              cx={(c + 0.5) * (W / cols)}
              cy={(r + 0.5) * (H / rows)}
              h={170}
              slit={v * 9}
              stroke={interpolateColors(
                v,
                [0, 0.7, 1],
                [C.line, C.lineStrong, C.paper],
              )}
            />
          );
        })}
      </svg>
      {b >= 34 ? (
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            top: 660,
            height: 600,
            backgroundColor: C.ink,
            borderTop: `2px solid ${C.lineStrong}`,
            borderBottom: `2px solid ${C.lineStrong}`,
          }}
        >
          {PRODUCTS.map(([name, live], i) =>
            b >= 34 + i ? (
              <div
                key={name}
                style={{
                  position: "absolute",
                  left: MARGIN,
                  right: MARGIN,
                  top: 70 + i * 170,
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                }}
              >
                <Type text={name} b={b} at={34 + i} size={72} />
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
              </div>
            ) : null,
          )}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};

// 40-46: the end card, over a vast record turning slowly behind the lockup. The bed falls silent under it.
const WM_END = 170;
const SYM_END = WM_END * STACK.symbol;
export const End: Scene = ({ b, t }) => {
  const shown = b < 40.5 ? 0 : Math.min(8, Math.floor((b - 40.5) / 0.125) + 1);
  const cy = 600;
  return (
    <AbsoluteFill style={{ backgroundColor: C.ink }}>
      <Record
        id="end"
        b={b * 0.25}
        t={t}
        cx={540}
        cy={cy}
        r={720}
        arm={false}
        text={false}
        label={false}
      />
      <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>
        <SymbolAt cx={540} cy={cy} h={SYM_END} slit={0} />
      </svg>
      <div
        style={{
          position: "absolute",
          left: 540 - (WM_END * WORDMARK.aspect) / 2,
          top: cy + SYM_END / 2 + STACK.gap * WM_END,
        }}
      >
        <Wordmark height={WM_END} shown={shown} />
      </div>
      <Type
        text={"Bring the songs.\nWe’ll play the set."}
        b={b}
        at={42}
        size={60}
        weight={500}
        style={centred(1060)}
      />
      {b >= 43 ? (
        <div
          style={{
            ...centred(1270),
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
        at={43.5}
        size={38}
        weight={500}
        color={C.muted}
        style={centred(1400)}
      />
    </AbsoluteFill>
  );
};
