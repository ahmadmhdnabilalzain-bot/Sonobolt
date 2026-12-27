# Analysis record: what it holds and what was measured (ledger DJAI-491, DJAI-488, DJAI-477)

22 December 2026. **Implemented and measured on synthetic audio and a small public set. Not accepted by listening,
not run on the owner's songs, not compared with any DJ software** (there is no rekordbox output to compare with).
Nothing in the order flow calls the record yet. Scores are heuristics, not probabilities.

## Added to `analysis_record/1` (all optional: older records load unchanged, `record.load`)

| block | holds | module |
|---|---|---|
| `vocals` | sung spans (s, bars, soft/normal/loud), sung share per bar, `vocal_stem` or lower-quality `mix` | `analysis/vocal_activity.py` |
| `cues` | hot cues A-H, memory cues, 4/8/16-bar loops, mix-in/out, fade-in/out | `analysis/cues.py` |
| `autogain` | integrated LUFS, sample and true peak, gain to -14 LUFS held under -3 dBTP | `analysis/autogain.py` |
| `block_status` | `ok` / `uncertain` / `failed` / `not_run` and a reason for every block | `analysis/schema.py` |

Phrase mood and fills are the values the `sections` block already produces. `analysis/track_view.py` is the
read-only question set for the engine and the agents (`None` = unknown, `[]` = looked and found nothing).

## Field coverage against `docs/research/deep/pyrekordbox.md` section 1

Now in the record: beat grid and tempo map, 3-band waveform (150 columns/s and overview), peak pyramid, key, phrases
with mood and fills, vocal timeline, hot and memory cues, loops, fade markers, auto gain and peaks, content start
and end, censor spans (`lyrics`), title / artist / album.

Not covered: cue colours and user cue names; active-loop flag and loop length as a beat fraction; "load" cue;
file facts (codec, bit rate, bit depth, size, channel count); analysis lock or customer-edit list; Open Key and a
key sort index; remixer, label, year, ISRC, mix name; headline average/min/max BPM for dynamic tracks (only what
the `bpm` block already gives); seek table. User data (rating, colour tag, play count, playlists) is not analysis.
No rekordbox export (DJAI-357).

## Cues, fades, auto gain (synthetic only)

Cue, loop-end and mix points are downbeats of the record's grid. Fades: ramps of 4 s are missed, 6 s and longer are
found; times are approximate (the loud end of a 20-30 s ramp can be reported 3-6 s inside it; a 45 s ramp is only
partly reported). A long natural ring-out can read as a fade-out. Loudness: a 997 Hz stereo sine at -23 dBFS reads
-23 LUFS within 0.1; an inter-sample peak case reads -6 dBTP within 0.15 dB.

## Vocal positions

Frames are 10 ms. Scores in the block are heuristics, not probabilities.

### Synthetic songs, held-out settings
Formant voice with vibrato, breath noise, reverb tails, drums, bass, chords, bleed added to the vocal stem.
Parameters were set on seeds 0-3 (90-130 BPM, phrases -14 to -38 dBFS). Reported once on seeds 100-109 with other
ranges (72-174 BPM, phrases -12 to -42 dBFS, more reverb and bleed): 112 phrases, 600 s. "Naive" = frame RMS above
the 95th percentile - 20 dB. "No-voice" = breaths and bleed only, seconds wrongly reported.

| path | P | R | F1 | onset / offset median error | soft-phrase recall | no-voice false s of 600 |
|---|---|---|---|---|---|---|
| stem (with other stems) | 0.98 | 0.87 | 0.92 | 8 / 35 ms | 26 of 42 | 1.4 |
| stem, other stems absent | 0.65 | 0.99 | 0.79 | 293 / 86 ms | 42 of 42 | 342 |
| mix only | 0.86 | 0.57 | 0.69 | 200 / 255 ms | 1 of 42 | 14 |
| naive on stem | 0.75 | 0.80 | 0.77 | 8 / 48 ms | 19 of 42 | 592 |
| naive on mix | 0.45 | 0.99 | 0.62 | 742 / 882 ms | 42 of 42 | 593 |

"Soft" = the two quietest levels (-42, -32). By level (stem with others): -12/-18/-24 all found, -32 20 of 21,
-42 6 of 21. A -42 dBFS phrase is about 30 dB under the band, where the bleed gate (27 dB) removes it.

