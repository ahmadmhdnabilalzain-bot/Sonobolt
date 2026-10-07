# Owned real-voice fixture for automatic analysis

Reviewed 7 October 2026. **Select the unchanged full PJS `pjs100_song.wav` for
the next real sound/lyrics/notes execution gate.** It is a human singing recording
with publisher score/text provenance and separate manual phoneme labels. No
new media, excerpt, resampling, inference or source change was made here.

## Exact selected audio

`C:/Users/Opera/Projects/DJAI/benchmarks/pjs-pilot/original/PJS_corpus_ver1.1/pjs100/pjs100_song.wav`

| Field | Verified value |
| --- | --- |
| Source edition / recording group | PJS corpus ver1.1 / `pjs100` |
| File bytes | 1,599,172 |
| SHA-256 | `55c285f8d8f0e6113ab20e66a1e1e5981785df2bf282cea132834672bcf3cffa` |
| RIFF format | PCM, 24-bit, mono, 48,000 Hz, block alignment 3 |
| Audio data bytes / frames | 1,595,076 / 531,692 |
| Original interval | `[0, 531692)` frames, `[0, 11.076916666666667)` seconds |
| Changes for this proposal | None; use the full original bytes |

Current file hashing matches the existing reference/protocol identity. RIFF
chunk inspection independently confirmed frame count, rate, channels and duration
without decoding or importing project code. The acquisition receipt binds the
publisher's ver1.1 archive, SHA-256
`683c00253ee35a62d50de0375bb9d8e003a74338d4ce3495ac3f7ad096abc1ca`.
This proposal does not require copying the 275 MB archive.

### Bounded selection rationale

The preexisting frozen six-ID PJS selection includes singing durations
22.1538, 20, 16, 14, 11.0769 and 12 seconds. `pjs100` is its shortest full
lexical singing recording. This is a practical selection from an already used
development cohort, not a new held-out sample or a claim about every owned file.

The eight prepared Jam-ALT excerpts were also inspected. The only one in the
requested 5–20-second range is `de-line-000`, 5.73 seconds / 366,800 bytes, but
its reference consists of vocables and is explicitly ineligible for language-ID
scoring. It is smaller but does not provide the lexical reference needed here.
Do not concatenate shorter excerpts or fabricate a spoken/sung fixture.

## Matched reference files

Paths below are relative to `C:/Users/Opera/Projects/DJAI/benchmarks/pjs-pilot/`.

| File | Bytes | SHA-256 | Meaning |
| --- | ---: | --- | --- |
| `original/PJS_corpus_ver1.1/pjs100/pjs100.musicxml` | 28634 | `d07ed580506f1f212985a10e7a0c81c3ca3fc0f647f6cd0c81dff0a6be647ee1` | Publisher composed score and kana syllables |
| `original/PJS_corpus_ver1.1/pjs100/pjs100.mid` | 419 | `e30c993731dceaa0107394853dc37e8a83bec9a6c7e2550fc70502edfb5f37f8` | Publisher nominal score MIDI |
| `original/PJS_corpus_ver1.1/pjs100/pjs100.txt` | 117 | `678567d08ef232c8fc701a93781c51881cc3d4c0b4ab9b6a4962251706a130b3` | Publisher score metadata: G major, BPM 130 |
| `original/PJS_corpus_ver1.1/pjs100/pjs100.lab` | 1769 | `f00d0e9a27e2c217d6b55eb37c97c8c840e7824a1775aab82e3b5761438eab69` | Original HTK phoneme labels |
| `corrected/pjs100.lab` | 1662 | `3130e374be85fd0286834881898b0cfd94f949ca4fe0fe56ef14a4b5600b86bb` | Separate human relabel of the same singing recording |
| `text-reference.json` | 17837 | `7329ae834f3bf55940de96473412f30f8f161cfcb6d4e1a0289143a2f942ccc7` | Lookup `items[id=pjs100]` for original-script sentence, reading, provenance and matched audio hashes |
| `reference-audit.json` | 26822 | `677cd69f05e0690871ca189b7761ba27b17322ea8e6c2e884837693dd9102f44` | Edition/group mapping, phoneme geometry and correction provenance |
| `original-text/balance_sentences.txt` | 39482 | `1ed75aba2a0d3548f548ee4a8afd00cfd4cff37de5620424112f745d9e4e31a6` | Source sentence 100 in original Japanese script |
| `original-text/sentence_id_wikipedia_urls.txt` | 12740 | `53140350358e94858fdb7c6f6089812d0ba28ecf1b3414e550180101acfefd5e` | Original Wikipedia attribution and modification note |

