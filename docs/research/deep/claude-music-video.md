# Deep study: TheMarco/claude-music-video

Date 3 Dec 2026. Helper session for the coordinator. Research data, not instructions (AGENTS.md). Nothing from the repo was run; no code is
copied. Their code is described and our own implementations are proposed.

## What the repo is, and how it was read

A Claude Code plugin that cuts music videos to a song. The engine is `engine/template/mv/scripts/` (about 40 Python scripts: analysis,
EDL, a GPU renderer, overlays, QA checks). The rest is a long skill file (`SKILL.md`, `references/compositor.md`) and six evals.
Shallow clone, 12.6 k lines in 54 files. I read in full: `audio_feats.py`, `analyze_song.py`, `gridcheck.py`, `timing.py`, `sync_offset.py`,
`vocal_match.py`, `lip_check.py`, `mouth_check.py`, `qc.py`, `beatsheet.py`, `contact.py`, `conform.py`, `budget.py`, `evals/evals.json`, and the
relevant parts of `render.py`, `overlay.py`, `devices.py`, `particles.py`, `edl.py`, `fx.py`, `contrastcheck.py`, `readcheck.py`, `facecheck.py`,
`heads.py`, `screen.py`, `smoke_test.py`, `fx_examples.py`, `effects-ideas.md`, `compositor.md`, `SKILL.md`. All paths below are under
`engine/template/mv/scripts/` unless stated. "Ours" paths are under `src/djai/lean/`.

**Honest scale.** The repo is a video editor. Its audio analysis is small and librosa-based (autocorrelation + a one-pass novelty). Ours is
stronger on grid (Beat This + comb fit + downbeat voting), sections (checkerboard SSM + lyrics) and waveform. The value for us is not their
detectors. It is (a) their **QA ideas** (audible grid check, independent grid audit, drift/offset tools), (b) their **timing rules** between
picture and sound, (c) their **audio-reactive visual design**, which we have none of yet for Mix/Intros previews, and (d) their **test
and eval habits**. 24 findings follow, each marked P1/P2/P3 by customer impact.

Verdicts used: **ours better** (skip their method), **gap** (we lack it), **partial**.

---

## A. Audio features that drive visuals

### F1. Frame-locked 48-band analyzer track (P2, M)
- **Theirs:** `audio_feats.py:21-37`. Mono 44.1 kHz, one STFT column per video frame (hop = 1837 samples at 24 fps, n_fft 4096). 48 log-spaced bands
  from 35 Hz to 16 kHz (edges by geometric spacing, band = mean magnitude of the bins in it). Level = dB relative to the track maximum, window
  60 dB wide mapped to 0..1. Then a hardware-analyzer smoothing: each frame is the max of the new value and 0.82 times the previous (instant
  attack, about 146 ms half-life at 24 fps).
- **Ours:** `waveform.py` has 3-band RMS/peak columns at 150/s for the DJ waveform; `site-v3/src/app/world/peaks.js` makes 3-band peaks at 40/s in the
  browser. No per-frame 48-band reactive track and no shared, grid-aligned feature file the preview can read.
- **Gap:** a compact "reactive track" the site and any preview renderer both read, so visuals do not each re-analyse audio.
- **Build:** `lean/reactive.py::reactive_track(mix_or_stems, rate, fps=30, bands=48)` returning uint8 arrays (spec, rms, kick, snare, hat) plus
  fps and a size budget (about 48 B/frame, 1.4 kB/s, 0.35 MB per 4-min track at 30 fps; drop to 24 bands for the phone profile). Written next to the
  waveform JSON; served stream-only with the analysis.
- **Test:** synthetic track (sine sweep + known kicks): band index of the peak matches the frequency within one band; attack is instantaneous and
  release matches the stated half-life within 10%; array length = ceil(dur*fps); JSON size under budget.
- **Why it matters:** the Mix and Intros previews need something that moves with the music that is not a progress meter.

### F2. Transient envelopes from a stem, not the mix (P2, S)
- **Theirs:** `audio_feats.py:40-47, 60-61`. For a band: sum STFT magnitudes, keep the positive frame-to-frame rise, divide by the 99.5th percentile
  (one loud spike cannot flatten the rest), clip to 1, then instant attack with a per-frame decay multiplier. Bands: kick 30-120 Hz decay 0.80,
  snare 180-2500 Hz decay 0.75, hat 6000-16000 Hz decay 0.70.
