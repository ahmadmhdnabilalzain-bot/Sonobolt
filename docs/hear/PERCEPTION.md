# Perception: learned ears and our taste model (DJAI-305, DJAI-307, DJAI-309)

The owner asked for "an agent listening to the files as if I am listening, not just by code". `hear` already measured
(`docs/hear/README.md`). This layer adds what learned models hear, a model of his taste fitted on his verdicts, a stems
view, and the plan for the next layer: an audio-language model that answers in words.

Status words: **implemented** (code and synthetic tests), **measured on these files** (run on real audio, numbers
below), **listening accepted** (nothing here). Every score is a heuristic. None is a probability.

**The labelling rule (DJAI-309, 16 Nov).** Nothing we rendered is good. Bridges v1 and v2, scratch demos v1 to v7 and
the composer demos are all below average next to the references he shared: a DJ Blakey mix (transitions) and a
Mr Viktor freestyle (scratching). His playlist songs are real, finished music, not transitions. So the taste model
answers "how far is this from the reference level", not "would he accept it".

## What it does

| Function | Module | Output |
|---|---|---|
| `perceive(audio)` | `hear/perceive.py` | Per 10 s window: Audiobox Aesthetics (production quality PQ, complexity PC, enjoyment CE, usefulness CU, 1 to 10), 18 Cnn14 AudioSet scores fixed before fitting (Music, Noise, Scratching, Distortion, Sine wave, ...) plus a vocals family score, and the `hear` measurements of that window. Overall: axis means and the worst window; where the sound kind changes most (Cnn14 cosine of neighbouring windows). |
| `taste.judge(audio, joins=[...])` | `hear/taste.py` | **Window view:** a taste index 0 to 1 (logistic score, heuristic), a verdict in words, the three features that pushed it most, the worst window. **Join view** (per join time): the distance from the reference DJ's own joins, a verdict, reasons, and a description of what happens across the join (below). |
| `stems.judge_stems(mix, stems, truth=None)` | `hear/stems.py` | Per stem (vocals, drums, bass, melody): verdict in words, scores, reasons, worst seconds (see "Stems view"). |

Verdict words: "below the reference level (sounds like our earlier renders): do not send it to him", "between our
renders and the references: needs his ear", "close to the reference level by this model (his ear still decides)".

**Join description, for comparing with the references.** Each judged join carries `description.profile` (one row per
window: the side before, each window of the join region, the side after; loudness, low-end share, spectral centre,
Audiobox PQ, Cnn14 Scratching, vocals and Music scores) and `description.what_happens` (sentences: loudness dip or
hold, the low end before/in/after, whether and where a scratch sound is heard, the vocal score across the join, the
learned quality across it). The same fields come out for our joins and for the reference DJ's, so the next job
(studying the references for technique: what happens, where, how) can compare like with like. Example, bridge v2
pair 1 (measured, 35 s on CPU): "loudness holds across the join; low end -3 dB share before, -6 to -3 dB in the
join, -2 dB after; no clear scratch sound; vocals score 0.42 before, 0.01 at the lowest in the join, 0.24 after;
learned production quality 8.1 before, 8.0 lowest in the join, 8.4 after".

### Use

```sh
python -m djai.lean.hear perceive SONG.mp3 [--windows 6 | --hop 5]
python -m djai.lean.hear judge MIX.mp3 --join 95.2 --join 180.4 [--text]
python -m djai.lean.hear stems MIX.wav --stem vocals=v.wav --stem drums=d.wav --stem bass=b.wav --stem melody=m.wav \
       [--truth vocals=tv.wav ...]
```

`hear.api.handle("perceive" | "judge" | "stems", params)` is the same for the planned HTTP route (`judge` takes
`joins`: seconds, or `{"t", "region", "a_ctx", "b_ctx"}`; `stems` takes `stems` and optional `truth` maps). File names
stay hidden unless `names` is set. Without the weights every learned field is `unavailable` and named; `judge` then
uses its measurement-only variant and says so.

## Models and licences (read 16 Nov 2026 from `huggingface.co/api/models/<id>` and the files themselves)

