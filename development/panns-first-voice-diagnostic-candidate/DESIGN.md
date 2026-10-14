# Independent first-voice acoustic diagnostic

This bounded development experiment uses the already installed PANNs CNN6 model
and the published `djai.tag_model.Cnn6Inference` implementation. It proposes no
new model, download, ASR retry, production change or acceptance threshold.

## What ran

Two existing development cases were fixed before inference. Source-SVD intervals
and retained ASR timing selected the windows; human annotations and POSTHOC files
were not read. The scorer receives opaque IDs, source paths, frame ranges and
hashes, without case roles, transcripts or human labels.

- Case A: original-source and separated-vocal windows at 13.2-23.2 seconds,
  18.2-28.2 seconds and 29.26-39.26 seconds. The middle window straddles the
  23.2-26.414 source-SVD interval skipped by the retained transcription.
- Case B: paired windows at 0-8.2142857 seconds, 3.2142857-13.2142857 seconds,
  15.08-25.08 seconds and 0-10 seconds. Only 8.214 seconds precede the first
  source-SVD interval. The shorter control is unpadded; the separate ten-second
  opening explicitly records 1.786 seconds of first-interval overlap.

Fourteen native windows were analyzed. Preprocessing is native FLOAT32 stereo
arithmetic mean to mono, then the installed torchaudio resampler to 32 kHz. There
is no normalization, padding or time adjustment. Native and model-input PCM
digests, exact frame bounds, complete class scores and top classes are retained.

The existing model manifest, checkpoint, labels and ontology were verified
before and after inference. Checkpoint SHA256 is
`8a17541944f2623a2a0164e072ac2f915dcedca99968083cc44bfbc7eb682275`;
the actual checkpoint also matches publisher MD5
`e25e26b84585b14c7754c91e48efc9be`. All 121 source blobs are bound to the
published commit `40f9399db8844d3a1d04e94c8c5c821d0df8d49e`.

## Actual diagnostic observations

| Vocal-stem raw Speech score | Before first SVD | Straddling first SVD | Later ASR phrase |
|---|---:|---:|---:|
| Case A | 0.078689 | 0.743910 | 0.799631 |
| Case B | 0.043030 | 0.614830 | 0.647162 |

Case A's original mix Speech scores are 0.016782, 0.054263 and 0.151025 in
the same windows. The stem provides a clearer voice-like acoustic observation
near the skipped source-SVD interval. This observation is not a verified lyric
onset or a calibrated positive label.

## Evidence and checks

Input freeze passed the unchanged supervisor, guard
`1a066c8c03344f1ba3a3f96a9b4d4945`: exit 0, 5.652 seconds, 45.395 MiB peak RSS.
Protocol SHA256:
`5c0e977483d4f23b35a589b92128e2ef519279fd076795416f03f86b4d5e1f40`.

Inference passed guard `f20521e900634ba3bed2acb013ed94f7`: exit 0, 8.501 seconds,
378.672 MiB peak process-tree RSS. The original 3072 MiB process-tree limit,
600-second deadline and 1536 MiB launch-headroom setting remain unchanged.
Raw score SHA256:
`4b7764976a054faecb008a50a5bf617b07616b40523a16a4a7daeb2bc195eaa6`.

The post-inference join verifies scorer and guard identities, all fourteen
native-frame/PCM associations, and unchanged frozen protocol. It reads source
analysis roles after scoring; it does not read human ground truth. Summary SHA:
`5f6b1be4eca8898a7ed0786ddcd2dfbe43a00754aba5ddf0788221e6e26b300a`.

## Limits and use

- These raw AudioSet sigmoid outputs are not calibrated probabilities or local
  accuracy estimates. No score cutoff or statistical significance is claimed.
- Ten-second clip scores cannot locate an onset within the window. A straddling
  window can include nearby later activity as well as the first source interval.
- The shorter Case B control introduces a duration difference.
- Source-SVD intervals are analysis proposals, not human ground truth; separated
  vocals are a second input view and may contain separator artifacts.
- Two development cases cannot establish recall, false-positive rates, language
  generalization or unseen-case performance. Pretraining overlap is unaudited.
- The model distinguishes acoustic classes; it does not understand lyrics,
  identify the first lead phrase, or approve a cue or professional intro.

The current cue holds and musical uncertainty remain unchanged. Any subsequent
human annotation comparison must be separately recorded after this frozen run;
it must not be passed back into these inference requests.

## Primary source pointers

PANNs: [official implementation](https://github.com/qiuqiangkong/audioset_tagging_cnn),
[publisher checkpoint record](https://zenodo.org/records/3987831), and
[AudioSet ontology](https://github.com/audioset/ontology).
