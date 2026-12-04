// Version B's world: one mix timeline, drawn from the bed's real envelope, seen through a camera that
// zooms on the beat. The playhead always sits on "now", so the bars passing it are what you hear.
import React from "react";
import { MONO, SNAP, SYMBOL } from "../brand";
import { AudioMap, makeClock } from "../timing";
import mapB from "./audio-map.json";

export const MAP = mapB as AudioMap;
export const clockB = makeClock(MAP, 0);
export const FILE_SEC = 4 * 3600; // the longest mix the site offers

export const L = {
  bg: "#F4F4F2",
  ink: "#0B0B0C",
  muted: "#55555A",
  line: "#D4D4D0",
  lineStrong: "#77777C",
} as const;

const W = 1080;
const H = 1920;
const N = MAP.env.length;
const wrap = (i: number) => ((i % N) + N) % N;

/** Loudest envelope value over [x0, x1) seconds of video time; past the file the bed repeats. */
const amp = (x0: number, x1: number): number => {
  const a = (x0 + clockB.T0) * MAP.hz;
  const z = (x1 + clockB.T0) * MAP.hz;
  if (z - a < 1) {
    const i = Math.floor(a);
    return (
      MAP.env[wrap(i)] + (MAP.env[wrap(i + 1)] - MAP.env[wrap(i)]) * (a - i)
    );
  }
  // ponytail: strided peak over very wide columns (overview zoom), exact up to 400 samples per column
  const stride = Math.max(1, Math.floor((z - a) / 400));
  let m = 0;
  for (let i = Math.floor(a); i < z; i += stride)
    m = Math.max(m, MAP.env[wrap(i)]);
  return m;
};

// Camera keys: [beat, px per second, playhead x, transition beats]. Each zoom snaps in on its beat.
type Key = [number, number, number, number];
const KEYS: Key[] = [
  [0, 1500, 540, 0],
  [8, 420, 540, 0.5],
  [16, 110, 540, 0.5],
  [20, 900 / FILE_SEC, 90, 1],
  [40, 0.22, 140, 0],
  [44, 2, 140, 0.5],
  [48, 24, 140, 0.5],
  [56, 200, 540, 0],
];
export const camera = (b: number) => {
  let i = 0;
  while (i + 1 < KEYS.length && KEYS[i + 1][0] <= b) i++;
  const [kb, P, xp, d] = KEYS[i];
  if (i === 0 || d === 0 || b >= kb + d) return { P, xp };
  const [, P0, x0] = KEYS[i - 1];
  const e = SNAP((b - kb) / d);
  return {
    P: Math.exp(Math.log(P0) + (Math.log(P) - Math.log(P0)) * e),
    xp: x0 + (xp - x0) * e,
  };
};

const TICKS = [
  0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 15, 30, 60, 300, 600, 900, 1800, 3600,
];
const pad = (v: number) => String(Math.floor(v)).padStart(2, "0");
const stamp = (X: number, fine: boolean) =>
  fine
    ? `${pad((X / 60) % 60)}:${pad(X % 60)}.${pad(Math.round((X % 1) * 100) % 100)}`
    : `${pad(X / 3600)}:${pad((X / 60) % 60)}:${pad(X % 60)}`;

export type Region = { from: number; to: number; label: string; live: boolean };

