# Lean mixing pipeline (`djai.lean`)

Started 3 November 2026 under DJAI-049/050/051: one direct path from ordinary
recordings to a beat-aligned DJ mix, replacing the receipt-heavy development
adapters for new work.

## Run

```sh
python -m venv .venv && . .venv/bin/activate      # Python 3.11–3.12
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
pip install einops rotary-embedding-torch pyyaml packaging beat-this faster-whisper librosa soundfile soxr \
            scipy numpy matplotlib
# FFmpeg with librubberband must be on PATH

# per-song DJ edits with an automatic QA table; default --style djedit:
# 8-bar intro -> verse 1 .. chorus 2 (the song's own order) -> 8-bar outro
# (--style chorus: 8-bar intro + song + outro after chorus 3; --sections auto|structure|analysis)
python -m djai.lean.cli prepare SONGS... --work WORK/tracks --out OUT

# fixed order mix
python -m djai.lean.cli mix SONG1.mp3 SONG2.mp3 SONG3.mp3 --work WORK/tracks --out OUT

# client flow: plan order by BPM/key/energy, optional request, render
python -m djai.lean.cli set SONGS... --work WORK/tracks --out OUT \
    [--shape build|descend|peak_middle|as_given] [--start ID] [--end ID] [--minutes 60]
```

Stems come from our own splitter and no other (`lean/splitter.py`: Mega53, `lean/splitter_service/`), written to
`<work>/<song>/stems/htdemucs/mega/` (the folder name is only a path: nothing of that name runs). Stems already in a
work folder, from whatever prepared them, are read and not made again. Without the weights the command fails and says so.

Modules: `grid`, `analyze`, `lyrics`, `sections`, `intro`, `stretch`, `mix`,
`fx` (40 synthesized transition effects, copyright-free), `setplan` (Camelot
key, heuristic energy, BPM-feasible ordering), `cli`.

Outputs: `mix.wav` (float), `mix.mp3` (320 kbps), `prepared_N_*.wav` (each
song with its generated intro), `mix_report.json`. Per-track analysis is cached
in `WORK_DIR/<song stem>/` (stems, beats, ASR, `analysis.json`).

## What each stage does

