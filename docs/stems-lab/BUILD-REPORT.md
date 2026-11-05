# DJAI local stem separator: build report

Target changed mid-task to three internal stems: drums, vocals, melody (mix minus the other two). Clean is the pass mark. All of it ran locally on CPU, with no uploads, sign-ups or purchases. No repo changes.

## Verdict

**Not clean.** The best drums from weights with a stated commercial licence fail my -30 dB mark and the stemcheck judge on every test.

- The closest result is full song 19: REVISE 8.0, against MVSEP's PASS 9.4 on the same judge.
- Vocal leak in the drums looks like the smaller problem. Melody leak and smeared attacks are the larger ones.
- The melody stem also carries a ghost vocal, at -28 dB re the melody on song 19 and worse on song 22.
- Nobody has listened to any of this.

## Chosen pipeline

| Stem | Source | Notes |
|---|---|---|
| Drums | BS-Roformer 4-stem `drums` head | no post-filter (HPSS-style filter gave no gain) |
| Vocals | Mega53 `vocal` head | blending with other models lowered the score |
| Melody | mix - drums - vocals | sum is exact |
| Bass (optional) | Mega53 `bass` head | free from the same run; weak on song 22 |

The Mega53 drum head and its kit heads are unusable. Subtraction looked best against MVSEP but failed the known-drums test, so it was dropped.

## Licences

The working rules here limit me to one short verbatim quote, so the rest are paraphrased with links to the exact text.

