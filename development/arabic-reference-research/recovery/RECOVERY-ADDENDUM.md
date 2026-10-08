# Arabic line-annotation metadata recovery

Status: **metadata chain recovered; no timed reference admitted**. This adds exact item metadata to the existing research. It does not discover a new corpus or change the three frozen research files.

## Revision and annotation provenance

On 2026-10-08, the official GitHub API resolved `master` to **7cd85192bec35b1bd319e0de9967f2073fbdd3ad**, the same revision already cited in the structure-reference research. The tree was not truncated. The [author's line-segmentation guide](https://github.com/MTG/arab-andalusian-music/blob/7cd85192bec35b1bd319e0de9967f2073fbdd3ad/annotations/line-segmentation/README.md) documents nine TextGrid tiers. It attributes the Muassa'/Mahzuz/Insiraf section tier to Amin Chachoo and the other tiers to MTG. The remaining tiers cover vocal/instrumental regions, sanaa numbering, verses and half-verses, lyrics, and melodic structure at two levels.

This establishes documented attribution and format. Individual timing annotators, annotation procedure, independent review, timing uncertainty, actual tier contents, complete coverage and interval endpoints were not verified. No TextGrid, full lyric CSV, score or audio asset was read. The documented labels do not establish pop chorus or second-chorus truth.

## Exact item chain

The [fixed recording catalog](https://github.com/MTG/arab-andalusian-music/blob/7cd85192bec35b1bd319e0de9967f2073fbdd3ad/metadata-all-nawbas.csv) contains one row for each of the five TextGrid filenames. Official Internet Archive metadata then identifies these original MP3 editions:

| Annotated recording MBID | Catalog archive item | Original filename | Declared seconds |
| --- | --- | --- | ---: |
| 7448d9c2-5261-4e70-bd98-6ed8416f908f | [Tetouan Conservatory, Festival 1985, Bassit Maya](https://archive.org/details/OrchestraOfTheTetouanConservatory_Festival1985_BassitMaya) | BassitMaya85.mp3 | 4440.04 |
| 8842c1f0-e261-4069-bd59-768bb9a3315c | [Brihi Orchestra, RTM 1960s, Darj Maya](https://archive.org/details/BrihiOrchestra_RTM1960s_DarjMaya) | DarjMaya_Fes.mp3 | 2749.33 |
| a451a7fc-c53f-462a-b3fc-4377bb588105 | [Brihi Orchestra, RTM 1960s, Btayhi Maya](https://archive.org/details/BrihiOrchestra_RTM1960s_BtayhiMaya) | BtayhiMaya_Fes.mp3 | 3218.5 |
| b11237b9-d45b-4b3a-a97b-ab7d198f927f | [Tetouan Conservatory, RTM 1960s, Quddam Maya](https://archive.org/details/OrchestraOfTheTetouanConservatory_RTM1960s_QuddamMaya) | QuddamMaya.mp3 | 2835.43 |
| f7bcb9af-6abb-4192-ae3d-37fa811034ce | [RTM Orchestra, RTM 1960s, Quddam Maya](https://archive.org/details/RTMOrchestra_RTM1960s_QuddamMaya) | QouddamMaya_Rabat.mp3 | 3294.17 |

The JSON records declared file sizes, MD5/SHA1 checksums, annotation Git blob identities and observed metadata-buffer SHA256s. These are publisher declarations; local asset SHA256 and decoded frame clocks remain unknown. Every item also has a derivative Ogg with a different declared duration. Edition timing cannot be transferred between those files.

The deterministic first metadata lead is **7448d9c2-5261-4e70-bd98-6ed8416f908f**. Its annotation path and catalog link are now concrete. This qualifies an item to investigate, not its timing or engine execution. The previous **e22549ae-4a0c-43ef-87f4-e0f81ed49d58** remains in the catalog but is absent from the five TextGrid paths; no timing qualification is transferred to it.

## Component rights and remaining admission limits

The official [audio corpus v1.0 record](https://zenodo.org/records/1291776) declares **CC BY-NC 4.0** for its release containing MP3 recordings, score transcriptions, descriptors and metadata. The [lyrics v2.0 record](https://zenodo.org/records/3337623) also declares **CC BY-NC 4.0** and links corresponding corpus/Internet Archive recordings. Neither downloaded archive was inspected, so exact IA-file membership and byte equality to that release remain unverified. All five observed IA item metadata responses lack `licenseurl` and `rights` fields. GitHub declares no repository license, and the complete tree contains no license/COPYING path. The line-annotation component's terms are therefore still unresolved; the audio or lyrics release license is not assigned to it by inference.

Missing rights metadata is not asserted here as an absolute ban on routine private exploratory analysis. Commercial corpus reuse or redistribution beyond the observed noncommercial release terms is not established. There is no private analysis, asset acquisition or model execution in this recovery.

The main gold-reference blockers remain independent timing/end qualification, exact encoded and decoded edition alignment, coverage and ontology. Training overlap is unknown. All five declared recording durations exceed the current native-clock helper's 1200-second bound, so this metadata recovery also does not establish whole-recording execution fit. It supplies no Arabic accuracy, chorus accuracy or artistic acceptance evidence.

## Recovery evidence

The official `gh api` route recovered only small author documentation, catalog metadata and tree entries. The web tool could not open the exact IA/Zenodo metadata endpoints; bounded standard-library HTTPS metadata reads succeeded. No account, access restriction bypass or asset download was used. The JSON distinguishes fixed Git blob identities from exact observed API response hashes; API buffers can change even when their extracted license and file declarations agree.