### JamendoLyrics (real songs, CC BY / CC BY-SA only: 13 of 79 files)
Truth: union of the word spans, gaps under 0.35 s bridged. The annotations mark lyrics, so wordless vocals count as
false positives and held notes past a word's end may too. Split by sorted file name, fixed before any result: first
2 songs for tuning (one mix threshold changed; stem path unchanged), other 11 reported (2311 s, 296 truth spans,
sung share 0.62). Stems: htdemucs (demucs 4.1.0, CPU), installed in the scratch venv as a measuring tool only.

| path | P | R | F1 | per-song F1 median (min-max) | onset / offset median error |
|---|---|---|---|---|---|
| htdemucs stem (with other stems) | 0.94 | 0.97 | 0.95 | 0.96 (0.90-0.98) | 44 / 129 ms |
| htdemucs stem, others not given | 0.94 | 0.97 | 0.95 | 0.96 (0.90-0.98) | 48 / 130 ms |
| naive on stem | 0.95 | 0.88 | 0.92 | 0.92 (0.88-0.95) | 26 / 71 ms |
| mix only | 0.68 | 0.96 | 0.80 | 0.79 (0.68-0.95) | 3.6 / 3.5 s |
| naive on mix | 0.65 | 0.99 | 0.79 | 0.77 (0.63-0.95) | 6.3 / 5.9 s |
| "always sung" | 0.62 | 1.00 | 0.77 | - | - |

Onset/offset error: per truth span, the earliest start and latest end of the detected spans overlapping it; large
values mean detected spans run across several phrases.

### What this means
- Stem path: usable for positions; the gain over a plain energy threshold on real stems is mainly recall
  (0.97 against 0.88). No soft-level labels exist in the real set, so soft-singing recall is synthetic only.
- Mix path: on real songs it is barely better than calling the whole track sung. Treat it as "no reliable vocal
  positions"; the block says "uncertain".
- Without the drums/bass/other stems, instrument bleed within 40 dB of the loud singing is counted in the synthetic
  test (block says "uncertain").

## Waveform against the grid (synthetic only)
Method: kicks (pitch-swept sine, 0.5 ms attack, 2 ms noise) and 2 ms 4 kHz clicks at known times; 44.1/48 kHz;
90/128/174 BPM; durations with duration*150 non-integer; decoded by audio_io.load; offset = first detail column
(player drawing: i/cols_per_s) minus floor(beat*cols_per_s). "@16" = peak >= 16/255, "@1" = any non-zero.

| offset, columns (6.7 ms) | before (zero-phase) | after (causal) |
|---|---|---|
| WAV/FLAC kick low@16 | -2..-1 | 0..+1 |
| WAV/FLAC kick mid@16 | -2..-1 | 0..+1 |
| WAV/FLAC kick low,mid @1 | -4..-3 | 0..+1 |
| WAV/FLAC kick high | -1..0 | -1..0 (@16: 0) |
| MP3 (with/without header) kick low,mid @16 | -2..-1 | 0..+1 |
| M4A/ADTS kick low@16 | -2..-1 | 0..+1 |
| MP3/AAC @1 (faint) | -6..0 | -6..+1 (codec pre-echo, in the decoded samples) |
| 10-minute track, first/last 10 beats @16 | -2..0 | 0..+1 (no drift) |

Untrimmed delay in the ffmpeg decode (not a waveform error; the grid sees the same samples):
MP3 without gapless header 1105 samples (25 ms, 3.75 columns), raw ADTS 1024 samples (23 ms). WAV, FLAC,
MP3 with header, M4A: 0.
AAC high-band pre-echo on the first two kicks of a file reaches -4 columns (@16); click-only M4A too.
Limits: synthetic signals; real masters not measured.

The columns are now filtered causally (`waveform.display_bands`): the old zero-phase split drew a kick 2-4 columns
early. The cost is about 3 ms of group delay in the low band. `split_bands` (used by `grid_view`) is unchanged.
`waveform_v2.json` files written earlier keep the old columns until regenerated. `waveform.render_zooms` draws the
whole song, 16 bars and 1 bar with bars numbered from 0 and beat 1 in red. The tests are in
`tests/test_analysis_waveform_alignment.py`.
