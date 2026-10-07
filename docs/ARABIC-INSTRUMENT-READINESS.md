# Arabic-instrument evaluation readiness

Reviewed 2026-09-16. Read-only primary-source research; no audio or dataset downloads.

## Decision

A small commercially reusable **kanun/qanun recording-protocol positive** is verified. A commercially cleared, independently multi-instrument-annotated benchmark covering oud, qanun, ney, darbuka and riqq is **not established by this bounded search**. That is an unresolved evidence gap, not a claim that none exists. Turkish/Persian instruments and playing traditions are related evidence, not automatic validation of Arabic performance styles. Existing PANN vocabulary does not directly provide these requested classes.

## Most concrete small acquisition candidate

**Baris Bozkurt, Freesound 211133: kanun_moderate_Chromatic_moreIsolated.mp3.** The original uploader explicitly describes isolated chromatic notes on a Turkish kanun. The original page states CC0 and explicitly permits commercial reuse. Publisher size is **2.3 MB**, duration **122.659 seconds**, mono MP3, **44.1 kHz / 160 kbps**. Exact bytes/hash must be established on a later authorized acquisition. Official route is the page's **Login to download** action; no authentication bypass proposed. [Original recording and license](https://freesound.org/people/barisbozkurt/sounds/211133/).

Label granularity: uploader's whole-recording instrument identity/recording protocol, independent of our classifier; no verified per-note timestamps, negatives or second annotator. This can support a narrow one-source positive test only. Derived note slices remain the same source group; they cannot become independent train/test examples. PANN or other encoder training overlap is unknown. Public availability since 2013 does not establish exclusion.

## Other leads and explicit limitations

| Candidate | Coverage and label granularity | Size | License/readiness and official route |
|---|---|---|---|
| MG_NYC Freesound 328871, Oud_A2a.wav | One uploader-labeled oud note; uploader says adapted from Hammondman, so upstream recording provenance needs checking | 2.883 s; 248.6 KB; mono 44.1 kHz 16-bit WAV | Original page displays CC0, but derivative provenance remains unresolved; not acquired. [Uploader record](https://freesound.org/people/MG_NYC/sounds/328871/) |
| HamNava | Oud and Ney among eight instruments plus voice; 6,000 five-second excerpts with crowdsourced multilabel presence/absence and soft labels | 30,000 s / 8.33 hours; archive bytes not verified | Stronger annotation design, but this review verified the article's CC-BY4.0 **only**, not commercial permission for underlying recordings. Official dataset acquisition/recording license still needs verification; no acquisition approved from paper license. [Publisher article](https://doi.org/10.5334/tismir.257) |
| PCID | Solo instrument-labeled Persian recordings, 15 classes including Oud, Qanun and Ney; paper reports training/test/validation divisions | For example Oud 9,110 train + 1,140 test + 1,138 validation examples; downloadable archive bytes not verified | Paper/code availability does not establish audio redistribution or commercial-use permission. Exact recording rights and source-group split still unresolved. [Publisher paper](https://transactions.ismir.net/articles/271/files/695e1b6514932.pdf), [author code route](https://github.com/arianm01/Instrument-Detection) |

For HamNava/PCID, exact overlap with installed encoders remains unknown; if a future instrument model trains on them, its training clips cannot be reused as independent evaluation. Their annotation specificity is useful, but does not cure unresolved audio rights.

## Exact remaining gap

We still need licensed instrument-presence evidence across independent players/recordings, with source groups and known/unknown negatives, especially **darbuka and riqq**; none was verified for those two in this pass. Oud and ney corpus leads need commercial audio-license verification. One kanun recording cannot quantify generalization across performers, instruments, recording conditions, mixtures or Arabic styles. No genre, region, makam, or playlist tag should substitute for instrument ground truth. No acquired data, trained adapter, measured instrument accuracy or default promotion results from this research.
