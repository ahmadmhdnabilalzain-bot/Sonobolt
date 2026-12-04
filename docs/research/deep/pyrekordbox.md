# Deep dive: pyrekordbox (rekordbox ANLZ, master.db, XML) — 3 Dec 2026

Status: **research only. Nothing here is built.** Written for the coordinator and owner; no code was copied.

## 0. What was read, and how

- **Repo**: https://github.com/dylanljones/pyrekordbox, shallow clone at commit `50b4604` (cloned 3 Dec 2026 into a scratch folder outside our repo). Treated as data; **nothing from it was run or installed**.
- **Files read**: `pyrekordbox/anlz/structs.py` (331 lines), `anlz/tags.py` (604), `anlz/file.py` (251), `masterdb/models.py` (1,652), `masterdb/database.py` (parts), `masterdb/smartlist.py` (372), `rbxml.py` (1,472, tags and elements), `onelibrary/models.py` (911, tables), `mysettings/structs.py` (282), and the format notes `docs/source/formats/{anlz,db6,xml}.md`.
- **Our side**: `src/djai/lean/{grid,phrases,waveform,setplan,upgrade,levels,loudness,fills}.py`, and `docs/analysis/ANALYSIS-SPEC.md` (PR #337) for `analysis_record/1`.
- **Limits, stated plainly**
  1. I had **no real rekordbox files**. Every statement about what rekordbox "does" comes from pyrekordbox's reverse-engineered structs and notes. Fields the repo calls "unknown" are listed as unknown here, not guessed.
  2. Nothing below was measured on our songs. "Ours is better" means "we store more precision or more information", judged from code, not "our results are more accurate".
  3. The repo's docs and code disagree in a few places (marked **[discrepancy]**); I quote the code.
  4. Line numbers are in this commit.

**One-paragraph conclusion.** pyrekordbox shows that a pro DJ app treats as *essential output*: a per-beat grid with tempo, **phrases with a track-level "mood" and fill-in markers**, **hot cues, memory cues, loops and fade-in/out markers**, a **150-columns-per-second three-band waveform**, a **per-track auto-gain and peak** value, a **vocal-activity curve**, a **censor list** (time spans for clean edits), the **analysis tier and a "locked" state**, and plain file facts (codec, bit rate). We already match rekordbox on grid, 3-band waveform, phrases and auto cues, and our data is usually richer. We **lack**: a loudness/peak/auto-gain block, a segmentation rule for the tempo map, a headline BPM for dynamic tracks, content start/end, loops and cue kinds, fill-in detection, a track mood, a censor-span list, a vocal timeline in the record, file facts, a notion of analysis lock, and any export. 24 findings follow; the top 5 are at the end (§6).

---

## 1. rekordbox data → `analysis_record/1` (field map)

`have` = the record already has it (via an existing cache), `partial` = some of it, `MISSING` = no field. Column "ours" names the file.

### 1.1 ANLZ tags

| Tag (file) | What it holds (pyrekordbox source) | analysis_record/1 field | Status |
|---|---|---|---|
| **PQTZ** (.DAT) `structs.py:20-35` | per beat: beat-in-bar (1–4), tempo ×100 (uint16), time in ms (uint32) = 8 B/beat | `beat_grid.beats`, `downbeats`, `downbeat_beat_index`, `tempo_map` | have (richer: float seconds, 3/5/6-beat bars) |
| **PQT2** (.EXT) `:37-58` | 2 header tempo entries + 2 B per beat (first byte 0–3, second unknown) | — | unknown meaning; skip (§5) |
| **PCOB** (.DAT, .EXT) `:61-92` | cues: memory list (type 0) and hot list (type 1); each: hot index, status (0 / 4 = active loop), kind single/loop, time ms, loop end ms | `hot_cues` in `analysis.json` (`upgrade.py:522`); not in the record schema | partial |
| **PCO2** (.EXT) `:96-130` | adds colour id + RGB, UTF-16 comment, **loop length as numerator/denominator**, more than 3 hot cues | cue `name`, `colour` (`phrases.py:246`); no loops | partial |
| **PSSI** (.EXT) `:226-264` | **mood** (1 high / 2 mid / 3 low), `end_beat`, `bank` (0–8, user lighting style), per phrase: index, **start beat**, kind (1–10), flags k1–k3, extra beats for "Up 3", **fill flag + fill start beat** | `sections[]` (label, bars, seconds, score) | partial: no mood, no fill, no beat index, no content end |
| **PWAV** `:178` / **PWV2** | 400-column preview; byte = 5-bit height + 3-bit "whiteness" (`tags.py:121-129`) | `waveform.levels.overview` (1,200 columns) | have (richer) |
| **PWV3** `:195` | detail, 1 B/entry, **150 entries per second** (docs `anlz.md`, 75 frames × 2) | `waveform.levels.detail` (150/s) | have |
| **PWV4** `:206` | colour preview, 6 B × 1,200 columns | `waveform.levels.overview` | have (richer) |
| **PWV5** `:217` | colour detail, 2 B/entry: 3-bit R, 3-bit G, 3-bit B, 5-bit height (`tags.py:526-541`) | `waveform.levels.detail` | have (richer; theirs is 3× smaller, finding 9) |
| **PWV6 / PWV7 / PWVC** (.2EX) `:266-290` | 3 B/entry; PWV7 header constant = 150 per second. **pyrekordbox does not decode them.** My inference: one byte each for low / mid / high, i.e. rekordbox's own 3-band waveform | `waveform` | have (same idea, plus peaks) |
| **PVDI** `:147-153` | "vocal detection": a byte array of confidences; resolution not stated, returned raw (`tags.py:427-430`) | `bars.vocal_active` in `analysis.json`; **not in the record** | MISSING in record |
| **PVBR / PVB2** `:166-176`, `tags.py:375-418` | seek index: PVBR 400 × uint32 (VBR); PVB2 (FLAC) 400 sparse entries {sample, byte offset, frame samples} | — | MISSING (finding 19) |
| **PPTH** | file path, UTF-16BE | `source.sha256` | ours better (finding 24) |

### 1.2 master.db (`djmdContent` etc.)

| Column / table (`models.py`) | Meaning | analysis_record/1 | Status |
|---|---|---|---|
| `Title`, `ArtistID`→`djmdArtist`, `AlbumID`, `RemixerID`, `ComposerID`, `Lyricist`, `LabelID`, `Subtitle`, `ISRC`, `ReleaseYear`, `ReleaseDate`, `TrackNo`, `DiscNo` (`:608-826`) | tags | `metadata.title`, `artist`, `album` | partial: no remixer, label, year, ISRC, subtitle/mix name |
| `BPM` (int; OneLibrary names it `bpmx100`, `onelibrary/models.py:307`) | average BPM | `bpm.value` | have; **headline for dynamic tracks undefined** (finding 3) |
| `Length` (seconds) | duration | `source.duration_s` | have |
| `KeyID`→`djmdKey` (`ScaleName`, `Seq`) `:1090` | one lookup row per key + sort order | `key.*` | have; no sort order, no Open Key (finding 15) |
| `GenreID`→`djmdGenre` | genre name | `genre.family` | have (13/40 accurate, spec row 5) |
| `ColorID`→`djmdColor` (`ColorCode`, `SortKey`, `Commnt`) | user colour tag | — | user data, not analysis (finding 17) |
| `Rating` (0–5; XML 0–255 in steps of 51, `rbxml.py:33`) | user rating | — | user data |
| `DJPlayCount`, `Commnt`, `MyTags` (`djmdMyTag`, `djmdSongMyTag`) | user data | — | user data |
| `Analysed` (`db6.md:335-337`: 0 none, 105 standard, 121 advanced, 233 locked — marked "guessing" by its author) | analysis tier + lock | `engine.precision` | partial: no lock (finding 17) |
| `DisableQuantize` | per-track quantize switch | — | not needed |
| `FileType` (`:177-196`: MP3 1, MP4 3, M4A/AAC 4, FLAC 5, ALAC 6, WAV 11, AIFF 12, video 16), `BitRate`, `BitDepth`, `SampleRate`, `FileSize` | file facts | `source` has only sha256, duration, rate, channels | MISSING (finding 20) |
| `djmdMixerParam` `:1139-1210`: `GainLow/High`, `PeakLow/High` | **auto gain and peak**: float32 linear factor split into two 16-bit halves; dB = 20·log10(factor) (≤ 0 → −∞) | none | **MISSING** (finding 16) |
| `djmdCue` `:827-889`: `InMsec`, `OutMsec`, `Kind`, `Color`, `ColorTableIndex`, `ActiveLoop`, `Comment`, `BeatLoopSize`, plus frame/MPEG seek fields | cues in the DB | `hot_cues` | partial (finding 10) |
| `djmdActiveCensor` `:481-507`: `InMsec`, `OutMsec`, `Info`, `ParameterList` | **censor spans** (clean edit) | `lyrics.explicit_spans` | partial (finding 14) |
| `djmdHotCueBanklist`, `djmdSongHotCueBanklist`, `hotCueBanklistCue` | named, reusable hot-cue sets | — | not needed (§5) |
| `djmdRelatedTracks` (`Criteria` text), `OneLibrary.recommendedLike` (`content_id_1`, `content_id_2`, `rating`, `:860`) | related / recommended tracks | — | not needed (§5) |
| `smartlist.py` filter properties (`:48-71`) | what a DJ filters by | — | finding 21 |

### 1.3 Rekordbox XML (`rbxml.py`)

| XML element / attribute | Meaning | Our source | Status |
|---|---|---|---|
| `TRACK`: `TrackID, Name, Artist, Composer, Album, Grouping, Genre, Kind, Size, TotalTime, DiscNumber, TrackNumber, Year, AverageBpm, DateModified, DateAdded, BitRate, SampleRate, Comments, PlayCount, LastPlayed, Rating, Location, Remixer, Tonality, Label, Mix, Colour` (`rbxml.py:419-448`) | the full "track card" | record + upload facts | export is possible for most; `Location`, `Colour`, `Rating` need decisions (finding 22) |
| `TEMPO`: `Inizio` (s), `Bpm`, `Metro` (e.g. "4/4", "3/4", "7/8"), `Battito` (beat in bar) — "more than two can exist" (`:281-300`, docs) | one entry per **tempo change** | `beat_grid.tempo_map` | have, once finding 2 is built |
| `POSITION_MARK`: `Name`, `Type` 0 cue / 1 fade-in / 2 fade-out / 3 load / 4 loop (`rbxml.py:24-31`), `Start`, `End` (s), `Num` (**hot cue A = 0, B = 1, memory = −1**) | cues, loops, fades | `hot_cues`, `mix_in_s`, `mix_out_s` | partial |
| `PLAYLISTS/NODE` (folder 0, playlist 1; `KeyType` 0 = TrackID, 1 = Location) | playlists | our set plans | possible, low value |
| *Not in XML at all*: phrases (PSSI), waveform, vocal curve, auto gain | — | — | cannot be exported through XML (finding 22) |

### 1.4 Fields we lack (collected)

1. Loudness block: integrated LUFS, true peak, **suggested gain in dB**.
2. Headline BPM for dynamic tracks (`average`, `min`, `max`).
3. Tempo-map segmentation rule with a stated error bound.
4. `content_start_s` / `content_end_s` (first and last audible music).
5. Section `start_beat` / `end_beat`; track-level phrase `mood`; per-phrase `fill` (start beat).
6. Cue kinds (`fadein`, `fadeout`, `load`, `loop`) and loop length as a beat fraction.
7. Vocal-activity timeline as a record field (+ share of track with vocals).
8. Censor-span list (effect + parameters per span).
9. Key notations beyond Camelot/traditional (Open Key) and a sort index.
10. `source.codec`, `bit_rate_kbps`, `bit_depth`, `lossless`.
11. Analysis lock / tier / list of customer-edited fields (so re-analysis never overwrites a correction).
12. Seek table for stream-only playback.
13. Remixer, label, year, ISRC, mix name in `metadata`.

---

## 2. Findings

Priority: **P1** = changes what the customer sees or gates another item; **P2** = clear value, not blocking; **P3** = nice to have. Effort follows the spec: S ≤ 1 day, M ≈ 2–4 days, L > 4. "Owner verifies nothing": every acceptance below is an automated test (synthetic audio, or arithmetic on records). Test names are proposals.

### F1. Per-beat grid table, and "static" = exactly one distinct tempo value
- **Their code**: `anlz/structs.py:20-35`, `anlz/tags.py:132-241`. Each beat is 8 bytes: beat-in-bar (1–4), tempo as BPM × 100 (uint16), time as whole milliseconds. `bpms_average` is the plain mean of the per-beat tempos (`tags.py:151-155`); `bpms_unique` is `np.unique` of them (`:157-159`), so a **static grid is a grid with one distinct tempo value**. When they write values back they **truncate** (`int(100*bpm)` at `:203, :222`; `int(1000*t)` at `:203, :231`); a float such as 0.29 s can land on 289 ms.
- **What we have**: `grid.build_grid` / `refine_grid`, `Grid.beats/bars/tempo_bpm`, `bar_confidence` (spec row 1). Floats in seconds, BPM to 3 decimals in the spec. Spec §3.3 already makes the BPM a least-squares fit because a 0.01 BPM error drifts ≈ 9 ms over 2 min at 128 BPM (the spec's arithmetic).
- **Ours vs theirs**: ours is better (no truncation, bars of 3/5/6 beats). Rekordbox's *0.01 BPM, 1 ms* resolution is the grain a DJ user is used to; it sets the **rounding rule for any export**: round, never truncate, and re-fit before rounding.
- **Gap**: record has no per-beat `beat_in_bar` array (only `downbeat_beat_index`), and no rule that the exported value must round-trip.
- **Build**: `lean/export_grid.py::beats_with_bar_position(record)` returns `[(t, beat_in_bar, bpm)]`; `static = len(set(round(bpm,2)))==1` is a **consistency check against `beat_grid.mode`**, not a replacement. Test `test_grid_export_roundtrip`: synthetic 128-BPM click track → record → export → re-read, max |Δt| ≤ 0.5 ms, tempo error ≤ 0.005 BPM; a ramp track must **not** collapse to one value. **S. P2.**

### F2. Piecewise-constant tempo map with a stated error bound
- **Their code**: XML `TEMPO` elements (`rbxml.py:281-333`, docs `xml.md`): one entry per tempo change: start `Inizio` (s), `Bpm`, meter `Metro`, `Battito`. A reader rebuilds beats by stepping at `Bpm` from `Inizio` until the next entry. So any grid, however curved, must be flattened into constant-tempo pieces. The spec's `tempo_map` (§2) is the same idea but gives **no rule for where to cut**.
- **What we have**: `Grid.tempo_bpm` per beat (a continuous Kalman/RTS curve, `grid.refine_grid`); nothing cuts it into segments.
- **Gap**: the method and its error bound. Without it the exported (and displayed) grid can drift from our beats by an unknown amount.
- **Build**: `grid.tempo_segments(beats, eps_ms=2.0)`: greedy: grow a segment while a constant-tempo fit (least squares through the segment's beats) predicts every beat within `eps_ms`; on a breach, close the segment before the offending beat. Record `tempo_map[i].max_err_ms` and `eps_ms`. Typical result to be measured, not assumed: static tracks → 1 segment; ramps → few. Test `test_tempo_segments`: (a) click at 120 BPM → exactly 1 segment; (b) linear ramp 120→126 BPM over 64 beats → every reconstructed beat within `eps_ms`; (c) step change 120→130 at beat 32 → 2 segments with the cut within one beat of 32; (d) reconstructed beats from the map vs original: max error ≤ `eps_ms`. **S–M. P1** (blocks the spec's `tempo_map`, and any XML export).

### F3. Headline BPM for dynamic tracks
- **Their code**: DB `BPM` and XML `AverageBpm` are a *single* number even for tracks with many tempos; `bpms_average` is the unweighted mean of per-beat tempos (`tags.py:151-155`).
- **What we have**: spec `bpm.value` = "BPM of the reported octave" — undefined for a dynamic grid; customer UI shows only `bpm` (`web/views.public_tracks`).
- **Gap**: for a dynamic track the customer needs one number and a range ("126 BPM, 124–128").
- **Build**: add `bpm.average` (mean of per-beat tempo; stated as a **beat-weighted** mean like rekordbox, with duration-weighted noted in `method`), `bpm.min`, `bpm.max` (5th–95th percentile of per-beat tempo, so one noisy beat does not set them; `grid_v2.tempo_p5_p95` already exists in `upgrade.py`). For `static`, `average == value`. Test `test_bpm_headline`: static → `min == max == value`; ramp 120→126 → average 123 ±0.1, min/max inside 120–126. **S. P1.**

### F4. PSSI "mood": a track-level phrase vocabulary
- **Their code**: `structs.py:250-264`; `docs/anlz.md` (PSSI). `mood` = 1 "high" (labels Intro / Up / Down / Chorus / Outro, with 1/2 variants), 2 "mid" (Intro, Verse 1–6, Bridge, Chorus, Outro), 3 "low" (Verse 1–2, Bridge, Chorus, Outro). `bank` is the *user's* lighting style (0–8: Default, Cool, Natural, Hot, Subtle, Warm, Vivid, Club 1, Club 2): not analysis. `file.py:117-144` checks `1 ≤ mood ≤ 3` to tell a readable tag from an obfuscated one.
- **What we have**: `phrases.label_phrases` → Intro / Verse / Chorus / Bridge / Up / Down / Outro (`phrases.py:93`), one vocabulary for every song. The spec merges this with `structure.json` into `sections` and adds build / drop / breakdown for instrumentals.
- **Gap**: no track-level switch. A dance track (little singing, loud/quiet blocks) should be labelled Intro / Build / Drop / Breakdown / Outro; a song should be labelled Verse / Chorus / Bridge. Today a vocal-less house track can be given "Verse" and "Bridge" by a rule that expects words.
- **Build**: `phrases.phrase_mood(vocal_share, drum_presence, repeat_score) -> "high"|"mid"|"low"` with the thresholds written in the docstring and the choice stored as `sections_status.mood` + `reason`. Heuristic, not a probability; **not** compared to rekordbox's own choice. Test `test_phrase_mood`: synthetic fixtures — (a) 4-on-the-floor loop with no vocal stem, 16-bar loud/quiet alternation → `high`; (b) vocal on 60 % of bars with two repeating 8-bar blocks → `low` or `mid`; (c) mood decides the label set: a `high` track never gets `Verse`. **M. P2.**

### F5. Fill-in detection at the end of a phrase
- **Their code**: `structs.py:226-247` (`fill` flag, `beat_fill`); `docs/anlz.md`: "[Fill in] is detected at the end of Intro, Up and Chorus (up to 4 beats)" and shown as dots on the waveform. Their `Up 3` entries also carry 1 or 3 extra beat numbers inside the phrase (`beat_2..4`, selected by flag `b`), which the docs say may be "points where lighting changes would look good" — meaning unknown.
- **What we have**: `fills.py` *creates* fills (`make_fill`, `place_fill`) and `fills.audibility` tests them; nothing **detects** a fill in the source. `ears/phrasestart.py` checks section starts only.
- **Gap**: when we cut or blend at a phrase end, we don't know if the last 1–4 beats are a drum fill, a riser or a snare roll. Landing a transition on a fill, or overlaying vocals over it, is audible.
- **Build**: `phrases.detect_fill(drum_stem, beats, boundary_beat)` → `{"start_beat": n, "beats": k≤4, "kind": "drum_fill|riser|silence", "score"}`: compare onset density in the last k beats to the previous 8 bars' median (k = 1,2,3,4; trigger when density ≥ 2× and not on the 4-on-floor pattern), `riser` = spectral centroid rising ≥ 1.5× over the last 4 beats with no drum change. Stored on the section: `fill: {start_beat, beats, kind}`. Test `test_detect_fill`: render 8 bars of 4-on-floor drums + a 4-beat snare roll with our own `fills.make_fill`, assert detection with start within 0.5 beat; negative: 8 bars of plain 4-on-floor → no fill; the unit tests use our own synthesised audio, so no measurement on real songs is claimed. **M. P2.**

### F6. Content start / end ("end_beat" and AutoCue)
- **Their code**: PSSI `end_beat` (`structs.py:255-258`): "the beat at which the last recognised phrase ends; the track may continue but will mostly be silence." `mysettings/structs.py:96-106`: **AutoCue level** — the first sound above a threshold of −36, −42, −48, −54, −60, −66, −72 or −78 dB, or the stored memory cue.
- **What we have**: `first_vocal_bar`, `phrases[0].start_s` (= first downbeat), `mix_in_s`. No silence trimming (grep of `lean/` finds no leading-silence detector except `web/fullsongs.py` for *generated* intros).
- **Gap**: customer files often have 1–3 s of silence or a long fade tail. These distort the "≤ 2 min" cut, the BPM-window start, and the key/section window.
- **Build**: `analyze.content_bounds(pcm, rate, floor_db=-60)` → `content_start_s`, `content_end_s`, block-RMS (50 ms) above `floor_db` relative to the loudest 3-s block; use the AutoCue ladder as the documented set of thresholds (−36…−78 dB) and record which one was used. Add `source.content_start_s/end_s`. Test `test_content_bounds`: noise burst at 2.0 s inside 5 s of digital silence → start 2.0 ± 0.05; a 1 kHz tone with a 6 s exponential fade → end at the −60 dB crossing ± 0.1 s. **S. P1** (cheap; affects every product).

### F7. Beat-indexed section positions
- **Their code**: PSSI stores phrase starts as **beat numbers** (`structs.py:228`: `beat` uint16, plus `end_beat`), never seconds.
- **What we have**: spec `sections[]` has seconds and bars; bars are variable length after a rebar (3/5/6-beat bars are legal in our record).
- **Gap**: a section start in bars is ambiguous after a phase shift, and in seconds it moves if the grid is re-fitted.
- **Build**: add `start_beat` / `end_beat` (index into `beat_grid.beats`) to each section; derive seconds from the beats (single source of truth). Test `test_sections_beat_index`: refit the grid with a +3 ms offset → section seconds follow, beat indices unchanged; a rebar with one 5-beat bar → `start_bar` changes by the expected count, `start_beat` stays valid. **S. P2.**

### F8. Waveform resolution: lock the ceiling at 150 columns/s
- **Their code**: PWV3, PWV5 (`structs.py:195, 217`) have 150 entries per second (75 frames/s × 2, `docs/anlz.md`); PWV7's header constant is 0x00960000 = 150 (`:275`); preview 400 (PWAV) and **1,200** (PWV4) columns. OneLibrary `cue.in150FramePerSec` (`onelibrary/models.py:480`) addresses a cue in the *same* 150-per-second frames. **[discrepancy]** `docs/anlz.md` says PWV7 entries are 6 bytes; `structs.py:276` enforces 3.
- **What we have**: `waveform.compute_waveform`: overview 1,200, detail 150/s, 3 bands, RMS + peak, 6 B/column (`waveform.py:1-30`). Exactly the rekordbox grain, with more information per column.
- **Gap**: the spec's row 3 says "high resolution is undefined; a zoom finer than one beat needs a decision". This is the evidence for the decision: **the industry ceiling is 150/s; no pro player stores finer data**.
- **Build**: pin both constants in the record schema (`levels: overview.columns == 1200`, `detail.cols_per_s == 150`) and add a test that fails if either changes. Test `test_waveform_levels_fixed`. **S. P2** (a decision, not new analysis).

### F9. Compact 2-byte colour waveform for phones
- **Their code**: PWV5 packs one column in 16 bits: R, G, B (3 bits each) + height (5 bits) (`tags.py:518-542`: masks `0xE000`, `0x1C00`, `0x380`, `0x7C`, height normalised by 31). PWAV packs 5-bit height + 3-bit "whiteness" (`tags.py:121-129`). PWV4 draws two layers: a back layer (max of three channels) and a front layer (the blue channel) with a +32 luminance lift (`tags.py:474-508`).
- **What we have**: 6 B/column, RMS + peak per band (≈ 216 kB for 4 min at 150/s: 240 s × 150 × 6 B; arithmetic).
- **Ours vs theirs**: ours has 256 levels, theirs has 8 colour levels and 32 height levels — ours is **more accurate**; theirs is **3× smaller** (2 B → 72 kB for 4 min).
- **Build** (optional): `waveform.to_lite(wf)` = 5-bit height + 3-bit brightness per column from the existing arrays, only for the overview and mobile detail. Test `test_waveform_lite_size`: 240-s noise → 72,000 B ±1 %; decode → height error ≤ 1/31. **S. P3.**

### F10. Cue kinds, loops and loop length
- **Their code**: XML `Type` 0 cue / 1 fade-in / 2 fade-out / 3 load / 4 loop (`rbxml.py:24-31`); PCO2 `loop_enumerator` / `loop_denominator` (`structs.py:96-118`) store the loop length as a fraction of a beat; DB `djmdCue.BeatLoopSize`, `ActiveLoop`, `OutMsec` (`models.py:827-889`). **[discrepancy]** the `Kind` docstring in `models.py` says "Fade-In=0, Fade-Out=0"; the XML table has fade-in 1 and fade-out 2. Hot cues past the third need PCO2 (older players read only PCOB); a hot cue is **index 1 = A in ANLZ (`hot_cue`) but 0 = A in XML (`Num`)**: an off-by-one trap for any export.
- **What we have**: `phrases.phrase_cues`: hot A–H (max 8), memory cues at every phrase start, `mix_in_s`, `mix_out_s` (`phrases.py:246-290`); colours as hex per label. No loops, no fade kinds, no active loop.
- **Gap**: **loops** (4/8/16-bar loopable regions) are what an Intros product needs to extend an intro; fade-in/out markers are what mixing needs. Both are standard rekordbox objects.
- **Build**: add `cues[]` with `kind: cue|fadein|fadeout|load|loop`, `start_s`, `end_s`, `loop_beats: [num, den]`. A loop candidate = a 4/8/16-bar span where the bar-to-bar chroma + onset self-similarity ≥ 0.9 and level change < 1 dB (`phrase_lattice` supplies the bar boundaries). `mix_in_s` → `fadein`, `mix_out_s` → `fadeout`. Test `test_loop_candidates`: synthetic 8-bar loop repeated 4× → loop `[8 bars]` found, start within 10 ms of the bar line; song with no repetition → none. **M. P2.**

### F11. Cue-time precision and sample addressing
- **Their code**: ANLZ cue times are whole ms (`structs.py:67-84`); OneLibrary adds µs (`in_usec`), 150-fps frames, MPEG frame numbers and **decoder-start offsets** (`inDecodingStartFramePosition`, `inFileOffsetInBlock`, `inNumberOfSampleInBlock`, `onelibrary/models.py:476-502`) so a player can start decoding a lossy file at a cue without drift. The seek fields exist because a compressed file's encoder delay moves time.
- **What we have**: cue seconds as floats; stream-only site plays *our* encoded audio.
- **Gap**: we have no stated rule that cue/grid time equals **played** time in the stream. If we serve MP3/AAC, the encoder delay (hundreds to a couple of thousand samples) is not in the record.
- **Build**: record `stream_alignment_samples` (the offset between original-file time and the first decoded sample of the served format), and a test that decodes our served format and cross-correlates a click track against the grid (max |Δ| ≤ 1 ms). Cue positions also stored as `sample` (int, at `source.sample_rate`). Test `test_stream_alignment`. **S–M. P2.**

### F12. Meter and bar length: rekordbox cannot express what our grid can
- **Their code**: PQTZ beat number is "always 1, 2, 3 or 4" (`docs/anlz.md`, `structs.py:21`); XML `Metro` can say "3/4" or "7/8", but `Battito` is "1, 2, 3 or 4 if 4/4" (`xml.md`). There is **one meter per `TEMPO` entry**; a single odd bar has no representation.
- **What we have**: `grid.rebar` / `confirmed_phase_shifts` allow 3-, 5- and 6-beat bars after a phase shift (spec row 1, `downbeat_beat_index`).
- **Ours vs theirs**: ours is richer. The cost is on export: a track with one 5-beat bar cannot be written exactly.
- **Build**: `export_rbxml` flattens to the dominant meter (`beats_per_bar` of the longest run), writes a new `TEMPO` entry at each stable meter change of ≥ 8 bars, and returns a warning for every shorter odd bar (`odd_bar_flattened`, with its time). Test `test_export_odd_bar_warning`: a 4/4 record with one inserted 5-beat bar → 1 warning, beats still within 1 ms of the record up to the odd bar; a record that is 3/4 throughout → `Metro="3/4"`, no warning. **S. P2.**

### F13. Colour and hot-cue palettes
- **Their code**: `djmdColor` (`ColorCode`, `SortKey`, `Commnt` name); `PCO2` stores both a palette index and the RGB (`structs.py:106-111`); `djmdCue.ColorTableIndex`; the exact palette is **not** in the repo.
- **What we have**: `CUE_COLOURS` hex per phrase label (`phrases.py:46`).
- **Gap**: none for analysis. Only a note: store colour as a *label* (`chorus`) and let each player map to a palette; the hex we ship is a default. **No build. P3.**

### F14. Censor list: a non-destructive clean edit
- **Their code**: `masterdb/models.py:481-507` `DjmdActiveCensor` (also `ContentActiveCensor`, `:390-410`): per span `InMsec`, `OutMsec`, `Info` (int), `ParameterList` (text), per track. This is rekordbox's censor feature: **a list of time spans and effect parameters applied at playback**, not a second file. pyrekordbox does **not** parse `ParameterList`, so what a "parameter" contains is unknown to me.
- **What we have**: spec `lyrics.explicit_spans` (start, end, word ids, severity) and `lyrics.clean {method: "vocal_dip", edited_spans, residual_check}`. The spec's open question (§4) is how the clean version is produced and stored.
- **Gap**: the spec bakes a second render. For a stream-only site, a **span list with an effect and its parameters** is smaller, keeps the original untouched, and lets the customer choose the effect (mute, dip, reverse, beep) without a re-render.
- **Build**: `lyrics.censor` = `[{start_s, end_s, effect: "dip|mute|reverse|beep", depth_db, fade_ms, word_ids}]`, produced from `explicit_spans`, padded by 30 ms before and 60 ms after the word (words timestamps from ASR are estimates; the pads and the effect are our settings, not rekordbox's). The renderer applies the list to the vocal stem only, leaving the other stems untouched. Test `test_censor_apply`: synthetic vocal + music stems with a known 400 ms vocal tone; applying a `dip 40 dB` span → vocal energy in the span ≥ 35 dB lower, music stem unchanged (bit-exact), no samples outside `[start−fade, end+fade]` changed; JSON round-trip. **M. P1** (the owner asked for clean/explicit; this decides the data model).

### F15. Key: one canonical table, notations as views
- **Their code**: `djmdKey` (`models.py:1090-1106`): `ScaleName` and `Seq` — a 24-row table; tracks point at a key id; **display notation is a view** (rekordbox lets the user choose). XML exports it as the text field `Tonality`. smart lists filter on the key *name* (`smartlist.py:116, 143`).
- **What we have**: `setplan.estimate_key`, `camelot_code`, `PITCHES` with flats (`setplan.py:72`); spec adds `camelot`, `traditional`, `enharmonic`.
- **Gap** (my knowledge, not in the repo): the **Open Key** notation (1d–12d, 1m–12m) is the other common wheel; its number is Camelot's minus 7 (mod 12), `d` = major, `m` = minor. No `seq` for sorting; no single pure function that maps one canonical key id to every notation.
- **Build**: `setplan.key_notations(tonic_pc, mode)` → `{camelot, open_key, traditional_flat, traditional_sharp, seq}` with `seq` ordering by Camelot wheel. Test `test_key_notations`: all 24 keys → unique `seq` 0–23; `8B` ↔ `1d`, `8A` ↔ `1m`; round-trip through `parse_camelot`. **S. P2.**

### F16. Auto-gain and peak (loudness block)
- **Their code**: `masterdb/models.py:1139-1210` `DjmdMixerParam`: `GainLow/GainHigh` and `PeakLow/PeakHigh`. The two 16-bit halves are the low and high words of a big-endian IEEE-754 **float32 linear factor**; `Gain` = 20·log10(factor), `Peak` likewise (`:1160-1208`). The docstring: gain is "the value of the auto-gain knob in the Grid Edit panel … set by the analysis process"; peak "is not exposed in rekordbox".
- **What we have**: `levels.true_peak_db`, `peak_trim_db(target_dbtp)`, `master_limit` (`levels.py:43-91`), `loudness.short_term_lufs` (`loudness.py:65`), `energy.loudness_lufs` of the played section. **The spec's record has no loudness or peak field at all.**
- **Ours vs theirs**: rekordbox stores *one* gain per track; our masters target −6 dBTP. A record field lets the site normalise the **preview** levels between tracks and lets Mix state the trim it applied.
- **Build**: `loudness: {integrated_lufs, short_term_max_lufs, loudness_range_lu, true_peak_dbtp, sample_peak_dbfs, crest_db, suggested_gain_db, target: "-6 dBTP", method}` with `suggested_gain_db = target_peak − true_peak`. Test `test_loudness_block`: a −20 dBFS 1 kHz sine and white noise at a known RMS compared with an **independent** reference (ffmpeg `ebur128` on the same file in the unit test, tolerance 0.1 LU, 0.1 dB for true peak); and `suggested_gain_db` makes `true_peak_db(y·g)` = −6.0 ±0.05. **S–M. P1.**

### F17. Analysis tier, lock, and a separate customer-edit layer
- **Their code**: `djmdContent.Analysed` — values 0 / 105 / 121 / 233 = none / standard / advanced / locked (`docs/db6.md:335-337`; the author marks it "guessing"); `DisableQuantize` (per track); user fields (`Rating`, `ColorID`, `Commnt`, my-tags, play count) live in the same row, apart from analysis columns. `Analysed` is "locked" so re-analysis does not overwrite a hand-corrected grid.
- **What we have**: spec `engine.precision: "high"`; no lock; no place for a customer correction.
- **Gap**: once a customer can fix a BPM or a downbeat, a re-run (new engine version) must not undo it.
- **Build**: `analysis_state: {tier: "base|high", locked: false, edited: ["beat_grid.downbeats"], engine_version}` and a `user` block (rating, colour, tags, comment) kept outside the analysis fields. Rule: the assembler never writes a field listed in `edited`. Test `test_assembler_respects_lock`: record with `locked` and an edited downbeat → re-run → downbeat unchanged, other fields refreshed. **S. P2** (needed the day an edit UI exists).

### F18. Vocal-activity timeline in the record
- **Their code**: `PVDI` "vocal detection" (`structs.py:147-153`, `tags.py:420-431`): a confidence byte array. Newer rekordbox exports it; the repo gives no resolution, so I do not know how fine it is.
- **What we have**: `bars.vocal_active` (0/1 per bar) and `vocal_db` per bar in `analysis.json` (`upgrade.py:~500`) — **not in the spec record**.
- **Gap**: the customer site cannot show where vocals are, and Mix cannot say "vocals overlap". Cheap to expose.
- **Build**: `vocals: {per_bar: [0..1], share_pct, first_s, last_s, method: "vocal stem RMS vs mix"}` (`per_bar` in 0–1, not a probability). Test `test_vocal_timeline`: a synthetic vocal stem active in bars 4–11 of 16 → `per_bar` ≥ 0.5 exactly on those bars; `share_pct` = 50 ±1. **S. P2.**

### F19. Seek index for stream-only playback
- **Their code**: `PVBR` — 400 × uint32 (fixed 1,620-byte tag, `tags.py:375-384`) for VBR files; `PVB2` for FLAC (`structs.py:166-176`): `{sample, byte offset, frame_samples}`; ≤ 400 frames → one entry per frame; longer → **400 sparse entries** whatever the length (`docs/anlz.md`).
- **What we have**: `web/routes/mixes.py:110` handles `Range` for downloads; the record carries no time→byte table; the site seeks by letting the browser do it.
- **Gap**: jumping to a cue or a section on a streamed VBR file is inexact without an index (a click on "Chorus" can land hundreds of ms off).
- **Build**: if we serve constant-bit-rate segmented audio (HLS/fMP4) seeks are exact and nothing is needed; if we serve a single VBR file, add `seek_index` = ≤ 400 `{t_s, byte}` pairs from the encoder. Test `test_seek_index`: encode a 120-s click track, jump to each of 20 random beat times via the index, decode from there, assert click within 5 ms. **M. P3** (decide the served format first).

### F20. Source file facts and quality warnings
- **Their code**: `djmdContent` `FileType`, `BitRate`, `BitDepth`, `SampleRate`, `FileSize` (`models.py:608-690`), `FileType` enum (`:177-196`); XML `Kind`, `BitRate`, `SampleRate`, `Size`.
- **What we have**: `source {sha256, duration_s, sample_rate, channels}`; `lyrics_ref.ffprobe_tags` already calls ffprobe.
- **Gap**: nothing says "this upload is a 128 kbps MP3". Mixes inherit the codec ceiling; a DJ expects a warning.
- **Build**: `source.codec`, `container`, `bit_rate_kbps`, `bit_depth`, `lossless`; flag `qa.flags += ["low_bitrate_source"]` below 192 kbps lossy. Test `test_source_facts`: encode a synthetic tone as 128 kbps MP3, 320 kbps MP3, FLAC, WAV with ffmpeg inside the test → fields correct, flag only on the first. **S. P2.**

### F21. Filterable facets (what a pro app lets DJs search by)
- **Their code**: `smartlist.py:48-71, 102-153`: properties DJs can filter by: artist, album, album artist, original artist, **BPM**, grouping (colour), comments, producer, stock date, date created, play counter, file name, **genre**, **key**, label, mix name, my-tag, rating, release date, remixer, **duration**, name, year. Operators: =, ≠, >, <, `IN_RANGE` (SQL `between`, inclusive, `:335`), contains, starts/ends with, "in last N days/months". Logic: ALL / ANY.
- **What we have**: `setplan.plan_order` sorts by key/BPM/energy; nothing exposes a filter over records.
- **Gap**: the customer site (Mix track pick, Stems list) has no facet list defined; the above is the market baseline. Missing for us: `year`, `label`, `remixer`, `rating`, `tags`, `explicit`, `language`, `vocal share`, `energy`.
- **Build**: `facets` = flat dict derived from the record (`bpm`, `camelot`, `genre`, `duration_s`, `energy`, `vocal_share`, `explicit`, `language`, `bit_rate_kbps`) + `filter_records(records, conditions, logic)` pure function with the same operators. Test `test_filter_records`: `IN_RANGE` inclusive at both ends; ANY vs ALL; key-compatible query returns the Camelot neighbours. **S–M. P2.**

### F22. Rekordbox XML as a customer export (and its limits)
- **Their code**: `rbxml.py`: attributes above (§1.3); `Location` is a `file://localhost/` URL with percent-encoding (`:65-87`); times are seconds with decimals (docs example `Inizio="0.232"`); ratings 0–255 in steps of 51 (`:33`); `Num` hot cue A = 0 (`xml.md`), memory = −1; playlists in nested `NODE`s. **No element for phrases, waveform, vocal curve or gain.** Only the grid (TEMPO), cues (POSITION_MARK) and tags are carried.
- **What we have**: nothing that exports; the spec says "nothing is offered as a download" for the record.
- **Gap + owner decision**: customers upload their own audio, so a file that carries **our grid, key and cues for their original** is useful to them in their DJ software — *if* we allow an analysis-only download. That is a policy call (the spec treats the record as stream-only). Technical limits to state up front: 1 ms/0.01 BPM resolution; meter `Metro` can express "3/4", but a bar that changes length mid-track (our rebar) cannot, so the exporter must **flatten and warn**; phrases can only appear as **named memory cues** ("Chorus 1"); fade-in/out as types 1/2; loops as type 4.
- **Build**: `lean/export_rbxml.py::record_to_xml(record, location)` using only stdlib `xml.etree` (our own implementation); `Location` is the **customer's** file name, never our storage path; mapping table in the module docstring; `warnings` returned as a list. Test `test_rbxml_roundtrip`: record → XML → parse with a minimal reader in the test → beats reconstructed from `TEMPO` within 1 ms (F2), hot cue indices `A=0`, ratings map, `Location` percent-encoding, XML has no phrase element, a record with a 5-beat bar produces a warning. **M. P1 as a decision; P2 to build.**

### F23. Use rekordbox as a second opinion for our own measurements
- **Their code**: `pyrekordbox` reads `ANLZ*.DAT/EXT` and XML (`anlz/file.py:68-98`, `rbxml.py:954-1105`); the XML needs no rekordbox install to parse; the ANLZ needs a rekordbox analysis run.
- **What we have**: no human beat labels; every grid figure in the spec is "agreement with drum hits, not accuracy"; key accuracy has no ground truth on our songs.
- **Gap**: a **commercial analyser's output on songs 01–40** is the cheapest independent comparison we can get — still a second opinion, not truth.
- **Build**: `tools/compare_rbxml.py` takes our record and a rekordbox XML export and reports: BPM ratio (octave-aware: 1, ½, 2, 2/3, 3/2), median and IQR of beat offsets after a best constant shift, share of our downbeats on rekordbox's beat 1, key relation (same / relative / fifth / other) and phrase-start agreement at ±1 bar. The owner would export XML from his own rekordbox for the songs; we never need rekordbox ourselves. Test `test_compare_rbxml`: build an XML from a synthetic record with a known offset of 12 ms and a ½ tempo → the tool reports 12 ± 1 ms and "octave: ½". **S–M. P1** (measurement, directly answers the spec's missing ground truth).

### F24. File identity: path vs content hash
- **Their code**: `PPTH` (`structs.py:129-136`), `file.py:249-251`, and `database.py:2118-2220` (`update_content_path`) show that rekordbox ties analysis to the **file path** and has to rewrite the path inside every ANLZ file when a track moves.
- **What we have**: `source.sha256` as identity (spec) — **better**; renames and moves cannot break the link.
- **Build**: none. Keep the rule "no path in the record" (spec §2). **P3, no work.**

---

## 3. Rekordbox vocabulary → our `sections` labels (for export and for talking to DJs)

| rekordbox (mood) | our `sections` label (spec) | Note |
|---|---|---|
| Intro / Intro 1, 2 (high) | `intro` | numbered variants come from flags k1; meaning of the number is documented only as "style 1/2" |
| Up 1 / 2 / 3 (high) | `build` | "Up 3" has extra sub-beats (finding 5) |
| Down (high) | `breakdown` | |
| Chorus 1 / 2 (high) | `drop` or `chorus` | `drop` when no vocals (mood `high`) |
| Verse 1–6 (mid), Verse 1–2 (low) | `verse` | rekordbox numbers up to 6 verse styles; we keep one label + a repeat index |
| Bridge | `bridge` | |
| Chorus (mid / low) | `chorus` | |
| Outro / Outro 1, 2 | `outro` | |
| *no equivalent* | `pre_chorus`, `post_chorus` | ours is richer (from `structure/`) |

## 4. XML export: field-by-field (summary for the coordinator)

Easy and exact: `Name`, `Artist`, `Album`, `Genre`, `TotalTime`, `AverageBpm` (2 decimals), `Tonality` (Camelot or traditional; customer choice), `TEMPO` (after F2), `POSITION_MARK` (cues, fades, loops). Needs a decision: `Location` (customer's file name only), `Rating`/`Colour`/`Grouping` (user data), `Comments` (could carry "key 8A · 126 BPM · energy 6" like many users do — not verified here). Not possible: phrases, waveform, vocal timeline, loudness, censor list. Bars of unusual length flatten to one meter and raise a warning.

## 5. Looked at and not worth building

| Item | Where | Why not |
|---|---|---|
| **XOR "garbling" of PSSI** | `anlz/file.py:17-19, 117-144` | Obfuscation of exported-media tags (mask derived from the entry count). We never read rekordbox exports; the only use would be circumventing an obfuscation, with no product value. We would write our own phrases, not read theirs. |
| **PQT2 extended grid** | `structs.py:37-58` | Per-beat 2-byte entries whose second byte the repo calls unknown; first byte 0–3. Nothing to map. |
| **PWVC, PWV6** | `structs.py:266-290` | Not decoded by pyrekordbox; I only inferred the 3-band meaning of PWV7 from entry size. |
| **Hot-cue banks, My Tags, related tracks, sampler, history, playlists** | `models.py:988-1075, 1212-1430, 924-987` | Library organisation for DJs who own a collection. Our product is job-based; the records and the filter in F21 cover what we need. |
| **`bank` (lighting style) and `mysettings`** | `structs.py:262`, `mysettings/structs.py` | Player and lighting preferences, not analysis. One cross-check only: `TempoRange` offers **±6 / ±10 / ±16 / wide**; our `setplan.MAX_BPM_GAP = 10.0` BPM (`setplan.py:64`) is a similar ceiling for blends. No change proposed. |
| **`Rating`, `ColorID`, `DJPlayCount`** | `models.py:628-640` | User data (F17). |

## 6. Top 5 to build first

1. **Tempo-map segmentation + headline BPM for dynamic tracks (F2 + F3).** `src/djai/lean/grid.py` (`tempo_segments`) and the record assembler (`bpm.average/min/max`, `tempo_map[].max_err_ms`); belongs in spec PR-2. Tests: synthetic click, ramp, step. Blocks the spec's `tempo_map` and any export. **S–M.**
2. **Loudness / peak / suggested-gain block (F16).** New `loudness` section assembled in the record (spec PR-1) from `levels.true_peak_db` and `loudness.py`. Tests against an independent reference (ffmpeg ebur128). Missing from the spec today although rekordbox stores both gain and peak per track. **S–M.**
3. **Censor-span list for clean edits (F14).** `lyrics.censor` in `src/djai/lean/lyrics.py` + the renderer; belongs in spec PR-8 (explicit/clean). Non-destructive, effect chosen per span, tested with synthetic stems. **M.**
4. **Content start/end + fill-in detection (F6 + F5).** `analyze.content_bounds` (S) now; `phrases.detect_fill` (M) with PR-4 (sections). Affects every product (≤ 2 min cuts, transition landing). **S + M.**
5. **Rekordbox XML export and a comparison harness (F22 + F23).** `src/djai/lean/export_rbxml.py` and `tools/compare_rbxml.py`; the harness gives the first independent check of our BPM, grid and key on songs 01–40 (owner exports XML once), and the exporter is the future customer file once the owner decides on analysis-only downloads. **M.**

Next in line: track mood (F4), loops and cue kinds (F10), vocal timeline (F18), source file facts (F20), key notations (F15).

*Findings: 24 numbered; 22 carry a build proposal, F13 and F24 are "no work" notes.*
