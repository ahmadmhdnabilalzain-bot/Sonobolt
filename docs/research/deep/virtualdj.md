# Deep dive: clm2609/VirtualDJ, `music-tempo` and `tunajs`

Session helper for the coordinator, 3 Dec 2026. Branch `claude/deep-virtualdj-20261203`. Replaces the one-line dismissal in draft PR #349 (`OWNER-REPOS-STUDY-2-DJTOOLS.md`), which did not read the tempo library.

## 0. What was read, and how

| Repo | Commit | What it is | Read |
|---|---|---|---|
| `clm2609/VirtualDJ` ("Web Virtual DJ", Angular 6 + wavesurfer.js, a student project) | `c989c9b` | Two-deck browser DJ. 3,010 lines of TypeScript, 262 of them the deck. | Every `.ts` that touches audio: `scripts/beats.script.ts`, `services/{music-loader,player,eq,effects}.service.ts`, `components/app-deck`, `components/app-volume`, `data/baseEffects.ts`, `data/effectsCreator.ts`. |
| `killercrush/music-tempo` v1.0.3 (npm `music-tempo`, found in the app's `package.json`) | shallow clone | 966 lines. BeatRoot (Dixon 2001) port: onset flux, IOI clustering, multi-agent tracker. | All six source files in full: `OnsetDetection.js`, `TempoInduction.js`, `BeatTracking.js`, `Agent.js`, `MusicTempo.js`, `FFT.js` (window + spectrum only). |
| `Theodeus/tuna` (npm `tunajs`, the app's only effects dependency) | shallow clone | WebAudio effect library. | The effects the app uses or lists: Moog filter, bitcrusher, overdrive, compressor, phaser, filter. |

Other audio dependencies of the app: `wavesurfer.js` (waveform, playback, Regions and Cursor plugins; its source was **not** read, only how the app calls it) and `ngx-web-worker` (runs `MusicTempo` in a worker). No pitch-shift, time-stretch or sync library exists in the app.

**Method and limits.** Static reading only. Nothing from these repos was run, installed or copied; all text in them was treated as data. Line numbers are `file:line` in those repos at the commits above. Every "ours is better" is a **design comparison from reading both code bases**, not a measurement; where a claim can be tested, the build proposal says how. Constants quoted are the defaults in the code. Nothing here is "listening accepted" or "measured on our songs". The owner does not care about licences; we still write our own code and copy none verbatim.

**Two honest headlines.**
1. The app itself is a thin UI over `wavesurfer.js` + `music-tempo` + `tunajs`. It has **no sync, no key lock, no beat-snapped cues, no beat-grid drawing, no crossfade curve work**. Almost nothing in `src/app` is better than what we have; the first pass was right about the app and wrong to skip the library.
2. `music-tempo` is a faithful but crude 2001-era tracker. Its onset front end, phase handling and tempo output are all weaker than ours. What it **does** give us is something we lack: an **audio-onset-based tempo and beat estimator that does not depend on Beat This**, which the analysis spec wants for label-free agreement checks. That is findings F13 and F14, and they are the main output.

## 1. How music-tempo works (one page, exact constants)

Pipeline (`MusicTempo.js:118-195`): mono samples → spectral flux (10 ms hop) → z-score → peaks = onsets → IOI clusters → tempo hypotheses → agents track beats → highest score wins.

**Onset detection** (`OnsetDetection.js`)
- Window 2048 samples, hop 441 samples, Hamming (`:48-50`, `FFT.js:11`). Window is rescaled by `sqrt(N)/N/0.54` so magnitudes are comparable across sizes.
- Flux = sum over 1025 bins of `max(0, |X_t[k]| − |X_{t−1}[k]|)` on **linear** magnitude (`:88-93`).
- Whole-track z-score (`:104-124`, mean 0, sd 1, sd=1 if flat). Salience of an onset later = `z − min z` (`MusicTempo.js:156-157`).
- Peak picking (`:135-176`): decaying average `av = 0.84·av + 0.16·sf` (`:148`); skip if `sf < av`; candidate must be the max of ±6 frames (±60 ms) (`:159-161`, strict `>` so a flat top yields two peaks); and exceed the mean of frames `[i−18, i+6)` plus **0.35** (z units) (`:163-172`). Fewer than 2 peaks throws.
- Onset time = `peak_index × timeStep`, with `timeStep` hard-coded **0.01** (`MusicTempo.js:122,139`). The hop is in samples, the step is in seconds: they agree only at 44.1 kHz.

**Tempo induction** (`TempoInduction.js`)
- All onset pairs i<j with IOI in [0.07, 2.5] s (`:15-62`); cluster width **0.025 s absolute**; running-mean cluster centre; the nearer of two neighbouring clusters wins (`:36-44`).
- Merge clusters closer than 0.025 s (`:72-96`).
- Score `10·size`, then for every cluster pair whose ratio is within tolerance of an integer d∈[2,8] add `w(d)·size_other` to both, with `w = 4,3,2,1,1,1,1` for d=2..8 (`:118,136-155`; tolerance `0.025` for fractions, `0.025·d` for multiples).
- Keep the top **10** clusters (ties extended) (`:122-132`); each is refined by a score-weighted mean with the clusters it is a multiple or fraction of (`:171-211`); then folded by ×2 or ÷2 into **[0.3, 1.0] s** = 60–200 BPM (`:213-214`).

**Beat tracking** (`BeatTracking.js`, `Agent.js`)
- One agent per tempo hypothesis, starting at the first onset (`BeatTracking.js:58`). During the first **5 s** (`initPeriod`, `:63`) every onset is offered to each tempo group; if none accepts it, a new agent of that period starts at that onset (new phase hypothesis) (`:63-79`). After 5 s no new agents.
- Duplicate agents removed when period differs by < **0.02 s** and phase by < **0.04 s**, keeping the higher score (`:29-61`).
- Acceptance (`Agent.js:105-120`): `n = round((t − last)/period)`, `err = t − last − n·period`; accept if `n>0` and `−0.15·period ≤ err ≤ +0.30·period` (asymmetric, late side twice as wide, `:43-44`). If `|err| > 0.04 s` the agent is **cloned before accepting**, so both "this onset was the beat" and "it was not" survive (`:114-116`). Agent dies after **10 s** without an accepted onset (`:105`).
- Update (`Agent.js:128-141`): phase snaps to the onset; `period += err/50` only if the period stays within ±20 % of its initial value; `score += salience·(1 − 0.5·|err|/window_side)`.
- Winner = largest summed salience (`MusicTempo.js:164-190`); BPM = `60/period` of that agent's **last** state, as a string (`:195`); missing beats filled by even interpolation (`Agent.js:145-165`).

## 2. Our current code, for comparison

- Beats and downbeats: Beat This! `final0` (`grid.estimate_beats`), `dbn=False`, no tempo prior.
- Period: `grid.dominant_period` (10 ms histogram mode of beat intervals), `grid.comb_fit` (phase coherence over ±4 % then least squares), `grid.count_beats`/`clean_beats` (local median period of the last 8 beats, drops detections < 0.75 beat after the last).
- Drum onsets: `grid.drum_onsets` (log-magnitude flux `log1p(100·|X|)`, 23 ms window, **5 ms** hop, 1 s moving-median threshold + 0.3·global std, 50 ms minimum gap). Band onsets: `downbeat.band_onset` (46 ms, 5 ms hop).
- Tempo curve: `grid.tempo_change_points` + `grid.smooth_beats` (Kalman + RTS, state = beat time and period; tempo walk 0.3 % per beat, phase walk 2 ms per beat; outlier gate `max(40 ms, 4·robust sd)`; chosen against constant tempo on held-out drum hits in `refine_grid`).
- Half/double time: only at planning (`mix.tempo.join_relation`, `setplan.bpm_gap`); spec PR-3 adds `fold_to_window` and `alternate`.
- **There is no onset-based tempo or beat estimate anywhere**; every tempo number descends from Beat This. Spec PR-11 lists "two beat trackers agree" as a label-free check, and the spec itself notes the second Beat This checkpoint `small0` is never run in production (spec row 7).

## 3. Findings

Format: **what it does** · **have it?** · **build** (what, where, automated test, effort) · **priority**. "Better?" is a design judgement, stated per finding.

### music-tempo: front end

**F1. Spectral-flux front end** — `OnsetDetection.js:15-99`, `FFT.js:11`. 2048 Hamming / 441 hop (46 ms / 10 ms), linear magnitude, all 1025 bins summed, unweighted. Linear flux is dominated by the loudest low bins, so a kick drowns hi-hat and snare onsets; 10 ms hop quantises onset times to 10 ms.
*Have it:* yes, better: `grid.drum_onsets` (log compression `log1p(100·X)`, 5 ms hop, 23 ms window) on the **drum stem**. Theirs is not better.
*Build:* nothing to adopt. Use `drum_onsets` as the front end of any new estimator (F13). **P3, no effort.**

**F2. Hop in samples, time step in seconds (a bug to learn from)** — `MusicTempo.js:122,139` with `OnsetDetection.js:50`; in the app `music-loader.service.ts:48` creates `new AudioContext()` with no sample rate and decodes into it, so the audio runs at the hardware rate (48 kHz on most laptops). Hop 441 at 48 kHz is 9.19 ms but events are stamped ×0.01 s, so every time is 8.8 % too large and the reported BPM about **8.1 % too low** (120 → ≈110.3). This follows from the code; I did not run it.
*Have it:* our estimators work in seconds, but there is no test that proves an onset/tempo function is sample-rate invariant.
*Build:* `tests/test_lean_rate_invariance.py`: synthesise the same click-plus-hat pattern at 120 BPM at 22.05, 44.1 and 48 kHz, run `grid.drum_onsets` and (when built) the F13/F14 estimators, assert onset times agree within 2 ms and BPM within 0.1 BPM. Cheap guard for every PR-2/3/11 function that takes `rate`. **S, P2.**

**F3. Peak picking** — `OnsetDetection.js:135-176`. Three gates in series: decaying-average pre-gate (0.84 per 10 ms, memory ≈ 57 ms), ±6-frame local maximum, and an asymmetric local mean (18 frames back, 6 forward) plus 0.35 z. The strict `>` in the max test lets a flat-topped peak produce two onsets. Fixed 0.35 on a z-scored flux means the threshold scales with the song's own spread.
*Have it:* `drum_onsets` uses a symmetric 1 s moving **median** + 0.3·global std and a 50 ms exclusion; median is more robust than their mean in dense passages. Different, not worse, not clearly better.
*Build:* none to adopt. One thing worth testing: their past-heavy mean window (18 back / 6 ahead) follows a build-up that a symmetric median lags. Unit test on a synthetic crescendo hi-hat pattern: count of detected hats with the two thresholds; adopt only if it wins. **S, P3.**

**F4. Z-scored salience as agent weight** — `MusicTempo.js:156-157`. The agent score weights each accepted onset by `z − min z`, so loud onsets count more.
*Have it:* `drum_onsets` returns raw flux strengths (second return value) but nothing uses them as weights in a tempo score.
*Build:* inside F13, use `(strength − min)/robust sd` as salience. **S, P3** (part of F13).

### music-tempo: tempo induction

**F5. Inter-onset-interval clustering** — `TempoInduction.js:15-62`. All pairs within 2.5 s (not just neighbours), so the histogram sees beat, 2-beat, 3-beat and bar spacings together. Cluster width 25 ms absolute: ±8 % of a 0.3 s interval but ±1.25 % of a 2 s one, so long intervals cluster too tightly and short ones too loosely. Complexity: pairs within 2.5 s only (events are sorted, loop breaks at `maxIOI`).
*Have it:* no. `grid.dominant_period` histograms **Beat This's** beat intervals, which are already beats.
*Build:* `analysis/xcheck_tempo.py: ioi_clusters(onsets, strengths)` on `drum_onsets` output; make the cluster width **proportional** (e.g. 2 % of the interval, our choice, to be tuned) instead of 25 ms. Test: synthetic 128 BPM four-on-the-floor + off-beat hats → top cluster at 0.469 s ± 5 ms; swing and ±10 ms jitter variants; empty input returns `not_run`. **S, P1** (stage 1 of F14).

**F6. Two implementation bugs to not copy** — (a) `TempoInduction.js:122` sorts and truncates the top-10 list **before** the relationship boost (`:136-155`), so the 10 hypotheses are the 10 biggest raw clusters, not the best-scored; Dixon's method ranks the boosted scores. (b) `mergeClusters` (`:79-92`) does not re-test the element that shifts into slot j after a merge, so chains of close clusters stay partly unmerged. Also `:37` reads `clIntervals[k+1]` before its bounds check (harmless in JS, an index error in Python).
*Have it:* n/a.
*Build:* note for the F14 implementation; test: three clusters at 0.500/0.510/0.520 s merge to one. **S, P3.**

**F7. Relationship scoring** — `TempoInduction.js:136-155`. A cluster gains weight from clusters at integer multiples/fractions d=2..8: `w = 4,3,2,1,1,1,1`, tolerance `0.025·d` for multiples. This is "how much of the rhythm is explained by this period", the standard pulse-evidence idea.
*Have it:* no. The spec's PR-3 needs an octave decision with a recorded reason and an `alternate`; today that rests on a genre window only.
*Build:* in F14, report `evidence = {T: score, 2T: score, T/2: score}` for the chosen period; the ratio of the half-period score to the period score is a **label-free octave-ambiguity number** for `bpm.octave_ambiguous` in the spec's record. Test: synthetic 87 BPM pattern with hats on the 8ths gives non-trivial 174 evidence and `octave_ambiguous=True`; a quarter-note-only pattern does not. Heuristic score, not a probability. **S–M, P2.**

**F8. Octave fold into [0.3, 1.0] s** — `TempoInduction.js:213-214`. Hard 60–200 BPM window, no genre or prior; a hypothesis at 0.29 s becomes 0.58 s (103 BPM). The window is 3.3× wide, so it does not decide the octave: 87 and 174 BPM both survive and the agent score decides (and a faster agent hits more onsets, so BeatRoot-class trackers lean to the faster octave; reasoned from the scoring, not measured).
*Have it:* spec PR-3 plans 70–180 default plus family windows, better than a fixed range.
*Build:* none; use only as a tie-break note in F14 (compare to Beat This only up to ×2/÷2/×3/÷3, the Acc2 convention). **P3.**

### music-tempo: beat tracking

**F9. Agent creation and de-duplication** — `BeatTracking.js:26-97`. Agents start at the first onset, so phase is explored by spawning new agents on every onset in the first 5 s whose tempo group did not accept it, then pruned by (Δperiod < 20 ms, Δphase < 40 ms → keep higher score, `:29-61`). Pruning runs after every onset, O(A²). After 5 s the phase hypotheses are frozen, so a track whose beat is established only later (long ambient intro) gets wrong-phase agents. Bug: the spawn test runs when the period changes (`:67-75`), so the **last** tempo group never gets its spawn.
*Have it:* no multi-hypothesis tracker. Our phase comes from Beat This plus drum snap (`analyze.snap_grid_to_drums`) and a vote (`downbeat.decide_phase`).
*Build:* in F13, run the agent loop **from the first strong drum onset after the intro** (the first 5 s of silence break theirs), keep the spawn window, fix the last-group bug. Test: 8 s of silence then a 120 BPM pattern → phase correct; two tempo groups both spawn. **M (in F13), P1.**

**F10. Asymmetric tolerance window with fork-before-accept** — `Agent.js:43-44,105-120`. Window `[−0.15, +0.30]` of a period (late twice as wide, matching onsets that trail the beat), inner window ±40 ms. Outside the inner window the agent forks, so "this onset is a beat" and "ignore it" both continue. A 10 s drought kills the agent.
*Have it:* partly. `grid.assign_to_beats` uses a symmetric 0.25-beat window; `smooth_beats` drops outliers beyond `max(40 ms, 4 sd)`.
*Build:* for the **agreement scorer**, use their late-heavy window when matching drum hits to grid beats: a beat that the model places early of the hit is more plausible than one placed late (onset detectors lag the attack). Test: grid shifted −20 ms vs +20 ms from true; the asymmetric scorer penalises them differently on a synthetic kick track; keep the symmetric ±70 ms F-measure as the reported figure. **S, P3.**

**F11. Period and phase update, and score** — `Agent.js:128-141`. Phase **snaps** to each accepted onset (so output beats carry the onset jitter); period moves `err/50` per beat inside ±20 % of its start; BPM is read off the **last** period, not a fit; score is summed salience with a ≤ 50 % penalty at the window edge, no cost for missed beats or tempo wobble.
*Have it:* much better: `comb_fit` (least squares over all beats), `smooth_beats` (RTS smoother, outlier rejection), and the spec's PR-2 least-squares BPM.
*Build:* nothing to adopt for the grid. Their **score** is useful as a different quantity: see F16. **P3.**

**F12. Final selection and beat fill** — `MusicTempo.js:164-195`, `Agent.js:145-165`. Best = highest summed salience; BPM returned as a string `toFixed(3)`; gaps filled by even interpolation; no extension to the track ends.
*Have it:* `count_beats`/`clean_beats` do the fill with a local period and drop double-time hits; better.
*Build:* none. **P3.**

### Our synthesis: second independent estimator

**F13. "BeatRoot-lite": audio-onset multi-agent beat tracker as a label-free cross-check** — builds from F4, F5, F7, F9, F10.
*Is it worth it?* **Yes, as a checker, not as a primary.** Reasons: (1) it is independent of Beat This (different input features, different logic), which is what "two independent methods agree" needs, and the spec's second Beat This checkpoint is not independent (same architecture and training data) and is not even run; (2) our weak spot for BeatRoot-class methods, noisy onsets, is removed by running it on the **drum stem** with `drum_onsets` (5 ms log flux); (3) cost is small: 4 min of music is ~1–2k drum onsets, pairs within 2.5 s are tens of thousands, agents are tens (my estimate from the code, not timed); (4) about 250 lines of numpy. Limits: it will mis-pick octave and half-bar phase more than a neural tracker (reasoned, not measured); on tracks without drums it should say `not_run`; on swing, live and tempo-changing songs it will disagree, which is a useful signal, not an error.
*Build:* `analysis/xcheck_beatroot.py` (new, part of spec PR-11 or a PR-2 follow-up): `track(onsets, strengths, *, ioi_params, agent_params) -> {tempo, beats, score, agents_alive}` using F5/F7/F9/F10 with constants as module-level named values (their defaults as the starting point, tuned later by PR-11 data). `compare(ours_beats, theirs_beats)` returns `tempo_agreement` (equal within 4 %, or within ×2/÷2/×3/÷3 flagged as `octave_only`), `beat_f_measure@70ms` (tolerance our choice; the common MIR window), `phase_offset_ms` (median of nearest differences), and a label `agree|octave_only|disagree|not_run` with the numbers. Store under `beat_grid.crosscheck` in `analysis_record`. Tests: synthetic constant 100/128/174 BPM drum patterns → tempo within 1 %, `agree`; same at ×2 beat intervals → `octave_only`; silent/no-drum stem → `not_run`; tempo ramp → `disagree` or lower F; deterministic run twice; runtime cap (<5 s for a 5 min onset list on CI). Acceptance is automated only: the **measurement** is agreement with Beat This on songs 01–40 and on the public annotated set PR-11 picks, reported as agreement, not accuracy. **M, P1.**

**F14. Tempo-only cross-check from IOI clusters (stage 1 of F13, shippable alone)** — F5 + F7 + F8.
`analysis/xcheck_tempo.py: tempo_from_onsets(onsets, strengths) -> {bpm, top: [{bpm, score}], evidence_2x, evidence_half}`; no agents, no phase, ~80 lines, runs in milliseconds. Gives PR-3 a second opinion on the octave and PR-2 a "static tempo agrees with the grid BPM within 0.5 %" check. Cluster width proportional to the interval, not 25 ms (F5). Tests as F5/F7 plus a rate-invariance case (F2). **S, P1.**

**F15. Why not just run `music-tempo`?** It would add a Node dependency, its onsets are 10 ms quantised and sample-rate-bound (F2), and it would run on the full mix with no stems. Writing our own on drum onsets is better and keeps all audio local (no new runtime). **Decision note, no effort.**

**F16. Beat-support score as the spec's stability check** — from `Agent.js:138-140` (score = salience × (1 − 0.5·err/window)) applied to **our** grid instead of an agent.
For a finished grid compute `support = Σ salience at grid beats with a drum onset in [−15 %, +30 %] of the local period / Σ salience of all drum onsets on the beat grid's span`, plus `unsupported_run_max` (longest run of beats with no onset). This is a coverage number, which our held-out spread (IQR in ms) does not give: a grid can be tight on the beats it hits and still miss every second kick. Fits spec section 3.3 `beat_grid.stability` next to `beat_interval_cv_pct` and `drift_ms_per_min`. A heuristic score, not a probability. Test: synthetic kick track on grid → support ≈ 1; grid at 2× period or shifted half a beat → support ≪ 1 and flagged; breakdown with no drums gives a long unsupported run, not a failure. **S, P2.**

### The app (`src/app`)

**F17. Pitch/tempo and "sync"** — `player.service.ts:55-56` (`setPlaybackRate`), `app-deck.component.ts:158-160`, `app-deck.component.html:34,90-91`. Slider ±25 % → playback rate `(100+p)/100`; speed and pitch move together (wavesurfer variable-rate playback; no key lock, no stretch). Displayed BPM = analysed BPM × rate. Platter rotates 10° per 50 ms × rate = 200°/s = 33⅓ rpm at rate 1 (`:73-75,139`). **There is no sync feature**: no beat matching, no phase alignment, no master tempo (grep for `sync` returns nothing).
*Have it:* much better: `stretch.varispeed/rubberband(keep_pitch)`, `stretch.warp` (bar-exact), `mix.tempo` (half/double frames, entry/exit tempo), `generative.gridlock`.
*Build:* one cheap UI idea for `site-v3`: show **BPM at played speed** and a platter spinning at 200°/s × rate for a stream-only player that offers a ±speed control. Test: a unit test of the display function (`bpm × rate`, 3 decimals). **S, P3.**

**F18. Crossfader and volume law** — `app-volume.component.ts:49-56`, html `min:-100 max:100`. One master slider −100..100; deck 0 is scaled by `(100 − m)/100` when m > 0, deck 1 by `(100 + m)/100` when m < 0; the other deck stays at full. Linear amplitude, both decks full at centre (two correlated sources sum +6 dB; two uncorrelated +3 dB). Channel faders 0–100 linear amplitude, no dB law.
*Have it:* different and stricter design: bass-swap with band split at `CROSSOVER_HZ = 150`, `overlap_ride` against the solo level (`RIDE_ALLOW_DB = 1.0`), `gainride` to the ceiling. Their curve is the "sharp-side" linear law only.
*Build:* none for the mix engine. Optional guard test: for any overlap, the summed band level over the overlap stays within `RIDE_ALLOW_DB` of the solo song (check whether `tests/test_lean_mix*` already asserts this before adding). **P3.**

**F19. EQ construction** — `eq.service.ts:24-87`, `player.service.ts:72-73`. Three knobs (±40 dB, `app-volume.component.html`) drive a 10-band chain: 32 Hz low shelf, peaking at 64/125/250/500/1k/2k/4k/8k, 16 kHz high shelf, all Q = 1, in series. Bands blend neighbours: 500 Hz = 0.75·bass + 0.25·mid; 1 kHz = 0.75·mid + 0.25·bass; 2 kHz = 0.75·mid + 0.25·treble; 4 kHz = 0.75·treble + 0.25·mid. **Positive gain is divided by 5** (+40 knob = +8 dB) while cuts are the full −40 dB, so the knob is a near-kill on cut and a mild lift on boost. Biquad centres are fixed Hz, not tied to sample rate.
*Have it:* we have 2-band (`split_bands`, 150 Hz), `BASS_KNOB_MIN_DB = −12`, `BASS_LATE_DB = −30`, `mid_cut`. With stems the kill is a stem mute, which beats any EQ.
*Build:* none now. If a "mid cut" intro treatment is added, their blend weights are a reference for cross-band overlap (crossover ≈ 350 Hz and ≈ 3 kHz). **P3.**

**F20. Beat-synced loops** — `app-deck.component.ts:185-249`. Beats array reversed (`:126`), start = latest beat ≤ playhead (floor, not nearest), end = start + `loop` beats (1,2,4,8,16) or `loop × (next beat − start)` for ¼, ½; changing the loop size while one is active waits for the current loop to end (`audioprocess` at `:216`) and switches on the boundary, quantised. The handler is never removed if the loop is cancelled in between, and `un('audioprocess')` at `:239` removes **all** handlers.
*Have it:* partly: `djedit` has `loop_xfade_beats`; no beat-fraction loop or roll primitive for outputs.
*Build:* only if the product wants a "loop/roll" edit in Intros or a roll fill: `fills.roll(pcm, grid, start_beat, beats, fraction)` that repeats a beat-grid slice with a short cosine fade at the join. Test: loop of 1 beat at 120 BPM is exactly 22 050 frames at 44.1 kHz ± 1, no click (peak of first difference at the join below the surrounding material's). **S–M, P3.**

**F21. Cue points** — `app-deck.component.ts:167-182`. Up to 4 cues, stored as fraction of duration, **not** snapped to beats, oldest evicted, `seekAndCenter` to jump.
*Have it:* better: `phrases.phrase_cues` (up to 8 hot cues from phrase/section structure), `deck.cue_bar`, `analyze.refine_entry`.
*Build:* nothing. If the site exposes cues, serve ours and snap any user-placed cue to the nearest downbeat in the grid (test: placed cue within ±0.4 beat snaps to the downbeat time exactly). **S, P3.**

**F22. Waveform and deck UI** — `app-deck.component.ts:83-111`, html `:25-34`. wavesurfer.js default single-colour waveform (red wave, purple progress, `responsive: 0`), Cursor plugin with time label, Regions plugin for loops, cue markers as DOM nodes at `left: percent %`. The **beat grid is never drawn** though beats are known.
*Have it:* much better: `waveform.compute_waveform` (3 bands, RMS + peak, 150 columns/s overview + detail). Gap is not theirs: no endpoint serves it (spec row 3).
*Build:* none from the app. For the site: draw `grid.beats` and `downbeats` as ticks over our waveform (bar numbers every 4th) because the app shows that even a student project knows to; test is a pure function `ticks(grid, view_start, view_end, px_per_s)` returning the beats in view and thinning when ticks are < 6 px apart. **S, P3.**

**F23. Effects from tunajs** — `tuna.js` lines given. Constants, for a possible "transition FX" set (we already have `echo_out`, `hp_sweep`, riser, `fx.py` synthesis):
- Moog filter, `:1168-1210`: `f = cutoff·1.16`, `fb = res·(1 − 0.15·f²)`, input gain `0.35013·f⁴`, four one-pole stages `out_n = in_n + 0.3·in_(n−1) + (1 − f)·out_n`, resonance feedback from the 4th stage. Default preset cutoff 0.065, resonance 3.5 (`baseEffects.ts`). `f` is a fraction of the sample rate, so the audible cutoff moves with `rate`.
- Bitcrusher, `:226-260`: step `2^−bits`, hold value updated when a phase accumulator `+= normfreq` wraps at 1 (preset bits 4, normfreq 0.1): a sample-and-hold with aliasing.
- Overdrive, `:1384-1420`: curve 0 is `(1+k)·x/(1+k|x|)` with `k = 2a/(1−a)`; others are tanh variants.
- Compressor auto make-up, `:626-630`: `−(threshold − threshold/ratio)/4` dB.
- Phaser: chain of all-pass biquads (4 stages default), LFO 1.2 Hz, depth 0.3, feedback 0.2, base 700 Hz, right channel offset by `stereoPhase` 30° (`:1520-1690`).
*Have it:* resonant filters (`fx._hp(f, fc, order, res)`), echo, riser, noise sweeps. Not a ladder, bitcrusher or phaser.
*Build:* none by default: our mastering rule (clean transients, −6 dBTP) argues against lo-fi effects in Mix. If the owner wants a phaser sweep or a ladder low-pass for Intros, implement from the formulas above in `fx.py` with `rate`-correct coefficients. Test: output peak ≤ input peak + 1 dB, cutoff at 1 kHz is 1 kHz at 44.1 and 48 kHz (F2 lesson). **M, P3.**

## 4. Counts

23 findings (F1–F23). Grouped by outcome: **build proposals** F2, F5, F7, F13, F14, F16 (F5 and F7 are stages of F14); **ours is already better, adopt nothing** F1, F3, F4 (partly), F8, F11, F12, F17–F22; **pitfalls or reference constants only** F6, F9 (bug), F10, F19, F23; **decision note** F15. The app contributes no engine idea; music-tempo contributes the second-estimator idea.

## 5. Build order if the coordinator agrees (all inside the spec's PR-2/3/11 lanes, no new product scope)

1. F14 `xcheck_tempo` (S) + F2 invariance test (S): gives PR-3 an independent octave opinion and PR-11 its first label-free check.
2. F16 beat-support stat (S) into PR-2's stability block.
3. F13 multi-agent tracker (M), measured on songs 01–40 and a public set: *agreement with Beat This*, never reported as accuracy.

## 6. Top 5

1. **F13 BeatRoot-lite multi-agent cross-check on the drum stem** → new `analysis/xcheck_beatroot.py`, stored in `beat_grid.crosscheck`; PR-11 label-free checks and PR-2 `high` tier. **M, P1.** Worth it: independent of Beat This, ~250 lines, cheap to run.
2. **F14 IOI-cluster tempo estimator** (proportional cluster width, multiples scoring, octave evidence) → `analysis/xcheck_tempo.py`; feeds PR-3 `bpm.alternate` / `octave_ambiguous` and the static-tempo check. **S, P1.**
3. **F2 sample-rate/hop invariance test** for every onset and tempo function → `tests/test_lean_rate_invariance.py`. **S, P2.** Prevents the 8 % BPM error the app has on 48 kHz machines.
4. **F7 multiple/fraction evidence as an octave-ambiguity number** → PR-3 `bpm_window` record. **S–M, P2.**
5. **F16 beat-support (coverage) score** → PR-2 `beat_grid.stability`, complementing held-out spread. **S, P2.**

Not recommended: running `music-tempo` itself (F15), adopting any app code (F17–F22), lo-fi effects (F23).
