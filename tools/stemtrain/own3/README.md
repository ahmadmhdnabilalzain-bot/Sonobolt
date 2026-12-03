# own3: training the Sonobolt 3-stem student (rhythm, vocals, melody)

Implements stages F1, F2 and D1 of `docs/stems/OWN-3STEM-MODEL.md` (design branch `claude/own3stem-design-20261203`).
Model = the Sonobolt splitter from `djai.lean.stems_sonobolt` (session T1a): Mega53 trunk + 3 heads (drums, bass, vocals);
melody = `mix - drums - bass - vocals`. **Nothing here has been run on a GPU; no paid run has been made.** The tests use a tiny
random model on CPU and only prove the plumbing.

## Entry point

```
python -m tools.stemtrain.own3.train --stage F1|F2|D1 --init <ckpt> --data <dir> --out <dir> \
       --max-usd <n> --max-steps <n> --seed <n> [--usd-per-hour 0.27] [--max-seconds S] [--base <ckpt>] \
       [--config YAML] [--batch N] [--chunk-s S] [--workers N] [--val tune-holdout|none]
```

- `--init`: a `sonobolt-splitter-1` checkpoint: T1a's `surgery()` output (F1) or the previous stage's `best.pt`/`last.pt` (F2, D1).
  The model is built from the checkpoint's own `meta` (`model` kwargs, `heads` = drums, bass, vocals), so `--base` is **not needed** (optional:
  build from another checkpoint's meta and load `--init`'s weights into it). `tiny` / `tiny:SEED` builds the CPU test model.
- `--max-usd` is checked every step against `elapsed x --usd-per-hour` (default 0.27, RTX A5000), summed across resumes;
  `--max-seconds`, `--max-steps` (steps in this run) and the stop rule also end the run. On any stop it writes `best.pt` (highest validation rhythm SDR; equal to `last.pt` when no validation ran) and `last.pt`
  (EMA weights as a `sonobolt-splitter-1` checkpoint, `meta.stage` = F1/F2/D1, read by `stems_sonobolt.read_meta`/`load_splitter`; saved with `stems_sonobolt.save_checkpoint` when it exists, else the same format written here), `resume-state.pt`, `resume-adam.pt`, `summary.json` (`stopped` says why).
- **Resume**: run the same command again with the same `--out`; it continues from `resume-state.pt` (model, EMA, optimiser,
  step, spend). Data order continues too: item i is a function of `(seed, i)`. A run that has spent its budget stops at once.
- `metrics.jsonl`: one row per 10 steps (`loss`, `wave`, `stft`, `sum`, `usd`, `t`) and per validation (`val`: SDR dB of rhythm, vocals, melody).

## Data paths expected on a pod (`--data DIR`)

| Path | Content | Used by |
|---|---|---|
| `DIR/licence-safe/` | the licence-safe set at the paths in `tools/qa/stembench/licence_safe_index.json` (`licence_safe_fetch.py fetch`); else `$DJAI_LICENCE_SAFE` | real stems (tune half) and validation clips (tune hold-out) |
| `DIR/drums/**/*.wav\|flac` | StemGMD / E-GMD drum clips, 44.1 kHz (CC BY 4.0), resampled once beforehand | rhythm side of remixes |
| `DIR/teacher/<id>/{mix,rhythm,vocals}.wav` | teacher-labelled mixes from the current cascade, 44.1 kHz stereo; melody = mix - rhythm - vocals | D1 (required), optional elsewhere |

**Held-out never trains.** A track trains only if `tools/qa/stems_split.py` puts it in `tune` *and* the index's own `split`
is not `test` (the stricter union; at least 15 tracks excluded). `data.Tracks` refuses a held-out entry by id, `Own3Data`
re-checks every id, and a teacher/drums folder with a held-out id in an entry name, or a MUSDB/MoisesDB-style path, is
refused (`test_own3.py`). **Validation (`--val`):** default `tune-holdout`: 3 tune tracks, fixed by a hash of the id (`data.val_split`), are never
trained on and pick `best.pt` and drive the stop rule; their ids are in `summary.json` (`val_set`). `--val none` skips it.
`--val held-out` (the G1/G2 test tracks) is refused unless `--i-know-this-biases-g2` is given, because selecting on them biases G2.
Real-data training therefore uses 12 tracks (about 0.7 h).

