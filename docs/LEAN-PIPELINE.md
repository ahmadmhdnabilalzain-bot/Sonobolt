# Lean mixing pipeline (`djai.lean`)

Started 3 November 2026 under DJAI-049/050/051: one direct path from ordinary
recordings to a beat-aligned DJ mix, replacing the receipt-heavy development
adapters for new work.

## Run

```sh
python -m venv .venv && . .venv/bin/activate      # Python 3.11–3.12
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
pip install demucs beat-this faster-whisper librosa soundfile soxr scipy numpy matplotlib
# FFmpeg with librubberband must be on PATH

# per-song DJ edits with an automatic QA table; default --style djedit:
# 8-bar intro -> chorus copy -> verse 1 .. mix chorus -> 8-bar outro
# (--style chorus: 8-bar intro + song + outro after chorus 3; --sections auto|structure|analysis)
python -m djai.lean.cli prepare SONGS... --work WORK/tracks --mvsep-root STEMS --out OUT

# 8-bar intro (the song's own passage when usable, else generated) + the whole song, per song
python -m djai.lean.cli intros SONGS... --work WORK/tracks --out OUT [--no-native] [--riser] [--keep-wav]

# fixed order mix
python -m djai.lean.cli mix SONG1.mp3 SONG2.mp3 SONG3.mp3 --work WORK/tracks --mvsep-root STEMS --out OUT

# client flow: plan order by BPM/key/energy, optional request, render
python -m djai.lean.cli set SONGS... --work WORK/tracks --mvsep-root STEMS --out OUT \
    [--shape build|descend|peak_middle|as_given] [--start ID] [--end ID] [--minutes 60]
```

`--mvsep-root DIR` uses MVSEP BS-RoFormer SW stems from `DIR/<song stem>/`
(drums, bass, guitar, piano, other, vocals); without it the CLI uses stems already cached in the work folder, else runs HTDemucs locally (`analyze.separate`). The web app separates with BS-RoFormer (`stems_local.py`) or MVSEP (`DJAI_STEMS_BACKEND`) and writes the result into that cache.

Modules: `grid`, `analyze`, `lyrics`, `sections`, `intro`, `stretch`, `mix`,
`fx` (40 synthesized transition effects, copyright-free), `setplan` (Camelot
key, heuristic energy, BPM-feasible ordering), `cli`.

Outputs: `mix.wav` (float), `mix.mp3` (320 kbps), `prepared_N_*.wav` (each
song with its generated intro), `mix_report.json`. Per-track analysis is cached
in `WORK_DIR/<song stem>/` (stems, beats, ASR, `analysis.json`).

## What each stage does

