# Intros v2: plan

Written 4 December 2026 on branch `claude/intros-v2-plan-20261204`. **Docs only.** Nothing here is built, measured on
our songs or listened to. Every constant is tagged with where it comes from (section 2); only the owner's recipe
constants are decided, the rest are proposals that the tests in section 4 will check, not calibrate.

Inputs read: PR #311 (`claude/quirky-albattani-c1g46s`: `intros.py`, `native_intro.py`, `intro.py`, `intro_rules.py`,
`intro_flags.py`, `confirmed.py`, `cli.py`, the PR body), `docs/research/deep/BUILD-LIST.md` (branch
`claude/build-list-20261203`) and the merge train PR #404 (`claude/peaceful-mayer-5lwyub`). `file:line` for #311 refers
to that branch, for the train to its branch. Owner decisions: ledger DJAI-371 (4 Dec 2026), as relayed by the
coordinator; this PR does not touch the ledger or the checklist.

Owner decisions, as the plan uses them:

1. **Anchor.** After the drum intro the song plays from its first rhythmic downbeat, `B_groove`, not from the first vocal.
2. **Club edit by default.** Beatless skits and pads before `B_groove` are skipped. A `--full-intro` mode keeps them.
3. **Automated acceptance only** (DJAI-352). The owner does not listen. Reports say "implemented", "measured on these
   songs" and "listening accepted" separately (AGENTS.md); this plan can only ever reach the first two.
4. **No junk.** Reuse existing modules, no duplicates, and remove what the new anchor makes dead.

## 1. Recipe step by step: #311, the train, the gap, the change

"Train" = what PR #404 adds. Target paths are under `src/djai/lean/`. New files are `intro_anchor.py` (steps 1-4 and
the length rule) and `intro_loop.py` (loop, splice use, polish). Gaps are numbered G1-G13: **13 gaps**, 10 from the
recipe steps and 3 (G11-G13) that the owner decisions imply. Two recipe steps are deliberately not built (rows 5, 7).

