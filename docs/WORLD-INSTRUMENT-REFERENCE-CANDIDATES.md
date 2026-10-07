# World instrument reference pilot: source selection and acquisition

**Checked 16 September 2026 (local time).** Three small, openly downloadable Commons recordings were selected and their original compressed files acquired. All three match the publisher's exact byte count and SHA1. Header inspection identifies one stereo, 44,100 Hz Vorbis stream in each Ogg container, with the published duration. **No PCM was decoded, no excerpt rendered, and no model inference performed in this step.**

This creates a traceable starting point for the reference-first experiment proposed in [model readiness](WORLD-INSTRUMENT-MODEL-READINESS.md). It does not establish instrument-recognition accuracy. The references are publisher assertions, not independent expert annotations; single-instrument status and other instruments' absence have not been verified. Oud and ney still lack selected references in this pilot and remain unsupported by this evidence.

## Frozen selection

| Asserted positive class | Recording and publisher | Original bytes | Duration | Published audio license |
|---|---|---:|---:|---|
| Arabic qanun; spelling alias kanun | [ArabicQanunSample.ogg](https://commons.wikimedia.org/wiki/File:ArabicQanunSample.ogg), Ariel Qassis / Qanunji | 1,370,208 | 77.876984 s | [CC BY-SA 2.5 Generic](https://creativecommons.org/licenses/by-sa/2.5/) |
| Darbuka | [Darbuka.ogg](https://commons.wikimedia.org/wiki/File:Darbuka.ogg), Cassa342 | 253,362 | 16.636281 s | [CC BY-SA 4.0 International](https://creativecommons.org/licenses/by-sa/4.0/) |
| Riq; spelling alias riqq | [Riq demo.ogg](https://commons.wikimedia.org/wiki/File:Riq_demo.ogg), Derbake | 323,222 | 34.711474 s | [CC BY-SA 4.0 International](https://creativecommons.org/licenses/by-sa/4.0/) |

**Total: 1,946,792 bytes, about 1.86 MiB.** The protocol caps total original downloads at 16 MiB and selects only these three files. For each, the future excerpt is **[0, 10) seconds**, or source frames **[0, 441000)** at 44,100 Hz. Start is inclusive; end is exclusive. Selection was saved before acquisition and before any prediction, and does not move to find a favorable passage. A silent or ambiguous first excerpt must be reported as such rather than replaced after seeing results.

One recording per class is insufficient to estimate population accuracy, generalize across performers, distinguish Arabic from Turkish instrument construction, or establish performance in mixtures. Synonymous spellings are not independent evaluation classes. No expert absence or time-activity labels are supplied.

## Source editions and provenance

### Arabic qanun

The Hebrew description identifies an Arabic qanun sample. Commons attributes the work to Ariel Qassis and the original uploader Qanunji. The source is the uploader's own work, created 22 March 2007. Its transferred upload log records a Hebrew Wikipedia upload on 28 March 2007 at 09:54 with the same 1,370,208-byte size. Commons received the file on **19 November 2017 at 15:34:15 UTC**. The retained description revision is **1187189417**, dated 26 March 2026. The audio comments also name Ariel Qassis, ArabicQanunSample and qanunji. [Pinned description and original upload log](https://commons.wikimedia.org/w/index.php?title=File:ArabicQanunSample.ogg&oldid=1187189417).

The [official original](https://upload.wikimedia.org/wikipedia/commons/4/49/ArabicQanunSample.ogg) is unchanged locally. No separate upstream composition is identified in the inspected description; this is not a claim of an exhaustive rights investigation. Musical keys or modes in categories are not adopted as annotated ground truth.

### Darbuka

The author describes their aluminum darbuka from Egypt and declares own work. The source creation and Commons upload date is **18 January 2020**, with the upload at **14:02:23 UTC**. The retained description revision is **1048719859**, dated 25 June 2025. No upstream derivative is linked in the inspected description. [Pinned source and attribution](https://commons.wikimedia.org/w/index.php?title=File:Darbuka.ogg&oldid=1048719859), [official original](https://upload.wikimedia.org/wikipedia/commons/e/ed/Darbuka.ogg).

This is a direct publisher instrument assertion, stronger for this purpose than a rhythm-name category. It still provides no independent guarantee about all sounds in every second of the recording.

### Riq

The Spanish description identifies the sound of an Egyptian riq and declares own work by Derbake. The creation and upload date is **23 February 2020**, with the upload at **19:08:25 UTC**. The retained description revision is **1008340694**, dated 11 March 2025. [Pinned source and attribution](https://commons.wikimedia.org/w/index.php?title=File:Riq_demo.ogg&oldid=1008340694), [official original](https://upload.wikimedia.org/wikipedia/commons/d/db/Riq_demo.ogg).

The publisher's container metadata includes an M4A brand, FFmpeg encoder fields, and an inherited handler tag referring to an IsoMedia file produced by Google. This suggests a conversion history; no upstream original recording or video is linked. The uncertainty is preserved without inventing another author, recording source or infringement claim.

## Checked but not selected

| Lead | Reason it does not enter this three-file pilot |
|---|---|
| [Oud open Strings.ogg](https://commons.wikimedia.org/wiki/File:Oud_open_Strings.ogg) | Description says original WAV under a `.mid` filename, followed by Ogg FLAC/Vorbis conversions. Acoustic recording versus rendered note source was not verified. Five-second open strings also provide narrow coverage. |
| [OUD.ogg](https://commons.wikimedia.org/wiki/File:OUD.ogg) | Description identifies an excerpt of *Hobb Eih* by Baligh Hamdi. The uploader's recording license does not itself resolve separate composition terms. |
| Commons Andy R. Jordan oud leads | Search results found commissioned-work titles, but the underlying provenance and terms were not sufficiently inspected in this bounded pass. |
| [TurkishKanunSample.ogg](https://commons.wikimedia.org/wiki/File:TurkishKanunSample.ogg) | Related recording from the same uploader as the selected qanun sample; it would not add an independent source group. |
| Kanun music and singing / ensemble opening music | Mixtures do not satisfy this pilot's intended single-instrument reference search. |
| Ney/nay Commons audio searches | Results checked included word pronunciations and ensemble material; no sufficiently documented solo ney source was selected. This is a bounded search result, not a claim that none exists. |
| Sparsely described Derbake clips and Arabic rhythm-pattern files | Weak descriptions or a rhythm label alone do not establish the required instrument identity. |

No login-required Freesound, HamNava or PCID acquisition was repeated. No new dependency or model weights were downloaded.

## Reproducible local record

The acquisition script is [fetch_world_instrument_pilot.py](../scripts/fetch_world_instrument_pilot.py). It pins the retained Commons API payload by SHA256, validates asset size/SHA1 and description revision against that payload, freezes excerpt intervals, and then issues normal HTTPS requests to the official originals. Redirects, unexpected content type/length, changed file hashes, unexpected stream layouts, or duration discrepancies fail that file. Partial files and failure records are retained. Requests have socket and wall-clock limits; existing originals are verified without downloading again. The earlier Riq HEAD request received HTTP 429; the later ordinary direct GET succeeded without changing endpoints or bypassing a restriction.

Records under `benchmarks/world-instrument-pilot/`:

- `metadata/review-a2a589b3bb794a7b92d3485abe12f915/`: retained API response, HEAD results and source-query provenance.
- `frozen-selection.json`: file editions, author/license metadata, unknown-label semantics and fixed excerpt intervals; SHA256 **b1ee91a5af7ec4694f53edf9ecafe0422d34e15c19b1bb29b6dbeeddcd90d010**.
- `acquisition-20260915T233208402189Z/results.json`: **3/3 verified**, actual transfer 1,946,792 bytes; HTTP headers, hashes and ffprobe results in the accompanying per-file records.
- `originals/`: verified unchanged compressed audio. `ATTRIBUTION.md` preserves human-readable credits and terms.

| Local original | Local SHA256 |
|---|---|
| `originals/arabic-qanun.ogg` | `1000750f6f6c286730d1070da4e070a14145ce352fe25bf74036e18c527b1233` |
| `originals/darbuka.ogg` | `5a0b90063bb8706424286f0d17147c902d3965fb112540ab6556a3d403808c03` |
| `originals/riq.ogg` | `9e1fb5e224e14ccf54f143e943eb31faf5e2de0ca9d82b0a95e195ed3597ccd9` |

The listed CC BY-SA terms permit sharing/adaptation subject to their attribution and other license conditions, including identifying changes and applicable share-alike terms when distributing adaptations. Retain the actual license versions; a future excerpt must record the crop/resampling changes. An audio license does not automatically determine a model's license or establish unrelated rights. [CC BY-SA 2.5 terms](https://creativecommons.org/licenses/by-sa/2.5/), [CC BY-SA 4.0 terms](https://creativecommons.org/licenses/by-sa/4.0/).

**Next evidence-producing action:** when the coordinated compute slot is free, freeze candidate text descriptions and comparison labels before running the three fixed excerpts. Report raw similarities and ranks as exploratory observations, together with latency/memory and silence/ambiguity findings. Do not label scores calibrated probabilities, treat unlabelled instruments as absent, change defaults, or promote Arabic/world recognition on three publisher-labelled samples.
