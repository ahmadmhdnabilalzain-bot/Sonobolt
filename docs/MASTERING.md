# Mastering of Mix output

Owner decision, 3 Dec 2026. Replaces DJAI-068's −3 dBTP ceiling. Code: `src/djai/lean/mastering.py`.
Stems output is not mastered. Intro edits are not remastered either (INTROS-V2: true peak no higher than the source + 0.1 dB and never above −0.3 dBTP, LUFS within ±1.0 LU); the −6 dBTP ceiling applies to Mix output only.

## The rule, in priority order

1. **Ceiling (hard):** true peak never over **−6 dBTP** (4× oversampled, BS.1770). Checked on the master buffer, on the
   WAV, and on the decoded MP3 (`encode_within_ceiling` rides down any encoder overshoot).
2. **Dynamic range (target):** here "DR" means **PLR = true peak − integrated LUFS**. It is *not* the TT DR meter.
   * EDM (`house techno edm trance dnb dubstep trap hip_hop amapiano afrobeats`): PLR **6–8 dB**, aim 7.5.
   * Live/organic (`rock metal jazz soul rnb acoustic folk classical country ballad`): PLR **8–12 dB**, aim 11.
   * Pop, latin, reggaeton, arabic and unknown: aim 8 dB (the shared edge), met anywhere in 6–12.
   One table, `mastering.FAMILY_GROUP` (coordinator ruling 3 Dec 2026).
   The family comes from the engine's genre result (`genre.detect_track`, rhythm and tempo only, majority over the
   decks). Which families count as EDM is the author's judgement, not the owner's list.
3. **Loudness is the result.** −6 dBTP with PLR 6–8 gives about −14 to −12 LUFS integrated and about −10 LUFS
   short-term (3 s) in the loudest parts. The owner's earlier −8…−10 LUFS integrated / −6…−7 LUFS short-term cannot be
   met under −6 dBTP (it needs PLR 2–4); he was told and chose the quieter master.

## More hard rules (coordinator relay, 3 Dec 2026)

No clipping (no sample at or over full scale at any stage, `clip_count` must be 0), clean kick and snare transients,
no overly aggressive limiting. So the limiter is only a safety catch; gain and a gentle compressor come first, and
**the transients win over the PLR target**: if the band cannot be reached inside the caps the PLR stays higher and the
report says `plr_met: false` with "target not met", never a pass.

## Chain

The mix is still built under the −3 dBTP working ceiling (song peak matching, the gain ride; unchanged). Then
`mastering.master_buffer` runs on the finished buffer, in place, in chunks:

* BS.1770 K-weighted energy per 100 ms once; integrated (−70 LUFS and −10 LU gates) and max short-term from it. Drum-hit
  attack crest measured on 1 ms peak bins before processing.
* PLR already at or under the aim: one uniform gain puts the true peak at the ceiling, nothing else. A mix already
  below the band is not expanded; the report says `plr_met: false` with the reason.
* Otherwise: pre-gain as high as a **3 dB limiter cap** allows, then a **gentle compressor** (2:1, attack 25 ms so kick
  and snare attacks pass, release 250 ms, at most 6 dB reduction), its depth found by bisection (≤ 6 passes) until the
  PLR is at the aim. A mix already denser than the aim at the cap gets less pre-gain instead.
* **Limiter (safety catch):** look-ahead 5 ms, the gain ramps down over that look-ahead before the peak (no step), release
  150 ms exponential, **never more than 3 dB of reduction at the peak**. A last per-sample clamp and a true-peak re-measure
  with trim guarantee the ceiling; both are reported (`frames_clamped`).

## Report (`mix_report.json` → `master.limiter.mastering`)

target (group, family, band, aim); input and output true peak, integrated, max short-term, PLR; `ceiling_met`, `plr_met`,
`clip_count`; `limiter` (cap, max and mean gain reduction, fraction of time active); `compressor` (ratio, times, depth,
max and mean reduction); `transients` (attack-to-body change over the same drum hits before and after: median and 10th
percentile, thresholds −1.0 / −2.5 dB, `ok`; **a heuristic**, the thresholds are the author's judgement, not validated by
listening); `reasons`; method and limits.

## Critic (`ears/loudness.py`)

"Mix too quiet" now means more than 13 LU under the report's ceiling (below −19 LUFS at −6 dBTP, the quietest correct
master being PLR 12). "Squashed" means PLR < 6 dB.

**Delivery gates vs targets:** `gates_passed` = clip count 0, ceiling, transients. `targets_met` = the rest (PLR band, limiter cap, spectral, A/B). "Target not met" is a reported result, not a delivery hold.

## Automated acceptance (nothing depends on a person listening)

Every render's `mastering` row carries `checks`, `failed_checks` and `automated_checks_passed` (pass or fail):

| check | rule |
|---|---|
| `clip_count_zero` | no sample at or over full scale (|x| ≥ 0.9999) |
| `true_peak_under_ceiling` | true peak ≤ −6 dBTP (4× oversampled), also checked on the decoded MP3 by the render |
| `plr_in_band` | PLR inside the family's band; if the band cannot be reached inside the caps this **fails** and `reasons` says "target not met" |
| `limiter_within_cap` | limiter reduction at the peak ≤ 3 dB; maximum and mean reported |
| `transients_preserved` | attack-to-body crest of drum hits, median ≥ −1.0 dB and 10th percentile ≥ −2.5 dB (heuristic) |
| `spectral_balance_kept` | octave-band balance (9 bands, 20 Hz–16 kHz), overall level change removed, moves ≤ 1.5 dB (heuristic) |
| `matched_loudness_ab_ok` | loudest 20 s: original scaled to the mastered loudness vs mastered; net peak reduction ≤ 6 dB (heuristic). The row shows the processing change, not the level change |

Thresholds marked heuristic are the author's, chosen to be strict enough to catch a flattened or dulled master; they are
not measurements of what listeners accept. Ideas from the repo study not taken: gain/compression set from the loudest 20 s
(the target is the whole-track integrated PLR, so the whole track drives it) and nearest-match presets (two bands from
the owner's spec; a lookup table adds nothing yet).

## Status

* Implemented, with unit tests on synthetic signals.
* Measured on these songs: no licence-safe audio is in this workspace; numbers on synthetic pseudo-tracks are in the PR
  (`tools/qa/measure_mastering.py` takes real files).
* Acceptance is the automated checks above.