| Model | Licence | Size | Used for | Where |
|---|---|---|---|---|
| Audiobox Aesthetics, card `facebook/audiobox-aesthetics` | CC-BY-4.0 (card `license: cc-by-4.0`; README "majority CC-BY 4.0, WavLM parts MIT"; package METADATA "Attribution 4.0 International") | 415 MB `model.safetensors` (safe format; the pickle `checkpoint.pt` not used) | the four axes | `/home/user/models/audiobox-aesthetics` (`DJAI_AUDIOBOX_DIR`), `manifest.json` with SHA-256 of `model.safetensors` (a5a3c241...), `config.json`, `README.md`; code `audiobox_aesthetics==0.0.4` installed `--no-deps` with `huggingface_hub==0.30.2`, `safetensors`, `tqdm` in `/home/user/models/pylib` (`DJAI_EARS_PYLIB`) |
| PANNs Cnn14 (Zenodo 3987831) | CC-BY-4.0 (Zenodo record licence, checked again today) | 327 MB | embedding and AudioSet scores | `/home/user/models/panns-cnn14` (`DJAI_PANNS_DIR`), existing manifest |
| Considered, not adopted: `mispeech/dasheng-base` | card says apache-2.0, but the same checkpoints on Zenodo (record 11511780, the URLs its pip package downloads) say **GPL-3.0-or-later** | 342 MB | (a general audio encoder; MiDashengLM's encoder family) | licence conflict: not downloaded |
| Not needed: `MIT/ast-finetuned-audioset-10-10-0.4593` | bsd-3-clause | 346 MB | same 527 classes as Cnn14 | |
| Rejected earlier: MERT, MuQ, SongEval (non-commercial); CLAP checkpoints (training audio unreleased, pickles; `docs/research/earshot-LESSONS.md`) | | | | |

Attribution for the app's notices: "Audiobox Aesthetics, Meta (CC-BY-4.0)"; "PANNs, Kong et al. (CC-BY-4.0)". Both
weights stay outside Git (DJAI-037); their addresses belong in `docs/SETUP.md` (left to the coordinator). The
download needed one more allowed host, `us.aws.cdn.hf.co`, which Hugging Face now redirects weight files to; it was
added to this environment's network list on 16 Nov. Speed on this CPU (4 threads): Audiobox about 2 s per 10 s
window, Cnn14 under 1 s; `perceive` on a 4 minute song 12 s; `judge` on a 64 s clip with one join 35 s.

## The labelled set (research data on this machine; never committed, never sent anywhere)

| Category | Files | Groups | Label (DJAI-309) |
|---|---|---|---|
| His playlist songs | 30 | 30 | reference (real music) |
| Reference DJs: DJ Blakey mix (312 s, 16 joins), Mr Viktor freestyle (146 s) | 2 | 2 | reference |
| Bridge v1 (3) and v2 (2) | 5 | 2 (by song pair) | below reference |
| Scratch v1 and v2 on synthetic songs | 58 | 18 (by technique) | below reference |
| Scratch v3 to v7 on his songs (incl. level ladders and sweeps) | 51 | 2 (by song pair) | below reference |
| Composer demos | 7 | 7 | below reference |
| Layers heard as aids (scratch alone, bridge beat alone) | 11 | | not used in fitting; scored |

413 labelled windows of 10 s (songs: 6 per song inside its middle 80 %; references: every 10 s; demos: the join
region, every 5 s); 72 labelled joins (16 reference, 56 ours). The manifest builder and feature cache are in the
session scratchpad, not in Git; `python -m djai.lean.hear.tastefit extract|fit` reruns everything from a manifest.

Few labels, one listener: the groups matter more than the windows. Splits are leave-one-group-out, where a group is a
song, a reference, or every render made from the same two songs (so near-identical level variants never sit on both
sides). A stricter split holds out every render made from his songs together with those four songs at once.

## Results: would it have caught what he rejected? (held out, measured on these files)

Window view, shipped "learned" variant (Audiobox + Cnn14 + measurements, 27 features, L2 logistic). Index >= 0.65 is
"below reference", <= 0.35 "close to reference". Each file is scored by a model that never saw its group.

| Category | Files | Flagged below reference | Passed as reference level | Median index |
|---|---|---|---|---|
| His playlist songs | 30 | 0 | 30 | 0.06 |
| DJ Blakey mix | 1 | 0 | 1 | 0.13 |
| Mr Viktor freestyle | 1 | 0 | 0 (unsure, 0.53) | 0.53 |
| Scratch v1, v2 (synthetic songs) | 58 | 58 | 0 | 0.96 |
| Composer demos | 7 | 6 | 0 | 0.85 |
| Scratch v4 | 22 | 18 | 3 | 0.89 |
| Scratch v5 | 13 | 13 | 0 | 0.86 |
| Scratch v6 | 6 | 1 | 0 | 0.60 |
| Scratch v7 ("what is this trash") | 6 | 3 | 0 | 0.73 |
| Scratch v3 (never sent) | 4 | 0 | 3 | 0.31 |
| Bridge v1 | 3 | 3 | 0 | 0.75 |
| **Bridge v2 ("horrible")** | 2 | **0** | **2** | **0.23** |

AUC (renders against reference material): files 0.995, windows 0.96; strict split 1.00 on files, but there the
scratch flags fall to v4 17/22, v5 12/13, v6 1/6, **v7 0/6**, and bridge v2 still passes (0.17, 0.11). The
measurement-only variant flags more scratch renders (strict: v3-v7 48/51, v7 6/6) but passes only 22/30 songs and
leaves both references "unsure".

Join view, shipped "learned" variant (11 join features; distance from the 16 Blakey joins, each scored without
itself; thresholds at their 50th and 90th percentiles, 0.34 and 0.74):

| Joins | n | Flagged | Passed | Median distance |
|---|---|---|---|---|
| DJ Blakey (reference, held out one at a time) | 16 | 2 | 8 | 0.39 |
| Bridge v1 | 3 | 3 | 0 | 1.98 |
| Bridge v2 | 2 | 2 | 0 | 1.09 |
| Scratch v3-v7 | 51 | **0** | 35 | 0.28 |

**Plainly:**

1. **Bridge v2 would not have been caught as the worse bridge.** The window view passes both v2 bridges as close to
   the reference level and flags all three v1 files; the join view flags all five bridges as far from the reference
   joins (correct under DJAI-309) but ranks v2 (1.06, 1.09) nearer the references than v1 (1.95 to 2.08). v2 fixed
   exactly what these models hear (the loudness hole, empty bands: "loudness holds across the join"). What he heard
   in v2 was musical: the chorus line repeated on the tempo ride and keys and pitch moving as the tempo rose. Nothing
   here measures key or pitch drift across a tempo ride, or a sung line looping. Audiobox rated v2 production
   quality 8.0 to 8.4 across the join.
2. **The scratch renders are flagged as windows, not as joins.** Most v4 and v5 windows read below reference, but v6
   and v7 (the last two, the "trash" one included) are caught in only 1 of 6 and 3 of 6 files, and 0 of 6 for v7 in
   the strict split. The join view flags none of the 51 scratch joins: a 1-2 s scratch over two real songs leaves the
   join's 10 s windows close to the songs on either side.
3. **Real music passes.** All 30 songs and the Blakey mix pass; Viktor's freestyle is "unsure" (0.53): a solo scratch
   routine partly reads like our scratch renders, so the model has partly learned "scratch sound over a beat" rather
   than "bad scratching".
4. **What it mostly learned is "finished record versus our render".** The strongest coefficients: Audiobox
   complexity (references more complex, -0.66), crest factor (renders more dynamic, +0.63), Audiobox usefulness
   (+0.59), the vocals score (references sing more, -0.59), "Electronic music" (+0.49). Audiobox production quality
   is slightly higher on our renders than on the references (+0.27): the learned "quality" axis does not favour the
   references. A first fit was dominated by bandwidth (a lossy encoder's low-pass), so bandwidth, the 12-20 kHz band
   and absolute loudness are left out: they track the file, not the music.

**What is missing,** in order of likely value: (a) labels on transitions themselves: more reference joins (the 15
scratch lessons, competition routines, more DJ mixes) and his rating of a few dozen joins, so the join model is fitted
on joins, not on whole records; (b) musical features at the join: key and pitch stability across a tempo change,
repetition of a sung line, beat-phase coherence, scratch stroke speed and pitch curves against Viktor's; (c) an
audio-language model that can be asked "what is wrong here" (below). Until then this layer is a coarse gate: it says
"this is not a finished record" reliably and "this transition is bad" only when the join is structurally broken.

## Stems view (DJAI-307)

STEMS_SECTION

## Next layer: an audio-language model that describes and judges in words

Candidates from `docs/listener/RESEARCH.md`, re-read today (card `license` field and repository files):

| Model card | Licence | Weights | GPU memory | Fits on our RunPod list |
|---|---|---|---|---|
| `Qwen/Qwen2.5-Omni-7B` | card `license_name: apache-2.0`, LICENSE file in the repo | 22.4 GB (bf16) | bf16 31 GB for 15 s, 42 GB for 30 s of input (vendor figures); GPTQ-Int4 / AWQ 11.6-17.8 GB | bf16: A40 or RTX A6000 (48 GB); Int4: RTX A5000, A4500, L4 (24 GB) |
| `mispeech/midashenglm-7b-1021-bf16` (also `-0804-fp32`, 33 GB, with LICENSE) | apache-2.0 | 16.6 GB | not published; about 17 GB weights + activations | 24 GB tight, 48 GB comfortable. Its encoder family (dasheng) is GPL-3.0-or-later on Zenodo: settle that before product use |
| `stepfun-ai/Step-Audio-2-mini` | apache-2.0 | 17.9 GB (incl. its speech decoder, not needed) | not published | 48 GB comfortable |

RunPod limits from `tools/runpod/jobs.json`: GPU types RTX A5000, RTX A4500, L4, RTX PRO 4000 Blackwell, A40,
RTX A6000; price cap US$0.60 per hour; 20 to 40 GB minimum VRAM per job.

**Cost per minute of audio (estimate, not measured):** a 30 s clip is about 750 audio tokens for Qwen2.5-Omni
(25 per second) plus about 150 words of answer; on a 48 GB card at bf16 that is roughly 8 to 10 s of GPU time, so
about 20 s per minute of audio, or about US$0.0035 per audio minute at US$0.60 per hour. Loading 17 to 22 GB of
weights costs 3 to 6 minutes per pod start (about US$0.03 to 0.06). Judging only the joins of a one-hour mix (15
joins of 30 s, 7.5 minutes of audio) would cost about US$0.03 plus the start. Nothing was run or downloaded; the first
GPU job would measure the real figures.

**How it becomes ours (fine-tune on his verdicts).** Keep the base model's weights frozen and train a LoRA adapter
(rank 16 on the language model's attention and MLP, audio encoder frozen): the adapter is our own weights, the base is
named. Training pairs: (30 s clip, a question, his answer in words), built from (1) the references, described with
this layer's join descriptions and labelled "reference level"; (2) every render we made, labelled with his own words
from the ledger ("way too loud", "I didn't hear any scratch", "horrible", "what is this trash"); (3) from now on,
every clip he hears, with his reply. Start with the few hundred clips we have; evaluate exactly as above
(leave-one-group-out, the strict split) and report against this logistic model; ship only if it beats it on the
rejections it misses (bridge v2, scratch v7). Size: QLoRA 4-bit fits 24 GB (A5000), bf16 LoRA 48 GB (A40/A6000);
about 500 clips x 3 epochs at 2 to 3 s a step is under an hour, about US$0.30 to 0.60 a run. Audio stays on our
pods (RunPod before launch, our Azure GPU after, DJAI-259); no audio API.

## Limits

- One listener and his one rule; the reference joins are 16 joins of one mix; Viktor has no joins.
- The window view mostly separates finished records from our renders, which includes production differences that
  are not about transitions. Its 0.995 AUC is not "it hears what he hears".
- Audiobox and Cnn14 were trained on other people's ratings and on AudioSet, not on DJ work.
- Thresholds (0.35 / 0.65 on the index; the 50th / 90th percentile of reference joins) are fixed rules, not tuned on
  the held-out results.
- Nothing here has been checked by listening.

Files: `src/djai/lean/hear/perceive.py`, `taste.py`, `taste_weights.json` (fitted parameters, method, counts,
held-out summary; no file names), `tastefit.py` and `tastefit_eval.py` (extraction and evaluation), `stems.py`;
tests `tests/test_lean_hear_perceive.py`, `tests/test_lean_hear_perceive_stems.py`.
