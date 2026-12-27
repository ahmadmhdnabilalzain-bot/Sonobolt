# The booth against Mixxx (DJAI-560)

27 December 2026. What the open DJ program Mixxx can do, what our booth can do, and what we build ourselves next.

**Route (owner, relayed by the coordinator):** no fork. "we combine both then do a final upgrade then we have ours and you
delete mixxx". Mixxx is a reference to learn from and to measure against, and it is removed at the end. It is under
GPL-2.0-or-later: none of its code, skins, icons or fonts is copied or translated into ours. We write our own from the
behaviour; the Mixxx column below records where each behaviour was read.

**Versions read:** Mixxx `main` at `8ec883803f` (25 December 2026), paths under `src/` there. Ours at `2fc11793`, paths
under `src/djai/lean/`. "Measured" below was run on our code at `5f4b39b0`, before the upgrades.

**Limits:** the verdicts come from reading code. "Ours better" and "equal" say what the code can do, not how it sounds;
nothing was listened to. Only what stands under "Measured" was run. Sizes are estimates of agent work, not measurements:
S under a day, M one to three days, L more. "Ours" means what the agent can reach from a score unless the row says otherwise.

## Result

155 abilities: **ours better** 22, **equal** 54, **Mixxx better** 21, **we lack it** 20, **not needed** 38.

Done since the first list (`5f4b39b0`): MP3 and 24-bit WAV, one-step grid fix, effects and filter on one part, echo,
reverb and resonance settings, per-part stretch settings, key-move suggestion, reverse offset, brake and spinback, master
compressor and moves, equal-power cuts, roll and gate, colour effects, shots, trim, wider EQ. 

What is left is mostly narrower settings than Mixxx's, effects that cannot be moved or placed freely, and a few missing
pieces (own sample files, key lock on low notes). Ahead of Mixxx: one timeline with exact placement, downbeat and song
structure, stem separation, writing scratches, a true-peak limiter, and the check of the finished mix.

## Order of work (by use for a 10-minute competition mix)

| # | What is still missing or worse | Why | Size |
|---|---|---|---|
| 1 | Key lock holds no low notes (measured below): use `smooth` or the R3 engine, then judge by ear on real stems | every stretched bass goes through it, and low voice notes | S-M |
| 2 | Grid fix: no shift under a beat, no fine BPM change | a wrong grid spoils every bar made from that song | S |
| 3 | Echo, reverb or colour on a group or the whole mix, in a chosen order | build-ups | M |
| 4 | Colour effects: amount moved over time, sweeps locked to the beat, more settings, use on one part | build-ups | M |
| 5 | A sample from any file, if the competition allows it | drops, tags | S |
| 6 | Key changes inside a song carried into the song folder | harmonic choices | S |
| 7 | Spinback start speed as a setting | a fixed figure today | S |
| 8 | Compressor on one deck | only the whole mix has one | S |
| 9 | Low use: pitch sweep, tempo beyond ±16 %, stem files, other audio formats, tracklist, soft start | rarely needed | S each |

Not planned (low or no use for a mix made by an agent): library features (crates, playlists, search, history, importers,
tags, cover art), more EQ flavours, LV2 and AudioUnit plugins, controller and vinyl support, broadcast.
For 1-9, nothing from Mixxx is needed in our tree.

## Measured

The same synthetic audio went into both. Mixxx was built from the version above and driven by a small test program of ours
inside its test binary (not committed). Its own tests: 1339 of 1340 passed; the one that failed is
`TrackMetadataExportTest.keepWithespaceKey` (tag writing). Ours is the code on this branch (with the booth upgrades,
`d9008880`). The list's "Basis" column says `measured` where a row has a figure here, else `read in code`.

**Limits:** clean synthetic sound, one machine, default settings on both sides, nothing listened to. It shows how the code
behaves, not how real songs come out.

### Key lock: low notes are not held (ours and Mixxx's Rubber Band)

A steady 55 Hz tone played faster or slower with key lock, cents off its own pitch at speed 0.94 / 1.06 / 1.12:

| Setting | Cents off |
|---|---|
| Booth bass now (`transients=mixed:window=short`) | -108 / +101 / +195 |
| Booth voice and melody now (`transients=crisp`) | -108 / +101 / -197 |
| Mixxx, Rubber Band | -108 / +101 / -168 |
| Mixxx, SoundTouch | +2 / +2 / +2 |
| `transients=smooth`, `smooth:window=short` | 0 / 0 / 0 |
| Rubber Band R3 (`rubberband -3`) | 0 / 0 / 0 |

With the booth's settings the pitch follows the tempo for tones up to about 110 Hz (bass) and is unreliable up to about
150 Hz (voice setting); from 220 Hz it is right. `smooth` holds 41 to 330 Hz at +6 %.

### The same outside the booth (no change made)

Decided after the figures above: the booth plays bass through R3 and keeps `crisp` for voice and melody (the booth session
makes the change). The older path, `stretch.warp` and `stretch.rubberband` with their default `transients=mixed`, still has
the fault. Bass note with two harmonics, cents off with pitch held, at 41 to 110 Hz: +25 at 1.5 %, +51 at 3 %, +101 at 6 %,
about -107 at -6 %; at 220 Hz right. A pitch-only shift (`chooser.pitched`, +1, +2, -1 semitones) leaves notes up to about
100 Hz **unshifted** (at +2 up to 65 Hz), so a shifted bass stays in the old key.

| Where | What it stretches | How far |
|---|---|---|
| `mix/render.py:267` | whole song and its voice in a blend; pitch held beyond 2 %, or always with `keep_pitch` | joins up to 10 BPM apart (`mix/tempo.py:12`), about 10 % at 100 BPM |
| `mix/keyclash.py:157`, `daw/clips.py:285` | a re-rendered deck; timeline clips | as the mix; clips have no limit of their own |
| `intro_loop.py:415`, `:450` | intro loop windows | 0.92 to 1.08; `:450` holds pitch on every bar, however small the move |
| `generative/gridlock.py` | generated parts onto the grid | up to 1.15 |
| `chooser.py:349` | pitch-only key shift of exit and entry stems | semitones |
| `one_tempo.py:1006` | already uses `-3` (R3) | not affected |

### Hits under key lock

Each cell: share of a hit's first 100 ms of energy that is in its first 8 ms / level just before the hit (dB) / spread of
note starts (ms, 95th percentile), at 0.94 | 1.06 | 1.12. Source shares: bass .14, voice .12, melody .08, drum clicks .48.