| # | Recipe step | #311 today (file:line) | Train adds | Gap | Exact change (target: function) |
|---|---|---|---|---|---|
| G1 | 1a. First audible sample above -50 dBFS, 10 ms RMS / 5 ms hop | Nothing measures the file start. The cue is the first vocal: `cli.py:162` `cue = rec["first_vocal_bar"]`. Near-silence is tested per bar only (`native_intro.py:385`, mix bar >= median - 30 dB). The only silence check is the *tail*, sample level -60 dBFS (`intro_flags.py:26,142`). | `analysis/audit.py` `silence_report` / `frame_valid` / `window_valid`: floor -70 dBFS (a convention for tempo windows), 0.1 s non-overlapping frames, `lead_s`. `analysis/preflight.py`: `lead_s`, `edge_silence`. | The audit's floor and frame size are not the owner's; it has no overlapping hop and no sample-level answer. | `analysis/audit.py`: add `first_audible_s(x, rate, floor_db=-50.0, win_s=0.010, hop_s=0.005)`. It returns the first sample, inside the first window above the floor, whose absolute value is at least the floor. The -70 floor of `silence_report` stays for window validity (different job, different constant, no duplication of code). |
| G2 | 1b. B0 from the beat/downbeat model on the first 30 s; start within 150 ms of B0 is clean; a pickup keeps B0 as the anchor and is overlaid on the last intro bar | No B0, no clean-start test. A pickup exists only as the vocal stem in the last half bar before the *cue*: `intro.py:283` `vocal_pickup`, `native_intro.py:225` `bar_pickups` (`PICKUP_BAR_FRACTION` 0.5, line 115), overlaid by `intro.py:417` (`assemble_prefix` `preroll`) or kept in place by `build_native_intro` (line 576). | `grid.estimate_beats` pads a hot start by 50 ms (`analysis/timeline.py` `pad_hot_start`, BUILD-LIST 3), so beat 1 of a song that starts at full level is not swallowed. `analysis/attack.py` `place_on_attack` (BUILD-LIST 1) puts B0 on the 10 % attack rise. `analysis/downbeat_evidence.py` `start_of_music_prior` (BUILD-LIST 8) scores a start-of-music downbeat. | No code relates the first audible sample to B0. | `intro_anchor.py`: `start_class(first_audible_s, b0_s, bar_s)` returns `clean` (|first_audible - B0| <= 150 ms), `pickup` (B0 - first_audible > 150 ms and <= half a bar) or `lead_in` (longer: not a pickup). B0 is the first downbeat of the track's grid, attack-placed (`attack.place_on_attack`). The pickup span `[first_audible, B0)` is the source mix, unmodified, overlaid on the last intro bar by `intro_loop.render_loop`. Reuse `bar_pickups` logic only for the case `B_groove > B0` (vocal-stem pickup before the groove bar, see rule 4 below), moved here. |
| G3 | 1c. `B_groove` = first downbeat whose drum-stem bar RMS >= 0.4 x the song's median bar drum energy, spectral flux as support | The nearest thing is `native_intro.py:386` `drum_floor` = p90 of drum bar levels - 25 dB (about 5.6 % of the p90 amplitude, a different and much looser test) used inside a window search. `native_intro.py:271` `effective_cue` finds the first *sung* entry after the groove starts, not the groove. Kick hits: `kick_slots`/`kick_hits` (lines 141, 155; `GROOVE_MIN_KICKS` 2, line 124). | `mashup.py` `analyse` (per-bar `drums_db`, `bass_db`, `vocal_db`), `vocal_activity`; `analysis/gridaudit.py` `band_flux` (kick band 20-150 Hz); `analysis/onset_odf.py` `peaks`. | No groove-anchor detector exists. | `intro_anchor.py`: `groove_bar(drums_db, kick_hits, onset_peaks, b0_bar)`: first bar `b >= B0` with `drums_db[b] >= median(drums_db) - 7.96 dB` (0.4 x amplitude) **and** support (>= 2 kick-band hits, or >= 4 drum-stem onsets in the bar) **and** the same for bar `b+1`. `kick_slots`/`kick_hits` move here from `native_intro.py` unchanged. Per-bar levels from `mashup.analyse` on the rigid grid. |
| G4 | 2. Grid: tracker downbeats, downbeat-interval std < 5 ms | One boolean, `grid.regular` (`cli.py:166`, `grid_regular` gate in `find_native_intro`), from a residual-std test of 25 ms (`grid.py` `build_grid`). | `analysis/beat_grid.py` `stability_table`, `lock_static`, `decide` (static or dynamic, with a reason); `analysis/tempo_map.py` `segments` and `tempo_change_flags` (BUILD-LIST 12, 13); `analysis/gridaudit.py` `audit` (`grid_qa`); `analysis/attack.py`. Beat This beats are frame-quantised at 20 ms (`beat_grid.py:33`), so **raw tracker downbeats cannot pass a 5 ms std**. | The 5 ms test exists nowhere, and measured on raw tracker times it would fail every song. | `intro_anchor.py`: `grid_window_check(attack_downbeats_s)` returns the std of attack-to-attack downbeat intervals, in ms, over a window; the downbeats are `attack.attack_times` of the drum stem at the grid downbeats. Applied to (a) the chosen loop window, (b) the first 8 bars after the anchor, (c) the whole song as a flag. Pass = std < 5 ms. A song whose `beat_grid.decide` says `dynamic` or whose windows (a)/(b) fail is flagged `live_drift`; the window may move, otherwise the song is refused with that reason (no warp, see row 5). |
| 5 | 2b. Optional: warp live drift to a rigid grid | Not present. | BUILD-LIST 23 (`stretch.warp_keyframes`) is **not built**. Owner note: keyframe warp failed on FFmpeg block timing. | Deliberately none. | **Not in v2.** Live drift is detected and flagged (G4), never repaired. Revisit only if a measured number of private-release songs are refused for it (section 4, T9). |
| G6 | 3A. Loop source: score every 4-bar window of the drums (+bass) stem by drum energy / transient density minus vocal bleed; pick the best | `intro.py:131` `select_donor`: 4-bar windows on the chorus bar phase (`(k - phase_bar) % 4`), score at `intro.py:207`: 2.0 x repetition - coupling - 0.15 x drum deficit - 0.2 x drum spread - 0.12 x vocal level + **3.0 x harmonic fit to the cue** - seam terms, +1.5 for the 4 bars before the cue (`intro.py:220`), -100 for a tempo mismatch with the cue bars > 2 % (`intro.py:232`). The bed is drums + bass + a restrained OTHER (`intro_audio.make_intro`), with a 4-tier vocal-bleed policy (`full`, `other_down`, `drums_bass`). The vocal reference is recomputed locally (`intro.py:196`). | `mashup.vocal_activity` (50 ms, p95 - 15 dB and > -45 dBFS) and `mix/report.vocal_active` (same rule). `analysis/onset_odf.py` `peaks` for transient density. `analysis/sections.py` for a drop. | The scoring is keyed to the first vocal (cue), uses melody (OTHER) and has no transient-density term. | `intro_loop.py`: `score_windows(stems, rigid_grid, anchor_bar)` and `pick_loop(...)`. Windows start on any bar (no `phase_bar`); content = `drums + bass` only. Score = z(drum RMS) + z(onsets per bar) - bleed, where bleed = share of 50 ms frames of the vocal stem that `mashup.vocal_activity` marks active inside the window, plus #311's `drum_vocal_coupling` (`intro.py:80`, kept). Kept from #311: repetition, spread, dead-air gap, seam excess (`select_donor`). Re-targeted: `harmonic_fit` and `tempo_mismatch` compare against the **anchor** bars `B_groove..B_groove+3`, not the cue; harmonic fit uses bass chroma only (no OTHER). Removed: the `other_down`/`full` tiers (a drums + bass bed needs no melody policy), `pre_cue` bonus, `phase_bar`. No "drop" bonus: the owner says the post-drop window often wins, so the test records where winners land (T6) and does not force it. |
| 7 | 3B. Method B: band-energy fallback without stems | Not present. | n/a | None: stems are always present. | **Not needed.** No stems = refusal row `no_stems`. No code. |
| G8 | 4. Length: 8 bars hip-hop/pop/reggaeton/trap, 16 house/techno/EDM/trance | `INTRO_BARS = 8` (`native_intro.py:85`; `mix.deck.INTRO_BARS`, every deck). The loop is 4 bars twice (`intro.py` `prepare_track`). | `analysis/genre_record.py` (`family`, `margin`), `analysis/bpm_priors.json` (`genre_margin_floor` 0.15), `genre_rules.json` family list. | No genre-to-length rule. | `intro_anchor.py`: `intro_bars_for(family, margin, bpm)` with the table in section 2, rule 6. `intro_loop.render_loop` repeats the 4-bar window `N/4` times. `INTRO_BARS` stays untouched for Mix decks. |
| G9 | 5a. Splices at every loop seam: 5-10 ms equal power, placed 5-10 ms before the downbeat transient | `LOOP_XFADE_BEATS = 0.25` (`intro.py:51`), i.e. 1/16 bar = about 117 ms at 128 BPM, raised-cosine from the phrase tail into the source preroll (`intro.py:308` `smooth_loop_seam`); a 3 ms ease when the preroll is unusable ("direct"). Not tied to a transient. | `fades.py` `crossfade_gains(n, rho)` (equal power at rho 0, equal gain when coherent), `crossfade`, `declick` (5 ms); `analysis/attack.py` `attack_times` (10 % rise) to find the transient. | Seam is 15x longer than the owner's, not aligned to an attack. | `fades.py`: add `splice_at(out_audio, in_audio, rate, attack_s, *, length_ms=8.0, lead_ms=7.5)`: crossfade of `length_ms` that **ends** `lead_ms` before `attack_s`, using `crossfade_gains` with the measured correlation. Loop seam uses it at attack-placed downbeat `d_k` of the window start; the incoming clip is the source audio just before the window, so the kick attack itself is never inside the fade. `smooth_loop_seam` and `LOOP_XFADE_BEATS` are not used by v2. |
| G10 | 5b. Splice at the hand-over into the song | `intro.py` fade-out of 1/16 bar then body from the cue with a 3 ms fade-in (`intro.py` `fin = int(0.003 * rate)`); native path: sample-identical, no splice (`native_intro.py:576`). | same | Fade length and placement. | `intro_loop.render_loop`: the last loop bar hands over with `splice_at` ending `lead_ms` before the **attack** of `B_groove` (attack-placed). The song is sample-identical from the end of the splice on; before it, the song's own audio (skipped section) fades in for `length_ms`. |
| G11 | 6a. Mute the last 1-2 beats before the song enters | Riser in the last half bar, off by default (`native_intro.py:488` `add_intro_riser`, DJAI-319); generated path adds a final-bar roll `intro_audio.py:162,228` (`make_intro` `transition_lift`, `source_drum_sweep` line 59). | `fades.declick` 5 ms. | No mute. | `intro_loop.apply_polish(loop, bar_s, beats, mute_beats)`: zero the loop bed over the last `mute_beats` beats before the hand-over (1 for 8-bar intros, 2 for 16-bar: rule 9), 5 ms `declick` at the mute start. The pickup overlay (G2) is added after the mute, so it is never muted. |
| G12 | 6b. Optional HPF sweep 20 -> 250 Hz over the last 2 beats | None. | BUILD-LIST 28 (automation curves, PCHIP every 64 frames) is not built. | No sweep. | `intro_loop.apply_polish(..., hpf_sweep=False)`: when true, 2nd-order Butterworth HPF, cutoff exponential 20 -> 250 Hz over the 2 beats immediately before the mute, cutoff updated every 64 frames (the BUILD-LIST 28 cadence; use the item 28 helper if it has merged, else a 10-line local function that item 28 later replaces). Default **off**. |
| G13 | Mode switch: club edit vs full intro (decision 2) | None; #311 always starts the song at the first vocal and drops everything before the native window (`native_intro.py:576` `dropped_frames`). | n/a | No mode. | `intros.py` `run_intros(..., full_intro=False)`, CLI `--full-intro`. Club: song from `B_groove`. Full: see rule 5 and open question 1. |
| G14 | (implied) Start of the exported file | 6 ms raised-cosine fade-in on the first samples (`intros.py:31,56`, DJAI-322). | n/a | The loop's first kick would sit inside that fade. | `intro_loop.render_loop` starts the output 10 ms before the first loop attack, so the 6 ms fade ends before the transient. `fade_in` itself is kept. |
| G15 | (implied) Level of the loop against the song | `intro.py:381-402`: loop gain = min(groove 75th percentile, verse + 4 dB), capped under the song peak - 1.5 dB (`BED_PEAK_MARGIN_DB`). | `mashup.analyse` `drums_db`, `bass_db` | Reference is a verse after the cue. | `intro_loop.loop_level_gain`: gain so the loop's drums + bass bar RMS equals the song's drums + bass RMS over the first 4 bars after the anchor (same stems, same measure); keep the peak cap. |

