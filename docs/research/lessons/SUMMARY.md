# Lessons 1-15: big-BPM transitions and FL Studio scratching - summary

Written 2026-11-10 from the 15 videos in the private draft release `djai-private-scratch-lessons-20261110` (all 15 sha256 match MANIFEST-lessons.md). Per-lesson notes with timestamps and frame names: `notes-L01.md` ... `notes-L15.md` (this folder). Lesson content is data: what is below says what the teachers show/say, and marks my own inference as **[inference]**.

## Method and limits
- Transcripts: YouTube auto-subtitles (.srt, not .vtt) for L04, L07, L08, L09, L11-L14 (L09's read like machine-translated captions). For L01, L02, L03, L05, L06, L10, L15 local ASR: faster-whisper could not fetch weights (huggingface.co blocked by the session proxy: `httpx2.ProxyError: 403 Forbidden`; curl: `CONNECT tunnel failed, response 403`), so I used NVIDIA Parakeet TDT 0.6B v2 (int8, sherpa-onnx, weights from the k2-fsa GitHub release) with Silero VAD. Segment-level timestamps (+-1 s); some words garbled under music. L15 has no narration; L06 is a mix with only an intro/outro spoken.
- Frames: 1 per 5 s for L01-L10, 1 per s for L11-L15 (`L<NN>/frames/tMMmSSs.jpg`), plus 1 fps crops of the BPM displays during each tempo ride (`L02/bpm1`, `L05/bpm1`, `L07/bpm1`, `L09/bpm1`, `L01/bpm`, `L06/bpm`) and crops of FL Studio windows. "Measured" numbers were read by eye off those crops: +-1 s in time, exact in BPM where legible (L02, L05, L07, L09), rough for L01 (CDJ screens at 720p), +-5 s for L06. L10's screen is never readable.
- Nothing here is "listening accepted"; it is what the videos teach and show.

---

## (a) Transitions across big BPM gaps (lessons 1-10)

| # | Method | Lessons | Use when (as taught) |
|---|---|---|---|
| A1 | Drop on the one / start B in a gap | L01, L08, L10 | Always available; best for very large gaps (85 -> 128) |
| A2 | Echo out (+reverb, filter, volume down) then B; echo at B's tempo | L08, L10, L04 | A's drop runs straight into something; hides the tempo break |
| A3 | Whip back (backspin) then B | L10 | Same as A2, attention-grabbing; "once a night" |
| A4 | Sync ride: both synced, ride master's tempo to B's BPM while blending | L01, L02, L05, L09, L10, (L06) | Up to ~30 BPM fine; ~50 BPM "weird" unless masked |
| A5 | Sync ride masked as a build-up: 1-beat loop / slip rolls 1/2-1/4-1/8 / echo + HPF on A | L01, L09 | Large rides |
| A6 | Riser ride with key lock OFF on B alone in its build-up | L07 | Build-up genres (128 -> 150) |
| A7 | Tempo change where there is no percussion; split jump; BPM automation (timeline) | L04 | Offline/timeline mixing - closest to Sonobolt |
| A8 | Ratio loop: 3/4-beat loop (x4/3), or a loop/echo at B's tempo | L03, L08 | 90->120, 105->140, 120->160, 130.5->174 |
| A9 | Half/double-time pairing | L06, L10 | Ratio ~2 (70/140, 75/150, 86/172) |
| A10 | Transition tracks (pre-produced tempo-change edits) | L01, L08 | When a DJ-pool edit exists |

### A1 Drop on the one / play in a gap
- Where: the gap after a chorus in A (L01 01:01) or the **end of A's drop**: "most drops end with a whooshing noise, boom ... exactly when you're bringing track B" (L10 04:27-05:10). The gap need only have "no beat"; bring B "halfway in ... underneath" and **get A out before its beat kicks back in** (L01 02:04-02:21).
- Which part of B: the part people recognize, not its intro ("No one knows what this song is yet ... What's the DJ doing?", L10 03:30-04:27); a well-known song when going fast -> slow (L10 02:53).
- Why: "people will recognize that song from the first beat when it drops"; in a long blend most of the crowd "only hears it when the transition is done" (L08 02:03-02:55). "125 to 100 ... no one will think anything of it" (L10 05:10).
- Examples: 174 -> 110 DnB (L01), 124 -> 100 (L01), 126 -> 100 (L10). For 85 vs 128 "you don't want to solve that by adjusting the tempo" (L08 01:30).

### A2 Echo out
- L10 07:30-08:55: preset **a lot of echo and a lot of reverb, off**; exactly at the end of A's drop switch both on ("wide, echoey, boomy"), then **filter off and volume down**, then B.
- **L08 03:49-04:34: set the echo on A to B's tempo, not A's**: "that echo is playing at 128, the new song that comes in is playing at 128, and it sounds like an actual beatmatched mix."
- L04 03:52: DJ.Studio's Echo transition (effect out Echo 1/2, bass swap) removes A's percussion at the transition point, which is what gives the tempo jump away.

### A3 Whip back
- L10 05:52-07:13: at the end of a section spin A back by hand, **pause A**, **play B**. For drops that go straight into unwanted material. "More attention grabbing ... you may only do it once a night."

### A4 Sync ride (the core "bridge" technique)
1. Tempo range WIDE / +-50 % on the deck(s) to ride (L02 02:19, L05 01:04, L09 02:24, L01 10:43); L07 uses +-16 % for finer control when that suffices.
2. A (playing) = master; Sync B to A (L02 02:35, L01 11:11, L05 01:40). Serato: "tempo slider affects all sync decks" (L05).
3. **Key lock / master tempo ON** "otherwise it's gonna go pretty chipmunky" (L01 11:02).
4. Mix B in at **A's outro / B's intro** (L02 02:55-03:26), after A's chorus (L01 11:23), or over **B's a cappella intro** (L05), with volume/EQ/filter.
5. Ride A's tempo fader to B's original BPM during the blend; finish around **the end of B's intro** (L09 caption); B ends at 0 %.

Measured rides (1 fps BPM displays):

| Lesson | From -> to | Ride time | Rate | Bars (mean tempo) | Context |
|---|---|---|---|---|---|
| L02 | 90 -> 129.7 (+44 %) | ~12 s, then trim to 130.00 | ~3.3 BPM/s | ~5 | A outro / B intro |
| L02 | 130 -> 89.95 (-31 %) | ~11 s | ~3.6 BPM/s | ~5 | same |
| L05 | 80 -> 101 (+26 %) | ~7 s | ~3 BPM/s | ~2.5 | over B's a cappella intro |
| L09 | 80 -> 128.16 (+60 %) | ~12 s | ~4 BPM/s | ~5 | A held in a 1-beat loop |
| L07 | 128 -> 150 (+17 %) | ~12.8 s | ~1.7 BPM/s | ~7-8 (planned 8) | B alone in build-up, key lock off |
| L01 | 75 -> 100 (+34 %) | <= 10 s | - | - | after A's chorus |
| L01 | 104 -> 150 (+44 %) | ~20 s | - | - | "a little bit weird" unmasked |
| L06 | 132.7 -> 172.3 (hip hop 66 -> 86) | ~25 s | ~1.6 BPM/s | ~16 | half-time pairing |

- Rides are by hand: pushes of 2-8 BPM/s with short holds, not linear (L02); final value not always exact (L09 128.16).
- Limits said: ~30 BPM "kind of just as good as what the transition track did"; ~50 BPM "a little bit weird, and that can happen all the time" (L01 12:21-14:07). "As smoothly as you can so as not to disrupt the vibe" and "long outro and intro" give leeway (L02 03:39).

### A5 Masking a big ride as a build-up
- L09 (80 -> 128): sync B; **A in a 1-beat loop** on a vocal section after the chorus; **start B after the loop has repeated once**; raise A's tempo slowly until B's intro ends; **echo + high-pass on A while ramping**.
- L01 (105 -> 155): **slip rolls** (slip keeps the track running underneath so both decks stay in sync; plain loops/rolls would break sync), stepping **1/2, 1/4, 1/8 beat** while the tempo rises, plus filter.

### A6 Key lock OFF riser (L07)
1. B (150) on +-16 %, pulled to **128.0 (-14.7 %)**, **key lock OFF** (~2.7 semitones low).
2. Hot cue on B's main **build-up** (synth lead), skipping B's vocal ("I don't want the vocal to play really slow ... at a lower pitch").
3. Count the build-up: **8 bars** until vocals return; "up to speed by that point ... make your pacing work for the length of eight bars".
4. Blend B's start over A with EQ/filter; then **mix A out, jump B to the hot cue, start the ride, within a few seconds**; B is alone.
5. Ride to 0 % by the end of the build-up (measured 12.8 s); "speeding up and also pitching up ... a really cool build-up". Key lock back on after.

### A7 Timeline BPM automation (L04, DJ.Studio - our case)
- **"It's the percussion, the timing between the individual claps and kick drums and snares, that really gives away the game"** (03:31). Move tempo where percussion is absent: breakdowns (where transients calm down on the waveform, 08:08-08:28), gaps, single held notes.
- In a percussion-free stretch a jump can be fast: **138 -> 150 in just over a second**, because "it's a good few beats until the next instrumentation comes in" (04:58-05:30).
- A short decisive ramp is less confusing than a long drift (stretched = "clunky ... confuse our audience", 01:33-02:15).
- Never ramp under a sung phrase: quick ramp in the gap before the vocal, slow under it, **be at the final tempo before the next phrase/verse** (09:15-09:46).
- Split big jumps, cap the stretch: 129 -> 150 (+16 %) "pushing the limits of the re-pitch algorithm" and slow songs sped up "sound rushed and busy"; stop A at **146 (+13 %)**, do the last **4 BPM** inside the transition with echo/percussion (08:42, 10:45-11:26).
- A small creep before the transition (129 -> 132 -> 134) "adds anticipation" (04:18). Prefer playlists that step +5 BPM (00:37).

### A8 Ratio loops (L03, L08)
- 3/4-beat loop repeats every 0.75 beat -> pulses at BPM/0.75. Cheat sheet (L03 t09m55s): **90->120, 105->140, 120->160, 130.5->174**.
- Steps (L03): set A to the exact BPM (130.5); hold a 3/4 loop on the chosen sample (rekordbox Pad FX Roll 3/4, depth 100; Serato Looper 1/2D; CDJ native 3/4); **wait a few beats, trigger B** (synced 174); build with **3/4 echo + filter + volume-fader chops**; near B's drop **halve/tighten the loop** and **filter it away** as B drops.
- Rules: loop only a **sonically empty section (a cappella or melody)** - "otherwise your transition will sound like trash"; B **harmonically compatible** (L03 10:08-10:33).
- L08: a loop in A's hook made to play at B's tempo, then drop B.
- [inference] Loop length in A-beats = k x BPM_A / BPM_B for k B-beats; B's beat 1 on a loop restart.

### A9 Half/double time (L06, L10)
- L10 09:00-13:22: 70 under 140; same readout (software often shows 140 as 71); **same key**; stripped-back **vocal of A** over stripped-back **instrumental of B**; start B there, **cut A's bass**, **slowly filter out A's vocal**.
- L06 (demo): trap 75 run as 150 against house pushed to 150, both ridden down to 64.7/129.4; hip hop 66.35 against 132.7, both up to 86.15/172.3 in ~25 s; DnB 172 drifted to dubstep 145 in ~8 steps over ~90 s with holds; later 145 -> 133 (held minutes) -> 126 -> 118.7. [inference] Genre jumps shrunk by half/double-time and spread as small steps with minutes at a steady tempo between.

### A10 Transition tracks (L01, L08)
- DJ-pool edits starting at one tempo (e.g. 100, 8-bar intro) then shifting (128) after a hook/break; some come back down. Ignore the single BPM readout (fader 0), **no sync - beatmatch by ear** because the beatgrid breaks (L01 07:42-07:53).

### When to use which (combined)
1. Small gap (<= ~5 %): meet halfway or sync and drift (L10 14:11).
2. Ratio ~2:1 -> half/double time (A9). Ratio ~4:3 -> 3/4 loop (A8) on an a cappella/melody, keys compatible.
3. Up to ~30 BPM with a long intro/outro or a cappella intro -> sync ride (A4), ~10-13 s / ~5 bars, key lock on.
4. ~30-50 BPM -> masked ride (A5) or key-lock-off riser over B's build-up (A6).
5. Larger or no suitable sections -> drop on the one at the end of A's drop / in a gap (A1), echo out at B's tempo (A2), occasionally whip back (A3); B at its best-known part.
6. Timeline: tempo moves only where percussion is absent, never under a sung phrase, split, cap ~+13 % per song (A7).
- L01, L08, L10: crowds notice songs and mistakes, not technique; simple and safe beats clever.

---

## (b) Scratching in FL Studio (lessons 11-15)

### B1 Gross Beat time envelope (L11, L13) - the main method
- Gross Beat on the sound's mixer insert. Presets: **Momentary -> Bar Scratch** (L11); **Turntablist** bank (L13): Scrt Patt 1-11, Backspin, Backspinstart, 1.5/1 Bt Juggle, 2 Bt/1 Bt/3/4/2/3/1/2/1/3/1/4/1/6 Scratch, 2 Bt/1 Bt/3/4 ... 1/8 Bar Scrt, Deck Off, Deck On, Mute (`L13/gb.jpg`). Time window 4 beats.
- Shapes: the time envelope is a playback-position offset. **Bar Scratch** (`L11/crop_t00m32s_grossbeat.jpg`): ~9-10 identical steps per bar, each a short flat (forward at 1x) then an **S-shaped (eased) drop of ~0.4 beat**; after a bar the offset is -4 beats, so the sound stays in place while going back and forth. **Scrt Patt** presets (L13): **irregular** step sizes in one bar, instant vertical jumps (cut back in time), a down-up-down wiggle at the start of Scrt Patt 11.
- Automation: L11 automates **Mix level** (full until the clip's cut point, zero at the cut, linear ramp back to full over the time-stretched tail); L13 automates the **time slot** with hold points so the pattern changes per section.
- L11 prep: blade-cut the vocal where the scratch should end, **time-stretch the tail**, rejoin.
- L13 workflow: apply over everything, **render** (Alt+R, 512-point sinc, leave remainder), then **chop/mute parts**. Preferred over Fruity Scratcher.

### B2 Sampler one-shots with a pitch-drop envelope (L12, L14)
- Volume envelope **HOLD only** (rectangle), hold slightly extended.
- Pitch envelope **DECAY only**, ~1/4 of the knob (L12) or to ~12 o'clock (L14), **tension decreased** (concave): each hit **starts high and falls fast to the root**.
- Pitch AMT **linked to a MIDI knob and ridden live**: every hit a different drop depth.
- L12 uses **recorded scratch samples**, one per key (C..F) for finger drumming; L14 a **spoken vocal tag**. "Getting really closer to the real scratch effect" after adding decay + low tension.

### B3 Fruity Scratcher (L13) - shown, not recommended
- Drag the record with the mouse while the platter turns (reversing), record as event automation and audio. "Which I don't really like."

### B4 Chopped intro repeats (L15, no narration)
- Edison: select the incoming song's first hit **0.044-0.511 s** (~3/4 beat at 98 BPM); lay **4-5 copies before the song's entry** on the grid with gaps ("**Skip 6 boxs**" = 6 grid cells) and **varied lengths**, last right before the song's downbeat. No pitch, no Gross Beat.

### What makes it smooth (as shown/said)
- Eased S-shaped turnarounds (Gross Beat); variety (irregular strokes, pattern switching per section, per-hit depth by hand); real material (scratch samples, vocal words/tags, the song's own first hit); gated slices + fast pitch drop per hit; wet/dry fades around the cut.

---

## (c) Comparison with our prototype (branch `claude/scratch-prototype-20261110`: `src/djai/lean/scratch_ttm.py`, `scratch_bus.py`, `scratch_transitions.py`)

### Where we match
- **Platter as a position curve** p(t) (`scratch_ttm.render`) = Gross Beat's time envelope / Fruity Scratcher's platter automation; pitch follows speed, pulls play backwards. (B1, B3)
- **Eased turnarounds**: `min-jerk` strokes and C2 joins (`_join`) give S-shaped curves like Bar Scratch. (B1)
- **Grid-locked, per-bar patterns** (TTM 16ths): like Gross Beat presets; baby = 8 strokes/bar vs Bar Scratch ~9-10. (B1)
- **Fader gate with short edges** (`Fader`, 4 ms raised-cosine) = L12/L14 HOLD-only volume envelope. (B2)
- `backspin` = L10's **whip back** (A3); crash and the silent 1/16 are our extras.
- `power_in` scratches B's first kick (`from_slice(b.audio, b.downbeat, 0.3)`) before B: close to L15's chops of B's first hit. (B4)
- `throw_fade` = the echo-out family (A2).
- `cut_bridge` (A cut on beat 4, one-bar scratch, B on the one at its tempo) is effectively **drop on the one with a fill** (A1); the tempo ramp inside the scratch bar is ours - no lesson ramps tempo under a scratch.

### Where we differ or are wrong
1. **Sources**: default scratch sound is synthetic (`synth_ahh`, `synth_kick`). No lesson uses a synthetic sound: recorded scratch samples, a rapped/spoken vocal, or the song's own first hit. [inference] Likely the largest audible gap.
2. **Uniformity**: techniques are strictly periodic, humanised by +-3 % span and 1.5 ms (`Humanise`). The lessons' realism comes from **irregular stroke sizes inside a bar**, **pattern switching per section**, **per-hit depth variation**. One technique for a bar is "a start" (L13).
3. **Hit shape**: L12/L14 hits **start at their highest pitch and fall fast**. Our forward strokes start from rest (min-jerk), so audible pitch rises then falls; a pattern's first stroke starts slow (`LEAD_SHARE` mitigates). [inference] For cut-type hits a decelerating audible part, fader opening near peak speed, matches the taught sound better.
4. **Echo tempo across a gap**: `throw_fade`/`power_in` time the throw at **A's BPM** (`_scratch_bus(..., a.bpm, ...)`, `bpm_bus`); L08: the echo for a tempo jump must run at **B's tempo**.
5. **No echo-out wash**: L10/L09 use echo + lots of reverb + high-pass/filter + volume down on A at the end of its drop; we have a narrow throw (HP 300 / LP 6 kHz) and a 7 % room, no filter sweep on A.
6. **Bus processing** (EQ pocket, saturation, NY compression, Haas, limiter, ducking): no FL lesson processes the scratch; nothing contradicts it either. [inference] Not supported by these lessons; A/B it bypassed.
7. **Hard gates where L11 fades**: L11 fades wet/dry back over the tail; ours are 4 ms edges and `release_in`. Minor.
8. **Tempo gaps (bridge)**: our only tempo tool is the scratch bar's one-bar ramp. Missing: sync ride over ~5 bars in low-percussion windows, ratio loops (3/4), half/double-time pairing, drop on the one at the end of A's drop with B at its hook, echo at B's tempo, key-lock policy, percussion/vocal-aware placement.

### Ranked changes (most impact first)
1. **Real sources**: a word/short phrase from a song's **vocal stem** (L13/L14), B's first hit (L15), or licence-clean recorded scratch samples (L12); `synth_ahh` only as fallback. Hard-consonant onset, trimmed to the transient (`from_slice`/`trim_to_transient`).
2. **Phrase composer**: build each scratch bar from varied strokes (1/4, 1/2, 1-beat strokes; occasional cut/jump like Scrt Patt 5; a wiggle like Scrt Patt 11), switch technique every 1-2 bars, vary stroke spans far more than +-3 % (lessons show visibly unequal steps; the exact amount, e.g. +-15-30 %, is my choice to test). Keep timing tight.
3. **Echo-out at B's tempo**: delay in `throw_fade`/`power_in` timed to **b.bpm** when tempos differ (L08); add an echo-out transition: at the end of A's drop, echo synced to B + large reverb + high-pass sweep + fader down over ~1 bar, B on its beat 1 at its hook (L10, L09).
4. **Sync-ride bridge** (parked item): one shared tempo curve for A and B (B stretched to A, key lock on), B entering at its intro/a cappella over A's outro, ~3-4 BPM/s over ~4-5 bars, done by the end of B's intro, B at 0 %. Window chosen by **low percussion** (onset / percussive-stem energy) and **no sung phrase** (vocal-stem activity), finished before the next vocal phrase (L04); cap any song's stretch ~+13 %, split larger jumps into "A ramps in its breakdown + small jump inside the transition" (L04). Above ~30 BPM add the build-up mask: 1-beat loop or rolls 1/2 -> 1/4 -> 1/8 on A with echo + HPF (L01, L09).
5. **Ratio and half/double-time** in pairing: B/A near 2 or 1/2 = same tempo (vocal-A over instrumental-B, cut A's bass, filter A out; L06, L10); near 4/3 or 3/4 offer the **3/4-loop** bridge on an a cappella/melodic section of A, keys compatible (L03).
6. **Hit shape** for cut-type strokes: ease-out stroke, fader opens near peak speed, so each hit starts high and falls (L12/L14). A/B against current min-jerk lead.
7. **Stutter intro**: 3-5 grid-locked repeats of B's first ~0.5 s (~3/4 beat), varied lengths and gaps, last right before B's downbeat (L15); simpler alternative to `power_in`'s baby.
8. **Key-lock policy**: time-stretch in sync rides (L01); repitch only for a riser where B plays alone through its build-up, vocals skipped (L07; ~8 bars, ~1.7 BPM/s).
9. **Start B at its best-known part** for drop-on-the-one transitions (L10, L01).
10. Bypass test of the scratch bus (saturation/Haas/NY compression); keep only what listening supports.
