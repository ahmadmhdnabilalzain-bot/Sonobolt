# What FL Studio, Ableton Live and Logic Pro give a remixer, and what we have (1 January 2027)

The owner's order: producers work in these three, so check what is there, work out what each tool does and build our own. This page
is that check. Only behaviour was learnt. No code, preset, sample or wavetable was taken, nothing was downloaded.

## How this was made, and what it cannot tell
- The three makers' sites are **blocked from the build machine**, so **no manual page was opened**. Every "shown" fact is the text a
  web search returned for a page, which can paraphrase wrongly or mix versions (Logic 10.7, 11 and later; FL 2024 to 2026).
- **(recall)** marks what comes from a model's memory and was not shown by any search: about a third of Ableton, a quarter to a third of
  Logic, a sixth of FL. Check those before building a range on them.
- No first-hand interview of a producer remixing in FL or Logic came up; the remix habits below are from guides and tutorials.
- "Have" means code exists in this repository. None of it has been judged by ear, and the parts marked "being built" were not read.

## The ranked table
Rank: how much it changes what a listener hears in a higher-energy remix that keeps the singer. My judgement, not a measurement.
**Have** = in the repository; **Building** = a part of `docs/PRODUCER-AGENT.md` covers it; **MISSING** = nobody has it;
**In the score** = the lead added it to the notation after this table was first sent (commit 1282929), and the sound or the renderer
still has to carry it out. "Ours" says which; the ranks are as first sent.

### Missing or half there (give these to the builders first)
| # | What the three have | Ours | Who should take it | Why it matters in a remix |
| - | ------------------- | ---- | ------------------ | ------------------------- |
| 1 | Hits finer than a sixteenth and shaped one by one: ratchets, 32nd and triplet rolls, flams, per-hit pitch and nudge (FL graph editor and Rep, Ableton per-note chance and velocity, Logic step repeat 1 to 16) | **In the score**: bars of 12, 24, 32 and `hits` with pitch | renderer | Hat rolls in reggaeton and club, snare rolls into a drop; without it every build sounds alike. Stop-gap: fx `snare_roll`, `slice.stutter` |
| 2 | A channel strip per track: EQ, compressor, saturation, transient (all three) | **In the score** (`strip`); `devices.strip` **building** | devices, renderer | The producer cannot carve the voice's room or drive a dull bass; only level, pan, high and low pass |
| 3 | Glide between notes: 808 slides, log drum bends (FL slide notes, Logic and Ableton mono glide) | **In the score**: overlapping notes slide where the sound says it does | sounds_bass | The mark of amapiano log drum, reggaeton and trap 808 |
| 4 | Choke groups: a closed hat cuts the open one, a chop cuts the last (Ableton 16 groups, FL cut groups) | **In the score** (`choke`) | renderer | Open hats and vocal chops smear over each other |
| 5 | Shaped ducking: curve, length, lows only (Kickstart, LFOTool, Gross Beat volume) | **In the score** (`curve`, `below`) | renderer | The pump is the energy of club and house; a wrong release kills the groove |
| 6 | Pitch a voice and keep its formants (Ableton Complex Pro, FL Stretch Pro, Logic Flex Pitch) | **MISSING**: `stretch.py` has no formant setting | voice.py (Rubber Band and Signalsmith both have one to try, recall) | Any key move over about 2 semitones turns the singer small or large, and he must still be recognised |
| 7 | Auto-slicing at hits and syllables (Slicex, Simpler, Quick Sampler) | Half: `chops` are cut where the score says; words have times, music has no hit list | material.py or voice.py (a list of onsets per part) | Chops that start on the attack, not mid-sound |
| 8 | Groove taken from the record and laid on new parts (Ableton Extract Groove, Logic groove template) | Half: `beat_layer.song_pattern` reads swing and offset; **in the score** (`groove`); `devices.grooves` **building** | devices, material, renderer | New drums that sit in the singer's pocket |
| 9 | Automating any instrument control: a synth filter opening through a build, macros (all three) | Half: track `lowpass`/`highpass`/`level` moves and fx moves; instrument `values` are fixed numbers | lead (score), renderer | Builds; the track filter covers most of it |
| 10 | Buses and parallel paths: drum bus glue, parallel crush, returns (all three) | Half: sends `room`/`hall`/`echo`; `daw.mixer` has buses; **in the score** (`buses`) | devices, renderer | Drum punch and glue |
| 11 | Match a reference's tone and loudness (Logic Mastering Assistant, FL Cloud reference) | Half: `compose/balance.py` band targets and `tonal_eq`, `reference_match.py` | checks, renderer | A remix that is not dull or harsh beside released ones |
| 12 | Retune single sung notes (Flex Pitch, NewTone, Pitcher) and add harmony voices or vocoder (Vocodex) | **MISSING**: whole takes move by -5 to 5 semitones | voice.py, later | Rarely needed, and it risks the recognition the owner asked for |
| 13 | Granular or spectral pads from one syllable (Sample Alchemy, Harmor, Texture warp) | Half: `slice.retro` | voice.py or sounds_synth, later | A nice break colour, not core |
| 14 | Variation by permuting a hook: shuffle, rotate, mirror (Ableton Recombine, FL Riff Machine) | Half: writing tools vary hits and fills, not pitch order | pattern_tools, if asked | A hook that develops |

