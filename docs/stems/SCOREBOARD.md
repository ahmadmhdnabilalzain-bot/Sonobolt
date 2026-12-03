# Stems scoreboard (DJAI-241, DJAI-297): where it stands on 16 November 2026

Sonobolt (code name DJAI). This page will hold the final table: every public model and our own rows, by stem and
genre, measured by us on our own clips. **On 16 November the table has no numbers yet.** Both paid
`eval-scoreboard` runs of the day stopped before any model ran: the first on a Zenodo 403, the second on a missing
folder. Both are fixed (PR #298, PR #306). A third dispatch could not start: the GitHub runner could not resolve
RunPod's REST host. Nothing below is a model score, and nothing here carries the Sonobolt name.

## In plain words, for the owner

- **Measured so far.** Two things:
  - Gate 0 of the drums fine-tune (17 licence-safe windows, run 43863204064).
  - The 3-song baseline listening set (run 43898781090; private release `djai-private-stems-listen-baseline-20261116`,
    12 FLAC, not yet judged by the listener or by you).
- **Not measured yet.**
  - The scoreboard: every public model and our cascade on the 20 MUSDB18-HQ test clips and the 30 licence-safe windows.
  - The tuning (our configuration chosen on one half, reported on the other).
  - The competitors' run.
  - The drums fine-tune pilot.
- **What we can claim today.** No "Sonobolt Vocals / Drums / Bass / Melody" yet. The name needs a measured, held-out
  win over the best public model with a 95 % interval above zero, and no such measurement exists yet.
- **Ours.** The tools are ours:
  - the harness and the clips;
  - the split and its rule (`docs/stems/TUNING.md`, fixed before any number);
  - the tuning search and the fine-tune code.
- **Not ours.** The pretrained public models remain their authors' work. They are named as bases, and their licences
  are in `third_party/` and `tools/stemlab/models.json`.

## What exists (measured by us)

| What | Run | Numbers | Limits |
|---|---|---|---|
| Gate 0, ep_17 in the product cascade, licence-safe windows (FINETUNE-RUN.md) | 43863204064 (16 Nov, RTX PRO 4000 Blackwell, US$0.46) | 17 of 17 windows scored. 13 EDM windows: median judge score **5.9**, 11 below 7.5, 10 with the target leak (melody or vocals in the drums at -28 dB or more). Metal (3) and world/funk (1) scored as guardrails | Judge score: 0 to 10, a heuristic, not a probability. 13 windows from five producers. As registered, a void anchor still means `train: false`; the DJAI-268 pilot replaces that rule |
| Listening set, baseline cascade (DJAI-275) | 43898781090 (16 Nov, A40, US$0.12) | Songs 6, 7 and 30 x vocals, drums, bass, melody (24-bit FLAC). The four stems sum back to the mix at -123.6 / -128.9 / -127.0 dB. Song 30's four stems are lowered together by 3.45 dB so none clips | Not judged yet. The listener (`src/djai/lean/hear`) judges first, then the owner's ear (DJAI-307) |

## How the table will be made (fixed before any number)

- **Clips.**
  - The 20 MUSDB18-HQ test windows: research use, evaluation only, deleted on the pod (DJAI-240).
  - One 30 s window of each of the 30 licence-safe tracks (CC0 / CC BY).
  - Each clip's track belongs to the tune half or the held-out half (`tools/qa/stems_split.py`; the lists are in
    `docs/stems/TUNING.md`).
- **Rows.**
  - Every public model of `tools/stemlab/pod.py`:
    - `eval-scoreboard` runs those whose weights' licence allows a product (MIT or Apache);
    - `eval-competitors` runs the rest, for the comparison only;
    - models with a non-commercial licence are not run.
  - The product cascade: SYH vocals, ep_17 drums on the mix minus those vocals, Mega53 bass.
  - The tuned configuration (`tools/stemtrain/tune.py`). Its choices are made on the tune half and its numbers are
    reported on the held-out half only.
  - The fine-tuned heads (`eval-parts`).