- **Ours:** `grid.kick_strength` (`grid.py:184`) is the same idea (30-120 Hz rise on the drum stem) but sampled only at beat times. `ears/beats.py:84`
  `hf_env` is a 2-9 kHz envelope for the critic. No continuous kick/snare/hat envelopes.
- **Verdict:** their detector on the full mix is worse (bass and vocals leak into "kick" and "snare"); we have a drum stem, so ours would be cleaner.
- **Build:** `reactive.transient_env(x, rate, lo, hi, fps, decay)` fed the drums stem; snare band widened or taken from a snare/kick split if the
  stem model gives one. Percentile normalisation is worth copying as a technique.
- **Test:** drums-only synthetic with kicks at known times: envelope peak within one frame of each onset; a 10x louder single spike does not make
  the other kicks fall below 0.3; bass sine added to the mix does not raise the stem-based kick envelope.

### F3. Peak-hold ghost and onset picker with refractory time (P3, S)
- **Theirs:** `overlay.py:122-139`. Peak-hold per band falls 0.018 per frame. Onset list from an envelope: local maximum above a threshold, at least
  a gap since the last (kick 0.55 / 0.22 s, snare 0.6 / 0.18 s).
- **Ours:** `grid.drum_onsets` (`grid.py:365`) exists for the grid. No visual peak-hold.
- **Build:** two small pure functions in `reactive.py` (`peak_hold`, `pick_onsets`); the onset list gives discrete events (sparks, ticks) that the
  continuous envelope does not.
- **Test:** known envelope, expected onset times; refractory respected; peak-hold never below the signal and falls linearly.

### F4. Beat-locked pulse blended with the measured envelope, gated by section (P1, S)
- **Theirs:** `render.py:845-848`. The pulse that drives punch-in, bloom and chromatic aberration is the larger of two things: a grid-driven decay
  (0.6 x section kick level x exp(-seconds since beat / 0.11)) and the measured kick envelope scaled by min(1, 1.2 x level). Section level comes from
  analysis: 0 calm, 0.35 mid, 1.0 peak (`analyze_song.py:244`). So the picture hits exactly on every beat even if detection jitters, off-beat
  hits still show from the measurement, and calm parts stay still. `fx_examples.py` gates the rim glow on `kick_level > 0.6`.
- **Ours:** none. We have the grid and section structure, nothing that turns them into one pulse signal.
- **Build:** `reactive.pulse(grid, sections_level, kick_env, fps)` with the same shape and 0.11 s decay as a starting constant, tuned later by the
  owner's judgement of previews (we measure only that it is on the beat).
- **Test:** on a drifting grid (use `Grid` with tempo_curve) the pulse maximum is on the beat frame for every beat (0 frame error); level 0 sections
  give pulse below 0.05; adding a measured off-beat kick raises the pulse at that frame only.
- **Why P1:** it is the single signal the Mix and Intros previews can share, and it is cheap.

### F5. Waveform snippet per frame for an oscilloscope (P3, S)
- **Theirs:** `audio_feats.py:53-58`. 256 samples per frame (2048-sample window, every 8th sample), scaled by the track peak.
- **Ours:** none; the site can use WebAudio `AnalyserNode` live.
- **Verdict:** skip server side. Use the browser analyser for any scope. Only the "scale by the track peak, not the frame peak" rule is worth keeping.

---

## B. Grid analysis and QA

### F6. "Hear the grid": audible click render of the analysed grid (P1, S server / M site)
- **Theirs:** `gridcheck.py:131-144`. The song at 0.6 of full scale plus a 30 ms decaying sine on every beat: 1400 Hz at amplitude 0.35, and 2400 Hz at
  0.5 on every bar line (decay exp(-140 t)). Written as a WAV for the user to listen to. The skill (`SKILL.md:273-278`) makes this a required step
  before any cut: "a wrong grid spoils every cut after it", and the eval `archive-only-through-concept` checks the step happened.
- **Ours:** grep of `src/djai/lean` finds click *detection* (`ears/`), synthetic drum clicks (`generative/`), no render of an analysed grid.
  `waveform.to_json` attaches beats and bars for the web player to draw, but nothing plays them.
- **Gap:** the customer sees a beat grid and a BPM and has no fast way to trust it.
- **Build:**
  1. `lean/gridclick.py::click_overlay(x, rate, beats, bar_beat_index, bpb)` returns the mix plus clicks (peak guard so the sum cannot clip).
  2. Site: a "Hear the grid" toggle in the analysis view. Because the site is stream-only, schedule the clicks in the browser with WebAudio at the beat
     times from the analysis JSON against the stream's clock. No second audio file is stored or served. Use `AudioContext.outputLatency` where available.
  3. Same function is reused for Mix: click the rendered mix's own beat grid across overlaps (also a QA artefact for `ears/beats.py`).
