# Sonobolt launch Reel

The Instagram launch video (DJAI-314): 1080 x 1920, 30 fps (DJAI-315), about 42.2 s, H.264 with AAC audio. Built in Remotion from the brand kit and the live site's copy. No voiceover.

## Three versions (DJAI-314, DJAI-316)

| Composition | Idea | Bed | Length | Render |
|---|---|---|---|---|
| `SonoboltLaunch` (A, the launch post) | Kinetic posters on black: places, the drop reveals the mark, the bolt cut, the bed's waveform | music-2, 139.4 BPM, re-edited bar by bar into `bed-a.wav` (`tools/build_bed.py`) | 42.2 s | `npm run render` |
| `SonoboltLaunchB` (B, "Timeline") | Light ground. One continuous camera along a mix timeline drawn from the bed; every line is a cue marker; the waveform is carved into the symbol | music-1, 143.4 BPM, from bar 0 | 30.1 s | `npm run render:b` |
| `SonoboltLaunchC` (C, "Record") | Dark trailer pacing. A record made of type turning once a bar, photos through the symbol as a window, a tape-stop into the reveal, a pulsing grid of the symbol's seam | music-3, 89 BPM, from bar 14 | 31.0 s | `npm run render:c` |

Each version has its own beat clock (`makeClock` in `src/timing.ts`) provided through `ClockContext`, so the shared effects in `src/fx.tsx` follow whichever bed is playing. Version code lives in `src/b/` and `src/c/`. The C grid repeats the seam motif, not the symbol, because the brand guide forbids doubling the mark.

## Build it

```
npm install
# put the bed and the effects in public/audio/ (URLs and checksums in AUDIO-SOURCES.md)
npm run render        # copies fonts and photos in, then writes out/sonobolt-launch-reel.mp4
npm run dev           # Remotion Studio
```

`npm run render` uses `--concurrency=2` so a small laptop stays cool. To re-cut to a different bed, run `py -I tools/analyse_audio.py public/audio/<file> --write` (needs numpy and a full FFmpeg build on PATH or in `$FFMPEG`) and move the beats in `src/Reel.tsx` and `src/scenes.tsx` to its arrangement.

## What is in Git and what is not

| In Git | Not in Git (AGENTS.md) |
|---|---|
| `src/`, `tools/`, `src/audio-map.json` (numbers only: tempo, beat grid, envelopes) | `public/audio/` (music and effects), `public/fonts/` and `public/photos/` (copied from the repo by `npm run assets`), `out/` (renders) |

## The cut

Every cue is a beat of the bed (139.4 BPM, "Dark Trap Lazy Beat Instrumental"). For version A the bed is re-edited from whole bars (`tools/build_bed.py`, 3 ms crossfades on the downbeats) so the frames a slower reader could miss hold about a second longer (DJAI-318): an extra intro bar, an extra quiet bar under the file length, the price hit twice, one more bar of the full beat for the claim. Run `py -I tools/build_bed.py` once before rendering A.

| Beats | Scene | Copy | Source of the words |
|---|---|---|---|
| 0-20 | Hook: monochrome photos, the bed's waveform, glitch into a seam of light | The villa. The rooftop. The desert camp. / Nobody at the decks. / Somebody always has the phone. / Put the phone down. | `docs/brand/copy/v3/VOICE.md` (places as nouns, the held phone joke), site "Put the phone down." |
| 20-32 | Logo: the symbol's two pieces slam together on the drop, settle into the stacked lockup, letters cut in; the slit opens with the bass | Now playing. | Brand reveal (`docs/brand/kit/motion/MOTION.md`), scaled up |
| 32-40 | Songs arrive as strips, one per eighth note, and pull into one | Bring the songs. | Site hero |
| 40-56 | One continuous waveform: the bed itself, scrolling past a playhead | We'll play the set. One continuous DJ mix, made from your music. / One file. Up to 4 hours. It plays straight through. | Site hero and home (`MAX_HOURS` = 4) |
| 56-64 | Price on the light ground, digits roll in | AED 99 per hour of mix. Charged per minute. No subscription. | `site-v3/src/limits.js`, pricing and terms |
| 64-76 | The product line, breaking apart on the build | Sonobolt Mix (Available), Sonobolt Studio, Sonobolt Visuals (Coming soon) | `site-v3/src/chrome.mjs` |
| 76-88 | The full beat lands | Made in the UAE. / A first for the region. | Operator address in `site-v3/src/seo.mjs`; the first is the owner's claim (DJAI-272, DJAI-314) |
| 88-98 | End card; the bed drops out and only the mark stays, then the slam | Bring the songs. We'll play the set. / Start a mix / sonobolt.com | Site hero, CTA and domain |

Effects, all hard-edged as the motion rules ask: words rise one by one from behind a mask and slide out the same way (DJAI-318; the logo keeps the brand reveal, letters cut in 30 ms apart), the bolt cut (the frame splits along a stepped seam like the symbol's and the halves leave in opposite directions), horizontal glitch slices, odometer digits, white flashes on the drop and the slam. Audio-reactive parts read the bed's measured envelopes: the scrolling waveform, the level wall, the slit, the small meter. Nothing describes how a mix is made (DJAI-272), and no third-party logo appears (DJAI-278).

## Licences

| What | Licence | Record |
|---|---|---|
| Music bed and sound effects | Pixabay Content License (music), CC0 1.0 (effects): commercial social use, no attribution | `AUDIO-SOURCES.md` |
| Photos (speakers, crowd, vinyl, console) | Unsplash License | `site-v3/assets/photos/CREDITS.md` |
| Martian Mono, Host Grotesk | SIL OFL 1.1 | `docs/brand/kit/fonts/` |
| Remotion | Free licence for companies of up to 3 people (Quotesdone Technologies has one founder). A company licence is needed if the team grows past 3 | https://www.remotion.dev/docs/license |

## Limits

- Nobody has listened to the bed or the effects: no one in the build can hear. Vocal-free status rests on the track's title, tags and description, and the cut rests on measured beats and envelopes.
- The beat grid is estimated (numpy, no librosa). It sits within 18 ms of the drop transients that were checked, and was not checked by ear.
- The effects are Freesound's 128 kbps previews, not the original WAVs, and the bed is Pixabay's 256 kbps MP3.
- Automated matching on a platform can still flag licensed music; keep the track page as proof of licence.
- English only. The brand has no Arabic typeface yet (`docs/brand/kit/README.md`).
