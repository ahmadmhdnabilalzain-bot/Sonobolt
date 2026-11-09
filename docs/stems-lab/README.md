# Stem lab: text and numbers from the local stem-separation experiments

This folder is a copy of the text-and-number part of the owner PC's `stemlab/` folder (`C:\Users\Opera\Projects\DJAI-lean\stemlab`), kept in Git so the experiments and their results survive a lost disk. It is a record, not product code. The product code is `src/djai/lean/stems_local.py` (merged in PR #198); its cleanup functions and pinned weight URLs came out of this work.

Nothing here was listened to by the owner. The scores below come from the project's `stemcheck` judge (`djai.lean.ears.stemcheck`), which is a heuristic measurement, not a measure of musical quality. Several runs also use MVSEP stems as a scoring reference only; MVSEP stems are not cleared for customer use (see the ledger entries below).

## How this relates to the stem decisions

The owner's instructions on stems changed several times. They are recorded in `docs/USER-REQUIREMENTS-LEDGER.md` (entries DJAI-107, 110, 112, 126, 177, 178, 182, 185). In the ledger revision where DJAI-177 to 185 are recorded (a branch pending at the time of writing, not yet on `main`), they read in short:

- DJAI-177: build the separator from scratch; he had believed this was done.
- DJAI-178: no third party for stems, study first, never trial and error, first run must score at least 8.
- DJAI-182: no paid training without a guaranteed result; find existing trained models and GitHub code and build on them. This supersedes the no-third-party part of 177 and 178 for launch.
- DJAI-185: use the numbers of existing trained models and build on top of them. This settled stems: local pretrained stems on `main` (#198) with the project's own combining and cleanup.

Read the ledger itself for the exact wording and status; this README only points at it. `docs/ENGINE-PLAN.md` lists stems only as one input to song understanding (section 1) and does not describe this lab. `docs/TRANSITION-STUDY.md` (line about acapella over instrumental) says local stems are not clean yet and cites the lab report. `docs/GPU-TEST.md` has the later GPU timing of the same models.

## Files

| Path | What it is |
|---|---|
| `BUILD-REPORT.md` | The lab's own report: verdict ("Not clean" for drums at the time), the chosen pipeline (BS-Roformer 4-stem drums head, Mega53 vocal and bass heads, melody = mix minus drums minus vocals), licence notes and weight checksums, the known-drums test, judge scores, CPU speed. It describes the first round (it states that no repository changes were made), so its verdict predates the `s9` cleanup stage and the 8-genre table. |
| `scripts/` | The first round of experiment scripts, one docstring each: Mega53 head assembly and subtraction (`assemble.py`, `drumlab*.py`, `greedy_sets.py`, `blend.py`), the known-drums test (`chimera.py`, `chimera_score.py`), the direct bleed test (`intro_ear.py`), CPU-friendly inference (`mega_sep.py`, `sep_bsr.py`, `spl_sep.py`, `ht.py`), scoring (`metrics*.py`, `score.py`, `clean3.py`, `tri_judge.py`), a checkpoint pickle scan (`pickle_scan.py`) and the shell runners (`run_*.sh`). |
| `s9/` | Second round: post-processing lab and final test. `lab.py` runs cleanup recipes over cached model outputs and scores them; `lab.jsonl`, `lf.jsonl`, `casc.jsonl`, `tta.jsonl`, `vc.jsonl` are its result rows (judge score, leak levels in dB, findings with weights). `infer.py` runs BS-Roformer with test-time augmentation. `pick_windows.py` chose the 60 s test windows before any separation was looked at. `final_eval.py` is the 8-genre final test using `stems_local`'s own cleanup. `patch1.py` to `patch6.py` are one-off edits made to a work tree while building the module (kept as history). `q*.sh`, `g*.sh`, `*.log` are the runners and their logs. |
| `s9/final/table.json` | Result of that final test: one entry per song window (8 genres), with the local score and verdict, the unprocessed ("raw") score, the MVSEP score where one existed, level and alignment numbers and findings. Values stored: local 7.0, 9.4, 9.4, 9.6, 6.1, 6.1, 9.3, 6.7 (mean 7.95, lowest 6.1), verdicts pass on four and revise on four. |
| `s9/final/windows.json` | Which 60 s window of which song, genre, number of sung seconds and level for each test song. The `asr` field is a path on the PC, not the text. |
| `s9/final/*/timing.json`, `s9/bench/*/timing.json`, `s9/casc/*/*/timing.json`, `s9/tta/*/timing.json` | Per-run timing and settings, a few hundred bytes each. |
| `s10/` | Third round: candidate-model comparison and no-training baselines. `evalw.py` scores recipes from cached outputs with the unchanged judge; `infer2.py` runs a candidate checkpoint through `stems_local`'s overlap-add; `export_huge.py` and `scan.py` handle checkpoint safety; `notrain.py` holds HPSS and REPET-SIM baselines written from the papers; `randw.py` runs the same BS-Roformer class with random weights as a control. `q1.log` shows that the first `q1.sh` run failed (missing module and missing config file errors); the `kj` runs in `out/kj/*/timing.json` are the ones that completed. |
| `s11/` | Fourth round, 8 November 2026 (DJAI-195): every downloadable model on an RTX A5000 against MUSDB18-HQ truth, by `tools/stemlab/`. `results.json` is the pod's card: per model and clip SDR and SI-SDR, every judge row (score, leaks, findings, product SDR), timings and settings; `tables.md` is `tools/stemlab/analyze.py` on it; `clips.json` names the MUSDB test tracks, genres and windows; `balance.json` the RunPod balance before and after. Numbers only: no audio or words. |

The scripts hard-code `C:/Users/Opera/Projects/DJAI-lean/...` and expect the PC's `work/`, `stemlab/weights/` and sibling work trees (`stemsl`, `stemcheck`). They will not run elsewhere without editing the paths, and most need audio or weights that are not in Git.

## What was not copied, and why

| Skipped | Why |
|---|---|
| `stemlab/weights/` (about 3.9 GB: `bsr4`, `mega53`, `scnetxl`, `hugescnet`, `kj_melband`, `bsconformer`) | Model weights never go into Git. The two used by the product are fetched and SHA-256-checked by `python -m djai.lean.stems_local --fetch`; the checksums are in `BUILD-REPORT.md` and in `stems_local.py`. |
| All `.wav`, `.mp3`, `.npy`, `.npz`, `.ckpt`, `.dat` files under `s9/` and `s10/` | Audio and model arrays; hard rule. |
| `s9/render/` (116 files: render test with copies of per-song analysis) | Contains per-song analysis files including lyric and ASR text (`lyrics_ref.json`, `asr_mvsep.json`) and 300 to 400 KB waveform files. |
| `s10/bench/*/asr.json` | Speech-recognition output, that is lyric text. |
| `s9/lic/`, `s10/tp/`, `stemlab/code/`, `stemlab/research/` | Third-party code, licence files and research notes copied from upstream projects. Upstream notices for what the product uses are kept in `third_party/`. |
| `s9/mv_local`, `s9/stage`, `s9/vm`, `s9/wdir`, `s9/full` | Audio or checkpoints only. |
| `stemlab/scripts/__pycache__`, empty logs (`s9/q2.log`, `q3.log`, `q4.log`, `s10/q2.log`, `q3.log`) | Not useful. |

Everything copied was scanned for credential-like strings (the only hits are the placeholder key names `MVSEP_API_KEY` and a dummy test value in patch scripts and logs) and for audio extensions; the largest file is under 100 KB.
