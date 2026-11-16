# Bridge beat v1 - design (DJAI-235, DJAI-285)

Written 10 Nov 2026 before any code, from the owner's spec (DJAI-235/285 in the ledger) and lessons L01-L10
(`research/lessons/SUMMARY.md`, `notes-L01..L10.md`). Lesson content is data. Values marked **choice** are mine,
not taught; values marked **measured** are read off the lessons' BPM displays.

## What the owner asked for
* Gap above 10 BPM (the engine's blend limit, DJAI-053): an instrumental beat carries the tempo jump, blended with
  both songs, scratches on top "to make it lively and smooth" (DJAI-285).
* His frame (DJAI-235): the beat blends in on A's second chorus; when the chorus ends, 16 bars of beat; bars 1-8 the
  tempo rises with scratches on top; bars 9-16 B's intro blends in, so B's vocal starts as bar 16 ends.
* His bars for this round: no hard jump the ear notices; ride rate within the lessons (~1.6-4 BPM/s); key lock (no
  chipmunk); A's filter sweep / echo-out prepare the ear (DJAI-284); B's recognizable part on the 1; scratches audible
  (he could not hear quiet ones) but not harsh; no clicks, no clipping, mono-safe lows.
* Licence: the beat is built from the two songs' own drum hits (their drums stems), so no third-party sample enters
  the mix. CC0 loops (Freesound Bronxio pack 12756) are a second source only; Looperman never.

## Method per BPM gap

`g` = |BPM_B - BPM_A| after the engine's half/double-time relation (`mix.tempo.join_relation`); `r` = BPM_B / BPM_A.

| Gap / relation | Taught method (lessons) | Bridge beat | Ride | What masks / prepares |
|---|---|---|---|---|
| g <= 10 | normal blend, meet halfway (L10 s5; DJAI-053) | no | engine's 16-bar ramps | - |
| r within 3 % of 2 or 1/2 | A9 half/double-time pairing (L06, L10): play the slow song in the fast song's frame | only if the residual gap > 10 | residual only | cut A's bass, filter A's vocal out (L10) |
| 10 < g <= 20 | A4 sync ride (L02, L05, L09, L10): ride over a few bars during A outro / B intro, key lock on | yes | 3-4 bars, smoothstep, mean 1.6-2.7, peak <= 4 BPM/s | A's HPF sweep over its last 2 bars (L09, L10), A2 echo-out of A's last beat with the echo taps on the ridden grid (L08: echo at the new tempo) |
| 20 < g <= 35 | A4 + A5 masked ride (L01 rolls, L09 1-beat loop + echo + HPF) | yes | 5-7 bars, same rate bounds | as above, plus A held as a 1-beat loop of its vocal+melody stems (L03: loop only an a cappella / melody), rolls 1 -> 1/2 beat in its last bar (L01), HPF rising, fading out by the ride's end |
| r within 1.5 % of 4/3 or 3/4 | A8 ratio loop (L03 cheat sheet 90->120, 98->130.7): a 3/4-beat loop of A plays at B's tempo with no ride | optional | none | 3/4 echo + filter (L03). **Not built in v1**: named here so the planner can pick it later |
| 35 < g <= 50 | A5 masked ride; A7 split jump (L04: cap a song's stretch ~13 %, do the rest inside the transition) | only if a ride of <= 8 bars keeps peak <= 4 BPM/s | at ~125 BPM 8 bars is ~15 s: 40 BPM peaks at ~4, 50 BPM at ~5 | if no ride fits, the planner falls to the next row (`choose_method` checks it); L01: ~50 BPM "a little bit weird" unmasked |
| g > 50 | A1 drop on the one / A2 echo-out at B's tempo (L08: "you don't want to solve that by adjusting the tempo") | no ride | - | echo at B's tempo, B at its best-known part |

Selection is `bridge_beat.choose_method(a_bpm, b_bpm)`; v1 builds the 10-35 BPM rows (the two demo pairs).

## The bridge (10 < g <= 35), counted in the owner's bars

```
bars -4..-1  A's chorus end at A's tempo. Beat (A's own hits, A's pattern) comes up under A: hats from -4, snare
             from -2, kick from -1. A's high-pass sweeps 30 Hz -> 400 Hz over -2..0 (the filter sweep). One low end:
             A's lows are going as the beat's kick comes in.
bar 0 (= owner's bar 1)  A stops on the 1 (10 ms fade). A's last beat (vocal+melody stems) goes into the echo whose
             taps sit on the ridden grid (+ a large reverb); for g > 20 also the 1-beat loop riser (A5).
bars 0..R-1  The ride: the beat alone (+ A's echo/loop tail) with tempo on a smoothstep from A to B; scratches on top.
             The groove morphs voice by voice: hats cross-fade to B's hats and pattern over ride bar 1, snare
             switches to B's on the ride's middle downbeat, kick on its last downbeat.
bars R..7    Hold at B's tempo, B's pattern; scratches continue.
bars 8..15   B's intro (its own audio, never stretched) comes in on its own grid, lows cut (200 Hz HPF) until the 1,
             faded up over 2 bars. The beat keeps the floor. Scratches: none over bars 8-13 (B's intro speaks),
             the cue-drop build in bars 14-15 (quarters, then beats and "ands"), silent >= 20 ms before the 1.
bar 16 (the 1) B's vocal bar: B's lows in, beat's kick and snare out on the 1, its hats decay over one bar.
```

* Ride length R (choice within the lessons): the smallest R in 2..8 bars whose smoothstep ride has a mean rate
  <= 2.7 BPM/s and a peak <= 4.0 BPM/s; if the mean then falls under 1.6 BPM/s the ride is shortened. Lessons:
  L02 3.3-3.6, L05 3, L09 4, L07 1.7, L06 1.6 BPM/s means over ~5 bars (measured); L02's hand pushes reach
  2-8 BPM/s per second, smoothstep is smoother than a hand.
* Key lock: no song is resampled. A plays at its own tempo up to bar 0, B at its own from bar 8; only the beat
  rides, and its hits are placed on the tempo map, never pitch-shifted. A's loop repeats are re-triggered and cut
  at the next beat (a roll), never resampled. So nothing chipmunks (L01 11:02). A6 (key lock off riser, L07) is
  not used.
* Beat source: each song's drums stem (the engine's BS-Roformer 4-stem, CPU) over the bars the bridge touches;
  kick = attacks of 30-150 Hz (scratch_kick's detector; cleanest hit or aligned average), snare = attacks of
  1-5 kHz not on a kick, hats = attacks above 7 kHz; pattern = per 16th step, the share of bars with that voice's
  hit (kept at >= 50 %); a song whose stem gives no usable voice falls back to a fixed pattern with the OTHER song's
  hit (reported, never a third-party sample).
* Levels (choice): A and B at -14 LUFS (engine target); beat alone in the ride at A's level -3 LU (a drums-only
  layer at the same LUFS as a full mix sounds too big); scratches on B's kick, fitted to -1 LU K-weighted against the
  music under them (inside the scratch judge's provisional -5..+5 LU window after "I didn't hear any scratch" at
  <= -7 LU, DJAI-283), with a tempo-synced echo and short reverb; lows of every bridge layer mono. One static master
  gain down so true peak <= -1 dBTP; no limiter.
* Scratches: the scratch-prototype's renderer (`scratch_ttm.render`, real stroke motion: the record's speed sweeps,
  pitch follows) on B's isolated kick (DJAI-282), placed per bar on the tempo map with that bar's start and end
  tempo. Strokes sit on the off-beat 8ths during the ride (between the beat's kicks: no low-end clash), the cue-drop
  build before the 1. `bridge_beat.ScratchFn` is the interface the other agent's reusable function plugs into;
  until it lands, `default_scratch` implements it.

## Judge (strict gate before anything reaches the owner)
`ears/bridge_judge.py`, in the scratch judge's style (per-rule measured values, blocking / advisory, PASS / FAIL,
"not_checked" fails in strict mode):

