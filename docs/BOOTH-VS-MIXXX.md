# The booth against Mixxx (DJAI-560)

27 December 2026. What the open DJ program Mixxx can do, what our booth can do, and what we build ourselves next.

**Route (owner, relayed by the coordinator):** no fork. "we combine both then do a final upgrade then we have ours and you
delete mixxx". Mixxx is a reference to learn from and to measure against, and it is removed at the end. It is under
GPL-2.0-or-later: none of its code, skins, icons or fonts is copied or translated into ours. We write our own from the
behaviour; the Mixxx column below records where each behaviour was read.

**Versions read:** Mixxx `main` at `8ec883803f` (25 December 2026), paths under `src/` there. Ours at `5f4b39b0`
(`claude/booth-run-20261227`), paths under `src/djai/lean/`.

**Limits:** the verdicts come from reading code. "Ours better" and "equal" say what the code can do, not how it sounds;
nothing was listened to. Only what stands under "Measured" was run. Sizes are estimates of agent work, not measurements:
S under a day, M one to three days, L more. "Ours" means what the agent can reach from a score unless the row says otherwise.

## Result

155 abilities: **ours better** 22, **equal** 41, **Mixxx better** 27, **we lack it** 27, **not needed** 38.

The gaps that matter are few and mostly small: what a finished entry needs (MP3, a grid that can be corrected), and controls
that exist in our code or are one step away but that the score cannot reach (effects on one stem, echo and filter settings,
a time-stretch setting that smears drum hits). Ahead of Mixxx: one timeline with exact placement, downbeat and song structure, stem
separation, writing scratches, a true-peak limiter, and the check of the finished mix.

## Order of work (by use for a 10-minute competition mix)

| # | What | Why first | Size |
|---|---|---|---|
| 1 | Booth writes MP3 (and 24-bit WAV) as well as float WAV | an entry may have to be MP3 | S |
| 2 | Fix a wrong grid in one step: bar 1 moved, tempo halved or doubled | a wrong grid spoils every bar made from that song | S |
| 3 | Time-stretch: `transients=crisp` in `stretch.py:53`, check on real stems by ear; the finer engine needs a newer library | measured: our setting smears hits; every stretched bass, voice and melody goes through it | S |
| 4 | Effects and filter on one part (echo out only the voice) | the most used move we cannot write | S |
| 5 | Echo feedback and ping-pong, filter resonance, reverb size and damping in the score | fixed values today | S |
| 6 | Suggest the key shift that matches two songs | the relation is in `setplan.py`, the booth does not use it | S |
| 7 | Fix: a reversed passage sounds 4 ms early (measured below) | our defect | S |
| 8 | Brake and spinback of a whole deck, any length | today only as a scratch on one part | S |
| 9 | A master chain (compressor, constant-power fade, the limiter as now) | the booth skips our own `mastering.py` | S |
| 10 | Effects on a group or the whole mix, in a chosen order | build-ups | M |
| 11 | One-shot samples, if the competition allows them | drops, tags | S |
| 12 | Key changes inside a song carried into the song folder | harmonic choices | S |

Not planned (low or no use for a mix made by an agent): library features (crates, playlists, search, history, importers,
tags, cover art), more EQ flavours, LV2 and AudioUnit plugins, controller and vinyl support, broadcast, soft start.
For 1-12, nothing from Mixxx is needed in our tree.

## Measured

Same synthetic audio into both (30 files: drum patterns at 90, 121.5, 127.97, 128, 174 BPM and a 120-to-124 ramp with a
known time for every beat; 24 chord progressions, one per key, half of them detuned by +25 or -30 cents). Mixxx was built
from the version above and driven by a small test program of ours inside its test binary (not committed). Its own tests:
1339 of 1340 passed; the one that failed is `TrackMetadataExportTest.keepWithespaceKey` (tag writing).

**Limits:** clean synthetic sound, one machine, default settings on both sides. It shows how the code behaves, not how real
songs come out.

| What | Mixxx | Ours | Reading |
|---|---|---|---|
| Key, 24 files | 24 right | 24 right (both of our methods) | no difference on material this easy |
| Loudness, 30 files | BS.1770 integrated | BS.1770 integrated | within 0.05 LU of each other |
| Beat grid, five steady tempos: mean offset of a beat from its true time | 3.3 to 6.9 ms early | tracker grid 4.5 to 10.2 ms late | tracker grid: Mixxx slightly closer |
| Same, ours after `one_tempo` (what the booth plays): hit against grid | - | 0.9 to 1.1 ms mean, 2.0 ms at most | ours better, and it is what counts |
| 127.97 BPM | keeps 127.973 | remakes the audio to 128 | as designed |
| 174 BPM | reports 87 | tracker grid 87, `one_tempo` 174 | ours better on the booth path |
| Bar 1 | no detector | right in 4 of 5 steady files; two beats off in the 121.5 one | ours can be wrong: item 2 below |
| 120-to-124 ramp, beats within 35 ms | 38 % (fixed-tempo setting, its default) | 100 %; after `one_tempo` one tempo of 122, hits within 5.5 ms | ours better |
| A program starts a second deck "on beat N" | written between two audio buffers: 2.8 to 7.1 ms early at 512 frames; with sync and quantize on, within 0.1 ms of the beat | within 0.1 ms | equal when Mixxx's sync and quantize are used |
| Time-stretch +6 % on a drum hit: share of a hit's first 100 ms that is in its first 8 ms (source 0.37); level just before the hit | Rubber Band: 0.37, -33 dB (source: -114 dB) | **0.10, -17 dB** | **ours much worse** |
| The same with our filter's option `transients=crisp` in place of `transients=mixed` | - | 0.39, -41 dB (with `window=short`: 0.39, -46 dB) | fixes most of it on this signal |
| EQ, low band killed, at 60 / 200 Hz | -49.5 / -21.7 dB (default EQ, crossover 250 Hz, gentle) | -86 / 0 dB (150 Hz, steep) | different designs; ours cuts cleaner |
| EQ delay and ringing | about 1.3 ms, no ringing before the sound | 23 ms, compensated; rings before the sound at -35 to -45 dB when a band is moved | ours has a cost: listen |
| EQ, all bands untouched | flat | flat | equal |
| Crossfader, middle | both decks full (default), or 0.707 each (constant power) | no crossfader; level points | item 9 |
| Where a reversed passage lands (ours only) | - | 176 frames (3.99 ms) early; forward: 0 | our defect |

