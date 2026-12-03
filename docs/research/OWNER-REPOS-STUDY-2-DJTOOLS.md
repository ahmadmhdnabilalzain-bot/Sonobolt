# Study 2: eleven DJ-software repositories the owner named (3 Dec 2026)

Research note, **no code copied**, no ledger or checklist edit (the coordinator records the owner's instruction).
Follows `docs/research/OWNER-REPOS-STUDY-2026-12-03.md` (PR #347). Words used strictly (AGENTS.md):
*implemented* = code and tests exist; *measured* = a number on named songs; *listened* = the owner accepted it.
**Nothing below is measured or listened by us.** Every "idea" is an unmeasured proposal. Every accuracy figure quoted
from a repo is that repo's own claim, on its own songs, against a reference that is itself another DJ app.

## Method and limits

- Ten repos were shallow-cloned (`--depth 1`) into a scratch folder outside this repository and **read only**. Nothing was
  installed, built or run; no script or binary from any repo was executed. Repo text was treated as data.
- **`Gostox/pioneer-dj-rekordbox-nobaron` was not cloned and not read**, see section 5.
- The REST API was refused for these repos in this session, so stars, forks and commit counts are **not available**. "Activity" is
  the date of the last commit on the default branch (from the clone). A shallow clone shows no history, so commit counts are unknown.
- The rekordbox licence text was read from `https://rekordbox.com/en/license-agreement/` (English, "Last Updated: 2025/03/04")
  by a helper agent; quotes below are from its verbatim report. The other language versions and the Terms of Use were not read.
  File:function references were spot-read by one reader only: treat them as pointers.
- Comparison baseline: `docs/analysis/ANALYSIS-SPEC.md` (PR #337). PR-1 to PR-11 are that spec's plan.
- **This is not legal advice.** Section 4 reports what the documents say, nothing beyond.

## 1. One line per repo

| Repo | Last commit | Licence | Usefulness to us |
|---|---|---|---|
| `dylanljones/pyrekordbox` | 2026-11-13 | MIT | **High (reference).** Python reader/writer for rekordbox XML, ANLZ (beat grid, cues, waveforms, phrases) and `master.db`. Tested on rekordbox 5.8.6 / 6.7.7 / 7.0.9. |
| `chrisle/rbxport` | 2026-11-27 | GPL-2.0-or-later | **High for ideas, zero for code.** Library manager with an analysis crate scored against rekordbox's own grids on 155 tracks: the closest prior art to our label-free check. |
| `Gostox/pioneer-dj-rekordbox-nobaron` | not read | not read | **Not used** (section 5). |
| `mganss/CueGen` | 2023-09-12 | MIT | **Medium.** Automatic rekordbox cues from Mixed in Key cues or rekordbox phrases, snapped to bars. |
| `a-rich/DJ-Tools` | 2026-07-04 | GPL-3.0 | **Low.** Library, playlist and cloud-sync scripting on rekordbox XML. Nothing audio. |
| `Kyle-Hosman/xdj-az-mods` | 2026-11-09 | GPL-3.0 | **None.** Patches the firmware of a Pioneer deck; not studied. |
| `axel-molina/DiscNativePro` | 2026-12-03 | GPL-3.0 | **Low.** JUCE (C++) DJ player with a beat-grid editor, MIDI mapping, YouTube video decks. |
| `timkondratev/RekordJog` | 2025-05-15 | MIT | **None.** MIDI jog-wheel translator for rekordbox (Python). |
| `akshit40/AirBeatz` | 2025-08-20 | MIT (badge and `LICENSE`) | **None.** Webcam hand-gesture controller (MediaPipe) playing two WAV files. |
| `clm2609/VirtualDJ` | 2020-07-24 | GPL-3.0 | **None.** A student Angular/Web Audio DJ app; unrelated to the commercial VirtualDJ. |
| `beneaze/ClubCraft` | 2026-11-24 (v0.3.5) | MIT **or** Apache-2.0 (dual) | **High for the Mix product.** Rust DJ/mix studio: stems, beat grid, key, sections, auto cues, transition design, mashup finder. |

## 2. Licences (quoted)

| Repo | What the file says (first lines) | Consequence |
|---|---|---|
| pyrekordbox | `LICENSE`: "MIT License / Copyright (c) 2022-2025, Dylan Jones". README: "not affiliated with Pioneer Corp. or its related companies". | Code copyable with the notice. It is a dependency risk (rekordbox format changes) more than a legal one. |
| rbxport | `LICENSING.md`: "rbxport is licensed as a whole under GPL-2.0-or-later." Also vendors Rubber Band 4.0.0 (GPL-2.0-or-later). | **Do not copy code**; copying forces GPL on us. Ideas and published measurements only. |
| CueGen | `LICENSE`: "MIT License / Copyright (c) 2021 Michael Ganss". | Copyable with notice. Written in C#; we would re-implement. |
| DJ-Tools | `LICENSE`: "GNU GENERAL PUBLIC LICENSE / Version 3, 29 June 2007". | Ideas only. |
| xdj-az-mods | `NOTICE`: "GNU General Public License ... (GPL-3.0-only)". "No part of the deck's firmware is included here." | Not used. |
| DiscNativePro | `LICENSE`: "GNU GENERAL PUBLIC LICENSE / Version 3". | Ideas only (none worth it). |
| RekordJog | `LICENSE`: "MIT License / Copyright (c) 2023 timkondratiev". | Nothing to adopt. |
| AirBeatz | README badge "License: MIT"; `LICENSE` file present. Ships two full songs as `songs/*.wav` with no stated rights. | Do not reuse its audio. |
| VirtualDJ (clm2609) | `LICENSE.md`: "GNU GENERAL PUBLIC LICENSE / Version 3". | Nothing to adopt. |
| ClubCraft | `ATTRIBUTION.md`: "dual-licensed under MIT or Apache-2.0". `models/README.md`: weights are **not** in git. | Code copyable with notice. Model rows below. |

## 3. What each repo does that bears on us

### 3.1 pyrekordbox (MIT)

- **XML** (`pyrekordbox/rbxml.py`): read/write of rekordbox's official "export collection" XML. Per its docs the track node has
  `AverageBpm`, `Tonality`, `TEMPO` children (`Inizio`, `Bpm`, `Metro`, `Battito`: tempo anchors, not every beat) and
  `POSITION_MARK` cues. **No phrases in XML.**
- **ANLZ** (`pyrekordbox/anlz/`): parses `.DAT`/`.EXT`/`.2EX`: `PQTZ` beat grid (per beat: number 1 to 4, tempo, time in ms),
  `PQT2`, `PCOB`/`PCO2` cues and loops, `PWAV`/`PWV2` to `PWV7` waveforms, `PSSI` song structure (phrase kind and mood). Key: no
  dedicated tag in the tag list we read; key lives in the database and XML (`Tonality`).
- **`master.db`**: encrypted with SQLCipher. The docs say the key must be extracted from the rekordbox executable with a debugger
  (x64dbg walkthrough) or fetched with `python -m pyrekordbox download-key`. See section 4: **we do not need this and should not use it**.
- **PSSI masking**: its `file.py` documents that the PSSI tag "that rekordbox 6 *exports* is garbled with an XOR mask"
  and unmasks it. Exported (USB) files only, per its comment; not verified by us for the local library.

### 3.2 rbxport (GPL-2.0-or-later)

- `crates/rbl-analysis`: offline tempo, grid, key, waveform DSP in Rust (70 to 180 BPM, 4/4, "tuned for electronic music"). Its
  README states phrase labels and vocal detection are **unimplemented**, and that the waveform is "an empirical approximation, not
  byte-identical rekordbox DSP".
- **The evaluation rig is the relevant part.** `docs/validation/reference-playlist.md`: playlist of 155 tracks, 4/4, 123 to 178 BPM,
  "each analysed by rekordbox and its grid checked or set by hand". A read-only example caches rekordbox's BPM, key and `PQTZ`
  grid next to decoded audio and scores: **bpm** within 0.05 BPM, no octave folding; **downbeat** offset modulo a bar within 25 ms;
  **grid** at least 98 % of rekordbox's beats have one of ours within 25 ms with the same beat number; **key** same name as rekordbox.
  It also evaluates downbeat on rekordbox's own grids "so it is judged apart from our grid". Its docs say historical scores "do
  not establish current accuracy".
- Also: `rbl-anlz` (ANLZ parse and author), `rbl-pdb` / `rbl-onelibrary` (USB export databases), `rbl-difftool` (snapshot
  rekordbox's database before and after one action to learn what it changes; read-only, captures kept private). Policy text
  (`rekordbox-parity-decisions.md`) says it matches "Rekordbox quirks when evidence supports them", "including device-specific
  behavior revealed by reverse engineering". That is the author's stance, not ours.
- Calibration target is rekordbox (like vynull in study 1): do not adopt rekordbox as ground truth (spec row 1).

### 3.3 CueGen (MIT, C#)

- Creates rekordbox memory or hot cues from **Mixed in Key** cue points (read from Serato-style ID3 tags) or from **rekordbox
  phrases** (`--phrase`): `Generator.cs:GetPhraseCuePoints` reads the `PhraseTag` from the ANLZ `.EXT`, groups phrases by kind
  (intro, verse, bridge, chorus, outro, up, down), drops groups shorter than a minimum length in bars, orders by a configurable
  priority, and takes up to a maximum number of cues.
- Options worth knowing: minimum distance in bars to existing cues (default 4), cap per track (default 8), "snap cue points to the
  nearest bar" (default on), cue colour by energy level or phrase, optional intro/outro as active loops, removal of everything it
  made, database backup before each run. It writes **directly into the rekordbox database** with rekordbox closed.
- No audio analysis of its own: it needs rekordbox's grid and phrases or Mixed in Key's cues.

### 3.4 DJ-Tools (GPL-3.0, Python)

- Works on the **exported XML**, not the database ("must import those tracks and / or playlists to realize the changes").
  Features: boolean-algebra playlist combiner on tag selectors (genre, year, label, key), playlist shuffling, copy playlists,
  Spotify and Reddit playlist building, cloud sync of music files, audio standardisation (to MP3 with consistent tags).
- Conventions: multiple genres in one tag separated by "/"; key tags expected from Mixed in Key. Its guide says Mixed in Key's key
  analysis is "much better" than rekordbox's: an author opinion with no data; do not rely on it.
- No beat, phrase, waveform or transition work.

### 3.5 ClubCraft (MIT or Apache-2.0, Rust)

- **Product shape equals our Mix product**: stem separation, per-track beat grid, key, energy, sections, eight automatic hot cues
  (Start, Mix In, Vocal, Build, Drop, Break, Mix Out), set ordering ("Harmonize": simulated annealing over Camelot key, tempo and
  energy arc), transitions with per-stem curves, mashup finder, WAV render.
- **Self-reported evaluation** (README; `crates/analysis/examples/eval.rs`): 137 real tracks, reference = **DJ.Studio's and
  Mixed in Key's stored results** read from the DJ.Studio library: BPM within 0.05 99.3 %, beat phase within 15 ms 98.5 %,
  downbeat 96.3 %, key exact-or-relative 86.9 %. These are agreement with other software, on the author's tracks, after tuning on
  the same set ("tuned and checked against"): **not accuracy, and probably optimistic**.
- **Beat grid** (`beatgrid.rs`): SuperFlux-style onset strength (172 fps) on the drums stem plus low band; comb over 1, 2, 4, 8
  beat lags times a log-Gaussian tempo prior (124 BPM, 0.6 octaves), folded to 85 to 175; global constant-grid fit by folding the
  envelope modulo the period into a 96-bin phase histogram and a circular-coherence search with outlier-rejecting least squares;
  **on-beat versus off-beat** from kick-body, clap and hat band energy at the beat versus half-way ("132/132 on the reference
  set"); BPM snap to integer or .5 when within 0.03 BPM and the profile stays sharp; downbeat assumes **the first beat with music
  is beat 1** ("dance tracks start on a downbeat"). Constant grid only.
- **Key** (`key.rs`): 16384-point STFT, tuning estimate, chroma from `bass + other + 0.5 * vocals` with stems, EDM key profiles
  (blend of Sha'ath's KeyFinder and Faraldo's EDMA); bass chroma weight **0 because it hurt** on their reference.
- **Sections** (`structure.rs`): per-bar features including stem activities; dynamic programming over bars with boundaries on
  8-bar lines free, 4-bar lines cheap, others costly; labels Drop = drums + bass + at least 85 % of loudest section, and so on.
- **Cues** (`cues.rs`): the slot table is idea 5 in section 6; Mix In/Out on 16 or 32-beat lines so the studio can align one track's
  mix-in to the previous track's mix-out.
- **Mashup** (`mashup.rs`, `docs/mashup-research.md`): per-bar vocal/bass/melody chroma, interval consonance, masking penalty in
  the 300 Hz to 3.4 kHz band, residual-vocal penalty, drop-placement preference; cites AutoMashUpper (Davies 2014) and Lee et
  al. (ISMIR 2015). Notes that stem bleed "cannot be removed by an amplitude threshold".
- **Loudness** (`loudness.rs`): BS.1770-4 K-weighting with 400 ms blocks, -70 LUFS absolute and -10 LU relative gates.
- **Models** (`ATTRIBUTION.md`, `models/README.md`): Demucs v4 htdemucs / ft / 6s "MIT"; Mel-Band RoFormer vocal checkpoint
  (KimberleyJSN) "MIT"; All-In-One (Harmonix) "MIT"; COCOLA "MIT, see the note": trained on MoisesDB, "licensed for
  non-commercial research only". Those are the repo's statements; our own check is in `docs/stems/LICENCE-SAFE-SET.md`.
- **Provenance flag**: `docs/clean-room.md` records that in October 2026 parts of its DJ.Studio importer "had been derived from
  reading DJ.Studio's bundled JavaScript" and were removed. Its code is now declared clean, but we take **ideas and published
  algorithms only**, and nothing from `interop/`.

### 3.6 The four unrelated repos

- **DiscNativePro**: JUCE DJ player (Spanish docs), beat-grid editor, MIDI learn, sampler, YouTube video decks (WebView). Its
  beat detection was not read in depth (the README says "precise BPM and beat grid in real time", no numbers). YouTube playback is a
  terms-of-service matter for them, not a feature for us.
- **xdj-az-mods**: root and mod loader for the XDJ-AZ deck: "This modifies your XDJ-AZ's firmware." Stems are rendered on the
  desktop and loaded on the deck. Firmware patching is outside our scope and was not studied.
- **RekordJog**: Python MIDI translator so third-party controllers drive rekordbox 6/7; copies mapping files into rekordbox's
  install folder. Nothing for us.
- **AirBeatz** and **VirtualDJ (clm2609)**: a demo and a thesis project; no beat, key or phrase work worth reading.

## 4. Can pyrekordbox or rbxport give us rekordbox's grid, key and phrases as a reference?

**Technically: yes, on the owner's own machine, with a rekordbox install.** Not possible in the cloud: rekordbox must analyse the audio
first (CueGen's README: tracks "should already have been analyzed by Rekordbox"). Then:

| Quantity | Where it is | Needs the encrypted DB key? |
|---|---|---|
| BPM, tempo anchors, key (`Tonality`), cues | rekordbox's own **File > Export Collection in xml format** | **No** |
| Every beat with its bar position (`PQTZ`), cues, waveforms | `.DAT` ANLZ file per track (documented format, public specs) | **No** |
| Phrase kinds and boundaries (`PSSI`) | `.EXT` ANLZ file; the exported-to-USB copy is XOR-masked per pyrekordbox's comment | No for the local copy, **unverified**; masking applies to exported copies |
| Key as rekordbox stores it, track-to-file mapping | `master.db` | **Yes (SQLCipher)**; XML gives the same facts without it |

So the route that **avoids every encryption or masking step** is: rekordbox analyses the files, the owner exports the collection XML
(official, documented feature) and we read the local ANLZ `.DAT` and `.EXT` files. Either pyrekordbox (MIT) or a small reader we write
from the public format specs does that. **Do not use `master.db` unlocking** (debugger key extraction or `download-key`) and do not
read PSSI from USB exports (the XOR mask) unless the owner takes advice first.

**What the EULA says** (`rekordbox.com/en/license-agreement/`, "Last Updated: 2025/03/04", AlphaTheta Corporation; quotes verbatim):

- Licence is personal: "a limited, personal, non-exclusive, non-transferable, license" (2.1) "to access and use the Program only for
  Your personal purpose in accordance with this Agreement and the Documentation" (2.1(a)).
- "You will not modify, reverse engineer, disassemble or decompile the Program," with an exception "to the extent expressly permitted by
  applicable law" that applies only after written notice and only if the activity will not create software or a service "substantially
  similar in its expression to any part of the Program" (2.2(g)).
- "You will not circumvent any technology used by AlphaTheta, its licensors, or any third party." (2.2(b)) and "Not to bypass or decode
  digital rights management technology implemented into the Program;" (4.1(b)).
- "You will not translate, sublicense, rent, lease or lend the Program" "or use it for third-party training, commercial time-sharing or
  service bureau use" (2.2(e)).
- Governing law: "the laws of Japan" (11.4), with arbitration (12).
- **Not found** in the text we read: any clause on file formats, reading the analysis files or the exported XML, using the Program's
  analysis output, competing products, or interoperability. Also not found as a separate clause: rights in analysis output (3.3 and 3.4
  concern "Your Content" and "Your use of the Program").

**What that supports, and what it does not (no guessing beyond the text):**

1. Running rekordbox normally on our own files and reading the XML it exports or the analysis files it writes involves **no reverse
   engineering of the Program** and no clause we found forbids it. The XML export is an advertised feature.
2. Decrypting `master.db` by extracting its key from the executable with a debugger plausibly touches 2.2(g) and 2.2(b)/4.1(b)
   ("circumvent", "decode"). We make **no finding** either way; the safe course is to avoid it, and it is unnecessary.
3. Unmasking the XOR-garbled PSSI in USB exports is an obfuscation step; same advice.
4. The licence is for "personal purpose". Whether a company running rekordbox to produce comparison numbers for a commercial
   product is within that is **not settled by the text**; it is a question for the owner, AlphaTheta, or counsel. Mitigation, not a
   cure: the reference numbers would be internal measurements, never shipped, never redistributed, and no rekordbox data in the repo
   (consistent with DJAI-037).
5. A subscription tier may add terms: the page has a separate "rekordbox SUBSCRIPTION TERMS" annex; its details were not analysed.

**Limits of the reference even if clean:** rekordbox's grid is one algorithm's output, not truth (spec row 1). Its beat grid is mostly
constant tempo; its key and phrase labels have unknown accuracy; rbxport itself hand-corrected grids on its 155 tracks. Use rekordbox as a
**second opinion**: report disagreement rates and look at the disagreements, never tune our constants to match it.

## 5. Not used

- **`Gostox/pioneer-dj-rekordbox-nobaron`**: not cloned, not read. The name suggests a licensing bypass of commercial software; if so we
  will not use it: no binaries downloaded and no study of the bypass, because we do not circumvent licensing and doing so would conflict
  with the EULA clauses above.
- **xdj-az-mods** (firmware patching) and the `master.db` key-extraction instructions in pyrekordbox (section 4) are likewise recorded
  as not for us.

## 6. Adoptable ideas, mapped to the plan

Effort: S <= 1 day, M about 2 to 4 days, L > 4 days (the spec's scale). "Re-implement" = we write our own from the idea; **no code is
copied in this PR**.

| # | Idea | Source | Goes to | Effort | How |
|---|---|---|---|---|---|
| 1 | **Reference-agreement check against rekordbox on the owner's PC**: export XML, read ANLZ `PQTZ`, score BPM within 0.05, downbeat offset mod bar within 25 ms, grid beats within 25 ms with same beat number, key name, **reported as agreement and as a list of disagreements, not as accuracy**. Needs the owner to run rekordbox once on a chosen set; only aggregate numbers return to the repo. | rbxport `reference-playlist.md` (metric definitions); pyrekordbox (XML/ANLZ format) | PR-11 (label-free check), reads our PR-2 grid and PR-4 key | M | Re-implement scorers (they are in PR-11 anyway); readers from public format specs, or MIT pyrekordbox as a dev-only tool on the owner's PC. Do not copy rbxport (GPL). |
| 2 | **Key score with relation buckets** (exact, relative, fifth) as ClubCraft reports; matches the `ambiguous` and `runner_up.relation` fields of the PR-4 record, so the checker can say "disagrees only by relative/fifth". | ClubCraft README; spec section 2 | PR-4, PR-11 | S | Re-implement. |
| 3 | **Section-boundary comparison with rekordbox phrases** (`PSSI`) as a label-free check of PR-6 boundaries (F1 at a tolerance, both on bar lines). Labels differ (their mood/kind vs ours), so compare boundaries only. | CueGen (phrase kinds, min length); pyrekordbox `PSSI` | PR-6, PR-11 | S-M | Re-implement; local `.EXT` only. |
| 4 | **Bar-line cost in section segmentation**: boundaries free on 8-bar lines, cheap on 4-bar, costly elsewhere, inside a dynamic programme over bar features. Complements study 1 idea 6; test as a cross-check against our repetition-based sections. | ClubCraft `structure.rs` | PR-6 | S-M | Re-implement; measure on PR-11 sets first. |
| 5 | **Auto-cue slot table for the Mix product**: Start, Mix In (phrase line, at least 32 beats before first drop or vocal), Vocal, Build/Break, Drop, Main break, second drop/Outro, Mix Out (outro start or 32 to 64 beats before the end), all on downbeats. Our PR-6 sections feed it. | ClubCraft `cues.rs`; CueGen (min bar distance, cap, snap) | Mix product (after PR-6); not in PR-1 to PR-11 | M | Re-implement. Cues are heuristic placements, not measured accuracy. |
| 6 | **Mix-point alignment rule**: Mix In and Mix Out on 16 or 32-beat lines from the same anchor so the next track's Mix In meets the previous Mix Out without manual work. | ClubCraft `cues.rs` | Mix product transitions (see `docs/TRANSITION-STUDY.md`) | S | Re-implement. |
| 7 | **Set ordering** by Camelot key, tempo and energy arc using simulated annealing over the whole set. Our `setplan` has Camelot distance and tempo gap; the global optimiser is the new part. | ClubCraft README | Mix product | M | Re-implement. |
| 8 | **On-beat versus off-beat test from kick, clap and hat band ratios** (`kick + claps - hats`) as an extra half-beat check; their "132/132" is on their own set, unmeasured on ours. | ClubCraft `beatgrid.rs` | PR-2 half-beat disagreement flag (with study 1 idea 11) | S | Re-implement; test against our drum-hit data. |
| 9 | **Folded phase histogram (equivalent-time sampling)** for sub-frame phase of a constant grid, with circular-coherence combination of segments (angles doubled). Candidate for the PR-2 static-mode fit; study 1 idea 12 (circular mean) is the same family. | ClubCraft `beatgrid.rs` | PR-2 | S-M | Re-implement; adopt only if it beats our least squares on held-out drum hits. |
| 10 | **Key front end**: harmonic signal from non-drum stems, 16384-point STFT, tuning estimate, EDM profiles (KeyFinder and EDMA blend); **bass chroma weight 0 because it hurt**. A second profile set to try in PR-4. | ClubCraft `key.rs` | PR-4 | S | Re-implement; their profiles' own licences must be checked first (Sha'ath, Faraldo). |
| 11 | **Mashability scoring** per bar: vocal-over-instrumental consonance, masking in the 300 Hz to 3.4 kHz band, residual-vocal penalty, placement preference for drops; asymmetric ("vocals of A over instrumental of B"). A future Mix or mashup feature. Avoid the COCOLA re-ranker (MoisesDB non-commercial training data). | ClubCraft `mashup.rs`, `mashup-research.md` | Mix product, later | L | Re-implement from the cited papers. |
| 12 | **Export our grid, key and cues to rekordbox through the XML import path** (official, documented), not `master.db` or USB databases. XML carries tempo anchors and cues but no phrases. A product decision; study 1 idea 13 covered the heavier USB route. | pyrekordbox XML docs; DJ-Tools (XML round trip) | Mix product only if the owner asks | M | Re-implement from the documented XML format. |
| 13 | **Genre as slash-separated multi-value** (primary/secondary) for display, matching how DJ libraries store it. | DJ-Tools conventions | PR-7 display, PR-10 | S | Re-implement. |
| 14 | **Safety habits for any file we write into a DJ library**: back up first, dry run, one-command removal of everything we created, tag our items so they can be removed. | CueGen options; pyrekordbox CAUTION | idea 12 | S | Re-implement. |
| 15 | **Loudness**: BS.1770-4 K-weighting with 400 ms blocks and -70 LUFS / -10 LU gates is standard; confirms our measurement approach for mastering and Mix level matching. No new idea. | ClubCraft `loudness.rs` | Mastering | S | Standard; use our own implementation or `pyloudnorm`. |

Cautions:

- Ideas 8 to 10 are unmeasured on our material. ClubCraft's "first beat with music is beat 1" downbeat rule is wrong for tracks that do
  not start on a downbeat; **do not adopt it**.
- ClubCraft's and rbxport's headline numbers are agreement with another application, tuned on the same files: a circular check.
  Our PR-11 should keep rekordbox agreement as a **separate column** from public-dataset accuracy.
- Model rows in ClubCraft's `ATTRIBUTION.md` are the repo's statements; none is cleared by this note.

## 7. What they do worse than we do (do not regress)

- **Grid**: ClubCraft and rbxport fit one constant tempo with no per-beat confidence; ours uses Beat This with a tempo curve and a
  static/dynamic mode decision (spec PR-2). Keep it.
- **Downbeat**: ClubCraft's rule above; ours is a weighted vote.
- **Phrases**: rbxport has none implemented; CueGen has none of its own.
- **Key**: rbxport and ClubCraft report one global key; ours records margin, runner-up and ambiguity.
- **Lyrics, explicit words, clean edits (PR-8, PR-9)**: none of the eleven handles them.

## 8. Open points for the coordinator

1. **Owner decision**: is the owner willing to run rekordbox on a chosen set and share only aggregate agreement numbers? If yes, idea 1.
   If the owner wants a firm answer on commercial use of rekordbox analysis, that needs AlphaTheta or counsel (section 4, point 4).
2. **Local ANLZ masking** (PSSI) is unverified; confirm on the owner's machine before relying on phrase comparison.
3. **Unread**: the non-English EULA versions, Terms of Use, subscription annex details, and the nobaron repo (by design).
4. Stars, forks and commit counts for all eleven are missing (API refused); fill in later if wanted.
