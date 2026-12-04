# Deep dive: CueGen (mganss/CueGen), automatic cue and hot-cue generation

Written 3 December 2026 by a helper session for the coordinator. Brief: `docs/research/deep/briefs/cuegen.md` (branch `claude/deep-briefs-20261203`).

**Method and limits.** I made a shallow clone of `https://github.com/mganss/CueGen` outside our repo and read the C# source: `CueGen/Generator.cs` (739 lines), `Config.cs`, `ColorTable.cs`, `Analysis/PhraseEntry.cs`, `PhraseTag.cs`, `BeatGridTag.cs`, `BeatGridEntry.cs`, `CueEntry.cs`, `CueExtendedEntry.cs`, `SeratoCue.cs`, `TagFile.cs`, `Content.cs`, `CueGen.Console/Program.cs`, and `CueGen.Test/Tests.cs` with its expected-output JSON. Nothing from the repo was run or built. I copied no code; every technique below is described in my own words. Line numbers are in the cloned `master` HEAD (shallow, depth 1). I did not listen to anything, and I measured nothing: these are findings from reading, plus build proposals. "Implemented", "measured" and "listening accepted" are all still empty for every proposal here.

**What CueGen is, and what it is not.** CueGen is a command-line tool that rewrites the cue table of a Rekordbox `master.db`. It does **no audio analysis**. Its cue candidates come from one of three places: Rekordbox's own phrase analysis (`ANLZ0000.EXT` phrase tag, `Generator.cs:371`), Serato Markers2 data in the file tags (`TagFile.cs:43-85`), or Mixed In Key cue JSON in the tags (`TagFile.cs:40,66`). Its value for us is therefore (a) the rules that turn phrases into a bounded, tidy cue set, (b) the cue data model (hot vs memory, loops, colours, names, merge/idempotency), and (c) a worked list of what a DJ expects to find on a track. Two things the brief asked about that CueGen does *not* contain: it has **no first-downbeat logic** (it trusts Rekordbox's beat grid and, when snapping, picks the nearest beat numbered 1, `Generator.cs:642-649`), and it has **no energy-change detector** (energy comes from MIK cue names such as "Energy 6", `SeratoCue.cs:129`, and from Rekordbox's Up/Down phrase kinds). Where I say "energy change" below I mean what we would build, not what they do.

## What we already have (checked in `src/djai/lean/`)

- `phrases.py:93 label_phrases`: Intro/Verse/Chorus/Bridge/Up/Down/Outro labels per bar span with a confidence value, merge up to 16 bars, remainder under 4 bars joins its neighbour.
- `phrases.py:246 phrase_cues`: hot cues A to H (Start, first Verse, every Chorus n, first Up, Outro, first Down or Bridge), a priority cull when over 8 (Start, Outro, choruses, rest), memory cues at every phrase start, `mix_in_s`, `mix_out_s`, one hex colour per label (`CUE_COLOURS`, `phrases.py:55`).
- `phrases.py:294 phrase_lattice`: a 4-bar lattice with a penalty for odd lengths. CueGen has nothing like it.
- `downbeat.py`, `grid.py`: a voted first beat and bar phase, per-bar confidence, variable bars. This is far stronger than CueGen's "nearest beat number 1".
- `upgrade.py:443,522`: writes `hot_cues` into the analysis record and cues into `waveform_v2.json`.
- Not used anywhere else: a grep of `src/djai/lean/` shows nothing outside `phrases.py` and `upgrade.py` reads `hot_cues`, `mix_in_s` or `mix_out_s`. The mix planner (`mix/plan.py`, `setplan.py`) works from its own `cue_bar` (native bar 8) and "last 8 bars of the chorus". **So our cues are display-only today.** That is the biggest gap, and it drives the priorities below.
- `tests/test_lean_phrases.py:80 test_cues_follow_the_phrases` covers the current cue set.

## Findings

Each finding: where in their code, what it does, whether we have it, the build proposal with its automated test, effort (S/M/L), priority (P1/P2/P3 by customer impact). All tests are automated; the owner verifies nothing.

### F1. Phrase kinds collapse into role groups through a configurable order map
- **Their code:** `Generator.cs:360-369` (default order), `:385-418` (grouping loop), `Config.cs:148`, `Program.cs:127-135`.
- **What it does:** every phrase kind belongs to a group (Intro, Verse, Bridge, Chorus, Outro, Up, Down; the mapping from the 10 to 7 raw ids is in `PhraseEntry.cs:85-92,162-169,239-247`). Each group has an integer order; consecutive phrases with the *same order value* become one run and produce **one** cue at the run's first phrase. Defaults: Intro 0, Outro 1, Verse 2, Chorus 3, Bridge 4, Up 5, Down 5. So Verse 1, 1b, 1c are one cue, and Up followed by Down is one cue. A kind whose group has no order entry is skipped and breaks the run (`:407-410`).
- **Ours:** `label_phrases` merges same-label neighbours up to 16 bars, and `phrase_cues` takes the first of each label, but a Verse, Up, Down, Verse chain still yields several cues and we cannot say "treat Up and Down as one tension block".
- **Build:** `phrases.cue_runs(phrases, groups=DEFAULT_GROUPS)` returns runs of consecutive phrases whose label maps to the same group id; `phrase_cues` takes one cue per run. Group map is a dict argument so a customer profile can change it. File: `src/djai/lean/phrases.py`.
- **Test:** synthetic phrase lists (Verse, Verse, Up, Down, Chorus) give 3 runs with the default map and 4 with Up and Down separated; a label missing from the map breaks a run; cue time equals the first phrase's `start_s`.
- **Effort:** S. **Priority:** P2.

### F2. A run shorter than 4 bars gets no cue; the last run is measured to the track end
- **Their code:** `Generator.cs:394-398` (run length is next run's start beat minus this run's start beat, divided by 4), `:413-418` (last run uses the tag's `EndBeat`), `Config.cs:155` (`MinPhraseLength`, default 4).
- **What it does:** a run is kept only if it spans at least 4 bars. This drops 1 and 2-bar stubs (a fill, a pickup) that would otherwise clutter the cue strip. A short final outro is dropped too.
- **Ours:** `label_phrases` has `min_len=4` for phrases, but `phrase_cues` still emits an Outro cue for any Outro, even a 2-bar stub, and sets `mix_out_s` from it.
- **Build:** add `min_run_bars=4` to `phrase_cues`. If the Outro is shorter than that, fall back for `mix_out_s` to the last chorus end (the code already has that fallback) and add a `qa` flag `outro_stub`. File: `phrases.py`, flag in `upgrade.py`.
- **Test:** a song whose Outro is 2 bars gives no Outro hot cue, `mix_out_s` equals the last chorus end, and the flag is present; a 4-bar Outro still gets a cue.
- **Effort:** S. **Priority:** P2.

### F3. Cue time is read from the beat grid, with a bounds check, not computed from milliseconds
- **Their code:** `Generator.cs:425-438`.
- **What it does:** the phrase's start is a 1-based beat index; the cue's time is the grid time of that beat. If the index falls outside the grid, the cue is dropped with a warning rather than guessed.
- **Ours:** we compute `start_s` from our own bars, so they already sit on the grid. What we lack is the *invariant*: nothing asserts that every emitted cue lies on a bar of the final (re-barred) grid, and nothing drops a cue that falls outside.
- **Build:** `phrases.validate_cues(cues, grid)`: every hot and memory cue must match a `grid.bars` entry within 1 ms and lie inside `[0, duration]`; failures drop the cue and raise a QA flag `cue_off_grid`. Call it at the end of `upgrade.py` after `rebar`.
- **Test:** property test over random synthetic grids with a phase shift: all cues pass; a cue nudged by 20 ms is dropped and flagged.
- **Effort:** S. **Priority:** P1 (cheap guard that protects every later use of cues for transitions).

### F4. When there are more cue candidates than slots, take them alternately from the front and the back
- **Their code:** `Generator.cs:551-558`; caps at `:545-547` (8 hot, 10 memory, `Config.cs:71` default `MaxCues` 8).
- **What it does:** candidates are sorted by time, then re-ordered by "distance from the nearer end" (index vs count minus one minus index), so the pick order is first, last, second, second-last, and so on. Truncating that list keeps the intro and the outro and thins the middle. It treats all phrases as equal; there is no role priority.
- **Ours:** we cull by role priority (Start, Outro, choruses, then by time). That is better where roles are known, but the leftover tie-break is "earliest first", so a long song with eight choruses keeps the early ones and loses the late-song ones (the end-of-song entry point, which matters for mixing out).
- **Build:** keep our role priority, and break ties inside a priority tier by the front/back alternation. File: `phrases.py` in the cull branch of `phrase_cues`.
- **Test:** 12 equal-priority choruses with `max_hot=8` keep both the first and the last chorus and the kept set is symmetric within one cue; Start and Outro are always present.
- **Effort:** S. **Priority:** P3.

### F5. Minimum spacing between new cues and existing cues (4 bars)
- **Their code:** `Generator.cs:566-587`, `Config.cs:50`, `Program.cs:58`.
- **What it does:** a candidate is rejected if an existing cue *of the same kind* (hot or memory) lies within `MinDistanceBars` bars. Bars are computed from one constant BPM (`:735-737`), which is crude on variable-tempo songs. Candidates are not checked against each other, only against cues already in the database.
- **Ours:** none, because we only ever generate one set. It becomes relevant once we add extra cue sources (F6 pre-roll cues, F9 vocal-entry cue, F13 user cues) which can land on top of a phrase cue.
- **Build:** `cues.dedupe(cues, grid, min_bars=4)` using *grid bars* (not constant BPM): when two cues fall within the distance keep the higher-priority one (role priority, then user over auto). New small module `src/djai/lean/cues.py` (see F18).
- **Test:** two cues 2 bars apart collapse to the higher priority one; on a variable-tempo grid the distance is counted in bars, not seconds (a 3-bar gap at 90 BPM and at 140 BPM both count 3).
- **Effort:** S. **Priority:** P2.

### F6. Cue offset in beats ("pre-roll"), negative values put the cue earlier
- **Their code:** `Generator.cs:560-561` (apply), `:625-640` (offset function), `:735` (beats to ms), `Config.cs:184`, `Program.cs:83`, tests `OffsetTest` +16 and `OffsetNegativeTest` -16 (`Tests.cs:338-353`).
- **What it does:** every candidate is shifted by N beats before spacing and colouring. The conversion is `beats * 60000 / BPM` with a single BPM; a shifted time outside `[0, length]` is ignored and the original is kept. The tests use 16 beats, i.e. 4 bars. Reason: a DJ wants the cue 4 bars *before* a drop so the incoming track can be started and run into it.
- **Ours:** none. Our mix planner already thinks this way (`mix/plan.py` starts the overlap at `cue_bar - overlap`; `setplan.py` uses "last 8 bars of the chorus" as the exit) but derives it privately and never publishes it.
- **Build:** for each hot cue publish `lead_in_s`: the time N **grid bars** earlier (default 4 bars, 8 for Chorus and Up entries), clamped at bar 0. Done on our variable-bar grid, not a constant BPM, which is strictly better than theirs. Field `hot_cues.hot[i].lead_in_s` and `lead_in_bars`. File: `phrases.py`.
- **Test:** on a grid with a tempo change, `lead_in_s` lands exactly on a bar and equals the bar N earlier; at the song start it clamps to bar 0 with `lead_in_bars` reduced; never negative.
- **Effort:** S. **Priority:** P1 (feeds F17).

### F7. Active loop cues at the first and last cue (intro loop, outro loop)
- **Their code:** `Generator.cs:444-488`, `Config.cs:170,177`, `Program.cs:81-82,137-144`, tests `LoopTest`, `LoopHotCueTest` (`Tests.cs:264-284`).
- **What it does:** if the first cue (in time) is earlier than every existing cue it becomes a loop of `LoopIntroLength` beats; the last cue, if later than all existing, becomes a loop of `LoopOutroLength` beats. Loop start is the grid beat nearest the cue; loop end is that beat index plus the length, clamped to the last beat. Length must be a power of two up to 512 beats (`Program.cs:137-141`). In the Rekordbox record the loop is stored as an out time, a beat-loop size field encoding the length (65536 times length plus 1: 262145 for 4 beats, 524289 for 8, visible in the expected JSON), and a loop flag; hot loops use colour 255. The expected output shows a 4-beat loop at 0 ms to 1904 ms (about 126 BPM) and an 8-beat outro loop of 3.8 s.
- **Ours:** no loop cues. We *do* have the material to do this better: `intro.py:106 loop_seam` scores a loop's seam, and `intro.py:131 select_donor` already looks for a drums-only or bed loop with a harmonic-fit score.
- **Build:** add `loops: {intro: {start_s, end_s, beats}, outro: {...}}` to the analysis. Pick the loop start on the first or last cue bar, length in {4, 8, 16} beats, choose the length with the lowest `loop_seam` discontinuity on the drum stem and require end minus start to be exactly N grid beats (not constant-BPM arithmetic). Skip when seam score is bad and say why in a `qa` entry. Files: `phrases.py` (selection), reuse `intro.loop_seam`.
- **Test:** loop length is a power of two, `end - start` equals the grid time of N beats on a variable-tempo grid within 1 ms, loop start is on a beat, a song with a click at the seam is rejected and reported.
- **Effort:** M. **Priority:** P2 (Intros could use the outro loop as an extendable tail; not needed for the first release).

### F8. Per-cue energy level (1 to 8) drives cue colour and the comment text
- **Their code:** `Generator.cs:661-662` (energy picks the colour slot), `:727-730` (comment from a template where `#` becomes the energy), `SeratoCue.cs:123-137` (energy read from the digit in a cue named "Energy N"), `Config.cs:73,127`, tests `CreateMinDistanceCuesTest` and `LoopHotCueTest` (comments "Energy 5", "Energy 6", "Energy 7").
- **What it does:** Mixed In Key stores an energy value at each cue. CueGen uses it to colour the cue (energy minus 1 chooses an entry of the 8-colour list) and to write "Energy N" as the cue's comment, so a DJ sees where energy rises while browsing. It does not compute energy or its changes.
- **Ours:** `energy.py` gives one number per song (and `setplan.chorus_lift_db` a chorus lift). `phrases.py` records per-bar `mix_db`. There is no per-cue energy.
- **Build:** `phrases.cue_energy(phrase_list, mix_db, drum_db, vocal_active)` returns, for each hot and memory cue, `energy` on a 1..8 scale (method: rank of the cue's following 8-bar window of mix level plus drum level against the song's own bar-level percentiles, so it is relative to the song, not absolute) and `delta` (following 8 bars minus preceding 8 bars, in dB). The stated limit: song-relative, a heuristic score, not a probability and not comparable with MIK's value. File: `phrases.py`; record fields `energy`, `energy_delta_db`.
- **Test:** synthetic song with a quiet intro, a loud chorus and a breakdown: chorus cue energy exceeds the intro cue, the breakdown cue has a negative `delta`, all values are integers 1..8, and a constant-level song gives all-equal values.
- **Effort:** M. **Priority:** P1 (the base of F17 and of the site's cue strip).

### F9. Track-level energy as a tag and a colour
- **Their code:** `Generator.cs:281-297` (`CreateColorEnergy`: track colour id is 9 minus energy for energy 1 to 8), `:106-189` and `:299-347` (an "Energy" tag group with eight children "1" to "8"; a song gets exactly one, any other energy tag is removed), `Config.cs:113,120`.
- **What it does:** turns the MIK track energy into a sortable tag and a track colour so a crate can be sorted by energy at a glance. The "replace the old tag" rule keeps one value per song.
- **Ours:** `energy.py` has a track energy in a different scale; `manifest.py` carries tags. No 1..8 integer is exposed, and the site has no colour for it.
- **Build:** `energy_level` (1..8) in the analysis record, from the existing `energy.py` score using fixed bins stated in the docs; one tag value per song (a field, not a list). File: `energy.py` and `upgrade.py`; site-v3 can read it for the track list.
- **Test:** bin edges are monotone; each score maps to exactly one level; re-running does not change the level for an unchanged song.
- **Effort:** S. **Priority:** P2.

### F10. Mood-specific phrase vocabularies and colours
- **Their code:** `PhraseEntry.cs:8-17,61-136,138-213,215-291,293-380`, `PhraseTag.cs:8-13,27`.
- **What it does:** the phrase tag stores a track-wide *mood* (High 1, Mid 2, Low 3). Each mood has its own phrase ids: Low and Mid use Intro, Verse 1 to 6 (with a/b/c variants in Low), Bridge, Chorus, Outro; High uses Intro, Up, Down, Chorus, Outro (a dance-music vocabulary; ids 1, 2, 3, 5, 6). The colour of a phrase is also per mood: for example a Chorus is table index 26 (Low), 23 (Mid) and 18 (High); Intro is 44, 40 and 42; so the same role is shown in a related but different hue by mood. The first three are in 64-entry colour index form, plus an RGB list per mood (`:95-107,172-184,250-262`).
- **Ours:** one label set for every song, one colour per label. Our `label_phrases` uses all seven labels everywhere.
- **Build:** a `phrase_mood` field (high/mid/low) from genre and track energy (`genre.py`, `energy.py`). For `high` mood, restrict labels to Intro, Up, Down, Chorus, Outro and cue the Up (build) and Down (break) starts first; for mid and low, Verse and Bridge. Colour shade by mood. Limit: I could not check how Rekordbox picks the mood, only that it stores one. File: `phrases.py`, `genre.py`.
- **Test:** an EDM-style synthetic song (4-on-the-floor, little vocal) gets `high` and no Verse or Bridge cue; a sung ballad gets `low` and no Up/Down; the mapping is deterministic.
- **Effort:** M. **Priority:** P3.

### F11. A reduced, distinguishable cue palette
- **Their code:** `Generator.cs:652-653` (16 of 64 table entries chosen: indexes 49, 56, 60, 62, 1, 5, 9, 14, 18, 22, 26, 30, 32, 38, 42, 45; default picks are the 1st, 4th, 6th, 9th, 12th to 15th), `:655-692` (`GetColor`), `ColorTable.cs:8-77` (64 hue steps from green through blue, cyan, yellow, orange, red, pink, purple), `:79-90` (the 8 track-colour swatches).
- **What it does:** from the 64-colour table it keeps 16 well-separated entries and defaults to 8 of them, so neighbouring cues do not look alike. Selection by role, by energy, or by cue number in that order of preference (`:661-663`).
- **Ours:** 7 hand-picked hex values, no check that they stay apart for colour-blind viewers, and Intro and Outro share one hue (`#30d5c8`).
- **Build:** a palette module with 8 role colours plus an energy ramp, and a test that computes pairwise colour distance (CIELAB delta E) and a simulated deuteranopia distance. Intro and Outro get distinct hues. File: `phrases.py` (`CUE_COLOURS`), consumed by `waveform.py` and the site.
- **Test:** all pairwise delta E above a stated minimum (I propose 20) in normal and simulated-deuteranopia view; palette has no duplicates.
- **Effort:** S. **Priority:** P3.

### F12. Names: default group names, user-defined names, and a comment template
- **Their code:** `Generator.cs:349-358` (default names), `:426-428` (name per group), `:727-730` (comment: energy template if energy is known, otherwise the name), `Config.cs:141`, `Program.cs:76,121-125`.
- **What it does:** each cue carries a short text, either the role name or an energy template. Names can be replaced per group from the command line, so a DJ can use their own words.
- **Ours:** "Start", "Chorus n", and the raw label. Choruses are numbered, which is better than theirs. We have lyrics (`lyrics.py`) and they have not.
- **Build:** `name` plus an optional `hint` per cue: for Verse and Chorus runs, the first 3 to 4 words of the first sung line (from our word timings, only if the word confidence is above the usual threshold), kept in the clean/explicit version pair we already track so an explicit word never shows in a clean build. Customer value: the cue strip reads "Chorus 1 · 'turn the lights'" instead of a colour block. File: `phrases.py` (names), `lyrics.py` (first line lookup).
- **Test:** hint is at most 4 words; the clean version never contains a word from the explicit-only list; no hint when lyric confidence is low; deterministic.
- **Effort:** M. **Priority:** P2.

### F13. Idempotent regeneration: own cues are marked, user cues are kept
- **Their code:** `Generator.cs:520-540` (merge: delete only cues whose id carries the tool's marker and whose hot/memory kind matches the run), `:651,701-702` (marker prefix in every generated id), `:545` (remaining capacity = cap minus existing cues of that kind), `Config.cs:43` (`Merge` default true), `Program.cs:63` (`--remove` takes back only its own), `Tests.cs:131-142` (`RemoveOnlyTest`), and `:204-212` (`DryRunTest`: a dry run changes nothing).
- **What it does:** you can run it again after changing a setting; it removes what it made, leaves the DJ's hand-set cues alone, and only fills the slots that remain. This is the safest part of the design.
- **Ours:** `analysis.json` is rebuilt whole; `upgrade.py` can leave the file unchanged but nothing separates auto cues from edited ones.
- **Build:** every cue gets `source` (`auto` or `user`) and a stable `id` (hash of track sha256, role, bar). A re-analysis replaces `auto` cues only, keeps `user` cues, and treats `user` cues as occupying slots and spacing (F5). Needed as soon as the site allows cue editing, and for the "learning over time" requirement (DJAI-190) without customer audio. File: `cues.py` (F18), `upgrade.py`.
- **Test:** run twice: identical output; edit one cue to `user`, re-run with changed settings: the user cue survives byte-for-byte, auto cues are replaced, the total never exceeds 8 hot; dry-run mode returns a diff and writes nothing.
- **Effort:** M. **Priority:** P2.

### F14. Hot-cue slot rules (and a quirk to avoid)
- **Their code:** `Generator.cs:705-710`; expected output `CreateHotCuesFromPhrasesTest.json` and `LoopHotCueTest.json`.
- **What it does:** the next free hot-cue slot is one more than the highest used slot, in time order. The code skips slot 4: the expected JSON shows slots 1, 2, 3, 5, 6, 7, 8, 9 for eight cues. I do not know why (I could not confirm it from the repo; it may be a Rekordbox detail), and **we should not copy it**. Slots follow time order, so deleting one cue re-letters all the later ones.
- **Ours:** letters A to H assigned in time order after the cull, same drawback.
- **Build:** role-pinned slots: A = Start (first downbeat), B = first Verse, C = Chorus 1, D = break (Down or Bridge), E = Up (build), F = Chorus 2, G = last Chorus, H = Outro. A role with no cue leaves its slot empty. Reason: a DJ's hands learn "H = outro" across the library. No claim yet that this is what customers want (owner's ear and customers decide); make it a profile option, default role-pinned. File: `phrases.py`.
- **Test:** every track has Start on A and Outro on H whenever those roles exist; cue letters never change when an unrelated cue is removed; at most 8.
- **Effort:** S. **Priority:** P2.

### F15. Three cue sources with a fallback chain, and Serato/MIK tag reading
- **Their code:** `Generator.cs:494-508` (phrase path, or Serato markers, or MIK tag cue list), `TagFile.cs:26-87` (MP3/ID3 attachment frames and FLAC Xiph comments), `SeratoCue.cs:74-138`, `SeratoMarkers.cs`, `KeyAttachment.cs`, `EnergyAttachment.cs`.
- **What it does:** reads cues, key and energy that other programs (Serato, Mixed In Key) saved inside the audio file's own tags: Base64 data in an ID3 attachment or a FLAC comment field, then a binary record per cue (index, time in ms, RGB colour, name). It prefers Serato markers, then the MIK list.
- **Ours:** no tag reading of foreign cue data. Our customers upload their own songs; many will carry Serato or Rekordbox cues they set by hand.
- **Build:** `tags_import.read_foreign_cues(path)` returns cues with `source: user` and a note of origin; used as (a) cue inputs that win over auto cues (F13) and (b) **independent evidence of beat 1** for `downbeat.py`: a hand-set cue is usually on a downbeat or phrase start, so it is a vote for the bar phase. Read only, never written back, original audio untouched. Caveat: this is a parsing task with several formats and I have not verified the format variants; start with the two CueGen handles.
- **Test:** fixture files built in the test (tiny tagged MP3 and FLAC written with a tag library, no recordings committed); cue count, time, name and colour round-trip; a corrupt tag returns an empty list, never raises.
- **Effort:** M. **Priority:** P3.

### F16. Rekordbox's phrase record carries fill-in flags and positions
- **Their code:** `PhraseEntry.cs:440-591` (fields `Fill` and `BeatFill` at 580 and 590, plus a mood-dependent "bank" in `PhraseTag.cs:43-45`), `PhraseTag.cs:17-53`.
- **What it does:** each phrase has a "fill" flag and a beat number for the fill. CueGen parses both and never uses them; the source labels several other fields only as unknown or K1/K2/K3 (so I report only that they exist). My reading, not confirmed by their code: Rekordbox marks that a phrase ends with a drum fill and where the fill starts.
- **Ours:** `fills.py` *renders* fills for joins. No analysis marks where a track's own fills are.
- **Build:** `phrases.detect_fills(drum_stem, grid, phrases)`: in the last bar of each phrase, compare drum onset density and level to the preceding 3 bars; if onset count is at least 2x and the level rises, store `fill: {start_beat, bar}`. Use: a transition should end exactly on the next downbeat after a fill (the DJ rule `fills.py` already states), and a track's own fill is the best moment to hand over. Drum onsets exist in `grid.py:365 drum_onsets`. Stated limit: a heuristic, no human labels.
- **Test:** synthetic drum stem with a 1/16 roll in the last beat of bar 8 is detected with start within one beat; a steady pattern has none; the fill start never lies after the phrase end.
- **Effort:** M. **Priority:** P2.

### F17. Use cues as a planning input to Mix and Intros (the main proposal)
- **Their code:** none (CueGen stops at writing cues for a human). This finding is ours, built on F6, F8, F16.
- **Ours:** the planner computes entry and exit on its own: `mix/plan.py:87-90` (overlap is the last N intro bars, cue = native bar 8), `setplan.py:251 entry_exit_bpm` and the "last 8 bars of the chorus" exit, `intro.py:132 prepare_track(cue_bar=...)`. Published cues are not read.
- **Build:** `cues.transition_windows(record)` returns, per song, `entry_points` (ranked: first downbeat after the intro, Chorus 1 minus lead-in, Up start) and `exit_points` (Outro start minus 0, last chorus end, a fill start from F16). Each carries `bar`, `time_s`, `energy`, `energy_delta_db`, `confidence`. The planner scores a join higher when an exit point's energy matches the next song's entry point and the join lands on phrase starts of both songs (the lattice from `phrase_lattice` says which bars are phrase starts). Rule to encode: never end a blend inside a phrase that is shorter than 4 bars; prefer an entry whose `energy_delta_db` is positive. Reasoning only; whether it sounds better is for the owner's ear, not claimed here. Files: new `cues.py` (F18), a scoring term in `setplan.transition_score`, and `mix/plan.py` reading `entry_points`.
- **Test:** on three synthetic songs the planner picks the exit with the matching energy; a join never starts inside a stub phrase; with cues removed the plan equals today's plan (regression guard); every chosen point is on a grid bar.
- **Effort:** L. **Priority:** P1.

### F18. Test method: a matrix of scenario runs against golden JSON
- **Their code:** `CueGen.Test/Tests.cs:21-353` with `json/*.json`: one small database, one test per option (min distance, hot cues, remove only, glob, date, loops, offset, order, dry run, merge), each compared with a stored JSON.
- **What it does:** every configuration option has its own expected output; the combination coverage is why a refactor is safe.
- **Ours:** one test of the cue set, no option matrix, no stored expected output.
- **Build:** `tests/test_lean_cues.py` with synthetic phrase lists (no audio committed) and golden JSON files under `tests/golden/`, one per option of the new `cues.py` module (profile, cap, spacing, lead-in, loops, merge, dry run). Create `src/djai/lean/cues.py` as the home for F5, F6, F13, F14, F17 so `phrases.py` stays about labelling.
- **Test:** the matrix itself; CI runs it; any change to a golden file needs the diff in the PR.
- **Effort:** M. **Priority:** P2.

### F19. A cue profile per product (what to compute for which output)
- **Their code:** `Config.cs:11-185` and `Program.cs:52-84`: about 25 options, including phrase order and names, caps, merge, spacing.
- **What it does:** one engine, many tidy outputs, chosen by config.
- **Ours:** one fixed output.
- **Build:** three profiles in `cues.py`: `mix` (only entry and exit points and lead-ins, for the planner), `dj` (8 role-pinned hot cues plus memory cues, loops), `site` (strip for the player: roles, names, hints, energy). All three come from the same analysis pass. Customer impact: the site gets a clean strip, the DJ-pack gets hot cues, the engine gets windows.
- **Test:** the three profiles from the same record are consistent: every `mix` point appears in `dj` or `site`; caps hold; same input gives the same output.
- **Effort:** S. **Priority:** P2.

### F20. Do not adopt: constant-BPM arithmetic, frame at 150 per second, hash-in-id marker
- **Their code:** `Generator.cs:515,694,735-737` (assume 120 BPM when unknown; one BPM for all bar arithmetic; frame = ms times 150 / 1000), `:651,701` (id carries a fixed text prefix).
- **Why not:** a constant BPM breaks on tempo curves (we have them, DJAI-062/064); 150 frames per second is a Rekordbox detail; a fixed prefix in an id is a database trick. Use grid bars and our own stable id (F13).
- **Priority:** none (recorded so nobody re-derives it).

## Gaps in CueGen that we should not inherit

1. No first-downbeat estimator; it trusts the host grid, then snaps to beat number 1 of that grid. Ours (`downbeat.py`) is better.
2. Spacing only against existing cues, constant BPM.
3. No energy computation; reads MIK values.
4. Slot numbering skips slot 4 for reasons I could not establish; time-order slots shift when cues are removed.
5. Min spacing and loops do not look at the audio (no seam check). We have `loop_seam`.

## Top 5 to build first

1. **F17 cues as planning input (L, P1):** `src/djai/lean/cues.py` plus a term in `setplan.transition_score` and `mix/plan.py`. Today our cues are display-only; this is where they pay for themselves.
2. **F8 per-cue energy and delta (M, P1):** `phrases.py`, new record fields `energy`, `energy_delta_db`; the base for F17 and for the site's cue strip.
3. **F6 grid-bar lead-in per cue (S, P1):** `phrases.py`, field `lead_in_s`; the entry window the planner needs.
4. **F3 cue-on-grid invariant (S, P1):** `phrases.validate_cues`, called at the end of `upgrade.py`; one guard that protects every later use.
5. **F13 plus F18 stable ids and the golden test matrix (M, P2):** `cues.py`, `tests/test_lean_cues.py`; makes re-analysis safe and everything above testable. (If the coordinator wants only four P1s first, take F17, F8, F6, F3 and put F13/F18 straight after.)

Next in line: F16 fill detection (M, P2), F12 lyric hints on cue names (M, P2), F7 loop cues (M, P2).