- **Cells.**
  - Mean SDR in dB (MDX global SDR) per stem (vocals, drums, bass, melody) and per genre.
  - A 95 % bootstrap interval over tracks, with n.
  - The main table uses the held-out half only, so every row is compared on clips no choice saw.
- **Naming.** A row of ours is called Sonobolt <stem> only if its paired SDR difference to the best public row on the
  same clips has a 95 % interval above zero. Otherwise it keeps its working name, marked "not named".
- **Nothing copied.** No published score is used anywhere; every number comes from our runs.

## Cost so far (RunPod, estimates; details in `docs/stems/RUNS.md`)

| Day | Spent | Balance after |
|---|---|---|
| 10 Nov | US$0.57 (smoke, not clean) | about 13.03 |
| 16 Nov | US$1.14: smoke 0.46, listen 0.13 + 0.12, scoreboard attempts 0.07 + 0.37, plus a few cents of billing lag | 11.94 (runner reading, may lag) |

Total since 10 Nov: about **US$1.66** of the owner's US$24 cap. Each job's `max_usd` cap is unchanged; the card price
limit is US$0.80/h since DJAI-308.

## Next steps (for the local session; jobs from `main`, order of docs/stems/LAUNCH-ORDER.md)

1. Run `eval-scoreboard`; no run of it is in flight. The last dispatch of this session (16 Nov, 17:55-18:10 UTC)
   could not start: the GitHub runner failed DNS for RunPod's REST host `rest.runpod.io` three times (RUNS.md).
   First `-f job=eval-scoreboard -f mode=read-only`; if it lists pods, run `mode=paid max_usd=3.50
   baseline=<balance>`. #298 (MUSDB retries) and #306 (licence-safe root) are on main. The run writes
   `scoreboard.md/json` (all clips), `scoreboard_heldout.md/json` (held-out), `tune.md/json` and `tune_rows.jsonl`.
   Read them from the private release `djai-private-runpod-out` (asset `runpod-eval-scoreboard-<run id>.zip`) or
   from the run's artifact. Expect about 4-5 h, about US$1.5 on an RTX A5000.
2. `eval-competitors` (max US$2.50): every other public model on the same clips.
3. `train-drums` (max US$3.40): the pilot. Then `eval-parts` (max US$1.00), which also prints `pilot_summary.json`.
   Drums go on only if the median melody-in-drums leak drops 3 dB or more on both readings.
4. The final table, off the pod, from the mirrored zips:
   `python tools/qa/stems_scoreboard.py <A>/stemlab_results.json <B>/stemlab_results.json <A>/parts_cascade.jsonl
   <A>/tune_rows.jsonl <C>/parts.jsonl --split held-out --out scoreboard_final`. Copy its table and verdicts into this
   page with run ids, dates and costs.
5. If Zenodo refuses the pods again (HTTP 403 for MUSDB18-HQ), there are two routes:
   - (b) Cut the 20 MUSDB clips on the PC with `tools/stemlab/clips_remote.py` (range reads, about 300 MB), then
     upload them as `musdb-eval-clips.tar` to a private draft release `djai-private-musdb-eval-<date>`. The cutter
     and the code that reads the tar as a job input are on branch `claude/stems-musdb-inputs-20261116` (pushed, not
     merged; its jobs.json names `djai-private-musdb-eval-20261116`, so change the date). The cloud session may not
     create releases. Record the release in `docs/stems/RUNS.md` (research use under DJAI-240, never product audio,
     never Git) and delete it after the final scoreboard.
   - (a) As a last resort, run the scoreboard on the licence-safe windows only and say here that the MUSDB rows are
     missing.

## Sonobolt stem model (drums, bass, vocals, melody): where its rows will go (3 Dec 2026, nothing measured yet)

