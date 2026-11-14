# L02 - How to use SYNC to transition HUGE BPM Differences

- Channel: DJ Carlo (Carlo Atendido). Length 7:19. https://youtu.be/Ms_WPVv2H_E (2019-04-19)
- Sources: local ASR transcript `L02/transcript.txt` (YouTube subtitles were not served; Parakeet TDT 0.6B v2 int8 via sherpa-onnx, segment-level timestamps); frames every 5 s `L02/frames/`; BPM readouts 1 fps `L02/bpm1/s_NN.jpg` (frame NN = 233 + NN - 1 s), tiled in `L02/bpm1tile.jpg`; overview `L02/sheet1.jpg`.
- Gear: Pioneer DDJ-400, rekordbox dj. Songs: "Let Me Blow Ya Mind (Extended Edit)" 90.00 BPM, "Le Freak (Extended Edit)" 130.00 BPM (deck headers, t02m25s).

## Technique: "sync transition" - mix the outro/intro while riding the master's tempo fader to the next song's BPM
Steps (01:39-03:39 and on-screen captions "STEP 1..3"):
1. Load both songs; set the **tempo range of both decks to WIDE** (rekordbox: click the range field) (02:19). WIDE = +-100 % in rekordbox (the master reaches +44.1 % on screen, beyond +-16 %).
2. Make the playing song (A) **Master** and press **Sync** on the incoming song (B). B now follows whatever A's tempo does (02:35-02:45). On screen B drops from 130 to 90.00 when synced (t03m30s).
3. Wait for A's **outro**; both songs have a cue point at their outro/intro sections (02:55-03:03). B's volume fader is fully down, B armed.
4. At the mix-in point: start B, align it, and **slowly mix it in (volume up, EQ)** while **moving A's tempo fader toward B's original BPM** (03:26). Caption (t04m00s): "Gradually bring the tempo fader of the master deck closer to the next song's base BPM, and at the same time mix and transition to the next song."
5. High to low: same principle (04:16; caption t04m25s "from a 130 BPM song to a 90 BPM song").

## Measured from the screen (1 fps BPM readouts)
- **90 -> 130 (+44 %)**: both decks at 90.00 until about 3:59; then 94.65, 96.26, 101.27, 106.82, 109.33, 113.09, 113.09, 121.13, 124.9, 125.6, 128.29 and 129.54 at 4:11; 129.72 (+44.1 %) at 4:12; fine-tuned to 129.90 then **130.00 with the pitch at 0.0 %** by about 4:24 (A's fader returned to 0 after A has gone). So the main ramp took **about 12 s** (about 3.3 BPM/s, about 20 beats = 5 bars at the mean tempo), plus a slow last-1 % trim.
- **130 -> 90 (-31 %)**: 130.00 until about 4:39, then 124.3, 124.05, 119.67, 117.08, 114.50, 111.13, 110.88, 108.54, 104.42, 101.83, 96.91, 92.79, 91.76 and **89.95 (-30.8 %)** at about 4:50: about **11 s** (about 3.6 BPM/s, about 5 bars).
- The ramp is not perfectly linear: it moves in pushes of 2-8 BPM per second with short holds (fader moved by hand); the demo audio stays beat-locked because B is synced.

## What makes it good or bad (as said)
- "When you adjust the tempo fader, do it **as smoothly as you can** so as not to disrupt the vibe of the dance floor." (03:39)
- "Having a **long outro and intro** for both songs is ideal to give you more leeway to mix and transition." (03:39)
- "This transition can't happen unless you set the deck you want to transition [from] as master" (caption t04m40s).
- Manual beatmatching should still be learned; Sync is a tool, not a crutch (00:49).