| Rule | What it measures | Threshold |
|---|---|---|
| BR1 ride rate | tempo from the beat stem's own attacks, per beat; rate = d(BPM)/dt over 2 beats | mean 1.6-4.0, peak <= 4.5 BPM/s (4.0 + detector tolerance) |
| BR2 beat continuity | every planned hit found in the beat stem (within 6 ms); no inter-attack gap > 1 beat; no flam between beat and songs (low band and snare band attacks 8-40 ms apart) | 0 missing, 0 gaps, 0 flams |
| BR3 tempo ends | beat tempo at the lay-in = A's, at the landing = B's; beat on A's grid in the lay-in and on B's in bars 8-15 | +-0.3 %, median <= 10 ms |
| BR4 B on the 1 | B's first kick in its low band within 15 ms of the 1; B's first vocal onset within one beat of the 1; beat's kick/snare silent after the 1 | as stated |
| BR5 A prepared | A's low band in the bar before bar 0 >= 12 dB under its level 4 bars earlier (filter sweep); A's echo present in the ride's first bar | as stated |
| BR6 levels | short-term loudness (3 s, 0.5 s hop): no window > 6 LU under the songs' reference; no change > 4 LU within 1 s | choice |
| BR7 peaks | true peak, clipped samples | <= -1.0 dBTP, 0 |
| BR8 clicks | per layer, click spikes not explained by its source (A, B vs their unedited audio; beat vs its planned hits; scratch vs its strokes) | 0 |
| BR9 mono-safe lows | side vs mid under 150 Hz of the bridge's own layers (beat, scratch, echo) | side >= 20 dB under mid |
| BR10 key lock | every song segment's playback ratio (declared by the renderer) | 1.0 (no resampling) |
| SC1 scratch level | K-weighted scratch layer vs music over its active span | -5..+5 LU (provisional, DJAI-283) |
| SC2 scratch audible | each stroke >= 3 dB over the music in some 1/3-octave band 200 Hz-8 kHz (R32) | all strokes |
| SC3 hand strokes | each sounding stroke's record speed sweeps >= 0.5x, peaks >= 1.3x (R33) | all strokes |
| SC4 not harsh | scratch 2.5-6 kHz band vs the music's, p90 over strokes | <= +6 dB (choice) |
| SC5 golden gap | scratch silent >= 20 ms before B's 1 | as stated |
| L1 listening | the owner's ear | not_checked (reported, never claimed) |

