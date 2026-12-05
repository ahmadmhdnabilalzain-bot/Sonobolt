# Intros v2: plan

Written 4 December 2026 on branch `claude/intros-v2-plan-20261204`. **Docs only.** Nothing here is built, measured on
our songs or listened to. Every constant is tagged with where it comes from (section 2); only the owner's recipe
constants are decided, the rest are proposals that the tests in section 4 will check, not calibrate.

Inputs read: PR #311 (`claude/quirky-albattani-c1g46s`: `intros.py`, `native_intro.py`, `intro.py`, `intro_rules.py`,
`intro_flags.py`, `confirmed.py`, `cli.py`, the PR body), `docs/research/deep/BUILD-LIST.md` (branch
`claude/build-list-20261203`) and the merge train PR #404 (`claude/peaceful-mayer-5lwyub`). `file:line` for #311 refers
to that branch, for the train to its branch. Owner decisions: ledger DJAI-371 (4 Dec 2026), as relayed by the
coordinator; this PR does not touch the ledger or the checklist.

Updates of 4 Dec (relayed by the coordinator the same day): the owner's Method A scoring (rule 7), DJ cues stay dropped
(DJAI-357), elastic loop tempo, sub-bass-safe splices, outro edit, transition FX with a three-level Energy control, product
options, and a benchmark suite that is built first. They are in section 2 (rules 3, 7, 10, 11) and sections 5 to 8. Every
item is **planned only**.

Decided on 4 Dec (DJAI-380, via the coordinator), now final in this plan:

1. **Full-intro mode has no drum loop** (owner). The skit or pad is kept untouched; the loop, splices and FX exist only in the
   default club edit.
2. **0.4 x is an amplitude (RMS) ratio, -8 dB**, and the length table (`dnb`, `dubstep`, `amapiano` 16 bars; every other
   family and unknown 8) is accepted.
3. **#311 is archived** (owner; closed, archive point recorded in `docs/PROGRESS.md`) and rebuilt as PR-1 to PR-3. Code with no
   job is not carried over (DJAI-368). Mix does not read `confirmed.json`: `git grep` on `origin/main` finds no
   `confirmed.json` or `load_confirmed` in `src/` or `tools/`; the file type exists only in #311. Nothing of it is kept.
4. **One-beat mute for every length**, under Transition Energy: the beat-4 mute is part of Clean, or chosen by genre-Auto.
5. Ledger ids of the later owner items: polish DJAI-376, transition FX 1-5 DJAI-377, FX 6-9 + golden rules + Transition
   Energy DJAI-378, product options + five-case benchmark DJAI-379, QA validator DJAI-381.

No question is open for the owner (section 11).

Owner decisions, as the plan uses them:

1. **Anchor.** After the drum intro the song plays from its first rhythmic downbeat, `B_groove`, not from the first vocal.
2. **Club edit by default.** Beatless skits and pads before `B_groove` are skipped. A `--full-intro` mode keeps them.
3. **Automated acceptance only** (DJAI-352). The owner does not listen. Reports say "implemented", "measured on these
   songs" and "listening accepted" separately (AGENTS.md); this plan can only ever reach the first two.
4. **No junk.** Reuse existing modules, no duplicates, and remove what the new anchor makes dead.

## 1. Recipe step by step: #311, the train, the gap, the change

"Train" = what PR #404 adds. Target paths are under `src/djai/lean/`. New files are `intro_anchor.py` (steps 1-4 and
the length rule) and `intro_loop.py` (loop, splice use, polish). Gaps are numbered G1-G15 with rows 5 and 7 not gaps: **13 gaps**, 10 from the
recipe steps (G1-G4, G6, G8-G12) and 3 that the owner decisions imply (G13-G15). Two recipe steps are deliberately not built (rows 5 and 7). The later owner items (sections 5 to 8) are counted separately: they are planned features, listed with their own tests, not gaps in this table.

| # | Recipe step | #311 today (file:line) | Train adds | Gap | Exact change (target: function) |
|---|---|---|---|---|---|
| G1 | 1a. First audible sample above -50 dBFS, 10 ms RMS / 5 ms hop | Nothing measures the file start. The cue is the first vocal: `cli.py:162` `cue = rec["first_vocal_bar"]`. Near-silence is tested per bar only (`native_intro.py:385`, mix bar >= median - 30 dB). The only silence check is the *tail*, sample level -60 dBFS (`intro_flags.py:26,142`). | `analysis/audit.py` `silence_report` / `frame_valid` / `window_valid`: floor -70 dBFS (a convention for tempo windows), 0.1 s non-overlapping frames, `lead_s`. `analysis/preflight.py`: `lead_s`, `edge_silence`. | The audit's floor and frame size are not the owner's; it has no overlapping hop and no sample-level answer. | `analysis/audit.py`: add `first_audible_s(x, rate, floor_db=-50.0, win_s=0.010, hop_s=0.005)`. It returns the first sample, inside the first window above the floor, whose absolute value is at least the floor. The -70 floor of `silence_report` stays for window validity (different job, different constant, no duplication of code). |
| G2 | 1b. B0 from the beat/downbeat model on the first 30 s; start within 150 ms of B0 is clean; a pickup keeps B0 as the anchor and is overlaid on the last intro bar | No B0, no clean-start test. A pickup exists only as the vocal stem in the last half bar before the *cue*: `intro.py:283` `vocal_pickup`, `native_intro.py:225` `bar_pickups` (`PICKUP_BAR_FRACTION` 0.5, line 115), overlaid by `intro.py:417` (`assemble_prefix` `preroll`) or kept in place by `build_native_intro` (line 576). | `grid.estimate_beats` pads a hot start by 50 ms (`analysis/timeline.py` `pad_hot_start`, BUILD-LIST 3), so beat 1 of a song that starts at full level is not swallowed. `analysis/attack.py` `place_on_attack` (BUILD-LIST 1) puts B0 on the 10 % attack rise. `analysis/downbeat_evidence.py` `start_of_music_prior` (BUILD-LIST 8) scores a start-of-music downbeat. | No code relates the first audible sample to B0. | `intro_anchor.py`: `start_class(first_audible_s, b0_s, bar_s)` returns `clean` (|first_audible - B0| <= 150 ms), `pickup` (B0 - first_audible > 150 ms and <= half a bar) or `lead_in` (longer: not a pickup). B0 is the first downbeat of the track's grid, attack-placed (`attack.place_on_attack`). The pickup span `[first_audible, B0)` is the source mix, unmodified, overlaid on the last intro bar by `intro_loop.render_loop`. Reuse `bar_pickups` logic only for the case `B_groove > B0` (vocal-stem pickup before the groove bar, see rule 4 below), moved here. |
| G3 | 1c. `B_groove` = first downbeat whose drum-stem bar RMS >= 0.4 x the song's median bar drum energy, spectral flux as support | The nearest thing is `native_intro.py:386` `drum_floor` = p90 of drum bar levels - 25 dB (about 5.6 % of the p90 amplitude, a different and much looser test) used inside a window search. `native_intro.py:271` `effective_cue` finds the first *sung* entry after the groove starts, not the groove. Kick hits: `kick_slots`/`kick_hits` (lines 141, 155; `GROOVE_MIN_KICKS` 2, line 124). | `mashup.py` `analyse` (per-bar `drums_db`, `bass_db`, `vocal_db`), `vocal_activity`; `analysis/gridaudit.py` `band_flux` (kick band 20-150 Hz); `analysis/onset_odf.py` `peaks`. | No groove-anchor detector exists. | `intro_anchor.py`: `groove_bar(drums_db, kick_hits, onset_peaks, b0_bar)`: first bar `b >= B0` with `drums_db[b] >= median(drums_db) - 7.96 dB` (0.4 x amplitude) **and** support (>= 2 kick-band hits, or >= 4 drum-stem onsets in the bar) **and** the same for bar `b+1`. `kick_slots`/`kick_hits` move here from `native_intro.py` unchanged. Per-bar levels from `mashup.analyse` on the rigid grid. |
| G4 | 2. Grid: tracker downbeats, downbeat-interval std < 5 ms | One boolean, `grid.regular` (`cli.py:166`, `grid_regular` gate in `find_native_intro`), from a residual-std test of 25 ms (`grid.py` `build_grid`). | `analysis/beat_grid.py` `stability_table`, `lock_static`, `decide` (static or dynamic, with a reason); `analysis/tempo_map.py` `segments` and `tempo_change_flags` (BUILD-LIST 12, 13); `analysis/gridaudit.py` `audit` (`grid_qa`); `analysis/attack.py`. Beat This beats are frame-quantised at 20 ms (`beat_grid.py:33`), so **raw tracker downbeats cannot pass a 5 ms std**. | The 5 ms test exists nowhere, and measured on raw tracker times it would fail every song. | `intro_anchor.py`: `grid_window_check(attack_downbeats_s)` returns the std of attack-to-attack downbeat intervals, in ms, over a window; the downbeats are `attack.attack_times` of the drum stem at the grid downbeats. Applied to (a) the chosen loop window, (b) the first 8 bars after the anchor, (c) the whole song as a flag. Pass = std < 5 ms. A song whose `beat_grid.decide` says `dynamic` or whose windows (a)/(b) fail is flagged `live_drift`; the window may move, otherwise the song is refused with that reason (no warp, see row 5). |
| 5 (no gap) | 2b. Optional: warp live drift to a rigid grid | Not present. | BUILD-LIST 23 (`stretch.warp_keyframes`) is **not built**. Owner note: keyframe warp failed on FFmpeg block timing. | Deliberately none. | **Keyframe warp is not in v2.** Live drift is detected and flagged (G4) and, for the loop only, rescued by one static stretch ratio (section 7.1). Revisit only if a measured number of private-release songs are refused for it (section 4, T11). |
| G6 | 3A. Loop source: the owner's five-score Method A (rule 7) | `intro.py:131` `select_donor`, scored at `intro.py:207` (repetition, drum deficit, spread, vocal level, harmonic fit to the cue, seam terms, cue bonus); bed = drums + bass + restrained OTHER (`intro_audio.make_intro`); vocal reference recomputed locally (`intro.py:196`). | `mashup.analyse` per-bar `drums_db`/`bass_db`/`other_db`/`vocal_db`; `mashup.vocal_activity` = `mix/report.vocal_active`; `analysis/onset_odf.py` `odf`; `grid.kick_strength`; `ears.common.band` for band RMS. | #311's score is keyed to the cue, has no low-band, hi-hat or crash/roll terms, and mixes melody into the loop. | `intro_loop.py`: `score_windows` and `pick_loop` implement rule 7 (weights 0.30 / 0.25 / 0.25 / 0.10 / 0.10, the owner's starting values, to be measured). Reused from `intro.py` as imports, not copies: `_gap` and `loop_seam` (the only two with a job here). Dropped: harmonic fit, cue bonus, coupling term, OTHER tiers, `phase_bar`. |
| 7 (no gap) | 3B. Method B: band-energy fallback without stems | Not present. | n/a | None: stems are always present. | **Not needed.** No stems = refusal row `no_stems`. No code. |
| G8 | 4. Length: 8 bars hip-hop/pop/reggaeton/trap, 16 house/techno/EDM/trance | `INTRO_BARS = 8` (`native_intro.py:85`; `mix.deck.INTRO_BARS`, every deck). The loop is 4 bars twice (`intro.py` `prepare_track`). | `analysis/genre_record.py` (`family`, `margin`), `analysis/bpm_priors.json` (`genre_margin_floor` 0.15), `genre_rules.json` family list. | No genre-to-length rule. | `intro_anchor.py`: `intro_bars_for(family, margin, bpm)` with the table in section 2, rule 6. `intro_loop.render_loop` repeats the 4-bar window `N/4` times. `INTRO_BARS` stays untouched for Mix decks. |
| G9 | 5a. Splices at every loop seam: 5-10 ms equal power, placed 5-10 ms before the downbeat transient | `LOOP_XFADE_BEATS = 0.25` (`intro.py:51`), i.e. 1/16 bar = about 117 ms at 128 BPM, raised-cosine from the phrase tail into the source preroll (`intro.py:308` `smooth_loop_seam`); a 3 ms ease when the preroll is unusable ("direct"). Not tied to a transient. | `fades.py` `crossfade_gains(n, rho)` (equal power at rho 0, equal gain when coherent), `crossfade`, `declick` (5 ms); `analysis/attack.py` `attack_times` (10 % rise) to find the transient. | Seam is 15x longer than the owner's, not aligned to an attack. | `fades.py`: add `splice_at(out_audio, in_audio, rate, attack_s, *, length_ms=8.0, lead_ms=7.5)`: crossfade of `length_ms` that **ends** `lead_ms` before `attack_s`, using `crossfade_gains` with the measured correlation. Loop seam uses it at attack-placed downbeat `d_k` of the window start; the incoming clip is the source audio just before the window, so the kick attack itself is never inside the fade. `smooth_loop_seam` and `LOOP_XFADE_BEATS` are not used by v2. |
| G10 | 5b. Splice at the hand-over into the song | `intro.py` fade-out of 1/16 bar then body from the cue with a 3 ms fade-in (`intro.py` `fin = int(0.003 * rate)`); native path: sample-identical, no splice (`native_intro.py:576`). | same | Fade length and placement. | `intro_loop.render_loop`: the last loop bar hands over with `splice_at` ending `lead_ms` before the **attack** of `B_groove` (attack-placed). The song is sample-identical from the end of the splice on; before it, the song's own audio (skipped section) fades in for `length_ms`. |
| G11 | 6a. Mute the last 1-2 beats before the song enters (**now only under a fill, section 15**) | Riser in the last half bar, off by default (`native_intro.py:488` `add_intro_riser`, DJAI-319); generated path adds a final-bar roll `intro_audio.py:162,228` (`make_intro` `transition_lift`, `source_drum_sweep` line 59). | `fades.declick` 5 ms. | No mute. | `intro_loop.apply_polish(loop, bar_s, beats, mute_beats)`: zero the loop bed over the last `mute_beats` beats before the hand-over (1 beat for every length, DJAI-380), 15 ms fade-out at the mute start (section 6.2). The pickup overlay (G2) is added after the mute, so it is never muted. |
| G12 | 6b. Optional HPF sweep 20 -> 250 Hz over the last 2 beats | None. | BUILD-LIST 28 (automation curves, PCHIP every 64 frames) is not built. | No sweep. | `intro_loop.apply_polish(..., hpf_sweep=False)`: when true, 2nd-order Butterworth HPF, cutoff exponential 20 -> 250 Hz over the 2 beats immediately before the mute, cutoff updated every 64 frames (the BUILD-LIST 28 cadence; use the item 28 helper if it has merged, else a 10-line local function that item 28 later replaces). Default **off**. |
| G13 | Mode switch: club edit vs full intro (decision 2) | None; #311 always starts the song at the first vocal and drops everything before the native window (`native_intro.py:576` `dropped_frames`). | n/a | No mode. | `intros.py` `run_intros(..., full_intro=False)`, CLI `--full-intro`. Club: song from `B_groove` with the loop. Full: **no loop, no splice, no FX** (rule 5, DJAI-380). |
| G14 | (implied) Start of the exported file | 6 ms raised-cosine fade-in on the first samples (`intros.py:31,56`, DJAI-322). | n/a | The loop's first kick would sit inside that fade. | `intro_loop.render_loop` starts the output 10 ms before the first loop attack, so the 6 ms fade ends before the transient. `fade_in` itself is kept. |
| G15 | (implied) Level of the loop against the song | `intro.py:381-402`: loop gain = min(groove 75th percentile, verse + 4 dB), capped under the song peak - 1.5 dB (`BED_PEAK_MARGIN_DB`). | `loudness._lufs`; `mashup.analyse` | The reference is a verse after the cue, and the QA validator (section 9) now sets the target in LUFS. | `intro_loop.loop_level_gain`: gain so the intro's integrated LUFS is 1.0 LU under the first 16 bars of the song body (the middle of the validator's -2.5 to +0.5 LU band) [mine, to be measured on the benchmark]; peak cap kept (the intro never exceeds the source peak, rule 11). A drums-only loop is naturally quieter than the full mix, so this lifts it above its in-song drum level. |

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
[train] and no `tempo_change_flags` [train] inside either window. Fail: flag `live_drift` or `tempo_change`. A different window is tried (rule 7). A drifting song is then rescued by the single-ratio loop stretch of section 7.1 (not a keyframe warp); if that fails too, refuse with the reason. No keyframe warp [row 5].
Tracker quantisation 20 ms [train, `beat_grid.QUANTISATION_MS`] is why the std is taken on attack times, not tracker times.