| Stage | Method | Requirement IDs |
| --- | --- | --- |
| Stems | CLI: HTDemucs (drums/bass/other/vocals), local CPU. Web app: BS-RoFormer (`stems_local.py`) or MVSEP (`web/stems.py`) | DJAI-027 |
| Grid | Beat This! `final0`; beats numbered against one fitted tempo (missed/extra detections can't shift the bar count); regular grid when drift < 25 ms with ≤ 10 % off-grid detections and no long off-grid run, else cleaned raw beats; bar phase = modal downbeat vote, half-bar ties resolved by kick strength; snapped to drum transients | DJAI-006/011 |
| Lyrics | faster-whisper `large-v3-turbo` on the vocal stem, no VAD (VAD drops sung passages); language voted over the five loudest 30 s windows | DJAI-018/043 |
| Choruses | 8-bar windows scored by beat-synchronous chroma similarity + repeated-word overlap + loudness + vocal activity; adjacent windows merged; boundaries refined to bars whose words repeat, snapped to the 4-bar phrase grid from the first vocal bar, rounded to 8/16 bars while still sung | DJAI-047 |
| Exit | End of chorus 2; moved one bar later when a held note crosses the bar line and dies inside the next bar | DJAI-003 |
| DJ edit (`--style djedit`, default for prepare/mix/set) | `djedit.py`: every song rebuilt from blocks cut on source downbeats, sample-exact: 8-bar intro (cue = pasted chorus start) -> one copied chorus -> original from verse 1 through the chorus that follows it (the mix chorus; the next intro overlaps its last 8 bars). Song starting with its chorus: no paste, intro -> chorus 1, mix chorus = next chorus. Joins: 8 ms equal-power crossfade ending on the one; pickups carried from the vocal stem (<= 1 bar, else cut a bar earlier); copied chorus's last word continues <= 1/2 beat over the join; a previous line's word sounding on a block's first downbeat is muted; fill from `fills.py` (else `fx.sweep_for`) ending on each join. Sections from `structure.json`, else derived from `analysis.json` + ASR | DJ edit format (Nov 2026) |
| Intro | Best 4-bar same-song donor (steady drums, bar-to-bar rhythmic repetition, low vocal bleed), repeated twice, drums + bass + restrained OTHER, final-bar roll/lift from the song's own drums (`intro_audio.make_intro`); joins the original at its first sustained vocal bar; vocal pickup carried from the vocal stem | DJAI-011..016 |
| Overlap | Incoming intro (at the song's groove level) covers the second half of the outgoing 16-bar chorus 2 with its fader fully up. Bars 1–4: outgoing bass untouched, incoming bass knob at −12 dB; bars 5–6: knobs cross; bar 7: incoming bass only; the outgoing song keeps singing its last line and fades inside bar 8; outgoing vocal faded before an incoming pickup if they would collide. `--style outro` instead puts the incoming intro under the outgoing song's 8-bar outro | DJAI-002/003/004/052 |
| Tempo | Midpoint BPM, pairs at most 10 BPM apart. Outgoing ramps slowly (16 bars) and is exactly at the midpoint when its chorus 2 starts, holding through the overlap; incoming plays the overlap at the midpoint and returns slowly (16 bars) afterwards. Changes ≤ 2 % use libsoxr resampling (pitch follows, ≤ 35 cents); larger ones use Rubber Band (pitch kept) | DJAI-005/053 |
| Ending | Last song: after chorus 3 (when detected) an 8-bar outro from its intro bed; otherwise plays to its end | DJAI-022/023 |
| Effects | Outgoing last bar: 1/8-note echo-out (decays inside the bar) + a riser from the FX bank, both ending exactly on the handover downbeat; outro: half-bar sweep ending at the cut; intro: same-song drum roll/lift in its last bar | DJAI-057/058 |
| Level | Per-song channel trim to the median loudness of the part actually played (±6 dB), checked per song in the finished mix; then one uniform master gain to −3 dBTP, re-checked on the MP3. No compression or limiting | DJAI-026/057 |
| Set order | Key (Krumhansl on harmonic stems → Camelot), energy 0–1 (loudness, drum onset rate, BPM, brightness, chorus lift), adjacent songs ≤ 10 BPM apart; default energy build-up, client shapes and fixed first/last song; optional target duration | DJAI-056 |

## First real result — 3 November 2026

Say It Right (117 BPM) → 3 Daqat (118) → Sapés comme jamais (120), from the
playlist #24 private inputs. 7:58 mix.

* Choruses found: Say It Right bars 32–48 and 64–80 (1:06, 2:12); 3 Daqat
  31–47, 63–79, 103–119 (ASR language Arabic); Sapés 19–35, 51–75. Say It
  Right's exit was checked against word timings (last chorus word ends
  2:42.5, the bridge starts 0.4 s after the 2:44.5 downbeat).
* 3 Daqat's last chorus word is held 0.8 s across the bar line; the sustain
  rule moved its exit one bar later.
* Independent checks on the rendered file (fresh Beat This! pass): no
  irregular beats through either overlap; detected downbeats within 5.6 ms and
  3.5 ms of the planned handovers. Vocal-stem overlap between decks: 0.0 s.
  WAV/MP3 true peak −3.1 dBTP.
* Master gain −7.55 dB, set by 3 Daqat's own +2.6 dBTP master (after its
  +1.9 dB loudness trim), not by the transitions. Without a limiter the whole
  mix is therefore about −17 LUFS.