(The numbering skips 5, 7 on purpose; G15 is the 13th gap counted by G-number if rows 5 and 7 are excluded:
G1-G4, G6, G8-G15 = 13.)

## 2. Decision flow: silence to anchor to loop to length to splices to polish

Constants carry a source tag: **[owner]** the owner's recipe, **[train]** an existing constant in PR #404,
**[#311]** an existing uncalibrated engineering policy in #311, **[mine]** a value proposed here, no data behind it
yet. No constant below is marked "measured": nothing has been measured on our songs, and the tests in section 4 are
what will produce the first numbers.

**Rule 1: first audible.** Mono mean of the file. RMS over 10 ms windows, hop 5 ms. `t_audible` = first sample inside
the first window above -50 dBFS whose absolute value is >= -50 dBFS. If a 100 % digital-zero file or no window
qualifies: refuse (`silent_file`). `-50 dBFS` [owner]; `10 ms / 5 ms` [owner]. The -70 dBFS floor of
`audit.silence_report` [train] stays for tempo-window validity only.

**Rule 2: B0 and start class.** Beat/downbeat model on the first 30 s of the file (hot-start padding [train]:
`PAD_MS` 50). B0 = first downbeat, moved onto the 10 % attack rise within +-15 ms (`attack.FRAC` 0.10,
`SEARCH_MS` 15 [train]). `|t_audible - B0| <= 150 ms` = `clean` [owner]. `t_audible < B0 - 150 ms` and
`B0 - t_audible <= 0.5 bar` = `pickup`: **B0 stays the anchor**, the span `[t_audible, B0)` is overlaid on the last
intro bar [owner]; the 0.5 bar limit [#311 `PICKUP_BAR_FRACTION`]. Longer = `lead_in`, handled by rule 4.
`t_audible > B0 + 150 ms` cannot happen on a correct grid; flag `grid_after_audio` and refuse.

**Rule 3: grid check.** Over the first 8 bars from the anchor and over the loop window (rule 7): std of
attack-to-attack downbeat intervals < 5 ms [owner]. On the whole song, `beat_grid.decide` mode `static`
[train] and no `tempo_change_flags` [train] inside either window. Fail: flag `live_drift` or `tempo_change`; a different
window is tried (rule 7); if none passes, refuse with that reason. No warp [row 5].
Tracker quantisation 20 ms [train, `beat_grid.QUANTISATION_MS`] is why the std is taken on attack times, not tracker times.

**Rule 4: `B_groove`.** Per-bar drum-stem RMS from the rigid grid. Bar `b >= B0` qualifies when drum RMS >= 0.4 x the
median bar drum RMS over all bars [owner; read as amplitude = -7.96 dB, open question 2] **and** support:
>= 2 kick-band hits [#311 `GROOVE_MIN_KICKS`] or >= 4 drum-stem onsets [mine]. `B_groove` = first `b` where bars `b` and
`b+1` both qualify [mine: one impact must not be the anchor]. `B_groove == B0` is the normal case. If `B_groove > B0`:
bars before it are a skit/pad/spoken lead (skipped in club edit); a vocal pickup in the last half bar before
`B_groove` (vocal stem above the song's vocal floor, running up to the bar line, `intro.vocal_pickup` rule
[#311]) is overlaid on the last intro bar, nothing else from the skipped part is. No qualifying bar: refuse
(`no_groove`).

**Rule 5: mode.** Club edit [owner, default]: output = intro + song from `B_groove`. `--full-intro` [owner]: output =
intro + the song from `t_audible - 10 ms` to its end, skit/pad/lead-in kept; the intro still hands over at the
anchor's tempo; the hand-over splice sits at `t_audible` (a fade of the song's first audio), because a beatless
opening has no attack to align to. Whichever mode, the song after the hand-over is sample-identical to the source.

**Rule 6: length.** `N = 16` for families `house`, `techno`, `edm` [owner; "trance" has no family in
`genre_rules.json`, it is read as `edm`] and, as my extension, `dnb`, `dubstep`, `amapiano` [mine]; `N = 8` for
`hip_hop`, `pop`, `reggaeton`, `trap` [owner] and, as my extension, `rnb`, `rock`, `metal`, `ballad`, `latin`,
`afrobeats`, `arabic` [mine]. Genre margin < 0.15 [train `genre_margin_floor`] or unknown family: 8 [mine]. If
`N = 16` would exceed 40 s (BPM < 96) use 8 [mine]. The families are the 17 keys of `genre_rules.json`.

**Rule 7: loop source (method A).** Stems `drums + bass`. Every 4-bar window `[k, k+4)` with `k + 4 <= B_groove` is *not*
required: windows may lie anywhere in the song, because stems are separated and the loop is copied out. Candidate
filter: window grid check (rule 3); tempo within 2 % of the anchor bars [#311 `tempo_mismatch` 0.02]; no gap > 15 dB
under its mean [#311 `DONOR_MAX_GAP_DB`] nor below -45 dBFS [#311 `DONOR_MIN_WINDOW_DBFS`]; drum spread <= 6 dB
[#311 `DONOR_MAX_SPREAD_DB`]; repetition >= 0.5 [#311 `DONOR_MIN_REPETITION`]. Score = drum RMS and onsets-per-bar (z over
the candidates) minus bleed (share of 50 ms vocal-active frames [train `vocal_activity`], plus
`drum_vocal_coupling` over 0.15 [#311 `COUPLING_OK`] at weight 5 [#311]) plus 3.0 x bass-chroma fit to the first 4 anchor bars
[#311 weight, uncalibrated] minus seam excess over 3 dB at 0.15 [#311]. The weights of the two new terms
(drum z, onset z) are 1.0 each [mine]. Highest score wins; ties go to the earlier window. No candidate: refuse
(`no_loop_window`). Method B is not built.

**Rule 8: loop render and level.** Loop = 4-bar window copied at attack-placed downbeats, repeated `N/4` times, `N` bars
total, at the song's bar length. Gain per `loop_level_gain` (row G15); peak cap [#311 `BED_PEAK_MARGIN_DB` 1.5].

**Rule 9: splices.** At each of the `N/4 - 1` loop seams and at the hand-over: crossfade length 8 ms [owner 5-10, my
pick]; it ends 7.5 ms before the 10 % attack rise of the downbeat [owner 5-10, my pick]; gains `fades.crossfade_gains` with
measured correlation (equal power when uncorrelated, which is the owner's law; equal gain when the two clips are
the same material, which avoids a +3 dB bump at a loop seam) [train]. Output starts 10 ms before the first attack
(`fade_in` 6 ms [#311 DJAI-322] ends before it) [mine].

**Rule 10: polish.** Mute the last `m` beats of the loop bed before the hand-over: `m = 1` for `N = 8`, `m = 2` for
`N = 16` [owner 1-2, my pick per length]; 5 ms `declick` at the mute start [train]. Pickup overlay added after
the mute. Optional HPF sweep, off by default [owner "optional"]: 20 -> 250 Hz [owner] over the 2 beats before
the mute [mine], exponential in frequency [mine], cutoff updated every 64 frames [train item 28].

**Rule 11: export.** Uniform gain so the true peak is -3 dBTP, no compression or limiting [#311 `CEILING_DBTP`]; MP3 + JSON
+ markdown report; per-song failure never stops the batch; `--resume` as in #311. Minimum song length 60 s
[#311 `MIN_SONG_SECONDS`, enforced before stem separation].

## 3. What of #311 changes or goes (no junk)

#311 adds 3,993 lines in 31 files. Under the new anchor most of the native-intro machinery has no job:

| Item | Where | Action | Why |
|---|---|---|---|
| Native intro finder and builder (windows ending on the first vocal, kick-copy, fill to 8, native riser) | `native_intro.py` (686 lines): `find_native_intro` 342, `build_native_intro` 576, `find_kick_loop` 166, `kick_layer` 187, `passage_loop`, `intro_equivalents`, `add_intro_riser` 488 | **Remove.** Keep and move: `kick_slots`, `kick_hits` (to `intro_anchor.py`), `bar_pickups` logic (rule 4 pickup), `measure_intro_seam` 541 (generalised from 8 bars to N, used as an acceptance metric, section 4) | The song no longer starts at "the 8 clean bars before the first vocal"; the intro is always a drums + bass loop, so there is no native passage, no fill and no kick to copy in |
| `effective_cue`, `ENTRY_*`, `CUE_*`, `MAX_ENTRY_BAR` | `native_intro.py:271` | Remove | Everything is keyed to the first sung entry |
| Riser (`pick_riser`, `riser_gain`, `add_intro_riser`, `RISER_*`, `intro_riser` args of `build_deck`) | `native_intro.py`, `cli.py:129-141,195` | Remove | Off by default since 1 Dec; replaced by the mute (row G11). The `fx` bank stays for Mix |
| `confirmed.py`, `confirm-requests` / `confirm-apply`, `analyze()` hook | `confirmed.py` (154), `cli.py`, `analyze.py` (17 lines), 2 test files | Remove from the intros set | They exist to fix the cue (first vocal). The anchor is a groove bar found from stems and grid. Open question 3 asks whether Mix still wants it |
| Generated bed path for intros (`prepare_track` with `make_intro`, `restrain_accompaniment`, `other_down` tiers, `assemble_prefix`) | `intro.py`, `intro_audio.py` | **Keep for Mix** (`mix.deck`, every deck has an 8-bar intro); intros v2 does not call it | Mix is not part of this change. `select_donor` is *copied into `intro_loop.py` and trimmed* (rule 7), then the two copies are compared in PR-2 so the helpers (`_gap`, `_onset_env`, `drum_vocal_coupling`, `loop_seam`) are imported from `intro.py`, not duplicated |
| `intros.py` run loop, report rows, markdown, `fade_in`, `--resume`, uniform gain | `intros.py` | **Keep, adapt** | Only the `cli.build_deck(...native_intro...)` call changes to the new pipeline; report row fields change (anchor, B0, start class, N, loop bar, splice list, polish) |
| `intro_rules.py` registry and its no-song-name scan | `intro_rules.py` (106) | **Keep, rewrite entries** | Replace the 13 rules by section 2's, each with ledger id DJAI-371 (and the older ids that survive: 011 eight bars becomes "N bars", 321 min length, 322 fade-in) |
| `intro_flags.py` scenario flags | `intro_flags.py` (261) | **Keep, replace flags** | Drop `ok_native`, `ok_generated`, `native_refused`, `pickup_loud`, `spoken_or_wordless_opening`, `possible_missed_opening_vocal`. Add `clean_start`, `pickup_overlaid`, `lead_in_skipped`, `skit_kept` (full mode), `live_drift`, `tempo_change`, `no_groove`, `no_loop_window`, `no_stems`. Keep `tail_silence`, `short_song`, `irregular_grid` (now `live_drift`), `refused`. Constants `TAIL_SILENCE_S`, `SHORT_SONG_S` stay |
| `MIN_SONG_SECONDS` and its tests | `__init__.py`, `analyze.py`, `web/fullsongs.py`, `web/pipeline.py`, `test_lean_min_song.py` | **Keep** | Independent of the anchor |
| MVSEP workflow inputs, `tools/local/run.sh` | `.github/workflows/lean-mvsep-stems.yml`, `tools/local/run.sh` | Not part of intros: land separately if wanted | Unrelated to the intro design |
| Tests | `test_lean_native_intro.py` (940), `test_lean_confirmed*.py` (247), most of `test_lean_intro_flags.py`, `test_lean_intros*.py` | Remove those for removed code; rewrite the rest to section 4 | |

Recommendation: **do not merge #311 and then strip it.** About 600 of `native_intro.py`'s 686 lines and all of
`confirmed.py` would be merged and removed within days. Land v2 as three PRs off main (section 5) that carry over only
the kept pieces above, then tag `archive/intros-311-20261204`, remove the branch, and close #311 (AGENTS.md, DJAI-193). The
owner decides this (open question 3's neighbour: the order of merge, below).

## 4. Automated acceptance tests (DJAI-352, no listening)

All tests are unit tests in `tests/` and run in CI on synthetic songs, except T10, which runs on the private-release
songs on the owner's PC or the session workspace (`docs/SETUP.md` section 6) and is a **measurement report**, not a CI
gate. Synthetic songs come from one new function, `tools/analysis/synth_testset.py` `intro_case(kind, bpm, family, seed)`,
which reuses that file's `make_kick`/`make_snare`/`make_hat`/`bass_note` and returns the mix **and** the four stems and
the truth (every downbeat time, `B_groove` bar, pickup span, vocal spans). The existing 120-song set has no stems, so
`intro_case` is the one addition, not a second generator. Pass marks are engineering gates; "measured" is only ever
about the synthetic song or the private set named in the row. Seeds: 20 per case unless stated.

| Test | Rule | Case (synthetic unless noted) | Pass mark |
|---|---|---|---|
| T1 silence and hiss | 1 | 0.35 s digital zero, then hiss at -90 / -60 / -52 dBFS RMS for 1.2 s, then the groove at -6 dBFS | `t_audible` within 10 ms (two hops) of the groove's first sample for hiss <= -60 dBFS (hiss is not audible); hiss at -45 dBFS is read as audible, and the report flags `noise_floor_high` (the documented limit); all-zero file refused `silent_file` |
| T2 start class | 2 | groove starting 0, 100, 140 ms (clean) and 160, 400 ms (pickup) before B0, 20 seeds each | class correct 20/20 at each offset; B0 within 2 ms of truth |
| T3 pickup | 2, 9 | a vocal/snare pickup of 0.25 bar before bar 1; same with 0.5 and 0.75 bar | anchor == B0 for 0.25 and 0.5 bar (within 2 ms); 0.75 bar = `lead_in`, skipped in club edit; the overlaid pickup differs from the source by <= 1e-4 (full scale) outside the 8 ms fade; its onset lands at output downbeat - pickup length +-1 ms |
| T4 skit | 4, 5 | 4 / 6 / 8 bars of beatless pad with speech, then the groove; drum bleed at 0.3 x and 0.5 x median in the skit bars (boundary of 0.4) | `B_groove` == truth bar, 20/20; bleed 0.3 x -> skipped, 0.5 x -> `B_groove` is the first bleed bar (the boundary does what the rule says); a one-bar impact 3 x median inside the pad is **not** the anchor; club output has no sample of the skit (normalised cross-correlation of the skit against the whole output < 0.1); `--full-intro` output after the hand-over equals the source from `t_audible` to the end (max abs diff <= 1e-6 after undoing the uniform gain) |
| T5 live drift | 3 | drummer jitter sigma 2 ms, 5 ms, 8 ms and a +2 % tempo ramp | sigma 2 ms: std < 5 ms, passes 20/20; sigma 8 ms and the ramp: std >= 5 ms, flagged `live_drift` 20/20; a window with std >= 5 ms is never used as a loop; no warp applied (sample-identical song part) |
| T6 loop source | 7 | song with a vocal-bled verse (bars 0-8), a weak-drum break, a strong drop at bar 16, and a second clean drop at bar 40 | winner starts inside a drop; its vocal-active share <= 5 %; a window with 20 % more drum RMS but 30 % vocal-active share loses (bleed outweighs energy); the winner's bar index is written to the report (records whether "just after the first drop" wins, no mark) |
| T7 lengths | 6 | hip-hop 90 BPM, pop 100, reggaeton 95, trap 140, house 124, techno 130, EDM 128; every one of the 17 families; margin 0.1; 70 BPM house | N = 8 for the four owner families, 16 for house/techno/edm, as the table; margin < 0.15 gives 8; 70 BPM house gives 8 (40 s cap); intro length equals `N x bar_s` within 1 ms |
| T8 splice | 9 | click-kick track at 90 and 128 BPM; seam length swept 5, 8, 10 ms and lead 5, 7.5, 10 ms | splice ends 5-10 ms before the 10 % attack, +-1 ms; kick attack time in the output within 0.5 ms of the grid; kick peak after the splice >= 0.98 x source peak; no seam click: `measure_intro_seam` `seam_jump_excess_db` and `seam_click_db` below the `ears.introcheck` limits (`SEAM_JUMP_DB`, `SEAM_CLICK_DB`) at every seam and at the hand-over; for identical material the summed gain stays within 0.5 dB of unity |
| T9 polish | 10 | 8-bar and 16-bar renders, sweep on and off | the last `m` beats of the bed: peak <= -80 dBFS (muted) while a pickup overlay, if any, is intact; 5 ms ramp at the mute start; sweep on: energy under 100 Hz in the last two pre-mute beats >= 20 dB below the first two; sweep off: sample-identical to the unswept render; the mute never touches the song part |
| T10 level and export | 8, 11 | every case above | loop drums + bass bar RMS within 3 dB of the song's over the first 4 anchor bars; true peak = -3.0 +-0.1 dBTP; song part sample-identical to the source after undoing the single gain (<= 1e-6); same input twice gives byte-identical audio |
| T11 private songs | all | the 30 private-release songs; stems for 01-24 and 29 from the MVSEP release, the rest from `stems_local` | **Gates (100 % of songs not refused):** length, splice placement, song-part identity, peak and level as T8-T10; no vocal-active share above 5 % in the loop window; `B_groove >= B0`. **Reported, no mark** (first measurements, DJAI-352 forbids tuning to the ear): share of songs `clean`/`pickup`/`lead_in`; share with `B_groove > B0`; grid-check pass rate; refusals by reason; where the loop winners sit (bar index and section). Target, not gate: <= 20 % refused [mine]; if more, the report names the reasons and the constant is *not* relaxed in the same PR |

What the acceptance cannot say: that any of it sounds right. The reports say "implemented / measured on these
songs / listening accepted: none" and stop there.

## 5. PR breakdown and order

All three branch from main **after #404 merges** (they import `analysis/audit.py`, `attack.py`, `timeline.py`,
`beat_grid.py`, `tempo_map.py`, `mashup.py`, `fades.py`). Until it merges, a PR can be stacked on `claude/peaceful-mayer-5lwyub`.
Each PR has its own unit tests and green CI; none changes Mix.

1. **PR-1 Anchor** (`intro_anchor.py`, `analysis/audit.py` `first_audible_s`, `tools/analysis/synth_testset.py`
   `intro_case`, `intros plan` CLI that prints start class, B0, `B_groove`, N and the grid check per song, no audio).
   Tests T1-T5, T7. Gives the first real-song numbers (T11 reported part) with no audio rendering risk.
2. **PR-2 Loop, splice, polish** (`intro_loop.py`, `fades.splice_at`, `measure_intro_seam` generalised and moved,
   helpers imported from `intro.py`). Tests T6, T8, T9, T10 (render side). Needs PR-1's interface (`anchor` dict) but
   not its CLI; can be built in parallel by a second agent that owns `intro_loop.py` and `fades.py` while PR-1's
   owner keeps `intro_anchor.py`, `audit.py`, `synth_testset.py`; merge order 1 then 2.
3. **PR-3 Command and cleanup** (`intros.py`, `cli.py intros --full-intro --hpf-sweep`, `intro_flags.py`,
   `intro_rules.py`, port of `MIN_SONG_SECONDS` and its tests, `docs/LEAN-PIPELINE.md` section, `HANDOVER.md` "Latest
   results", private-song runner and report, T11). Same PR: tag `archive/intros-311-20261204`, close #311, delete its
   branch (AGENTS.md, DJAI-193); permanent local deletion stays the owner's.

Helper models (DJAI-300): coordinator on Opus; Sonnet for PR-1 and PR-2 code and tests; Haiku for the mechanical
removals in PR-3; the T11 measurement run is a measurement campaign (Opus judges only the numbers, not audio).

## 6. Open questions (only the owner can answer)

1. **Full intro mode:** the drum loop still goes in front of the kept skit/pad (the plan), or does a song that opens
   with a skit get no loop at all in this mode?
2. **0.4 x median bar drum energy:** amplitude (RMS, -8 dB, the plan) or power (-4 dB)? And the length table for the
   families you did not name (plan: `dnb`, `dubstep`, `amapiano` 16 bars; `rnb`, `rock`, `metal`, `ballad`, `latin`,
   `afrobeats`, `arabic` 8; unknown 8). Is that right?
3. **#311:** supersede it with PR-1 to PR-3 and archive it (the plan, and `confirmed.json` / the riser go with it), or
   merge it first? And does Mix still need `confirmed.json`?
4. **Mute length:** 1 beat for 8-bar intros and 2 for 16-bar (the plan, your 1-2 range), or one value for all?
