# From-scratch splitter: first paid run (plan, 28 December 2026). Nothing is spent until the owner says yes

## How to pick this up again (parked 28 December 2026; no paid run approved for training)

1. Code is ready and tested on CPU: `tools/stemtrain/scratch/` (parked at 1d5f86b). Never run on a graphics card.
2. Data: [OWN-SCRATCH-DATA.md](OWN-SCRATCH-DATA.md). The run plan below predates the owner's rules (no E-GMD without his yes, no programmed loops).
3. First build what is missing: fetchers for FMA/Jamendo instrumentals (licence per track, voice check) and the second-list sets; a delete step that keeps the manifest; the pod job in `tools/runpod/jobs.json`.
4. Smallest proof, at most US$2: vocals against music only, singers kept apart between tuning and test; write the pass mark first.
5. Expected on today's data (a helper's judgement, not measured): vocals 4-6, drums 4-6, bass 2-5, melody 2-4 dB. Real songs under real singing may raise vocals; untested.
6. What would change the picture: **separate tracks of whole songs from Arabic singers and producers, with written permission that names model training.**
7. How much (estimate from the public benchmark, about 100 songs): at least 100 songs, about 6-7 hours, with drums and hand percussion, bass, vocals and the rest each on its own track.
8. Better: 300-500 songs, about 20-35 hours, from many singers, plus 20 hours of clean Arabic singing alone. No figure promises equality with Aiode or MVSEP.
9. Until then the product uses the ready model on our own server (`src/djai/lean/splitter_service/`).

Code: `tools/stemtrain/scratch/`. Data: [OWN-SCRATCH-DATA.md](OWN-SCRATCH-DATA.md). Random start, no pretrained weights,
no teacher, nothing from Aiode or MVSEP.

**Said plainly: run 1 will not beat Aiode, MVSEP or Mega53.** It finds out how far clean data gets. My expectation is
clearly below the current stack (judgement, not a measurement).

## Model

Compact band-split RoFormer (arXiv 2309.02612), 6.9 M weights, heads drums, bass, vocals; melody = mix minus the three.
Code: the MIT copy already in `src/djai/lean/bs_roformer/`. The paper's small model is 72 M per stem.

## The run

| Item | Value |
|---|---|
| Card | RTX 4090 24 GB, RunPod Community, at least 8 CPU cores |
| Price | US$0.34/h Community, US$0.89/h Secure. **From third-party listings** (e.g. computeprices.com/providers/runpod/gpus/rtx4090); runpod.io was blocked from this session. Read the price in the RunPod console before starting. Fallback: RTX A5000, US$0.27/h as charged to us on 16 November |
| Disk | 400 GB (all sources are about 225 GB of downloads plus unpacking, estimate). Price not read; allow US$3. Leaving E-GMD out (`--only`) needs much less |
| Phase 0 | 2 h: fetch data, 20-minute speed and memory test (also the first test of mixed precision on a GPU) |
| Phase 1 | 8 h training, then the gate below |
| Phase 2 | 16 h more, only if the gate passes |
| Hard stop | `--max-usd` and `--max-seconds` in the trainer, **and** the pod's own auto-terminate. Ceiling US$12 in all; above the balance on file (US$11.94 on 16 November) needs a top-up |
| Expected cost | about US$3.50 of card time to the gate, about US$9 for all 26 h at US$0.34/h, plus disk |

Speed assumed (not measured): 40-80 seconds of audio per second, so 24 h is roughly 1,000-1,900 hours of mixes. The
mixer does about 46 audio-s/s per CPU core here, so 8 cores should not hold the card back. If phase 0 measures under
20 audio-s/s, stop and re-plan.

Phase 0 data: `python -m tools.stemtrain.scratch.fetch fetch DATA` then `... fetch manifest DATA` (needs `pyarrow` and
`git`). Really downloaded and read so far: vocadito, Kurdish, EMVD, VCSL. The other sources are wired from their archive
layouts but never fully fetched, so phase 0 may need fixes. archive.org was unreachable, so the licence-safe part of the
fetch is untested.

Command (phase 1; phase 2 repeats it with the same `--out` and it resumes):

    python -m tools.stemtrain.scratch.train --manifest DATA/manifest.jsonl --out RUN --usd-per-hour 0.34 \
        --max-usd 2.8 --max-seconds 28800 --workers 8

CC BY needs the attribution list: the trainer writes `ATTRIBUTION.md` next to the checkpoint.

Not yet done before a run can start: the pod job in `tools/runpod/jobs.json` (or a manual pod), and copying the
checkpoint to the private release. No audio or weights go to Git.

## What we measure and when we stop

Validation during training: the 3 licence-safe training-half tracks set aside, as real aligned songs.

- **Gate at 8 h (about US$3.50):** mean SDR of drums, bass, vocals and melody on those songs at least **+4 dB**, and
  higher than at 6 h. Otherwise stop.
- **Stop rule:** no rise for 10 validations (20,000 steps), or vocals down 3 dB from the first.
- **Final, once:** `tools/stemlab/own3_eval.py run --system RUN/best.pt` on the **15 held-out tracks**, paired against R0
  (today's cascade) on the same tracks, 95% interval. The held-out tracks are not looked at before this.

**SCOREBOARD.md holds no model score**, so R0 has to be measured first (free on CPU, several CPU hours; the
coordinator's job, as is any Aiode or MVSEP comparison). The only numbers now are from 3 clips
(HELDOUT-LICENCE-SAFE.md): drums 6.83, vocals 9.47, melody 11.55, bass 11.85 dB. They are not the 15 tracks and not a pass mark.

| Result on the 15 held-out tracks | Meaning |
|---|---|
| any stem more than R0's, 95% interval above 0 | that stem passes (the existing naming rule). Not expected |
| drums at least 6 dB and vocals at least 5 dB | worth a second, larger run |
| mean of the four below 4 dB | stop: more card time on this data is not worth buying |

## What equalling those scores would take

**Method:** scale from the one published run of this architecture, then note what it does not cover. It is an
order-of-magnitude estimate.

- The paper's small model (L=6) reports 9.80 dB average (vocals 10.66, bass 11.31, drums 9.49, other 7.73; median SDR
  on MUSDB18-HQ, **other clips than ours**), using about 100 real songs, 72 M weights per stem, 16 V100 cards for about
  a week per model.
- Four stems: about 4 x 16 x 168 = 10,800 V100-hours. If one 4090 does the work of 2-3 V100 (my assumption), that is
  3,600-5,400 card-hours, **about US$1,200-1,800 at US$0.34/h**. One shared model may cut it several times; not measured.
- **Money alone will not do it.** That result rests on real multitrack songs. We may train on 15 (12 plus 3 for
  validation). To get near the commercial services, which train on far larger undisclosed collections, we would need
  hundreds of real multitracks with training rights and tens of hours of consented singing, Arabic included (we have 0).
  Buying or commissioning those is the real cost, and I have no price for it.

## Proof on CPU that it learns (28 December 2026)

`overfit.py`: the 6.9 M model, random start, 4 fixed 1.5 s mixes made from one CC BY song (AlbumDB "Karma", training
half), no effects. Mean SDR on **those same clips** (memorising, not quality on unheard music):

| Step | drums | bass | vocals | melody |
|---|---|---|---|---|
| mix given as every stem | -1.8 | -5.7 | -2.9 | -5.0 |
| 100 | 6.6 | 9.2 | 7.6 | 9.4 |
| 250 | 15.2 | 19.1 | 17.1 | 19.3 |
| 300 (23.6 min) | 16.8 | 20.9 | 18.1 | 20.9 |