### Already there or being built
| Area | What the three have | Ours |
| ---- | ------------------- | ---- |
| Stems | Stem Splitter (6 parts and drum pieces), Ableton and FL 4 parts | **Have**: our splitter (drums, bass, other, voice) |
| Tempo and warping | warp markers, Flex Time, NewTime, Smart Tempo | **Have**: one exact tempo per song folder, grid pins (`deck.fix`), `stretch.warp`, part-aware stretchers; takes at 0.5, 1, 2 |
| Varispeed, brake, reverse, stutter, roll, gate | Re-Pitch, Beat Repeat, Gross Beat, Remix FX | **Have**: `fx_slice`, `fx_pitch`, reverse and rising delays, scratch |
| Tuning and microtuning | Ableton Scala files; Logic tuning table; FL almost none | **Have**, stronger: score `cents`, pitches with cents, maqam reading (`booth/mode`) |
| Reading harmony and tune | Chord ID, Convert Melody/Harmony/Drums, Flex to MIDI | **Have**: `music/chords`, `music/melody`, `leadsheet` drum reading; `tunes.py` **building** |
| Instruments | synths, samplers, drum machines | **Building**: bass, synth, drums, recorded hits, played instruments; chops play as `chop.*` |
| Drum grid, swing | channel rack, Drum Rack, Step Sequencer | **Have**: score patterns with per-track swing; `booth/drummachine` |
| Piano roll helpers | stamps, strum, arpeggiate, humanise, scale lock, ghost notes, Euclidean, half/double time | **Have** (new): `producer/pattern_tools.py` |
| MIDI effects | chord, scale, arpeggiator, note repeat, randomise, velocity | **Have** (new, done offline by the same tools) |
| Effects | delays, reverbs, filters, distortion, modulation | **Have**: 45 booth effects in `fx_*`; daw compressor, reverb, delay, EQ |
| Transitions | risers, impacts, crashes, reverse, silence | **Building** (`risers.py`); `macro.build` |
| Automation | breakpoint curves, clip envelopes | **Have**: score `moves` with curve shapes; `daw/automation` |
| Arrangement | locators, Arrangement track, playlist markers | **Have**: score `sections`; style arrangements **building** |
| Comping, trying | take lanes, Quick Swipe | The producer's "try up to four ways" (**building**) |
| Mastering | chains, limiter, loudness targets | **Have**: `mastering.py`, `limiter.py`, `loudness.py` (see the warning below) |
| AI players | Session Players, Loop Starter, Gopher | Ours is the producer himself, with `generative/compose` as raw material |

## Warnings for the lead (found while reading our side)
1. Fixed in 1282929: `score.check` did not check a track's `fx` chain and accepted unknown keys.
2. The score's `master.lufs` goes to -6 and its example asks -8.5, but `mastering.py` holds true peaks at **-6 dBTP** (the owner's rule for
   Mix). Both together cannot be met: that would leave 2.5 dB between peak and loudness. The renderer must say which ceiling a remix has.

## By area: what each tool does and why a remixer uses it
Ranges are the makers' unless marked. URL keys: `A` = https://www.ableton.com/en/manual/ , `A12` = https://www.ableton.com/en/live-manual/12/ ,
`L` = https://support.apple.com/guide/logicpro/ , `F` = https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/

### Tempo, warping, stretch
- **Ableton warp markers and modes**: pin points of a recording to beats; auto-warp puts one on every bar. Beats (drums; transient loop Off,
  Forward or Back-and-Forth and a fade per slice), Tones (single notes; grain size), Texture (pads; grain size, flux), Re-Pitch (speed and
  pitch together), Complex and Complex Pro (whole songs; Formants, Envelope 128 by default). A clip may lead the tempo instead of following.
  `A`audio-clips-tempo-and-warping/
