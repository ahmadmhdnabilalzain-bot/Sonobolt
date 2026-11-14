// The reel's visual vocabulary. Everything is hard-edged, as the brand's motion rules ask: words rise from
// behind masks, pieces slide, frames split along the symbol's seam. Nothing fades, blurs or glows.
import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { BODY, C, EXIT, MONO, SNAP, SYMBOL, WORDMARK } from "./brand";
import { progress, useClock } from "./timing";

const W = 1080;
const H = 1920;
export const MARGIN = 90; // keeps type inside Instagram's side safe area

/** Deterministic noise in [0, 1) from a list of numbers. */
export const rand = (...keys: number[]): number => {
  let h = 2166136261;
  for (const k of keys) h = Math.imul(h ^ Math.floor(k * 997), 16777619);
  return ((h >>> 0) % 100000) / 100000;
};

const RISE_SEC = 0.48; // the brand's longest move (MOTION.md: 480 ms, the logo reveal)
const STAGGER_SEC = 0.07; // each word starts this long after the one before
const LEAVE_SEC = 0.26; // exits are shorter than entrances
const LEAVE_STAGGER_SEC = 0.025;

/**
 * Type that rises into place word by word from behind a mask, starting at beat `at`, and, when `until` is set,
 * slides up out of its mask just before that beat. Each word is its own masked slot, so lines can wrap freely.
 * Hard-edged: it slides, nothing fades or blurs (MOTION.md).
 */
export const Type: React.FC<{
  text: string;
  b: number;
  at: number;
  until?: number;
  size: number;
  font?: "mono" | "body";
  weight?: number;
  color?: string;
  style?: React.CSSProperties;
}> = ({
  text,
  b,
  at,
  until,
  size,
  font = "mono",
  weight,
  color = C.paper,
  style,
}) => {
  const { BEAT } = useClock();
  if (b < at || (until !== undefined && b >= until)) return null;
  const mono = font === "mono";
  const since = (b - at) * BEAT; // seconds since the cue
  const left = until === undefined ? Infinity : (until - b) * BEAT; // seconds before the exit cue
  let n = 0;
  const offset = (i: number) => {
    const rise = SNAP(
      Math.min(1, Math.max(0, (since - i * STAGGER_SEC) / RISE_SEC)),
    );
    const leave = EXIT(
      Math.min(
        1,
        Math.max(0, (LEAVE_SEC + i * LEAVE_STAGGER_SEC - left) / LEAVE_SEC),
      ),
    );
    return (1 - rise) * 110 - leave * 110; // percent of the word's own height
  };
  return (
    <div
      style={{
        ...(mono ? MONO : BODY),
        fontSize: size,
        fontWeight: weight ?? (mono ? 600 : 400),
        lineHeight: mono ? 1.08 : 1.3,
        color,
        ...style,
      }}
    >
      {text.split("\n").map((line, li) => (
        <div key={li}>
          {line.split(" ").map((word, wi) => (
            <React.Fragment key={wi}>
              {wi > 0 ? " " : null}
              <span
                style={{
                  display: "inline-block",
                  overflow: "hidden",
                  verticalAlign: "top",
                  paddingBottom: "0.16em",
                  marginBottom: "-0.16em",
                }}
              >
                <span
                  style={{
                    display: "inline-block",
                    whiteSpace: "nowrap",
                    translate: `0 ${offset(n++)}%`,
                  }}
                >
                  {word}
                </span>
              </span>
            </React.Fragment>
          ))}
        </div>
      ))}
    </div>
  );
};

/** Horizontal glitch: the frame is cut into bands that jump sideways. `amount` 0..1; `seed` changes the cut. */
export const Slices: React.FC<{
  amount: number;
  seed: number;
  children: React.ReactNode;
}> = ({ amount, seed, children }) => {
  if (amount <= 0.002) return <AbsoluteFill>{children}</AbsoluteFill>;
  const cuts = [
    0,
    ...Array.from({ length: 8 }, (_, i) => rand(seed, i) * 100).sort(
      (a, z) => a - z,
    ),
    100,
  ];
  return (
    <AbsoluteFill>
      {cuts.slice(1).map((bottom, i) => (
        <AbsoluteFill
          key={i}
          style={{
            clipPath: `inset(${cuts[i]}% 0 ${100 - bottom}% 0)`,
            translate: `${(rand(seed, i, 7) - 0.5) * 2 * amount * 110}px 0`,
          }}
        >
          {children}
        </AbsoluteFill>
      ))}
    </AbsoluteFill>
  );
};