- **Mega53** (v1.0.21): the author says "I have released the model weights for 53-stem model under the MIT License" ([#245](https://github.com/ZFTurbo/Music-Source-Separation-Training/issues/245#issuecomment-5834608838)). In the same comment he says he does not hold copyright in all the training audio, gives no guarantee, and that commercial use is at your own risk. The training sets are undisclosed; requests in #245 and #255 are unanswered.
- **BS-Roformer 4-stem** (v1.0.12): the author says he released this checkpoint under MIT and sees no problem with a paid app ([#254](https://github.com/ZFTurbo/Music-Source-Separation-Training/issues/254#issuecomment-5914058767)). He also says it was trained on MUSDB18-HQ and leaves the dataset question to you. [MUSDB18-HQ's Zenodo page](https://zenodo.org/records/3338373) says educational use only, with no commercial use unless the copyright holders give express permission. **This is a known risk the owner has to accept or reject. Internal-only use lowers the exposure but does not remove it, and this is not legal advice.**
- **Spleeter**: the [JOSS paper](https://raw.githubusercontent.com/deezer/spleeter/master/paper.md) says code and pre-trained models are under MIT. The current README says only the code is. Issues #898 and #957 asking about this are unanswered. Its drums were far worse (4-8 dB), so it's unused.
- **SCNet XL IHF**: the author has not confirmed this checkpoint specifically (requests in #245, #262 and #264 are open) and it is also MUSDB-trained. Numbers below are for information only; it is not cleared.
- **SAM Audio**: the [SAM License](https://github.com/facebookresearch/sam-audio/blob/main/LICENSE) is broad, with field restrictions. The checkpoints need a gated Hugging Face account, so I did not try them (no sign-ups).
- **HTDemucs and BS-Roformer SW**: not used. MVSEP is the SW model, so "close to MVSEP" means close to a model we can't ship. I used it for scoring and as test material only.

### Weights (official release assets, loaded with `weights_only=True`; pickle globals scanned first)

| File | URL | Bytes | SHA-256 |
|---|---|---|---|
| mvsep_mega_model_bs_roformer_53_stems_v1.ckpt | github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/v1.0.21/ | 1368919887 | c62820893bbf86d4e734f966bd142d9157cfc8bb8e79e9d8f9ea553f3ff3519f (matches GitHub's digest) |
| mvsep_mega_model_bs_roformer_53_stems.yaml | same | 4184 | 7e198062a251587088adb91215a4f44ab59e67bd62fcc805cf54d6e7dfc51103 |
| model_bs_roformer_ep_17_sdr_9.6568.ckpt | .../v1.0.12/ | 527385512 | 3e9daecd70aaed5b5a0d1f861cc4d77eaa45afb3fc6301b1cf32c1be0f5868fb (matches #254) |
| config_bs_roformer_384_8_2_485100.yaml | same | 4566 | d8afb980318d0c08b9c2e24a7adc00d4f3150320c127a7e4de861800d1321939 |
| model_scnet_ep_36_sdr_10.0891.ckpt | .../v1.0.15/ | 214063778 | ac25975f0f5704f3d1a3c3c251505b7a0f417a22eafe82773440ee4f7e14b74f |
| 4stems.tar.gz (Spleeter) | github.com/deezer/spleeter/releases/download/v1.4.0/ | 146308147 | 3adb4a50ad4eb18c7c4d65fcf4cf2367a07d48408a5eb7d03cd20067429dfaa8 (matches its checksum.json) |
| mega9.safetensors (my 9-head export) | local | 275515640 | f4dd25edc750a3a88d2bcfda8a015a52bdf28e89b6a5e30131139c60558fdd01 |

No full pickle was needed. The Spleeter venv is at `.venv` (Python 3.10, TF 2.9.3, numpy pinned to 1.23.5). I used `--only-binary` and ran no setup scripts.

## Results

Each cell lists songs 06 / 19 / 22.

### Known-drums test (`scripts/chimera.py`, `chimera_score.py`)

A CC0 kit sequenced on the song's beats, plus MVSEP vocals and melody, so the drums are known exactly. 30 s per song. Pass mark, set before scoring: -30 dB (`intro.CLEAN_VOCAL_REL_DB`).

| Drums | SDR vs truth | Error in vocal cells (sung) | Error in melody cells (sung) | Floor between hits |
|---|---|---|---|---|
| Mega53 subtraction | 14.2 / **0.1** / 11.1 | -19.8 / -16.2 / -20.7 | -18.4 / -10.0 / -12.1 | -20.6 / **0.0** / -11.1 |
| BS-Roformer head | 16.4 / 11.1 / 21.0 | -22.6 / -22.6 / -26.7 | -21.7 / -17.6 / -28.3 | -35.8 / -15.2 / -34.5 |
| Average of the two | 16.1 / 5.7 / 16.1 | -21.8 / -20.1 / -24.5 | -21.0 / -14.5 / -17.8 | -26.5 / -5.9 / -17.1 |

With BS-Roformer drums and Mega53 vocals: vocal SDR 21.5 / 21.6 / 15.2, melody SDR 21.0 / 20.2 / 14.6, vocal-in-melody error -25.2 / -27.5 / -18.2 dB re melody. In song 19's unsung seconds the vocal-cell error is -62 dB and the melody-cell error -9.5 dB. Songs 06 and 22 had no unsung seconds in this 30 s cut, so the unsung measure rests on one song.

Limits:
- The cell errors include drum energy the model lost as well as leak, so they are upper bounds on leak.
- MVSEP's melody isn't drum-free. Song 19's -15 dB gap floor is very impulsive (p95/p50 52 dB) and only partly tonal (-5.6 dB share), so some of it may be the song's own percussion rather than a failure. I couldn't separate the two.
- A dry sequenced kit is not a produced drum bus.

### Stemcheck judge (real audio, no reference; another agent's unfinished code in `$DJ/stemcheck`)

| Stems | 60 s windows | Full song 19 |
|---|---|---|
| MVSEP (uncleared, comparison) | 4.9 / 8.3 / 5.3 | PASS 9.4 |
| BS-Roformer drums + Mega53 vocals | 5.4 / 6.7 / 5.8 | REVISE 8.0 |
| Mega53 subtraction | 4.2 / 5.8 / 5.3 | REVISE 7.5 |

All windows are REVISE, MVSEP's included, and a window's score can be far below the same song's full run. Treat window scores as relative only.

Full song 19 leak re stem (BS-Roformer / MVSEP): vocals>drums -43.6 / -39.8, melody>drums -35.3 / -38.0, vocals>melody -28.4 / -31.4, drums>melody -30.5 / -32.8. Remaining findings for ours: pre-echo before hits (7 dB above 3 kHz), sustained partials, melody in drums, ghost vocal in melody.

### Direct bleed test on song 19's most-sung 8 bars

The critic does not measure bleed directly, so I cut a loop from each drum stem and ran a vocal head from the other model over it.

| Drum loop | Ear | Vocal re loop |
|---|---|---|
| Known clean kit | Mega53 | -78.2 dB (floor) |
| BS-Roformer | Mega53 | -74.5 dB |
| MVSEP | Mega53 | -73.9 dB |
| Known clean kit | BS-Roformer | -105.5 dB (floor) |
| MVSEP | BS-Roformer | -99.7 dB |
| Mega53 subtraction | BS-Roformer | -47.9 dB (worst second -40.7) |

Calibration: a vocal injected at -30 dB into the clean kit read -30.2 dB on the Mega53 ear. This only tests a vocal-like signal at that level, on one song. A leak the ear reads as non-vocal would not show.

### Other measures

- **Sum**: exact by construction (-140 dB in the judge).
- **Lag**: stems 0 samples against MVSEP, and `lag_samples` 0 after the MP3 import.
- **Transient rise** (ms, at MVSEP's hit times): BS-Roformer 7.6 / 5.2 / 4.2, subtraction 8.8 / 5.8 / 10.5, MVSEP 7.3 / 5.1 / 5.1. Against this, the judge's pre-echo finding shows the attacks are still smeared.
- **Tonal share of drums above 150 Hz**: BS-Roformer -8.4 / -8.6 / -14.3 dB, MVSEP -7.9 / -8.6 / -12.1 dB. This doesn't separate tuned drums from leak.
- **Vocal floor in unsung seconds** (p50 re mix, 60 s windows): -3.7 / -60.4 / -53.9 dB, against MVSEP -3.6 / -74.1 / -60.7 dB. Song 06's ASR gaps contain singing, so its value isn't a floor.
- **SI-SDR against MVSEP** (60 s windows, for comparison with earlier numbers): vocals 21.9 / 20.9 / 16.8. Drums: Mega53 head 1.9 / -5.9 / 7.9, subtraction 13.6 / 12.4 / 12.0, BS-Roformer 12.1 / 9.4 / 9.4, SCNet 12.7 / 13.0 / 10.0, Spleeter 4.2 / 6.7 / 8.0. Bass: Mega53 21.6 / 17.7 / 6.4.

**The real-song ranking and the known-drums ranking disagree.** Subtraction wins against MVSEP but fails when the truth is known (0.1 dB on song 19). I trust the known-drums result, because subtraction's error lands in the drum stem whenever no head owns an instrument.

### Render test (songs 19 then 06; only 19's stems replaced; scratch copies under `scratch/`, `$DJ/work/tracks` untouched)

| Critic | MVSEP | BS-Roformer drums | Mega53 subtraction |
|---|---|---|---|
| Score | 8.2 | 8.1 | 8.0 |
| `intro_vocal_bleed` | none | none | none |
| Flams | none | none | none |
| Clicks | 1 (0.44) | 0 | 1 (0.44) |
| Loop seam excess, song 19's intro (dB) | 0.84 | 1.81 | 1.05 |

**This does not show the intro is clean.** Song 19's donor bars are unsung (donor vocal about -64 dB), so the critic's risk check passes for any stem. Song 06 kept its MVSEP stems in all three renders. The candidates also gain an `fx_tail_spill` at 0.7, and their first transition arrives about 2 s earlier than the baseline's because re-analysis moved it by a bar. I didn't trace why. The critic can't hear a melody ghost in a loop at all.

## Speed (CPU, 6 threads, Core Ultra 7 155H, other render running)

| Setup | Wall s per audio min | Peak RAM | Notes |
|---|---|---|---|
| Mega53 9 heads, 20 s chunk, overlap 2 | 313 | 2.6 GB | |
| Mega53 9 heads, 10 s chunk, overlap 2 | 257 (368 on the full song, under heavier load) | 1.8 GB | no quality loss |
| 10 s, overlap 1.33 | 211 | 1.7 GB | vocals -0.4 dB, bass -0.9 dB |
| 10 s, dynamic int8 quantisation | 194 | 2.8 GB | vocals -0.9 dB, bass -0.6 dB; not adopted |
| BS-Roformer, drums head only, full song | 368 under load | | 338-409 for all 4 heads in windows |
| Spleeter 4-stem | 12-17 | 1.25 GB | poor quality |

The chosen pipeline takes roughly 10-12 minutes per audio minute on this CPU, so about 40-50 minutes for a 4-minute song. It needs Mega53 for just `vocal` and `bass` (not separately timed; the backbone dominates the cost). Backbone once plus one head at a time, mmap and disk-backed results are in `scripts/mega_sep.py`. ONNX was not tried: onnxruntime is installed, but I stopped at a clean-target verdict.

GPU: none here (Intel Arc iGPU only), so nothing is measured. Inference on a mid-range NVIDIA card would plausibly be near or faster than realtime; that is an estimate.

## Next step

1. **Clean by construction, no training (try first).** Keep the BS-Roformer stem for timing and re-trigger CC0 samples from `$DJ/work/sounds/lib` (760 files, all CC0 per its manifest) to build the intro loop. There is no leak by design, but it isn't the song's own kit and the timbre will differ. Hit-classification quality is untested.
2. **Train our own drum separator on clean data.**
   - Data, licences read from each source:
     - [StemGMD](https://zenodo.org/records/7860223): CC BY 4.0, about 1224 h, part 1 is 186.8 GB (1.13 TB unzipped).
     - [Slakh2100](https://zenodo.org/records/4599666): CC BY 4.0, 145 h, 104 GB, no vocals, mono stems.
     - [AAM](https://zenodo.org/records/5794629): CC BY 4.0, 3000 songs, 209.6 GB.
     - [E-GMD](https://magenta.tensorflow.org/datasets/e-gmd): CC BY 4.0, 444 h, 90 GB.
     - [VocalSet](https://zenodo.org/records/1193957): CC BY 4.0, 10.1 h, techniques not songs.
     - [GuitarSet](https://zenodo.org/records/3371780): CC BY 4.0, 8.2 GB.
     - Our CC0 sound library.
   - Excluded: [MoisesDB](https://github.com/moises-ai/moises-db) (CC BY-NC-SA), MUSDB18-HQ (educational only), and pseudo-labels from MVSEP or SW.
   - Gap: no permissively licensed real multitrack songs turned up. The sets above are synthetic renders, drums only, or single instruments, and the vocal data is thin.
   - Check first: the sample-library rights behind StemGMD and Slakh renders aren't addressed by the dataset licences.
   - Hardware: one local NVIDIA card with 24 GB and 0.5-1 TB of disk. This PC can't do it. Measured here, one 6 s chunk takes 25 s through the 26.3 M-parameter backbone and about 1 s for the 12.4 M-parameter head.
   - Estimates (not measured, assuming a GPU 30-60x this CPU, could be off by 2x):
     - Head-only fine-tune of Mega53: 15-30 GPU hours. It keeps Mega53's training-data caveat.
     - New drum model from scratch: 50-150 GPU hours. This is the only route with clean provenance.
   - Whether synthetic training reaches clean on real songs is unproven. Gate it on the known-drums test and the judge before use.

## To ship

- Owner decision on the MUSDB18-HQ risk (drums) and Mega53's undisclosed data.
- Vendor `code/models/bs_roformer` with the MIT notices (ZFTurbo, lucidrains); export 2-head and 1-head safetensors with `scripts/export_subset.py`.
- Add a stem cache, since a song takes tens of minutes. Add a stemcheck gate once that branch lands.
- No patent search was done on BS-Roformer.

## Files

`scripts/`: `mega_sep.py`, `spl_sep.py`, `assemble.py` (subtraction, has `--selftest`), `full3.py` (import layout), `export_subset.py`, `chimera.py`, `chimera_score.py`, `clean3.py`, `tri_judge.py`, `intro_ear.py`, `finetune_probe.py`, `render_test.sh`. Results and scratch audio in `out/build/` and `scratch/` (about 12 GB; safe to delete). Not committed anywhere.
