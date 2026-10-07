# Arabic singing evaluation readiness

Checked 16 September 2026 through publisher repository, Zenodo JSON metadata and Internet Archive metadata. No audio was acquired and no predictions were run for this review.

## Decision

A practical individual-recording route exists; the 8.9 GB archive is unnecessary for an initial pilot. However, this is **Arab-Andalusian repertoire**, not representative coverage of Arabic pop, dialects, rap, Gulf/Egyptian/Levantine traditions or arbitrary Arabic singing. Lyrics, line boundaries and model outputs must remain distinct evidence types. Licensing is noncommercial and therefore needs a project-use assessment before acquisition for this commercially motivated app; metadata availability is not permission for unrestricted reuse.

## Publisher assets and exact terms

The [audio corpus publisher metadata](https://zenodo.org/api/records/1291776) declares **CC-BY-NC-4.0**, version 1.0. Its single `ArabAndalusianDataset.tar.gz` is **8,906,241,878 bytes**, publisher MD5 `15d0a4803372273c102e6e8ca4822bbf`. It includes 164 concert recordings, scores and automatically computed pitch descriptors. Those computed descriptors are not independent pitch ground truth. No individual audio files are exposed in this Zenodo record. A gzip-compressed tar archive does not offer the straightforward independent-member HTTP range extraction used for ZIP; no random-access index was identified.

The [lyrics publisher metadata](https://zenodo.org/api/records/1291904) independently declares **CC-BY-NC-4.0**. `Sanas_v1.zip` is **332,774 bytes**, publisher MD5 `04f53b83b7ccb4b16f9c2241c1aee5aa`. Lyrics cover Isbahan, Maya and Raml Maya nawbas, with Arabic original script and ALA-LC transliteration. MBIDs identify recordings; this does not establish exact sung repetitions or word timestamps.

The [annotation repository](https://github.com/MTG/arab-andalusian-music) was inspected at commit `7cd85192bec35b1bd319e0de9967f2073fbdd3ad`. No separate repository license file was found in its recursive tree. Do not assume the Zenodo license automatically supplies a license for every later repository-only annotation. Preserve this unresolved annotation-use condition. The publisher explicitly links the individual Internet Archive recordings through its lyrics metadata; inspected Archive items identify language `ara` but omit `licenseurl`. Thus they provide a publisher-linked subset route, not a newly verified permissive license.

## Individual audio subset candidates

All five recordings below have repository line-annotation TextGrids. Official Archive metadata marks each MP3 as the item's original file. That label does not prove byte/timeline equivalence to the Zenodo edition or annotation edition.

| MBID prefix | Publisher-linked Archive item / MP3 | Bytes | Duration | Archive MD5 |
|---|---|---:|---:|---|
| 8842c1f0 | [Brihi Darj Maya](https://archive.org/details/BrihiOrchestra_RTM1960s_DarjMaya), `DarjMaya_Fes.mp3` | 43,989,292 | 2749.33 s | `51d07f13fe38dc673546badbe8c6216c` |
| b11237b9 | [Tetouan Quddam Maya](https://archive.org/details/OrchestraOfTheTetouanConservatory_RTM1960s_QuddamMaya), `QuddamMaya.mp3` | 45,366,870 | 2835.43 s | `ca86ba9906f16d896e679eea83581b4b` |
| 7448d9c2 | [Tetouan Bassit Maya](https://archive.org/details/OrchestraOfTheTetouanConservatory_Festival1985_BassitMaya), `BassitMaya85.mp3` | 71,040,619 | 4440.04 s | `5bf981e029c2a035b4d48a251d7f3534` |
| a451a7fc | [Brihi Btayhi Maya](https://archive.org/details/BrihiOrchestra_RTM1960s_BtayhiMaya), `BtayhiMaya_Fes.mp3` | 128,739,820 | 3218.50 s | `0507c06fabb4565bcd87d0984131c87d` |
| f7bcb9af | [RTM Quddam Maya](https://archive.org/details/RTMOrchestra_RTM1960s_QuddamMaya), `QouddamMaya_Rabat.mp3` | 131,766,922 | 3294.17 s | `3ec5f3ca49427d596b794f732e1ab77d` |

Metadata endpoint pattern: `https://archive.org/metadata/<item>`. Direct file route for the smallest candidate: [DarjMaya_Fes.mp3](https://archive.org/download/BrihiOrchestra_RTM1960s_DarjMaya/DarjMaya_Fes.mp3). This URL is identified for planning; its audio body was not requested.

## What the annotations support—and what remains uncertain

The [line-segmentation README](https://github.com/MTG/arab-andalusian-music/blob/7cd85192bec35b1bd319e0de9967f2073fbdd3ad/annotations/line-segmentation/README.md) describes nine TextGrid tiers: section information supplied by Amin Chachoo and MTG annotations including vocal/instrumental, sanaa numbering, verses/half-verses, lyrics and melodic structures. This is evidence of curator annotations, not documentation of inter-annotator agreement or word-level alignment accuracy.

The root README's separate `vocal_instrumental: REMOVE????` note is unresolved. Do not promote that folder to a trusted vocal classifier reference. The line TextGrid's named vocal/instrumental tier is a separate candidate reference requiring inspection of actual labels, coverage and gaps.

The consolidated verse CSV has MBID, verse identifier, audio start/end, score start/end and lyric fields. Sample lyric fields are transliterations. Score-time units are distinct from audio seconds. Arabic originals must be joined to exact verse identities before original-script WER/CER scoring; transliteration cannot silently substitute for Arabic text. Printed lyrics may omit performed repetitions, elongated syllables or nonlexical vocals. Missing text is unknown, not proof of instrumental audio. No supplied word-boundary reference was established. Forced alignment using a known lyric can evaluate alignment mechanics only against an independent timing reference; it cannot validate whether ASR recovered the words.

## Pilot protocol to freeze before predictions

1. Resolve the CC-BY-NC project-use condition and repository annotation terms through publisher evidence. Do not infer unrestricted commercial permission from open download access. No user transcription or annotation task is required.
2. Pin the inspected commit and publisher records. Start with the smallest line-annotated recording, `8842c1f0-e261-4069-bd59-768bb9a3315c`, followed by `b11237b9-d45b-4b3a-a97b-ab7d198f927f` only if the first reference audit succeeds. First acquisition budget: **under 50 MB compressed audio plus under 2 MB selected text/metadata**, rather than 8.9 GB. Record full downloaded-file MD5 and local SHA-256; retain source URL and metadata hash.
3. Audit TextGrid duration, ordered boundaries, tier semantics, coverage and MBID links before inference. Compare audio edition/duration and provenance; matching endpoints alone does not establish alignment. Exclude mismatched or unresolved regions instead of adjusting references toward predictions.
4. Freeze up to six complete annotated lyric-line excerpts, each 10–90 seconds, selected deterministically across early/middle/late sections and at most two parent recordings. Retain full source-time mappings and clip hashes. Include two confidently annotated instrumental intervals only if their tier provenance is adequate; otherwise omit the negative stratum as unavailable. Each model input stays within current limits; do not send the full 45-minute recording through the 20-minute analyzer.
5. Cap initial decoded/derived workspace at **512 MiB**, one CPU worker, **3 GiB RSS**, **256 MiB available-memory floor**, and **30-minute total pilot deadline**. Sequential transcription initially; separation/semantic extras require a separate recorded budget. Runtime is unknown until measured. Whole 44.1 kHz stereo float decode can exceed this budget, so produce bounded excerpts directly from the preserved original.
6. Preserve original Arabic reference and score both minimally normalized original-script WER/CER and any explicitly predeclared secondary Arabic normalization separately. Do not tune normalization to improve observed scores. Mark unsupported repetition/word mapping unknown. Score language identification, transcription, vocal classification and line timing separately; no word-timing accuracy without independent word boundaries.
7. Group all excerpts/alternate performances by parent recording and repertoire family; retain performer/orchestra identities. This is a small development pilot with unknown model-training overlap. It cannot establish all-Arabic accuracy or a default promotion. Record failures and all eligible exclusions before comparing models.

**Readiness:** concrete lightweight audio route and budget identified; license applicability, repository annotation terms and performed-text/edition alignment are not yet resolved. No audio acquisition or Arabic singing accuracy claim follows from this research.

## SingStyle111 follow-up: multilingual singing, no Arabic

The [primary ISMIR paper record](https://zenodo.org/records/10265401) describes 111 songs, 224 style versions, eight singers and 12.8 hours of clean studio vocals in **English, Mandarin Chinese and Italian**. It contains no reported Arabic stratum. This is a useful potential isolated-singing benchmark, not validation on complete mixed songs or Arabic music.

The [publisher-hosted paper](https://www.cs.cmu.edu/~music/shuqid/SingStyle111__A_Multilingual_Singing_Dataset_With_Style_Transfer.pdf) describes manually segmented phrases, lyrics, phoneme/audio alignment and performance MIDI. The [authors' conference poster](https://ismir2023program.ismir.net/static/posters/25.pdf) explicitly describes multiple rounds of trained human annotation and shows word/phoneme alignment. Thus it is a candidate independent lyric/timing reference, rather than a text-only lyric collection. Actual annotation files, file-level provenance and exact word-interval availability were not obtained or verified; no timing metric can be run merely from the paper's description. Alternate style versions and recording redos require song/singer-family grouping.

### License and access boundary

The [Zenodo JSON metadata](https://zenodo.org/api/records/10265401) identifies the resource as a **conference paper**, licenses that paper CC-BY-4.0 and lists only `000091.pdf` (**796,942 bytes**, publisher MD5 `46ffe64b80f96ab48956f3eb98f7c892`). It is not an audio/annotation download record. **The paper's CC-BY license is not evidence that recordings, compositions, lyrics or annotations have that license.** The paper/poster describe research availability; a separate dataset-use license remains unverified.

The official [project page](https://www.shuqid.net/singstyle111) was reachable with HTTP 200 on 16 September 2026, but its returned page contained site navigation/footer and no discoverable dataset manifest, download link, audio/annotation license or byte sizes. No audio URL was guessed, and no third-party mirror was substituted. The page may be incomplete or dependent on content not returned; this review does not assert that the dataset is universally unavailable.

**Readiness result:** no verified small-subset download or concrete compressed byte budget currently exists from the inspected official endpoint. Do not mistake Zenodo's 796.9 kB paper for the dataset. Next useful action is to locate a current author-published dataset manifest and explicit recording/annotation terms; if unavailable, maintain this as a reference-readiness limitation. Contacting authors would be an external message and has not been done. A later first pilot should cap matched audio+annotation acquisition at 50 MB, choose complete phrases from each supported language before predictions, retain recording/song/singer groups, and score transcription and timing separately. That is a proposed cap, not a measured available package size.

### Narrow Arabic-alternative search outcome

No clearly licensed Arabic singing audio plus independently aligned lyric-reference alternative was established by this bounded search. [ArzEn-MultiGenre's primary data article](https://pmc.ncbi.nlm.nih.gov/articles/PMC11220861/) describes bilingual **text tables**: its alignment is Egyptian-Arabic-to-English translation alignment, not singing-audio timing. [Habibi's primary paper](https://aclanthology.org/2020.lrec-1.165/) describes a song-lyrics corpus, without a verified paired singing-audio/timing release for this task. Neither is substituted for ASR or lyric-alignment ground truth. Speech and recitation datasets would also answer different coverage questions and are not relabeled as singing.

This is a bounded readiness finding, not a claim that no suitable Arabic reference exists anywhere. Arab-Andalusian remains the concrete publisher-linked audio route identified above, with its noncommercial and annotation-alignment limitations still unresolved. No audio/model acquisition or inference occurred during this follow-up.