/** A full-bleed photo from the site's licensed set, graded to pure monochrome, creeping in over its life. */
export const Photo: React.FC<{
  name: string;
  age: number;
  brightness?: number;
}> = ({ name, age, brightness = 0.4 }) => (
  <AbsoluteFill style={{ overflow: "hidden", backgroundColor: C.ink }}>
    <Img
      src={staticFile(`photos/${name}.webp`)}
      style={{
        width: "100%",
        height: "100%",
        objectFit: "cover",
        filter: `grayscale(1) contrast(1.3) brightness(${brightness})`,
        scale: String(1.06 + age * 0.025),
      }}
    />
  </AbsoluteFill>
);

/** The symbol. `enter` 0..1 slides the two pieces in from opposite sides; `slit` opens the seam (symbol units). */
export const Symbol: React.FC<{
  height: number;
  enter?: number;
  slit?: number;
  color?: string;
}> = ({ height, enter = 1, slit = 0, color = C.paper }) => {
  const off = (1 - enter) * 260;
  return (
    <svg
      viewBox={SYMBOL.viewBox}
      height={height}
      width={height * SYMBOL.aspect}
      style={{ overflow: "visible", display: "block" }}
    >
      <path
        d={SYMBOL.top}
        fill={color}
        transform={`translate(${off} ${-slit})`}
      />
      <path
        d={SYMBOL.bottom}
        fill={color}
        transform={`translate(${-off} ${slit})`}
      />
    </svg>
  );
};

/** The wordmark with its first `shown` letters. */
export const Wordmark: React.FC<{
  height: number;
  shown?: number;
  color?: string;
}> = ({ height, shown = 8, color = C.paper }) => (
  <svg
    viewBox={WORDMARK.viewBox}
    height={height}
    width={height * WORDMARK.aspect}
    style={{ display: "block" }}
  >
    {WORDMARK.letters
      .slice(0, shown)
      .map((parts, i) =>
        parts.map(([d, x], j) => (
          <path
            key={`${i}-${j}`}
            d={d}
            transform={`translate(${x} 0)`}
            fill={color}
          />
        )),
      )}
  </svg>
);

/**
 * The music's own waveform, scrolling past a playhead in the middle of the frame: what has played is solid,
 * what is coming is grey. Columns are pinned to time, so the picture moves with the song, not with the frame.
 */
export const Scroll: React.FC<{
  t: number;
  y: number;
  height: number;
  pxPerSec?: number;
  past?: string;
  future?: string;
  bar?: number;
  gap?: number;
  playhead?: boolean;
}> = ({
  t,
  y,
  height,
  pxPerSec = 280,
  past = C.paper,
  future = C.lineStrong,
  bar = 4,
  gap = 3,
  playhead = true,
}) => {
  const { peak } = useClock();
  const step = bar + gap;
  const first = Math.floor((t * pxPerSec - W / 2) / step) - 1;
  const cols = Math.ceil(W / step) + 3;
  return (
    <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>
      {Array.from({ length: cols }, (_, k) => {
        const g = first + k;
        const x = g * step - t * pxPerSec + W / 2;
        const from = (g * step) / pxPerSec;
        const h = Math.max(
          3,
          Math.pow(peak(from, from + step / pxPerSec), 1.4) * height,
        );
        return (
          <rect
            key={g}
            x={x}
            y={y - h / 2}
            width={bar}
            height={h}
            fill={x + bar <= W / 2 ? past : future}
          />
        );
      })}
      {playhead ? (
        <rect
          x={W / 2 - 1.5}
          y={y - height / 2 - 40}
          width={3}
          height={height + 80}
          fill={C.paper}
        />
      ) : null}
    </svg>
  );
};