| Part, setting | 0.94 | 1.06 | 1.12 |
|---|---|---|---|
| bass, booth now | .15 / -28 / 0.5 | .14 / -27 / 0.7 | .15 / -27 / 0.7 |
| bass, smooth:window=short | .16 / -35 / 0.0 | .16 / -34 / 0.1 | .16 / -28 / 0.1 |
| bass, crisp (wrong pitch) | .15 / -48 / 0.1 | .16 / -47 / 0.2 | .16 / -41 / 0.3 |
| bass, R3 | .13 / -48 / 0.2 | .13 / -48 / 0.2 | .13 / -41 / 0.3 |
| bass, Mixxx Rubber Band | .15 / -48 / 0.2 | .16 / -47 / 0.2 | .16 / -41 / 0.4 |
| voice, booth now (crisp) | .13 / -30 / 0.2 | .13 / -27 / 0.2 | .14 / -25 / 0.4 |
| voice, smooth | .12 / -29 / 0.2 | .13 / -25 / 0.2 | .13 / -23 / 2.2 |
| voice, R3 | .11 / -30 / 0.1 | .12 / -30 / 0.2 | .11 / -31 / 0.3 |
| melody, booth now (crisp) | .09 / -41 / 1.2 | .06 / -41 / 0.4 | .06 / -35 / 0.3 |
| melody, smooth | .09 / -33 / 1.1 | .05 / -31 / 0.4 | .06 / -25 / 0.4 |
| melody, R3 | .11 / -36 / 0.2 | .12 / -36 / 1.0 | .12 / -31 / 0.4 |
| drum clicks, booth voice setting | .36 / -21 / 5.1 | .42 / -23 / 6.2 | .45 / -23 / 5.2 |
| drum clicks, R3 | .46 / -38 / 0.3 | .48 / -39 / 0.4 | .50 / -37 / 0.5 |

R3 is the best overall on these signals. 60 s of stereo took 5.2 s with it and 2.2 s with the filter the booth uses.
`rubberband-cli` is already in `deploy/Dockerfile`; whether the image's version has `-3` was not checked. The bass setting
is the coordinator's and the booth session's choice. A new setting needs its lateness (`late_s`) fitted again. The first
measurement here (our old `transients=mixed` smearing hits) is out of date: the booth changed it before this branch had it.

### Other rows

| What | Mixxx | Ours | Reading |
|---|---|---|---|
| Key, 24 files (half detuned by +25 or -30 cents) | 24 right | 24 right | no difference on material this easy |
| Loudness, 30 files | BS.1770 integrated | BS.1770 integrated | within 0.05 LU |
| Beat grid, five steady tempos: mean offset of a beat | 3.3 to 6.9 ms early | tracker 4.5 to 10.2 ms late | Mixxx slightly closer |
| Same after `one_tempo` (what the booth plays): hit against grid | - | 0.9 to 1.1 ms mean, 2.0 ms at most | ours better, and it is what counts |
| 127.97 BPM / 174 BPM | keeps 127.973 / reports 87 | remakes to 128 / booth path 174 | as designed / ours better |
| Bar 1 | no detector | right in 4 of 5 steady files, two beats off in the 121.5 one | the grid fix is for this |
| 120-to-124 ramp, beats within 35 ms | 38 % (its fixed-tempo default) | 100 %; after `one_tempo` hits within 5.5 ms | ours better |
| A second deck "on beat N" | written between audio buffers: 2.8 to 7.1 ms early at 512 frames; with sync and quantize within 0.1 ms | within 0.1 ms | equal with Mixxx's sync on |
| 24 dB low and high pass at 1 kHz, level one octave past the cutoff | -12 dB (12 dB per octave as measured) | -24 dB | ours steeper |
| Same, resonance 4 | +12.0 dB at 1 kHz | +12.0 dB | same peak |
| Loop seam on a sine, largest sample step against the sine's own: 1 beat / 1/8 beat | 1.02 / 2.23 | 1.00 / 1.00 | ours has no click on the short loop |
| Two decks of a 0.8 sine at full level | main peak 1.60 (the device clips at 1.0) | 0.88 (limiter) | ours better |
| EQ, low band killed, at 60 / 200 Hz | -49.5 / -21.7 dB (crossover 250 Hz, gentle) | -86 / 0 dB (150 Hz, steep) | different designs; ours cuts cleaner |
| EQ, low at full boost, at 60 Hz | +11.9 dB | +12.0 dB | equal |
| EQ delay and ringing | about 1.3 ms, none before the sound | 23 ms, compensated; -35 to -45 dB before the sound when a band moves | ours has a cost: listen |
| Crossfader, middle | both full (default) or 0.707 each | no crossfader; level points | - |
| A reversed passage (ours) | - | on the bar line, 0 frames (it was 3.99 ms early before the fix) | fixed |

## Our own screen

`src/djai/lean/booth_screen/` draws a rendered mix in a browser, plainly (customers never see it, DJAI-568). Per deck: the
scrolling waveform in the four parts' colours with the section borders and a strip of the whole song; a platter, part
levels, tempo against the song's own, beat offset against the mix, what the score does next and in how many beats; the
mixer with the finished mix's level. During a scratch: the sound under the needle with the hand's place, the record's path
and the fader's cuts, from the turntable's own curves, named patterns too. Below: every song folder with BPM, key, length,
level, drum share, grid confidence and deck, sortable, with those that go with the playing one marked; the open song's
sections and words, the current line lit, Arabic right to left, "not known" where it is not. It only plays and seeks.

    python -m djai.lean.cli booth SCORE --songs DIR --out RUN    # writes RUN/mix.wav and receipt.json
    python -m djai.lean.booth_screen SCORE.json --songs DIR --run RUN
    python -m http.server -d RUN/screen

![The screen during a scratch, two synthetic songs](booth-screen.png)

The written screen holds the words and titles of the song folders: it stays in private folders, never in Git.

Verified: `tests/test_lean_booth_screen.py` holds positions against the engine (tempo map; roll, loop, reverse, brake and
spinback against the rendered audio within 20 ms), the song list's rules and the deck facts; in Chromium at 1920x1080 a
synthetic mix showed two songs with made-up words with no page error. **Limits:** tried here on a synthetic mix only (the
coordinator ran the first version on a real one); the crossfader and channel meters are drawn from the written levels, not
measured; the whole `mix.wav` is loaded into memory; phone widths were not tried.

## The list

### Decks, loops, tempo, key, scratch, samplers

