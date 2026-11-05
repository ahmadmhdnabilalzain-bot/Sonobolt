# Sonobolt motion rules

Motion is subtle, quick, hard-edged and on the beat.

| Rule | In practice |
|---|---|
| Subtle | Move only what changed. Nothing moves on its own in a resting screen, apart from playback itself. |
| Quick | 480 ms is the longest anything takes. Most things take 60 to 240 ms. |
| Hard-edged | Things slide, cut or wipe. No blur, glow, bounce, elastic or long fade. |
| On the beat | Every duration is a fraction of one beat: `--motion-beat`, 480 ms at 125 BPM. While a track plays, a screen may set `--motion-beat` to that track's tempo. |

## Durations and easings

Values live in `../tokens.json`. CSS variables are in `../tokens.css`.

| Token | Length | Beat | Use |
|---|---|---|---|
| `--motion-tick` | 60 ms | 1/8 | Press, toggle, colour change |
| `--motion-fast` | 120 ms | 1/4 | Hover, menu open, tab change |
| `--motion-base` | 240 ms | 1/2 | Panel, sheet, screen change |
| `--motion-slow` | 480 ms | 1 | Logo reveal only |
| `--motion-ease-snap` | `cubic-bezier(0.16, 1, 0.3, 1)` | | Things arriving |
| `--motion-ease-exit` | `cubic-bezier(0.7, 0, 1, 0.4)` | | Things leaving |
| `--motion-ease-cut` | `steps(1, end)` | | Instant changes |

Exits are one step shorter than entrances. Animate `transform` and `opacity` only, so page load and scrolling stay smooth.

## Reduced motion

`tokens.css` sets `--motion-beat` to 0 under `prefers-reduced-motion: reduce`, which takes every duration built on it to zero. Screens must still work when nothing moves. Nothing may depend on an animation finishing to become visible.

## Logo reveal

`logo-reveal.svg` is pure SVG and CSS, with no script. Check its size with `tools/check_kit.py`; the limit is 2,000 bytes.

| Time | What happens |
|---|---|
| 0 to 240 ms | The top and bottom pieces of the symbol slide in from opposite sides and stop in place. |
| 240 to 450 ms | The eight letters cut in one at a time, 30 ms apart, with no fade. |
| 480 ms | Finished. It plays once and stays. |

The letters and symbol are in their final position by default. Only the animation moves them away, so with animation off or reduced motion on, the full logo simply shows.

Use it once per visit at most, on a first load or a splash screen. Do not loop it, and do not play it on every page change.

To place it: use `<img src="logo-reveal.svg" alt="Sonobolt">` or paste the SVG inline. Its ground is `#0B0B0C`.