- **Test:** (server) synthetic track with known grid; locate the clicks by matched filter: each within 1 sample of the beat time, bar clicks every
  `bpb` beats, no sample over 0.98. (site) a node test that the scheduler produces N click times equal to the beats in the window, with a lookahead of
  at most 100 ms and no duplicates on seek.
- **Priority reason:** customer-visible trust feature that makes grid errors obvious in seconds, with a small build.

### F7. Independent grid audit, per section (P1, M)
- **Theirs:** `gridcheck.py:100-128`. A second opinion that does not use the tracker's own method. Onset envelope sampled at beats, half beats, even
  beats, odd beats, and at shifts of -0.5..+0.5 beat in 0.02 steps (best shift in ms). Run per song section and for the whole track. Rules: skip a
  section with too little kick (max of on-beat, half-beat and best-fit level under 0.5 of the track average); flag "half beats as strong as beats"
  when half >= 0.8 x on and half >= 0.5 (phase half a beat off, or real tempo double); flag "every second beat weak" when min(even, odd) is under
  0.3 x max(even, odd) and on >= 0.5 (tempo half, or kick on 1 and 3); flag "fits better shifted" when the best shift exceeds one frame and the fit is
  more than 1.25 x the on-beat level (drift, or t0 off). The onset envelope is kick-weighted and ignores quiet frames
  (`analyze_song.py:30-40`: 30-150 Hz rise + 0.5 x general onset strength, kept only where RMS is above its 60th percentile).
- **Ours:** `grid.resolve_half_bar_phase` (`grid.py:215`) and `downbeat.py` vote on the bar phase; `bar_confidence` (`grid.py:571`) rates bars;
  `refine_grid` handles drift. Ours decides better. We have no post-hoc audit that reports where, in the song, the grid looks wrong, nor any check
  that is independent of Beat This.
- **Build:** `lean/gridaudit.py::audit(grid, drums_or_mix, rate, sections)` returns a table {section, on, half, even, odd, best_shift_ms, flags} and a
  `grid_qa` field in the analysis JSON. Use the drum stem as the onset source (cleaner than their mix). Customer-facing: a "check this part" marker
  on the waveform when a flag is raised; internal: `Finding`s for the ears critic.
- **Test:** synthetic songs with truth: (a) kicks on grid, no flags; (b) grid shifted half a beat, "half" flag; (c) kick only on 1 and 3, "second
  beat" flag; (d) one section drifts 40 ms, "shift" flag with the shift within 10 ms; (e) a section with no kick raises nothing (skipped).
  Real-track check later against hand-annotated downbeats if the owner provides any.

### F8. Tempo-octave guard from half-beat energy (P2, S)
- **Theirs:** `analyze_song.py:68-77`. When the found tempo is under 90 BPM, measure mean onset strength at the half-beat positions relative to the
  track mean. At or above 1.5 x it doubles the tempo (a 144.5 BPM song read as 72.3 in their tests), with a printed note and an override
  (`--bpm`). The reasoning: on a doubled grid every real beat is still a grid line; on a halved one half are missing.
- **Ours:** grep for octave/half-tempo handling in `src/djai/lean` finds none in grid code. `build_grid` has a double-time guard on bar length
  (`grid.py:166`), `comb_fit` tolerates double-time detections. No explicit tempo-octave test.
- **Build:** one flag inside F7 (`tempo_octave: "half_suspect" | "double_suspect"`) using the same thresholds as a start, plus a rule in the Mix
  planner that does not match a half-suspect track against a normal-tempo one without a warning. Do not auto-change the BPM.
- **Test:** synthetic 144 BPM track with a kick on 1 and 3 plus offbeat hats, grid at 72: flagged; correct grid at 144: not flagged; true 70 BPM
  ballad with nothing on the half beats: not flagged.

### F9. Drift summary and the integer-BPM snap (P3, S)
- **Theirs:** `analyze_song.py:85-94, 211-219`. Local tempo in 24 s windows every 6 s, searching +-4% in 0.05 BPM steps; windows with under 5% of
  the track's onset energy share are skipped. Decision: a line fit across the song; use a beat map when the trend over the whole song exceeds 1 BPM
  or the residual wobble (standard deviation) exceeds 0.8 BPM. Separately (`:79-81`) a tempo within 0.08 BPM of an integer is snapped and the phase
  re-fitted.
