# Arabic accompanied-singing reference screen

Date: 2026-10-08. Status: **metadata research only; no reference admitted**.

This bounded screen considered five dataset families through primary author,
publisher, university and project pages. It did not download music, lyric archives,
annotation assets or model data; create accounts; run project
code; or inspect customer media. It is not an exhaustive absence claim. The
research addresses PLAN.md's independent-reference requirement; it does not turn
repetition, text-only lyrics or traditional-form names into chorus truth.

The later authorized single-item inventory check attempted the public Archive
metadata URL and GitHub directory-metadata URL below once each through the web
tool. Both returned inaccessible-URL errors, without inventory content. No
fallback download or retry followed those inventory failures.

## Strongest exact item: CompMusic Arab-Andalusian

The author's corpus paper identifies recording MBID
`e22549ae-4a0c-43ef-87f4-e0f81ed49d58` as the performance of **qaim wa-nisf of
nawba al-istihlal**. MTG's own catalog associates it with **RTM Orchestra / RTM
1960s** and the Internet Archive item
`RTMOrchestra_RTM1960s_QaimWaNisfIstihlal`. This is a concrete recording-family
lead, not an audio-byte identity or a verified timed-reference pair.

Primary evidence:

- [MTG recording catalog](https://raw.githubusercontent.com/MTG/arab-andalusian-music/master/metadata-all-nawbas.csv), row with the exact MBID.
- [Author corpus paper](https://repositori-api.upf.edu/api/core/bitstreams/387b4475-c48e-443c-b435-4b63f6719a83/content), Figure 2 and sections 3.2-3.3.
- [Publisher-linked recording page](https://archive.org/details/RTMOrchestra_RTM1960s_QaimWaNisfIstihlal). Its landing page was inaccessible through this browsing tool; no audio was fetched.

The 2018 paper explicitly distinguishes textual line divisions from audio
alignment: lyrics were associated with recording sections, not aligned to the
recordings. Its lyrics were manually transcribed against listening and the
Chaachoo songbook. The later [official MTG repository](https://github.com/MTG/arab-andalusian-music)
advertises score/audio line segmentation and mizan-level score sections. That is
a useful later lead, but the exact item's line file, annotation author/method,
clock, coverage and revision were not established here. Repository directory
pages failed to load; no annotation contents were acquired.

The [Dunya documentation](https://dunya.compmusic.upf.edu/docs/andalusian.html)
describes recording metadata containing section start/end times. The native
concepts are nawba, mizan, tab and musical form. A sana is a sung poem. These do
not supply a justified verse/chorus translation or a second-chorus ordinal.

Edition matters: [audio release 1.0](https://zenodo.org/records/1291776) describes
164 recordings, while the project overview describes a differently scoped
338-recording corpus. [Lyrics release 2.0](https://zenodo.org/records/3337623)
extends the named nawba coverage and uses MBID-linked Arabic/transliteration
files. The exact MBID must be joined across pinned editions; counts are not
interchangeable. Its blank catalog LYRICS field is not proof of availability.

Rights remain **unresolved for this use and item**. Dunya lists Arab-Andalusian
audio and additional material as [open to token-bearing users](https://dunya.compmusic.upf.edu/developers/),
but access status does not resolve the separate recording, lyrics and annotation
licenses or commercial product-evaluation permission. The rendered Zenodo
license field did not expose a license value in this pass; the MTG README did
not establish one. No inference of public domain is made from recording age.

## Other screened families

| Family | Primary observation | Decision for this Arabic timing/chorus gate |
| --- | --- | --- |
| [ORD-CC32, Cairo Congress 1932](https://arxiv.org/pdf/2506.14503) / [publisher record](https://zenodo.org/records/15682346) | The author describes 333 tracks linked to a specific 18-CD restoration; metadata, maqam/rhythm/form tags, pitch features, and manually located tonic segments for a subset. Audio is explicitly omitted for property-rights reasons. | Genuine Arab musical reference lead, but the enumerated release does not provide timed lyrics or chorus labels. A tonic timestamp is not lyric timing. No acquisition proposed. |
| [DALI author repository](https://github.com/gabolsgabs/DALI) / [v2 record](https://zenodo.org/records/3576083) | Full-song lyrics have multiple time granularities. Alignment is machine-refined; the documented manually checked subset adjusts global offset/frame rate. The release is restricted and states non-commercial research terms. | No Arabic item was verified. Machine refinement or global correction is not independent manual line truth. Audio-version correspondence and permission would need item-level proof. |
| [MIR-MLPop](https://github.com/york135/MIRMLPop) | Author release 240223 identifies Mandarin, Taiwanese Hokkien and Cantonese, with named annotators and train/test splits. It excludes commercial usage. | Not an Arabic reference. Its time-aligned multilingual title does not establish Arabic coverage. |
| [MulJam / LyricWhiz](https://github.com/zhuole1025/LyricWhiz) / [author thesis](https://qmro.qmul.ac.uk/xmlui/bitstream/handle/123456789/112679/thesis_jhuang_final.pdf?isAllowed=y&sequence=2) | The author describes weakly supervised transcription and later refined human test lyrics. The documented v1 languages are English, French, Spanish, German, Italian and Russian. | No Arabic timed subset established. Training labels from Whisper/ChatGPT are not an independent test oracle for that pipeline. Human song-level text alone does not prove manual line boundaries. |

## One next qualification gate, before any inference

Target only MBID `e22549ae-4a0c-43ef-87f4-e0f81ed49d58`; do not silently replace
it with another performance or another dataset when a field is missing.

1. From publisher metadata/README and a fixed repository revision, establish
   whether that MBID has an audio-timed line annotation, rather than score
   measures or untimed textual line divisions. Record schema, units, annotator,
   production method, coverage and all missing intervals. Establish the license
   for each component and its applicability to private product evaluation.
2. Bind the annotation to the exact Archive recording edition/file, not just its
   title. Record publisher file identity and any trim, resampling, offset or
   restoration relationship. The catalog MBID and collection-level license are
   insufficient by themselves. Asset acquisition remains a separate authorized
   action, and was not performed in this screen.
3. Admission has two possible outcomes: a documented independent audio-timed
   reference suitable for a narrow Arabic vocal/lyric-boundary pilot, or an
   explicit blocked record. If only traditional section annotations exist, limit
   claims to those native labels. Do not reinterpret them as chorus occurrences.

Even a successful one-item admission would not close dialect diversity,
contemporary accompanied pop coverage, second-chorus recognition or artistic
transition acceptance. Training overlap is unknown for all screened candidates
relative to the currently installed pretrained models. A public old recording
or a dataset test split does not prove it was absent from model pretraining.
Freeze predictions before opening any admitted reference; retain unknown
coverage and recording-family overlap status. No model or accuracy result was
produced here.

## Bounded exact-item inventory outcome

- [Archive item metadata/inventory](https://archive.org/metadata/RTMOrchestra_RTM1960s_QaimWaNisfIstihlal): inaccessible through the browsing tool. No file name, byte count, publisher checksum or item license was retrieved.
- [MTG line-segmentation directory inventory](https://api.github.com/repos/MTG/arab-andalusian-music/contents/annotations/line-segmentation): inaccessible through the browsing tool. No matching MBID file, commit, timing row or annotation-specific license was retrieved.
- The successfully read catalog links the exact MBID to the Archive item. It has no audio checksum or timed annotation row for that association. The author-paper example establishes a score/recording association, not new audio line timing. Thus the exact recording/version/SHA-to-timing chain remains **unresolved**. This item is not ready for the numerical qualification gate; no alternate item was substituted.