## Limits stated up front
* A's chorus end is found by a loudness heuristic (bar RMS plateaus, the second loud plateau's end) checked against
  the vocal stem (A's vocal phrase ends there); the engine's ASR chorus finder was not run (no ASR weights here).
* Stems are CPU BS-Roformer on excerpts; drum-hit isolation depends on stem bleed.
* All thresholds marked choice are mine; the judge passing means the written rules hold, not that it sounds good.

## As built (v1, 10 Nov evening): what changed from the plan above, and why (each change measured)
The plan above is kept as written before the code. Building it against two real pairs changed these points:

* **Lay-in = take-over, not doubling.** Doubling A's own drums under A put the beat's clap 20-39 ms off A's clap
  (song 22's claps rise slowly): flams. Now, over the three 16ths after A's clap on beat 4 of bar -3, A's drums stem
  is faded out of A and the beat (the same one-shots, same grid) fades in. The beat's kick plays from there on.
* **One attack detector everywhere** (`bridge_judge.voice_attacks`: kick 30-150 Hz smoothed, snare 1-5 kHz, hat
  >7 kHz). Timing a one-shot unfiltered and the song band-filtered put kicks 12 ms apart.
* **Grids refitted on the drums stems** (snare/hat attacks, least squares): the beat tracker's grid sat 10-20 ms
  after the hits, and on song 22's chorus the tracker locked to 4/3 of the tempo (172 for 129). Bar phase checked
  against the backbeat (snare loudest on 2 and 4).
* **Micro-timing kept** per kit, voice and 16th step (`Kit.feel`), and under B's intro the beat's hits follow B's own
  hits within 25 ms (song 12 drifts up to 11 ms off a straight grid before its verse).
* **One-shots cut at their transient** after high-passing (a soft 12 ms smear in front of song 22's hat was timed
  inconsistently); snare = the loudest 1-5 kHz steps (a clap rising out of open-hat tails has no "rise").
* **The beat has a small room** (send 0.45, RT60 1.3 s, above 200 Hz): dry one-shots alone left digital silence
  between hits (-200 dB for seconds), a hole the ear hears. New rule BR6b.
* **B's intro sits 6 dB under until the 1** (or until its vocal pickup, so a sung line never steps up mid-phrase),
  and the beat's hats/snare recede to 35 % over bars 10-15: with the beat and the scratches over a full intro the
  bars before the 1 were 3-4 LU louder than the 1 (an anticlimax). New rule BR6c.
* **Each kit at the same loudness** where it plays alone (song 18's kit was 2 LU over song 22's).
* **Scratches**: strokes sized at each bar's own tempo (peak 2x; 1.5x left the slow-tempo pushes under the 1.3x
  "hand stroke" floor); the kick cut 0.35 s long for scratching (0.19 s ran out mid-stroke); a +12 dB 250 Hz-2 kHz
  presence lift so a scratched kick (a 55 Hz tone) can be heard (saturation was tried and clicked: 33 clicks);
  the cue-drop build is my own pattern (`drop_build`: scratch_kick's 0.9-16th return with a 51 ms lead clicked on
  every eighth); the strokes stop 30 ms before B's vocal pickup (no scratch over a sung line); level 0 LU.
* **Landing**: B's 1 is the first downbeat of its LEAD vocal (within 6 dB of the stem's 95th percentile for >= 1 s);
  a line starting in a bar's second half is a pickup into the next downbeat. BR4 now checks B's hits in its first
  bar are on the bridge's grid (song 12 has no kick at its 1), its lows return on the 1, the beat is out, and the
  vocal is within two beats of the 1.
