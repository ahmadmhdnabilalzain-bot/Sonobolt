# DJ listener: research and design (9 Nov 2026)

The owner asked for "a reviewer different from the one that is checking loudness", one that replaces him as
the listener, the way a DJ or audio professional would hear a mix before it goes back to the client. It
should also find "a part of the transition that could have been smoothened" and fix it, the way he does in
FL Studio with effects and transitions. His ear outranks any score. A join the critic passed at 9.4 was
"horrible" to him.

Hard limits:

- Customer audio stays on our machines in the UAE: no cloud audio model and no audio API.
- Every model runs locally, and its weights must allow commercial use.
- An LLM API may receive numbers and text only: no audio, no titles, no file names.

## 1. Can any model judge a DJ transition today?

No. None of the models below publishes anything on DJ transitions, mix smoothness or crossfades. Related
academic work exists, but none of it is a ready scorer:

- DJ-AI (Audio Mostly 2025) uses MERT, which is non-commercial.
- KAIST has a dataset of 5,040 mixes and 50,742 transitions, used for fader and EQ estimation.
- DJtransGAN generates transitions.
- A JAES 2024 paper uses OpenL3 to analyse EDM mixes.

Any smoothness score therefore needs **our own labels: the owner's ratings**. A model is only a feature source,
or a describer that puts a join into words.

## 2. Candidates

Licences were read on 9 Nov 2026 from each Hugging Face model card's `license:` field (API
`huggingface.co/api/models/<id>`), its README, and, where one exists, the LICENSE file in the model or GitHub
repository. Sizes are the repository's checkpoint bytes. "Not published" means not published.

### Audio-language models (can describe a clip in words)

| Model | Licence (exact) | Commercial | Size | GPU memory | Music evidence |
|---|---|---|---|---|---|
| Qwen2.5-Omni-7B | card `license_name: apache-2.0`, repo LICENSE Apache 2.0 | yes | 22.4 GB | bf16 minimum 31 / 42 GB (15 / 30 s, measured on video); GPTQ-Int4 11.6 / 17.4 GB; AWQ 11.8 / 17.8 GB (README; real use about 1.2x) | MMAU-Music 69.2 |
| MiDashengLM-7B (Xiaomi) | `apache-2.0` (card, README) | yes | 8.3B params; F32 repo 33 GB, BF16 about 17 GB (estimate) | not published | MuChoMusic 71.4, MusicCaps FENSE 59.7 (vendor figures) |
| Step-Audio 2 mini | `apache-2.0` (card, README) | yes | 8.3B params, 16.6 GB | not published | MMAU-Music 71.6 (vendor figure) |
| Qwen2-Audio-7B-Instruct | card `apache-2.0` | yes (Qwen-7B base terms not read) | 8.4B params, 16.8 GB | not published | AIR-Bench MusicCaps only |
| Kimi-Audio-7B-Instruct | card `mit`; Qwen-derived code Apache 2.0 | likely; no explicit weights licence | 9.8B params, 22.6 GB | not published | MMAU-Music 61.7 |
| MOSS-Audio 4B / 8B | `apache-2.0` | yes, but new and unvetted | 10.4 / 18.1 GB | not published | style, instrumentation |
| Qwen3-Omni-30B-A3B | Apache 2.0 (GitHub; HF repo has no LICENSE) | yes | 70 GB | bf16 minimum about 89 GB for 30 s | GTZAN 93.0; Captioner covers music |
| Phi-4-multimodal, Voxtral, Gemma 3n | MIT / Apache 2.0 / Gemma terms | yes / yes / conditional | 5-8B | Voxtral about 9.5 GB | speech only: not for music |
| **Rejected:** Qwen2.5-Omni-3B (Qwen Research licence), SALMONN (Vicuna/LLaMA-1), Audio Flamingo 2 and 3 and Music Flamingo (NVIDIA OneWay Noncommercial), MU-LLaMA and MusiLingo (MERT CC-BY-NC encoder, LLaMA or Vicuna-v0 base), LTU and LTU-AS (LLaMA-1, no licence) | | **no** | | | |

No speed for about 30 s of audio is published for any of them. Our only local machine has no GPU (CPU torch
2.15), so none was run here. The RunPod test account is about US$1.8 above its floor
(`tools/stemlab/spend.json`), too little for a 7B trial without asking.

### Embeddings and learned scorers (feed a small model trained on the owner's ratings)

