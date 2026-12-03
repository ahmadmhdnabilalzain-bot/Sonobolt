# DAW core (`djai.lean.daw`)

Started 4 November 2026 under DJAI-063: an offline, DAW-class back end (no UI)
so song rebuilds (DJ edits, DJAI-069), transitions, fills and later genre
remixes are all *arrangements*: clips on a tempo map, automation, devices,
a mixer and one deterministic renderer. Standalone: `mix.py`/`djedit.py` do
not use it yet (see "Adopting it").

## Layout

| Module | What it holds |
| --- | --- |
| `timeline.py` | `TempoMap` (beat times; `constant`, `from_bar_bpms`, `from_bars`, `from_grid(analysis["grid"])`), `Position(bar, beat, tick)` 0-based, 960 ticks/beat; position ↔ seconds ↔ frames, `frame = round(s * rate)` |
| `clips.py` | Sources (`ArraySource` for ndarray/memmap incl. int16, `WavSource` seek-reads files, `LazySource` materialises warped audio on first play and is released after); `Fade` (frames or beats; linear, equal_power, scurve, exp); `AudioClip` (source offset/length, gain, fades, `from_bars` copy-or-warp via `stretch.warp`, `varispeed`); `SampleClip` (one-shots, `from_library(sounds.SoundLibrary)`, `anchor="end"` = last sample right before the event) |
| `automation.py` | `Lane` breakpoints `(time, value, curve)`, curves linear / exp / scurve / hold, Position or frame times, jumps; dB lanes with `KILL_DB = -96` = silence |
| `devices.py` | `Gain`, `Pan`, `DJEQ3` (150 Hz / 2.5 kHz isolator with kill; linear-phase FIR by default, `phase="minimum"` LR8/LR4), `Filter` (RBJ lp/hp/bp/notch/bell/shelves, 12/24 dB, smoothed automatable cutoff, Q, gain, wet), `TempoDelay` (tempo-synced feedback echo, HP/LP in the loop), `Reverb` (Freeverb), `Compressor` (soft-knee bus comp), `MasterLimiter` (= `levels.master_limit`, −3 dBTP working ceiling; delivered masters are −6 dBTP, `docs/MASTERING.md`) |
| `mixer.py` | `Track` (clips → inserts → fader → pan → output, sends), `Bus`, `Master`, `Arrangement`; routing validation, bus ordering, plugin delay compensation |
| `render.py` | `render(arr, chunk=2**18, limit=True, envelopes=True, scratch=None)` → `RenderResult` (float32 audio or memmap, per-channel envelopes, limiter report, wall time) |
| `engineer.py` | The DJ's rules as functions returning lanes/clips/devices (below) |

```python
from djai.lean.daw import *
from djai.lean.daw import engineer as eng
tm = TempoMap.constant(124, 64)
arr = Arrangement(tm, length=Position(16))
swap = eng.bass_swap(tm, overlap_start_bar=8)          # DJAI-055 curve
arr.bus("A", inserts=[DJEQ3(low=swap.outgoing_low)], fader=swap.outgoing_fader)
arr.bus("B", inserts=[DJEQ3(low=swap.incoming_low)])
arr.track("A.drums", output="A").add(AudioClip(WavSource(path), Position(0), src_start=s0, length=n))
arr.bus("echo", inserts=eng.echo_bus_devices())
res = render(arr)            # master limited to -3 dBTP; res.envelopes["A"]["low_db"] for QA
```

## Guarantees and how they are met

* **Sample-accurate placement**: timeline frame `t0 + k` plays source frame
  `src_start + k`; positions resolve through one rounding rule.
* **Chunk independence**: every device keeps its state between calls and
  updates block-rate parameters on an *absolute* frame grid (filter
  coefficients every 64 frames, delay time every 256, compressor gain every
  64), never on chunk boundaries. Feedback delay lines (echo, reverb combs and
  allpasses) run in sub-blocks no longer than their delay, so they need no
  per-sample Python loop. One chunk vs 4096- or 1000-frame chunks agree to
  < 1e-5 (tested; measured ~1e-8). Same input → bit-identical output.
* **PDC**: devices declare `latency`. Each route into a bus is delayed to the
  bus's latest input, automation is evaluated at timeline time, and the
  renderer drops the master latency. Only the linear-phase `DJEQ3` has latency
  (1023 frames).
* **Memory**: O(chunk) per channel plus the output (`scratch=` writes it to an
  `np.memmap`); `WavSource` reads only what plays; warped clips exist only
  while they play. Silent tracks/buses with silent tails are skipped.

## Engineer rules (`engineer.py`)