* **Judge bug found on the way**: `scratch_judge.audible_span` (and the prototype's unpushed `stroke_segments`) take
  `frames_db`'s int(5 ms x 44.1 kHz) = 220-sample frames as 5 ms: 0.23 % late, 23 ms at 10 s into a clip. The bridge
  judge has its own corrected copies; the scratch judge's R7 golden gap (20 ms) is affected on clips over ~9 s.

## As built v2 (16 Nov 2026, DJAI-295, DJAI-297): no loudness hole, no empty bridge

The owner on v1: "fine... actually good", but "the moment the transition starts the vocals / loudness drop" and the long
transition feels empty. Measured on v1 (analyser, BS.1770 short-term 3 s): 4.7 LU (pair 1) and 5.9 LU (pair 2) under A
from the take-over to B's 1; 250 Hz-10 kHz empty. v2 is `render_bridge(..., a_cont=, b_pad=, roots=)`; without `a_cont`
the v1 render is unchanged. Nothing in the planner renders it (see the flag below). Each change, and why (measured on
the two pairs):

* **A's lows go first, A's music stays.** The sweep is 30 -> 200 Hz (v1: 400 Hz, then A stopped on the 1). From bar 0 A
  plays on as a loop of its chorus's fullest last 2 bars (of its last 4; song 23's very last bar thins out), without its
  drums and lows, beat by beat on the ridden grid (`ride_slices`, `place_slices`: re-triggered, never resampled). A
  masked ride holds the loop's fullest beat from the ride's middle, rolled to 1/2 beats in its last bar. A stays at full
  level until B's pad comes in (the ride's last bar), then the two cross over at equal power (`in_gain`/`out_gain`), A's
  high-pass rising 200 -> 500 Hz, its echo thrown from there on the ridden grid.
* **B's pad**: B's intro without drums (melody stem + vocal stem with its lead lines gated out, `gate_lead`; song 18's
  intro texture is in its vocal stem), the fullest 4 bars on B's 4-bar phrases (`pad_loop_start`), looped on B's own bars
  (phased so it plays B's place in the phrase), lows out, with a long reverb wash (song 12's struck piano chords decayed
  inside each bar and the momentary loudness sagged at every bar end). From the ride's last bar to the 1.
* **The bass pulse**: a sine + 2nd + 3rd harmonic at the bass root (`bass_root`: the measured bass notes, not a key
  finder) in A1-G#2, on the off-beat 8ths (between the kicks), mono; A's root over the ride, B's from its end.
