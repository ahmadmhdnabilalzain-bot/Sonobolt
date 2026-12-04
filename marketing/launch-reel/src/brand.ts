// Sonobolt identity for the reel: colours from docs/brand/kit/tokens.json (dark theme), the two brand fonts,
// motion easings from docs/brand/kit/motion/MOTION.md, and the logo geometry from docs/brand/kit.
import { continueRender, delayRender, Easing, staticFile } from "remotion";

export const C = {
  ink: "#0B0B0C",
  paper: "#F4F4F2",
  muted: "#A8A8AD",
  dim: "#6E6E74",
  line: "#2E2E32",
  lineStrong: "#7C7C82",
} as const;

// Martian Mono for headlines and numbers (width 75%, as the site sets it), Host Grotesk for body.
export const MONO = {
  fontFamily: "Martian Mono",
  fontStretch: "75%",
  letterSpacing: "-0.02em",
} as const;
export const BODY = { fontFamily: "Host Grotesk" } as const;

export const SNAP = Easing.bezier(0.16, 1, 0.3, 1); // things arriving
export const EXIT = Easing.bezier(0.7, 0, 1, 0.4); // things leaving

// The symbol in its own box (docs/brand/kit/src/symbol.svg): two pieces, the slit between them.
export const SYMBOL = {
  viewBox: "12 0 72 96",
  aspect: 72 / 96,
  top: "M60 0A48 48 0 0 0 12 48L36 44L60 46Z",
  bottom: "M36 96A48 48 0 0 0 84 48L60 52L36 50Z",
};

// The tuned wordmark, letter by letter (docs/brand/kit/motion/logo-reveal.svg), in wordmark units.
// Each letter is a list of [path, x offset]; the b is an o plus its stem.
const O =
  "M175.4 49.9c0-16.1-9.6-26.5-25.9-26.5c-16.3 0-25.9 10.4-25.9 26.5c0 16.1 9.6 26.5 25.9 26.5c16.3 0 25.9-10.4 25.9-26.5zM149.5 32.9c10.7 0 15.1 7 15.1 17c0 10-4.4 17-15.1 17c-10.7 0-15.1-7-15.1-17c0-10 4.4-17 15.1-17z";
export const WORDMARK = {
  viewBox: "76 0 387 76.4",
  aspect: 387 / 76.4,
  letters: [
    [
      [
        "M107.2 40.3h10.6l-.1 -1c-1.4-11.4-10.8-15.9-21.3-15.9c-8.4 0-19.3 3.7-19.3 13.7c0 10.3 10.3 14.5 18.6 16.9c3.6 1.1 12.3 3.7 12.3 8.4c0 3.9-7.1 4.6-9.9 4.6c-5.8 0-9.2-.9-11-6.9l-.2 -.6h-10.6l.1 1c1.7 11.5 11.4 15.8 22 15.8c8.6 0 20-3.7 20-14.1c0-9.9-10.3-14.8-18.5-17.1c-3.6-1.1-12.4-3.5-12.4-8.3c0-3.4 6.6-4 9.1-4c5.6 0 8.9 .9 10.4 6.8z",
        0,
      ],
    ],
    [[O, 0]],
    [
      [
        "M229.2 49.9c0-4.3-.6-8.6-2.2-12.6c-3.6-9.2-11.5-13.9-21.3-13.9c-9.8 0-17.7 4.7-21.3 13.9c-1.6 4-2.2 8.3-2.2 12.6v25.9h10.8v-25.9c0-8.5 2.7-17 12.7-17c9.9 0 12.7 8.5 12.7 17v25.9h10.8z",
        0,
      ],
    ],
    [[O, 112.4]],
    [
      [O, 170.9],
      ["M294.5 0h10.5V49.9H294.5z", 0],
    ],
    [[O, 227.9]],
    [["M409.3 0h10.5v75.8h-10.5z", 0]],
    [["M433.4 75.8h10.6v-42.3h18.9v-9.5h-8.4v-24h-10.5v24h-19v9.5h8.4z", 0]],
  ] as [string, number][][],
};

// Stacked lockup (docs/brand/kit/logo/svg/sonobolt-stacked-*.svg), relative to the wordmark's height.
export const STACK = { symbol: 1.5, gap: 0.42 };

// Fonts are the unmodified variable TTFs from docs/brand/kit/fonts (OFL 1.1), copied in by tools/copy-brand.mjs.
const fontsReady = delayRender("Brand fonts");
Promise.all(
  [
    new FontFace(
      "Martian Mono",
      `url(${staticFile("fonts/MartianMono-Variable.ttf")}) format('truetype')`,
      { weight: "100 800", stretch: "75% 112.5%" },
    ),
    new FontFace(
      "Host Grotesk",
      `url(${staticFile("fonts/HostGrotesk-Variable.ttf")}) format('truetype')`,
      { weight: "300 800" },
    ),
  ].map((f) => f.load().then((loaded) => document.fonts.add(loaded))),
).then(() => continueRender(fontsReady));