* Each handover drops 3–4 dB RMS because the incoming song enters at its first
  verse, which is quieter than the outgoing chorus.

Not established: listening acceptance, chorus accuracy beyond these three
songs, behaviour on irregular-meter or tempo-changing recordings, and
residual-vocal absence in the intro beds.

## Confirming a song's structure from outside the audio (DJAI-323)

The engine finds the first main vocal from the vocal stem and the lyrics transcription. Both can fail together: on
Track06 (2 Dec 2026) the transcription heard no words in a sung opening chorus, so the engine skipped it and started the
song 57 seconds late. The owner's rule: a **confirming agent** checks the song against a source that labels its verses and
choruses, today **Genius** (genius.com marks `[Verse 1]`, `[Chorus]` ... by section, in Arabic for these songs), and the
engine uses what it confirmed. Later the agent runs on its own through the Anthropic API; until then the session that is
working on the songs acts as the agent (a lookup per song, then the file below).

`WORK/<song stem>/confirmed.json`:

```json
{"source": "genius.com + owner", "checked_by": "claude session", "genius_url": "https://genius.com/...",
 "genius_order": ["hook", "verse 1", "hook", "verse 2"], "opens_with": "hook (chorus)", "first_vocal_s": 45.0,
 "note": "free text"}
```

`first_vocal_s` is where the first main vocal section (verse or chorus) starts in the original recording. `analyze()` moves
its first-vocal bar to the grid's nearest bar start (at most 0.75 bar away) and records `confirmed` (what it changed) and
`confirmed_input` (the file's content; the cached analysis is recomputed when it changes) in `analysis.json`. A missing
file changes nothing; a malformed one is an error. Module: `src/djai/lean/confirmed.py`.

**What the first Genius pass showed (seven songs, 2 Dec 2026, read by cheap lookup agents, not heard):** Track06 opens with
the hook (the owner puts it at 45 s); Heseeny's page lists a hook first and Men Gheir Kalam's lists verse 1 and a hook
before the verse 2 that the engine had taken as the first vocal (the transcription heard no words before 89.7 s);
Narein, Track07 and Garee2a open with verse 1, which agrees with the engine's cue; Nano opens with verse 1 after a spoken
intro that Genius does not list. **Limits:** Genius gives the ORDER of sections and their lines, not times; the time in
`confirmed.json` still comes from a person or from matching the first lines against the audio. The lookup text is
community-written and can differ from the recording. Nothing here is validated by listening.

## Intros (native reuse, fill, pickup, kicks, riser)

Code: `src/djai/lean/native_intro.py` (finder, builder), `src/djai/lean/intros.py` and the `intros` command
(per-song intro + original song, report), wiring in `cli.build_deck` (chorus style only; the djedit style
and the web full-songs preset are unchanged). **Opt-in:** the native intro is used only by the `intros`
command (on unless `--no-native`) and by callers that pass `build_deck(native_intro=True)`; `build_deck`
defaults to the generated intro, so `prepare`, `mix` and `set` behave as before. How a native deck behaves
inside a mix is **not verified**: it has no `intro_other`, so the key-clash rule cannot strip the melody
from it, and `ears.introcheck` has not been run on native decks. Any error inside the native attempt falls
back to the generated intro (the reason is recorded as `native_intro_skipped`). Status: **implemented and unit-tested on synthetic audio;
measured on four real songs (1 Dec 2026); not listening-accepted.** Every threshold is an engineering policy,
not calibrated on a corpus; scores are heuristics, not probabilities.

### The owner's rules, in plain words

1. Every song gets an 8-bar intro that leads straight into its first verse (the engine's cue).
2. If the song's own opening already has a clean rhythmic passage right before that verse, play it as the
   intro instead of generating one. "Clean" is strict: backing vocals, humming, ad-libs, spoken voice-overs
   and faint voice all count as vocals. A false clean intro is worse than a generated one.
3. A passage shorter than 8 bars (at least 4) is not refused and not padded with silence: the missing bars
   are filled by looping the song's own passage in the right loop phase, with a short smooth join.
4. A small word or the first syllable the singer says in the last half bar before the verse is a pickup: it
   does not make that bar a vocal bar, and it is kept exactly (never cut or faded).
5. Kicks are a must. If the passage has bars without a kick, they get the song's own kick, copied from its
   own kick loop; never random, never an imposed four-on-the-floor.
6. A riser in the last half bar is wanted by the owner but is **off by default** (`--riser`,
   `build_deck(intro_riser=True)`) until there is a library of varied risers to choose from.
7. When nothing qualifies the generated intro runs exactly as before, and the reason is recorded.

### Method and limits

- **Cue.** `native_intro.effective_cue`: the analysis cue, except when it lies before the groove starts (no bar
  with >= 2 kick hits yet, e.g. a spoken opening over a drumless pad). Then it is the first bar after the first
  kick bar that starts a sustained worded vocal (3 of 4 bars vocal-active, at least one ASR word). A bar whose
  only vocal is a pickup never becomes the cue. Used for the native path only; analysis records are never
  changed. Limit: a sung drumless opening followed by a clean break would also be skipped (`dropped_s` says
  how much).
- **Window.** `find_native_intro(..., required_end_bar=cue)`: the longest run of k bars (4 <= k <= 8) ending
  exactly on the cue where each bar is clean (vocal stem <= singing p90 - 30 dB, no ASR word, mix not
  near-silent) and drums are present. `required_end_bar=None` keeps the older "earliest 8-bar window" mode for
  tests. Demucs stems leak, so these tests are conservative: on the real songs, true instrumental bars sat 45-65
  dB under the singing level, while ghost voices, reverb tails and ad-libs sat at -27..-14 dB; the -30 dB line
  was not loosened to pass a song. A decaying reverb-tail bar ends the run.
- **Fill.** g = 8 - k bars are copies of passage bars, in loop phase: with loop length L (the passage's kick
  loop of 1, 2 or 4 bars, else 4) the bar i before the passage start is passage bar (-i) mod L. Example, k = 6,
  L = 4: intro = P2 P3 | P0 P1 P2 P3 P4 P5. Join: the engine's own loop restart (`intro.smooth_loop_seam`,
  1/16-bar equal-power crossfade into the audio before the passage when that is vocal-free, else a 3 ms ease).
  The join is measured with the rules of `ears.introcheck` (jump excess > 6 dB, 4 kHz click > 10 dB, loop-copy
  similarity < 0.85) and an audible join refuses the native intro.
- **Pickup.** `bar_pickups`: vocal stem or an ASR word starting in the last half bar of the final bar and
  running on into the entry bar, with a clean first half. Anything that stops before the entry is a stray tag
  and refuses. `pickup_frames` is set as for a generated intro. A riser over a pickup is lowered to -5 dB re
  song peak if it would exceed the pickup by more than 6 dB, and flagged if it still masks.
- **Kicks.** Kick hits are read from the drum stem's 30-120 Hz onsets on 16th-note slots of the regular grid.
  Bars that already have a kick are never touched. For bars without one, the song's own kick loop (1, 2 or 4
  bars, minimum Jaccard similarity 0.8) is found after the cue, and the same loop position of that bar's drum
  stem, low-passed at 150 Hz, is laid at gain 1. A 2- or 4-bar loop is only phase-extrapolated over a short
  gap. No reliable loop: generated intro.
