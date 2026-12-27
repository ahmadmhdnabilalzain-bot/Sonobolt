# Open test data we can legally use commercially (3 Dec 2026)

Status: **research plus a fetch tool; nothing downloaded into the repo.** Does not edit the ledger or checklist.
Companion to `docs/analysis/INDUSTRY-AND-DATASETS.md` (PR #345). Owner's rule: no hand labels, no buying audio, no emailing
dataset authors; "search the internet and github and find a way to build it".
Not legal advice: licence readings are plain readings of the quoted text and need counsel before shipped use.

## 0. Result in one paragraph

**No open dataset gives real DJ-style music (EDM, hip-hop, pop, Arabic) with audio and labels both under a commercial-safe
licence.** What does exist, all CC BY 4.0 for audio and labels together: one synthetic set with exact tempo-change, key-change,
beat/downbeat and section labels (AAM), real recordings with click-exact beats and assigned key (GuitarSet), drum recordings with
click tempo across hip-hop/funk/rock styles (Groove, E-GMD), loops with BPM/key/genre (Freesound loops, per-file filter), and
13 songs with word timing (JamendoLyrics). The way to build the rest is to **render our own audio from MIDI** with an MIT soundfont
(labels exact by construction), section 5.

## 1. How this was checked

Network: reachable `zenodo.org` (API and files), `huggingface.co` (API, raw README, small files; LFS file hosts blocked),
`raw.githubusercontent.com`, `arxiv.org`, `storage.googleapis.com`, `pypi.org`, `essentia.upf.edu`. **Blocked (proxy 403 or no
connection):** colinraffel.com (Lakh), magenta.tensorflow.org, freesound.org, archive.org, freemusicarchive.org and the FMA host
os.unil.cloud.switch.ch, jamendo.com, mtg.github.io, ccmixter.org, musicbrainz.org / acousticbrainz.org / data.metabrainz.org,
mutopiaproject.org, musopen.org, opengoldbergvariations.org, isophonics.net, mtg.upf.edu, beatport.com, kaggle.com, dagshub.com,
github.com HTML pages. Firecrawl credits were spent.

Tags: **READ** = licence text read at the source (Zenodo record API, a LICENSE file, a dataset README, a file inside the
official zip). **NOT VERIFIED** = a host was blocked or the page states nothing. Zenodo's `license.id` is the uploader's field for
the record's own files; it does **not** clear third-party audio inside a record (flagged where it matters). Four helper agents read
sources in parallel; I re-fetched the Zenodo file lists and checksums used in the tool and downloaded and checksum-verified one
file (Groove MIDI-only zip) end to end.

## 2. Verified table: usable (audio and labels both permissive)

| Dataset | Licence, quoted (READ) | Size | Content and labels | Metrics served | Fits session workspace? |
|---|---|---|---|---|---|
| **AAM Artificial Audio Multitracks**, Zenodo 5794629. Generator MIT (`fabianostermann/ArtificialSongGenerator`) | Zenodo `license.id: cc-by-4.0`; generator LICENSE "MIT License ... Copyright (c) 2025 Fabian Ostermann" | annotations 8.5 MB per 1000 songs; mixes 14.7 GB per 1000 | 3000 synthetic songs. Beats with bar position (downbeats), **per-segment tempo, per-segment key**, segments, chords. Measured on songs 2001-3000: 741/1000 have a tempo change, 963/1000 a key change, beat spacing 0.845 s to 0.426 s | tempo, **static vs dynamic tempo**, beats, downbeats, key, key change, sections (letters only) | Annotations yes. One 1000-song mix zip is 14.8 GB; take a subset |
| **GuitarSet**, Zenodo **3371780** (not 1492375, which is an unrelated paper) | `cc-by-4.0` on the record; paper: "Since the data is recorded against a click track, the tempo, beats, downbeats and meter of all the excerpts are known." | annotation.zip 39 MB; audio_mono-mic.zip 657 MB | 360 real acoustic excerpts, ~3 h; JAMS with beats, downbeats, tempo, assigned key, style (Rock, Jazz, Funk, Bossa Nova, Singer-Songwriter) | tempo, beats, downbeats, key, genre (static tempo only) | yes |
| **Groove MIDI**, magentadata `groove-v1.0.0.zip` | `LICENSE` inside the zip: "This work is licensed under the Creative Commons Attribution 4.0 International License." Same file covers audio and MIDI | 5.1 GB (MIDI only: 3.3 MB) | 1150 drummer performances, 13.6 h, click bpm 50-290, 18 style families (rock, funk, jazz, **hiphop 95**, latin, dance 7 ...). Drums only, no key, no sections | tempo (exact), beat grid derivable, coarse genre | MIDI yes; audio yes with the flag |
| **E-GMD v1.0.0** | `LICENSE` in the zip, same CC BY 4.0 text. Kit sample licensing NOT VERIFIED | MIDI 107 MB, index CSV 9.6 MB, full audio 96.4 GB | 1,059 performances re-rendered on 43 kits (45,537 files, 444.5 h), click bpm, 74 style strings (hiphop 3,655). Use one kit per performance | tempo, hip-hop/funk/rock drum tempo | MIDI and CSV only; audio by range read or our own render |
| **Candombe**, Zenodo 6533068 | `cc-by-4.0` (mirdata's table says NC-SA; the record disagrees, the record is the source) | 659 MB | 35 recordings, beats and downbeats; non-Western rhythm, percussion only | beats, downbeats on non-Western rhythm | yes |
| **Freesound Loop Dataset (FSL10K)**, Zenodo 3967852 | record: "All the sounds have some kind of Creative Commons license ... 'FSL10K/metadata.json'". Annotations CC BY 4.0. Per-sound read: 3,230 CC0, 4,827 CC BY 3.0, 1,215 BY-NC, 221 Sampling+ of 9,493 | 8.8 GB | loops with tempo, key, genre; ~2,936 expert-annotated, 2,451 of those permissive | static tempo, key, genre (loops) | audio.zip is 8.8 GB; **filter out NC and Sampling+ per file before use** |
| **Freesound Loops 4k (FSL4)**, Zenodo 3685832 | "even though the dataset metadata is released under CC-BY-4.0 license, the individual audio files have their own Creative Commons licenses": 1,175 CC0 + 2,230 CC BY of 3,945 | 4.9 GB | user BPM tags (about 5 % wrong per the authors) | static tempo | after per-file filter (3,405 files) |
| **WaivOps drum loops** (EDM-TR9, HSE, TECH; HH-LFBB lo-fi hip hop; HH-TRP trap), Zenodo 10278066, 7523435, 15734094 | repo README: "The HH-LFBB dataset is licensed under Creative Commons Attribution 4.0 International (CC BY 4.0)"; same wording for EDM-TR9 | 4.8-22 GB each | synthetic drum loops, BPM labelled, house/techno 120-140, hip-hop 60-96 with swing. Static tempo | tempo on EDM and hip-hop-tempo drums | per-set 5-22 GB; take one set. File lists not checked, so not in the fetch tool |
| **JamendoLyrics MultiLang** (HF `jamendolyrics/jamendolyrics`) | LICENSE: "THIS SOFTWARE DOES NOT INCLUDE THE SUBFOLDERS "lyrics" and "mp3". THESE ARE LICENSED UNDER CREATIVE COMMONS LICENSES (see "LicenseType" column in JamendoLyrics.csv)". The CSV: 79 songs, 5 CC BY, 8 CC BY-SA, 9 ND, 57 NC | small | word-level start/end, EN/FR/DE/ES; includes one Spanish hip-hop song | **lyric word timing, 13 songs only**. Licence of the word-timestamp files themselves is not stated: ambiguous | yes |

## 3. Conditional and labels-only (do not use as is)

| Dataset | Why held back |
|---|---|
| Slakh2100 / BabySlakh (Zenodo 4599666, 4603870), `cc-by-4.0`, 104 GB / 0.9 GB | MIDI come from Lakh, whose licence page we could not read (colinraffel.com blocked; only a paper says "CC-BY 4.0"); the MIDI are transcriptions of copyrighted songs; audio rendered with commercial Kontakt patches, no statement from the vendor found. Tempo/key must be derived from MIDI events; Lakh tempo maps are often default or wrong. In the tool as **refused** |
| FMAK key labels (Zenodo 10719860, CC BY 4.0, 5,489 songs, 17 genres) | audio is FMA, "distribute it under the license chosen by the artist ... meant for research purposes"; per-track licence counts unverified (host blocked). Third-party mirror suggests CC BY about 497 h and CC0 about 10.5 h, unverified |
| MTG-Jamendo | README: "The metadata is licensed under a CC BY-NC-SA 4.0" and "made available solely for non-commercial research and academic use". Per-track audio file lists 3,122 CC BY and 9,933 CC BY-SA tracks, but the packaged dataset is NC, 508 GB |
| Song Describer (Zenodo 10072001) | CC BY-SA 4.0 captions; 37 CC BY + 150 CC BY-SA of 706 tracks; captions only, no BPM or key |
| Harmonix Set (MIT labels: 912 pop songs, beats, downbeats, sections) | no audio distributed; audio is copyrighted. Best section labels if we ever hold legal audio |
| GiantSteps / Beatport EDM Key, Zenodo 4153506 and 1101082 | CC BY-SA 4.0 and "The original audio samples belong to online audio snippets from Beatport". GiantSteps tempo labels on Zenodo 3553625/3553592 are CC BY 4.0 but the audio is Beatport's |
| Beat This! annotations (MIT) and spectrograms (Zenodo 13922116, CC BY 4.0) | README: "some of the training files are fully copyrighted or under limited Creative Commons licenses, and it is up to the user to assess". Spectrograms of third-party audio |
| Salsa dataset (Zenodo 13120822, CC BY 4.0) | audio is fragments of commercial recordings; grant not verified. In the tool as refused |
| SALAMI, McGill Billboard (mirdata says CC0) | labels only, no audio; DDMAL source files returned 404, not confirmed |
| MUSDB18 word-level lyrics (Zenodo 15547046, MIT labels) | MUSDB18 audio "should not be used for any commercial purpose" |

## 4. Rejected (NC, ND, research-only or unstated)

MAESTRO v3 (`LICENSE`: CC BY-NC-SA 4.0), MTG-Jamendo as packaged, UnmixDB (CC BY-NC-ND), mshoxxDB (NC-SA), RWC (CC BY-NC 4.0), MedleyDB/MoisesDB/DALI (NC-SA),
MusicCaps (labels CC BY-SA, audio is YouTube with no licence), GTZAN (no licence; Zenodo record restricted), Ballroom, Hainsworth, SMC,
Beatles/Isophonics (no licence found, hosts blocked), HJDB (paper only, other-nc), Jam-ALT (no label licence; same per-song limits as JamendoLyrics), DJ-mix HF sets `djmix/*`
(empty licence), Saraga, Dagstuhl ChoirSet (loader says CC BY, Zenodo says NC-SA), Lakh derivatives on HF
(`projectlosangeles/lakh-clean-midi-genres` NC-SA, MidiCaps CC BY-SA), MediaEval AcousticBrainz Genre (NC-SA), Arab-Andalusian corpus and OCMR
Arabic maqam and Cairo 1932 (all CC BY-NC), IDMT-SMT-Drums (NC-ND), Carnatic/Hindustani rhythm (licence empty), ACPAS/iKala/MIR-1K (licence not stated),
MS_General / SGM / TimGM6mb soundfonts (licence not verified). **mirdata's `LICENSE_INFO` strings are not reliable:** they disagree with the
source for candombe, ballroom, hainsworth, simac, fma_keys, dagstuhl_choirset and giantsteps_tempo. Read the record, not the loader.

## 5. Recommended set, per metric

| Metric | Source (all CC BY 4.0 unless noted) | Label exactness | Honest limit |
|---|---|---|---|
| Static tempo | GuitarSet (real, click), Groove/E-GMD (drums, click), WaivOps EDM and hip-hop loops, FSL10K CC0/CC BY loops, AAM segments | exact for click-recorded and rendered audio; FSL BPM is user/expert tag | no real full-mix EDM, hip-hop or pop tracks |
| Beats and downbeats | AAM (exact), GuitarSet (click), Candombe (annotated) | exact for AAM/GuitarSet | no real pop/EDM with vocals; synthetic audio is easier than real |
| **Static vs dynamic tempo** | **AAM only.** 741/1000 songs in 2001-3000 have tempo changes | exact | step changes between segments, not gradual drift, no DJ-mix ramps; includes 2x/0.5x jumps (71, 141, 70), which also tests octave handling |
| Key | GuitarSet (assigned), AAM (per-segment, 963/1000 change key), FSL10K (loop key tags) | exact for AAM; assigned for GuitarSet | no EDM key set with open audio; GiantSteps/Beatport audio rights not cleared |
| Sections | AAM segments (A-E letters) | exact | **no intro/build/drop/breakdown labels anywhere**; Harmonix labels exist but audio does not |
| Genre | Groove/E-GMD style, GuitarSet style, FSL10K genre | annotated | coarse, instrument-level, not track genre; FMA/MTG-Jamendo need per-track filtering and a blocked host |
| Lyric word timing | JamendoLyrics, 13 CC BY / CC BY-SA songs | annotated | 13 songs, 4 languages, label-file licence unstated; too few for tight statistics |

**Gaps, plainly:** Arabic (no permissively licensed Arabic audio with beat, tempo, genre or word labels: OCMR, Cairo 1932 and Arab-Andalusian are all NC; one Kurdish
maqam JSON is text only); real EDM and real hip-hop full tracks; drop/build/breakdown; gradual tempo curves and DJ-mix tempo curves; real singing for
key and beats; a sizeable lyric-timing set. None of these have an open source we could verify.

**How to fill the gaps without licences, labels exact by construction:**
1. Write MIDI with explicit tempo maps, ramps, time-signature and key changes, and section markers including build, drop and breakdown, plus Arabic modes and rhythms (maqsum, saidi, baladi) as MIDI patterns. `ArtificialSongGenerator` (MIT) already makes tempo/key/segment-change MIDI.
2. Render with FluidSynth and **FluidR3_GM** (Frank Wen; "I hereby release Fluid under the MIT license", read via the MuseScore copy of the original text; original .sf2 size and md5 not checked). GeneralUser GS also permits private or commercial use but warns "I cannot be 100% sure where all of the samples originated", fine for test audio, risky inside a product. Salamander piano is CC BY 3.0 but SFZ, not FluidSynth. Never use SGM, TimGM6mb or HF soundfonts (NC or unverified).
3. Add CC0 drum one-shots or the WaivOps loops for EDM and hip-hop feel. Ground truth is the MIDI. Limit: rendered audio is cleaner than real mixes, so it tests logic (tempo changes, downbeats, key changes), not real-world robustness. Say so in every report.
4. Real-audio robustness: GuitarSet, Candombe, E-GMD/Groove, Freesound loops. These are the only real recordings with exact labels.

## 6. Fetch script plan

`tools/analysis/fetch_open_data.py` (standard library only). Sources carry sizes and md5 read from the Zenodo API or the HTTP `x-goog-hash` header.

- Gate in code: both `audio_licence` and `labels_licence` must be in `ALLOWED_LICENCES` = CC0-1.0, CC-BY-4.0, CC-BY-3.0, MIT, Apache-2.0, PUBLIC-DOMAIN. ShareAlike, NC and ND are absent on purpose. A source with a `blocker` (Slakh, Salsa fragments) is refused with the reason. Files above 2 GB need `--include-large`. A missing checksum refuses.
- Destination must be outside any git work tree, else refuse. Downloads resume from `.part`, are checked for size and md5, a mismatch is moved to `.bad`, and sha256 goes to `MANIFEST.json` beside the data.
- Sources in the tool: `guitarset`, `groove_midionly`, `groove_full`, `egmd_midi`, `aam_annotations`, `aam_mixes_2001_3000`, `candombe`; refused on purpose: `slakh_redux`, `salsa_fragments`, `giantsteps_beatport_key`, `mtg_jamendo`.
- Tested: 13 unit tests of the gate (`tests/test_fetch_open_data.py`); a real fetch of `groove_midionly` downloaded and verified md5 and sha256.
- `jamendolyrics` is in the tool since 22 Dec 2026 (plain CC BY songs only, section 8). Not yet in the tool (next, each needs a per-file filter or a file-list check): FSL10K and FSL4 audio (drop NC and Sampling+ using `metadata.json`), WaivOps loops, MIDI renderer for section 5.
- Suggested fetch order for a session workspace (about 17 GB of audio at most): `aam_annotations` + a subset of AAM mixes, `guitarset`, `candombe`, `egmd_midi`, `groove_midionly`.

## 7. Open questions for the owner and counsel

1. Is CC BY on a record enough when the underlying songs are copyrighted (Slakh)? We refused it until counsel says.
2. JamendoLyrics: the lyrics and mp3 folders carry per-song CC licences, but the word-timing files have none stated. Use the 13 songs only for internal measurement until clarified.
3. Real EDM, drops and Arabic remain unmeasurable on open data. The owner declined buying, labelling or emailing; the option left is the section 5 synthetic route plus his own audio.

## 8. How scoreboard cases are prepared (22 Dec 2026)

`python -m tools.analysis.prepare_data --data DIR aam guitarset candombe groove jamendo [--limit N]` (DIR outside git). Every
source passes the licence gate of section 6. Songs and their split are the committed lists `tools/analysis/splits/<dataset>.json`;
`--limit N` takes tune and heldout alternately. Needs soundfile; groove also needs librosa and `mido`. A rerun skips verified files.

**Range extraction.** AAM mixes (14.8 GB) and Groove (5.1 GB) are not downloaded whole: the zip central directory is read by
HTTP Range and single members are extracted. This **replaces the whole-file md5** for those two: each member is checked against
the CRC32 and size in the central directory (and the archive's total size against the listed one), and its sha256 is written to
`DIR/MANIFEST.json`. A CRC32 detects corruption; it is weaker than the md5 against deliberate tampering.

| Dataset | Songs (tune/heldout) | Labels and how they are made | Split rule |
|---|---|---|---|
| aam | 48 (24/24), from songs 2001-3000 | beats and downbeats from `beatinfo` (quarter notes, quarter 1 = downbeat); where a segment change lists one extra bar of the old segment, the restarted rows win. `bpm` and `key` only if constant over all segments; sections are the letters (`other`); `vocal_spans` [] (instrumental by construction) | stratified, not representative: 16 constant key, 16 constant tempo with key changes, 16 with both changing; hash order, alternating |
| guitarset | 60 (40/20) | `beat_position`, `tempo`, `key_mode` of the JAMS; mono mic audio | players 00-03 tune with progressions 1-2, players 04-05 heldout with progression 3; one per player, style and comp/solo |
| candombe | 35 (18/17) | beats and downbeats from the `bar.beat` CSVs; no bpm (tempo is not annotated as one value), no key | hash order inside each recording collection, alternating |
| groove | 16 (8/8), 4/4 and at least 60 s | `bpm` = click tempo. Beats `k*60/bpm` from time 0 only if the audio shares the MIDI time base and kick/snare/crash sit on that grid; downbeats only if also the snare marks beats 2 and 4 and kick/crash favour beat 1 (`check_groove_grid`). Else bpm only (tag `grid_unverified`) | drummers 1, 5 tune; 7, 8 heldout; styles in turn |
| jamendo | 4 (3/1) | `vocal_spans` = sung lines, merged when the gap is under 1 s | hash order, alternating |

Result of the 22 Dec run: groove 10 of 16 got beats (7 also downbeats), 6 are bpm only. Spot check of onset strength against the
beat grid (5 songs each): AAM, including 3 with tempo changes, is strongest on the annotated beat by a wide margin; Candombe and
some GuitarSet comping are syncopated, so this check cannot confirm which 16th is the beat there (we rely on the annotators).

Limits:
- **JamendoLyrics is too small** for a statistic: of 79 songs, 5 are listed as plain CC BY and one of those 5 is left
  out because its mp3 tag says Sampling+ 1.0. The CC BY 3.0 version of the other 4 is read from each mp3's own
  copyright tag, and `prepare_data` refuses a file whose tag says anything else.
- The line-timing files carry no licence header. The repository's MIT LICENSE excludes only `lyrics/` and `mp3/`, so MIT is our
  reading for them. Use them for internal measurement only and never commit them.
- GuitarSet beats are the click, not hand-checked against the playing. Heldout charts differ from tune charts, but both
  draw on the same five styles.
- Groove beats follow the click; drummers play tens of milliseconds around it.
- The AAM cases are synthetic audio; do not read their scores as real-world accuracy.