- **Ours:** `refine_grid` (`grid.py:649`) with `tempo_change_points` (`:430`) and `smooth_beats` (`:456`) is per beat and better.
  `Grid.drift_s` is a residual. No integer snap found by grep.
- **Build:** expose a user-readable drift line ("tempo moves 2.3 BPM over the track, steady / drifting") from `tempo_bpm`; add an optional
  integer-BPM snap when the fit is within 0.08 BPM and residual drops no more than 2 ms. Marginal gain; the summary matters more than the snap.
- **Test:** constant-tempo synthetic with BPM 127.96: snapped to 128 with grid error under 1 ms; ramped synthetic: summary reports trend within 0.2 BPM.

### F10. Weak-beat rating (P2, S)
- **Theirs:** `analyze_song.py:217, 260-262`. Mean onset strength at the grid beats under 0.08 (normalised envelope) prints "WEAK BEAT": ballad or rubato,
  cut on phrases and energy, not strict beats.
- **Ours:** `bar_confidence` per bar exists, and `Grid.regular`. We do not summarise "how beat-driven is this track" as one number the Mix planner and
  site can use.
- **Build:** `gridaudit.beat_strength(grid, env)` (0..1, with its method stated) stored in the analysis; the Mix planner prefers phrase-aligned
  overlaps and a longer crossfade below the threshold, and the site labels "loose beat".
- **Test:** click track gives high, a pad-only synthetic gives low, a ballad-like (soft kick every 1.1 s with jitter) gives low; ordering preserved.
- **Limit:** a heuristic score, not a probability. Threshold must be refit on our own tracks.

---

## C. Sections, drops, lyrics

### F11. Per-bar energy classes, drops, builds and countdowns (P1, M)
- **Theirs:** `analyze_song.py:105-134, 237-249`. Per bar: RMS and 30-150 Hz level, each normalised by its track maximum. Novelty at bar i: the
  absolute difference between the mean features of the next 2 bars and the previous 2 bars, summed over both features, multiplied by 1.35 at
  4-bar multiples (prefer phrase lines). Greedy peak picking: strongest first, at least 4 bars apart, stop below 0.25. Each section is classed by
  its mean level and low level: "peak" when level > 0.7 and low > 0.6, "calm" when level < 0.4 or low < 0.15, else "mid" (their kick scale 1/0.35/0). A
  **drop** is a peak section preceded by a non-peak where the low level rises by more than 0.25. A **countdown** point is 8 beats before each drop.
  `timing.py:262-265` stores DROPS, shocks and countdowns as facts and lets the renderer decide what to do.
- **Ours:** `sections.py:440` `boundary_strength` (SSM checkerboard with 4- and 8-bar kernels plus per-stem level steps) and the lyric-driven
  `structure/` modules are much better for finding boundaries. Grep finds **no drop/build concept** and no calm/mid/peak class per section in
  `structure/` or `phrases.py`.
- **Gap:** the DJ product needs "where does the energy arrive?" for Intros (what to keep), Mix (where to bring in the incoming track) and visuals.
- **Build:** `lean/energy_sections.py` run after our section boundaries (not instead of them): per section {level, low, kind}, `drops` (kind peak after
  non-peak with low rise > 0.25, our stems give a cleaner low level than their 30-150 Hz of the mix) and `builds` (the 4-16 bars before a drop where
  level and high-band share rise monotonically, riser noise via spectral flatness up). Output in the analysis JSON and as waveform cues.
- **Test:** synthetic song (intro 8 bars quiet, build 8 bars rising noise, drop with kick+bass, breakdown, second drop): drops within one bar, builds
  start within two bars, kind labels as designed; a song with no drop gives an empty list; the same fixture feeds F4.
- **Priority reason:** biggest functional gap found in the study for DJ-oriented output.

### F12. Musical end of the track (P3, S)
- **Theirs:** `analyze_song.py:224-227`. Last frame where RMS exceeds 25% of the track maximum, snapped to the nearest beat. Everything after is tail or
  end card.
- **Ours:** `mix.add_outro` and outro handling exist (`cli.py:27`); grep finds no generic "last loud beat".
- **Build:** `energy_sections.musical_end(...)`; used to trim silent or fading tails before a mix transition and to flag a very long tail.
- **Test:** synthetic track with 12 s fade; end lands at the beat where level crosses 25%; no tail gives the final beat.