| Ability | Verdict | Mixxx (file:line) | Ours (file:line) | Why | Basis | Size | Use |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Play, stop, pause, seek, fast forward/rewind, jump to start/end | not needed | engine/enginebuffer.cpp:127, :146, :152; engine/controls/ratecontrol.cpp:82, :84; engine/controls/cuecontrol.cpp:1736 | booth/score.py:9 (`from`, `at`, `bars`) | The score states what sounds when. | read in code | - | none |
| Main cue, five cue-button behaviours, preview-while-held, stutter play | not needed | engine/controls/cuecontrol.h:22; cuecontrol.cpp:1452, :1565, :1632, :1744 | booth/score.py:9 (`from`) | These serve a hand on a button. | read in code | - | none |
| Hotcues (up to 36, set/go/clear/swap/colour) | not needed | util/defs.h:25; engine/controls/cuecontrol.cpp:950, :1226, :1355 | booth/score.py:9; booth/sheet.py:85 | Any bar, including fractions, can be named as `from`. | read in code | - | none |
| Saved loops, hotcue go-and-loop | not needed | engine/controls/cuecontrol.cpp:1142, :1178 | booth/engine.py:94 | A loop is written in the play itself. | read in code | - | none |
| Beat loop, loop in/out, halve/double, move, reloop, anchor | equal | engine/controls/loopingcontrol.cpp:64, :129, :1864 | booth/engine.py:94; booth/score.py:10, 183 | Ours repeats any stretch from the play's start with faded joins; moving or resizing means another play. | measured | - | medium |
| Very short loops (down to 1/32 beat) | equal | engine/controls/loopingcontrol.cpp:26 | booth/score.py:89, 183 | A loop goes down to a 32nd of a beat, the same as Mixxx. How so short a loop comes out with our 4 ms edges is not checked. | measured | - | low |
| Loop roll (returns to where the song would be) | equal | engine/controls/loopingcontrol.cpp:1331, :1766 | booth/engine.py:105; booth/score.py:25, 314 | One `roll` field: a slice of 1/8 to 2 beats for up to 16 beats, then the song is where it would have been. Shorter or longer slices than that need loop plays; no roll on a reversed play. | read in code | - | medium |
| Slip mode | not needed | engine/enginebuffer.cpp:164, :1287 | booth/score.py:9 | The writer can compute the return position. | read in code | - | none |
| Beatjump, loop-jump | not needed | engine/controls/loopingcontrol.cpp:193, :1804 | booth/score.py:9 | A jump is a new play with another `from`. | read in code | - | none |
| Reverse | equal | engine/controls/ratecontrol.cpp:78 | booth/engine.py:148-155, 167 | Ours reverses a chosen play; it reverses after tempo warping (bar lengths mirror on a tempo ramp). The 4 ms offset is taken out in the code. | measured | - | low |
| Censor / reverse roll | equal | engine/controls/ratecontrol.cpp:80, :308 | booth/engine.py:167 plus two ordinary plays | Composable as play, reversed play, play. | read in code | - | low |
| Brake (vinyl stop) of a whole deck | equal | controllers/scripting/legacy/controllerscriptinterfacelegacy.cpp:911 | booth/engine.py:178-199; booth/score.py:28, 336 | `brake` slows the whole deck to a stop in a straight line over 0.5 to 8 beats. One per play; the song stays silent in that play afterwards (Mixxx can release the brake). | read in code | - | medium |
| Spinback | Mixxx better | controllers/scripting/legacy/controllerscriptinterfacelegacy.cpp:904 | booth/engine.py:178-199; booth/score.py:94, 348 | Whole deck, 0.5 to 8 beats, but the start speed is fixed at 4 times backwards (Mixxx takes it as a setting), and it cannot come sooner than twice its length after the play starts. | read in code | S | low |
| Soft start (spin-up) | we lack it | controllers/scripting/legacy/controllerscriptinterfacelegacy.cpp:997 | none (a `motor`/`release` move ramps at most 51 ms, scratch.py:168-199) | No long spin-up in a play. | read in code | S | low |
| Repeat whole track; clone deck; load/eject | not needed | engine/enginebuffer.cpp:176, :605 | booth/score.py:9 | Two plays of one song are a clone. | read in code | - | none |
| Rate slider and range (up to 400 %) vs tempo line | Mixxx better | engine/controls/ratecontrol.cpp:47, :53, :68 | booth/score.py:91, 211; booth/score.py:6 (`tempo`) | Ours refuses beyond ±16 % (apart from half/double time); its drawn tempo ramp is otherwise more exact than a slider. | read in code | S (raise a chosen limit) | low |
| Pitch bend / nudge / jog wheel | not needed | engine/controls/ratecontrol.cpp:59, :100, :518 | booth/engine.py:141-146 | One timeline, nothing drifts; an offset is a fraction in `from`. | read in code | - | none |
| Beat sync (tempo and phase) | ours better | engine/sync/synccontrol.cpp:62, :68 | booth/engine.py:141-146 | Every mix beat is mapped to a song beat offline, so there is no catch-up or phase error beyond the grid's. | measured | - | high |
| Sync leader/follower, internal clock | not needed | engine/sync/enginesync.cpp:33, :147; synccontrol.cpp:55 | booth/score.py:6 | The score's tempo line is the leader. | read in code | - | none |
| Automatic half/double tempo matching | equal | engine/sync/synccontrol.cpp:290 | booth/score.py:180 (`time`) | Ours is set by the writer and an out-of-range choice is refused. | read in code | - | medium |
| Quantize | not needed | engine/controls/quantizecontrol.cpp:13 | booth/score.py:9 | No press timing to correct; a wrong fraction is not snapped. | read in code | - | none |
| Beat grid that holds on a drifting song | ours better | engine/controls/bpmcontrol.cpp:80 | one_tempo.py:1401; booth/deck.py:48 | Ours re-times the audio itself to one whole-number BPM (alters the audio; no side-by-side done). | measured | - | high |
| Manual grid correction: shift, faster/slower, halve/double, tap, lock, undo | Mixxx better | engine/controls/bpmcontrol.cpp:82, :98, :128, :228, :270, :278 | booth/deck.py:77-113 (`fix`), 124-134 (command); booth/deck.py:35 (`beats=`) | One command moves bar 1 by whole beats or halves or doubles the tempo, and the opposite fix undoes it. Less than Mixxx: no shift under a beat, no fine BPM change, no tap, no lock. | read in code | S | medium |
| Keylock on/off per deck | equal | engine/enginebuffer.cpp:184, :961 | booth/engine.py:223-228, 165-166; stretch.py:83 | Ours is automatic: drums always move like vinyl; the other parts hold pitch once a key move, a part move or more than 2 % makes the parts load. The writer cannot override. Design difference, unheard. | measured | S for an override | medium |
| Keylock engine and settings (SoundTouch, Rubber Band faster/finer/R3 short window) | Mixxx better | engine/enginebuffer.h:86; enginebuffer.cpp:866 | booth/engine.py:40-41, 165; stretch.py:49-68 | Rubber Band settings are now fixed per part (voice and melody `transients=crisp`, bass `mixed` with a short window) with their offset taken out. No choice of engine: the `finer` switch (stretch.py:61) is not passed and needs Rubber Band 3. | measured | M | medium |
| Key shift by semitones, fine pitch | ours better | engine/controls/keycontrol.cpp:24, :29 | booth/engine.py:156, 165; booth/score.py:86 | Ours shifts the non-drum stems and leaves drums at pitch; range is ±3 (booth/score.py:33) against ±6. | read in code | - | high |
| Key sync / key match (one button to a compatible key) | equal | engine/controls/keycontrol.cpp:31, :460 | booth/sheet.py:65-82; booth/run.py:99-100; booth/score.py:11 (`key`) | The next question says which `key` move within 3 semitones makes each pair of songs go together, and the writer puts it in the score. It rests on estimated whole-song keys. | read in code | - | high |
| Live scratching by jog/controller with position smoothing | not needed | engine/controls/ratecontrol.cpp:92; controllers/scripting/legacy/controllerscriptinterfacelegacy.cpp:684 | none | No live hand. | read in code | - | none |
| Written scratches: record moves, fader, named patterns, measured receipt | ours better | engine/controls/ratecontrol.cpp:92 (live input only; no pattern player found) | booth/turntable.py:296; scratch.py:114-160; booth/engine.py:284 | Ours makes repeatable figures and checks timing; whether it sounds like a hand is unjudged. | read in code | - | medium |
| Scratch over the whole song (not one stem) | equal | engine/controls/ratecontrol.cpp:92 | booth/engine.py:37, 292; booth/score.py:103 | A scratch takes one part or `mix`, the whole song. | read in code | - | low |
| Vinyl control (timecode records/CDs: absolute, relative, constant) | not needed | vinylcontrol/defs_vinylcontrol.h:68; engine/controls/vinylcontrolcontrol.cpp:61 | none | No turntables. | read in code | - | none |
| Samplers: any audio file as a one-shot (air horn, tag, drop) | Mixxx better | mixer/sampler.cpp:5; engine/enginebuffer.cpp:134; mixer/playermanager.cpp:111 | booth/score.py:33, 68-71, 249; booth/engine.py:298-308, 273 | `shots` hit a piece of 1/8 to 16 beats cut from a prepared song, at its own speed and past every channel control; effects are synthesised. An arbitrary sample file still cannot be loaded. | read in code | S | medium (check competition rules) |
| Sampler banks save/load | not needed | mixer/samplerbank.cpp:36, :42 | none | The score is the saved state. | read in code | - | none |
| Preview deck (audition before playing) | not needed | mixer/previewdeck.cpp:5 | booth/engine.py:324-325 (render any bar range, `only` ids) | Partial render serves as audition. | read in code | - | low |
| 2 vs 4 decks | ours better | util/defs.h:24 | booth/engine.py:241, 343-345 | Every play gets its own channel; no four-deck limit in the code. | read in code | - | low |