SoundTouch, Mixxx's other stretcher, was also run; its output starts about 0.2 s late in this harness, so its numbers are
not used. The stretch row touches bass, voice and melody: the booth does not stretch drums, it changes their speed.

## Our own screen (first working version)

`src/djai/lean/booth/screen/` draws a rendered mix in a browser: waveforms per deck in the four parts' colours, a platter per
deck, part levels, EQ and filter knobs, channel faders, the balance as a crossfader, loops, and written scratches with the
fader. Our look (the site's colours and fonts); nothing of Mixxx in it. It only plays and seeks.

    python -m djai.lean.cli booth SCORE --songs DIR --out RUN    # writes RUN/mix.wav and receipt.json
    python -m djai.lean.booth.screen SCORE.json --songs DIR --run RUN
    python -m http.server -d RUN/screen

![The screen during a blend of two synthetic songs](booth-screen.png)

Verified: `tests/test_lean_booth_screen.py` holds the screen's positions against the engine's tempo map (plays, a reversed
loop, half time, levels, filter, scratch); in Chromium at 1920x1080 the synthetic mix played 2.96 s in 3 s with no page
error and seeked to four places. **Limits:** tried on one synthetic mix of 32 bars; the crossfader and meters are drawn
from the written levels, not measured; a scratch written as a named pattern shows no record movement (the receipt has no
moves); the whole `mix.wav` is loaded into memory; phone widths were not tried; `booth.run` is on
`claude/booth-run-20261227` and not yet on this branch.

## The list

### Decks, loops, tempo, key, scratch, samplers

| Ability | Verdict | Mixxx (file:line) | Ours (file:line) | Why | Measurable on the same input | Size | Use |
|---|---|---|---|---|---|---|---|
| Play, stop, pause, seek, fast forward/rewind, jump to start/end | not needed | engine/enginebuffer.cpp:127, :146, :152; engine/controls/ratecontrol.cpp:82, :84; engine/controls/cuecontrol.cpp:1736 | booth/score.py:36 (`at`, `from`, `bars`) | The score states what sounds when. | no | - | none |
| Main cue, five cue-button behaviours, preview-while-held, stutter play | not needed | engine/controls/cuecontrol.h:22; cuecontrol.cpp:1452, :1565, :1632, :1744 | booth/score.py:36 (`from`) | These serve a hand on a button. | no | - | none |
| Hotcues (up to 36, set/go/clear/swap/colour) | not needed | util/defs.h:25; engine/controls/cuecontrol.cpp:950, :1226, :1355 | booth/score.py:36; booth/sheet.py:62 | Any bar, including fractions, can be named as `from`. | no | - | none |
| Saved loops, hotcue go-and-loop | not needed | engine/controls/cuecontrol.cpp:1142, :1178 | booth/engine.py:59 | A loop is written in the play itself. | no | - | none |
| Beat loop, loop in/out, halve/double, move, reloop, anchor | equal | engine/controls/loopingcontrol.cpp:64, :129, :1864 | booth/engine.py:59; booth/score.py:102 | Ours repeats any stretch from the play's start with faded joins; moving or resizing means another play. | yes: render the same loop, compare seam clicks and length | - | medium |
| Very short loops (Mixxx 1/32 beat; ours 1/4 beat minimum) | Mixxx better | engine/controls/loopingcontrol.cpp:26 | booth/score.py:102 | Ours refuses under 0.0625 bar, so no 1/8 to 1/32 beat stutter. | yes: ask both for a 1/8-beat loop | S (lower the limit; fade is 4 ms, needs checking) | low |
| Loop roll (returns to where the song would be) | equal | engine/controls/loopingcontrol.cpp:1331, :1766 | booth/engine.py:59; mix/effects.py:73 (older mixer, not the booth) | Booth does it as loop plays followed by a play with `from` computed; no single word for it. | yes: compare resume position in samples | - | medium |
| Slip mode | not needed | engine/enginebuffer.cpp:164, :1287 | booth/score.py:36 | The writer can compute the return position. | no | - | none |
| Beatjump, loop-jump | not needed | engine/controls/loopingcontrol.cpp:193, :1804 | booth/score.py:36 | A jump is a new play with another `from`. | no | - | none |
| Reverse | equal | engine/controls/ratecontrol.cpp:78 | booth/engine.py:101 | Ours reverses a chosen span; read from code, it reverses after tempo warping (bar lengths mirror on a tempo ramp) and seems offset by the 4 ms edge. | yes: reverse one bar, cross-correlate with the flipped source | - | low |
| Censor / reverse roll | equal | engine/controls/ratecontrol.cpp:80, :308 | booth/engine.py:101 plus two ordinary plays | Composable as play, reversed play, play. | yes: as above | - | low |
| Brake (vinyl stop) of a whole deck, any length | Mixxx better | controllers/scripting/legacy/controllerscriptinterfacelegacy.cpp:911 | scratch.py:133; booth/turntable.py:228 (`slow_down`) | Ours is a scratch on one stem in a fixed figure, with the play underneath muted by hand. | yes: fit the speed-against-time curve of each | S | medium |
| Spinback | Mixxx better | controllers/scripting/legacy/controllerscriptinterfacelegacy.cpp:904 | scratch.py:134; booth/engine.py:158 | Ours has `spin_back` (4x, 2 beats) but again one stem per entry, no whole-deck form. | yes: speed curve | S (share with brake) | medium |
| Soft start (spin-up) | we lack it | controllers/scripting/legacy/controllerscriptinterfacelegacy.cpp:997 | none (a `motor`/`release` move ramps at most 51 ms, scratch.py:168-199) | No long spin-up in a play. | no (ours cannot do it) | S | low |
| Repeat whole track; clone deck; load/eject | not needed | engine/enginebuffer.cpp:176, :605 | booth/score.py:36 | Two plays of one song are a clone. | no | - | none |
| Rate slider and range (up to 400 %) vs tempo line | Mixxx better | engine/controls/ratecontrol.cpp:47, :53, :68 | booth/score.py:39, :34 | Ours refuses beyond ±16 % (apart from half/double time); its drawn tempo ramp is otherwise more exact than a slider. | yes: request +25 % | S (raise a chosen limit) | low |
| Pitch bend / nudge / jog wheel | not needed | engine/controls/ratecontrol.cpp:59, :100, :518 | booth/engine.py:74 | One timeline, nothing drifts; an offset is a fraction in `from`. | no | - | none |
| Beat sync (tempo and phase) | ours better | engine/sync/synccontrol.cpp:62, :68 | booth/engine.py:74-85 | Every mix beat is mapped to a song beat offline, so there is no catch-up or phase error beyond the grid's. | yes: kick offsets between two decks (booth/check.py flam) | - | high |
| Sync leader/follower, internal clock | not needed | engine/sync/enginesync.cpp:33, :147; synccontrol.cpp:55 | booth/score.py:39 | The score's tempo line is the leader. | no | - | none |
| Automatic half/double tempo matching | equal | engine/sync/synccontrol.cpp:290 | booth/score.py:99 (`time`) | Ours is set by the writer and an out-of-range choice is refused. | yes: 87 vs 174 BPM pair | - | medium |
| Quantize | not needed | engine/controls/quantizecontrol.cpp:13 | booth/score.py:36 | No press timing to correct; a wrong fraction is not snapped. | no | - | none |
| Beat grid that holds on a drifting song | ours better | engine/controls/bpmcontrol.cpp:80 | one_tempo.py:1401; booth/deck.py:46 | Ours re-times the audio itself to one whole-number BPM (alters the audio; no side-by-side done). | yes: drum-hit offset from grid on a live-drummer song | - | high |
| Manual grid correction: shift, faster/slower, halve/double, tap, lock, undo | Mixxx better | engine/controls/bpmcontrol.cpp:82, :98, :128, :228, :270, :278 | booth/deck.py:31 (`beats=` override; not on the command line at :70-79) | A wrong bar 1 or half-tempo cannot be fixed by one command; `from` offsets only work around it. | yes: inject a one-beat error, count steps to fix | S | high |
| Keylock on/off per deck | equal | engine/enginebuffer.cpp:184, :961 | booth/engine.py:97, :116-119; stretch.py:24, :67 | Ours is automatic: drums always move like vinyl, other parts hold pitch only above 2 %; the writer cannot override. Design difference, unheard. | yes: measure pitch at +1.5 % and +6 % | S for an override | medium |
| Keylock engine and settings (SoundTouch, Rubber Band faster/finer/R3 short window) | Mixxx better | engine/enginebuffer.h:86; enginebuffer.cpp:866 | stretch.py:48; booth/engine.py:99 | Booth uses one fixed setting (stretch.py:53), measured to smear drum hits; a `finer` switch exists (stretch.py:48) but booth does not pass it and needs Rubber Band 3. | yes: same stem and ratio through both, transient and spectral distance, then ears | S-M | high |
| Key shift by semitones, fine pitch | ours better | engine/controls/keycontrol.cpp:24, :29 | booth/engine.py:92, :98-100 | Ours shifts the non-drum stems and leaves drums at pitch; range is ±3 (booth/score.py:33) against ±6. | yes: +2 semitones, compare drum transients | - | high |
| Key sync / key match (one button to a compatible key) | we lack it | engine/controls/keycontrol.cpp:31, :460 | none in booth (key shown, booth/sheet.py:64; clash found after, booth/check.py:247; relation exists unused, setplan.py:129) | The agent must work out the shift itself. | yes: compare suggested shift on key-labelled pairs | S | high |
| Live scratching by jog/controller with position smoothing | not needed | engine/controls/ratecontrol.cpp:92; controllers/scripting/legacy/controllerscriptinterfacelegacy.cpp:684 | none | No live hand. | no | - | none |
| Written scratches: record moves, fader, named patterns, measured receipt | ours better | engine/controls/ratecontrol.cpp:92 (live input only; no pattern player found) | booth/turntable.py:296; scratch.py:114-160; booth/engine.py:158 | Ours makes repeatable figures and checks timing; whether it sounds like a hand is unjudged. | partly: feed the same position curve to both and compare audio | - | medium |
| Scratch over the whole song (not one stem) | Mixxx better | engine/controls/ratecontrol.cpp:92 | booth/engine.py:165 (`PARTS[s["part"]]`) | Ours reads one stem per scratch entry. | yes | S | low |
| Vinyl control (timecode records/CDs: absolute, relative, constant) | not needed | vinylcontrol/defs_vinylcontrol.h:68; engine/controls/vinylcontrolcontrol.cpp:61 | none | No turntables. | no | - | none |
| Samplers: any audio file as a one-shot (air horn, tag, drop) | Mixxx better | mixer/sampler.cpp:5; engine/enginebuffer.cpp:134; mixer/playermanager.cpp:111 | booth/score.py:35; booth/engine.py:147 | Ours offers synthesised effects and pieces of prepared songs, not an arbitrary sample file. | no (ours cannot take the file) | S | medium (check competition rules) |
| Sampler banks save/load | not needed | mixer/samplerbank.cpp:36, :42 | none | The score is the saved state. | no | - | none |
| Preview deck (audition before playing) | not needed | mixer/previewdeck.cpp:5 | booth/engine.py:172 (render any bar range, `only` ids) | Partial render serves as audition. | no | - | low |
| 2 vs 4 decks | ours better | util/defs.h:24 | booth/engine.py:127, :183 | Every play gets its own channel; no four-deck limit in the code. | yes: six overlapping plays | - | low |

### Mixer, effects, stems, recording

| Ability | Verdict | Mixxx (file:line) | Ours (file:line) | Why | Measurable on the same input | Size | Use |
|---|---|---|---|---|---|---|---|
| Pregain / manual trim (±12 dB) | Mixxx better | engine/enginepregain.cpp:32, 118 | booth/score.py:33; booth/engine.py:125 | Ours has only the level fader (top +6 dB) and no per-play trim beyond the automatic one. | Yes: apply same dB, compare RMS | S | low |
| ReplayGain / auto level | equal | analyzer/analyzerebur128.cpp:12, 83 (-18 LUFS integrated); engine/enginepregain.cpp:68-119 | booth/song.py:43-49 (80th percentile of 3 s windows to -13 LUFS, ±12 dB) | Both set one static gain; ours reads loud passages rather than the whole track, unmeasured against Mixxx. | Yes: level both, compare short-term LUFS of choruses | - | high |
| Speed-dependent gain (vinyl emulation) | equal | engine/enginepregain.cpp:121-150 | booth/turntable.py:341 (scratch.render_curves); none for tempo changes | Matters only for scratching, which we render with our own record model (its speed/gain law was not compared). | Yes: spin-down on a test tone | - | low |
| 3-band isolator EQ (default chain) | equal | effects/presets/effectchainpresetmanager.cpp:688-692; effects/backends/builtin/biquadfullkilleqeffect.cpp:29-46, 123-145; defaults 250 Hz / 2.5 kHz preferences/dialog/dlgprefmixer.cpp:494-503 | daw/devices.py:118-192; booth/engine.py:122-123 (150 Hz / 2.5 kHz) | Mixxx: biquad bells/shelves (centres = geometric mean of band edges) plus Bessel isolator below a quarter knob; ours: linear-phase FIR split (2047 taps), flat at 0 dB and full kill, but possible pre-ringing. | Yes: impulse/sweep per knob position; kill depth; null test at unity | - | high |
| EQ boost range | Mixxx better | effects/backends/builtin/equalizer_util.h (max 4.0 = +12 dB); biquadfullkilleqeffect.cpp:29-39 | booth/score.py:33 (+6 dB) | Mixxx boosts twice as far. | Yes: sweep at max | S | low |
| EQ kills | equal | effects/backends/builtin/equalizer_util.h (killLow/Mid/High); biquadfullkilleqeffect.cpp:30-45 | booth/score.py:30-31; daw/devices.py:171 | A -60 value on low/mid/high is exact zero for that band. | Yes: band energy when killed | - | high |
| Adjustable EQ crossovers | Mixxx better | preferences/dialog/dlgprefmixer.cpp:642-667; effects/defs.h:46 | daw/devices.py:136-137 (parameters exist); booth/engine.py:123 uses defaults | The score cannot move the crossover points. | Yes: sweep at two settings | S | low |
| EQ type: Bessel4 LV-mix isolator | we lack it | effects/backends/builtin/bessel4lvmixeqeffect.cpp:14-30 (24 dB/oct, delay-compensated, bit-perfect at unity; corners follow prefs, start 246/2484 in lvmixeqbase.h) | none | Our one isolator covers the job. | Yes: magnitude/phase sweep | S | none |
| EQ type: Bessel8 LV-mix isolator | we lack it | effects/backends/builtin/bessel8lvmixeqeffect.cpp:14 | none | Steeper variant of the same idea. | Yes: sweep | S | none |
| EQ type: LR8 isolator | equal | effects/backends/builtin/linkwitzriley8eqeffect.cpp:11-12, 21 | daw/devices.py:179-183 (phase="minimum": LR8 at 150, LR4 at 2.5 k; not in score) | We have a near equivalent in code but the booth does not select it. | Yes: sweep | - | none |
| EQ type: Biquad 3-band | we lack it | effects/backends/builtin/threebandbiquadeqeffect.cpp:32-44, 100-118 (+12/-26 dB, bell Q 0.3 boost / 0.9 cut, high cut is a shelf) | none (RBJ bell/shelves at daw/devices.py:207-236, not in score) | A second mixing-EQ flavour adds little. | Yes: sweep | S | none |
| EQ type: Biquad full kill | equal | effects/backends/builtin/biquadfullkilleqeffect.cpp:56 | daw/devices.py:118 | This is Mixxx's default EQ, compared above. | Yes | - | high |
| Graphic EQ (8 band) | we lack it | effects/backends/builtin/graphiceqeffect.cpp:31-73 (labels 45 Hz-12 kHz, ±12 dB), 90-97 (real centres 81-9828 Hz), Q 1.22 line 9 | none | Corrective tool; the agent has no score control for it. | Yes: sweep | S | low |
| Parametric EQ (2 bands) | we lack it | effects/backends/builtin/parametriceqeffect.cpp:18-97 (±18 dB, Q 0.5-3, 100 Hz-14 kHz) | daw/devices.py:239 Filter("bell"), not in score | Useful to tame a resonance or make room for a voice. | Yes: sweep | S | medium |
| Loudness contour | we lack it | effects/backends/builtin/loudnesscontoureffect.cpp:11-16, 26 | none | Low-volume listening aid. | Yes: sweep | S | none |
| Quick-effect knob: HP/LP filter | Mixxx better | effects/backends/builtin/filtereffect.cpp:19-64 (biquad, 13 Hz-22 kHz, resonance 0.4-4); effects/presets/effectchainpresetmanager.cpp:695-703 (default) | booth/engine.py:44-56, 124; booth/score.py:32; daw/devices.py:239-286 | Ours is 24 dB/oct with HP and LP independent and pitch-even sweeps, but resonance is fixed at Q 0.8. | Yes: swept noise, slope and peak height | S | high |
| Quick-effect slot: any effect or chain on one knob | Mixxx better | effects/effectsmanager.cpp:193-200; effects/chains/quickeffectchain.cpp | none | The agent writes each control directly, so only the missing effects themselves matter. | No | M | low |
| Channel volume faders | equal | engine/enginemixer.cpp:869-872 (audio-taper, -20 dB range); control/controlaudiotaperpot.cpp:5-18 | booth/score.py:31; booth/engine.py:125; daw/automation.py:65 | Agent writes exact dB over time; note ramps are linear in dB and -60 is -60 dB, not silence (automation.py:28). | Yes: ramp a tone | - | high |
| Channel mute | equal | engine/enginemixer.cpp:873-875 | booth/engine.py:116 (parts held off are dropped) | A level jump does the same, with a 5 ms ramp (engine.py:26). | Yes | - | medium |
| Crossfader: additive curve with adjustable sharpness | equal | engine/enginexfader.cpp:16-50 (gain = 1 - x^t, t 0.6-1000, both full at centre; default t=1, additive: dlgprefmixer.cpp:513) | booth/score.py:31 (level lanes); booth/turntable.py:216 (scratch fader) | Any curve can be written as level points per play; there is no single crossfader control. | Yes: two tones, gain vs position | - | medium |
| Crossfader: constant-power curve | Mixxx better | engine/enginexfader.cpp:31-36, 59-76 (gains normalised so squares sum to 1) | fades.py:46-54 (not in score); booth: none | The agent must approximate it with several dB points. | Yes: summed power of uncorrelated noise across a blend | S | medium |
| Crossfader assignment (left/centre/right per channel) | not needed | engine/channels/enginechannel.cpp:28-38; engine/enginemixer.cpp:490-512 | none | No physical crossfader in a written score. | No | - | none |
| Crossfader reverse (hamster) | not needed | engine/enginexfader.cpp:79-83 | none | A hand-ergonomics option. | Yes | - | none |
| Crossfader-side / mic-bus effect sends | we lack it | engine/enginemixer.cpp:515-542, 461-470 | none | Per-play sends cover it. | No | S | none |
| Main gain (±14 dB) | not needed | engine/enginemixer.cpp:70-71, 599-602 | booth/engine.py:187 (limiter only) | The final level is set by code, not a knob. | Yes | - | low |
| Clipping / limiter on the master | ours better | engine/enginemixer.cpp:545-606 (no limiter in this path); soundio/sounddevice.cpp:102 (hard clamp at the device) | booth/engine.py:27, 187; levels.py:78-134 (true-peak look-ahead limiter, -1 dBTP) | Ours holds true peak; Mixxx clips unless the user adds a compressor. | Yes: push +6 dB, compare true peak and distortion | - | high |
| Balance (main L/R) | not needed | engine/enginemixer.cpp:754-773 | none (daw/devices.py:87-104 Pan, not in score) | A room-setup control. | Yes | - | none |
| Mono mixdown, output delay, booth output | not needed | engine/enginemixer.cpp:783-794, 581-592 | none | Venue monitoring features. | No | - | none |
| Headphone cue (PFL, cue/main mix, split) | not needed | engine/enginemixer.cpp:305, 394-405, 824-860 | booth/engine.py:172-175 (render chosen bars or plays only) | The agent previews by rendering, not by ear in headphones. | No | - | none |
| Microphone inputs | not needed | mixer/playermanager.cpp:478; engine/channels/enginemicrophone.cpp:69-86 | none | Offline render of prepared audio. | No | - | none |
| Aux inputs and deck passthrough | not needed | engine/channels/engineaux.cpp:13-16; engine/channels/enginedeck.cpp:255-263 | none | Same reason; a recorded drop would be a separate feature. | No | - | none |
| Talkover ducking (off/auto/manual) | not needed | engine/enginemixer.cpp:472-486, 573-575; engine/enginetalkoverducking.cpp:9, 23-37 (key threshold 0.1, down ~50 ms, up ~0.5 s) | booth: none (agent writes level moves) | No live mic; key-triggered ducking of one play under another is also absent from the score. | Yes: gain trace under a keyed signal | - (M if wanted as sidechain) | low |
| Level meters / clip indicator | equal | engine/enginemixer.cpp:777-779; engine/enginevumeter.cpp:90 | booth/check.py:271-337 (level jump, song level, hole, click, true peak) | Ours measures the finished file, which suits an agent better than a meter. | No | - | medium |
| Filter (LP+HP) | Mixxx better | effects/backends/builtin/filtereffect.cpp:19 | booth/engine.py:124 | Resonance adjustable (compared above). | Yes: sweep | S | high |
| Moog ladder filter | we lack it | effects/backends/builtin/moogladder4filtereffect.cpp:16-56 (resonance up to self-oscillation) | none | A colour variant of the filter. | Yes: sweep, distortion | M | low |
| Echo | Mixxx better | effects/backends/builtin/echoeffect.cpp:29-106 (beats 0-2, feedback, ping-pong, send, quantize, triplets) | booth/engine.py:126-131; daw/devices.py:322-387; booth/score.py:14 | Ours is beat-synced with HP in the loop, but feedback is fixed at 0.55 and there is no ping-pong. | Yes: impulse, tap times and decay | S | high |
| Reverb | Mixxx better | effects/backends/builtin/reverbeffect.cpp:13-67; reverbeffect.h:25 (Dattorro-type plate: decay, bandwidth, damping, send) | booth/engine.py:132-135; daw/devices.py:393-470 (Freeverb) | Ours has one fixed room and damping; only the send amount moves. | Yes: impulse, RT60 | S | medium |
| Flanger | we lack it | effects/backends/builtin/flangereffect.cpp:24-96 (beat-synced LFO, triplets) | none | A common build-up colour. | Yes: spectrogram | M | low |
| Phaser | we lack it | effects/backends/builtin/phasereffect.cpp:18-66 (beat-synced period, stages) | none | Same kind of colour. | Yes: spectrogram | M | low |
| Tremolo / trans | equal | effects/backends/builtin/tremoloeffect.cpp:14-70 (beat rate, width, waveform) | booth/score.py:47-56 (level points; jumps are 5 ms) | A square gate can be written by hand at any subdivision; no smooth shapes without many points. | Yes: envelope trace | - (S for a preset) | low |
| Autopan | we lack it | effects/backends/builtin/autopaneffect.cpp:15-64, 91-94 | none (daw/devices.py:87 Pan lane, not in score) | Cheap to expose. | Yes: L/R trace | S | low |
| Glitch (beat repeat) | equal | effects/backends/builtin/glitcheffect.cpp:12-58 | booth/engine.py:59-68; booth/score.py:102-103 (loop down to 1/16 bar) | A short loop gives the same stutter on the grid. | Yes: waveform compare | - | medium |
| Bitcrusher | we lack it | effects/backends/builtin/bitcrushereffect.cpp:13-50 | none | Niche colour. | Yes | S | low |
| Distortion (soft/hard clip) | we lack it | effects/backends/builtin/distortioneffect.cpp:18-78 | none | Niche colour. | Yes: harmonic distortion | S | low |
| White noise | ours better | effects/backends/builtin/whitenoiseeffect.cpp:17-34 (noise crossfaded with input) | fx.py:388-450; booth/engine.py:147-155 | Ours has tempo-timed risers, sweeps, rolls and downlifters ending on the beat (design judgement, not listened). | Partly: spectrogram and level | - | medium |
| Pitch shift | Mixxx better | effects/backends/builtin/pitchshifteffect.cpp:61-115 (continuous, up to ±2 octaves, formant option) | booth/engine.py:87, 98-99; booth/score.py:33 (fixed ±3 semitones per play) | Ours cannot sweep pitch or preserve formants. | Yes: pitch track on a tone | S | low |
| Compressor | Mixxx better | effects/backends/builtin/compressoreffect.cpp:7-10, 30-90 | daw/devices.py:481-539 and mastering.py:492 (neither in booth score/output) | The booth master only limits. | Yes: step signal, loudness range | S | medium |
| Auto gain control | not needed | effects/backends/builtin/autogaincontroleffect.cpp:25-65 | gainride.py:157 (automatic mix engine, not booth) | The agent levels songs explicitly. | Yes | - | none |
| Gain (±24 dB, optional clip) | equal | effects/backends/builtin/gaineffect.cpp:20-48 | booth/engine.py:125, 141 | Level lanes do this up to +6 dB. | Yes | - | low |
| Balance (width, mid/side, bass bypass) | we lack it | effects/backends/builtin/balanceeffect.cpp:18-65 | none | No width control in the score. | Yes: mid/side energy | S | low |
| Metronome | not needed | effects/backends/builtin/metronomeeffect.cpp:85-123 | none | Practice aid. | No | - | none |
| Key comparison (reference chord) | not needed | effects/backends/builtin/keycomparisoneffect.cpp:154-200 | booth/check.py:247 (key clash check) | Aid for tuning by ear; we measure instead. | No | - | none |
| Effect chains (4 units x 4 slots, any order) | Mixxx better | effects/defs.h:39-40; effects/chains/standardeffectchain.cpp:14-15 | booth/engine.py:120-135 (fixed: EQ, filter, fader, echo/reverb sends) | The agent cannot choose effects or their order. | No | M | medium |
| Chain mix modes (dry/wet, dry+wet) and chain presets | Mixxx better | effects/effectchainmixmode.h:6-9; effects/presets/effectchainpresetmanager.cpp:110, 201 | booth/engine.py:126-135 (send only = dry+wet) | No insert-style dry/wet for echo or reverb. | Yes: dry level while effect is full | S | low |
| Routing: assign units to decks, mics, main, headphones; master effect | Mixxx better | effects/effectchain.cpp:326; effects/effectsmanager.cpp:94-96; effects/chains/outputeffectchain.cpp:13 | booth/engine.py:125-135 (per-play sends only); daw/mixer.py:157-169 (general buses, not in score) | No effect on the whole mix or on a group. | No | S | medium |
| Post-fader tails when a fader closes | equal | engine/channelmixer.cpp:43-60 | daw/mixer.py:104-108; booth/engine.py:126-135 | Echo-out works in both. | Yes: close fader, measure tail | - | high |
| Super knob / meta knob linking | not needed | effects/effectchain.cpp:72-81; effects/effectknobparameterslot.cpp:31-44 | booth/score.py:47-56 (each control has its own lane) | One-hand convenience. | No | - | none |
| Tempo-synced parameters | equal | echoeffect.cpp:52; phasereffect.cpp:39; tremoloeffect.cpp:46; autopaneffect.cpp:91-94 (all in effects/backends/builtin/) | booth/engine.py:128-130; daw/devices.py:356-362; booth/score.py:47-56 | All our moves are written in bars and follow tempo changes; we simply have fewer synced effects. | Yes: tap times during a tempo ramp | - | high |
| LV2 plugins (stereo in/out only) | we lack it | effects/backends/lv2/lv2backend.cpp:23-33; lv2manifest.cpp:179-181 | none | Would open many effects, but each needs checking before an agent uses it. | No | M | low |
| AudioUnit plugins (macOS) | we lack it | effects/backends/audiounit/audiounitbackend.h:5 | none | Platform specific. | No | L | none |
| Separate a song into stems | ours better | none (no separation code found in src/) | stems_local.py:56-71, 343 | Mixxx only plays pre-made stem files. | Yes: SDR on a reference set (ours only) | - | high |
| Stem file format read | Mixxx better | sources/soundsourcestem.cpp:28-29, 49 (.stem.mp4/.stem.m4a, premix + 4) | booth/deck.py:37; groove_build.py:142-150 (loose files) | We cannot read a bought or third-party stem container. | Yes: load same file | S | low |
| Number of parts | equal | engine/engine.h:14 (4) | booth/song.py:13 (drums, bass, voice, melody) | Four each. | No | - | high |
| Per-stem volume and mute | ours better | engine/channels/enginedeck.cpp:73-84, 167-196 | booth/score.py:31; booth/engine.py:137-141 | Ours is written over time, to +6 dB, and plays the original mix when parts are untouched (engine.py:119). | Yes: solo/mute, null against source | - | high |
| Per-stem effects and filter | Mixxx better | effects/effectsmanager.cpp:149-165; engine/channelmixer.cpp:43-60 | none (booth/engine.py:141 part tracks have only a fader) | Echoing only the voice needs a second play of the same song with other parts off (workaround, untested). | Yes: echo tail of one stem | S | high |
| Load only chosen stems to a deck | equal | sources/soundsourcestem.cpp:111, 178 | booth/engine.py:116 | Parts held off are not loaded into the play. | No | - | low |
| Record the mix | not needed | engine/enginemixer.cpp:604-606, 736-737; engine/sidechain/enginerecord.cpp:144-211 | booth/run.py:82 (offline render) | The render is the recording, and it is repeatable. | No | - | none |
| WAV output | equal | encoder/encoder.cpp:43; encoder/encoderwavesettings.cpp:17-19 (16/24/32f) | booth/run.py:82; audio_io.py:39-40 (32-bit float only) | Float WAV is lossless; 16/24-bit would need a conversion step. | Yes: null test | - (S for 24-bit) | high |
| MP3 output | Mixxx better | encoder/encoder.cpp:46 | audio_io.py:50-52 and mix/render.py:111 (320k, automatic engine only); booth: none | The booth writes no MP3, which a competition upload may require. | Yes: decode and compare peaks | S | high |
| AIFF, FLAC, Ogg, Opus, AAC, HE-AAC | we lack it | encoder/encoder.cpp:44-53; encoder/encoderflacsettings.cpp:13-14 | none | One FFmpeg call each. | Yes | S | low |
| Cue sheet / tracklist, file splitting, tags | we lack it | engine/sidechain/enginerecord.cpp:248-256, 280-310; recording/recordingmanager.cpp:239-269 | none (booth/run.py:88 receipt.json holds the score, not a CUE) | A tracklist may be asked for; splitting is not needed for 10 minutes. | No | S | low |
| Live broadcast (Icecast/Shoutcast, several profiles) | not needed | engine/sidechain/shoutconnection.cpp:376-451; broadcast/broadcastmanager.cpp:39 | none | Nothing is live. | No | - | none |

### Analysis, library, Auto DJ, control

| Ability | Verdict | Mixxx (file:line) | Ours (file:line) | Why | Measurable on the same input | Size | Use |
|---|---|---|---|---|---|---|---|
| Beat and BPM detection | equal | analyzer/plugins/analyzerqueenmarybeats.cpp:21,29 | grid.py:116 | Both estimate beats (QM detector vs Beat This); accuracy head-to-head unmeasured. | Yes: click and drum files, beat F-measure and offset (method 1 below) | - | high |
| Constant-tempo grid | equal | track/beatutils.cpp:51,140 | grid.py:148; analysis/beat_grid.py:189 | Both fit one tempo and phase over the track; which fits better is unmeasured. | Yes: BPM error and end-to-end drift | - | high |
| BPM rounding | ours better | track/beatutils.cpp:340 | one_tempo.py:1468 | Mixxx only snaps the number within tolerance; ours also retimes the audio to a whole BPM (at the cost of altering it). | Yes: synthetic 128.00 and 127.97 files | - | high |
| Grid phase fine adjust to transients | equal | track/beatutils.cpp:411 | one_tempo.py:899; analyze.py:380 | Both average small offsets onto the grid; ours uses the drum stem. | Yes: known-offset kicks | - | high |
| Variable-tempo beat grid | equal | track/beatfactory.cpp:51; track/beats.h:254 | grid.py:981; analysis/tempo_map.py:89 | Both keep a beat map or pieces when tempo is not constant. | Yes: ramp and tempo-step click files | - | medium |
| Downbeat (beat 1) and bar lines | ours better | track/beats.h:63 (marker only; no analyzer) | grid.py:250; downbeat.py:453 | Mixxx's analysis has no downbeat detector. | Ours only; synthetic files with accented bar 1 | - | high |
| Key detection, whole track | ours better | analyzer/plugins/analyzerqueenmarykey.cpp:17,49; analyzer/analyzerkey.cpp:216 | setplan.py:149,198; analysis/key.py:323 | Ours corrects tuning, gives runner-up and margin, and has a second method (QM path fixes A=440); accuracy against QM unmeasured. | Yes (method 2) | - | high |
| Key changes over time | Mixxx better | analyzer/plugins/analyzerqueenmarykey.cpp:69-73; track/keyfactory.cpp:124 | analysis/key.py:160,200,353 | Mixxx stores every detected change from its own analysis; our per-span keys are optional record fields that the booth song folder does not carry (booth/deck.py:57). | Yes: two-key synthetic file | S | medium |
| Key notations and compatible keys | equal | track/keyutils.h:20-24,95 | analysis/key_notation.py:41-133; setplan.py:93-139 | Both convert Camelot/Open Key/traditional and judge relations. | Yes: table test | - | high |
| Loudness for level matching (ReplayGain) | equal | analyzer/analyzerebur128.cpp:12,63; preferences/replaygainsettings.cpp:68 | analysis/autogain.py:42; booth/song.py:44 | Same BS.1770 basis (targets -18 vs -14/-13 LUFS); ours booth uses a loud-passage percentile, better for DJ levels but unheard. | Yes (method 3) | - | high |
| Legacy ReplayGain 1.0 | not needed | analyzer/analyzergain.cpp:83 | none | EBU R128 replaces it. | - | - | none |
| Peak / true peak | ours better | analyzer/analyzerebur128.cpp:43 (integrated only) | levels.py:48; levelreport.py:19; analysis/autogain.py:42 | Ours measures 4x true peak and caps gain by it. | Yes: inter-sample-peak sine | - | high |
| First and last sound (silence) | equal | analyzer/analyzersilence.cpp:11,107 (-60 dB sample threshold) | analysis/sections.py:274 | Both find where the audio is audible; ours uses a level floor on the waveform record. | Yes: padded tone | - | medium |
| Intro/outro markers | equal | analyzer/analyzersilence.cpp:139,171 | analysis/cues.py:256,322 | Mixxx sets only intro start and outro end automatically; ours adds fades and phrase-based mix points (ends are heuristic). | Yes: synthetic intro/outro file | - | medium |
| Phrase/section labels and auto cues | ours better | none found in analyzer/ | phrases.py:879; analysis/cues.py:95,146 | Mixxx has no structure analysis. | Ours only | - | high |
| Vocal activity and lyrics | ours better | none found in analyzer/ | analyze.py:296-311 | Mixxx has none. | Ours only | - | high |
| Stems as analysis input | ours better | analyzer/analyzerbeats.cpp:208-230; analyzer/analyzerkey.cpp:175-200 | analyze.py:101,268; booth/deck.py:41 | Mixxx only uses stems already in the file; ours separates and checks them. | Partly: NI stem file | - | high |
| Waveform data | equal | analyzer/analyzerwaveform.cpp:18-20,62-64 | waveform.py:132; analysis/waveform_record.py:68 | Both store 3-band data (600/4000 Hz vs 150/2500 Hz). | Yes: band test tones | - | none |
| Live scrolling/overview waveform display | not needed | waveform/ directory (renderers, not read line by line) | waveform.py:1-40 (PNG/JSON export) | An agent needs numbers, not a moving display. | No | - | none |
| Re-analysis policy and cached results | equal | analyzer/analyzerbeats.cpp:131; analyzer/analyzerkey.cpp:127 | analyze.py:243-249; analysis/record.py:207 | Both cache per track and versioned. | No | - | low |
| Track database | not needed | res/schema.xml:49; database/mixxxdb.cpp:29 | analysis/record.py:118,207 (one JSON per track) | A 10-minute mix uses a handful of songs. | No | - | low |
| Crates | we lack it | library/trackset/crate/cratefeature.h:23 | none | Grouping is a folder or a list in our case. | No | S | none |
| Playlists (incl. M3U/PLS/CSV import-export) | we lack it | library/trackset/playlistfeature.h:16 (M3U/PLS/CSV parsers in library/) | setplan.py:1429 (order only) | No saved playlist files on our side. | No | S | low |
| Search and filters (BPM, key, rating, crate) | we lack it | library/searchqueryparser.cpp:75-99; library/searchquery.h:192,255 | none | Useful only if the song pool grows large. | No | S | low |
| Play history (set log) | we lack it | library/trackset/setlogfeature.h:12 | none (booth/run.py:69 writes a receipt per mix) | The score itself lists what played. | No | S | none |
| Library scan, missing/hidden files | not needed | library/scanner/libraryscanner.h:26 | none | No folder library to maintain. | No | - | none |
| Import from iTunes, Rekordbox, Serato, Traktor, Rhythmbox, Banshee | we lack it | library/rekordbox/rekordboxfeature.h:56; library/serato/seratofeature.h:23; library/traktor/traktorfeature.h:32; library/itunes/itunesfeature.h:17; library/rhythmbox/rhythmboxfeature.h:14; library/banshee/bansheefeature.h:11 | none | Would let a human DJ's grids and cues be used as ground truth. | Yes if added: compare grids | L | low |
| Export library to Engine Prime | not needed | library/export/engineprimeexportjob.h:27 | none | No hardware export needed. | No | - | none |
| Read tags (title, artist, genre) | equal | res/schema.xml:49 (stored fields); sources/soundsourceproxy.h:19 | analysis/metadata.py:145,168,199 | Both read container tags; Mixxx also writes them back. | Yes: tagged files | - | low |
| Edit/write tags, online tag lookup (MusicBrainz) | we lack it | musicbrainz/tagfetcher.h:13; library/dlgtagfetcher.h:22 | none | We only read. | No | M | none |
| Cover art | we lack it | library/coverartutils.h:22 | none | Irrelevant to the audio. | No | S | none |
| Auto DJ: Full intro + outro | Mixxx better | library/autodj/autodjprocessor.cpp:1472 | chooser.py:402 | It uses the shorter of intro/outro; ours picks shapes from measured facts but has no user-marked intro/outro mode. Falls back to fixed time without markers. | No (different outputs) | S | low |
| Auto DJ: Fade at outro start | equal | library/autodj/autodjprocessor.cpp:1519 | chooser.py:402 | A special case of an agent writing the exit bar. | No | - | low |
| Auto DJ: Full track, fixed time | equal | library/autodj/autodjprocessor.cpp:1593,1631 | booth/score.py (plays and level points, :31) | Trivial to write as two level lines. | Yes: same two files, compare crossfade curve | - | low |
| Auto DJ: Skip silence | equal | library/autodj/autodjprocessor.cpp:1574 | analysis/sections.py:274; booth/score.py:36 | Ours starts any play at any bar. | Yes | - | low |
| Auto DJ: Start center, skip silence | equal | library/autodj/autodjprocessor.cpp:1570 | booth/score.py:31 | Both channels up is just two level lines. | Yes | - | low |
| Auto DJ: gap between tracks (negative time) | equal | library/autodj/autodjprocessor.cpp:1672-1675 | booth/score.py:36 (`at` places each play) | Any gap can be written. | Yes | - | none |
| Transition quality (beat-matched, EQ bass swap, FX) | ours better | library/autodj/autodjprocessor.cpp:963 (moves the crossfader only; no sync or EQ in that file) | chooser.py:47-90,402; booth/engine.py:112 | Auto DJ is a timed crossfade. | Listening; flam and two-bass checks in booth/check.py:178,217 on both renders | - | high |
| Set order by key, BPM, energy | ours better | library/autodj/autodjprocessor.cpp:229 (shuffle) | setplan.py:1429 | Mixxx plays the queue or random crate tracks. | No | - | high |
| Fade now / skip / add random (live actions) | not needed | library/autodj/autodjprocessor.cpp:160-164,239,357 | none | Offline render: edit the score. | No | - | none |
| Drive decks by program | equal | control/controlobject.h:10; controllers/scripting/legacy/controllerscriptinterfacelegacy.cpp:155 | booth/score.py:72; cli.py:661 | Mixxx needs a live controller or script; ours takes a JSON score. | Yes: same moves, compare audio | - | high |
| MIDI/HID mappings, JS engine, soft takeover, controller screens | not needed | controllers/midi/midicontroller.h:32; controllers/hid/hidcontroller.h:15; controllers/rendering/controllerrenderingengine.h:25; controllers/scripting/controllerscriptmoduleengine.h:9 | none | No hardware in an offline render. | No | - | none |
| Network/OSC remote control | not needed | no server socket or OSC code found by search of src/ | none (web/ is our upload service, not deck control) | Neither has it for decks. | No | - | none |
| Command line | ours better | util/cmdlineargs.cpp:191,491 (start Auto DJ, load files) | cli.py:661-665; booth/deck.py:64 | Mixxx's flags cannot mix from a script. | No | - | high |
| Exact action on a beat | ours better | soundio/soundmanager.cpp:606-609; engine/enginebuffer.cpp:917,936; controllerscriptinterfacelegacy.cpp:517 | booth/score.py:39; booth/engine.py:26,44 | Mixxx applies changes per audio buffer (script timers at least 20 ms); ours is in frames. | Yes: trigger on beat, measure onset error | - | high |
| Run with no sound card | ours better | soundio/soundmanager.cpp:87-89,469-476 (network device can be the clock) | booth/engine.py:172 | Ours is pure offline; Mixxx can clock without hardware but runs in real time inside a GUI app (headless start not verified). | Yes: run both on a server | - | high |
| Skins and QML interface | not needed | skin/skinloader.h:19; qml/qmlapplication.h:25; res/qml/, res/skins/ | none (web/ pages only) | Widgets bound to control objects; an agent needs no screen. | No | - | none |
| Automatic check of the finished mix | ours better | none found | booth/check.py:363; booth/check_score.py:49 | Mixxx does not judge its output. | Run ours on a Mixxx recording (needs a plan of it) | - | high |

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
- Ours: one JSON score (booth/score.py:1-24): tempo curve, plays (from, at, bars, loop, key, time, reverse), moves per control, scratches, effects.
- Ours refuses impossible scores in words (booth/score.py:72), renders any bar range (booth/engine.py:172), writes mix.wav, receipt.json and next_question.txt (booth/run.py:69-85). CLI: `djai.lean.cli booth SCORE --songs DIR --out DIR` (cli.py:661).
