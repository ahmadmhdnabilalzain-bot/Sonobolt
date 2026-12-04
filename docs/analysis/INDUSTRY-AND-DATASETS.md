# How DJ software analyses tracks, and how we can measure ours without owner labels (3 Dec 2026)

Status: **research only, nothing built.** Companion to `docs/analysis/ANALYSIS-SPEC.md` (PR #337). It does not edit the
ledger or checklist; the coordinator records the owner's instruction ("study and find how others do it").
Not legal advice: licence readings below are plain readings of the published text and need counsel before any dataset is used.

## 0. How far to trust this document (read first)

The session network was limited. Only `github.com` and `raw.githubusercontent.com` could be fetched; `rekordbox.com`,
`serato.com`, `native-instruments.com`, `virtualdj.com`, `mixedinkey.com`, `algoriddim.com`, `arxiv.org`, `zenodo.org`,
`huggingface.co`, `essentia.upf.edu`, ISMIR sites and the Isophonics page did not resolve, and the Firecrawl credits were
spent. Most vendor and paper statements therefore come from **search-result summaries that quote the primary page**, not from
reading the page.

| Tag | Meaning |
|---|---|
| **READ** | I (or a helper) read it on the source page, almost always a GitHub README, LICENSE or CSV. |
| **QUOTED** | A search summary quoted the primary page (manual, support article, paper abstract). The page itself was not opened. Re-check before relying on it. |
| **SECONDARY** | A third party says so: a forum, a blog, the `mirdata` loader's licence field (the library maintainers' statement, not the owner's), a reverse-engineering reference. |
| **INFERRED** | Our deduction. |
| **NOT FOUND** | We looked and did not find it. This is not the same as "does not exist". |

Every published accuracy figure in section B is **QUOTED or SECONDARY** and unverified against the paper's table. Treat each as
"about this, per a snippet", and open the paper before it goes into any decision. The re-read list is in section D.

---

## A. How DJ software analyses tracks

### A.1 Comparison at a glance

| | Static grid | Dynamic / variable grid | Tempo-range setting (half/double) | Key notation | Phrase / section labels | Lyrics / clean edit |
|---|---|---|---|---|---|---|
| **rekordbox** | Normal mode | Dynamic mode; Auto mode (needs High Precision) | "BPM range" for Normal mode | NOT FOUND (Camelot-style inferred) | Intro, Up, Down, Chorus, Bridge, Verse, Outro, by mood HIGH/MID/LOW | none found |
| **Serato DJ Pro** | analysis writes one grid | by hand with tempo markers; auto change detection NOT FOUND | BPM range, "avoids half or double values" | Camelot, Open Key, musical key, original tag | none found | none found |
| **Traktor Pro** | automatic analysis sets one constant-tempo marker | by hand with grid markers, then lock | Analyze Options > BPM Range | Open Key setting documented; Camelot NOT FOUND | none found | none found |
| **Engine DJ** | NOT FOUND | NOT FOUND | NOT FOUND | switchable (forum) | none found | none found |
| **VirtualDJ** | yes | "Fluid" mode adds beat-grid anchors automatically | "Detection Range (Fluid BPM)" field; older "Allow BPM <80" option | "Harmonic key" (Camelot-style) toggles to key name | none found (autoCue = load behaviour only) | none found |
| **djay Pro** | yes | anchor points; djay "adapts the timing between them" | Library > BPM Analysis > Range | Camelot discussed on forum, unverified | none found | none found |
| **Mixed In Key** | uses host grid (inferred) | n/a | n/a | Camelot (it popularised it) | up to 8 auto cue points, no labels documented | none found |

### A.2 rekordbox (AlphaTheta / Pioneer DJ)

Primary source: rekordbox 7.2.x Instruction Manual, e.g. `https://cdn.rekordbox.com/files/20250925103803/rekordbox7.2.3_manual_EN.pdf`
and the 7.2.16 PDF `.../20260706162433/rekordbox7.2.16_manual_EN.pdf`. **Not opened; everything below is QUOTED unless stated.**

- **What is analysed.** Under *Track Analysis Setting* the categories are BPM/Grid, Key, Phrase and Vocal.
- **BPM and grid modes.** The manual names three: Normal, Dynamic, Auto. "If you select [Normal], specify the BPM range to be
  analyzed." "[Auto] mode is available only when [Use high precision BeatGrid analysis] is on." So the two settings the
  owner named are real and are linked: **BPM range** belongs to Normal mode; **High Precision** is a checkbox that unlocks Auto.
- **What High Precision does.** The manual says analysis is slower but more accurate (paraphrase of a snippet). The size of the
  slowdown is **NOT FOUND** in any primary source. A third-party site claims about 2–3×; it is unreliable and also mis-describes
  High Precision as a third mode. Our spec's "+90 % static / +250 % dynamic" is the owner's wording; we found no source for it.
- **Static vs dynamic.** Normal = one constant-tempo grid; Dynamic = a variable grid with many beat markers (SECONDARY:
  Pioneer forum, rekordcloud blog). Users advise Normal for steady tracks and Dynamic only for real drift. What Auto decides
  and how a tempo change is detected: **NOT FOUND** (INFERRED: Auto picks per track).
- **Half/double tempo.** The documented lever is the BPM range. The exact choices (presets vs min/max) are **NOT FOUND**.
  Community fix: correct the range, re-analyse in Normal.
- **Phrase analysis.** Labels documented: "Intro/Up/Down/Chorus/Bridge/Verse/Outro". Mood is "a classification of music based on
  audio information including tempo, rhythm, kick drum and sound density. It is classified as HIGH/MID/LOW." Which labels each
  mood may use comes from the Deep Symmetry file-format reverse engineering (`djl-analysis.deepsymmetry.org`, SECONDARY, reliable
  because it documents the export format):

  | Mood | Labels |
  |---|---|
  | High | Intro, Up, Down, Chorus, Outro |
  | Mid | Intro, Verse 1–6, Chorus, Bridge, Outro |
  | Low | Intro, Verse 1–2, Chorus, Bridge, Outro |

  Up = build-up, Down = breakdown (SECONDARY, a retailer blog). "Fill in" is marked at the end of Intro, Up and Chorus (QUOTED, up to
  4 beats). The manual warns analysis "may not be available if the phrase of the track cannot be analyzed or the track is too
  short". A 4-beat-grid requirement is **NOT FOUND** (INFERRED: a valid grid is a precondition, since phrases are bar-aligned).
  Phrases are editable by hand.
- **Vocal.** AI vocal detection since rekordbox 6.0.1, built with Qosmo (QUOTED, release note).
- **Key display, waveform types and resolution, genre tags, Track Suggestion:** NOT FOUND.
- **Lyrics / clean edits:** none found. Stem separation exists in rekordbox 7 (SECONDARY), not analysed here.

### A.3 Serato DJ Pro

Sources (URLs from search, **not opened**): `support.serato.com/hc/en-us/articles/14361435885327-Analysis-setting`,
`.../14361068095759-Analyzing-Files`, `.../360001274936-Beatgrid`, `serato.com/latest/blog/18396/learn-serato-key-detection-and-display`.

- **Beat grid.** Option "Set Beatgrid/BPM": "ensure Serato DJ Pro sets a Beat Grid and calculates the BPM while analyzing files"
  (QUOTED). BPM range: "Selecting the correct range will help to avoid half or double BPM values" (QUOTED); choices NOT FOUND.
  A track analysed earlier without a grid does not get a new grid, and re-analysis overwrites manual edits; locked files are skipped (QUOTED).
- **Dynamic.** Tempo markers placed by hand ("SET" / "SET GRID START" populate following beats from the current BPM; QUOTED,
  an old article). Automatic tempo-change detection: NOT FOUND. One third-party guide mentions a 2026 "flexible beatgrid
  analysis" release; unverified, not relied on.
- **Key.** Shown as Camelot, Open Key, musical key or original tag (QUOTED). Algorithm and Serato's own accuracy claim: NOT FOUND.
  A 2020 Digital DJ Tips comparison put Serato at 60.6 % (SECONDARY, old version, other people's data).
- Waveform colours, Sync details, lyrics, clean edits: NOT FOUND.

### A.4 Traktor Pro (Native Instruments)

Sources: online manual `native-instruments.com/ni-tech-manuals/traktor-pro-manual/en/` and the Traktor Pro 4 PDF (**not opened**).

- **Grid.** The manual says automatic analysis "will automatically set a single Grid Marker with a constant tempo for the entire
  track" (QUOTED). Tempo changes are handled by hand: a Grid Marker on the first downbeat and at each change, then lock (QUOTED).
  A "detect tempo changes" option: NOT FOUND.
- **Range.** "you can further improve the accuracy of the automatic analysis by choosing a tempo range matching your genre using
  Preferences > Analyze Options > BPM Range" (QUOTED). NI support: Traktor "may set the tempo of a track to half or twice the
  original", fix by setting a range. Range values: NOT FOUND.
- **Analyze dialog.** "All" uses the defaults; "Special" picks BPM (with range), Set Beatgrid, Key, Gain. Locked tracks keep BPM,
  grid, gain and key unless "Replace Locked Values" is on (QUOTED).
- **Key.** An Open Key display setting is documented; Camelot, the algorithm and any accuracy statement are NOT FOUND.
- Stripes waveform colours, lyrics, clean edits: NOT FOUND.

### A.5 Engine DJ, VirtualDJ, djay Pro, Mixed In Key

All four vendor sites were unreachable; every line is QUOTED from search or SECONDARY.

- **Engine DJ (inMusic / Denon).** Key and BPM fields are filled automatically; an "Auto Analyze" preference exists. Engine DJ 5.0:
  "Choose between Engine's classic tri-band waveforms or full-colour RGB waveforms." Stems: 4.2 (Prime 4+), 5.0 on-board rendering
  (QUOTED, release notes). Grid type, range setting, key method, phrase detection, lyrics: NOT FOUND. Key notation switch under
  Preferences > Library is SECONDARY (forum).
- **VirtualDJ.** BPM Editor manual: the engine calculates "the tempo (BPM value) and the Beat Grid (CBG)"; with `fluidAnalysis`
  on auto it "will automatically analyze the BPM value and change it to Fluid mode … add multiple beatgrid anchors automatically".
  The editor has a "Detection Range (Fluid BPM)" field, auto-filled and editable. `pitchRange` is the pitch slider, not analysis.
  Key: "Displays the Harmonic Key of the track"; click toggles to the key name. Options named `bpmRange` / `BpmDetectRange` in our
  earlier brief were NOT FOUND. A 2020 forum reply says no analysis-range setting exists; an older manual quote says "Allow BPM <80"
  widens 80–240 to 60–240 (both SECONDARY, old). Phrase, lyrics, clean edit: NOT FOUND.
- **djay Pro (Algoriddim).** Library setting BPM Analysis > Range "sets the expected BPM range for tempo analysis. Helps djay avoid
  detecting tracks at half or double speed." The beat grid is tempo plus first-downbeat position; with anchor points djay
  "automatically adapts the timing between them." Neural Mix does real-time stems (QUOTED, press). Key method, sections, lyrics: NOT FOUND.
- **Mixed In Key.** Camelot Wheel credited to Mark Davis. Energy Level is a 1–10 intensity rating; how it is computed is not
  published (a blog says kick-drum shape and loudness; SECONDARY). Version 11 adds up to 8 automatic cue points exported to Traktor,
  Serato and rekordbox; the method is NOT FOUND. Accuracy ("world's best", "consistently no.1 in independent tests") is
  marketing, with no test cited. One page may say it shows when sections are in different keys; unverified. No product called
  "Mixed In Key Studio" was found.

### A.6 Free and academic tools

Licences are from repo files (READ) unless tagged. Accuracy numbers are QUOTED from snippets of the papers.

| Tool | Outputs / method | Licence (code / weights) | Published numbers (verify) | CPU cost |
|---|---|---|---|---|
| **Beat This!** (Foscarin, Schlüter, Widmer, ISMIR 2024; `CPJKU/beat_this`) | beats and downbeats; transformer, **no DBN** by default; checkpoints `final0-2` (~78 MB), `small0-2` (~8 MB) | **MIT / MIT** (READ). Warning in README: some training files "fully copyrighted or under limited Creative Commons licenses"; user assesses | 8-fold CV, beat F1 / downbeat F1: Ballroom 97.5 / 95.3, Hainsworth 91.9 / 80.0, Harmonix 95.8 / 90.7; GTZAN (held-out) beat 89.1, downbeat ≈ 78 (QUOTED) | not documented; CPU works, `small` is the light one |
| **madmom** (CPJKU) | RNN + DBN beat/downbeat, tempo, **key CNN** (Korzeniowski & Widmer) | BSD-style code / **models CC BY-NC-SA 4.0**; "Commercial use is prohibited" without contacting the authors (READ) | not retrieved | not documented |
| **Essentia** (MTG/UPF) | `RhythmExtractor2013` (multifeature / degara), `PercivalBpmEstimator`, `KeyExtractor` with 14 profiles incl. `edma`, `edmm`, `bgate` (EDM and Beatport-derived), Discogs-EffNet genre embeddings (400 Discogs styles) | **AGPL-3.0** code (READ); MTG-made models **CC BY-NC-SA 4.0**, proprietary licence on request (QUOTED, models page) | not retrieved | not documented |
| **librosa** | `beat_track` (Ellis 2007 dynamic programming), tempo; chroma, no key estimator | ISC (READ) | n/a | cheap |
| **allin1 / all-in-one** (Kim & Nam, WASPAA 2023) | bpm, beats, downbeats, **segments with labels** start, end, intro, outro, break, bridge, inst, solo, verse, chorus; Demucs front end; trained on Harmonix | code MIT (READ); **weights licence not stated** | beat F1 0.958, downbeat 0.915 on Harmonix, claimed SOTA (QUOTED); structure metrics not found | only a GPU figure: 10 songs / 33 min in 73 s on RTX 4090 |
| **Tempo CNN** (Schreiber & Müller, ISMIR 2018) | global tempo from 11.9 s mel patch, one classification step | **AGPL-3.0** code and models (READ) | Acc1: Ballroom 92.0, GiantSteps 73.0, ACM Mirum 79.5 (QUOTED, OCR) | n/a |
| **BeatNet** (Heydari et al., ISMIR 2021) | beats + downbeats, CRNN + particle filter | repo CC-BY-4.0 badge; weights not separately stated (READ) | not retrieved | CPU default |
| **S-KEY** (Deezer, ICASSP 2025) | self-supervised key | code MIT; **weights non-commercial research only** (READ) | MIREX 72.1 % on FMAKv2 self-supervised; weak on blues/jazz/hip-hop (QUOTED) | CPU default |

Consequence for us: Beat This (already used) is the only strong, commercially clean model above. madmom and the Essentia and S-KEY
weights are research-only; AGPL tools need a licence review before any use in the shipped engine. The spec already says madmom is not shipped.

### A.7 What we should copy

1. **Make the grid mode a named, recorded choice.** rekordbox's Normal / Dynamic / Auto and Traktor's single-marker default show the
   convention: static unless the track proves otherwise. Our spec's `beat_grid.mode` + `mode_reason` already does this; keep static as the default.
2. **A tempo window with an explicit reason.** Every tool that handles half/double does it with an analysis-time range
   (rekordbox, Serato, Traktor, djay, VirtualDJ's Fluid range). Our `bpm.window` plus `bpm.correction` is the same idea, with the record DJ software lacks.
3. **Camelot plus the classical name** (Serato offers both, Traktor Open Key, MIK popularised Camelot). The spec's `camelot` + `traditional` fields match.
4. **Phrase labels tied to a mood class**, not one label set for every song. rekordbox only emits Up/Down for HIGH (dance) tracks
   and verse/bridge for MID/LOW. Our `sections` should likewise pick a label vocabulary from the material (lyrical vs instrumental/EDM).
5. **Mark "Fill in" and 4/8-beat boundaries**, and align every section to the bar grid (rekordbox does; our spec has `phrase_aligned`).
6. **Honest "not available" states.** rekordbox says phrase analysis may be unavailable for short or unanalysable tracks. Our
   `status: low_confidence` and `single_chorus_in_view` flag do the same.
7. **Do not overwrite a trusted grid.** Serato and Traktor skip locked tracks. Not needed for us now (no user edits), but relevant if the app ever lets customers edit a grid.

### A.8 Where we can do better

| Gap in DJ software | What we can do |
|---|---|
| No tool documents *why* it chose static or dynamic, or how stable a "static" grid really is | Store the stability measures of spec §3.3 and the reason. Measurable, and DJs can audit it. |
| Half/double fixed only by a user-set global range | Genre-gated window with a stored alternate octave and a flag when ambiguous (spec §3.3). |
| Key: one label, no confidence, no relative-key warning, accuracy only as marketing (MIK) | `margin`, `runner_up`, `ambiguous`; report accuracy on public sets (section B) with the method. |
| Phrase labels exist only for rekordbox, and Up/Down only for HIGH mood; Engine, VirtualDJ, djay and Serato show none | One `sections` list for vocal and instrumental tracks, with `label_source` and `score_kind: heuristic`. Beat This + allin1-style segmentation is the academic baseline to compare against (allin1 has no "drop" or "build" label, so our drop rule is new work). |
| Vocal detection only "where vocals sit" (rekordbox) | Word-level ASR timings from our stems, which also give explicit-word spans. |
| **No tool found offers lyrics, clean/explicit edits or word-level lyrics** | This is a genuine differentiator, but nothing public shows how well it works. We must measure it ourselves (section B.5). |
| Accuracy claims are marketing (MIK) or unstated (Serato, Traktor, VirtualDJ) | Publish our numbers with datasets, method and limits, in the AGENTS.md wording: implemented / measured / listened. |

---

## B. Measuring without owner labels: public datasets

Our use is **internal evaluation by a company with a paid product**. Creative Commons NonCommercial licences are generally read
as covering a for-profit company's internal use, so **NC = do not use without permission** unless counsel says otherwise.
"Annotations licence" is not "audio licence": almost no set ships audio we may use.

### B.1 Licence and availability table

| Dataset | Target | Annotation licence (source) | Audio | Size / coverage | Commercial evaluation? |
|---|---|---|---|---|---|
| **SALAMI** (McGill) | structure | **CC0** (READ, `DDMAL/salami-data-public`) | **not shared** ("We cannot share the SALAMI audio directly"); you source it yourself | >2,200 annotations of >1,300 tracks; mixed genres; no Arabic found | **Yes for annotations; audio is on us** |
| **Harmonix Set** (Nieto et al. 2019) | beats, downbeats, structure, tempo | repo **MIT** (READ). README adds "Users must agree to the License included"; no separate data licence file | **not included**: YouTube URLs, alignment scores, mel-spectrograms only | 912 Western pop tracks incl. hip-hop, dance, rock, metal; no Arabic | **Annotations yes; audio only by buying the tracks** (YouTube route not assessed against its terms) |
| **GiantSteps Tempo** (Knees 2015; v2 Schreiber & Müller 2018) | tempo (EDM) | **UNSTATED**: no licence file, README says "contact creators" (READ). `mirdata` says CC BY-SA 4.0 (SECONDARY, not on owner page) | annotations only; 664 two-minute Beatport previews fetched by script | EDM subgenres; no Arabic or hip-hop | **Ask the owners (TU Wien) in writing** |
| **GiantSteps Key** | key (EDM) | **UNSTATED** (READ); mirdata CC BY-SA 4.0 (SECONDARY) | 604 two-minute Beatport previews by script | EDM | Ask the owners |
| **GiantSteps MTG Key** (Faraldo) | key (EDM) | **UNSTATED**: README empty (READ); mirdata CC BY-SA 4.0, audio on Zenodo 1101082 (SECONDARY) | 1,486 two-minute previews | EDM | Ask the owners; verify the Zenodo licence field |
| **Candombe** (Rocamora et al.) | beats, downbeats | **CC BY 4.0** (SECONDARY, mirdata) | **included**, FLAC, Zenodo 6533068 | 35 recordings, >2 h, one genre (Uruguayan drumming) | Yes if Zenodo confirms; one genre only |
| **Ballroom** | tempo, beats | **UNSTATED** at source; mirdata CC BY-NC-SA 4.0 | ~698 × 30 s; audio legal status NOT FOUND | 8 ballroom styles | **No** (NC), unless permission |
| **Hainsworth** | beats | mirdata CC BY-NC-SA 4.0 | not downloadable; own copy only | 222 × ~1 min; rock/pop, dance, jazz, folk, classical, choral | **No** (NC) |
| **RWC-Pop** | beats, structure | mirdata CC BY-NC 4.0 (a 2026 v2.0 release; Zenodo field not read) | on Zenodo | 100 songs (20 English, 80 Japanese) | **No** (NC), verify |
| **SMC, ACM Mirum, Extended Ballroom** | beats / tempo | licence NOT FOUND; Extended Ballroom's *paper* is CC BY, not the data | NOT FOUND | SMC 217 × 40 s; ACM Mirum 1,410; Ext. Ballroom 4,180 × 30 s | Unknown; ask |
| **Beatles / Isophonics** | structure, beats, key | licence NOT FOUND | none (buy CDs) | 179 songs, one band | Unknown |
| **Beat This! annotations** (`CPJKU/beat_this_annotations`) | beats, downbeats, 16 sets | repo **MIT** (READ), "cite the relevant papers"; no per-set licences or counts | spectrograms on Zenodo 13922116, not audio | merges asap, ballroom, beatles, candombe, filosax, groove_midi, gtzan, guitarset, hainsworth, harmonix, hjdb, jaah, rwc, simac, smc, tapcorrect | Convenience copy of other people's annotations: the upstream licences still apply |
| **GTZAN** | genre | **UNSTATED** (Hugging Face loader has an empty licence string); mirdata found none | 1,000 × 30 s | 10 genres (blues, classical, country, disco, hip-hop, jazz, metal, pop, reggae, rock); **no electronic, no Arabic** | **No**: unclear rights, and faulty (below) |
| **FMA** (Defferrard et al. 2017) | genre | metadata **CC BY 4.0**, code MIT (READ). "We do not hold the copyright on the audio and distribute it under the license chosen by the artist"; "meant for research purposes" | **included**, MP3, per-track CC licence | small 8,000 tracks (8 genres, ~67 h), medium 25,000, large/full 106,574; Electronic, Hip-Hop, International, Rock, Pop, Folk, Experimental, Instrumental | **Only tracks whose own licence is not NC/ND, and the "research purposes" line remains a risk** |
| **MTG-Jamendo** | genre / mood tags | metadata CC BY-NC-SA 4.0; "made available solely for non-commercial research and academic use" (READ) | included, MP3 | ~55,000 tracks, 87 genre tags; mostly Western indie | **No** |
| **AcousticBrainz Genre** | genre | AllMusic part non-commercial; others unconfirmed (QUOTED) | **features only, no audio** | large | **No** |
| **JamendoLyrics** (+ multilingual; Stoller et al., Durand et al.) | lyrics alignment | code MIT; **per-song CC** in the CSV (READ, counted by a helper: of 79 songs, 57 NC, 39 ND; **13 have neither**: 5 BY, 8 BY-SA) | MP3 included | 79 songs: en 20, de 20, es 20, fr 19; Hip-Hop 9, Electronic 4; **no Arabic** | **13 songs only** |
| **Jam-ALT** | lyrics transcription | HF card not read | same Jamendo audio, same NC/ND problem | same 79 songs, revised lyrics | Same limits |
| **DALI** | lyrics | **CC BY-NC-SA 4.0** (READ) | none; YouTube links | ~5,000 songs (from the paper, not verified here) | **No** |
| **MUSDB18 lyrics** | lyrics alignment | CC BY-NC-SA 4.0 (QUOTED) | annotations only | English only | **No** |
| **DAMP / Smule** | sung lyrics | research and education only, restricted, no longer downloadable | | | **No** |
| **Spotify `explicit` flag** | explicit labels | Developer Policy (15 May 2025) bars ML training on Spotify Content (QUOTED; policy text not read); evaluation-only use NOT FOUND | none | | Treat as **not usable** without legal sign-off |
| **Rospocher explicit-lyrics** | explicit (text) | **no licence on the repo** (READ) | text only | English, Italian | Text only; cannot test audio |

**Arabic and Middle-East coverage: none of the tempo, beat, key, structure or lyrics sets above has any.** Closest finds, none with our
metrics and none confirmed usable: Arab-Andalusian corpus (CompMusic, Maghrebi classical, licence not read), ORD-CC32 (1932 Cairo
Congress recordings), a Yemeni-style set scraped from YouTube (licence unknown), Egyptian corpus of 256 songs (audio licence
not found), Ar-MGC on Kaggle (1,266 clips, unverified licence). No public Arabic hip-hop, pop or EDM set with beat, key, structure or
explicit-word labels was found. **Arabic can only be measured on our own annotated songs, plus the label-free checks of section C.**

### B.2 Known faults to state when we use a set

- **GTZAN** (Sturm 2013, arXiv 1306.1461): faults in three categories, replications, mislabelings and distortion. Retrieved
  figure: 59 mislabelings. Exact duplicate and distortion counts were not retrieved. Accuracy on GTZAN is inflated by these
  faults and by artist leakage. Not a benchmark we should quote.
- **GiantSteps Tempo**: the v2 annotations (Schreiber & Müller 2018) correct the original; papers differ on which they used,
  so a score is only comparable with the same version.
- **Harmonix annotations** were "reproduced and partly corrected" in Hung et al. 2022 (arXiv 2205.14701); Beat This says cite both.
- **Beat This was trained on Harmonix and most other beat sets** (GTZAN is its held-out test). Do **not** test Beat This on a set it
  trained on and call it accuracy. GTZAN-beats and sets outside its list are the fair tests; for anything else report it as in-sample.
- **ACM Mirum / GiantSteps v1** annotations have known octave-labelling disputes (INFERRED from the existence of v2); use `Acc2` alongside `Acc1`.

### B.3 Metric and published state-of-the-art per target

All numbers QUOTED from snippets unless stated; none checked against the paper table.

| Target | Standard metric | Quoted state of the art |
|---|---|---|
| Tempo | **Acc1** (within 4 %), **Acc2** (octave errors allowed) | GiantSteps: multi-scale net 90.2 / 97.6 (arXiv 2109.01607); Deep Rhythm 83.6 / 97.9; Tempo CNN 73.0 / 89.3. Ballroom: Acc1 ≈ 95 (multi-scale). Version of the GiantSteps labels not checked. |
| Beats | beat **F-measure at 70 ms**, **CMLt**, **AMLt** | Beat This F1: Ballroom 97.5, Harmonix 95.8, Hainsworth 91.9, GTZAN 89.1 (CMLt 79.8, AMLt 89.8) |
| Downbeats | downbeat F-measure (+ CMLt, AMLt) | Beat This: Ballroom 95.3, Harmonix 90.7, Hainsworth 80.0, GTZAN ≈ 78.3 (another source: 75.5) |
| Key | **MIREX weighted score** (exact 1.0, fifth 0.5, relative 0.3, parallel 0.2); also plain accuracy | Korzeniowski & Widmer 2017 (predecessor): 74.3 on GiantSteps, 83.9 on Billboard. 2018 table not retrieved. S-KEY self-supervised 72.1 on FMAKv2. |
| Structure boundaries | **HR.5F, HR3F** (hit-rate F at 0.5 s and 3 s, `mir_eval`) | not retrieved |
| Structure labels | pairwise F, V-measure, label accuracy | allin1 claims SOTA on Harmonix; numbers not retrieved |
| Genre | top-1 accuracy (GTZAN, FMA); ROC-AUC / PR-AUC (MTG-Jamendo tags) | not reliably found; ignore the GTZAN figures (faulty set) |
| Lyrics alignment | mean absolute word-start error (s) on JamendoLyrics | Durand et al. 2023: "average absolute error below 0.2 seconds" (abstract) |
| Lyrics transcription | WER | Whisper large-v3 on Jam-ALT: 35.5 overall (v1 paper; en 37.7, es 28.6, de 40.7, fr 34.7); a later version shows other values |
| Explicit words | recall and precision of flagged word spans | **no published benchmark** |

### B.4 Recommended minimal set

Criteria: covers every target, CPU and free, legal by licence text. Because the licence gaps are real, the set has **three
tiers**. The first tier is the only one that is clean today.

**Tier 1: usable now on licence text.**

| Target | Set | Licence | What we need to do |
|---|---|---|---|
| Structure (boundaries, labels) | **SALAMI** annotations | CC0 | Source audio legally (purchase or own copies) for a small subset; no audio is distributed. |
| Beats, downbeats, tempo, structure (EDM/hip-hop-leaning pop) | **Harmonix Set** | repo MIT | Buy or own the tracks for a subset (e.g. 100 of 912, chosen by genre tag incl. hip-hop and dance); do not use YouTube downloads without checking its terms. Beat This was trained on it, so use it for the structure and the section-label checks, not as unbiased beat accuracy. |
| Beats, downbeats (clean audio) | **Candombe** | CC BY 4.0 (per mirdata; confirm on Zenodo) | Free, audio included. One unusual genre, so a sanity check only. |
| Genre | **FMA small/medium, filtered** to tracks whose own licence is not NC or ND, top-level genres Electronic, Hip-Hop, International | metadata CC BY 4.0; audio per track | Filter on the per-track licence in `tracks.csv`. Residual risk: README says "meant for research purposes", so ask counsel. |
| Lyrics alignment | **JamendoLyrics, the 13 songs with CC BY or BY-SA** | per song | Tiny; a smoke test, not a benchmark. No Arabic. |

**Tier 2: best coverage, needs written permission first.**

| Target | Set | Why | Action |
|---|---|---|---|
| Tempo and key on EDM | **GiantSteps Tempo (v2), GiantSteps Key, GiantSteps MTG Key** | The only labelled EDM tempo and key sets; audio is free two-minute Beatport previews fetched by script, which suits our ≤ 2-min tracks | Email the authors (TU Wien for tempo; UPF/MTG for MTG Key) asking for a written statement allowing internal commercial evaluation. Until then, **owner decision** whether to proceed on "unstated". |

**Tier 3: no public set exists, so we label ourselves.**

| Target | What |
|---|---|
| Arabic (tempo, key, beats, sections, explicit words) | A small in-house set of purchased or owned Arabic tracks, labelled by a native speaker the owner names. The only route for Arabic. |
| Explicit words in sung audio | In-house: 10 songs, word spans marked by native speakers (English and Arabic), per spec decision 11. JamendoLyrics-clean and FMA-clean (with our own annotation) as secondary checks. |
| Genre for the UAE market | In-house 40-song family labels already planned in the spec (PR-7). |

**Do not use** (licence): Ballroom, Hainsworth, RWC-Pop, MTG-Jamendo, DALI, MUSDB18-lyrics, DAMP, AcousticBrainz Genre, the
Spotify explicit flag. Do not quote GTZAN.

**Cost and compute.** Everything above runs on CPU: Beat This `small0` and `final0`, our key estimator, `mir_eval` scorers, FMA
clip decoding. No paid GPU is needed. Only Whisper on a larger lyrics set would be slow on CPU; JamendoLyrics-13 and the 10 in-house songs are small.
Audio acquisition is the real cost: Harmonix and SALAMI tracks must be bought or owned.

**Where the set leaves gaps.** Tempo and key accuracy on the *clean* tier is only measurable on Harmonix tempo (BPM per track is in
its `metadata.csv`) and Candombe; EDM tempo and key rest on Tier 2. Arabic has no external reference at all. A score on these sets
says nothing about customer music; it says the method works on this music, with these limits.

### B.5 Explicit-word detection: honest answer

We found **no public dataset with audio and word-level explicit labels**, and no Arabic one. The Spotify flag is a track-level label
under a policy that restricts ML use. Rospocher's lyrics sets are text only with no stated licence. So the claim "we remove listed
explicit words" can be proven only on our own labelled songs, plus the residual re-transcription check in the spec. The spec's wording
("edited to remove listed explicit words", never "guaranteed clean") stands.

---

## C. Label-free checks (consistency tests)

These need no human labels. They do **not** prove accuracy: they catch inconsistency, so a pass means "self-consistent", not "right".
Thresholds below are starting points to tune on songs 01–40, and each is a heuristic.

| # | Check | Method | Catches | Starting threshold |
|---|---|---|---|---|
| 1 | **Beat grid vs drum onsets** | Onsets from the drums stem (spectral flux); median and spread of (nearest onset − grid beat) | grid offset, wrong tempo, wrong phase | median |offset| ≤ 20 ms; spread ≤ 25 ms (we already compute spread; spec §3.3 `drum_offset_range_ms`) |
| 2 | **Kick on beat 1** | Kick-stem energy at downbeats vs other beats in a bar | downbeat on the wrong beat | downbeat bins carry the top kick share in ≥ 70 % of bars (house/techno; not for syncopated genres) |
| 3 | **Two-halves tempo** | Fit tempo on the first and second half separately | drift, a tempo change the static grid hides | Δ ≤ 0.5 % for `static` tracks |
| 4 | **Octave agreement across methods** | Beat This tempo vs an independent estimator (e.g. our comb fit, librosa); ratio within 0.5 %, 2× or ½× | half/double errors | any 2× or ½× ratio sets `octave_ambiguous` |
| 5 | **Window consistency** | After window folding, the BPM is inside its genre window, or the alternate is | wrong octave correction | report rate by family |
| 6 | **Bar-grid periodicity** | Downbeat spacing equals `beats_per_bar × period` except at recorded phase shifts | spurious bar changes | zero unexplained shifts in `static` tracks |
| 7 | **Key stable across sections** | Estimate key per section (each ≥ 20–30 s) and compare to the whole-song key by circle-of-fifths distance | wrong key, unflagged modulation | ≥ 80 % of sections within 1 step (relative major/minor counts as 0); otherwise `changes` or `ambiguous` |
| 8 | **Key invariant to transposition** | Shift pitch by ±n semitones (resample), expected key moves by n | method bias, profile errors | exactly n in ≥ 95 % of tests (needs a clean pitch shift) |
| 9 | **Key vs bass-stem tonic** | Most frequent bass pitch class vs reported tonic or its relative | wrong tonic | agree in ≥ 80 % of tracks, a rate to report, not a hard fail |
| 10 | **Re-encode stability** | Same song as WAV, MP3 128 k, AAC, 44.1 vs 48 kHz, ±1 dB gain, 30 ms leading silence added | fragile analysis | BPM Δ ≤ 0.1 %, beats shift ≤ 10 ms after removing known offset, key identical, section starts ≤ 1 bar |
| 11 | **Stem round-trip** | Analyse the mix and the sum of our own stems; compare | stem-separation artefacts leaking into analysis | beats within 10 ms, same key |
| 12 | **Section boundaries on bar lines** | Every section start is a bar start (and a 4-bar multiple for 4-on-the-floor) | mis-aligned sections | 100 % bar-aligned; ≥ 80 % 4-bar-aligned in dance tracks |
| 13 | **Repeat consistency** | Sections with the same label have high chroma and lyric-text self-similarity | wrong labels | mean similarity of same-label pairs > different-label pairs |
| 14 | **Section novelty vs energy** | Boundaries coincide with peaks of an independent novelty curve (spectral or chroma change) | invented boundaries | share of boundaries within ±1 bar of a novelty peak |
| 15 | **Genre stability** | Genre on the first and second half and on a 30 s centre clip agree | unstable label | top-1 agrees in ≥ 90 % |
| 16 | **Lyrics: ASR repeatability** | Transcribe twice (different chunking, small speed change ±3 %); word-timing and word-set agreement | unstable words (the 340 / 334 / 344 spread in `docs/GPU-TEST.md`) | word overlap ≥ 90 %, timing ≤ 100 ms |
| 17 | **Explicit residual** | After the clean edit, re-transcribe; no listed word remains. Also run on synthetic tracks with a spoken word planted at a known time | missed spans, and a measured recall on planted words | planted-word recall reported per language |
| 18 | **Waveform ↔ audio** | Re-decode the stored waveform columns; RMS within quantisation error; column timing = duration × rate | encoding bugs | in the spec's PR-5 tests |

Self-consistency across methods (checks 3, 4, 9, 14) is stronger when the two methods are independent. Where the two share the
same front end (both use the same stems), a pass can hide a shared error. Say so in each measurement note.

---

## D. Items to re-verify once the blocked hosts are reachable

1. rekordbox 7.2.16 manual: BPM-range choices, what Auto does, High Precision cost, phrase 4-beat requirement, key display, waveform types.
2. Serato Analysis-setting and Beatgrid articles; the key blog; Traktor "preferences" page (range values, Camelot).
3. Vendor pages for Engine DJ, VirtualDJ, djay, Mixed In Key (all four were unreachable).
4. Zenodo licence fields: GiantSteps Key (1095691), MTG Key (1101082), Candombe (6533068), RWC (18656623), Beat This spectrograms (13922116).
5. Paper tables: Beat This (Tables 1–3), Korzeniowski & Widmer 2018 key, Schreiber & Müller 2018 tempo, allin1 structure results, Durand 2023 alignment, Sturm 2013 fault counts.
6. Hugging Face licences for JamendoLyrics and Jam-ALT; Spotify Developer Policy text.
7. Per-track licences in FMA `tracks.csv`: count how many of the Electronic, Hip-Hop and International tracks are not NC/ND.
8. A written reply from the GiantSteps authors.

## E. What this document does and does not establish

It shows what the main DJ tools document about their analysis (little about methods; mostly settings), which public sets exist,
what their licences appear to say, and which self-consistency checks we can run without labels. It does **not** establish that
any figure quoted is current, that any tool's behaviour is as the snippets summarise, or that any licence reading is legally safe.
Nothing here is **implemented**, **measured** on our songs, or **listened**.
