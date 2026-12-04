# Analysis timing (BUILD-LIST package A, items 1-8)

Status: **implemented, unit-tested on synthetic signals. Not measured on our songs. Not listening-accepted**
(acceptance is automated only, DJAI-352). Every number below is a heuristic with a stated method; none is a probability.

| # | Item | Where | Reads | Writes (optional record field) |
|---|------|-------|-------|--------------------------------|
| 1 | Attack-rise placement (10 % rise, within +-15 ms, kept only if no worse) | `analysis/attack.py` | audio, beats | `beat_grid.timing` |
| 2 | Encoder-delay / playback-lead contract | `analysis/timeline.py` | `ffprobe` of the delivered file | top-level `timeline` |
| 3 | Hot-start padding (50 ms) around the beat tracker | `analysis/timeline.py` (`estimate_beats_hot_start`) | audio | `beat_grid.hot_start` |
| 4 | Half-beat check with kick, clap and hat terms | `analysis/beat_grid.py` (`half_beat_check`, `kick_phase_offset`) | audio, beats | `beat_grid.half_beat` |
| 5 | Grid audit | `analysis/gridaudit.py` (`audit`) | audio, beats | `beat_grid.grid_qa` |
| 6 | Click-track render | `analysis/gridclick.py` | beats | none (a WAV on request) |
| 7 | Downbeat evidence from section novelty | `analysis/downbeat_evidence.py` (`novelty_*`) | audio, beats | `beat_grid.downbeat_evidence` |
| 8 | Start-of-music prior | `analysis/downbeat_evidence.py` (`start_of_music_prior`) | audio, beats | `beat_grid.start_prior` |
| + | Onset agreement (flux, complex-domain, HFC; analysers study SA-1/2/3) | `analysis/onset_odf.py`, in `grid_qa.onset_agreement` | audio, beats | `beat_grid.grid_qa.onset_agreement` |
| + | Upload silence audit (-70 dBFS RMS, lead/tail/gaps/valid flags; bpm-detectors C4) | `analysis/audit.py` | audio | none yet (not wired into the record) |
| + | Beat-support coverage and longest unsupported run (virtualdj study F16) | `analysis/onset_odf.py` (`beat_support`), in `grid_qa.beat_support`; `beat_grid.with_beat_support` adds it to `stability` | audio, beats | `beat_grid.grid_qa.beat_support`, `beat_grid.stability.beat_support` |

`beat_grid.block_from_record` passes the optional blocks through from `grid_v2` when a stage wrote them. The schema
(`analysis_record/1`) lists them as optional properties; `docs/analysis/analysis-record.schema.json` is regenerated.

## Not done here (needs another owner's file)

* `grid.estimate_beats` is not rewired: the wrapper `timeline.estimate_beats_hot_start(path, estimate)` is ready to be
  called from `upgrade.upgrade_analysis` (not in this package's files).
* `downbeat.decide_phase` does not use items 7 and 8 yet. Both return evidence in the `{"P","u","k","bars","best"}`
  shape `downbeat.combine` takes (`novelty_profile`, `start_of_music_prior()["profile"]`); the weights are for PR-11.
* The half-beat check reports a suspicion and never moves the grid.
* Item 6's site-v3 WebAudio scheduling is out of scope; `gridclick.click_positions` gives the sample-exact schedule.
* Nothing was run on real audio. The thresholds are the published constants or stated here, not tuned.

## Limits worth knowing

* Attack placement: smoothing makes the 10 % crossing a little early (<= 1.3 ms on the synthetic kicks tested).
  A hit more than 15 ms from the beat is refused, not chased.
* Playback lead: it follows the container header. Which browsers trim the MP3 delay is not measured.
* Grid audit: a half-time groove (kick on 1 and 3 only) can read `double_tempo`; `best_shift_ms` carries a fixed
  bias of about -18 ms from the STFT frame.
* Onset agreement and beat support read the full mix, not the drum stem, and use fixed thresholds. A grid at double
  tempo scores high on `support` (every onset is covered) and 0.5 on `beats_supported_share`; coverage is reported
  next to the stability numbers and is not yet part of the static/dynamic gate.
* Novelty / start prior: a stationary track gives no evidence; a pad intro with a late kick cancels the prior.