Targets (design amended 3 Dec, owner-approved: bass separate): **drums** (kick, snare, hats, percussion), **bass** (bass guitar, 808), **vocals**, and **melody = mix - drums - bass - vocals** (residual, no head). Model output: 3 heads (drums, bass, vocals). StemGMD/E-GMD clips are drums-only: their bass target is silence (still supervised). Teacher items with only `rhythm.wav` supervise rhythm, vocals and melody (drums/bass masked); `drums.wav` + `bass.wav` beside them (later D1 labels) supervise all four. Augmentation (pitch-free):
cross-song remix (rhythm X, vocals Y, melody Z), StemGMD/E-GMD drums as the rhythm of a remix, per-stem gain -6..+6 dB,
channel swap, polarity flip, limiter on the sum (stems scaled together so they still add up). Not implemented: pitch shift,
same-type mixup, sidechain ducking, synth.py 808 renders (the design lists them; pitch-free was the brief), bar alignment.

## Losses (`losses.py`)

Per item: mean over the labelled stems of [L1 waveform + multi-resolution STFT L1 (4096/2048/1024/512/256, hop 147)] on
drums, bass, vocals and melody (the melody loss is on the residual), **plus 1.0 x** the same loss on drums+bass against the true
rhythm sum (`rhythm_weight`, keeps the 3-stem customer view good), **plus 0.1 x** sum-consistency L1 (`sum_weight`; zero by
construction with 3 heads). Every stem weighs 1. Items weigh 1 (real) or `teacher_weight` (1.0). Weights are in `configs/*.yaml`.

**Validation and stop rule:** on the 3 tune hold-out tracks, `metrics.jsonl` gets `sdr_drums`, `sdr_bass`, `sdr_vocals`,
`sdr_melody`, `sdr_rhythm` (drums+bass sum) and `sdr_score` = mean(rhythm, melody). `best.pt` and the stop rule follow
`sdr_score` (stop after 2 validations without a rise, or vocals down > 0.2 dB); bass SDR is logged only. A stem silent in a clip is skipped.

## Stages (configs in `configs/`, batch and LR from the design; GPU hours are the design's estimates, not measurements)

| Stage | Trainable | Batch x chunk | LR | Steps | GPU h (A5000) | US$ at 0.27/h |
|---|---|---|---|---|---|---|
| F1 | all 3 heads only (trunk frozen: no trunk activations stored) | 4 x 10 s | 1e-5 | 6,000 | 2.2 | 1-2 |
| F2 | heads + last 4 trunk layers + final norm, gradient checkpointing | 4 x 8 s | 2e-5 heads / 5e-6 trunk | 10,000 | 7.4 | 2-4 |
| D1 | as F2, mostly teacher mixes | 4 x 8 s | as F2 | 30,000 | 22 | 6-9 |

Adam, EMA 0.999, grad clip 1.0, bf16 autocast on CUDA. If F2 runs out of memory: `--batch 2 --chunk-s 3` (ep_17's measured
setting, 18.3 GB). Memory (F1 6-8 GB, F2 14-18 GB) is an estimate; the first step on the pod measures it.

```
D=/workspace/data; M=/workspace/weights/sonobolt-init.ckpt        # T1a's checkpoint
python -m tools.stemtrain.own3.train --stage F1 --init $M --data $D --out /workspace/f1 --max-usd 3 --seed 0
python -m tools.stemtrain.own3.train --stage F2 --init /workspace/f1/best.pt --data $D --out /workspace/f2 --max-usd 5 --seed 0
python -m tools.stemtrain.own3.train --stage D1 --init /workspace/f2/best.pt --data $D --out /workspace/d1 --max-usd 10 --seed 0
```

## Tests (CPU, tiny model, synthetic stems; no network)

`python -m pytest tools/stemtrain/own3/test_own3.py -q` -- loss falls over steps, held-out ids never reach a batch or the
`Tracks` set, restricted paths refused, targets sum to the mix, F1 freezes the trunk and F2 unfreezes the last layers,
resume reproduces a straight run's weights, US$ and wall-clock stops (fake clock, also across a resume), the stop rule,
the CLI F1 -> F2 chain, D1 refuses a missing teacher set.

## Open points

- Built against T1a's `stems_sonobolt.py` (PR #329): `build(meta["model"], len(meta["heads"]))` + strict load, because `load_splitter` returns an inference closure, not the torch module. Freezing: heads = every `mask_estimators.<i>` (drums, bass, vocals), trunk layers = names starting `layers.N.` of the last N, plus `final_norm`; `test_real_splitter_module_…` checks this on the real class and is skipped while the module is absent (27 tests pass with it).
- Real-data amount is the limit (design section 6): 15 tune tracks, about 0.9 h.
