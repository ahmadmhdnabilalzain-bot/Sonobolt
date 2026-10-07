# PJS validation development cohort

Prepared without inference from the already verified local PJS archive. No download, package change, model execution, trimming, or source modification occurred.

## Frozen selection

Seed `DJAI-PJS-validation-v1`; rank all 100 source sentence IDs by SHA256(seed + ID). Eligibility is determined from original paired WAV headers before selection: song and speech must each be at most 30 seconds. Exclude the six previous IDs pjs085, pjs002, pjs017, pjs075, pjs100, pjs030, and duplicate source text after Unicode NFKC, whitespace and punctuation normalization. The first six eligible IDs were frozen before extraction. The complete header eligibility inventory and exact ZIP members are in `benchmarks/pjs-validation/selection-frozen.json`.

| ID | Song seconds | Speech seconds |
|---|---:|---:|
| pjs025 | 12.025146 | 3.72 |
| pjs069 | 14.681146 | 7.22 |
| pjs066 | 16 | 5.22 |
| pjs015 | 16.8 | 3.83 |
| pjs056 | 16 | 6.25 |
| pjs083 | 17.142833 | 4.78 |

Selection SHA256: `79b34465ae7670612f275a1a7af8ce89474cc6e0a0dec39fe52350065776b7f7`.

## Source and rights

PJS by Junya Koguchi and Shinnosuke Takamichi. The archived README explicitly licenses all corpus data under CC BY-SA 4.0, including commercial use. Publisher: https://sites.google.com/site/shinnosuketakamichi/research-topics/pjs_corpus . License: https://creativecommons.org/licenses/by-sa/4.0/ . The original README is retained with the selected files.

The source sentences come from Voice Actress Corpus / Voice Statistics and Japanese Wikipedia contributors. The verified local publisher license page links CC BY-SA 4.0 and original article provenance. Per-sentence article URLs, original text, readings and monophones are retained in `selection.json`. Source-text repository revision: `22923912010c358a4a044702e78b343f3ba8123f`; all four existing source inventory files were size/hash checked. Attribution and share-alike requirements remain applicable to redistribution/adaptation.

Archive: `benchmarks/pjs-pilot/PJS_corpus_ver1.1.zip`, 275,179,158 bytes, SHA256 `683c00253ee35a62d50de0375bb9d8e003a74338d4ce3495ac3f7ad096abc1ca`. This is verified local acquisition identity, not an independent publisher checksum. Full archive hash was checked before and after extraction. Only 18,008,627 bytes were extracted, below the 64 MiB cap. ZIP CRC checks, exact member names and per-file SHA256 are recorded; existing changed artifacts cause rejection. All 12 WAVs decoded to their declared frame count with finite samples, mono 48 kHz. Header inspection correctly accepts the publisher's 24-bit PCM recordings; no conversion was performed.

## Reference and inference limits

This is a new sentence cohort relative to the earlier six development sentences. It is not an independent singer cohort: there is one singer, and each song/speech pair shares text and performer. Model training overlap remains unknown. Original scripts are independent publisher references, but omissions/repetitions in the actual performances have not been independently audited. They are not certified exact performance transcripts or word boundaries. Original .lab/.musicxml/.txt annotations are preserved without claiming their timing accuracy. Corrected labels for these six IDs were not locally available and were not fetched, because source-text comparisons do not require them.

No predictions or performance metrics were accessed by selection. No silence or prior control clips are included; any later reuse of old controls must remain explicitly development reuse. This cohort supports a subsequently frozen small-versus-turbo comparison, not model promotion by itself.

## Reproduction

Run `.venv/Scripts/python.exe scripts/fetch_pjs_validation.py` from the project root. The acquisition is offline, bounded, preserves originals, and refuses changed existing artifacts. A second complete run succeeded with identical frozen selection and extracted hashes. Final `selection.json` exposes `items[].audio.song` and `.speech`, each with `audio_path`, SHA256, frame count, sample rate, channel count and duration, alongside `original_script_text`.