- **Logic Flex Time**: Slicing (cut at transients, no stretch), Rhythmic (loop between slices), Monophonic (voice, bass), Polyphonic (phase
  vocoder), Speed (pitch moves), Tempophone (grainy). `L`flex-time-algorithms-and-parameters-lgcpa77a4a3f/mac
- **Logic Flex Pitch**: one sung line as note blobs; per note drift in and out, vibrato, gain, fine pitch, formant.
  `L`edit-pitch-and-timing-with-flex-pitch-lgcpc53e6bef/mac . **Varispeed** -50 to +100 % for the whole project. **Smart Tempo** reads a
  song's own tempo map; Follow "Bars" locks downbeats and keeps the feel inside a bar, "Beats" locks every beat.
- **FL**: per clip resample (varispeed), Stretch and Stretch Pro (formants), e3 Generic or Mono, slice stretch for marked loops, offline
  Elastique for the final render. `F`chansettings_sampler.htm . **NewTone** retunes note by note; **NewTime** warps with downbeat markers and a
  Groove knob; **Edison** records, chops, stretches. `F`plugins/Newtone.htm , `F`plugins/Newtime.htm
- Why: put the old voice on the new tempo without making it strange. Guides keep the move within about 10 to 20 BPM (edmprod or beatportal).

### Slicing and sampling
- **Simpler / Slice to MIDI / Sampler** (Ableton): slice by transient (sensitivity), beat or marker, one pad a slice (up to 128, recall);
  Sampler adds zones, round robin (forward, backward, other, random; reset every 1/4 to 4 bars). `A`live-instrument-reference/
- **Quick Sampler** (Logic): slices by transient, beat division, equal count or hand; hand cuts survive a sensitivity change.
  `L`slice-mode-lgcp18515788/mac
- **Slicex / Fruity Slicer** (FL): three auto-slicing strengths, writes one note a slice into the piano roll, can read each slice's pitch.
  `F`plugins/Slicex.htm . **DirectWave** builds a multisample instrument from cut hits.