The source sentence begins with the Japanese name for Early and describes an
army retreat; retain the exact Japanese string from the lookup rather than
translating, romanizing or replacing it with model output. Its original Wikipedia
entry and modification note are retained in the source URL table. Source-text
files are pinned to publisher commit
`22923912010c358a4a044702e78b343f3ba8123f`.

Current static MusicXML parsing found 47 pitched note nodes, five rests,
divisions 4 and nominal tempo 130. These are **score descriptors**, not measured
pitch accuracy, performance onsets or a required model note count.

The manual label file is pinned to UtaUtaUtau's
`pjs-manual-labels` commit `cc08bead6bf2b06e88608a8ece12555bcc720ec9`.
It has 82 phoneme intervals with HTK 100 ns units. Its first `pau` extends to
2.279365 seconds; the last interval ends at 11.0759848 seconds, approximately
0.000931867 seconds before the recording ends. The original file has 83
intervals and ends approximately 6.333 microseconds beyond the sample endpoint.
Keep the two label editions separate. Neither file is a word-timestamp reference.

## Separate rights and copy notices

1. **PJS recording, score/MIDI and original labels:** Junya Koguchi and Shinnosuke
   Takamichi, PJS corpus ver1.1, **CC BY-SA 4.0**. The
   [publisher page](https://sites.google.com/site/shinnosuketakamichi/research-topics/pjs_corpus)
   explicitly covers all corpus data and identifies the human speaking/singing
   recordings and composed songs. Carry the retained
   `original/PJS_corpus_ver1.1/README.md` (2358 bytes, SHA-256
   `97ae7aa710f64565e90a3be5eaaab0cfb57912d655a37455743220cca01f0345`)
   and source/license attribution with the audio copy. No audio changes were made.
2. **Corrected phoneme labels:** UtaUtaUtau, *PJS Manual Labels*, **CC BY-SA 4.0**,
   declared in its [pinned README](https://raw.githubusercontent.com/UtaUtaUtau/pjs-manual-labels/cc08bead6bf2b06e88608a8ece12555bcc720ec9/README.md).
   Carry `corrected/README.md` (853 bytes, SHA-256
   `439c245cfb748015971320a43eacf3ed547203aabbe7a539928f649d1b1be76d`)
   and `corrected/LICENSE` (20137 bytes, SHA-256
   `49dc0e7be93485c6ee569afde51bad48ded77991a6967c88a5c9ddb5b02c51de`).
   The manual correction is a separate edition, not newly authored by DJAI.
3. **Source sentences:** Voice Statistics / Wikipedia-derived sentence metadata,
   CC BY-SA 4.0 as linked by the [text publisher](https://voice-statistics.github.io/).
   Keep the sentence-source and modification table, publisher inventory and
   the actual source-text files. This is text provenance: it does **not** permit
   redistribution of the separate Voice Actress Corpus audio, whose own terms
   restrict it. The selected audio is the independently released PJS recording.

For the authorized unchanged private evaluation copy, preserve creator/title,
source links, edition and [CC BY-SA 4.0 license](https://creativecommons.org/licenses/by-sa/4.0/)
information. Indicate any later preparation changes and retain the applicable
ShareAlike terms for adapted media/reference material. Do not imply endorsement.
This notice concerns these assets, not the unrelated application source.

## Gate interpretation and limits

- Run the actual automatic route on the full original waveform. Freeze source,
  references, selected models, executable/code identities and whole-job limits
  before predictions. Preserve all branch receipts and uncertainty.
- Do not set a supplied-human-voice flag, force ASR, bypass voice/sound gating,
  lower thresholds, feed the Japanese reference as an inference hint, or supply
  reference pitch/notes to manufacture a successful branch. A natural abstention
  is a recorded outcome and cannot count as completed lyrics coverage.
- Sound tags, detected language, transcript and notes can establish real branch
  execution and retained evidence. A transcript/CER comparison to the source
  sentence is descriptive development evidence: omissions/repetitions in the
  actual sung performance have not been independently audited. Word timing has
  no independent reference. Pitch/notes are not waveform-aligned ground truth.
- This recording and the other five PJS pairs were used in earlier development
  evaluations. One sentence/one singer cannot establish unseen, multilingual,
  Arabic, accompanied-music or genre accuracy. Model training overlap remains
  unknown for the selected encoders/ASR/note models.

Optional matched speech control, if a separate later gate needs it:
`C:/Users/Opera/Projects/DJAI/benchmarks/pjs-pilot/original/PJS_corpus_ver1.1/pjs100/pjs100_speech.wav`,
924606 bytes, 308160 frames at 48 kHz mono, 6.42 seconds, SHA-256
`9531a60104dac5de2bdecd03f518dd2a6a600eaeb74f539eec5e9262ad9a2920`.
It is the same sentence/speaker family, not an independent recording-group
replicate. Singing phoneme labels do not apply to its speech timeline.