**Rule 4: `B_groove`.** Per-bar drum-stem RMS from the rigid grid. Bar `b >= B0` qualifies when drum RMS >= 0.4 x the
median bar drum RMS over all bars [owner; amplitude ratio, -7.96 dB, DJAI-380] **and** support:
>= 2 kick-band hits [#311 `GROOVE_MIN_KICKS`] or >= 4 drum-stem onsets [mine]. `B_groove` = first `b` where bars `b` and
`b+1` both qualify [mine: one impact must not be the anchor]. `B_groove == B0` is the normal case. If `B_groove > B0`:
bars before it are a skit/pad/spoken lead (skipped in club edit); a vocal pickup in the last half bar before
`B_groove` (vocal stem above the song's vocal floor, running up to the bar line, `intro.vocal_pickup` rule
[#311]) is overlaid on the last intro bar, nothing else from the skipped part is. No qualifying bar: refuse
(`no_groove`).

**Rule 5: mode.** Club edit [owner, default]: output = intro + song from `B_groove`. `--full-intro` [owner, DJAI-380]: **no
drum loop, no splice, no FX**; the skit, pad or lead-in is kept untouched, so the output is the song from `t_audible - 10 ms`
(6 ms fade-in, rule 9's file start) to its end. Only the export rules (rule 11) and the QA checks that apply (loudness, peak)
run. Whichever mode, the song after the entry is sample-identical to the source.

**Rule 6: length.** `N = 16` for families `house`, `techno`, `edm` [owner; "trance" has no family in
`genre_rules.json`, it is read as `edm`] and `dnb`, `dubstep`, `amapiano` [accepted, DJAI-380]; `N = 8` for
`hip_hop`, `pop`, `reggaeton`, `trap` [owner] and `rnb`, `rock`, `metal`, `ballad`, `latin`,
`afrobeats`, `arabic` [accepted, DJAI-380]. Genre margin < 0.15 [train `genre_margin_floor`] or unknown family: 8 [accepted]. If
`N = 16` would exceed 40 s (BPM < 96) use 8 [mine]. The families are the 17 keys of `genre_rules.json`.

**Rule 7: loop source (method A, the owner's scoring of 4 Dec).** Candidates are 4-bar windows of the **drums stem**,
stepped by 4-bar phrases counted from the anchor: `W_k = Drums[B_4k : B_4(k+1)]`; the first 2 bars and the last 4 bars of
the track are excluded [owner], so the first candidate is `k = 1`. Hard filters before scoring: exactly 16 beats (4/4
only; a window whose downbeat spacing is not 4 beats is rejected, the `odd` test of `select_donor`) [owner]; the grid check
of rule 3; no fade-in or fade-out (per-bar drum RMS steps all of one sign over the 4 bars and a total change > 3 dB)
[mine]; no dead air (a 0.4 s stretch > 15 dB under the window mean or under -45 dBFS) [#311 `DONOR_MAX_GAP_DB`,
`DONOR_MIN_WINDOW_DBFS`]. Each score is normalised to 0-1 over the candidates:

| Score | Weight | Definition [owner] | Existing code it maps to |
|---|---|---|---|
| `S_low` | 30 % | RMS of the drums window below 120 Hz, relative to the loudest 4-bar drum window in the track | `ears.common.band(x, rate, None, 120)`; `grid.kick_strength` (30-120 Hz) as the cross-check |
| `S_steady` | 25 % | mean cosine similarity of the onset-strength envelopes of bar 1 vs bar 2 and bar 1 vs bar 3 | `analysis/onset_odf.odf` |
| `S_clean` | 25 % | `E_d / (E_d + 1.5 E_v + 0.5 E_o)` over the window, E = mean square of the drums, vocal and other stems | `mashup.analyse` per-bar `drums_db`, `vocal_db`, `other_db` (dB to power, averaged over the 4 bars) |
| `S_hats` | 10 % | RMS 4-14 kHz of the drums window, relative to the track's highest 4-bar value | `ears.common.band(x, rate, 4000, 14000)` |
| `S_seam` | 10 % | last 100 ms of bar 4 against the last 100 ms of bar 3 (spectral and level distance, 1 = identical), and the start of bar 1 against the start of bar 5 in the source; 0 for a window that ends on a crash or an unresolved roll | `intro.loop_seam` (level step); crash = a >= 6 dB rise of the 4-14 kHz band in the last 100 ms with no decay inside the window; roll = >= 6 drum onsets in the last 250 ms with shrinking gaps [crash and roll definitions mine] |

Total = 0.30 `S_low` + 0.25 `S_steady` + 0.25 `S_clean` + 0.10 `S_hats` + 0.10 `S_seam`; highest wins; windows within 3 % of
the best total: the earlier one [owner]. **The weights are the owner's starting values, not tuned.** PR-0's benchmark and
the T11 report on private songs are what measure them; they change only with those numbers in the PR. No candidate:
refuse (`no_loop_window`). Method B is not built.

**Flexible window filters (DJAI-440/443/445/447, implemented and unit-tested, not measured on the owner's songs, not listening
accepted).** We generate the intro, so every candidate window is retimed to the entry's bar length (one ratio for an even
window, bar by bar for a window whose bars differ by more than 3 %); a song whose tempo wanders is not refused for it. The old
hard filters `tempo_off_entry` (1 %) and `not_4_4` (3 %) are gone: a bar that needs more than the 0.92-1.08 stretch is
`tempo_far`, anything closer is a candidate that pays a small tempo-distance penalty (`TEMPO_PENALTY_WEIGHT` 0.05 at the edge of the
range [proposal]). Hard defects, never relaxed: `fade`, `dead_air`, `tempo_far`, fewer than 2 of the 5 downbeats with a drum
attack. A window needs 3 of 5 attacks (`WINDOW_MIN_VALID`, was 4) and at least 3 of them within 50 ms of the window's grid line
(owner's timing tolerance). Soft filters: 2 of 5 attacks, grid scatter. If no window survives, a relaxed second pass takes the
best window that failed only soft filters: status `ok`, `relaxed: true`, and a `note` naming each relaxed filter with its measured
value and limit. `no_loop_window` is returned only when every window has a hard defect; its payload carries `counts` per filter,
and every rejected window has `rejected`, `measured`, `limit` and `why`. Mud and loudness never fail a song.

**Optional bass layer** [owner]: for families `house`, `techno` (tech house is read as `house`) and `reggaeton`, when the
vocal-active share (`mashup.vocal_activity`: 50 ms frames, p95 - 15 dB and > -45 dBFS) in `W_best` is <= 2 % [mine: "near
zero"], blend 40 % [owner 30-50 %, my pick] of the bass stem of the same window under the loop. The customer control
"drums only / drums + sub-bass" (section 5.4) overrides the family default. Sub-bass-safe splices (section 7.2) apply
only when the bass layer is on.

**Rule 8: loop render and level.** Loop = 4-bar window copied at attack-placed downbeats, repeated `N/4` times, `N` bars
total, at the song's bar length. Gain per `loop_level_gain` (row G15, LUFS-based); the intro never exceeds the source peak (rule 11).

**Rule 9: splices.** At each of the `N/4 - 1` loop seams and at the hand-over: crossfade length 8 ms [owner 5-10, my
pick]; it ends 7.5 ms before the 10 % attack rise of the downbeat [owner 5-10, my pick]; gains `fades.crossfade_gains` with
measured correlation (equal power when uncorrelated, which is the owner's law; equal gain when the two clips are
the same material, which avoids a +3 dB bump at a loop seam) [train]. Output starts 10 ms before the first attack
(`fade_in` 6 ms [#311 DJAI-322] ends before it) [mine].

**Rule 10: transition FX.** Replaced by section 6, which merges the recipe's mute and HPF sweep with the owner's later
effects: one shared post-FX stage, three customer levels (Clean / Club / Hype), and the concrete effect chosen from the
BPM. The recipe's "mute the last 1-2 beats" is section 6's beat-4 mute (`m` beats, 15 ms fade; `m` = 1 beat for every length, DJAI-380); the recipe's "HPF sweep 20 -> 250 Hz over the last 2 beats" is its preset `light`. There is one sweep function.

**Rule 11: export, level and tags.** Edits are **not remastered** [coordinator, 4 Dec]. No uniform gain to a ceiling (this
replaces #311's -3 dBTP gain, `CEILING_DBTP`): the song part is sample-identical to the source. Output true peak <=
source true peak + 0.1 dB **and** <= -0.3 dBTP; integrated LUFS within +-1.0 LU of the source. If the source peak is above
-0.3 dBTP, one downward gain of exactly (-0.3 - source TP) is applied to the whole file and recorded; if that is more
than 1.0 dB the song is refused `peak_limited` (the LUFS rule would fail). The -6 dBTP mastering ceiling (DJAI-347)
applies only to an edit that goes through the mastering chain, which `intros` does not. MP3 320 kbps with the LAME/Info
header, as `audio_io.encode_mp3` already writes it; WAV master kept (`--keep-wav`). Minimum song length 60 s [#311
`MIN_SONG_SECONDS`, enforced before stem separation]. Per-song failure never stops the batch; `--resume` as in #311.

## 3. What of #311 changes or goes (no junk)

#311 adds 3,993 lines in 31 files. Under the new anchor most of the native-intro machinery has no job:

| Item | Where | Action | Why |
|---|---|---|---|
| Native intro finder and builder (windows ending on the first vocal, kick-copy, fill to 8, native riser) | `native_intro.py` (686 lines): `find_native_intro` 342, `build_native_intro` 576, `find_kick_loop` 166, `kick_layer` 187, `passage_loop`, `intro_equivalents`, `add_intro_riser` 488 | **Remove.** Keep and move: `kick_slots`, `kick_hits` (to `intro_anchor.py`), `bar_pickups` logic (rule 4 pickup), `measure_intro_seam` 541 (generalised from 8 bars to N, used as an acceptance metric, section 4) | The song no longer starts at "the 8 clean bars before the first vocal"; the intro is always a drums + bass loop, so there is no native passage, no fill and no kick to copy in |
| `effective_cue`, `ENTRY_*`, `CUE_*`, `MAX_ENTRY_BAR` | `native_intro.py:271` | Remove | Everything is keyed to the first sung entry |
| Riser (`pick_riser`, `riser_gain`, `add_intro_riser`, `RISER_*`, `intro_riser` args of `build_deck`) | `native_intro.py`, `cli.py:129-141,195` | Remove | Off by default since 1 Dec. Section 6's riser is built from the existing `fx.render_fx` presets, not from this code. The `fx` bank stays for Mix |
| `confirmed.py`, `confirm-requests` / `confirm-apply`, `analyze()` hook | `confirmed.py` (154), `cli.py`, `analyze.py` (17 lines), 2 test files | Remove from the intros set | They exist to fix the cue (first vocal). The anchor is a groove bar found from stems and grid. Mix does not read it (`git grep` on `origin/main`: no hit in `src/` or `tools/`), so nothing is kept |
| Generated bed path for intros (`prepare_track` with `make_intro`, `restrain_accompaniment`, `other_down` tiers, `assemble_prefix`) | `intro.py`, `intro_audio.py` | **Keep for Mix** (`mix.deck`, every deck has an 8-bar intro); intros v2 does not call it | Mix is not part of this change. `select_donor` is *copied into `intro_loop.py` and trimmed* (rule 7), then the two copies are compared in PR-2 so `select_donor` itself is not used. Only `_gap` and `loop_seam` are imported from `intro.py`; `_onset_env`, `drum_vocal_coupling`, `harmonic_fit` and the tier policy have no job and stay with the Mix path |
| `intros.py` run loop, report rows, markdown, `fade_in`, `--resume`, uniform gain | `intros.py` | **Keep, adapt** | Only the `cli.build_deck(...native_intro...)` call changes to the new pipeline; report row fields change (anchor, B0, start class, N, loop bar, splice list, polish) |
| `intro_rules.py` registry and its no-song-name scan | `intro_rules.py` (106) | **Keep, rewrite entries** | Replace the 13 rules by section 2's, each with ledger id DJAI-371 (and the older ids that survive: 011 eight bars becomes "N bars", 321 min length, 322 fade-in) |
| `intro_flags.py` scenario flags | `intro_flags.py` (261) | **Keep, replace flags** | Drop `ok_native`, `ok_generated`, `native_refused`, `pickup_loud`, `spoken_or_wordless_opening`, `possible_missed_opening_vocal`. Add `clean_start`, `pickup_overlaid`, `lead_in_skipped`, `skit_kept` (full mode), `live_drift`, `tempo_change`, `no_groove`, `no_loop_window`, `no_stems`. Keep `tail_silence`, `short_song`, `irregular_grid` (now `live_drift`), `refused`. Constants `TAIL_SILENCE_S`, `SHORT_SONG_S` stay |
| `MIN_SONG_SECONDS` and its tests | `__init__.py`, `analyze.py`, `web/fullsongs.py`, `web/pipeline.py`, `test_lean_min_song.py` | **Keep** | Independent of the anchor |
| MVSEP workflow inputs, `tools/local/run.sh` | `.github/workflows/lean-mvsep-stems.yml`, `tools/local/run.sh` | Not part of intros: land separately if wanted | Unrelated to the intro design |
| Tests | `test_lean_native_intro.py` (940), `test_lean_confirmed*.py` (247), most of `test_lean_intro_flags.py`, `test_lean_intros*.py` | Remove those for removed code; rewrite the rest to section 4 | |

Decided (DJAI-380): #311 is **not merged**. It is closed and archived (archive point in `docs/PROGRESS.md`); about 600 of
`native_intro.py`'s 686 lines and all of `confirmed.py` had no job under the new anchor. v2 lands as the PRs of section 10 and
carries over only the kept pieces above, taken from the archive tag.

## 4. Automated acceptance tests (DJAI-352, no listening)

All tests are unit tests in `tests/` and run in CI on synthetic songs, except T11, which runs on the private-release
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
| T4 skit | 4, 5 | 4 / 6 / 8 bars of beatless pad with speech, then the groove; drum bleed at 0.3 x and 0.5 x median in the skit bars (boundary of 0.4) | `B_groove` == truth bar, 20/20; bleed 0.3 x -> skipped, 0.5 x -> `B_groove` is the first bleed bar (the boundary does what the rule says); a one-bar impact 3 x median inside the pad is **not** the anchor; club output has no sample of the skit (normalised cross-correlation of the skit against the whole output < 0.1); `--full-intro` output equals the source from `t_audible` to the end (max abs diff <= 1e-6 after undoing the one recorded gain, if any) and contains no loop (length = source length - `t_audible` + 10 ms +- 1 sample) |
| T5 live drift | 3 | drummer jitter sigma 2 ms, 5 ms, 8 ms and a +2 % tempo ramp | sigma 2 ms: std < 5 ms, passes 20/20; sigma 8 ms and the ramp: std >= 5 ms, flagged `live_drift` 20/20; a window with std >= 5 ms is never used as a loop; no warp applied (sample-identical song part) |
| T6 loop source | 7 | one song with three 4-bar windows after the anchor: a fill-heavy window (snare rolls, a crash on the last beat), a vocal-bleed window (vocal at -20 dBFS leaking into the drums) and a clean groove, in all 6 orders, 20 seeds; plus a fade-in window, a 3/4 window and a window with a 2 s dead stretch | the clean groove wins 100 % of runs; the fade, 3/4 and dead-air windows never win; every score is in [0,1] and the weights sum to 1.00; a window within 3 % of the best total but later loses to the earlier one; vocal-active share of the winner <= 2 %; the winner's bar index goes in the report (does "just after the first drop" win? recorded, no mark) |
| T7 lengths | 6 | hip-hop 90 BPM, pop 100, reggaeton 95, trap 140, house 124, techno 130, EDM 128; every one of the 17 families; margin 0.1; 70 BPM house | N = 8 for the four owner families, 16 for house/techno/edm, as the table; margin < 0.15 gives 8; 70 BPM house gives 8 (40 s cap); intro length equals `N x bar_s` within 1 ms |
| T8 splice | 9 | click-kick track at 90 and 128 BPM; seam length swept 5, 8, 10 ms and lead 5, 7.5, 10 ms | splice ends 5-10 ms before the 10 % attack, +-1 ms; kick attack time in the output within 0.5 ms of the grid; kick peak after the splice >= 0.98 x source peak; no seam click: `measure_intro_seam` `seam_jump_excess_db` and `seam_click_db` below the `ears.introcheck` limits (`SEAM_JUMP_DB`, `SEAM_CLICK_DB`) at every seam and at the hand-over; for identical material the summed gain stays within 0.5 dB of unity |
| T9 FX and polish | 10, 8 | section 6's tests, one per effect, on 8-bar and 16-bar renders | as listed in section 6; plus the shared stage: FX bus below 120 Hz in the window B1 +-5 ms is below -60 dBFS, and the song part is untouched |
| T10 level and export | 8, 11 | every case above | intro integrated LUFS in -2.5 to +0.5 LU of the first 16 bars of the song body (the QA band, section 9; target -1.0); output true peak <= source true peak + 0.1 dB and <= -0.3 dBTP; whole-file LUFS within +-1.0 LU of the source; song part sample-identical to the source (<= 1e-6, after undoing the one recorded gain if any); same input twice gives byte-identical audio |
| T11 private songs | all | the 30 private-release songs; stems for 01-24 and 29 from the MVSEP release, the rest from `stems_local` | **Gates (100 % of songs not refused):** length, splice placement, song-part identity, peak and loudness as T8-T10, the drift test of section 7.7; no vocal-active share above 5 % in the loop window; `B_groove >= B0`. **Reported, no mark** (first measurements, DJAI-352 forbids tuning to the ear): share of songs `clean`/`pickup`/`lead_in`; share with `B_groove > B0`; grid-check pass rate; refusals by reason; where the loop winners sit (bar index and section). Target, not gate: <= 20 % refused [mine]; if more, the report names the reasons and the constant is *not* relaxed in the same PR |

What the acceptance cannot say: that any of it sounds right. The reports say "implemented / measured on these
songs / listening accepted: none" and stop there.

## 5. Edge cases, outputs, performance, controls

Status of every row: **planned**. "Gap" = no code exists; "exists" = code to reuse. Tests follow DJAI-352: a failed check
means the song is refused or falls back, never that the owner reviews it by hand.

### 5.1 Edge cases

| Item | Method and limits | Maps to | Test |
|---|---|---|---|
| Half/double time under 85 BPM | If the BPM after `bpm_window` folding is < 85 **and** the doubled tempo lies in the genre window or `octave_ambiguous` is set, the intro length is counted at the doubled tempo: `N = 8` becomes 4 real bars (one pass of the 4-bar window, no loop seam), `N = 16` becomes 8 [mine]. Otherwise unchanged. The 40 s cap of rule 6 stays. Limit: depends on the BPM fold being right | exists: `bpm_window.fold_to_window`, `choose`, `octave_ambiguous`, `prior_logp`; gap: the length rule in `intros.intro_bars_for` | synthetic trap at 70 BPM with `bpm_alt` set: 4 real bars; same tempo with a house label (no double reading): unchanged; 90 BPM: unchanged |
| Exactly 16 beats | A window is a candidate only if its four bars are 4 beats each (`downbeat_beats` spacing); 2/4, 3/4 and odd bars are rejected; a song with no 4/4 window is refused `meter_not_4_4` | exists: the `odd` check in `intro.select_donor`, `grid.downbeat_beats` | T6 (3/4 window never wins); synthetic 3/4 song refused |
| Fade-in / fade-out windows | Rejected when the four per-bar drum RMS values step in one direction and the total change is > 3 dB [mine] | gap (small): `intro_loop.is_fade`; levels from `mashup.analyse` | T6 (fade window never wins); a steady window with +-1 dB bar noise passes |
| Mono compatibility | Crossfade and bass blend must not cancel in L+R: the crossfade correlation is measured on the sides actually mixed (`fades.correlation`), the bass layer is summed in phase with the drums, and a source flagged `anti_phase`/`dual_mono` by `preflight.channel_flags` is handled in mono (no width FX). The mono-fold report of PR #385 (open) is the song-level input once it lands | exists: `fades.correlation`, `crossfade_gains`; `analysis/preflight.channel_flags`; PR #385 mono-fold block (open, not on main) | the L+R energy of the rendered intro is within 1.5 dB of the mean of the L and R energies over the whole intro, and through every splice the L+R level never dips > 1 dB below its neighbours; an anti-phase fixture is flagged and gets no width FX |

### 5.2 Outputs

| Item | Decision | Maps to | Test |
|---|---|---|---|
| Hot cues, Rekordbox XML, Serato GEOB, Traktor | **Decided: dropped** ("keep it dropped", DJAI-357 stands). Not planned, not an open question. No crate/folder export either. | n/a | none (nothing to test); a test asserts that no cue/XML/GEOB writer exists in `intros` |
| Camelot key in the key tag, BPM tag, filename `Artist - Title (8A - 126 BPM - Intro Edit).mp3` | Planned as an **option, default off**. Camelot from the analysis key (`analysis/key_notation.to_camelot`), BPM = the song's BPM rounded to an integer, artist and title from the analysis metadata (`analysis/metadata.clean_title`, `split_artists`). Limit: `audio_io.MP3_CLEAN` strips all metadata (DJAI-272: the delivered file names no tool); the tags are added **on top of** it with `-metadata` for TKEY, TBPM, artist and title only, so no tool name appears. A missing artist or title drops that part of the filename, a placeholder (`is_placeholder`) counts as missing. Folder sorting is just the filename sorting by key then BPM; no crate files. | exists: `key_notation`, `metadata`; gap: tag writing in `audio_io.encode_mp3` | decode the MP3's tags with ffprobe: TKEY and TBPM equal the report values; no `encoder`/`TSSE` tag; the filename matches the pattern; a song without artist gets `Title (8A - 126 BPM - Intro Edit).mp3` |
| Own output directory, originals untouched | Already a rule (AGENTS.md); `run_intros` writes to `--out` | exists | the source file's SHA-256 is unchanged after a run |
| "Needs review" report | There is no manual review (DJAI-352). Songs that fail grid confidence, `no_groove`, `no_loop_window`, `peak_limited`, `live_drift` (unrescued) are **refused** with a reason row, or fall back to the Clean level where the transition FX are the cause. The report lists refusals and fallbacks per rule id | exists: `intro_flags`, `intro_rules`, `refused_row` | T11 report; every refused song has a flag and a reason; no song has an empty status |

### 5.3 Performance

| Item | Decision | Maps to | Test |
|---|---|---|---|
| Fast path: clean instrumental 4-bar section from the mix without separation | **Not viable under the new anchor.** `B_groove` is defined on the drums stem and rule 7 scores the drums stem, so separation is needed before either decision. A mix-only loop would also carry melody, contradicting the drums-only loop. Not in v2. If the owner wants it later it is a separate "instrumental loop" mode with its own tests. | gap | none |
| FP16 GPU separation | Not in the intros PRs. Checked: `stems_local.py` has no half-precision path (no `half()`, autocast or bfloat16 found). Belongs to the stems work (DJAI-182, 185); intros only calls the existing separator | gap, outside this plan | none |
| Stems cached by source SHA-256 | Partly exists: the analysis and the stems are cached per song in `WORK/<stem>/` (`analyze.py`, `load_stems`), so switching between 8 and 16 bars (or Intro/Outro) re-renders from cached stems without re-separating. The cache is keyed by **file stem**, not by content hash; `energy.py` keys only its lookup cache by SHA-256. A renamed or replaced file with the same stem would reuse stale stems | exists (by stem); gap: content key | switching `N` between two runs performs zero separator calls (counted with a stub); replacing the audio under the same file stem invalidates the cache (SHA-256 recorded in `analysis.json` and compared) |

### 5.4 Controls (customer-visible)

| Control | Values | Maps to |
|---|---|---|
| Length | Auto (rule 6, default), 8 bars, 16 bars | `intros.run_intros(bars=...)`; the 40 s cap still applies to a forced 16 |
| Loop content | Drums only (default), Drums + sub-bass (rule 7 family default can be overridden) | `intro_loop.pick_loop(bass_layer=...)` |
| Transition Energy | Clean / Club (default) / Hype (section 6) | `intro_fx.plan_fx(level, bpm, ...)` |
| Product | Intro (default), Outro, Intro + Outro (section 7.4) | `intros.run_intros(product=...)` |
| Mode | Club edit (default) / Full intro: no loop, skit kept (rule 5) | `--full-intro` |
| A/B preview of bars 7-10 against the original start | The report gives the render's bar-7-to-10 span (`preview_span_s`) and the source's first 4 bars (`original_span_s`); the site-v3 player (BUILD-LIST 39-43: PRs #375 and #376, both open) plays them if it can load a file plus two spans. Until they merge this is a gap on the site side, not an engine one | PRs #375/#376 (open) |
| Non-destructive output | own directory, source unchanged | exists |

## 6. Transition FX

All planned, none built. One post-FX stage, `intro_fx.post_fx`, applies the golden rules to every effect's output; no
effect repeats them. The customer sees **one** control, "Transition Energy". Recommendation: the per-effect dropdown
is **not** a customer control; it stays as a hidden `--fx <name|none>` option for tests and for the owner's own trials,
so the customer interface stays one setting (the owner can still choose "None" by picking Clean).

### 6.1 Reuse first (DJAI-368)

| Need | Existing code | Fit |
|---|---|---|
| HPF sweep | `mix/effects.hp_sweep(x, rate, f0, f1, curve)`: STFT mask, cutoff rising exponentially, starts dry with a 20 ms crossfade, tested in Mix | **Reuse, one sweep function.** The owner's biquad with carried state is a different implementation of the same effect; the STFT version already has no block-edge clicks, so the plan keeps it and adds only the parameters (`f0`, `f1`, last 15 ms dry). Presets: `light` 20 -> 250 Hz (the recipe's), `subtle` 30 -> 800 Hz, `dramatic` 30 -> 2500 Hz, `club` 30 -> 600 Hz. If PR-2 measures a zipper click or a failed monotonic test, switch to the sosfilt biquad then; not before |
| Riser | `fx.render_fx` presets `uplifter`, `whoosh`, `tonal_riser` (noise through a rising filter, seeded, `PEAK_CAP_REL` 0.5, `transition_fx.RISER_PATH`) | Reuse with a preset tuned to band-pass Q 4, 200 Hz -> 8 kHz, gain -40 -> -12 dBFS, cut 5 ms before B1; PR-2 checks that `FxPreset` can express it, else adds the preset to `fx.py` (the bank, not a second generator) |
| Snare roll | `fills.make_fill`, `transition_fx.ROLLS` (`snare_roll`) | Reuse the roll **grid**; the owner's source is a snare slice cut from `W_best` itself (gap: slice finder) |
| Reverse / suck-back | `transition_fx` `reverse`, `sucker`, `rev_cymbal` presets (library sounds) | The owner's version reverses the song's own first beats from B_first: gap; fall back to `sucker` when the slice is unusable |
| Echo | `mix/effects.echo_out` (high-passed at 250 Hz, feedback 0.5, mono-in repeats) | Reuse the structure; the dub throw needs ping-pong, a 400 Hz-3 kHz band-pass and feedback 0.45: gap (a parameter extension, not a second echo) |
| Duck / sidechain | `mix/effects` lift guard, `mix._place_riser` levels | check reuse in PR-2 |
| Width, tape stop, sub-kill | none | gap |
| Crossfade law and declick | `fades.crossfade_gains`, `declick` | reuse (rule 9) |

### 6.2 Effects

Positions are counted back from `B1`, the downbeat where the song enters. "dry" = untouched loop audio.

| # | Effect | DSP | Limits | Test (CI, synthetic) |
|---|---|---|---|---|
| 1 | HPF sweep | `hp_sweep` over the last 2 or 4 beats of the loop, exponential cutoff (presets above), last 15 ms before B1 dry | the drums-only loop has little below 150 Hz after the sweep: that is the point; on a loop with no bass the effect is mild | energy below 100 Hz falls monotonically across the sweep (per-beat values, tolerance 0.5 dB); no discontinuity at STFT hop edges: max sample step across a 512-sample boundary <= 3 x the p99 step elsewhere |
| 2 | Beat-4 mute (**only under a fill**, section 15) | the last `m` beats of the loop bed go to silence with a 15 ms fade-out; optional: the detected vocal pickup plays solo in the gap (rule 2/4 pickup span) | merged with the recipe's "mute the last 1-2 beats" | gap RMS < -60 dBFS with no pickup; with a pickup only the vocal-stem energy is present (loop-stem residual < -60 dBFS in the gap) |
| 3 | Noise riser | seeded pink or white noise over the last 2 or 4 bars, band-pass Q 4 sweeping 200 Hz -> 8 kHz, gain exponential -40 -> -12 dBFS, cut 5 ms before B1; optional -6 dB sidechain pump on each quarter note | deterministic by seed (the song's file stem hash, as `native_seed`) | envelope peak within 5 ms before the cut; identical bytes on two runs; the item-(g) peak and LUFS rules still pass |
| 4 | Snare roll | the loudest 1-5 kHz hit in `W_best`, a 1-beat slice from 5 ms before it; final bar: eighths on beats 1-2, sixteenths on beat 3, beat 4 silent or one hit; HPF rising 150 Hz -> 1.2 kHz, gain -6 -> 0 dB | refuse when no clear snare (the hit must be >= 6 dB over the window's median 1-5 kHz level [mine]); fall back to effect 1 | every roll hit within +-2 ms of its grid slot; fallback taken on a snare-less fixture |
| 5 | Reverse suck-back | 1-2 beats from B_first reverberated or exponentially decayed, reversed, faded -36 -> -9 dBFS, peak lands on B1 | uses the song's own audio before it plays: the slice is also heard normally right after, which is the effect | swell peak within 5 ms before B1 |
| 6 | Stereo width collapse | M/S over the last 2 bars: Side scaled 100 % -> 0 % | none when the loop is already mono (skip, flag `mono_loop`) | inter-channel correlation >= 0.99 by the last intro sample; the song's first bar is untouched (byte-identical) |
| 7 | Tape stop | last 1-2 beats resampled with a continuous rate curve 1.0 -> 0.15, then a 10 ms fade | pitch falls: avoid on a loop with sustained tonal content (bass layer on) -> Hype picks the riser instead | the rate curve is monotonic non-increasing; no click (max sample step <= 3 x the p99 step before it); silent (< -60 dBFS) by B1 - 5 ms |
| 8 | Dub echo throw | the last snare hit (beat 4 of bar N-1, or beat 2 of bar N) goes to a stereo ping-pong delay, dotted eighth or quarter, feedback 0.45, band-pass 400 Hz-3 kHz; the dry drums after it are muted; the tail may run into the song's bar 1 but stays high-passed | refuse when no snare there; the tail under the song is a mix of two things, so it is the only FX allowed past B1 - 5 ms (golden rule R3) | echo taps within +-2 ms of the grid; each tap lower than the one before; tail energy below 120 Hz < -60 dBFS |
| 9 | Sub-kill | 24 dB/oct HPF at 140 Hz over the last 2 beats (static, last 15 ms dry) | the simple alternative to 1; used when the sweep test fails or the loop has a bass layer | energy below 100 Hz drops >= 20 dB across that region |

### 6.3 Golden rules, one shared stage

| Rule | Method | Test |
|---|---|---|
| R1 | when a riser or reverse swell plays over the last beat, duck the loop by 2.0 dB [owner 1.5-2.5, my pick]; the sum must satisfy rule 11 (peak <= source + 0.1 dB and <= -0.3 dBTP; the owner's "0 dBFS" is looser, the stricter applies) | duck depth measured 2.0 +-0.5 dB; peak rule holds on the sum |
| R2 | every generated layer (riser, swell, echo) passes a steep 120 Hz HPF (4th order, 24 dB/oct) | each layer's energy below 80 Hz < -40 dB re its total |
| R3 | all FX are cut or ducked by B1 - 5 ms, except a high-passed echo tail | in B1 +-5 ms the FX bus energy below 120 Hz is < -60 dBFS |

### 6.4 Energy levels and the Auto choice

Auto uses the analysis genre and the BPM **after** `bpm_window`'s fold; **the BPM decides** when they disagree (an
effect is a tempo feel, a genre label is a vote), and a disagreement is recorded as `fx_genre_conflict`.

| BPM class | Range | Typical genres | Club (default) | Hype |
|---|---|---|---|---|
| A | 85-115 | hip-hop, R&B, reggaeton, pop | beat-4 mute (`m` = 1) + width collapse; suck-back instead of the mute when the loop is melodic (definition below) and BPM <= 100 | tape stop; suck-back if melodic |
| B | 118-132 | house, disco | 2-beat HPF sweep (30 -> 600 Hz) + width collapse | 4-bar noise riser (sidechain pump); plus snare roll from 128 BPM up |
| C | 133-175 | EDM, techno, trance, DnB | 2-beat HPF sweep + width collapse | 4-bar noise riser + snare roll |

Gaps closed [mine]: 115-118 BPM belongs to class B if the family is house/disco/edm/techno, else class A; below 85 uses the
doubled tempo of section 5.1 and then the table; above 175 is class C. Clean (any BPM): no FX and the pre-transient splices; **no mute unless a fill plays in the last beat** (the 4 Dec listen replaced DJAI-380's mute-in-Clean: a bare silent beat reads as a sudden drop). "Melodic" [mine, uncalibrated]: over the first 8 anchor bars the
median of `other_db - drums_db` (`mashup.analyse`) is >= -6 dB, i.e. the melody stem is within 6 dB of the drums. Where a
chosen effect refuses (no snare, mono loop), the Club fallback is the sweep, then Clean. Test: for each class and level a
synthetic song at a representative BPM gets the effect in the table; the 115-118 and >175 cases get the stated class; a
house-labelled song at 90 BPM gets class A and the conflict flag.

## 7. Further planned items

### 7.1 Elastic loop tempo for drifting live and classic tracks

Method: measure the local BPM over the first 8 bars from B_first (least squares over attack-placed downbeats, the
`tempo_map.segments` machinery on that span). Stretch the chosen 4-bar `W_best` loop by **one static ratio** to that
tempo, with Rubber Band in fine mode. This is a single-ratio stretch of a short loop, not keyframe stretching, which was
dropped because FFmpeg applies tempo changes only in about 23 ms blocks. Limits: ratio within 0.92-1.08, else refuse
`tempo_far` [mine]; no stretch when the two tempos differ by < 0.2 %, so clean songs stay sample-exact [mine]; one ratio
cannot follow a tempo that moves *inside* the 8 bars, so the check below can still fail. **Rubber Band availability**:
the `ffmpeg` on this box has the `rubberband` filter and `stretch.rubberband(pcm, tempo, rate)` already calls it
(`stretch.py:34`); `pyrubberband` and the `rubberband` binary are **not** installed here and are not needed. Whether this
FFmpeg build exposes the R3 engine (`engine=finer`) is **not verified**: PR-2 checks it first and uses the default engine
with a note if absent. The target box (the owner's PC, `docs/SETUP.md` says ffmpeg with rubberband on PATH) is assumed, not
checked. Test: a synthetic live track with sigma 8 ms jitter and a 1.5 % ramp; after the stretch, the re-tracked
(attack-placed) loop downbeats match the song's first 8 bars: mean bar length within 0.2 % and cumulative downbeat offset
within 5 ms (the grid gate) at bar 8; an unstretched control fails that test.

### 7.2 Sub-bass-safe splices (drums + bass mode)

Method: before slicing, the bass layer goes through a 30 Hz linear-phase FIR HPF (no rumble to click). Each splice point is
then snapped to a **positive-going zero crossing of the < 120 Hz low-pass signal**: the nearest qualifying crossing inside
the owner's window (5-10 ms before the 10 % attack, rule 9); if none lies inside that window, fall back to the short
fade of rule 9. The snap moves the splice by at most the window width, so the transient is still never inside the fade.
Limits: linear-phase FIR delays by half its length, compensated; a loop with no bass layer skips this. Test: on a
synthetic kick + 45 Hz sub-bass loop, the maximum step of the < 120 Hz band across the seam is <= 3 x the p99 step of that
band elsewhere in the loop (a plain 8 ms crossfade at a random phase is the failing control), and the splice still ends 5-10
ms before the attack.

### 7.3 De-bleed gate on the isolated drum loop

Method: a frequency-dependent fast-attack expander on the drums window, 3 bands (< 120 Hz, 120 Hz-4 kHz, > 4 kHz),
attack 1 ms, release 40 ms, threshold set per band from the window's own inter-hit floor, ratio 2:1 [all mine,
uncalibrated]; gate open on every drum onset, expand between hits. Applied only when the window's vocal-active share is
1-5 % (above 5 % the window loses in rule 7 anyway). Default **off** until PR-2's test shows the numbers. **X = 6 dB, Y =
0.5 dB** [mine]: inter-hit residual RMS (frames where the onset envelope is < 10 % of its peak) drops by >= 6 dB while every
hit peak stays within 0.5 dB, and the kick-band peaks within 0.5 dB. Test: synthetic drums plus a vocal-like noise band
injected at -35 dBFS between hits. Nothing like it exists in the repo (gap).

### 7.4 Outro edit (2-for-1)

Method: append `N` bars of the same `W_best` after the last true downbeat before the fade or end: the mirror of rule 4,
the last bar (counting back from the end, before `audit` tail silence) whose drum RMS is >= 0.4 x the median and has support;
songs that end on a fade are cut at the downbeat where the fade is below -6 dB of its level [mine]. Same grid, splice
(rule 9) and checks; the loop stops with a 15 ms fade on a downbeat. Product option Intro / Outro / Intro + Outro
(section 5.4). Test: the outro's first loop downbeat is an integer number of bars after the last song downbeat (+-2 ms on
attack times); the song part is sample-identical; an Intro + Outro file has both, with the same loop.

### 7.5 Already-has-DJ-intro detection

Rule [owner]: in the first 8 bars from the anchor, drum RMS >= 0.5 x the median **and** vocal energy < 0.05. The vocal
measure is read as the share of 50 ms frames that `mashup.vocal_activity` marks active (< 5 %) [mine; the owner's unit
is not stated]. **Superseded by the owner, 4 Dec 2026: "dont skip any song. song 4 need an intro".** The detection stays but is
**information only**: the plan carries the flag `has_dj_intro` and the report shows it; the song is **never skipped or refused**.
Its intro is built as for any other song: entry at the song's own start (`B_groove`, bar 0 in the normal case) and the loop from
the best window. General rule from the owner: no song is skipped; any remaining refusal is a real failure to fix, not a policy
skip. Test: a synthetic song whose first 16 bars are drums + bass only is flagged 20/20 and still planned; the same song with
vocals at bar 3 is not flagged;
benchmark case 5 (section 8.4).

### 7.6 MP3 encoder delay

`audio_io.encode_mp3` already writes the LAME/Info header (the "Lavf" mark is kept on purpose, DJAI-272; `libmp3lame` is
present in this box's FFmpeg). Test: decode the MP3 with ffmpeg and compare to the WAV master: the first-downbeat time
(attack-placed) differs by <= 1 ms; the same test on a file encoded without the header is the failing control. WAV (32-bit
float, kept with `--keep-wav`) and AIFF (24-bit, new, a one-line `ffmpeg -c:a pcm_s24be`) are offered as lossless outputs;
AIFF is 24-bit with TPDF dither [mine].

### 7.7 Automated audio tests on every output (item g)

- **Grid drift:** re-track the export (attack-placed downbeats). The distance from the intro's first downbeat to the
  song's first downbeat is an integer number of 4-bar units, +-2 ms. The raw tracker is quantised at 20 ms, so the test
  measures attack times, not tracker times; in CI the fixtures are exact.
- **Loudness:** integrated LUFS (`loudness._lufs`) within +-1.0 LU of the source.
- **True peak:** output <= source + 0.1 dB and <= -0.3 dBTP (rule 11). Our house ceiling differs: -6 dBTP (DJAI-347)
  applies only through the mastering chain, which edits do not use. Where an input is above -0.3 dBTP the stricter -0.3 wins
  and the gain is recorded.

## 8. Product options that depend on other work

All three need work outside this plan and are built after PR-3.

### 8.1 Quick Edit ("1 chorus")

Keep intro + verse 1 + chorus 1; at the downbeat that ends chorus 1 splice in the `N`-bar `W_best` outro; verse 2 and
chorus 2 are removed on bar boundaries. Depends on the analysis section labels (`structure/sections.py`, and PR #397 /
the sections session, which stacks on #387; neither is on main): **no second section finder is written**. Refuse and offer
the normal edit when chorus 1 is not found with confidence >= 0.6 [mine; the sections work defines its own score, this
threshold is replaced by its documented one when #397 lands]. Test: the cut is on a downbeat within +-2 ms; the re-tracked grid
is continuous across the cut (interval std < 5 ms); no vocal cut mid-word (`vocal_active` is false at the cut, within 50 ms).

### 8.2 Acapella-out outro

When the song ends on a chorus with strong vocals (vocal-active share >= 60 % over the last 8 bars [mine]), the last 4
bars are the vocal stem only with a high-passed echo tail (R2). **Clean-version rule:** if the order is the clean
version, the exposed acapella must be the clean (masked) vocal (`analysis/clean_edit.py` censor spans); if the clean report
is not `ok`, acapella-out is refused. Test: non-vocal stems in those bars are < -60 dBFS; the clean check passes; a
fixture with an unmasked explicit word in the exposed bars is refused.

### 8.3 Customer DJ drop / voice tag

One uploaded WAV, aligned so it ends on bar 8 beat 4 (bar `N` for 16), just before B_first; the loop is ducked by 4 dB
while the drop is active (envelope follower on the drop); R2 and R3 apply (120 Hz HPF, cut by B1 - 5 ms). Limits (all
mine, to be confirmed): WAV only, 44.1 or 48 kHz (resampled), <= 8 s and <= 5 MB, shorter than the intro, loudness matched to
the loop's RMS. **Retention:** deleted with the job (DJAI-157); saving to the customer's account is a separate, later
feature and needs the account system, which does not exist yet; no storage place is invented here. Test: the drop's end
within +-5 ms of B1 - one beat; measured duck depth 4.0 +-0.5 dB; rule 11 holds; a 12 s file, an MP3 and a 96 kHz file are
refused with reasons.

### 8.4 Benchmark of five edge cases (built first)

The owner asked for this **before any DSP tuning**; it is PR-0.

| Case | CI fixture (numpy, no recordings, DJAI-037) | Real-track layer |
|---|---|---|
| 1. clean 4/4 house | kick + clap + hat + bass at 124 BPM, 3 sections, noise-band "vocal" in the second | `30-87184f57...` (backup `22-931686d6...`) |
| 2. 2-beat vocal pickup | the same song with a noise "vocal" starting 2 beats before bar 1 | `16-2c77520c...` (backup `06-5d31a5dd...`) |
| 3. 15 s spoken skit or pad | 15 s of pad plus a noise "speech" band with no drums, then the groove | `05-d0a3cd7f...` (backup `27-e050dc7f...`) |
| 4. live funk/disco with drift | beat grid jittered sigma 8 ms and a 1.5 % ramp, built by resampling segments | `26-b242b8f9...` (backup `27-e050dc7f...`) |
| 5. already has a 16-bar DJ intro | 16 bars of drums + bass, then the song | **none**: synthetic-only unless the runner finds one |

The CI layer is `tools/analysis/synth_testset.py` `intro_case` (section 4); every intro, outro and FX test runs on it.
The real-track layer is a script that runs the chosen songs on the session workspace or the owner's PC and prints a
pass/fail table with the section 4 pass marks. The songs are named only by their address: release
`djai-private-playlist24-inputs-20261015`, asset `NN-<64 hex>.mp3` (full names in `docs/SETUP.md`, which PR-0 extends with
these five rows). **How they were picked, and what that is worth:** the repository holds no per-song analysis or labels
(genre, pickup, beatless opening, drift, existing DJ intro); those live in the owner's `work/tracks`, not in Git. I
therefore chose **candidates from the song titles in the release index, using my own knowledge of the recordings, which is
unverified**, with the one repo-documented fact that song 30 is "dense drums/electronic" (`docs/stems/LAUNCH-ORDER.md`). The
choice is made checkable: the runner measures each case's criterion on its candidates with PR-1's `intros plan` and keeps the
first that satisfies it, otherwise that case is **synthetic-only** and the table says so. Criteria: case 1 start class
`clean`, `B_groove == B0`, grid check passes, BPM 118-132; case 2 start class `pickup` (or a vocal pickup before a later
`B_groove`); case 3 `B_groove - B0` >= 12 s; case 4 window std >= 5 ms (`live_drift`) or `beat_grid.decide` = `dynamic`;
case 5 `has_dj_intro`. For case 5 I have no candidate. No recording is committed.

## 9. Post-render QA validator (DJAI-381)

An automated check, `src/djai/lean/intro_qa.py`, that runs on **every exported intro or outro edit**. It is the acceptance
gate (DJAI-352): a failure means **refuse or fall back, never ship**. The fallback ladder is Hype -> Club -> Clean (only
for failures caused by an FX), otherwise refusal with the failed check's id; nothing goes to a human reviewer. It is built
in PR-0, together with the synthetic fixtures, before any DSP tuning. The owner said "6 checks" and listed five; five are
specified. Planned only; every number not marked [owner] is a starting value, **to be measured on the benchmark**.

It reuses, and does not copy: `analysis/gridaudit.audit` (`grid_qa`), `analysis/attack.attack_times`,
`fades.correlation`, `loudness._lufs` and `audio_io.true_peak_dbtp`, the PR #385 mono-fold report (open) and
`mashup` band levels.

| # | Check | Measurement | Pass mark | Notes and reconciliation |
|---|---|---|---|---|
| 1 | Grid integrity | Re-track the first 45 s of the export with **attack-refined** times (`attack_times`, kick band 20-150 Hz; raw Beat This times are quantised at 20 ms, so +-5 ms cannot be measured on them) | (a) `B_export[0]` within +-15 ms of the file start, allowing the 10 ms pre-roll of rule 9, i.e. `|B_export[0] - 0.010| <= 0.015 s` [owner +-15 ms]; (b) the song entry (bar `N+1`) matches a detected downbeat within +-5 ms [owner]; (c) every beat interval across the intro and the hand-over splice within +-1.5 % of `60/BPM` [owner] | A beat without a usable attack is skipped; fewer than 90 % usable beats = the check cannot judge and **fails closed** (refuse). 45 s covers 16 bars down to 96 BPM (the 40 s cap of rule 6). **Reconciled with section 7.7:** both stay; the intro-beat-1 to song-beat-1 distance is an integer number of 4-bar units within **+-2 ms** (7.7), the entry-vs-downbeat match is +-5 ms here; where they measure the same thing (the entry position) the stricter +-2 ms wins |
| 2 | Splice click detector | For every splice (loop seams at the end of bars 4, 8, 12 and the hand-over at 16; for `N = 8`: bar 4 and 8), the +-5 ms window around it: `max|diff|` of the mono signal, and energy above 12 kHz | owner's rule: `max|diff|` <= 1.5 x the mean `|diff|` of the surrounding 50 ms of drum audio. **Kick-safe form (the gate):** `R = max|diff|(splice window) / max|diff|(the same window position one bar earlier)` <= 1.5, and `>12 kHz` energy in the window <= reference + 3 dB [3 dB mine] | A kick transient inside the window would trip the owner's raw form, so the reference is the **same beat position one bar earlier**, which holds the same kick unspliced (rule 9 puts the splice 5-10 ms *before* the attack, so the window sees only the rise's start). The raw form is still computed and reported; PR-0 measures how often it fires on an **unspliced** fixture (a false-positive rate we expect to be high for kicks) and the 1.5 x threshold is checked against the fixtures before it is trusted |
| 3 | Loudness continuity | Integrated LUFS (`loudness._lufs`) of the intro vs the first 16 bars of the song body; whole-file true peak; whole-file LUFS vs source | intro within **-2.5 to +0.5 LU** of the body [owner]; whole-file true peak <= source + 0.1 dB and <= -0.3 dBTP (the stricter edit rule, not the owner's -0.1 dBTP); whole-file LUFS within +-1.0 LU of the source | A body shorter than 16 bars uses what exists. The loop gain target (-1.0 LU, row G15) sits in the middle of the band |
| 4 | Vocal and mud audit | `R_mud` = RMS 300 Hz-3 kHz minus RMS 40-120 Hz (dB) of the intro vs of the song body's chorus; low-end (< 150 Hz) L/R Pearson correlation of the intro | `R_mud(intro) <= R_mud(chorus) - 6 dB` ("clearly lower" = 6 dB [mine]); low-end correlation > 0.85 [owner] | Chorus = the first section labelled chorus (`structure/sections.py`; PR #397 improves it, no second finder); where none is found, the loudest 8 bars of the body. Bars carrying an intentional pickup or a DJ drop are excluded from `R_mud`. Correlation via `fades.correlation` on a 150 Hz low-pass; the #385 mono-fold block is the song-level cross-check once it merges |
| 5 | Diagnostic PNG | Per test track: top, the +-200 ms junction waveform with the downbeat and the splice window marked; bottom, a full-track mel spectrogram | **not a gate** (DJAI-352: nobody checks by ear or eye) | Written to the output directory as `<stem>_qa.png`, **never to Git**. Reuses `analysis/gridclick.py` where it fits; Build I's spectrum strip (BUILD-LIST) is not on main and its fit is unchecked |

**Tests of the validator itself (PR-0), on the synthetic fixtures:** each check passes a clean render 20/20 and fails its own
injected defect 20/20: the entry shifted by 8 ms (check 1b), a seam with no fade (check 2), the intro 6 dB too quiet and 6 dB
too loud (check 3), a melody-and-vocal-heavy intro and an anti-phase low end (check 4). The fail-closed rule is tested with
a render whose beats have no attacks.


## 10. PR breakdown and order

Core: four PRs (PR-0 to PR-3), then two option PRs that wait on other work. All branch from main **after #404 merges**
(they import `analysis/audit.py`, `attack.py`, `timeline.py`, `beat_grid.py`, `tempo_map.py`, `mashup.py`, `fades.py`); until
then a PR can be stacked on `claude/peaceful-mayer-5lwyub`. Each PR has its own unit tests and green CI; none changes Mix.

0. **PR-0 Benchmark suite and QA validator, first** (owner: before any DSP tuning; the validator is the acceptance gate, section 9). `tools/analysis/synth_testset.py` `intro_case` (five edge
   cases of section 8.4 plus the click/kick fixtures of section 4), `intro_qa.py` with its five checks and the defect fixtures, the real-track runner script that prints a pass/fail
   table, the `docs/SETUP.md` rows for the five chosen songs. No product code; the tests exercise the (still missing)
   functions only through the interfaces named here, so the first run is a table of expected failures.
1. **PR-1 Anchor** (`intro_anchor.py`, `analysis/audit.py` `first_audible_s`, `has_dj_intro`, `intro_bars_for`, `intros plan`
   CLI that prints start class, B0, `B_groove`, N and the grid check per song, no audio). Tests T1-T5, T7, section 7.5.
   Gives the first real-song numbers with no audio rendering risk.
2. **PR-2 Loop, splices, FX** (`intro_loop.py` with rule 7 and the elastic stretch, `fades.splice_at`, sub-bass-safe snap,
   de-bleed gate (default off), `intro_fx.py` with the shared post-FX stage and effects 1-9, `measure_intro_seam` generalised
   and moved, helpers imported from `intro.py`). Tests T6, T8, T9, T10, sections 6.2-6.3 and 5.1-5.3. Needs PR-1's `anchor`
   dict but not its CLI, so a second agent can own `intro_loop.py`, `intro_fx.py`, `fades.py` while PR-1's owner keeps
   `intro_anchor.py`, `audit.py`; merge 1 then 2. The weights of rule 7 are measured on PR-0's real-track table before
   they are changed.
3. **PR-3 Command and cleanup** (`intros.py`, `cli.py intros --full-intro --energy --fx`, `intro_flags.py`, `intro_rules.py`, the QA validator wired into every export,
   port of `MIN_SONG_SECONDS` and its tests, `docs/LEAN-PIPELINE.md` section, `HANDOVER.md` "Latest results", the T11
   private-song report). What it carries over from #311 comes from its archive tag (recorded in `docs/PROGRESS.md`) and only if it has a job: `fade_in`, the report/markdown/`--resume` skeleton of `run_intros`, the flags and rules registries (rewritten), `MIN_SONG_SECONDS`. #311 is already closed and archived (DJAI-380).
4. **PR-4 Outro and tags** (outro edit 7.4, ID3 key/BPM tags and filename option, AIFF output, SHA-256 stem-cache key).
   After PR-3.
5. **PR-5 and later, each waits for its dependency:** Quick Edit (needs the sections work #397/#387), acapella-out (needs
   the clean report `ok`), customer DJ drop (needs the web upload path and a retention decision), A/B preview (needs the
   site-v3 player, #375/#376).

Helper models (DJAI-300): coordinator on Opus; Sonnet for PR-0 to PR-2 code and tests; Haiku for the mechanical removals in
PR-3; the T11 and benchmark measurement runs are a measurement campaign (Opus reads the numbers, nobody judges audio).

## 11. Open questions (only the owner can answer)

None. The four earlier questions are decided (DJAI-380, top of this page) and the five benchmark songs were picked by the
rule in section 8.4. Uncalibrated starting values I chose, each **to be measured on the benchmark** and changed only
with numbers: the loop gain target (-1.0 LU), the fade/crash/roll definitions, the 40 s cap, the mute/FX parameters in
section 6, the "melodic" rule, the de-bleed gate settings, the Quick Edit threshold and the DJ-drop limits.

## 12. PR-4: effect picker and stem-sourced FX (owner spec DJAI-394/396)

Built in `intro_pick.py` (signals, rules, Transition Energy scaling) and `intro_fx.py` (renderers and the shared `post_fx`).
It replaces the genre-Auto of section 6.4 (`plan_fx`, `bpm_class` are gone). **Implemented and tested on synthetic fixtures only;
nothing is measured on real songs or listened to.** `[owner]` = the owner's number, `[proposal]` = mine, no data behind it.

**Four signals** (recorded in the report as `pick.signals`): BPM from the grid; `delta_e_drop_db` = RMS dB of chorus-1 bar 1 minus
the bar before it (sections: `--analysis`, else the cached record in the stems or `--out` directory, else `analyze.analyze` runs and caches in `--out`; if none is available the report says `pick_degraded: no_sections: <reason>`, ΔE is `null` and rules 2 and 3 do not fire);
`r_sub` = share of sustained (> 0.3 s) among sustained and short (< 0.2 s) bass notes, from `stem_gates.sub_events` (the B3 detector of #424, 30-120 Hz band), "high" at >= 0.5 [proposal];
`vocal_start` = `pickup` (vocal running up to B_first for 0.3-1.8 s, `intro_anchor._pickup_before` with a 1.8 s look-back at any tempo), `immediate` (vocal in the first beat) or `none`; "moderate energy" =
the entry bar at most 3 dB over the song's median bar [proposal].

**Rules in priority order** (first match wins; the beat-4 mute is under every pick): 1 pickup -> mute only; 2 BPM >= 124 and
dE > +4 dB -> 4-bar sidechained noise riser + snare roll; 3 116 <= BPM <= 132 and dE <= +4 dB -> 2-beat HPF sweep 30 -> 700 Hz +
width collapse; 4 85 <= BPM < 116 and high R_sub -> bass drop-out (tape stop is not built); 5 immediate vocal at moderate energy ->
suck-back. Fallback (grid flags, or nothing matches) -> no FX, the pre-transient crossfade. The report keeps `rule` and `why`.

**Guardrails:** the snare roll only when the loop's beat-2 snare has a crest factor (peak / RMS over 50 ms) above 4.0, else the HPF
sweep takes its place (recorded in `pick.guardrails`); a stretched loop gets no bass drop-out (the bass is not stretched); a riser is
never paired with a suck-back (`effects_for` asserts it). **Transition Energy:** Clean is the pick reduced per rule to mute / crossfade / HPF sweep (`intro_pick.CLEAN`: rules 2 and 3 keep an HPF sweep; rules 1, 4, 5, the scratch and the fallback keep only the beat-4 mute and the crossfade); Club is
the pick; Hype adds at most one support layer, the vocal echo throw when a hook was found and the primary is not the suck-back.
The QA fallback Hype -> Club -> Clean is unchanged.

**The four FX** (`4 bars` = the last 4 bars; "bar 8" = the last bar, for 16-bar intros too): (1) *reverse suck-back*: first beat of the
vocals at B_first (the melody when it is below -45 dBFS) + 1.5 s of silence, a numpy Freeverb (room 0.85, damping 0.4), reversed,
trimmed to 2 beats, HPF 250 Hz, exponential fade-in -36 -> -6 dBFS, hard cut at the entry (exempt from R3's 5 ms cut by the owner's spec);
(2) *vocal echo throw*: an isolated 1-2 beat vocal hook in verse 1 / pre-chorus (a run of active 50 ms frames with a beat of silence
either side [proposal]), BPF 400 Hz-3 kHz, ping-pong delay 45 % feedback (1/4 under 100 BPM, else dotted 1/8 [proposal]), from bar N-1
beat 1, faded out by the entry, loop ducked 2.5 dB; (3) *snare roll*: the beat-2 snare as a 1/8-note slice starting 5 ms before its
transient, bar N: quarters on beats 1-2, eighths on beat 3, three sixteenths on beat 4 (the fourth silent), HPF sweep 120 Hz -> 1.2 kHz
and -4 -> 0 dB; (4) *bass drop-out*: the bass stem at 50 % over the last 4 bars up to bar N beat 2, muted at beat 3 by a 10 ms fade
ending on a zero crossing, drums high-passed at 150 Hz for the drop; the bass layer is a gain envelope on the bass track, so the
melody/bass blend of PR-3 can feed it.

**Not measured / known limits:** the thresholds marked [proposal]; the picker on real songs (the owner's songs are the first measurement);
the sidechain pump (-6 dB, 120 ms) is a starting value; `--analysis` must supply the chorus (no section finder is run by `intros build`).

## 13. PR-5: the turntable scratch (owner spec DJAI-397/398)

`intro_scratch.py` builds a one-bar scratch in the last intro bar from the song's own first syllable or stab; picker rule **1b** sits
between rule 1 (pickup -> mute) and the energy rules. **Implemented and tested on synthetic fixtures only; nothing measured on real
songs, nothing listened to.** The audio is a heuristic imitation of the owner's recipe, not a model of a turntablist.

**Reuse:** the groove is read with `scratch.read_groove` (the windowed-sinc, speed-tracking reader of `scratch.py`: backward motion plays
reversed, the slope of the position curve is the pitch, no aliasing at 1.6x). That replaces the owner's "cubic interpolation", which
aliases at speed. `scratch.py`'s technique tables, RIAA/cartridge chain and sample chooser are **not** used: the owner's pattern is not one
of its `Technique`s and its chain has no place in this recipe. No scratch code is duplicated.

**Slice:** the first transient in the vocals (else the melody) within the first 0.5 beat at B_first, starting 5 ms before it, 0.5-0.85
beat long (the owner's 0.5-1.0, shortened so the baby scratch's out-and-back at 1.2x fits one beat [proposal]), high-passed at 250 Hz.
The "first sharp melody stab of chorus 1" fallback was superseded by DJAI-398: the melody counts only at B_first.

**Interpretations (coordinator calls, 4 Dec; acceptance is automated, DJAI-352):** beat 3 is two 3/8-beat units, the flare runs to the entry, the level is -9 dB [proposal, QA-driven], the slice is at most 0.85 beat, and the clip comes before the band-pass.

**Pattern** (beats of the last bar, 0-based): beats 1 and 2: baby scratch, 0 -> 70 % of the slice at 1.2x and back at 1.2x, fader open;
beat 3, first 3/4: two double-chirp units at 1.6x with the fader shut at each forward peak [my reading of "two 1/8 double chirps"; each
unit is 3/8 beat]; beat 4: a forward push 0 -> 100 % of the slice across the beat with the fader ON/OFF/ON/OFF/ON in five equal bursts
(3 clicks), the last burst closing as the song enters [the owner's "4.0-4.75" window would leave a quarter-beat gap; this ends at the
entry]. Every fader edge is 3 ms. **Polish:** soft clip tanh(1.5x), then band-pass 300 Hz-6.5 kHz (8th order, one filter run, state carried
over the whole layer), then back to the signal's own peak so the true-peak rule holds (no `np.clip`). The owner's order was band-pass
then clip; clipping first keeps the clip's products out of the low end (measured on the synthetic tone: -46 dB under 200 Hz, against
-17 dB the other way). Placed 9 dB under the loop [proposal; at -6 dB the QA mud check failed on the fixture]; the drums are high-passed at
400 Hz and 6 dB down on beats 3-4 (the owner's second option).

**Auto-select (DJAI-398)**, all must hold: (1) 80 <= BPM <= 115; (2) the first 0.5 beat at B_first has crest factor above 4.5 (vocals, else
melody); (3) Transition Energy is not Clean (`effects_for` strips it, the edit falls to the beat-4 mute). Red lights, never a scratch:
genre family house, tech_house, techno, melodic_techno, trance, dnb; four-on-the-floor at 120-145 BPM is outside (1) already; low-crest
material fails (2); a pickup is rule 1. An unknown family qualifies. The report (`pick.signals.scratch`) says which of bpm_ok, crest, red
light held. The scratch is the primary driver: no riser, no suck-back, and the Hype echo throw is not added beside it (asserted).
"Hype prefers scratch when eligible" and "Club uses it when it is the matrix pick" come out the same way: when eligible the matrix pick is
the scratch, Hype keeps it without a support layer, Clean drops it.

**Not measured:** the crest threshold 4.5 is the owner's, its fit to real syllables is unknown; the slice-length cap, chirp-unit length,
level and the 8th-order band are [proposal]; how it sounds is untested.
## 14. PR-3: the melody tease (implemented 4 Dec 2026; ledger DJAI-390..395)

**Numbering.** In the coordinator's numbering of 4 Dec, PR-3 is the melody tease; section 10's former "PR-3 command and
cleanup" is a later PR. Branch `claude/intros-v2-pr3-20261204`, stacked on PR #426 (the intro builder); rebase onto main when
#426 lands.

**Ledger.** The owner's rows DJAI-390..399 are in the ledger PR #346, which owns the ledger and checklist; this PR does not edit them. Implementation status: implemented, synthetic fixtures only, listening accepted: none.

**Status words (AGENTS.md).** *Implemented*: yes, `src/djai/lean/intro_tease.py`, hooks in `intro_render`, `intro_qa`,
`intro_fixtures`, `cli`. *Measured on these songs*: **no real song**; the numbers below are from the synthetic fixtures
(`intro_case(..., melody=...)`). *Listening accepted*: **none** (the owner does not listen, DJAI-352). Every [proposal] is a
starting value chosen on those fixtures, not a calibrated threshold, and every score is a heuristic, not a probability.

**What it does.** `djai.lean intros build ... --tease {drums,tease}` (default `tease`; `drums` is PR-2's intro, byte for
byte). With `tease`, one 1-bar motif (2 bars for the hip-hop loop) of the melody ("other") stem is added to the intro's
last bars; the drum loop, Transition Energy (`--energy`, unchanged), mute and the song after the entry are PR-2's. Everything
the tease does not use is reused: `fades.declick`, `hear.probes.peaking` (the bell), `ears.common.band_sos` (every filter),
`intro_loop.downbeat_grid`, `intro_fx`, `setplan.estimate_key`, `intro_qa.validate`.

### 14.1 Source (DJAI-390)

Per bar of the drum-attack downbeat grid, on the melody stem: mean-square level, crest factor (peak over RMS), gap share
(10 ms frames more than 20 dB under the bar's loudest frame), spread of the frame levels, the vocal stem's level over the
bar **plus the 200 ms overhang** and the next 200 ms's peak against the bar's.

| Class | Rule [proposal] | Fixture values (stab / pad / noise burst) |
|---|---|---|
| eligible | melody bar level > -45 dBFS **and** vocal stem <= -50 dBFS over bar + overhang **and** no 50 ms vocal frame over -42 dBFS | the tail rule is why bar 5 of the fixture (vocal starts at bar 6) is not eligible |
| stab-like | crest >= 12 dB **and** gap share >= 0.30; score = crest/20 + gaps - 0.5 x next-hit ratio | crest 23.2 / 8.9 / 29.5 dB; gaps 0.89 / 0.00 / 0.92 |
| pad-like | crest < 10 dB **and** frame-level spread < 2 dB | the fixture pad is 1 dB under the crest limit and 0.7 dB under the spread limit: thin margins, a real pad may land either side |

Choice: the best stab-like eligible bar; with none, the bar just before chorus 1 if it is eligible and not pad-like; else `dense_pads`. Chorus 1 comes from PR-4's `intro_render.find_sections` (`--analysis`, the cached record, or a fresh `analyze` run; `{chorus1_s, verse_s}`); the tease adds no section reader and no option. The chorus level is the melody stem's mean-square level over 4 bars from chorus 1 [proposal]; with no sections, the 90th percentile of the playing bars (`chorus_level.source` says which) and no turnaround fallback. The record has no pre-chorus label, so pop/reggaeton/afrobeats look for their pluck in the 8 bars before chorus 1 [proposal] and otherwise scan everywhere. Limit: a bar-wise scan finds a periodic stab,
not "the hook"; it cannot tell a catchy riff from a repeated chord stab.

### 14.2 Arrangement, sound, tail (DJAI-391)

`intro_tease.arrangement(n_bars, family)` is the table, tested bar by bar. Default: 8 bars (owner's update of 4 Dec,
DJAI-394, replacing the flat -5 dB): bars 5-6 LPF 1.5 kHz at -6 dB, bar 7 3.5 kHz at -4 dB, bar 8 6 kHz at -2 dB, muted on beat 4;
16 bars: bars 9-12 1.8 kHz at -6 dB, 13-16 6 kHz at -3 dB. The pop pluck takes the first three of those rows; the hip-hop loop
keeps its own 1.5 kHz at -5 dB (DJAI-392). Interpretations, mine, to be
confirmed: (1) the 16-bar dB values are re the melody stem's chorus level, like the 8-bar -5 dB; (2) bar 8 (16) carries the
stab on beat 1 and the loop's existing last-beat mute (`intro_loop.apply_mute`, one beat for every length, DJAI-380) is the
"mute the melody on beat 4"; the HPF sweep alternative is Transition Energy's `hp_sweep`, which passes the tease too;
(3) "20 % wet" is a 0.2 send added to the dry stab (dry stays unity, so the tease level is the stab's level); the ping-pong
delay has 6 repeats [proposal]; (4) the light sub on bars 5-8 of a 16-bar intro is not built (the bass layer of PR-2
covers it when on).

Chain per hit: slice (6 ms before the attack to the bar end + 200 ms) -> `fades.declick` -> HPF 200 Hz (4th order = 24
dB/oct) -> bell -2.5 dB at 350 Hz (Q 1 [proposal]) -> LPF (2nd order = 12 dB/oct) at the bar's cutoff -> level to the melody
stem's chorus level + the bar's dB -> stereo delay (1/8 = beat/2; dotted = x1.5 for house/techno). Filter tests measure
the HPF slope (>= 22 dB at 100 Hz, > 20 dB per octave below), the bell (-2 to -4 dB at 350 Hz including the HPF's share),
the core (800 Hz-3.5 kHz within 0.6 dB with the LPF open) and the LPF (-3 dB at the corner, -12 to -17 dB an octave up).

**Tail:** the overhang is 200 ms [owner 150-250], faded exponentially to -40 dB at its end [proposal]; if a new hit starts
inside it (the next bar's stab at the bar line), the overhang is cut 3 ms before that hit, so two aligned copies are never
summed; a sustained note is not a hit. The slice end is declicked; there is no cut at the bar line. A tease cut by the
intro's end is faded over 3 ms.

### 14.2b Bass blend (DJAI-395) and the layers PR-4 builds on

With `--tease tease` the bass/808 stem is its own layer: the stem's loop (same window and stretch ratio as the drums, its own
splices snapped to a zero crossing, `intro_loop.render_loop(snap=True)`) times a per-bar gain, `intro_tease.bass_gains`:
**0.5** (amplitude, as PR-2's 0.4) on the last four bars (bars 5-8 of 8, 13-16 of 16); before them 0.4 only when the family
(house, techno, reggaeton, plus pop and afrobeats under the tease) or `--bass on` asked for bass, else silence. A change of gain
is an 8 ms equal-gain ramp ending 7.5 ms before the bar's downbeat (`bass_envelope`), so there is no step inside a bass note.
The same loop gain (`loop_level_gain`, 1.0 LU under the body) scales drums and bass together; PR-4's `bass_dropout` (50 % on the last 4 bars, cut at bar-N beat 3) is driven by this layer (`bass_full`, the stem's loop at the loop's level) instead of its own whole-loop render, and when it is picked the tease's own late bass blend is left out so the two never add; the early 40 % part stays; the loop's seam attacks are
measured on drums plus that early bass, because the kick-band validator hears both (without this the grid check missed the
entry by 2.7 ms on the pop fixture). PR-2's whole-loop bass blend is used only with `--tease drums`.

`render_edit(...)["layers"]` returns `drums`, `bass` and `tease` as separate arrays on the intro's time axis (not JSON; the
file report leaves them out). They are summed before the Transition Energy effects and the last-beat mute, so **the PR-4 bass
drop-out from bar 8 beat 3 is a gain envelope on `layers["bass"]`** followed by the same sum and FX (the PR-4 owner re-runs
`intro_fx.shape_loop`/`apply_mute` on the new sum). The bar-8 drop-out, snare roll, echo throw, suck-back and the effect picker
are not built here. A tease that falls back keeps the bass layer (the "drums (+bass)" of DJAI-392); only `--tease drums` and a
bass layer that itself fails QA give PR-2's intro unchanged.

### 14.3 Fallbacks and the root-note alternative (DJAI-392)

| Case | Result | Reason in `tease.reason` |
|---|---|---|
| no eligible bar (every melody bar has vocal, or the melody is silent) | drums (+bass) | `no_vocal_free_window` |
| the best bars are pads | drums | `dense_pads` (+ the best crest) |
| high-band flatness > 0.5 with >= -40 dB of the window in 6-16 kHz | drums | `separation_artefacts` |
| the first groove bar already carries the melody (eligible, not a pad, within 6 dB of the median playing bar) | drums (+bass) **(was: refused; most real songs carry the melody on the groove bar)** | `redrum_not_built` |
| the tease builds but fails `intro_qa` at Hype, Club and Clean | drums + the bass layer, then (if that fails) PR-2's intro | `tease_qa_failed: <checks>` |

**Re-Drum (iconic riff on bar 1) is not built.** It changes the song's own audio (drums under the original opening) and
needs its own QA (the validator's intro/body split does not describe it); too big for this PR, so that song falls back to
the drums intro (`redrum_not_built` in `tease.reason`, the report says it is not built). `--tease drums` still gives it PR-2's intro. "Iconic"
cannot be detected: the proxy is "the melody plays, non-pad, on the first groove bar", which also refuses songs whose bar 1
melody is merely a pad-free chord.

**Root note.** When the melody tease fails and a key is known (`key` dict or callable, from `setplan.estimate_key` on
the other + bass stems; the callable runs only when needed), a one-beat stab from the bass stem: the loudest vocal-free beat 1
whose strongest partial (30-400 Hz FFT) is the tonic's pitch class, low-passed at 500 Hz [proposal], at -10 dB under the median
beat-1 level of the bass stem, on beat 1 of the last four bars (bars 5-8; 13-16 of 16). If no bass note is on the tonic: a
synthesised sine of the tonic in the C2 octave with a 250 ms decay, only when the key's best-minus-second correlation margin
is >= 0.03 [proposal]; below that, or with no key, drums. The key is a global heuristic (relative major/minor and fifths are
close), so the root can be wrong; the bass-cut route verifies it against the audio, the synthesis route does not.

**Genre rules** use the existing family keys: house, techno (every 2 bars, dotted 1/8); hip_hop, trap, rnb (2-bar motif when
the next bar is also eligible, else 1 bar, repeated over the last four bars, LPF 1.5 kHz, -5 dB, the loop's beat-4 mute on the
last bar); pop, reggaeton, afrobeats (3 plucks, the bass layer forced on for the drums+bass bars 1-4 unless the customer
set `--bass`); every other family and `None`: the default. A 16-bar hip-hop/pop table uses the last 8 bars [proposal;
those families are 8-bar families under rule 6, so it only applies to a forced length].

### 14.4 QA (DJAI-393)

`intro_qa.check_tease`, run by `validate` only when an edit has a tease: energy below 180 Hz of the tease layer <= -30 dB re
its total (8th-order low-pass; **waived for a root-note tease**, a bass note by definition), and the vocal stem over the
source window plus overhang <= -50 dBFS (always, for the synthesised root too: not applicable, it has no window). An empty
layer or a missing vocal slice fails closed. The other four checks (grid, splice, loudness incl. true peak <= source + 0.1 dB
and <= -0.3 dBTP and +-1 LU, mud) run on the edit with the tease in it. On the house fixture the tease edit measured:
intro -1.02 LU from the body, true peak -3.1 dBTP (source -3.1), tease band below 180 Hz -47 dB, vocal -120 dBFS. Order of
fallbacks: tease + bass layer at the requested Energy -> Club -> Clean -> bass layer alone (same ladder) -> PR-2's drums-only intro (same ladder) -> refusal.

### 14.5 Tests and what they do not show

`tests/test_lean_intro_tease.py`, synthetic only: fixtures (stabs, pad, artefact noise, riff at bar 1, vocal overlap), every
selection rule, the turnaround fallback, the filters' measured responses, the tail, the delay taps, every arrangement row and
the layer's bars, drums-only before the first hit and a sample-identical song after the entry, the -5 dB level, every
fallback and its reason, the root note (cut, synthesis, no key, weak key, lazy key), the QA check and its fallback to drums,
the CLI flag and `--analysis`, the scratch yielding its bar. They do **not** show that a tease sounds good, that the thresholds hold on real stems (separated
stems bleed, pads have transients, real stabs ring under vocals), or that the key is right. The T11-style run on the private
songs (`djai.lean intros build ... --analysis ...`, report `tease.*`) is the first real measurement and has not been done.

### 14.6 With PR-4's picker and PR-5's scratch

One edit, one ladder (PR-4's `LADDER` x the variants: tease + bass, bass alone, PR-2's intro). The picker's effects run on the sum of drums, bass layer and tease, as before. **Scratch:** it plays over the last bar, so when the picker chose it the tease yields its last-bar hit (`layers["tease"]` has none there; the report's attempt says `tease_yielded_to_scratch`); the earlier tease bars and the bass layer stay. No other effect layer is treated this way: the riser, snare roll, suck-back and vocal echo ride over the tease's last-bar hit unchanged, which is untested for sound and is the next thing to listen to (nobody has).


## 14. Real-song fixes (song 1, 4 Dec; PR #441)

Found by running the builder on a real Arabic-pop song (127.66 BPM, real stems). Starting values [proposal]; the song's own result is the only measurement.

- **Stretch:** a tempo ratio under 1 % is resampled (`stretch.varispeed`), not time-stretched: attacks stay exact, pitch moves under 17 cents; the report's `stretch.engine` names the method and the cents.
- **Loop windows:** judged by `intro_anchor.grid_fit_check` (4 of the window's 5 downbeats need an attack; outliers tolerated) with the anchor's 60 ms attack search; the zero-tolerance rule is gone.
- **Analysis:** `analyze.analyze(given_stems=...)` reuses the stems `intros build` was given; no second separation.
- **Tease:** `redrum_not_built` falls back to the drums intro (reason in `tease.reason`), no longer a refusal.
- **QA `grid`:** judged by `grid_fit_check` on the attack-placed beats (>= 8 with an attack, median/p90 residual, outliers tolerated) instead of "90 % of the beats have an attack", which refused a real song with a kick on 57 % of its beats. It still fails closed with fewer than 8 attacked beats or no kick-band energy (under -50 dBFS RMS in the first 45 s), and on real drift (the beats do not fit one line).
- **QA `grid`, second pass (song 1, entry error 933 ms):** the fit uses the intro's beats only (the song's body after the entry is judged by the plan; its fit is reported as `grid_fit_body_info`, not gated). The entry is judged on its own attack when that is within 60 ms of where it should be, otherwise on the intro's fitted line folded to the nearest whole bar (tolerance 5 ms on the extrapolated line, 2 ms on its own attack); never on another beat's attack.
- **True peak:** the renderer trims the intro by one gain so its true peak is at most max(source true peak, -0.3 dBTP); the QA limit is max(source, -0.3) + 0.1 dB, so a master that is already over -0.3 dBTP as supplied (DJAI-389) is not refused for it. The report records `peak_trim_db` when a trim was applied.

## 15. Re-Drum: the drum loop under the song's own opening riff (owner spec DJAI-390..393; built 4 Dec 2026)

**Status words.** *Implemented*: `intro_tease.redrum_span`, `redrum_build`, `redrum_audio`, with tests; **not yet called by the
render** (the render session owns `intro_render.py`; the exact hook is below), so today a riff song still reports tease
`drums_fallback` / `redrum_not_built`. *Measured on these songs*: **no real recording**. The decision numbers come from the
owner's song 03 fixture (`tests/fixtures/intro_real/intro_real_03.json`, DJAI-407) and the coordinator's measurement (bar 4 at
-18.8 dB against a median of -29.8 dB); the signal path is tested on a synthetic song (`intro_case("house", melody="riff_open")`).
*Listening accepted*: none (DJAI-352).

**What it is.** A song that enters on its own riff has no room for a drum-only intro, and the melody tease would play the very
riff the song then opens with (`redrum_not_built`). Re-Drum keeps what a club edit would skip, the song's own opening (the bars
before the groove enters at `B_groove`), and puts the drum loop under it. The groove then plays as in the source.

| Item | Rule |
|---|---|
| Trigger | `choose_source`: the first groove bar carries the melody (eligible, not a pad, within 6 dB of the median playing bar). Its result now carries `riff_bar`, `riff_db`, `median_db`. `plan_tease` still returns `fallback` / `redrum_not_built`, unchanged |
| Span | `redrum_span(bg, N)`: the last `min(N, bg)` bars of the opening, rounded down to whole 4-bar loops; under 4 bars: `redrum_opening_short`. Song 03's numbers (drums at -39 dB for 8 bars, then -27 dB) give an 8-bar opening |
| Loop | the drum window `pick_loop` chose, copied every 4 bars. **Copy `r` sits on the song's own opening bar `4r`**, not on a clock of its own, so the drums stay on the riff's grid; the opening's downbeats are counted back from the entry attack at the groove's own bar length (fit over the 8 bars after `bg`; the opening has no kick to measure) |
| Entry | the groove's downbeat, as the validator sees it in the mix. The drums leave 7.5 ms before its attack (8 ms equal-gain fade, the rule of every splice here); from the entry the audio is the source, sample for sample (tested) |
| Level | the loop gain is searched in 0.5 dB steps over -30..+9 dB so that the opening plus drums lands 0.5 LU under the body's integrated LUFS (the louder end of the QA band -2.5..+0.5 LU [proposal]), never over the source's sample peak. An opening already over that target by 1 LU refuses `redrum_opening_too_loud`; a song with no song left after the opening, `redrum_song_too_short` |
| Not applied | Transition Energy FX, the last-beat mute, the melody tease, the bass layer: the song's own opening is what plays |

**Tested on the synthetic song:** grid, splice and loudness pass; mud misses by 0.03 dB at the full riff level (the riff is mid-heavy
by design and the mud gate was written for drum intros), passes with the riff 3 dB lower. That is a fixture number, not a
finding about real songs; on real songs the QA failing is the designed fallback (drums-only intro).

**Hook the render needs** (one call site, after `tz = intro_tease.plan_tease(...)` in `render_edit`; `win` is the loop window
after its attack refinement, `grid` and `bg` as already there):

```python
if tease_on and tz.get("reason") == "redrum_not_built":
    rd = intro_tease.redrum_build(mix, drums, rate, window=(win.start_s, win.end_s), grid=grid, bg=bg,
                                  bars=plan["intro"]["bars"], source_peak=float(np.abs(mix).max()))
    if rd["status"] == "ok":
        edit = intro_qa.Edit(rd["audio"], rate, rd["bpm"], rd["beats"], rd["entry_s"], rd["splices_s"],
                             rd["source"][rd["entry"] - rd["pre"]:], None, [], source_lead_s=rd["pre"] / rate)   # the song from the entry (dropout/loudness compare there)
        qa = intro_qa.validate(edit)
        # qa.passed: out.update(status="ok", audio=rd["audio"], edit=edit, qa=qa, level_used="redrum",
        #            tease={"status": "redrum", "mode": "redrum", "gain_db": rd["gain_db"], "bars": rd["bars"],
        #                   "start_s": rd["start_s"], "intro_lufs": rd["intro_lufs"], "body_lufs": rd["body_lufs"]}); return out
        # else fall through to the drums-only variants with reason "redrum_qa_failed: <qa.failed>"
    # rd["status"] == "refused": fall through with reason "redrum_" + rd["reason"] (already prefixed where it starts redrum_)
```

`level_used` is read by `format_build`; give it a value for the Re-Drum edit. The edit is longer than the song by `bars` of
nothing: it is the song itself from `rd["start_s"]`, so the file's length is the source's from that point.

**Limits.** The drum window is copied unstretched; a window whose tempo is more than about 1 % off the song's drifts by up to
20 ms inside a 4-bar copy before the next copy re-anchors it (the render already refuses windows over 1 % off, #444). The
opening's grid is extrapolated back from the groove, so a song whose opening has a different tempo (a rubato intro) puts the
drums off it; nothing here detects that. The loop is the song's own drum stem, so a stem with bleed brings the bleed under the riff.

## 16. Every song gets an intro: the fallback chain (owner rule DJAI-413, built 4 Dec 2026)

> "all songs need to have an intro. thats not optional" (DJAI-413). QA advises; the owner listens to everything (DJAI-411).

Before: the plan refused (`live_drift`, `tempo_change`, `grid`, `no_groove`), no loop window qualified (`no_loop_window`), a step
raised, or QA failed at every level, and `build_song` wrote no edit. Now `intro_render.build_song` calls `intro_fallback.build`
whenever tier 1 cannot build, and `render_edit(..., keep_failed=True)` returns the attempt with the fewest failed checks as
`ok_with_issues` instead of refusing. Code: `src/djai/lean/intro_fallback.py`; the render change is one parameter, the
`keep_failed` tracking and the `build_song` hook.

| tier | name | used when | what it builds |
| --- | --- | --- | --- |
| 1 | `drum_loop` | the normal path builds | PR-2/PR-3 drum loop (untouched) |
| (2) | removed | DJAI-368: the drums + bass and mix-low-band retry is part of tier 1 since #458, not a separate tier; tier numbers 3 and 4 are kept | n/a |
| 3 | `mix_loop` | tier 1 did not build; a steady run of tracker downbeats exists (the plan may have refused) | 4 bars of the **full mix** from the song's groove, looped to 8 bars, `hp_sweep` + `suck_back`, last beat muted, 1 LU under the body |
| 4 | `opening_extend` | no steady run (or no tracker output at all) | the song's own **first 4 bars** from its first audible sample, looped to 8 bars at the tracker's tempo through a low-pass opening 600 Hz -> 16 kHz, `riser` + `hp_sweep`, then the song from its beginning |

Only a silent file (`silent_file`) or one shorter than two bars of its own tempo (`song_too_short`) is refused: there is nothing to
loop.

Starting values ([proposal], nothing measured on real songs): a bar is steady within 3 % of its run's median; a full run is 9
downbeats (entry bar, a window one window later), a short run 5 (the window from the entry); run bar within 15 % of the plan's
bar when the plan has one; the tracker's tempo is the median beat interval folded into 70-180 BPM (`tempo_assumed` at 120 BPM
when there is neither beats nor downbeats; e.g. the tracker raised); intro length 8 bars for tiers 3/4.

Report fields: `tier`, `tier_name`, `tier_reasons` (why each tier above did not build, e.g. `{"tier1": "no_loop_window"}`), and
`qa.tier` in `<song>_qa.json`; `status` is `ok`, `ok_with_issues` (`qa.failed` lists the checks; the WAV is written) or `refused`.
Every tier has a transition effect: tier 1/2 through the picker's ladder (Clean still has the HPF sweep), tier 3 `hp_sweep` +
`suck_back` (a vocal or, when the vocal is silent, the melody), tier 4 the riser, the HPF sweep and the opening filter.

**Limits.** Tiers 3 and 4 are full-mix loops, so the vocal and the melody are inside them; nothing picks a vocal-free window.
Tier 3's seam is the tracker's downbeat refined to the nearest kick-band attack, not a verified beat; tier 4 assumes the song
starts on its own beat grid at the tracker's tempo. QA (grid, splice, loudness, mud) was written for drum intros and fails these
edits more often (`ok_with_issues`), by design. Implemented; tested on synthetic stems placed on the owner songs' real beats and
downbeats (09, 20, 51 for tier 3; 51 for tier 4); listening accepted: none.

## 17. The review picture (DJAI-411/419-422; built 4 Dec 2026)

`intro_review.render_review_png(edit_audio, rate, report, out_path, source=, vocal=, drums=, analysis=)` writes one PNG per
edit for the owner's review by picture (`<stem>_review.png`; `_build` calls it after the QA picture and records
`review_png`; a failure is a warning, never a refusal). It extends `waveform.render_png` (new optional `overlay`, `lanes`,
`bottom_panels`, `scale`, `after_layout`) and returns every number it drew, plus the pixel box of each waveform panel.

Panels: full preview; zoom of the last 8 bars of the intro + 4 bars after the switch; spectrogram of the last 2 bars
(+1 beat). Lanes: 3-band waveform with the switch and loop joins (`seams_s`); the effect overlay (4th colour, magenta)
and name strip from `fx_timeline` (nothing is drawn when the report has none); beat grid, kick attacks, a `bar.beat`
counter up to the switch (switch = bar N+1) and kicks more than 20 ms off their line in red; loudness (K-weighted, 400 ms
windows); vocal lane (the edit's vocal layer if given, else a 300-3400 Hz proxy, said on the picture); phrase marks after
the switch (analysis record bars, else the edit's tempo), first vocal, first chorus; clipping ticks (true peak > -0.3 dBTP);
low-band (< 150 Hz) L/R correlation against 0.85; digital silence of 150 ms or more; the original song's waveform aligned
at the switch.

Starting values, not measured on real songs: kick tolerance 20 ms, kick search +-60 ms, silence -80 dBFS for 150 ms,
vocal gap merge 0.25 s. Limits: the kick is a signal-level attack of the 20-150 Hz energy; a kick over 60 ms off its line is
missing, not flagged; the vocal proxy lights up for snares and pads; true peak is a 4x estimate on loud blocks. It helps a
listener look; it is not a verdict. Tests: `tests/test_lean_intro_review.py` (synthetic songs, each lane against its data).

### 17.1 The review page (PR B)

`intro_review_page.write_review_page(data, png, audio, out_html)` writes `<stem>_review.html` (+ `<stem>_review.json`) next to the
edit; `write_index(folder)` writes `index.html` (song, status, tier, link; refused songs first). `_build` writes the page after the
picture, linking the edit's WAV. The page holds the audio and the picture by relative path, a playhead on each panel that follows
playback (the site player's `clock.js` latency compensation, inlined from that file), click-to-seek on the picture, and a note box:
each note is stamped with the playing time and the `bar.beat` there, kept in the browser, downloaded as `<stem>_notes.json`
(owner notes go to the coordinator, then become QA rules). No server, no CDN, no network call, no tracking (tested: no `http(s)://`,
`fetch`, beacon). Limits: a click maps by the figure's pixel box (about 5 ms a pixel on the zoom, 10-20 ms on the full preview);
a browser that cannot decode the file shows picture and notes without sound. Tests: `tests/test_lean_intro_review_page.py`
(includes a Chromium click, seek, playhead and download check, skipped where Playwright is absent).

## 18. Hand-over checks from the owner's listen of song 1 (PR follow-up to #441)

The owner heard "a sudden drop at 14 s" on song 1. Measured: (1) 400 ms of exact zeros before the entry, which is the **specified last-beat mute** (DJAI-380, one beat = 0.470 s at 127.66 BPM), not a hole; whether the owner wants the mute kept, shortened or softened is his decision; (2) the loop's sub was about 10-15 dB over the song's at the entry (a 150 s section's loop under a lighter section's entry).

- **No bare mute:** superseded by DJAI-408's `intro_fx.last_bar_transition` (the last beat is muted and always filled by a swell/riser layer). The conditional mute of this PR (`last_beat_fill_db`, `FILL_MIN_DBFS`) is dropped; `dropout` below is the gate that proves no bare beat is left.
- **QA `dropout`:** no silence (50 ms windows under -60 dBFS) longer than the loop's own longest gap + 50 ms, a bare muted beat included (no exemption); none in the song part that the source does not have at the same place. The loop's own gap is measured by the render (`Edit.loop_gap_s`): a separated drum stem can hold beat-long silences, so a fixed 50 ms limit would refuse real drum loops. [proposal]
- **`dropout` and `no_gap` (DJAI-408) together:** `no_gap` measures the rendered intro against its own steady gaps (limit 2x the steady longest run + 50 ms, so a sweep over a gated drum stem is tolerated); `dropout` measures against `Edit.loop_gap_s`, the longest silent run of the loop bed before the sweep and the mute, + 50 ms. Both must pass: the swell that `last_bar_transition` puts into the muted beat is what keeps the last beat under both limits. Measured by the intro tests only (synthetic songs); no real recording yet.
- **QA `handover`:** sub (30-100 Hz), low (100-400 Hz) and mid (400 Hz-4 kHz) RMS of the loop bed (before the mute and the FX, which change the last bars on purpose) against the song's first two bars: at most 4 dB over and at most 12 dB under [proposal; one-sided, because a drums-only bed under a song that brings its bass and voice in is natural, while a bed heavier than the song is the song-1 drop].
- **Render:** `intro_loop.match_entry_bands` trims the bed's sub/low/mid toward the song's levels over its first two bars (negative gains only, to 3 dB over the song's level, at most 15 dB), scaled back until the intro stays no lower than 2.3 LU under the body (the loudness check's floor is 2.5). The report records `handover_trim`.
- **Not done:** loop windows are not yet scored on how well their bands match the entry, nor preferred near the entry; on song 1 the trim may not reach 4 dB without breaking the loudness floor, and then the check refuses the edit, which is what it is for.

**Songs 05-07 (4 Dec):**
- **Entry tolerance** 5 ms for both the entry's own attack and the fitted line [proposal]: attack detection on real audio jitters a few ms.
- **Level:** when the peak cap holds the intro under its LUFS target, a 5 ms look-ahead limiter may take up to 2 dB of gain reduction to reach it (`limiter_gr_db`); beyond that the report says `level_short_db`. The true-peak trim after it is unchanged.
- **Varispeed** up to 3 % (about 51 cents) when the intro has no melodic layer; in tease mode a 1-3 % difference turns the tease off for that edit (`tease_off`), since a resample moves a melody's pitch audibly. Under 1 % varispeed for every intro; above 3 % the time-stretcher.
- **Splice at the entry:** the QA is given 20 ms of the source before the song's first sample (`source_lead_s`); a splice window in which the output is the source itself (the crossfade ended 7.5 ms before it) is not judged against the loop's last bar, because a hotter song attack than the loop's is the song, not a click we made (song 06: R 1.51, HF +5 dB). A window that differs from the source is still judged as before. Not verified on song 06 itself.

## 19. Kick placement and the review numbers (DJAI-428..432, 4 Dec 2026)

**Finding (song 38 "Dangerous", measured).** Kicks sat 24-28 ms early on the beat lines (1 of 32 within 20 ms), a constant offset (drift -0.2 ms/s). Cause: `intro_loop.attack_near` timed attacks with the attack module's default envelope smoothing (tau 1 ms); in the 20-150 Hz band that leaves a ripple whose last threshold crossing is up to about 25 ms after the real onset (the same loop-window edge reads 74.5657 s at tau 1 ms and 74.5412 s at 2-5 ms; broadband onset in the stem is 30 ms earlier). The loop edge, and with it the beat lines `_edit_beats` derives from it, sat on the late reading; the review picture (tau 3 ms) saw the truth. Beat This itself is not offset in a constant way on this song (median -12 ms, std 18 ms against stem attacks, no drift: slope -0.006 ms/s), so the grid was not the cause. Fix: `intro_loop.ATTACK_TAU_MS = 3.0` for `attack_near`, and `intro_qa.refine_beats` uses the same 3 ms (`KICK_TAU_MS`), so placement, QA and review measure one attack.

**Kick count.** `kick_marks` no longer counts a hit whose 20-150 Hz peak is under 60 % of the median hit's (beat 3 of a kick-snare-bass bar has no kick to put on the line); the number skipped is reported (`kicks.weak_skipped`).

**New numbers in `<stem>_review.json`, and the title lines of the picture** (all measured on the output, heuristics, none a verdict; limits in each function's docstring in `intro_review.py`): `intro` (beats, bars, whole 8/16 bars, dead air, low band per bar, `bass_block`), `kick_drift` (ms/s), `seam` (sample-jump clicks at joins and the switch, DC per channel, noise floor between kicks, mono-vs-stereo low-band loss, first-kick rise and lead-in, double downbeat), `mix` (low L/R level and correlation, energy under 30 Hz and rolling hills, intro vs main loudness and false drop, attack density, last 2 bars vs bar 1), `last_bar` (per-beat kicks and high-band level, riser / drum drop / flat, beat-4 peak, tail at the line, bass under the vocal pickup, first transient of the song against the line). Dropped on the owner's word (DJAI-431: "we do mp3"): the fake-WAV / high-frequency ceiling measure. Not drawn as markers on the waveform (numbers and title only).

**Effects lane.** `intro_render.fx_timeline(edit)` builds the lane's data from `Edit.effects`, the switch and the bar length (APPROXIMATE: `last_bar_transition` returns no per-effect times; sweeps the last 2 bars, other effects the last bar, plus the muted last beat); `_write_review` passes it.