- **Riser.** `uplifter` family of the synthesized FX bank, alone at song sample peak - 4 dB (band -3..-5),
  ending on the cue frame; the sum with the existing audio is reported, not capped.
- **Not verified:** no listening; `ears.introcheck` was not run on native decks (its loop-seam test is fixed at
  bar 4); on four real songs only one passed the strict test.

### The `intros` command

```sh
python -m djai.lean.cli intros SONGS... --work WORK/tracks --out OUT [--mvsep-root DIR] [--no-native] [--riser] [--keep-wav]
```

Per song: 8-bar intro + the whole original song, one uniform gain to -3 dBTP (no compression), a 320 kbps MP3
`<stem>_with_intro.mp3` (two inputs with the same file stem: the later one is refused, not overwritten), and
`intros_report.json` / `intros_report.md` (kind, window, fill, loop, kicks, seam,
pickup, skipped reason, quality numbers, gain). A song that fails is reported as refused; the others go on.
The report is engineering checks, not a listening test.

## Tests

`tests/test_lean.py` — synthetic checks of grid maths, crossover reconstruction,
plan timing/meet tempo/refusal, vocal-overlap measure, token handling, chorus
search on a synthetic verse/chorus song, and exact copying/lengths in `warp`.

## Self-review loop (`mix --revise N`, 4 Nov 2026)