- Why: the chopped-vocal hook. Common recipe: stems, voice only, slice by transient, play the slices in a new order (puremix/ill Factor:
  https://www.puremix.com/blog/creating-vocal-chops ; https://www.edmprod.com/vocal-chops/).

### Built-in instruments
- Ableton: Operator (FM), Wavetable, Analog, Drift, Meld, Granulator, Tension (strings), Electric (e-piano), Collision (mallets), Drum
  Sampler, Impulse (most descriptions recall).
- Logic: Alchemy, ES2, ES1, Retro Synth, ES E/M/P, EFM1, organ, e-piano, clav, mellotron, Sculpture, studio horns, strings, piano, bass,
  Drum Synth, Drum Kit Designer, Ultrabeat.
- FL: 3x Osc, Sytrus, Harmor, Harmless, Sawer, Toxic Biohazard, FLEX, Transistor Bass, Drumpad, BassDrum, FPC. The stock "Log Drum" preset
  of FL's DX10 is the usual amapiano one (https://splice.com/blog/what-is-amapiano-music/).
- Why: a remixer needs, per style, a sub or 808, a mid bass, a stab, a pluck, a pad, a lead and a few drum kits. That is the neighbours' list.

### Drum machines and step sequencing
- **FL channel rack**: a button a sixteenth; **graph editor** per step: pitch, velocity, release, fine pitch (±100 cents, mobile manual),
  two mod values, shift (late only, just under a sixteenth); global swing with a share per channel (shakers swung, kick straight); cut
  groups; FPC 16 layered pads a bank. `F`channelrack.htm
- **Ableton Drum Rack**: a chain with effects per note, 16 choke groups; per-note Chance, velocity deviation, play-all or play-one groups.
  `A`instrument-drum-and-effect-racks/ . **Beat Repeat**: interval 1/32 to 4 bars, grid, variation, chance, gate, pitch decay, mix, insert or
  gate: ratchets and fills from audio.
- **Logic Step Sequencer**: per step velocity 1 to 127, gate, note repeat 1 to 16 with a velocity ramp, chance, tie, skip, rate; loop length
  per row (polyrhythm). `L`use-edit-modes-lgcpf8b9a06c/mac . **Drum Machine Designer**: a sampler or drum synth per pad, own strip each.
- Why: "the drums are always new" is the owner's rule; the feel lives in accents, swing, micro-timing and rolls.
- Amapiano guides quote 54 to 62 % swing and 110 to 115 BPM (blog figures: https://beatstorapon.com/blog/how-to-make-amapiano-beat/).

### Piano roll tools
- Chords: FL **Stamp** (voice leading since 2026.2), Ableton **Stacks** (1 to 4 chords in a scale, inversions), Logic **Chord Trigger** (one
  key, one chord). → our `voice_chord`, `chords_clip`.
- Rolling a chord: FL **Strum** (amount, direction, tension), Ableton **Strum** (low and high offset, tension), Logic **Q-Flam**. → `strum`.
- Arpeggios: FL Arpeggiate and channel arpeggiator, Ableton Arpeggiate (18 styles, distance, steps, rate, gate), Logic Arpeggiator
  (up, down, up/down, random, octaves, repeat, swing). → `arpeggio`.
- Humanise: FL Randomize, Ableton Velocity Shaper and Humanize, Logic Transform "Humanize" (position, velocity, length apart). → `humanise`.
- Scale lock and highlight, ghost notes from other parts (all three). → `snap`, `transpose`; `clashes` reads notes against the chords.
- Slide and portamento notes, MPE bends: slides are in the score as overlapping notes (rank 3); bends are not ours.
- Ornaments, chop and glue, quantize with strength, swing and range (Logic Q-Range fixes only the outliers), Euclidean, Seed, Shape and
  Rhythm generators, Riff Machine. → `ratchet`, `euclid`, `ghost_notes`, `fill`.
- Sources: `A12`midi-tools/ , `F`pianoroll_menu.htm , `F`pianoroll.htm , `L`advanced-quantization-parameters-lgcp35029a2b/mac

### MIDI effects
- Chord (up to 6 added notes), Scale, Arpeggiator (gate, retrigger, repeats, velocity decay), Note Length, Random (chance, choices,
  interval), Velocity (randomise or compress), Pitch: Ableton, `A`live-midi-effect-reference/ . Logic adds Note Repeater (echoes that
  transpose), Randomizer with a **seed** for identical renders, Scripter. FL: Patcher with VFX key mapper, colour mapper, sequencer, script.
- Why: new rhythm from old notes. Ours does this when the score is written, so a render is always the same.

### Groove and swing
- Ableton **Groove Pool**: base grid, quantize, timing, random, velocity (each on its own), global amount to 130 %; grooves can be taken from
  any clip. `A`using-grooves/
- Logic **groove templates** from a region; Q-Swing (50 % straight, 50 to 75 % useful). `L`create-groove-templates-lgcp3fe6a76e/mac
- FL: swing knob and per-channel share, per-step shift, quantize templates (recall), NewTime groove.

### Comping
- Take lanes (Ableton), Quick Swipe Comping (Logic), loop takes (FL, no lanes found). Why: best phrase from several passes. Ours: the
  producer tries a few bars in several ways and keeps one.

### Audio effects and channel strips
- EQ: Ableton EQ Eight (8 bands, stereo, L/R, M/S, recall), Logic Channel EQ (8 bands, recall), FL Parametric EQ 2 (7 bands).
- Dynamics: Compressor (external key with EQ on the key), Glue (bus), Limiter (true peak; 1.5, 3 or 6 ms look-ahead), Multiband (up and
  down); Logic's seven compressor models; FL Maximus (3 bands and master), Soundgoodizer (one knob), Fruity Limiter.
- Colour: Saturator, Roar (3 stages, feedback), Redux; ChromaGlow, Phat FX; Vocodex (5 to 100 bands).
- Time: Echo, Reverb, Hybrid Reverb; Tape Delay, Space Designer, ChromaVerb; Fruity Delay 3, Reeverb 2.
- Performance: Beat Breaker (time, repeat, cutoff, volume, pan per slice), Step FX (3 modulators of up to 128 steps), Remix FX (XY filter,
  gate, reverse, scratch, tape stop).
- Why: make room for the voice, glue the drums, dirty the bass, throw the last word of a phrase into a delay.
- Sources: `A`live-audio-effect-reference/ , `L`compressor-main-parameters-lgcead9636ef/mac , `F`plugins/Maximus.htm , `L`remix-fx-lgcpe9906785/mac

### Side-chain tools
- A compressor keyed from the kick (all three), with a filter on the key to pick the kick out of a full drum stem.
- **Kickstart 2**: 16 curves, mix 0 to 100 % (5 to 25 subtle, 75 to 100 pumping), length 1/8 to 1/1, trigger by tempo, audio or MIDI, shift,
  lows only. https://downloads.cableguys.com/Nicky-Romero-Kickstart-2-Manual.pdf?v=2.0.8
- **LFOTool**: drawn curve on level, cutoff, resonance, pan, pitch; smoothing against clicks. https://www.xferrecords.com/products/lfo-tool
- **Gross Beat**: a two-bar buffer; one drawn curve moves the read point (repeat, reverse, scratch, stop), one the volume (gate, duck);
  36 of each. `F`plugins/Gross%20Beat.htm . **Auto Filter** (DJ low and high on one knob, comb, vowel, LFO, follower), **Auto Pan** as a
  tremolo pump (recall). FL also: Peak Controller inverted, or a drawn volume clip.
- Why: kick and bass never fight, and the whole backing breathes.

### Automation and modulation
- Breakpoint curves (all three), clip envelopes with their own loop length, LFO, Shaper and envelope follower mapped to anything, macros
  (Ableton 8 to 16, Logic Smart Controls, FL Patcher). `A`clip-envelopes/ , `L`choose-automation-modes-lgcpb1a6ab26/mac ,
  `F`playlist_automationclip.htm

### Arrangement, clip view, playlist
- Ableton locators and Session view (try loops, follow actions with two weighted choices), Logic Arrangement track (move a section and all
  under it) and Live Loops, FL patterns in the playlist, several arrangements in one project, markers. `A12`arrangement-view/ , `F`playlist.htm
- Club versions want clean drum intros and outros, 5 to 7 minutes (guide: edmprod or beatportal).

### Buses, sends, groups
- Returns with pre or post sends (Ableton), Track Stacks and aux buses (Logic, recall), mixer routing and submix (FL). Parallel compression:
  a crushed copy under the dry one.

### Mastering and references
- Logic **Mastering Assistant**: characters Clean, Valve, Punch, Transparent; about -14 LUFS at the middle, true peak -1 dB.
  https://support.apple.com/en-us/108294 . FL: Emphasis limiter (hardness 0 to 9; its page puts most music at -9 to -12 LUFS), FL Cloud
  mastering with a reference mode. Ableton: no guide of its own found; forum practice is to compare at matched loudness.

### Microtuning
- Ableton loads Scala and .ascl tunings (`A12`using-tuning-systems/); Logic has a tuning table and Hermode for its own instruments
  (`L`tuning-project-settings-lgcp452f2693/mac); FL has no project tuning (forum). We are ahead here, and need it.

### Stems and audio to MIDI
- Logic: six stems plus kick, snare, toms, hats, cymbals (`L`extract-vocal-instrumental-stems-stem-lgcp61bae908/mac); Create MIDI Track from
  Flex Pitch (one voice only). Ableton: four stems and Convert Harmony, Melody, Drums (`A12`converting-audio-to-midi/). FL: four or six stems,
  "Remix a song" splits and reads the tempo (`F`playlist_stemseparation.htm); the tempo can be wrong.
- **Drums by piece** (kick, snare, hats) is something Logic has and we do not; with always-new drums it matters little.

### Session players and other AI helpers
- Logic Drummer, Bass, Keyboard and Synth Player follow a chord track with Complexity and Intensity sliders; **Chord ID** fills that track
  from audio (`L`chords-and-session-players-lgcp70dd5af3/mac). FL: Loop Starter, Gopher. Ableton: rule and chance generators only.
- Why: a backing that follows the song's harmony. The lesson for us: the producer asks for a part by chords, complexity and intensity, which
  `chords_clip` and `bass_follow` do for the first of the three.

## Remix habits the guides agree on
1. Split into stems, find the tempo and key, check both by ear before building on them (FL "Remix a song"; Ableton blog, Side Brain:
   https://www.ableton.com/en/blog/a-step-by-step-guide-to-remixing-a-track/ , opened only as search text).
2. Warp the whole voice first and line its start up with bar 1 (https://www.musicradar.com/tuition/tech/how-to-warp-acapellas-in-ableton-live-631566).
3. Chop the voice into a hook; keep the long phrases whole in the verses.
4. New bass and drums underneath, ducked from the new kick; build with filter, snare roll and riser; one beat of nothing; drop.