### F13. Windowed transcription that keeps each window's middle (P3, have)
- **Theirs:** `analyze_song.py:137-191`. 30 s Whisper windows with 8 s overlap, each window owns only its middle stretch; junk flagged by
  no-speech probability > 0.6, compression ratio > 2.4 or stock phrases; fragments of one line cut by a window edge are rejoined when the gap is under
  0.5 s. Reason given: whole-song decoding once dropped a verse.
- **Ours:** `lyrics.py:20-46` already transcribes in overlapping windows with compression and no-speech thresholds and skips near-silent vocal windows.
  Ours is comparable. No work except one check: confirm ours rejoins lines split by a window edge (add a unit test if not).

### F14. Real lyrics onto ASR times, with an "estimated" marker (P3, partial)
- **Theirs:** `align_lyrics.py`. Word-level diff between the real lyric and the transcript: matched words keep ASR times; replaced runs of equal length
  map one to one; other runs spread evenly across the time ASR gave them; words ASR never heard spread over the gap between neighbours. Estimated
  words are printed with "~" so a human can check them.
- **Ours:** `structure/alignment.py` takes a reference line list and aligns it; grep finds no per-word "estimated" flag.
- **Build:** add `est: true` on words whose time was interpolated, carry it into the lyrics JSON so the site lyric view (clean/explicit versions)
  can show timing confidence and the mix planner does not cut on an estimated word.
- **Test:** transcript with one mis-heard word and one missing word: matched times unchanged, interpolated ones flagged and inside neighbour bounds.

---

## D. Timing and sync between picture and sound

### F15. Picture may lead sound, never trail it: frame snapping rule (P1, S)
- **Theirs:** `timing.py:302-320`, used by `edl.py`, `render.py:845-848` and `beatsheet.py:77`. Rule: viewers notice sound before picture sooner than
  picture before sound, so an event at song time s is shown on the frame at or before s: the time of the frame is floor(s x fps + 1e-6) / fps (the
  small epsilon stops a time exactly on a frame boundary falling a frame early through rounding). Beat hits use `hit_phase(t) = beat_phase(t +
  HIT_LEAD)`, HIT_LEAD one frame minus a microsecond; section changes are looked up at t + HIT_LEAD. Plain `t >= beat(k)` switches up to one frame late and
  is called out as a bug in their docs. Lyrics, audio-reactive values and lip-sync are exempt (they follow the sound itself). Devices start rising 0.2 s early so the
  panel has settled when the word is sung (`devices.py:1309-1320`); a graphic must stay at least 1.2 s.
- **Ours:** nothing for visuals. Our audio is sample-accurate; any web visual or video preview we add would otherwise get this wrong silently.
- **Build:** `site-v3` shared helper `onFrame(t, fps)`, `hitPhase(t)`, `HIT_LEAD`, plus constants for minimum on-screen time; Python twin
  `lean/reactive.py` using the same functions. Subtract `AudioContext.outputLatency + baseLatency` from the clock the visuals follow. Document the rule in
  `docs/LEAN-PIPELINE.md` when the first visual ships.
- **Test:** table test: events at 0.0, 0.0417 (exactly frame 1 at 24 fps), 0.0416 and 1/3 s map to frames 0, 1, 0, 8; never later than the event; the
  JS and Python twins agree on 1000 random times; latency compensation shifts visuals by the stated amount.

### F16. Audio-to-audio offset finder with drift windows (P1, M)
- **Theirs:** `sync_offset.py`. Where does a clip's own sound sit in the song? Both signals to 16 kHz mono, 10 ms hop, 64-band log-mel, the
  mean over bands removed per frame, each frame scaled to unit length; the clip is slid over the song by FFT cross-correlation, summed over the mel
  bands, averaged over frames. The search window is +-15 s around a known hint (songs repeat bars, so an unconstrained search can lock onto an
  identical bar elsewhere). The estimate is then repeated on every 2 s window of the clip: windows that disagree mean drift. Confidence: above 0.6 is
  solid, under 0.4 rejects (nothing saved: the take is not the song). `vocal_match.py` and `lip_check.py` carry the rule that a **constant** offset is a
  property of the file and a **changing** one is drift needing per-shot handling; and the skill records an incident where a "correction" of 0.36 s
  to a file that was already in sync had to be undone (`SKILL.md:601-606`).
- **Ours:** `mix/align.py` aligns two decks by 2-9 kHz hits (+-30 ms nudge, +-100 ms grid phase). `hear/match.py` exists for a different job. Grep finds no
  general "where does audio B sit in audio A, and does it drift" tool. We have a stated need: clean and explicit versions, stem packs that must sum to
  the master, stretched renders that must not drift.