`python -m djai.lean.cli mix SONGS... --revise 3` renders into `OUT/round_0`,
runs the ears (`djai.lean.ears.critique`), maps `ears.revise.plan` actions onto
per-deck overrides (`revise_loop.apply_actions`: `trim_db`, `nudge_ms`,
`ride_db`, `bass_min_db`, `riser_db`, `fill_db`, `donor_exclude`,
`intro_other_db`, `intro_gain_db`, `loop_xfade_beats`, `carry_db/bars`,
`key_rule`, `clash_other_db/mid_db`, `_mix.overlap`) and re-renders; a round
is kept only if the score rises, changes of a worse round are not retried
(except one that fixed its own finding, retried once alone). Decks whose build
parameters did not change are reused. The best round becomes `OUT/`;
`OUT/revise_log.json` lists every round (score, overrides, actions, findings).

Engine rules added with it: clean intro donors first (vocal stem <= -30 dB re
the song's loud singing, steady drums, no dead air), else a drums + bass bed
(`bed_policy`); loop restart crossfaded 1/16 bar into the song's own lead-in;
fills/risers/outro sweep levelled on what they add over the same span 1-2 bars
earlier (`fills.novelty_audibility`); incoming deck nudged by the measured
2-9 kHz onset lag (<= 30 ms); chorus copy -> verse drum carry (chorus groove bar,
150 Hz HP, -4 dB, beat-aligned, fades over the verse's first bar); key rule
(Camelot distance >= 2: incoming intro drums + bass only during the overlap,
outgoing mids -4 dB in the last 2 overlap bars). Scores are the ears'
heuristics, not listening acceptance.

### Long sets and re-barred songs (4 Nov 2026)

`mix.render` streams: the render buffer *is* `mix.wav` (float32 WAV, RF64 above
4 GB) memory-mapped, with mapped pages released after every deck and every
chunked pass (`WavBuffer`, `stream_master_limit`), and each deck mixed in
~24 s chunks (`_deck_mix`). Per-deck diagnostics are span files
`deck_signals/NN_<name>_{track,vocal}.npy` (mono, output-aligned from
`offset_frames` in `deck_spans.json`; float16 above 15 min); the old
`deck_tracks.npy`/`vocal_tracks.npy` matrices are still written below 15 min.
Sets over 60 min keep `mix.mp3` only (`master.wav_kept: false`). Measured on
synthetic sets (one paged deck repeated): peak RSS 1.38 GB at 22 min, 1.62 GB at
2 h (3.38 GB before the page release in the loudness pass).
Bars of 3/5/6 beats (re-barred phase shifts, `Grid.downbeat_index`) are warped as
that many beats (`mix.bar_beats`, report `beats_per_global_bar`), never used in
an intro loop, and the drum carry uses `Grid.bar_beats`.

## Bulk runs and rules

**Standing rule (owner, 2 Dec 2026).** Every adjustment, fix or comment is a GENERAL rule in the code, never a one-off
for one song: the owner will run 20-30 songs in bulk and later about 250 to find and tune scenarios. Facts about one song
live only as DATA files (`WORK/<song>/confirmed.json`), never as song names or constants in `src/`. Guards:
`src/djai/lean/intro_rules.py` registers each decided rule (ledger id, the code that implements it, its tests) and
`tests/test_lean_intro_rules.py` resolves them and scans `src/djai/lean/` for song names of the test sets (evidence about
a song may be written in `docs/` and `tests/` only). Thresholds are engineering policy, not calibrated.

**Workflow, in order.**

1. Length gate: a file under `MIN_SONG_SECONDS` is refused before separation (DJAI-321).
2. `analyze` per song (cached in `WORK/<stem>/analysis.json`).
3. Flags: `intro_flags.scenario_flags` names what happened to each song (see the table below).
4. `python -m djai.lean.cli confirm-requests SONGS... --work WORK --out requests.json`: one entry per song with an
   analysis and no `confirmed.json` yet (the songs flagged `possible_missed_opening_vocal` are among them and carry the
   proposed time); `--all` also lists the confirmed ones. Each entry has stem, tags (ffprobe, no network), the engine's
   first-vocal time and bar, the first 12 transcribed words with times, the flags and the proposed time.
5. The confirming agent (a Claude session reading Genius today, an Anthropic API agent later) or the owner answers with a
   JSON list `{stem, first_vocal_s, source, genius_url, genius_order, opens_with, note, checked_by}`.
6. `python -m djai.lean.cli confirm-apply answers.json --work WORK` validates (a number >= 0 inside the song; an unknown
   stem is an error row, not a crash) and writes `WORK/<stem>/confirmed.json`.
7. Rerun only the changed songs: `intros ... --resume` skips songs whose MP3 and an ok report row exist in `--out` and keeps
   their rows. `--resume` trusts the old row: it does not re-check the audio and does not notice a changed
   `confirmed.json`; delete the song's MP3 to force a rebuild.
8. Read `intros_report.md`.

**Reading "Scenarios in this batch".** One row per flag: how many songs, which ones, what it means, and the ledger rule it
belongs to. `ok_native` / `ok_generated` say which intro was used; `native_refused` carries the engine's reason kind
(`vocal_in_window`, `kick_pattern_unreliable`, `irregular_grid`, `too_few_clean_bars`, `drums_missing`, `error`, ...), so a
count of one kind across 250 songs shows which rule to tune. `pickup_loud`, `spoken_or_wordless_opening`, `irregular_grid`
and `possible_missed_opening_vocal` have severity "check" and are listed under "Needs a person or the confirming agent".
`intros_report.json` holds the same per row (`flags`, `flag_details`, `proposed_first_vocal_s`) and ends with
`{"summary": {songs, ok, refused, by_flag}}`.

**Flags are proposals and evidence, not verdicts.** `possible_missed_opening_vocal` = an unbroken run of >= 8 vocal-active
bars with no transcribed word that ends before the engine's cue and starts at least 4 bars before it. It never changes the
cue; it proposes the run's start (`proposed_first_vocal_s`) for a person or the agent to confirm, and it is not raised for a
song that already has a `confirmed.json`. Every number comes from the engine's own measurements; nothing is listening-tested.

**Cost.** About 4-6 minutes of CPU per NEW song on 4 cores (measured on one container, Demucs on CPU): 30 songs take
about 2-3 hours and 250 songs about a day. Cached songs and `--resume` reruns are cheap. Options for the owner's own test
songs: a GPU, or MVSEP stems (`--mvsep-root`, see `docs/SETUP.md`).

**Listening acceptance stays with the owner.** The reports say "implemented" and "measured on these songs", never
"accepted".