Design: `docs/stems/OWN-3STEM-MODEL.md` (branch `claude/own3stem-design-20261203`). The owner's stems (3 Dec 2026, and the same
day: "if you think its better to separate the 808 or bass guitar into a separate stem then do it"): **drums** and **bass**,
whose sum is **rhythm**, **vocals**, and **melody** = mix - drums - bass - vocals. The tool `tools/stemlab/own3_eval.py`
scores any such system on the **15 held-out licence-safe tracks** (the held-out half of `tools/qa/stems_split.py`, one 30 s
window each; truth from the index roles, rhythm = drums + bass) and writes per-stem SDR per track, the `ears.stemcheck` judge
where it runs, the melody-in-rhythm leak, the difference to R0 per stem with a 95 % track-bootstrap interval, and the
readings of the gates. No row exists yet: `own3-baseline` has not run, so **R0 and R0c are both unmeasured**. Each cell is
filled from `own3_<system>.json` of a named run, with the run id and the date.

| System | Rhythm SDR | Drums SDR | Bass SDR | Vocals SDR | Melody SDR | Judge (0-10) | n tracks | Run |
|---|---|---|---|---|---|---|---|---|
| R0: cascade (SYH vocals, ep_17 drums on mix minus vocals, Mega53 bass head) | not measured | not measured | not measured | not measured | not measured | not measured | | `own3-baseline` |
| R0c: Mega53 alone, one pass (drums head, bass head, vocal head; percussion head left out, see below) | not measured | not measured | not measured | not measured | not measured | not measured | | `own3-baseline` |
| Sonobolt F1 / F2 / D1 | not trained | | | | | | | `own3-train`, `own3-eval` |

Reading rules, fixed now: a stem of ours is "better than R0" only when its paired mean difference has a 95 % interval above
zero (15 tracks give a wide interval; a mean gain with an interval that includes zero is "not resolved"). **G1** (after F1):
melody and vocals within -0.2 dB of R0, rhythm (drums + bass) and bass within -0.5 dB; drums alone is reported, not gated. **G2** (after F2) passes only when all four hold: (1) the **paired mean of (rhythm, melody) per-stem SDR gains** over R0
is >= +0.5 dB, (2) its 95 % track-bootstrap lower bound is > 0, and (3) the melody-in-rhythm leak is not worse than R0's by more than
2 dB, and (4) the bass stem's paired mean SDR is not more than 0.5 dB below R0's (R0's bass is the cascade's Mega53 bass head; a bass that
could not be scored fails the guard). The leak is `ears.stemcheck_full.check_full` on the 3-stem layout with rhythm passed as "drums", pair `melody_in_drums`,
read on both its tonal-safe (`re_stem_db`, the scored one) and loop-safe (`loop_safe_db`) readings; levels are dB below the
destination stem, so a higher number is more leak and "worse" means candidate minus R0 > +2. Both readings must hold, overall
and for EDM and indie/folk separately. A leak that could not be measured fails G2 (it is not skipped). "Mean of the two" is the
coordinator's reading of the design's "(rhythm + melody) gain" (one constant, `G2_COMBINE`).
**R0c and the percussion head.** Mega53's config (v1.0.21, sha256 7e198062..., read 3 Dec 2026) has 53 heads including `drums`
(index 15), `percussion` (32), `bass` (4) and `vocal` (49), plus kick, snare, hh, toms, congas, tambourine, timpani and
triangle. The config cannot say whether `drums` already contains the percussion hits, and two independently masked heads can claim
the same energy, so R0c's drums are **its drums head alone**; `r0c-perc` (percussion added) can be measured against it. The first step
of `own3-baseline` (read-only too) runs `own3_eval.py heads`, which prints these indices and stops if a name is missing.
**Limits:** a track without a vocals stem has no vocals SDR (left out of that stem's paired differences); the held-out half has
five AlbumDB tracks of one album and one Freesound pair, so it is not a genre-balanced test; SDR and the judge are not
listening (G3 is the owner's ears).