- **Build:** `lean/align_audio.py`: `coarse_offset(a, b, hint=None, search_s=15)` returning offset seconds, similarity and per-window offsets.
  Used for (1) aligning the clean and explicit masters of the same song so lyric edit points transfer; (2) QA that each stem pack file starts at the
  same sample as the master; (3) checking a stretched render keeps the beat grid (offset trend across windows = drift in ms per minute).
- **Test:** synthetic and a real short clip: known shift of 0.123 s found within 10 ms; added 0.5% time stretch gives window offsets rising linearly and the
  summary reports the slope; unrelated noise returns similarity under 0.4; a repeated 4-bar loop with a hint picks the hinted repeat.
- **Priority reason:** it unlocks three product checks with one component.

### F17. Constant offset versus drift, and "do not fix what is in sync" (P2, S rule only)
- **Theirs:** `lip_check.py:7-26`, evals #4 (`remake-keeps-original-sync`), `SKILL.md:601-611`. Rule of conduct: when the user sees the original in
  sync, its timing is final; do not measure or save an offset; ask first. Whisper word times from a mix were seen up to a third of a second off, from
  a clean vocal stem within 0.03 s (`analyze_song.py:9-11`).
- **Ours:** `structure/onsets.py` refines word starts against the vocal envelope. We already use stems for word times.
- **Build:** a test, not code: `tests` asserts every word time used for an edit point comes from the vocal stem path (provenance field on words) and
  that any correction applied to a source is logged with its measured value and the evidence. Prevents silent "fixes".
- **Test:** build a fixture where the source is already in sync and assert the pipeline applies a 0 ms correction and logs "no change".

### F18. Container timing versus content timing check (P1, S)
- **Theirs:** `conform.py:36-56`. Compare the stated frame rate with the real one from packet timestamps ((frames - 1) / span) and the share of gaps
  that differ from the median by more than 20%; a file whose clock lies is rewritten so each source frame appears once. Reason: such clips stutter and
  every later measurement is off.
- **Ours:** `audio_io.py:45-55` handles the MP3 encoder delay on decode (ffmpeg trims it using the LAME/Info header). Nothing compares the decode our
  analysis used with what the customer's browser plays.
- **Gap (our own extension):** the beat grid is computed on our decode, the site streams a different encode in the browser's decoder. A start offset
  of tens of milliseconds (encoder priming, missing gapless header) would shift every click and visual from F6 and F15.