### Mixer, effects, stems, recording

| Ability | Verdict | Mixxx (file:line) | Ours (file:line) | Why | Basis | Size | Use |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Pregain / manual trim (±12 dB) | equal | engine/enginepregain.cpp:32, 118 | booth/score.py:20, 87; booth/engine.py:269 | `trim_db`, -12 to 12 dB per play, on top of the automatic level. | read in code | - | low |
| ReplayGain / auto level | equal | analyzer/analyzerebur128.cpp:12, 83 (-18 LUFS integrated); engine/enginepregain.cpp:68-119 | booth/song.py:43-49 (80th percentile of 3 s windows to -13 LUFS, ±12 dB) | Both set one static gain; ours reads loud passages rather than the whole track, unmeasured against Mixxx. | measured | - | high |
| Speed-dependent gain (vinyl emulation) | equal | engine/enginepregain.cpp:121-150 | booth/turntable.py:341 (scratch.render_curves); booth/engine.py:197 (brake, spinback); none for tempo changes | Matters only when the record is moved by hand or stopped, which we render with our own record model (its speed/gain law was not compared). | read in code | - | low |
| 3-band isolator EQ (default chain) | equal | effects/presets/effectchainpresetmanager.cpp:688-692; effects/backends/builtin/biquadfullkilleqeffect.cpp:29-46, 123-145; defaults 250 Hz / 2.5 kHz preferences/dialog/dlgprefmixer.cpp:494-503 | daw/devices.py:118-192; booth/engine.py:232-234 (150 Hz / 2.5 kHz unless the play says) | Mixxx: biquad bells/shelves (centres = geometric mean of band edges) plus Bessel isolator below a quarter knob; ours: linear-phase FIR split (2047 taps), flat at 0 dB and full kill, but possible pre-ringing. | measured | - | high |
| EQ boost range | equal | effects/backends/builtin/equalizer_util.h (max 4.0 = +12 dB); biquadfullkilleqeffect.cpp:29-39 | booth/score.py:87, 369 (+12 dB) | Low, mid and high boost as far as Mixxx's. | measured | - | low |
| EQ kills | equal | effects/backends/builtin/equalizer_util.h (killLow/Mid/High); biquadfullkilleqeffect.cpp:30-45 | booth/score.py:82; booth/engine.py:78-91; daw/devices.py:171 | A -60 value on low/mid/high is exact zero for that band. | measured | - | high |
| Adjustable EQ crossovers | equal | preferences/dialog/dlgprefmixer.cpp:642-667; effects/defs.h:46 | booth/score.py:21, 88, 195; booth/engine.py:234 | `eq_hz` per play. The range is narrower than Mixxx's (low/mid 60-600 Hz, mid/high 800-8000 Hz). | read in code | - | low |
| EQ type: Bessel4 LV-mix isolator | we lack it | effects/backends/builtin/bessel4lvmixeqeffect.cpp:14-30 (24 dB/oct, delay-compensated, bit-perfect at unity; corners follow prefs, start 246/2484 in lvmixeqbase.h) | none | Our one isolator covers the job. | read in code | S | none |
| EQ type: Bessel8 LV-mix isolator | we lack it | effects/backends/builtin/bessel8lvmixeqeffect.cpp:14 | none | Steeper variant of the same idea. | read in code | S | none |
| EQ type: LR8 isolator | equal | effects/backends/builtin/linkwitzriley8eqeffect.cpp:11-12, 21 | daw/devices.py:179-183 (phase="minimum": LR8 at 150, LR4 at 2.5 k; not in score) | We have a near equivalent in code but the booth does not select it. | read in code | - | none |
| EQ type: Biquad 3-band | we lack it | effects/backends/builtin/threebandbiquadeqeffect.cpp:32-44, 100-118 (+12/-26 dB, bell Q 0.3 boost / 0.9 cut, high cut is a shelf) | none (RBJ bell/shelves at daw/devices.py:207-236, not in score) | A second mixing-EQ flavour adds little. | read in code | S | none |
| EQ type: Biquad full kill | equal | effects/backends/builtin/biquadfullkilleqeffect.cpp:56 | daw/devices.py:118 | This is Mixxx's default EQ, compared above. | read in code | - | high |
| Graphic EQ (8 band) | we lack it | effects/backends/builtin/graphiceqeffect.cpp:31-73 (labels 45 Hz-12 kHz, ±12 dB), 90-97 (real centres 81-9828 Hz), Q 1.22 line 9 | none | Corrective tool; the agent has no score control for it. | read in code | S | low |
| Parametric EQ (2 bands) | we lack it | effects/backends/builtin/parametriceqeffect.cpp:18-97 (±18 dB, Q 0.5-3, 100 Hz-14 kHz) | daw/devices.py:239 Filter("bell"), not in score | Useful to tame a resonance or make room for a voice. | read in code | S | medium |
| Loudness contour | we lack it | effects/backends/builtin/loudnesscontoureffect.cpp:11-16, 26 | none | Low-volume listening aid. | read in code | S | none |
| Quick-effect knob: HP/LP filter | equal | effects/backends/builtin/filtereffect.cpp:19-64 (biquad, 13 Hz-22 kHz, resonance 0.4-4); effects/presets/effectchainpresetmanager.cpp:695-703 (default) | booth/engine.py:235; booth/score.py:18, 84, 90; daw/devices.py:239-286 | Ours is 24 dB/oct with HP and LP independent, pitch-even sweeps and resonance 0.5 to 8. Less than Mixxx: resonance is one value per play, not moved, and the cutoff range is narrower. | measured | - | high |
| Quick-effect slot: any effect or chain on one knob | Mixxx better | effects/effectsmanager.cpp:193-200; effects/chains/quickeffectchain.cpp | none (booth/engine.py:236-240 colour items have a fixed `amount`) | The agent writes controls directly, but the amount of a colour effect cannot be moved over time. | read in code | M | low |
| Channel volume faders | equal | engine/enginemixer.cpp:869-872 (audio-taper, -20 dB range); control/controlaudiotaperpot.cpp:5-18 | booth/score.py:41, 83; booth/engine.py:78-91, 241 | Agent writes exact dB over time, with a shape for each move (score.py:38-40); -60 is now silence. | read in code | - | high |
| Channel mute | equal | engine/enginemixer.cpp:873-875 | booth/engine.py:226 (parts held off are not loaded) | A level jump does the same, with a 5 ms ramp (engine.py:30). | read in code | - | medium |
| Crossfader: additive curve with adjustable sharpness | equal | engine/enginexfader.cpp:16-50 (gain = 1 - x^t, t 0.6-1000, both full at centre; default t=1, additive: dlgprefmixer.cpp:513) | booth/score.py:38-41 (level moves and their shapes); booth/turntable.py:216 (scratch fader) | Any curve can be written as level points per play; there is no single crossfader control. | measured | - | medium |
| Crossfader: constant-power curve | equal | engine/enginexfader.cpp:31-36, 59-76 (gains normalised so squares sum to 1) | booth/score.py:23-24; booth/engine.py:244-245, 261-263 | `fade_shape: equal_power` on the cuts in and out of two plays, 1 ms to 30 s. It works at a play's start and end only, and in a looped play it is cut to the length of one pass. | measured | - | medium |
| Crossfader assignment (left/centre/right per channel) | not needed | engine/channels/enginechannel.cpp:28-38; engine/enginemixer.cpp:490-512 | none | No physical crossfader in a written score. | read in code | - | none |
| Crossfader reverse (hamster) | not needed | engine/enginexfader.cpp:79-83 | none | A hand-ergonomics option. | read in code | - | none |
| Crossfader-side / mic-bus effect sends | we lack it | engine/enginemixer.cpp:515-542, 461-470 | none | Per-play sends cover it. | read in code | S | none |
| Main gain (±14 dB) | not needed | engine/enginemixer.cpp:70-71, 599-602 | booth/score.py:58-59; booth/engine.py:320-321 (master `level` move) | A written move of the whole mix, ahead of the limiter. | read in code | - | low |
| Clipping / limiter on the master | ours better | engine/enginemixer.cpp:545-606 (no limiter in this path); soundio/sounddevice.cpp:102 (hard clamp at the device) | booth/engine.py:31, 339; levels.py:78-134 (true-peak look-ahead limiter, -1 dBTP) | Ours holds true peak; Mixxx clips unless the user adds a compressor. | measured | - | high |
| Balance (main L/R) | not needed | engine/enginemixer.cpp:754-773 | none (daw/devices.py:87-104 Pan, not in score) | A room-setup control. | read in code | - | none |
| Mono mixdown, output delay, booth output | not needed | engine/enginemixer.cpp:783-794, 581-592 | none | Venue monitoring features. | read in code | - | none |
| Headphone cue (PFL, cue/main mix, split) | not needed | engine/enginemixer.cpp:305, 394-405, 824-860 | booth/engine.py:324-325 (render chosen bars or plays only) | The agent previews by rendering, not by ear in headphones. | read in code | - | none |
| Microphone inputs | not needed | mixer/playermanager.cpp:478; engine/channels/enginemicrophone.cpp:69-86 | none | Offline render of prepared audio. | read in code | - | none |
| Aux inputs and deck passthrough | not needed | engine/channels/engineaux.cpp:13-16; engine/channels/enginedeck.cpp:255-263 | none | Same reason; a recorded drop would be a separate feature. | read in code | - | none |
| Talkover ducking (off/auto/manual) | not needed | engine/enginemixer.cpp:472-486, 573-575; engine/enginetalkoverducking.cpp:9, 23-37 (key threshold 0.1, down ~50 ms, up ~0.5 s) | booth: none (agent writes level moves) | No live mic; key-triggered ducking of one play under another is also absent from the score. | read in code | - (M if wanted as sidechain) | low |
| Level meters / clip indicator | equal | engine/enginemixer.cpp:777-779; engine/enginevumeter.cpp:90 | booth/check.py:323-398 (level jump, song level, hole, click, true peak) | Ours measures the finished file, which suits an agent better than a meter. | read in code | - | medium |
| Filter (LP+HP) | equal | effects/backends/builtin/filtereffect.cpp:19 | booth/engine.py:235; booth/score.py:18, 90 | Resonance is now set per play (compared above). | measured | - | high |
| Moog ladder filter | we lack it | effects/backends/builtin/moogladder4filtereffect.cpp:16-56 (resonance up to self-oscillation) | none | A colour variant of the filter. | read in code | M | low |
| Echo | equal | effects/backends/builtin/echoeffect.cpp:29-106 (beats 0-2, feedback, ping-pong, send, quantize, triplets) | booth/engine.py:202-211; daw/devices.py:322-391; booth/score.py:14-16 | Beat-synced with HP in the loop; spacing, feedback (to 0.9) and ping-pong are set per play, the send moves. Less than Mixxx: feedback and spacing do not move within a play; ping-pong is on or off. | read in code | - | high |
| Reverb | equal | effects/backends/builtin/reverbeffect.cpp:13-67; reverbeffect.h:25 (Dattorro-type plate: decay, bandwidth, damping, send) | booth/engine.py:212-218; booth/score.py:17, 19; daw/devices.py:397-483 (Freeverb) | Room size and damping are set per play, the send moves. Less than Mixxx: no bandwidth setting, and size and damping do not move within a play. | read in code | - | medium |
| Flanger | Mixxx better | effects/backends/builtin/flangereffect.cpp:24-96 (beat-synced LFO, triplets) | booth/colour.py:43-49; booth/score.py:27, 53-56 | `colour` flanger on a deck: amount and sweep length only, both fixed over its span; no regeneration, delay range or width setting. | read in code | S | low |
| Phaser | Mixxx better | effects/backends/builtin/phasereffect.cpp:18-66 (beat-synced period, stages) | booth/colour.py:50-60; booth/score.py:53-56 | Amount and sweep length only; six fixed stages, no feedback, range or stereo setting. | read in code | S | low |
| Tremolo / trans | equal | effects/backends/builtin/tremoloeffect.cpp:14-70 (beat rate, width, waveform) | booth/engine.py:124-133, 252-253; booth/score.py:26, 100-102 | `gate` chops the deck every 1/8 to 2 beats with a chosen open share; it shuts fully (no depth setting). Smooth shapes need level points. | read in code | - | low |
| Autopan | Mixxx better | effects/backends/builtin/autopaneffect.cpp:15-64, 91-94 | booth/colour.py:61-63; booth/score.py:53-56 | Sine only, amount and sweep length fixed over its span; no smoothing setting. | read in code | S | low |
| Glitch (beat repeat) | equal | effects/backends/builtin/glitcheffect.cpp:12-58 | booth/engine.py:105-121; booth/score.py:25, 89 | `roll` or a short loop gives the same stutter on the grid. | read in code | - | medium |
| Bitcrusher | Mixxx better | effects/backends/builtin/bitcrushereffect.cpp:13-50 | booth/colour.py:64-70 | One `amount` drives both bit depth and rate; Mixxx sets them apart. | read in code | S | low |
| Distortion (soft/hard clip) | Mixxx better | effects/backends/builtin/distortioneffect.cpp:18-78 | booth/colour.py:71-73 | Soft (tanh) clipping only; no hard-clip mode. | read in code | S | low |
| White noise | ours better | effects/backends/builtin/whitenoiseeffect.cpp:17-34 (noise crossfaded with input) | fx.py:388-450; booth/engine.py:273-281 | Ours has tempo-timed risers, sweeps, rolls and downlifters ending on the beat (design judgement, not listened). | read in code | - | medium |
| Pitch shift | Mixxx better | effects/backends/builtin/pitchshifteffect.cpp:61-115 (continuous, up to ±2 octaves, formant option) | booth/engine.py:156; booth/score.py:86 (fixed ±3 semitones per play) | Ours cannot sweep pitch or preserve formants. | read in code | S | low |
| Compressor | Mixxx better | effects/backends/builtin/compressoreffect.cpp:7-10, 30-90 | booth/score.py:59-61, 97; booth/engine.py:315-316; daw/devices.py:485 | Ours compresses the whole mix only, with threshold, ratio, attack, release and makeup; no compressor on one deck, no knee or auto makeup setting. | read in code | S | low |
| Auto gain control | not needed | effects/backends/builtin/autogaincontroleffect.cpp:25-65 | gainride.py:157 (automatic mix engine, not booth) | The agent levels songs explicitly. | read in code | - | none |
| Gain (±24 dB, optional clip) | equal | effects/backends/builtin/gaineffect.cpp:20-48 | booth/score.py:87, 369; booth/engine.py:241, 269 | `trim_db` to +12 and level to +6 dB. Less boost than Mixxx's one knob. | read in code | - | low |
| Balance (width, mid/side, bass bypass) | Mixxx better | effects/backends/builtin/balanceeffect.cpp:18-65 | booth/colour.py:74-75; booth/score.py:55 | Width from mono to double; no left/right balance and no bass bypass. | read in code | S | low |
| Metronome | not needed | effects/backends/builtin/metronomeeffect.cpp:85-123 | none | Practice aid. | read in code | - | none |
| Key comparison (reference chord) | not needed | effects/backends/builtin/keycomparisoneffect.cpp:154-200 | booth/check.py:299 (key clash check) | Aid for tuning by ear; we measure instead. | read in code | - | none |
| Effect chains (4 units x 4 slots, any order) | Mixxx better | effects/defs.h:39-40; effects/chains/standardeffectchain.cpp:14-15 | booth/engine.py:229-242, 315-320 | A deck has EQ, filters, up to 8 colour effects in the written order, fader and sends; EQ, filter and send places are fixed, and echo and reverb are one each. | read in code | M | low |
| Chain mix modes (dry/wet, dry+wet) and chain presets | Mixxx better | effects/effectchainmixmode.h:6-9; effects/presets/effectchainpresetmanager.cpp:110, 201 | booth/engine.py:202-218 (send only = dry+wet) | No insert-style dry/wet for echo or reverb. | read in code | S | low |
| Routing: assign units to decks, mics, main, headphones; master effect | Mixxx better | effects/effectchain.cpp:326; effects/effectsmanager.cpp:94-96; effects/chains/outputeffectchain.cpp:13 | booth/engine.py:311-321; booth/score.py:58-61; daw/mixer.py:160 | The whole mix now takes a compressor, EQ, filters and level. No echo, reverb or colour on the whole mix, and no groups. | read in code | M | medium |
| Post-fader tails when a fader closes | equal | engine/channelmixer.cpp:43-60 | daw/mixer.py:104-108; booth/engine.py:202-218 | Echo-out works in both. | read in code | - | high |
| Super knob / meta knob linking | not needed | effects/effectchain.cpp:72-81; effects/effectknobparameterslot.cpp:31-44 | booth/score.py:38-41 (each control has its own lane) | One-hand convenience. | read in code | - | none |
| Tempo-synced parameters | equal | echoeffect.cpp:52; phasereffect.cpp:39; tremoloeffect.cpp:46; autopaneffect.cpp:91-94 (all in effects/backends/builtin/) | booth/engine.py:205, 239; daw/devices.py:356-362; booth/score.py:38 | Moves, echo, roll and gate are written in bars or beats and follow tempo changes. A colour sweep takes its average length over its span, so it is not exactly on the beat in a tempo ramp. | read in code | - | high |
| LV2 plugins (stereo in/out only) | we lack it | effects/backends/lv2/lv2backend.cpp:23-33; lv2manifest.cpp:179-181 | none | Would open many effects, but each needs checking before an agent uses it. | read in code | M | low |
| AudioUnit plugins (macOS) | we lack it | effects/backends/audiounit/audiounitbackend.h:5 | none | Platform specific. | read in code | L | none |
| Separate a song into stems | ours better | none (no separation code found in src/) | stems_local.py:56-71, 343 | Mixxx only plays pre-made stem files. | read in code | - | high |
| Stem file format read | Mixxx better | sources/soundsourcestem.cpp:28-29, 49 (.stem.mp4/.stem.m4a, premix + 4) | booth/deck.py:41; groove_build.py:142-150 (loose files) | We cannot read a bought or third-party stem container. | read in code | S | low |
| Number of parts | equal | engine/engine.h:14 (4) | booth/song.py:13 (drums, bass, voice, melody) | Four each. | read in code | - | high |
| Per-stem volume and mute | ours better | engine/channels/enginedeck.cpp:73-84, 167-196 | booth/score.py:41; booth/engine.py:226-228, 249-250 | Ours is written over time, to +6 dB, and plays the original mix when parts are untouched (engine.py:228). | read in code | - | high |
| Per-stem effects and filter | Mixxx better | effects/effectsmanager.cpp:149-165; engine/channelmixer.cpp:43-60 | booth/score.py:44-46, 85; booth/engine.py:249-251 | One part takes HP, LP, echo and reverb (`voice.hp`, `drums.reverb`). Mixxx can put any of its effects on a stem; our colour effects, EQ and gate cannot go on one part. | read in code | S | low |
| Load only chosen stems to a deck | equal | sources/soundsourcestem.cpp:111, 178 | booth/engine.py:226 | Parts held off are not loaded into the play. | read in code | - | low |
| Record the mix | not needed | engine/enginemixer.cpp:604-606, 736-737; engine/sidechain/enginerecord.cpp:144-211 | booth/run.py:116-117 (offline render) | The render is the recording, and it is repeatable. | read in code | - | none |
| WAV output | equal | encoder/encoder.cpp:43; encoder/encoderwavesettings.cpp:17-19 (16/24/32f) | booth/run.py:36-38 (24-bit) | The booth writes 24-bit WAV; no choice of depth. | read in code | - | high |
| MP3 output | equal | encoder/encoder.cpp:46 | booth/run.py:36-53; audio_io.py:49 | The run writes a 320 kbit/s MP3 and turns it down until its decoded true peak is under the ceiling. One bit rate, no VBR. | read in code | - | high |
| AIFF, FLAC, Ogg, Opus, AAC, HE-AAC | we lack it | encoder/encoder.cpp:44-53; encoder/encoderflacsettings.cpp:13-14 | none | One FFmpeg call each. | read in code | S | low |
| Cue sheet / tracklist, file splitting, tags | we lack it | engine/sidechain/enginerecord.cpp:248-256, 280-310; recording/recordingmanager.cpp:239-269 | none (booth/run.py:123 receipt.json holds the score, not a CUE) | A tracklist may be asked for; splitting is not needed for 10 minutes. | read in code | S | low |
| Live broadcast (Icecast/Shoutcast, several profiles) | not needed | engine/sidechain/shoutconnection.cpp:376-451; broadcast/broadcastmanager.cpp:39 | none | Nothing is live. | read in code | - | none |