/** The band: waveform columns pinned to timeline time, the ruler under it, cue lines and the playhead. */
export const Timeline: React.FC<{
  t: number;
  b: number;
  y: number;
  height: number;
  ink?: string;
  ground?: string; // the frame behind the band, for text set on ink
  future?: string;
  ruler?: boolean;
  cues?: [number, string][]; // [beat, label]
  regions?: Region[];
  clipScale?: number; // carve the band with the symbol, scaled about the frame centre
  bounded?: boolean; // draw only inside the 4-hour file
}> = ({
  t,
  b,
  y,
  height,
  ink = L.ink,
  ground = L.bg,
  future = L.lineStrong,
  ruler = true,
  cues = [],
  regions = [],
  clipScale,
  bounded = true,
}) => {
  const { P, xp } = camera(b);
  const bar = 6;
  const step = 10;
  const cw = step / P; // seconds per column
  const first = Math.floor((t - xp / P) / cw) - 1;
  const toX = (X: number) => xp + (X - t) * P;
  const tick = TICKS.find((s) => s * P >= 190) ?? 3600;
  const firstTick = Math.ceil((t - xp / P) / tick);
  const regionOf = (X: number) => regions.find((r) => X >= r.from && X < r.to);

  return (
    <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>
      <defs>
        <pattern
          id="b-hatch"
          width={12}
          height={12}
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(45)"
        >
          <rect width={3} height={12} fill={L.lineStrong} />
        </pattern>
        {clipScale ? (
          <clipPath id="b-symbol">
            {[SYMBOL.top, SYMBOL.bottom].map((d) => (
              <path
                key={d}
                d={d}
                transform={`translate(540 960) scale(${clipScale}) translate(-48 -48)`}
              />
            ))}
          </clipPath>
        ) : null}
      </defs>

      {regions.map((r) => {
        const x0 = Math.max(0, toX(r.from));
        const x1 = Math.min(W, toX(r.to));
        if (x1 <= x0) return null;
        return (
          <g key={r.label}>
            <rect
              x={x0}
              y={y - height / 2 - 62}
              width={x1 - x0}
              height={44}
              fill={r.live ? ink : "url(#b-hatch)"}
              stroke={r.live ? "none" : L.lineStrong}
              strokeWidth={2}
            />
            <text
              x={x0 + 14}
              y={y - height / 2 - 31}
              style={{ ...MONO, fontSize: 24, fontWeight: 600 }}
              fill={r.live ? ground : ink}
              paintOrder="stroke"
              stroke={r.live ? "none" : ground}
              strokeWidth={8}
            >
              {r.label}
            </text>
          </g>
        );
      })}

      <g clipPath={clipScale ? "url(#b-symbol)" : undefined}>
        {Array.from({ length: Math.ceil(W / step) + 3 }, (_, k) => {
          const g = first + k;
          const X = g * cw;
          if (bounded && (X + cw < 0 || X > FILE_SEC)) return null;
          const x = toX(X);
          const h = Math.max(4, Math.pow(amp(X, X + cw), 1.4) * height);
          const region = regionOf(X);
          const fill = region
            ? region.live
              ? ink
              : L.line
            : x + bar <= xp
              ? ink
              : future;
          return (
            <rect
              key={g}
              x={x}
              y={y - h / 2}
              width={bar}
              height={h}
              fill={fill}
            />
          );
        })}
      </g>

      {ruler && !clipScale ? (
        <g>
          <rect
            x={0}
            y={y + height / 2 + 24}
            width={W}
            height={2}
            fill={L.line}
          />
          {Array.from({ length: Math.ceil(W / (tick * P)) + 2 }, (_, k) => {
            const X = (firstTick + k) * tick;
            if (X < 0 || X > FILE_SEC) return null;
            const x = toX(X);
            return (
              <g key={X}>
                <rect
                  x={x}
                  y={y + height / 2 + 14}
                  width={2}
                  height={22}
                  fill={future}
                />
                <text
                  x={x + 8}
                  y={y + height / 2 + 64}
                  style={{
                    ...MONO,
                    fontSize: 22,
                    fontWeight: 500,
                    letterSpacing: "0.02em",
                  }}
                  fill={future}
                >
                  {stamp(X, tick < 1)}
                </text>
              </g>
            );
          })}
        </g>
      ) : null}

      {cues.map(([cb, label]) => {
        const x = toX(cb * clockB.BEAT);
        // only the cue being reached: from 4 beats ahead until just after the playhead passes it
        if (clipScale || b < cb - 4 || b > cb + 0.25 || x < -40 || x > W + 40)
          return null;
        return (
          <g key={label}>
            <rect
              x={x - 1}
              y={y - height / 2 - 40}
              width={2}
              height={height + 80}
              fill={ink}
            />
            <rect
              x={x}
              y={y - height / 2 - 82}
              width={120}
              height={40}
              fill={ink}
            />
            <text
              x={x + 12}
              y={y - height / 2 - 53}
              style={{ ...MONO, fontSize: 22, fontWeight: 600 }}
              fill={ground}
            >
              {label}
            </text>
          </g>
        );
      })}

      {clipScale ? null : (
        <g>
          <rect
            x={xp - 1.5}
            y={y - height / 2 - 50}
            width={3}
            height={height + 100}
            fill={ink}
          />
          <path
            d={`M${xp - 14} ${y - height / 2 - 64}h28l-14 16z`}
            fill={ink}
          />
        </g>
      )}
    </svg>
  );
};