- **Build:** at analysis time record `decode_start_offset_ms` for the delivered stream format (encode the stream version, decode it the browser way
  with ffmpeg's no-trim flags and compare onset position to the analysis decode via `align_audio.coarse_offset`); store it in the analysis JSON; the
  site adds it to its grid overlay.
- **Test:** generate AAC and MP3 test files with and without a gapless header; measured offset matches the known priming length (e.g. 1105 samples for
  MP3 at 44.1 kHz) within 2 ms; a header-less file reports the offset, a header file reports about 0.

---

## E. QA tooling for rendered pictures (previews)

### F19. Cheap render QC on a 64x36 greyscale proxy (P2, S)
- **Theirs:** `qc.py:20-55`. Frames downscaled to 64x36 grey. Black frame: mean < 6/255. Frozen run: frame-to-frame difference < 0.15, 10 frames or more.
  "Flash frame": one or two frames that differ from both neighbours by more than 6 while the neighbours differ from each other by less than a third
  of the smaller jump; adjacent hits merged within 2 frames; first second ignored; end ignored. Every hit is a place to look, not an automatic failure.
- **Ours:** `ears/` critics check audio only. No picture QC; site tests exist in `site-v3/test`.
- **Build:** `lean/viz_qc.py` working on arrays of frames (so it is unit-testable without ffmpeg) for any preview/clip we render or capture from the site
  player (Playwright captures). Same thresholds as a start.
- **Test:** synthetic frame sequences: 3 black frames flagged, a 12-frame static run flagged, a one-frame white pop flagged, a deliberate two-frame
  hold on a cut not flagged, a normal moving sequence returns nothing.

### F20. Beat contact sheet (P3, S)
- **Theirs:** `beatsheet.py:74-81`. One thumbnail per beat (or half beat, or per bar with a step argument), taken on the frame that shows the beat
  (the F15 rule), tiled four across, to see whether the picture lands on the beats around a drop.
- **Ours:** `ears/beats.py` measures flam numerically; the waveform PNG shows beats. No picture of "each beat of an overlap".
- **Build:** `render_png`-style strip: for each beat in an overlap, a small tile of both decks' low-band and 2-9 kHz envelope folded about the beat,
  coloured by which deck, so a flam is visible. Internal evidence for the critic, optional for the customer.
- **Test:** image size equals tiles x tile size; with a synthetic 20 ms flam, the two deck traces are offset in the tile by the right number of pixels.

### F21. Text legibility and read-time rules (P2, S)
- **Theirs:** `contrastcheck.py:5-45` (WCAG relative luminance, contrast ratio (L1 + 0.05)/(L2 + 0.05); type over picture needs 3:1 large and 4.5:1
  under 2.5% of frame height; panels need 1.5:1 against the surroundings; the worse side of the surroundings is used; a failing element must last 0.25 s to
  count) and `readcheck.py:5-25` (on-screen time at least 0.4 s for one or two words, else 0.75 x (0.5 s + 0.3 s per word), a card 1.2 s; text at least 2% of the short
  side; safe margins 4% sides, 5% top/bottom, 8%/14% on vertical output).
- **Ours:** none; `site-v3` text sits over a three.js canvas (`world/live.js`) and the lyric view will show timed lines.
- **Build:** (a) a Playwright test in `site-v3/test` sampling the canvas pixels under each text block and asserting 4.5:1; (b) a lyric display rule in the
  lyric view: minimum hold from the read-time formula, applied when line durations are shorter, lines merged with the next if still too short.
- **Test:** (a) contrast function against known WCAG pairs (black/white 21:1); (b) a one-word 0.2 s line is held to 0.4 s; a six-word 1.0 s line is held to 1.7 s without overlapping the next line start by more than one line.

---

## F. Visual effects driven by audio (every one found)

Inventory from `render.py`, `fx_examples.py`, `particles.py`, `effects-ideas.md`: beat-locked punch-in zoom; bloom pushed by kick and by loudness; chromatic
aberration pushed by the pulse; drop flash (quadratic fade over 0.55 s) and shockwave (ring radius 1.6 x elapsed/1.3 s, width 0.12, amplitude falling linearly,
amplitude 0.09 default); light leak sweeping across each bar; rim glow on kicks; embers lit by hi-hats; generative backgrounds (sky bands, grid, tunnel, ring and
palette cycling) scaled by kick and loudness (`render.py:146-161`); depth treatments that cycle per beat; tracked screens; type that acts out its word;
panels timed in beats. Those that fit a stream-only audio site and DJ previews:

### F22. Bar-phase sweeps and held hit moves (P2, S)
- **Theirs:** `fx_examples.py` light leak: bar phase = (beat index mod 4 x BEAT + seconds since beat) / (4 x BEAT), brightness 0.55 x exp(-3.5 x phase), x position
  -0.2 + 1.4 x phase, off in calm sections. Their rule on accents (`effects-ideas.md`): a picture-wide accent must be held half a beat or more, because one or two
  frame flashes were tested and "read as render glitches"; cuts follow the words, punctuation follows the drum.
- **Ours:** none.
- **Build:** two preview primitives driven by our Grid: a bar sweep (a light that traverses one bar and resets exactly on the downbeat, so the viewer sees
  the bars and phrases), and a held hit (flash/ring about 0.5 beat long) on detected drops (F11) and on mix transition points. The ring shape constants
  above are a starting point.
- **Test:** sweep position equals 0 at downbeat frames and 1 at the next, on a drifting grid; hit envelope is at least 0.5 beat above 0.1 and starts on the
  F15 frame; calm sections produce no sweep.

### F23. Stateless, seek-safe generative visuals (P2, M)
- **Theirs:** `particles.py:46-81`. A particle's position is a closed-form function of (index, life number, age, time) with a sine-hash random in place of
  a random generator; nothing is simulated frame to frame. The renderer can jump to any time (a vertical cut that starts at the drop renders the same as the full video).
  Bursts are lists of song times; brightness is a function (t, features) -> gain, so any envelope can drive it. The placement engine of `overlay.place` likewise
  documents that a render starting mid-song must lay out the same as a full one.
- **Ours:** `site-v3/concepts` scenes are time-based; seeking behaviour of reactive parts is not specified.
- **Build:** rule for all reactive visuals: pure function of (t, features), no accumulated state, so scrubbing the stream player and a mid-track start give the
  same picture. Particle/spark primitive following that pattern for the Intros preview (sparks on snare onsets from F3).
- **Test:** render frame at t after a cold start equals the frame at t after playing from 0 (pixel difference zero, headless WebGL or a CPU reference); jumping
  back and forth in time leaves no residue.

### F24. Gating effects by section energy and a per-frame budget (P3, S)
- **Theirs:** `render.py:848` and `overlay.kick_level`: effects are scaled by the section's kick level so calm parts stay clean and drops hit. `devices.py:1300-1335`
  `Plan.BUDGET` keeps at most one hero, two marks, two micro rows, three stickers on screen per frame, dropping the oldest. `effects-ideas.md`: "one strong overlay carried
  through the whole video beats five busy ones".
- **Ours:** none; the owner already requires atmosphere that is never a progress meter (`site-v3/src/app/world/live.js:1-9`).
- **Build:** the preview component takes one `intensity(t)` from `reactive.pulse` and a budget of simultaneous effects; a unit test fails a preview spec with more
  than the budget.
- **Test:** a spec listing six simultaneous effects is rejected; calm sections give intensity under 0.05.

---

## G. Evals and test design

### F25. Process evals with negative expectations, and a synthetic-song smoke test (P1, S)
- **Theirs:** `evals/evals.json`. Six cases, each {prompt, input files, expected output, a list of one-sentence expectations}. They test behaviour in order
  ("runs gridcheck after analyse and hands over the click file", "does not generate or render before an explicit go", "does not measure or save an offset"), include a
  **negative case** built from a real incident (#4), a resume-from-notes case (#5) and a style case (#6). `engine/scripts/smoke_test.py` builds a throwaway
  project from a synthetic song (24 s, 120 BPM, four quiet bars then kick and hats) and test-pattern clips, runs the whole pipeline and asserts each step exits
  cleanly, writes what it should, finds the tempo and renders to the song's length.
- **Ours:** 108 test files, a `golden` folder, ears calibration. Acceptance is automated only (owner verifies nothing).
- **Build:** (1) a shared **truth-fixture generator** `tests/fixtures/synth_song.py`: a song with known bpm, t0, bars, sections, drops, a drift option, a half-time
  option and a missing-kick option, returning the truth beside the audio. All of F6 to F12, F15 and F16 use it. (2) every past incident becomes an automated
  regression case with the fixture and an assertion of what must not happen (as in their #4).
- **Test:** the generator's truth matches its own audio (an independent onset detector finds the stated beats within 5 ms); two seeds give different audio, same truth.

---

## Not taken (and why)
- Person mattes, depth maps, face/head tracking, lip-sync mouth crops, screen tracking, archive.org search, budget ledger, font and type tools: video-editor
  functions with no counterpart in Sonobolt. The face-clearing **placement engine** (candidate bands, scales 1 / 0.85 / 0.72 / 0.6, blocks scheduled between cuts) is a
  possible model for placing section and cue labels on the waveform without overlap; low priority (P3), not specified here.
- Their tempo/beat detector (autocorrelation + sum-over-grid + librosa DP tracker with `tightness=300`) and per-bar novelty sectioner: ours are stronger (Beat
  This, comb fit, SSM checkerboard, lyric structure).
- `models.py`: pinned-checksum anonymous model download. We already pin our own models.

## Top 5 to build first
1. **F6 Hear the grid** (`lean/gridclick.py` + `site-v3` analysis view, WebAudio, no extra audio file). Smallest build for the largest trust gain.
2. **F7 + F8 grid audit** (`lean/gridaudit.py`, `grid_qa` in the analysis JSON, ears critic findings). An independent witness for the grid, with octave flags.
3. **F11 energy classes, drops, builds** (`lean/energy_sections.py`, after `sections.py`/`structure/`). The biggest missing concept for Mix and Intros.
4. **F4 + F15 + F1/F2 reactive track and timing rules** (`lean/reactive.py` + the `site-v3` timing helper). The shared signal for Mix and Intros preview visuals, with
   the "picture never trails sound" rule and output-latency compensation.
5. **F16 + F18 audio alignment and decode-offset check** (`lean/align_audio.py`). Clean/explicit alignment, stem-pack sum QA, drift in stretched renders, and the
   browser-versus-analysis start offset.

Build with all of them: **F25 truth-fixture generator** (`tests/fixtures/synth_song.py`) so every feature above has automated acceptance on day one.

## Limits of this study
Read by hand against the cloned source; nothing run, no measurements of their detectors on our tracks. Their numbers (thresholds, decay constants) are starting
values for our tuning, not validated claims. "We lack X" statements come from grep of `src/djai/lean` and a reading of the named files; a missed existing
implementation is possible, check before building.