| Rule | Function | Source |
| --- | --- | --- |
| R1 song peak −3 dBTP, master brickwall −3 dBTP (working levels; delivered Mix/Intros are mastered to −6 dBTP, `docs/MASTERING.md`) | `song_trim_db`, `Master.limiter` | DJAI-068 |
| R2 bass swap: incoming low −12 dB bars 1–4, knobs cross bars 5–6, incoming only bar 7, outgoing fades in bar 8 | `bass_swap`; QA `two_bass_seconds` | DJAI-055/068 |
| R3 effects occupy the last ½–1 bar and end on the downbeat | `fx_window`, `echo_out`, `filter_sweep` | DJAI-058/059 |
| R4 echo-out: ½-beat echo, HP 250 Hz, send −6 dB, repeats silent at the cue | `echo_out`, `echo_bus_devices` | DJAI-057/058 |
| R5 fills −12 dB (sweeps −15 dB) re music RMS, ≤ 0.5 × music peak, HP, end before the one | `fill_clip`, `fill_level_db` | DJAI-069 |
| R6 two full mixes overlapping: 300 Hz bell −4 dB on the outgoing | `lowmid_cut`, `lowmid_filter` | engineering practice |
| R7 no low end into returns (delay HP 250, reverb HP 200) | `echo_bus_devices`, `reverb_bus_devices` | engineering practice |
| R8 sweeps 12 dB/oct, no resonance; QA: no bar above the song peak before limiting | `filter_sweep`, `bars_over` | measured below |

## Measurements (4 November 2026, shared 2-CPU machine)

Demo `work/scripts/daw_demo.py`: 16 bars of tracks/16 (Say It Right, 116.98
BPM) rebuilt from MVSEP stems — 4-bar instrumental intro (chorus
instrumentals) with an HP sweep into the chorus, clap roll in the last half
beat, crash on the one, 8-bar chorus, 4 bars of verse 1, echo-out over the last
bar. Output `work/out/daw_demo/demo.mp3`.

* Song trim −4.21 dB; pre-limiter true peak −2.27 dBTP (only bar 3, the
  sweep, is over the song peak); limiter max 0.83 dB on 4.7 % of 32-frame
  blocks; WAV and MP3 −3.1 dBTP. Echo return −68 dB after the last downbeat.
* Rejected settings, measured: IIR (LR8/LR4) isolator at 0 dB raised the
  stems' true peak from +1.2 to +5.0 dBFS (phase rotation), hence the
  linear-phase default; resonant 24 dB sweep (Q 1.1) and a 0 dB echo send each
  put a bar 3.7–3.8 dB over the song peak.
* Speed: mixing graph of 2 decks × 4 stems + 2 deck buses (FIR DJEQ3) + echo +
  reverb + master compressor: 10–18× real time (machine load varies); QA
  envelopes cost ~20 %; `levels.master_limit` alone runs ~10× real time and
  dominates a full render (~3.6–4× real time end to end). Per device on 10 s
  stereo: DJEQ3 FIR ~590× flat, ~90–120× cutting (IIR mode ~180×), static filter ~300×, sweeping filter ~27×, delay
  ~230×, reverb ~40×, compressor ~260×.

## Adopting it (mix.py / djedit.py)

1. Build decks as buses (`DJEQ3` insert, fader lane) with one track per stem;
   place song sections with `AudioClip.from_bars(WavSource(stem), bar_frames,
   b0, b1, at, tempo)` (copies when tempos match, warps per bar otherwise).
   The output tempo map is `TempoMap.from_bar_bpms(plan["tempo"])`.
2. Replace the hand-written bass ramps, fades, `echo_out`, riser and fill
   mixing in `mix.render` / `djedit.render_edit` with `engineer.bass_swap`,
   `echo_out`, `filter_sweep`, `fill_clip`, and `SampleClip`s from `fx.py`
   renders; joins become 8 ms equal-power `Fade`s ending on the downbeat.
3. Keep `levels.song_peak_trims` → set as clip `gain_db`; the master uses
   `MasterLimiter` (same `levels.master_limit`), so the MP3 re-encode check in
   `mix.render` stays.
4. Reports read `RenderResult.envelopes` (per-deck `low_db` for
   `two_bass_seconds`) instead of the ad-hoc `deck_envelopes.npz` arrays.
5. Speed up `levels.master_limit` (it computes the 4× true peak twice) before
   using the core for hour-long sets.

## Not established

Listening acceptance of the demo; long (≥ 1 h) renders through `scratch`;
behaviour with Rubber Band warps (> 2 % tempo change) inside clips; reverb and
compressor settings are generic presets, not tuned by ear.

## Tests

`tests/test_lean_daw.py`: tempo map maths, sample-accurate placement and
end-anchored one-shots, fade values, copy-or-warp clips, automation curves,
DJEQ3 kill ≥ 30 dB at 60 Hz and flat/transparent at 0 dB (both phase modes),
filter and bell response, delay tempo sync (120/100 BPM), compressor, limiter
ceiling, PDC alignment of latent/direct paths and automation, one-chunk vs
many-chunk equality (< 1e-5) and determinism, DJAI-055/058 rule lanes.
