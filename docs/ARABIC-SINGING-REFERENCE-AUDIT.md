# Arabic singing reference audit

Research checkpoint: 7 October 2026. **No audio was downloaded, no inference ran, and no source modules changed.** This review extends [ARABIC-EVALUATION-READINESS.md](ARABIC-EVALUATION-READINESS.md); it does not repeat its Arab-Andalusian, Habibi, ArzEn or SingStyle111 acquisition investigations.

## Decision

A new, small candidate pairs an explicitly licensed Arabic choir recording with original-script timed subtitles. It is worth a bounded reference audit. It is **not yet an independently validated lyric/timing benchmark**, and this review does not authorize acquisition. No newly inspected resource establishes a ready benchmark across Arabic dialects, solo/multiple singers, pop, tarab, rap and other styles. This is the result of a bounded primary-source search, not a claim that the entire internet has been scraped or that no such resource can exist.

## Candidate A: Lebanese children’s choir anthem

### Recording identity and access

The [Commons file description, revision 1092754631](https://commons.wikimedia.org/w/index.php?title=File:256277_the_sound_side_kids-chorus-singing-lebanese-national-anthem.ogg&oldid=1092754631) exposes a downloadable Ogg Vorbis recording: **50 seconds, 876,765 bytes**, publisher SHA-1 `08de5413566bcaa1d8156ed22d20079844ec24c1`, imported on 23 September 2024. It declares **CC0 1.0** for the file. The original-media link on that description is the candidate route; no audio body was requested. These are publisher metadata, not local byte verification.

The [original Freesound uploader](https://freesound.org/people/The_Sound_Side/sounds/256277/) independently declares CC0 and describes a November 2014 children’s choir performance, mixer-board audio combined with a hanging microphone’s stereo reverb. Its original AIFF is **50.000 seconds, 48 kHz, stereo, 24 bit, approximately 13.8 MB** and requires login. The Commons conversion is the smaller route. Byte/timeline equivalence to the AIFF has not been measured; do not substitute one edition for the other silently.

### Original-script reference and timing provenance

The [Arabic SRT, revision 928217968](https://commons.wikimedia.org/w/index.php?title=TimedText:256277_the_sound_side_kids-chorus-singing-lebanese-national-anthem.ogg.ar.srt&oldid=928217968) contains Arabic script with diacritics and **seven cues**. It repeats the opening line and separates the last two short phrases. Its page footer links **CC BY-SA 4.0**, independently of the audio’s CC0 label. Preserve subtitle attribution, revision and license separately; do not label the subtitle CC0.

| Cue | Source start (s) | Source end (s) |
|---|---:|---:|
| 1 | 17.079 | 22.493 |
| 2 | 23.823 | 28.988 |
| 3 | 30.263 | 34.207 |
| 4 | 34.291 | 38.772 |
| 5 | 38.856 | 42.949 |
| 6 | 43.033 | 45.116 |
| 7 | 45.200 | 46.383 |

The [subtitle revision history](https://commons.wikimedia.org/w/index.php?action=history&title=TimedText:256277_the_sound_side_kids-chorus-singing-lebanese-national-anthem.ogg.ar.srt) lists a **680-byte** creation by **FunLater**, 23 September 2024 at 18:09, described as adding MSA subtitles. A contributor edit is not evidence that every word/timestamp was independently checked. Human versus automatic timing method, reviewer agreement, uncertainty and completeness remain **unknown**. These are subtitle cues, not word-boundary truth. Unsubtitled audio before 17.079 s and after 46.383 s is unknown content, not an instrumental reference.

### Rights layers

1. **Recording:** the original uploader and Commons both expressly mark it CC0. The [CC0 deed](https://creativecommons.org/publicdomain/zero/1.0/) permits copying and transformation of the affirmer’s rights, while leaving rights held by other people unaffected. No unrestricted worldwide rights guarantee follows from an upload tag.
2. **Reference annotations:** the subtitle page’s license links to [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), which permits adaptation with attribution, change indication and ShareAlike conditions. Keep any adapted reference table under its applicable license. This does not license the app’s unrelated source code.
3. **Underlying words/music:** the [Lebanese Army’s authorship account](https://www.lebarmy.gov.lb/ar/node/71593) identifies Rashid Nakhle’s words and Wadih Sabra’s music in 1927. Its [biographical account](https://www.lebarmy.gov.lb/ar/content/%D8%B1%D8%B4%D9%8A%D8%AF-%D9%86%D8%AE%D9%84%D8%A9-%D9%88%D9%88%D8%AF%D9%8A%D8%B9-%D8%B5%D8%A8%D8%B1%D8%A7) records their deaths in **1939** and **1952**. [Lebanese Law 75/1999, Articles 49–50, in WIPO Lex](https://www.wipo.int/wipolex/en/legislation/details/2786) provides life plus 50 years for economic rights, including joint authorship measured from the last author’s death. **Inference:** the identified original composition/words exceed that Lebanese economic term by the end of 2002. This is not a publisher’s separate waiver, a worldwide clearance, or identification of any later arrangement. Article 53 separately preserves moral rights.

**Acquisition decision remains pending:** exact arrangement identity/other rights and reference provenance have not been closed. The official UAE law PDF route returned HTTP 403; it was not retried through a workaround. No claim about current UAE territorial applicability is made from an inaccessible text. Do not rely on a private-use exception for this app-development project.

### Recording family and evaluation limits

| Field | Evidence / status |
|---|---|
| Family | One November 2014 choir recording; Commons and Freesound versions belong to the same family |
| Singers | Children’s choir; individual identities/count/demographics unavailable |
| Language/dialect | Arabic original script; subtitle contributor calls it MSA; no independently audited dialect label |
| Style | Choral national anthem; no claim of pop/tarab/rap or dialect coverage |
| Source edition | Commons Ogg, with SRT named for that exact file; equivalence to original AIFF unverified |
| Split | No publisher train/development/test split; at most one project evaluation family |
| Project holdout | Not used for DJAI training or model selection during this audit; predictions absent |
| Upstream overlap | Unknown for Whisper/other pretrained models; a new project holdout does not establish model-training independence |
| Truth available | Printed Arabic cue text and line times; performed-word completeness and timing accuracy unverified |

## Other newly inspected leads

| Primary resource | What it actually supplies | Why it cannot close this Arabic singing gate |
|---|---|---|
| [Ismode’s Arabic Singing field recording](https://freesound.org/people/Ismode/sounds/853180/) | CC0, **26.670 s**, approximately **4.5 MB**, 44.1 kHz stereo 16-bit WAV. May 2026 Barcelona recording; named singer Salma performs a Syrian/Palestinian traditional song with another voice the uploader believes is Hindi. | No performed Arabic transcript, timing or independent language verification; login download. Useful future overlap/field-recording stratum, not lexical truth. One recording family; splits/training overlap unknown. |
| [Tarab author dataset](https://huggingface.co/datasets/drelhaj/Tarab) and [2026 paper](https://arxiv.org/abs/2603.16601) | Creative **text**: approximately 2.56 million verses/13.5 million tokens, song/poem metadata. Card declares CC BY 4.0; 70/15/15 work-level splits by `art_id`, stratified by type/origin. | No released audio or line/word clock in the inspected schema. Auxiliary web-derived genre/dialect labels explicitly weak supervision. Dataset split prevents same-work text leakage within Tarab, not overlap with pretrained ASR. No audio budget applies. |
| [SADSLyC paper](https://aclanthology.org/2025.wacl-1.4.pdf) and [author repository](https://github.com/SalwaAlahmari/SADSLyC_Corpus) | **1,892 songs, 31,358 text verses**, Najdi/Hijazi/Janoubi/Shamali/Shargawi; title, writer, dialect and verse identifiers. Repository displays MIT license; paper describes academic/research use. | No paired recorded performance or audio timestamps identified. Labeling centers on writers; dialect overlap acknowledged. Exact audio-family split is unavailable. Repository terms cannot grant third-party commercial song/audio rights. |
| [Egyptian Songs uploader dataset](https://huggingface.co/datasets/fr3on/egyptian-songs) | **3,063 Arabic-English text lines, 280 songs, 35 albums, 1983–2021**, approximately **275 kB**. Song/album/year IDs, automatically classified line types/themes. | No audio or timestamps in schema. CC BY 4.0 label conflicts with card’s explicit research/education/noncommercial-only statement and copyrighted-original warning; permissive project-use condition unresolved. No independent chorus/audio truth. |
| [MIR-MLPop official repository](https://github.com/york135/MIRMLPop) | Mandarin, Taiwanese Hokkien, Cantonese annotation/audio acquisition code; 30 songs per language, first 20 train/last 10 test. Explicit noncommercial/academic use. | **No Arabic stratum**. Fine-tuned Whisper evaluation is not the project’s own independent holdout. |
| [MAVL official repository](https://github.com/k1064190/MAVL) | English/Spanish/French/Korean/Japanese animated-song metadata, line clocks, compact lyric representations and media URLs. | **No Arabic stratum**, no directly released full lyrics/audio; noncommercial annotation terms expressly do not grant rights in linked media/lyrics. OpenReview browser verification was not bypassed; author repository was independently public. |
| [Tadabur author repository](https://github.com/fherran/tadabur) | **1,400+ hours, 600+ reciters**, Qur’anic text/audio, automatic word timestamps, CC BY-NC 4.0. | **Recitation**, not a song benchmark; automatic timestamps are not independent timing truth. Published scale does not solve the missing singing stratum. |
| [EveryAyah curator card](https://huggingface.co/datasets/tarteel-ai/everyayah/blob/main/README.md) | Qur’anic recitation clips, Arabic text/reciter/duration; card CC BY 4.0; train/test/validation **187,785/23,473/23,474** rows. | **Recitation**, not Arabic song truth; no independent word timestamps in the inspected fields. Do not relabel it singing merely because the delivery is melodic. |
| [Shaip’s own singing catalog](https://www.shaip.com/offerings/singing-audio-dataset/) | Advertises an Arabic singing category and tailored licensing. | No inspected file manifest, size, original-script timed reference, recording-family splits or executed license. Its Arabic catalog link resolved to an unrelated clinical-text page. Commercial lead only; no purchase/contact authorized or performed. |

JukeBox’s [author paper](https://arxiv.org/abs/2008.03507) concerns singer identity, gender and language recognition; these labels are not lyric/word-timing truth. The [2016 singing language-identification paper](https://www.isca-archive.org/interspeech_2016/kruspe16b_interspeech.pdf) mentioning Arabic reports language recognition and automatic alignment, not a newly verified licensed Arabic reference release. Neither was promoted to an acquisition candidate.

## Next bounded protocol, conditional on rights and resources

1. Close the remaining candidate-A rights/reference-use decision from published evidence, preserving separate audio, composition/arrangement and annotation layers. No user listening/transcription task is required.
2. If cleared, acquire only the exact Commons Ogg and pinned SRT plus necessary metadata, **at most 2 MiB total**; fail on excessive/unknown transfer size, redirects outside the documented source, or changed publisher identity. Hash retained bytes locally and preserve the immutable publisher pages/license attribution. Do not fetch the 13.8 MB AIFF or an anthology.
3. Validate the SRT before predictions: valid UTF-8/Arabic, seven ordered nonoverlapping cues, all within actual audio duration, revision/content hash, and no inferred word times. Preserve the entire 50-second source; any excerpt retains exact source-clock offset.
4. Establish whether the reference is performed text and whether times are independent human references. Without that evidence, report it as an **unverified subtitle probe**; do not present WER/CER or timing errors as accepted accuracy. Do not generate a reference with the model being evaluated or adjust cues to match its predictions.
5. Freeze one recording family as project evaluation-only. Retain repetitions/diacritics in original script; preregister any normalization separately. Unknown upstream overlap stays unknown. Multiple cues do not become seven independent songs or singers.
6. Run only after the shared heavy-job slot and memory guard allow it. Apply existing supervised budgets; no optional separation/model installation/API call follows automatically. This document contributes reference-discovery evidence, not model accuracy or release acceptance.

## Search boundary and retained gap

The bounded search covered Arabic singing/transcription/aligned-lyric/CC-license queries; official dataset cards, author repositories/papers, Freesound uploader declarations, Commons file/subtitle revisions and official legal/author evidence. Secondary search snippets were leads only. No commercial lyric/media scraping, authenticated service access, audio acquisition or outreach was performed.

The concrete missing asset is a rights-resolved, recording-family-separated **Arabic performed-lyrics reference with independently reviewed original script and timing**, spanning the target dialect/style/singer conditions. Candidate A may support a small choir probe after its audit. It cannot establish the broad engine target. The existing Arab-Andalusian candidate remains separately blocked on its recorded conditions; speech, recitation, text corpora and model-generated alignment do not close either gate.