### Analysis, library, Auto DJ, control

| Ability | Verdict | Mixxx (file:line) | Ours (file:line) | Why | Basis | Size | Use |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Beat and BPM detection | equal | analyzer/plugins/analyzerqueenmarybeats.cpp:21,29 | grid.py:116 | Both estimate beats (QM detector vs Beat This); accuracy head-to-head unmeasured. | measured | - | high |
| Constant-tempo grid | equal | track/beatutils.cpp:51,140 | grid.py:148; analysis/beat_grid.py:189 | Both fit one tempo and phase over the track; which fits better is unmeasured. | measured | - | high |
| BPM rounding | ours better | track/beatutils.cpp:340 | one_tempo.py:1468 | Mixxx only snaps the number within tolerance; ours also retimes the audio to a whole BPM (at the cost of altering it). | measured | - | high |
| Grid phase fine adjust to transients | equal | track/beatutils.cpp:411 | one_tempo.py:899; analyze.py:380 | Both average small offsets onto the grid; ours uses the drum stem. | read in code | - | high |
| Variable-tempo beat grid | equal | track/beatfactory.cpp:51; track/beats.h:254 | grid.py:981; analysis/tempo_map.py:89 | Both keep a beat map or pieces when tempo is not constant. | measured | - | medium |
| Downbeat (beat 1) and bar lines | ours better | track/beats.h:63 (marker only; no analyzer) | grid.py:250; downbeat.py:453 | Mixxx's analysis has no downbeat detector. | measured | - | high |
| Key detection, whole track | ours better | analyzer/plugins/analyzerqueenmarykey.cpp:17,49; analyzer/analyzerkey.cpp:216 | setplan.py:149,198; analysis/key.py:323 | Ours corrects tuning, gives runner-up and margin, and has a second method (QM path fixes A=440); accuracy against QM unmeasured. | measured | - | high |
| Key changes over time | Mixxx better | analyzer/plugins/analyzerqueenmarykey.cpp:69-73; track/keyfactory.cpp:124 | analysis/key.py:160,200,353; booth/deck.py:64-67 (song.json holds one key) | Mixxx stores every detected change from its own analysis; our per-span keys are optional record fields that the booth song folder does not carry. | read in code | S | medium |
| Key notations and compatible keys | equal | track/keyutils.h:20-24,95 | analysis/key_notation.py:41-133; setplan.py:93-139 | Both convert Camelot/Open Key/traditional and judge relations. | read in code | - | high |
| Loudness for level matching (ReplayGain) | equal | analyzer/analyzerebur128.cpp:12,63; preferences/replaygainsettings.cpp:68 | analysis/autogain.py:42; booth/song.py:44 | Same BS.1770 basis (targets -18 vs -14/-13 LUFS); ours booth uses a loud-passage percentile, better for DJ levels but unheard. | measured | - | high |
| Legacy ReplayGain 1.0 | not needed | analyzer/analyzergain.cpp:83 | none | EBU R128 replaces it. | read in code | - | none |
| Peak / true peak | ours better | analyzer/analyzerebur128.cpp:43 (integrated only) | levels.py:48; levelreport.py:19; analysis/autogain.py:42 | Ours measures 4x true peak and caps gain by it. | read in code | - | high |
| First and last sound (silence) | equal | analyzer/analyzersilence.cpp:11,107 (-60 dB sample threshold) | analysis/sections.py:274 | Both find where the audio is audible; ours uses a level floor on the waveform record. | read in code | - | medium |
| Intro/outro markers | equal | analyzer/analyzersilence.cpp:139,171 | analysis/cues.py:256,322 | Mixxx sets only intro start and outro end automatically; ours adds fades and phrase-based mix points (ends are heuristic). | read in code | - | medium |
| Phrase/section labels and auto cues | ours better | none found in analyzer/ | phrases.py:879; analysis/cues.py:95,146 | Mixxx has no structure analysis. | read in code | - | high |
| Vocal activity and lyrics | ours better | none found in analyzer/ | analyze.py:296-311 | Mixxx has none. | read in code | - | high |
| Stems as analysis input | ours better | analyzer/analyzerbeats.cpp:208-230; analyzer/analyzerkey.cpp:175-200 | analyze.py:101,268; booth/deck.py:45-46 | Mixxx only uses stems already in the file; ours separates and checks them. | read in code | - | high |
| Waveform data | equal | analyzer/analyzerwaveform.cpp:18-20,62-64 | waveform.py:132; analysis/waveform_record.py:68 | Both store 3-band data (600/4000 Hz vs 150/2500 Hz). | read in code | - | none |
| Live scrolling/overview waveform display | not needed | waveform/ directory (renderers, not read line by line) | waveform.py:1-40 (PNG/JSON export) | An agent needs numbers, not a moving display. | read in code | - | none |
| Re-analysis policy and cached results | equal | analyzer/analyzerbeats.cpp:131; analyzer/analyzerkey.cpp:127 | analyze.py:243-249; analysis/record.py:207 | Both cache per track and versioned. | read in code | - | low |
| Track database | not needed | res/schema.xml:49; database/mixxxdb.cpp:29 | analysis/record.py:118,207 (one JSON per track) | A 10-minute mix uses a handful of songs. | read in code | - | low |
| Crates | we lack it | library/trackset/crate/cratefeature.h:23 | none | Grouping is a folder or a list in our case. | read in code | S | none |
| Playlists (incl. M3U/PLS/CSV import-export) | we lack it | library/trackset/playlistfeature.h:16 (M3U/PLS/CSV parsers in library/) | setplan.py:1429 (order only) | No saved playlist files on our side. | read in code | S | low |
| Search and filters (BPM, key, rating, crate) | we lack it | library/searchqueryparser.cpp:75-99; library/searchquery.h:192,255 | none | Useful only if the song pool grows large. | read in code | S | low |
| Play history (set log) | we lack it | library/trackset/setlogfeature.h:12 | none (booth/run.py:123 writes a receipt per mix) | The score itself lists what played. | read in code | S | none |
| Library scan, missing/hidden files | not needed | library/scanner/libraryscanner.h:26 | none | No folder library to maintain. | read in code | - | none |
| Import from iTunes, Rekordbox, Serato, Traktor, Rhythmbox, Banshee | we lack it | library/rekordbox/rekordboxfeature.h:56; library/serato/seratofeature.h:23; library/traktor/traktorfeature.h:32; library/itunes/itunesfeature.h:17; library/rhythmbox/rhythmboxfeature.h:14; library/banshee/bansheefeature.h:11 | none | Would let a human DJ's grids and cues be used as ground truth. | read in code | L | low |
| Export library to Engine Prime | not needed | library/export/engineprimeexportjob.h:27 | none | No hardware export needed. | read in code | - | none |
| Read tags (title, artist, genre) | equal | res/schema.xml:49 (stored fields); sources/soundsourceproxy.h:19 | analysis/metadata.py:145,168,199 | Both read container tags; Mixxx also writes them back. | read in code | - | low |
| Edit/write tags, online tag lookup (MusicBrainz) | we lack it | musicbrainz/tagfetcher.h:13; library/dlgtagfetcher.h:22 | none | We only read. | read in code | M | none |
| Cover art | we lack it | library/coverartutils.h:22 | none | Irrelevant to the audio. | read in code | S | none |
| Auto DJ: Full intro + outro | Mixxx better | library/autodj/autodjprocessor.cpp:1472 | chooser.py:402 | It uses the shorter of intro/outro; ours picks shapes from measured facts but has no user-marked intro/outro mode. Falls back to fixed time without markers. | read in code | S | low |
| Auto DJ: Fade at outro start | equal | library/autodj/autodjprocessor.cpp:1519 | chooser.py:402 | A special case of an agent writing the exit bar. | read in code | - | low |
| Auto DJ: Full track, fixed time | equal | library/autodj/autodjprocessor.cpp:1593,1631 | booth/score.py:38-41 (plays and level points) | Trivial to write as two level lines. | read in code | - | low |
| Auto DJ: Skip silence | equal | library/autodj/autodjprocessor.cpp:1574 | analysis/sections.py:274; booth/score.py:9 | Ours starts any play at any bar. | read in code | - | low |
| Auto DJ: Start center, skip silence | equal | library/autodj/autodjprocessor.cpp:1570 | booth/score.py:41 (level lines) | Both channels up is just two level lines. | read in code | - | low |
| Auto DJ: gap between tracks (negative time) | equal | library/autodj/autodjprocessor.cpp:1672-1675 | booth/score.py:9 (`at` places each play) | Any gap can be written. | read in code | - | none |
| Transition quality (beat-matched, EQ bass swap, FX) | ours better | library/autodj/autodjprocessor.cpp:963 (moves the crossfader only; no sync or EQ in that file) | chooser.py:47-90,402; booth/engine.py:232-242 | Auto DJ is a timed crossfade. | read in code | - | high |
| Set order by key, BPM, energy | ours better | library/autodj/autodjprocessor.cpp:229 (shuffle) | setplan.py:1429 | Mixxx plays the queue or random crate tracks. | read in code | - | high |
| Fade now / skip / add random (live actions) | not needed | library/autodj/autodjprocessor.cpp:160-164,239,357 | none | Offline render: edit the score. | read in code | - | none |
| Drive decks by program | equal | control/controlobject.h:10; controllers/scripting/legacy/controllerscriptinterfacelegacy.cpp:155 | booth/score.py:153; cli.py:661 | Mixxx needs a live controller or script; ours takes a JSON score. | read in code | - | high |
| MIDI/HID mappings, JS engine, soft takeover, controller screens | not needed | controllers/midi/midicontroller.h:32; controllers/hid/hidcontroller.h:15; controllers/rendering/controllerrenderingengine.h:25; controllers/scripting/controllerscriptmoduleengine.h:9 | none | No hardware in an offline render. | read in code | - | none |
| Network/OSC remote control | not needed | no server socket or OSC code found by search of src/ | none (web/ is our upload service, not deck control) | Neither has it for decks. | read in code | - | none |
| Command line | ours better | util/cmdlineargs.cpp:191,491 (start Auto DJ, load files) | cli.py:661-665; booth/deck.py:116 | Mixxx's flags cannot mix from a script. | read in code | - | high |
| Exact action on a beat | ours better | soundio/soundmanager.cpp:606-609; engine/enginebuffer.cpp:917,936; controllerscriptinterfacelegacy.cpp:517 | booth/score.py:134; booth/engine.py:30, 56 | Mixxx applies changes per audio buffer (script timers at least 20 ms); ours is in frames. | measured | - | high |
| Run with no sound card | ours better | soundio/soundmanager.cpp:87-89,469-476 (network device can be the clock) | booth/engine.py:324 | Ours is pure offline; Mixxx can clock without hardware but runs in real time inside a GUI app (headless start not verified). | read in code | - | high |
| Skins and QML interface | not needed | skin/skinloader.h:19; qml/qmlapplication.h:25; res/qml/, res/skins/ | none (web/ pages only) | Widgets bound to control objects; an agent needs no screen. | read in code | - | none |
| Automatic check of the finished mix | ours better | none found | booth/check.py:424; booth/check_score.py:102 | Mixxx does not judge its output. | read in code | - | high |