| Stage | Method | Requirement IDs |
| --- | --- | --- |
| Stems | Our splitter, Mega53 (`splitter.py`), command line and web app alike: drums, bass, vocals, and `other` as the song less the three | DJAI-027 |
| Grid | Beat This! `final0`; beats numbered against one fitted tempo (missed/extra detections can't shift the bar count); regular grid when drift < 25 ms with ≤ 10 % off-grid detections and no long off-grid run, else cleaned raw beats; bar phase = modal downbeat vote, half-bar ties resolved by kick strength; snapped to drum transients | DJAI-006/011 |
| Lyrics | faster-whisper `large-v3-turbo` on the vocal stem, no VAD (VAD drops sung passages); language voted over the five loudest 30 s windows | DJAI-018/043 |
| Choruses | 8-bar windows scored by beat-synchronous chroma similarity + repeated-word overlap + loudness + vocal activity; adjacent windows merged; boundaries refined to bars whose words repeat, snapped to the 4-bar phrase grid from the first vocal bar, rounded to 8/16 bars while still sung | DJAI-047 |
| Exit | End of chorus 2; moved one bar later when a held note crosses the bar line and dies inside the next bar | DJAI-003 |
| Groove files (`--style groove`, mix/set; one file alone: `intros build --engine groove`) | `groove_build.py` + `groove_deck.py`: the one-tempo file with its 8-bar intro, out at the end of the second chorus; the regular transition on every join, or the chooser's with `--varied-joins`, or `--dj` (`dj_mind.py`, DJAI-519/524: the model reads the whole pool's list per join, best versions compared by ear; `--allow roll,word_loop,scratch` for trials); the mix stays at -14 LUFS. Not in the app yet, not accepted by ear yet |
| DJ edit (`--style djedit`, default for prepare/mix/set) | `djedit.py`: 8-bar intro, then the song as recorded, in its own order (DJAI-482): verse 1, chorus 1, verse 2, and the next intro overlaps the last 8 bars of chorus 2. Nothing is moved, repeated or skipped. A song opening with its chorus starts there. Back-to-back chorus blocks count as one chorus. No second chorus: the order is kept, the mix goes out in the last chorus found and the report says why. Over the 120 s limit: kept whole and warned; the web mix leaves the song out. Intro join: cut on the one, pickup carried from the vocal stem (<= 1 bar, else cut a bar earlier), a previous line's word on the one muted, fill from `fills.py`. Sections from `structure.json`, else derived from `analysis.json` + ASR | DJAI-482 |
| Intro | Best 4-bar same-song donor (steady drums, bar-to-bar rhythmic repetition, low vocal bleed), repeated twice, drums + bass + restrained OTHER, final-bar roll/lift from the song's own drums (`intro_audio.make_intro`); joins the original at its first sustained vocal bar; vocal pickup carried from the vocal stem | DJAI-011..016 |
| Overlap | Incoming intro (at the song's groove level) covers the second half of the outgoing 16-bar chorus 2 with its fader fully up. Bars 1–4: outgoing bass untouched, incoming bass knob at −12 dB; bars 5–6: knobs cross; bar 7: incoming bass only; the outgoing song keeps singing its last line and fades inside bar 8; outgoing vocal faded before an incoming pickup if they would collide. `--style outro` instead puts the incoming intro under the outgoing song's 8-bar outro | DJAI-002/003/004/052 |
| Tempo | Midpoint BPM, pairs at most 10 BPM apart. Outgoing ramps slowly (16 bars) and is exactly at the midpoint when its chorus 2 starts, holding through the overlap; incoming plays the overlap at the midpoint and returns slowly (16 bars) afterwards. Changes ≤ 2 % use libsoxr resampling (pitch follows, ≤ 35 cents); larger ones use Rubber Band (pitch kept) | DJAI-005/053 |
| Ending | Last song: after chorus 3 (when detected) an 8-bar outro from its intro bed; otherwise plays to its end | DJAI-022/023 |
| Effects | Outgoing last bar: 1/8-note echo-out (decays inside the bar) + a riser from the FX bank, both ending exactly on the handover downbeat; outro: half-bar sweep ending at the cut; intro: same-song drum roll/lift in its last bar | DJAI-057/058 |
| Level | Per-song channel trim to the median loudness of the part actually played (±6 dB), checked per song in the finished mix; then the mix is built under a −3 dBTP working ceiling (gain ride) and mastered (`lean/mastering.py`, `docs/MASTERING.md`): −6 dBTP hard ceiling, PLR 6–8 dB EDM family / 8–12 dB live-organic, one look-ahead limiter plus gain; re-checked on the MP3. Intro edits are not remastered (INTROS-V2) | DJAI-026/057, 3 Dec 2026 owner decision (replaces DJAI-068's −3 dBTP ceiling) |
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
2-9 kHz onset lag (<= 30 ms); key rule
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
that many beats (`mix.bar_beats`, report `beats_per_global_bar`) and never used in
an intro loop.

## Timbre, window voting and genre strings (3 Dec 2026, from `docs/research/deep/tagging-similarity.md`)

Status: **implemented and unit-tested; not measured on real songs.** No listening result and no real-song number exists for any of this.

* **Timbre "sounds like" term** (`lean/timbre.py`). The Cnn14 2048-d fc1 embedding (`tagger.Cnn14Inference.embed`) is averaged over the six windows `genre.tag_windows` spreads across the song, L2-normalised and cached as `tracks/NN/timbre.json` (keyed by source hash); `setplan.song_profile` attaches it as `profile["timbre"]` when the tagger is installed. `setplan.transition_score` adds `TIMBRE_WEIGHT` x similarity, and `reason/setlogic.pair_cost` takes `TIMBRE_BONUS` x similarity off a pair's cost. Similarity is the cosine rescaled from `TIMBRE_FLOOR` (0.5) to 1. Weights and floor are judgement, not fitted. A song with no embedding adds nothing, so ordering without embeddings is unchanged. It is a soft preference, never a feasibility test.
* **Window voting** (`lean/vote.py`, `genre.classify_windows`). The family is voted over per-window classifications; `agreement` is the share of windows that agree, mapped to `clear` (>= 0.75), `likely` (>= 0.5) or `unclear`, which also needs a margin and at least two windows. When unclear the label is None: it abstains. Agreement is a heuristic share of windows, not a probability; cut points are not fitted.
* **Genre strings** (`lean/genre_match.py`). Exact whole-genre matching (`Punk Rock` does not match `rock`, `Warehouse` does not match `house`), an author-written alias table and family table (coverage on real tag spellings not measured). `lean/textkey.py` makes Unicode-safe keys (NFKC + casefold, all scripts kept, Latin accents folded); `energy._words` uses it, so Arabic, Cyrillic and CJK titles no longer vanish.
* **Measurement helper** (`tools/qa/similarity_eval.py`): same-artist / same-album precision@k and artist-disjoint tag-Jaccard@k over a list of embeddings, with chance baselines and an artist-disjoint split. Waiting for a real-song run.

## Published loudness of the intro edits (DJAI-496)

Status: **implemented, tested on synthetic audio; not measured on real songs, not listened to.**

`groove_finish.finish` ends with `standard_level.to_standard`: every finished intro edit is meant to leave at **-14.0
LUFS** integrated (ITU-R BS.1770-5, `loudness._lufs`) with a true peak of at most **-1 dBTP** (aimed 0.3 dB under for
the MP3 encode).

* One static gain on the whole file (pre-roll, intro, song), so the balance between intro and song stays.
* Peaks that would pass the ceiling meet `limiter.smooth_gain`: stereo-linked, 5 ms look-ahead, attack rounded over
  2 ms, 80 ms release. It takes at most 3 dB (on top of what the intro's own limiter took); a file that needs more
  stays quieter.
* Report block `finish.loudness`: `before_lufs`, `after_lufs`, `gain_db`, `max_limiter_reduction_db`,
  `fraction_limited`, `true_peak_dbtp`, `shortfall_lu`, `capped`, `reason`. `finish.level.file_gain_db` is the file's
  whole static gain. Silent or shorter than 0.4 s: passed through, with the reason.
* `file_check` measures `loudness` on the decoded MP3: within 0.5 LU, or quieter when `capped`. It is advisory
  (DJAI-435): a note in the report, never a failed file and never a rebuild.
* Not covered: DJ mixes. `mix.render` keeps its -3 dBTP working ceiling (`levels`, `gainride`) and `mastering.py`
  (-6 dBTP, PLR band by genre).

## The deciding step (`decide.py`, DJAI-512)

`build_song(..., decide=True)`, on the command line `--decide` (`intros build --engine groove`, `mix`/`set --style groove`), off by default. The knowledge is read first, for every song (DJAI-526): the model gets the measured facts and the whole intro pool, one line an entry, names what matters, gets the full text and writes a short plan; the first listen (intro and four bars of the song) carries the plan's points as questions. Where a made kick under a song without drums is measured as too weak in attack (1.5 to 5 kHz) or low end (40 to 110 Hz), intro and verse apart, the version with `clear_kick` is compared next, whatever the verdict. A refused intro is then ranked from the opened entries and `look_up` (unknown actions and ids are dropped; no usable answer leaves the fixed table). A new version must fail no more file checks and replaces the first only when preferred in both orders, both clips at one loudness. At most 7 requests, 9 for a refused intro. Other versions are sent only with `--hear-rebuilds`. A level step is never the ear's choice: a failed `intro_level` or `intro_bass` picks it before the first listen. The QA report holds the record (`decision`: `knowledge`, `plan`, `steps`, `ranking`) and `deliver`: `ok`, `ok_with_note`, or `hold`. Audio is sent only with `--owner-heard` (`owner_heard=True`, DJAI-476): without it the pool is read and planned from measured facts and the record says "not heard: waiting for the owner". `tools/qa/decide_exam.py` runs it for an exam. Implemented and unit tested; `clear_kick`'s limits are not calibrated by a listener; not accepted by ear.

## The per-bar grid check and repair (`bar_check.py`, `bar_mend.py`, DJAI-538)

After the one-tempo remake every bar is compared with what is played: the low hits and the high hits of the beat part
and the notes of the other parts, each against the same song's own pattern within the beat, and a beat tracker run on the
finished mix. A bar is off when two of these agree it sits more than 25 ms away, unless the tracker reads it in place and the others
put it over 100 ms away (a bar played off the beat on purpose): then it is disputed. The repair moves a bar by more
than 100 ms only when the tracker reads about the same.
The song is then remade from the source
with its time map moved by that much there, and the remake is kept only if fewer bars are off, by less in all, and no fewer are
confirmed (at most 3 rounds). `report["bar_check"]` gives the song's verdict (`steady, beat one not proven`: at least 95 % of its bars confirmed,
none off or disputed; `off`; else `not proven`. There is no `proven` until beat one has its own proof) and lists the bars still off, disputed and not judged; a bar off lowers
the grid confidence.

On in `booth/deck.py` and in every new groove intro build (`intros build --engine groove --no-mend` turns it off).
An approved intro's file is kept, not built again: a new build of the same song may differ.
Limits: 4/4; thresholds are choices, not fitted; a whole song shifted by one amount is seen by the tracker only; a part
in free time or without attacks is not judged. Not listening-accepted.
