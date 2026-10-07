# Jam-ALT pilot attribution and song terms

Original audio comes from the Jam-ALT dataset at revision `28302224954ef050fe752d1628dd9bac4fc8c02b`. Exact repository paths, publisher LFS SHA256 values, byte sizes, original Jamendo track URLs and selected line references are retained in `replacement-selection-frozen.json`. The original MP3 files are unchanged. Derivatives now include full mono 16 kHz FLOAT canonical WAVs and eight line-excerpt WAVs, listed with their original-source frame ranges and hashes in `prepared.json`. These are decoded/downmixed/resampled derivatives; the short files are excerpts, with no fades or level normalization. Preserve this attribution alongside them.

| Creator / recording | Original track attribution link | Song-data license |
|---|---|---|
| Rxbyn — Bad Side | [Jamendo track 1556580](https://www.jamendo.com/track/1556580/bad-side) | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |
| I'M FRESH! YOU'RE PRETTY! — CHRISTMAS AVEC TOI | [Jamendo track 1173749](https://www.jamendo.com/track/1173749/christmas-avec-toi/lyrics) | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |
| Jonny M — Keine Lust | [Jamendo track 1219578](https://www.jamendo.com/track/1219578/keine-lust/lyrics) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) |
| NANDOMALO — Esencia | [Jamendo track 1348566](https://www.jamendo.com/track/1348566/esencia/lyrics) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) |

License families agree between the retained CSV and JSONL. Versions come from matching `WCOP` and `TCOP` links embedded in the exact hash-verified original MP3 files, retained in `replacement-container-tag-observations.json`. Preserve creator, title, source and license notices with derivative material; identify changes and observe the linked share-alike terms where applicable. No creator endorsement is implied.

The [original JamendoLyrics LICENSE](https://raw.githubusercontent.com/f90/jamendolyrics/master/LICENSE), retained as `metadata/original-song-data-LICENSE.txt`, assigns song MP3/lyrics data to each CSV song license. Its MIT software license is not a replacement license for the songs. The separately supplied revised transcript/annotation provenance is described below; this pilot does not relicense those contributions.

## Dataset and annotation credit

- Original JamendoLyrics: Simon Durand, Daniel Stoller and Sebastian Ewert, *Contrastive Learning-Based Audio to Lyrics Alignment for Multiple Languages*, ICASSP 2023, [DOI](https://doi.org/10.1109/ICASSP49357.2023.10096725).
- Revised transcription benchmark: Ondřej Cífka, Hendrik Schreiber, Luke Miner and Fabian-Robert Stöter, *Lyrics Transcription for Humans: A Readability-Aware Benchmark*, ISMIR 2024, [DOI](https://doi.org/10.5281/zenodo.14877443).
- Line timings: Jaza Syed, Ivan Meresman-Higgs, Ondřej Cífka and Mark Sandler, *Exploiting Music Source Separation for Automatic Lyrics Transcription with Whisper*, ICMEW 2025, [paper](https://arxiv.org/abs/2506.15514).
- The [dataset README](https://huggingface.co/datasets/jamendolyrics/jam-alt/blob/main/README.md) also credits transcript contributors Laura Ibáñez, Pamela Ode, Mathieu Fontaine, Claudia Faller, April Anderson, Constantinos Dimitriou and Kateřina Apolínová. It credits Ondřej Cífka and Jaza Syed for manually correcting transferred line timings.

## Preserved excluded original

FLO — *l'abandon*, [Jamendo track 48843](https://www.jamendo.com/track/48843/l-abandon/lyrics), was originally selected from its `CC BY` CSV/JSONL label. The acquired MP3 instead embeds `http://creativecommons.org/licenses/sampling+/1.0/` in both copyright fields. It remains unchanged as excluded evidence. No pilot clips or predictions should use it while the conflicting license evidence is unresolved. This exclusion is based on license provenance, not model output or listening. The original selection, original acquisition results, ID3 observations and frozen acquisition-code snapshot are preserved.