/** A wall of level bars, newest in the middle, older towards both edges: the last half second, mirrored. */
export const Meter: React.FC<{
  t: number;
  y: number;
  height: number;
  color: string;
  count?: number;
}> = ({ t, y, height, color, count = 37 }) => {
  const { level } = useClock();
  const span = W - 2 * MARGIN;
  const w = span / count;
  return (
    <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>
      {Array.from({ length: count }, (_, i) => {
        const age = Math.abs(i - (count - 1) / 2) * 0.03;
        const h = Math.max(4, Math.pow(level(t - age), 1.3) * height);
        return (
          <rect
            key={i}
            x={MARGIN + i * w + w * 0.2}
            y={y - h}
            width={w * 0.6}
            height={h}
            fill={color}
          />
        );
      })}
    </svg>
  );
};

/** Instrument readout at the top: running timecode and the bed's tempo. */
export const Hud: React.FC<{ t: number; color?: string }> = ({
  t,
  color = C.dim,
}) => {
  const s = Math.floor(t);
  const { BPM } = useClock();
  const ff = Math.floor((t - s) * 30);
  const pad = (v: number) => String(v).padStart(2, "0");
  const style: React.CSSProperties = {
    ...MONO,
    letterSpacing: "0.04em",
    fontSize: 26,
    fontWeight: 500,
    color,
    position: "absolute",
    top: 210,
  };
  return (
    <>
      <div
        style={{ ...style, left: MARGIN }}
      >{`00:00:${pad(s)}:${pad(ff)}`}</div>
      <div style={{ ...style, right: MARGIN }}>{`${BPM.toFixed(1)} BPM`}</div>
    </>
  );
};

/** Digits that roll into place one column after another, like an odometer settling. */
export const Roll: React.FC<{
  value: string;
  b: number;
  at: number;
  size: number;
  color?: string;
  style?: React.CSSProperties;
}> = ({ value, b, at, size, color = C.paper, style }) => (
  <div
    style={{
      ...MONO,
      fontSize: size,
      fontWeight: 600,
      lineHeight: `${size}px`,
      color,
      display: "flex",
      ...style,
    }}
  >
    {[...value].map((ch, i) => {
      const digit = Number.parseInt(ch, 10);
      if (Number.isNaN(digit)) return <span key={i}>{ch}</span>;
      const pos = (1 - SNAP(progress(b, at + i * 0.25, 0.75))) * 10 * (2 + i); // rows still to travel
      return (
        <span
          key={i}
          style={{
            position: "relative",
            height: size,
            overflow: "hidden",
            display: "inline-block",
          }}
        >
          <span style={{ visibility: "hidden" }}>0</span>
          <span
            style={{
              position: "absolute",
              left: 0,
              top: 0,
              translate: `0 ${-(pos % 10) * size}px`,
            }}
          >
            {Array.from({ length: 11 }, (_, k) => (
              <div key={k} style={{ height: size }}>
                {(digit + k) % 10}
              </div>
            ))}
          </span>
        </span>
      );
    })}
  </div>
);

/**
 * The bolt cut: the outgoing frame splits along a stepped seam like the symbol's, and its two halves leave
 * in opposite directions, uncovering the next scene. `p` 0..1 is the raw progress; exit easing is applied here.
 */
export const BoltOut: React.FC<{ p: number; children: React.ReactNode }> = ({
  p,
  children,
}) => {
  if (p <= 0) return <AbsoluteFill>{children}</AbsoluteFill>;
  const dx = EXIT(p) * W * 1.05;
  return (
    <AbsoluteFill>
      <AbsoluteFill
        style={{
          clipPath:
            "polygon(0 0, 100% 0, 100% 51.5%, 45% 51.5%, 45% 48.5%, 0 48.5%)",
          translate: `${-dx}px 0`,
        }}
      >
        {children}
      </AbsoluteFill>
      <AbsoluteFill
        style={{
          clipPath:
            "polygon(0 48.5%, 45% 48.5%, 45% 51.5%, 100% 51.5%, 100% 100%, 0 100%)",
          translate: `${dx}px 0`,
        }}
      >
        {children}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