* **B in only 2 dB under** (v1: 6), rising those 2 dB across a sung pickup instead of stepping.
* **The bed's balance** (`balance_to`): kick, snare, hats, pulse and the pad split into the analyser's six band groups
  (`band_split`, a fitted graphic EQ) are fitted to A's band-group shape before the transition, over the hold, and
  brought in with the pad (under A's loop the beat keeps the kit's own balance: it stands in for A's drums). B's voices
  are matched to A's voice by voice (each swap on the ride level-neutral), and the kits share A's loudness gain (each kit
  alone at its own loudness put the shared hats 10 dB down on pair 2).
* **Levelled to A** (`level_and_lift`): A, A's loop, the beat, A's echo, the pulse and the pad are scaled together (B is
  fixed) so the 1 s window around every beat reads A's short-term level before the transition, 0.5 LU under it
  (`SCRATCH_ROOM_LU`: room for a later scratch layer; with one, the bed is re-levelled with it present to A's level),
  gliding at most 0.25 LU toward B's level over B's intro; held at 0 dB on the take-over (A before it untouched) and
  back to unity on the 1. Then an upward-only lift (`lift_dips`) on momentary dips of 0.25 s or more, 2.5 LU under A,
  at most 6 dB, twice round. Each failed try is written at its constant (per bar: A's fade inside one bar; per beat on
  its own: it fought the groove; a fixed A loop: the lows or the mids emptied; nodes on B's pickup: the bed went 9 dB
  down).

### The analyser in the judge (blocking)
`ears/spectrum.py` (SP1-SP3) is wired into `ears/bridge_judge.py` as blocking rules, from the take-over to B's 1, against
the 8 s of A before the take-over:

* K-weighting fixed: `_kweight` called pyloudnorm's filter stages on the (n, 2) array, and `lfilter` filtered across the
  two channels, not over time: the absolute LUFS was 3.6 LU off pyloudnorm's. Now within 0.2 LU (test).
* Calibrated (`tools/qa/spectrum_calibrate.py` -> `ears/spectrum_calibration.json`): positives are the owner's 30
  playlist songs in 592 windows (8 s reference + 8 s after, every 10 s), of which 148 are steady (short-term within
  +-1 LU throughout: a full mix holding its level); negatives are the v1 bridges. SP2 line 0.812 (p5 of steady windows;
  v1 0.43 / 0.52); SP3 momentary dips under -3 LU last at most 0.3 s (p95; v1 2.3 / 1.1 s); SP1 per group: max(6 dB,
  p95), so the sub gets 13.3 dB (real songs drop it), every other group 6 dB.
* Where A still plays its own bars (take-over to bar 0) each reference is the lower of A's level before and the
  unedited A at that moment: its chorus end's own thinning is A's. SP3's short-term reads the 3 s windows inside the
  bridge (centred >= 1.5 s before the 1); a window across the 1 reads B's own first bar, which BR6c judges.
* Planned moves (`bridge_beat.planned_moves`): A's lows over the sweep until the first pulse note; B's lows held back
  under a sung pickup.
* Other judge changes: BR5 takes the renderer's level gain on A off its sweep measure and checks the echo where it
  starts to carry A out (`t_echo`); BR2 times every voice's attacks against the hits near them (`local_attacks`: the
  levelled bed put a lay-in snare 17-30 dB under the loudest one, which the whole-clip floor timed 9 ms late or missed);
  BR8 and BR9 cover the new layers.

### Planner flag (off)
`reason.rules.BRIDGE_BEAT` / `SetState.use_bridge_beat`, `chooser.plan_transitions(use_bridge_beat=)`,
`mix.plan(use_bridge_beat=)`, CLI `--bridge-beat`: the planner picks the bridge beat on a tempo-gap join its design table
covers (`choose_method`). The mix renderer does not play it yet: the join renders as the tempo cut and the manifest says
so (`renders_as`). Wiring `render_bridge` into `mix.render` waits for the owner's approval by ear.

### Limits
* Listening: nobody has listened to v2. Passing says the written rules hold.
* The bed's fitted balance is loud on the snare (+8.7 / +10.3 dB on the kit, and B's snare +12 dB in pair 1's voice
  match) and the pad's mid EQ is up to +15 dB: measured to fill A's band shape, not chosen by ear.
* Rendered without scratches (DJAI-297); the `ScratchFn` path still works and re-levels with the scratch present.
* Two pairs only; the calibration has two negatives.