## Driving Mixxx from outside (what was read, not run)

- Every deck, mixer and effect parameter in Mixxx is a named control object, group plus key (control/controlobject.h:10,28).
- Scripts get, set, connect, trigger and time: controllers/scripting/legacy/controllerscriptinterfacelegacy.h:60-84.
- Script timers are clamped to 20 ms minimum (controllerscriptinterfacelegacy.cpp:517); scratch uses a 1 ms timer (:26, :748).
- Scratch: enable, tick, disable with an alpha-beta filter (.h:86-93; .cpp:684); brake, spinback, soft start (.h:99-107).
- Transports for scripts: MIDI (controllers/midi/portmidicontroller.h:49) and HID (controllers/hid/hidcontroller.h:15); 145 entries in res/controllers. A virtual MIDI port should therefore let a program drive it (not tried).
- No OSC, socket server or remote API was found by searching src/; network/ holds web client tasks only.
- Command line: settings path, start Auto DJ, files to load (util/cmdlineargs.cpp:191-210,491). No play/mix/analyze verbs.
- Timing: the engine runs once per audio callback (soundio/soundmanager.cpp:606-609); queued seeks and sync are handled there (engine/enginebuffer.cpp:917,936).
- Buffer size options are about 1 to 80 ms, default "20 ms" class (soundio/soundmanagerconfig.h:28-58); 1024 frames = 23 ms at 44.1 kHz (soundmanagerconfig.cpp:449-456).
- So an external program cannot be sample-exact; quantize snaps loops/cues to beats inside the engine (loopingcontrol.cpp:729-734), and `beat_active` reports beats (engine/controls/clockcontrol.cpp:20).
- Decks: loops/jumps (loopingcontrol.cpp:145,193,212), key (keycontrol.cpp:29), keylock and slip (enginebuffer.cpp:164,184), sync (synccontrol.cpp:62), crossfader (enginemixer.cpp:108), stem volume/mute (enginedeck.cpp:75-82).
- No sound card: an always-present "Network stream" device can act as clock (soundmanager.cpp:87-89,412-413,469-476). Recording is a control, `[Recording] toggle_recording` (recording/recordingmanager.cpp:62). A display-less start was not verified.
- Recording taps the engine sidechain (engine/enginemixer.cpp:736-737; engine/sidechain/enginesidechain.h:16).
- Skins are XML widgets (skin/legacy/legacyskinparser.h:30) and the new UI is QML (qml/qmlapplication.h:25, `--new-ui`); both only bind to control objects.
- Ours: one JSON score (booth/score.py:1-72): tempo curve, plays with their moves, scratches, effects, shots, master, stops.
- Ours refuses impossible scores in words (booth/score.py:153), renders any bar range (booth/engine.py:324), writes mix.wav, mix.mp3, receipt.json and next_question.txt (booth/run.py:104-125). CLI: `djai.lean.cli booth SCORE --songs DIR --out DIR` (cli.py:661).