| Model | Licence | Commercial | Size | Notes |
|---|---|---|---|---|
| Meta Audiobox Aesthetics | `cc-by-4.0` (card, GitHub); WavLM parts MIT | yes, with attribution (already in `third_party/`) | 104M params, 415 MB | Four axes: production quality, complexity, enjoyment, usefulness. Already wired as `ears/learned.py`, off by default. Measured here: 2.5-4 s per 10 s window on 4 CPU threads. It catches gross damage but does not rank DJ work (`docs/PROGRESS.md`, 5 Nov). |
| PANNs Cnn14 | weights CC BY 4.0 (Zenodo) | yes for the weights; code licence file not found | 327 MB | Already used by `genre.py`. Its 2048-d embedding is one line away in `tagger.py`. |
| LAION CLAP `larger_clap_music` | card `apache-2.0`, code CC0 | yes on paper. Unclear in practice: the README calls the music checkpoints a "temporary release" used at "your own risk", and the training audio is unreleased for copyright reasons. | 776 MB | Music-focused. |
| mispeech/dasheng-0.6B | `apache-2.0` | yes | 630M params, 2.5 GB | MiDashengLM's encoder. |
| OpenL3 | code MIT, weights CC BY 4.0 | yes | small | Used in EDM mix analysis (JAES 2024). |
| Microsoft CLAP (msclap) | card `ms-pl` | likely; dataset licences unverified | 0.7-2.3 GB | Basis for PAM (MIT code), a CLAP-prompt quality score. |
| **Rejected:** MERT-v1 (`cc-by-nc-4.0`), MuQ and MuQ-MuLan (weights CC-BY-NC 4.0), SongEval (CC BY-NC-SA 4.0) | | **no** | | These are the strongest music encoders, but non-commercial. |

Not verified:

- LICENSE files for Step-Audio 2, MiDashengLM, Qwen2-Audio and the Kimi weights; only cards and READMEs were read.
- Training-data licences for the CLAP checkpoints, MS-CLAP and Audiobox.
- Which CLAP model PAM uses.
- Speeds and VRAM where marked "not published".

## 3. Recommended design

1. **Ears first, model second.** The prototype in `src/djai/lean/listener/` measures what a DJ hears at a join:
   - level step, energy dip, energy bulge;
   - two low ends piling up;
   - an abrupt swap of tone colour;
   - a blurred groove (flam or two pulses);
   - smeared notes (key rub);
   - a hole.

   It gives each a reason in DJ words. The score is 10 minus penalties at first-guess limits. **It is
   uncalibrated until the owner has rated joins.**
2. **The owner's ratings are the training data.** `tools/listener/rate.py` plays join clips from test mixes and
   records his 1-5 rating plus optional words in a local JSON outside Git. `python -m djai.lean.listener fit`
   fits a ridge model on the features. It reports its leave-one-out error next to the error of always
   guessing the mean, so a model that learned nothing says so. Fitting means anything at about 20 ratings;
   about 60 over three or more mixes are needed before trusting a threshold.
3. **Add embeddings when the ratings exist, not before.** Next feature sources, in order:
   - Audiobox Aesthetics drop at the join (installed, CC-BY);
   - Cnn14 embedding distance across the join (installed weights, CC-BY);
   - `larger_clap_music` or dasheng-0.6B, once their training-data question is cleared.

   With 20-60 labels, a few strong features beat a 2048-d embedding. The fit decides, by leave-one-out error.
4. **Words from a local audio-LLM: optional, later, on our own GPU.** Qwen2.5-Omni-7B AWQ (about 12-18 GB for
   a 15-30 s clip) or MiDashengLM-7B. Give it the 14-30 s join clip and the listener's numbers, and ask for
   one sentence in DJ words. It explains; it never decides. Its sentence must be checked against the
   owner's words in the ratings file before any client sees it. Needs a GPU we don't have locally. Cost
   estimate (not measured): under 1 GPU-minute per mix.
5. **A text LLM over an API (optional)** may only see the feature numbers and the reasons, never audio,
   titles or file names. Nothing here needs one.

## 4. The repair loop (prototype, off by default)

For each weak join, `listener/repair.py` renders the two decks alone:

- once with the join's own shape (the baseline);
- once per alternative the engine already has: long blend, 4-bar blend with the bass on the one
  (bass-swap bar), cut on the phrase, cut with echo-out, high-pass filter sweep.

Scratch waits for PR #242.

The critic and the listener score each render. An alternative is kept only when the mean of the two scores
beats the baseline by 0.5 and the critic does not drop by more than 0.5. `splice.py` then puts the kept
render back where it matches the mix to -20 dB. Every sample outside that window is the original's: `splice`
checks this on every run and raises if it ever fails. The splice runs after mastering, so inside the window a
local dip around any peak holds the -3 dBTP ceiling (4x oversampled, the master's own measure). The true peak is
measured again after the splice, and an alternative still over the ceiling is dropped. Nothing else is limited. Where the two tempos can't be matched, `mix.plan` plays every blend as the tempo cut, so
the real choice there is narrower than the list. Measured cost and results: `docs/listener/EVIDENCE.md`.

What a person does in FL Studio is freer than this. He hand-draws automation, picks a specific effect for
a specific moment, and re-times a vocal. The loop can only choose among shapes the engine already renders.

## 5. What needs the owner

- **About 10 minutes to rate 20 join clips.** Without ratings, every listener number is a first guess.
- **A yes or no on GPU spend** for an audio-LLM trial: a 7B model on a 24 GB card, about US$0.5 per hour on
  RunPod (estimate). Not needed until the ratings exist.
