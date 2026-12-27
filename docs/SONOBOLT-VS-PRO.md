# Sonobolt against rekordbox, Serato DJ Pro and VirtualDJ, function by function (DJAI-575, 576)

27 December 2026. One row per function of the three programs that matters to a DJ, with what our booth does about it.

**How it was read:** rekordbox 7.2.8 from its instruction manual (printed page numbers); VirtualDJ from its online manual;
Serato from serato.com product pages only. Serato's help refused automated reading, so most of its cells say "not read".
Effect names were also taken from the README files of two open projects (Backspn, openDJ); no code of any program was read.
The three programs were **not run**.

**What a verdict means:** "equal" or "better" only where a test or a render of our code showed the same musical result, on
**synthetic audio**; nothing was listened to, and no quality was compared with the three programs. "worse": we do part of
it, or only a measured stand-in. "left out": hardware set-up, accounts, shops, broadcast.

## Counts

260 functions: **better** 1, **equal** 144, **worse** 54, **missing** 49, **left out** 12.

## Work list: every missing and worse function

Ordered by musical use for a competition mix and scratching. **Build order** (the coordinator's): effects by family first,
then the rest from the top. New effects go in new modules (one file a family); each needs a small hook in `booth/engine.py`
and `booth/score.py`, which the booth session owns (also `rehearse`, shots, nudge, ducking): agree before touching them.

### 1. Effects, family by family (34)

| Function | Verdict | Use | What to build |
|---|---|---|---|
| delay: dub echo (filtered, saturated repeats) | worse | high | fx_delay.py: feedback-path lp/hp/drive as moves (S) |
| delay: pitch echo / rising echo | missing | high | fx_delay.py: per-repeat pitch step and rising feedback (M) |
| delay: tape delay (pitch slides with the time, warm) | missing | medium | fx_delay.py: gliding delay time + saturation (M) |
| delay: reverse delay / reverse grain | missing | medium | fx_delay.py: reversed repeats per beat slice (S) |
| delay: multi tap, ramp and beat delay | missing | low | fx_delay.py: tap list and echo_beats as a move (M) |
| reverb: reverb (size, damping) | worse | high | reverb: size over time, pre-delay (fx_reverb.py, S) |
| reverb: SPACE colour (knob sets reverb and its tone) | worse | medium | fx_reverb.py: hp/lp on the return as moves (S) |
| reverb: reverb drop / release reverb | worse | medium | fx_macro.py: named drop = build + cut + tail (S) |
| reverb: plate, spring, inverse, pitch (shimmer), gated | missing | low | fx_reverb.py: types (M) |
| modifier: beats, depth and parameter per effect, moving over time | worse | high | fx_chain.py: any effect parameter as a move (M) |
| modifier: effects on the sampler | worse | high | sampler.py: shots on a bus with the deck's controls (S) |
| modifier: filter and decay on an effect | worse | medium | fx_chain.py: return hp/lp (S) |
| modifier: chaining (units, slots, order) | worse | medium | fx_chain.py: ordered insert list, send pre/post (M) |
| modifier: effects on the master | worse | medium | fx_chain.py: chops/stops on master (M) |
| modifier: effects on the mic | missing | low | see microphone row |
| modifier: external VST effects | missing | low | fx_chain.py: VST host insert (L) |
| filter: noise (white noise swept by the knob) | worse | high | fx_filter.py: noise layer with level and hp/lp moves (S) |
| filter: SWEEP (pad / sweep FX) | missing | medium | fx_filter.py: notch/band sweep and endless sweep (M) |
| filter: formant, peak and drive filter | missing | low | fx_filter.py (M) |
| pitch/time: vinyl brake (platter stop) | worse | high | score.py STOP_BEATS 1/16-32; curve choice (S) |
| pitch/time: PITCH effect, swept while playing | worse | high | fx_pitch.py: key as a move (M) |
| pitch/time: Roll Out | missing | medium | fx_pitch.py, after reading what it does (S) |
| pitch/time: half time / stretch / retro stretch | worse | medium | fx_pitch.py: stretch effect over a range (M) |
| macro: MERGE FX / build-up + drop sample | worse | high | fx_macro.py: one {merge} entry expanding to build/release/drop (M) |
| macro: Mix FX tied to the crossfader | worse | medium | fx_macro.py: {transition: kind} (S) |
| macro: Tunnel, Zap, Grain Sweep, Bass Machine, Dark, Flight etc. | missing | low | fx_macro.py: named chains (M) |
| slicing: loop roll / slip loop / beat loop roll | worse | high | score.py limits: slice from 1/32, list of rolls (S) |
| slicing: gater / trans / cut / beat chopper | worse | high | gater: several gates a play, shaped edges (fx_slice.py, S) |
| slicing: FlippinDouble, Overloop | missing | low | find the behaviour first, then fx_slice.py (S) |
| modulation: flanger/phaser hold and pulse, barber pole, Shepard | missing | low | fx_mod.py (M) |
| modulation: chorus | missing | low | fx_mod.py (S) |
| modulation: ring modulator | missing | low | fx_mod.py (S) |
| distortion: distortion / drive | worse | medium | drive: types and a band (fx_dist.py, S) |
| distortion: lo-fi (vinyl, cassette wow/flutter/hiss) and tape/warm saturation | missing | low | fx_dist.py (M) |

### 2. Everything else, high use first (69)

| Function | Verdict | Use | What to build |
|---|---|---|---|
| Sample scratch / Scratch bank (scratch a sample from another source) | worse | high | S: lean/booth/bank.py, any audio file as a named scratch source |
| Effects on the scratched deck only (echo, filter, reverb) | missing | high | S/M: "moves" (hp, lp, echo, reverb) on a scratch track in engine._scratch |
| stems: separation into parts | worse | high | stems: drum split into kick/snare/hats (L) |
| stems: drum swap / StemSwap / drum capture | worse | high | sampler.py: loop files as sources (M) |
| mixer: cue mix / headphone pre-listen | worse | high | dj.py/run.py: preview request returning measurements of chosen bars and decks (M) |
| sampler: own sample files, banks, factory sounds | missing | high | sampler.py: sample folder + named banks (M) |
| sampler: load a sample to a deck / scratch sample | worse | high | sampler.py: sample files usable as scratch source (S) |
| sampler: drum machine under a mix (kits, step patterns, duck) | worse | high | drummachine.py: kits + step patterns + duck, one {drums} entry (M) |
| Flexible / multi-anchor grid editing (by hand) | missing | high | M: anchors [[time, bar]] fed to remake, lean/booth/grid.py |
| Finding which songs mash together | worse | high | New module booth/pairs.py: for every pair, key move, tempo ratio, sung bars vs voice-free bars by section; add to dj.songs_text (M) |
| Smart choice of mix point (outro into intro) | worse | high | booth/mixpoints.py: per song list mix-in and mix-out bars (voice-free, drum state, phrase edge) and print in sounds.text (M) |
| Try a transition privately before it goes out (sandbox / preview mix) | worse | high | booth/listen.py: render the transition bars and send them to an audio model (lean/ears or listener), answer in next_question (L) |
| Phrase analysis (sections of a song) | worse | high | booth/phrases.py: audio-based phrase edges every 8/16 bars for any song, incl. instrumentals (M) |
| BPM and beat-grid analysis | worse | high | Measure booth grids against a labelled set (M) |
| Key analysis and display | worse | high | Key accuracy measurement; manual key override in song.json (S) |
| Waveform analysis / looking at the waveform | worse | high | booth/zoom.py: beat/16th table of any bar range, asked for in his answer (M) |
| Track suggestion / related tracks, ranked, own criteria | worse | high | booth/suggest.py: ranked next songs (key, tempo, energy, genre, sung-ness) printed per song in songs_text (M) |
| Song identity and tags: read title, artist, genre | missing | high | booth/tags.py: keep title, artist, genre, year in song.json, show in rows (S) |
| Preview a song before choosing (pre-listen) | missing | high | booth/listen.py as above: audio model describes a chosen stretch (M) |
| Import files and folders, batch analysis | worse | high | booth/intake.py: folder in, separate, deck.make each, report (M) |
| Crossfader curve / half-open fader while scratching | missing | medium | S: fader points with gain in turntable.py |
| Scratch reaching far along the record | worse | medium | S: size the window from the moves |
| Very short or very long brake | worse | medium | S: widen STOP_BEATS with a test |
| Hot cue: store, name, colour, delete | missing | medium | S: marks.py (as above) |
| stems: drum release FX | worse | medium | longer and shorter brake per stem (score.py STOP_BEATS, S) |
| sampler: loop recorder (record the mix, overdub) | missing | medium | resample.py: render bars, use as a source with layers (M) |
| His own saved cues with comments, kept with the song | missing | medium | booth/notes.py: song folder notes.json {bar, name, comment} read into sounds.text, written from his answer (S) |
| Cue sheet of the mix | worse | medium | cue_sheet with title/artist from tags (S) |
| Each deck at its own tempo (sync off, free tempo) | missing | medium | M: play "speed" free of the mix tempo, new lean/booth/freedeck.py |
| Key lock on drums | worse | medium | M: play "lock_drums": true, Rubber Band crisp on drums; listen for hit damage |
| Pitch bend / nudge (temporary push, CD-mode jog) | worse | medium | S/M: play "bend": [[mix bar, %]] added to the source map in engine._cut |
| Type a BPM / widen or narrow grid spacing | worse | medium | S: fix(bpm=...) in a new lean/booth/grid.py (re-run remake) |
| Saved loop: store and name on the track | missing | medium | S: lean/booth/marks.py, named cues and loops per song |
| mixer: microphone input, mic EQ and feedback reducer | missing | medium | sampler.py: external audio file as a source with level/EQ (M) |
| Automatic mix of a playlist, unattended | worse | medium | New booth/automix.py: ordered list + style in, score out by rules, then run (M) |
| Correcting the grid | worse | medium | deck.fix --bpm; let dj answer carry a 'fix' request (S) |
| Suggestions by sound, mood, era, label (Radar) | missing | medium | Embedding similarity over song folders (M) |
| Linked / matching tracks (remember pairs that work) | missing | medium | booth/notes.py pairs.json written from accepted mixes, read by suggest (S) |
| Playlists and folders | missing | medium | booth/crates.py: crates.json of numbers; library.rows(crate) (S) |
| Smart lists / intelligent playlists | missing | medium | crates.py rule filter over library rows (S) |
| Text search of the library | worse | medium | Tags into library rows (below) and a search command (S) |
| Filters by BPM, key, rating, colour, genre, date | worse | medium | Add genre/year/rating to rows; filter command (S) |
| Comments, ratings, colours, My Tags, energy marks | missing | medium | booth/notes.py per song: rating, tags, comment, energy 1-10, shown in rows (S) |
| Play history and played marks | missing | medium | booth/history.py appending each finished score's songs; 'last used' in rows (S) |
| Missing or broken files | worse | medium | library.rows skips and names broken folders (S) |
| Set builder: plan a set from crates with energy, BPM and key rules (openDJ name) | worse | medium | booth/plan.py: order + energy curve proposal (M; lean/setplan.py has parts, not reachable as a set tool) |
| Lyrics editing, censoring, word search / word play | worse | medium | booth/words.py: find word/rhyme across songs with exact times, fix a word (S) |
| Tracklist / history export (txt, csv, m3u8, xml) | missing | medium | booth/tracklist.py from score + tags (S) |
| Memory cue: store and comment; convert to hot cues | missing | low | S: marks.py |
| sampler: slot gain, sampler master volume, cue | worse | low | sampler.py: sampler bus (S) |
| sampler: OSC sampler (oscillator / siren sounds) | missing | low | sampler.py: oscillator source (S) |
| sampler: metronome | missing | low | drummachine.py: click pattern (S) |
| Scratch list / tag list / prepare queue | missing | low | One more list in crates.py (S) |
| Import other DJ libraries, playlists, cues | missing | low | M3U and rekordbox xml reader into crates (M) |
| WIDE tempo range (to stop, to double speed) | worse | low | S/M: widen WIDE_STRETCH in score.py after a stretch test |
| Tap tempo for grid | missing | low | S: covered by the BPM field above |
| Keep a song's own tempo changes (not flattened) | worse | low | M: option to keep the original map in deck.make |
| Analysis lock (protect a corrected grid) | missing | low | S: lock flag honoured by deck.make |
| Preset censor regions stored on a track / auto censor | worse | low | S: censor list in the song folder |
| Smallest and largest loop size | worse | low | S: lower MIN_LOOP after a click test |
| Fade keeping the whole track | worse | low | a negative song bar (score.py, S) |
| Editing phrases by hand | missing | low | booth/sections.py fix command like deck.fix (S) |
| What other DJs play next | missing | low | Public set-list data, if the owner allows a source (L) |
| Sorting and columns | worse | low | sort argument in library.text (S) |
| Editing tags, artwork, batch edit | missing | low | tags.py set command (S) |
| Duplicate files | missing | low | Audio fingerprint/tag check at import (S) |
| Library backup and restore | missing | low | Zip of metadata files (S) |
| Prep stages and library health (openDJ names) | missing | low | intake.py readiness report (S) |
| Split recording per track, tag the recording | missing | low | Split at cue times and write tags (S) |

## Decks, tempo, key, scratch, loops, cues, pads

| Function | rekordbox (page) | Serato | VirtualDJ (page) | Ours: what the agent writes; proof | Verdict: reason |
|---|---|---|---|---|---|
| Play, pause, stop, resume | Play/pause (p150) | not shown in what was read | Play, pause, stop, pause_stop (Basic controls; verbs) | play "at" + "bars"; resume = next play with "from"; "stops" for silence. base:test_a_song_left_alone_is_its_own_mix; A/p censor resume (rel err 0) | equal: starts, ends and resumes on written places |
| Set cue / back cue (return to cue) | CUE, back cue (p155) | not shown in what was read | Cue Standard (Basic controls) | play again with the same "from". A/p hotcue and stutter renders | equal: returns sample-exact to the place |
| Cue preview / cue-point sampler (hold to hear, release) | p155 | not shown in what was read | CUE preview while held; Cue Hold-to-play (Basic controls) | a play only as long as the hold. A/p stutter renders | equal: any hold length |
| Play-stutter / cue stutter | not shown in what was read | not shown in what was read | Play-Stutter (Basic controls) | consecutive 0.25-bar plays with the same "from". A/p stutter0-3 (rel err 0) | equal: retrigger is exact |
| Cue inverted and other cue button modes | not shown in what was read | not shown in what was read | Cue Inverted, cueMode (Basic controls; verbs) | the result is any start/stop timing, written directly. A/p | equal: button feel only; same audio |
| Auto cue at first sound | Auto Cue level (p234) | not shown in what was read | autoCue (options) | section and cue list in the song text. sounds:test_cue_points_say_where_sections_drops_and_the_voice_are | equal: agent gets start places |
| Needle search (jump anywhere by waveform) | click full waveform (p125) | not shown in what was read | song_pos, goto (verbs) | "from": any song bar, fractional. A/p hotcue2 (from 2.375, backwards) | equal: sample-exact |
| Needle lock / eject lock / load lock | p233 | not shown in what was read | not shown in what was read | n/a | left out: hardware safety setting |
| Instant doubles / clone deck | p163 | Instant Doubles named in 5.2.0 notes | clone_deck; STOP/CLONE (Basic controls) | second play of the same song at the same place. A/r six identical decks sum (err 2e-7) | equal: same position by writing it |
| Number of decks | 4 decks (p123, p146) | up to 4 on supported hardware | swap/clone/dual-deck verbs; limit not read | any number of overlapping plays. A/r renders six at once | equal: six rendered; no four-deck limit |
| Tempo change (pitch slider) | +/- and BPM entry (p115, p150) | tempo control (Pitch 'n Time DJ page) | pitch slider (Basic controls) | score "tempo": [[bar,BPM]]. ctl:test_a_song_in_half_or_double_time..., ctl:test_the_hits_follow_the_mix_tempo_through_jumps_and_glides | equal: whole-mix tempo, hits stay on beats |
| Fine tempo steps | 0.02% at ±6, 0.04% at ±10/16, 0.5% WIDE (p150) | not shown in what was read | not shown in what was read | BPM is any decimal. ctl:test_under_two_percent_the_pitch_follows_the_tempo_as_on_a_deck | equal: no step size |
| Tempo ramp / gradual tempo reset | tempo reset (p150) | not shown in what was read | pitch_reset at a set speed; auto BPM transition (verbs, options) | two tempo points make the glide. ctl:test_the_hits_follow_the_mix_tempo_through_jumps_and_glides | equal |
| Tempo range ±6/±10/±16 | [Tempo Range] (p150) | not shown in what was read | pitchRange, any % (verbs) | deck speed 0.84-1.16 by default. base:test_a_song_far_from_the_tempo_is_refused...; up:test_wide_lifts_the_key_and_tempo_limits_and_says_so | equal: these ranges are covered |
| WIDE tempo range (to stop, to double speed) | WIDE; -100% stops (p150) | not shown in what was read | pitch_range accepts other values (verbs) | "wide": true gives 0.5-1.5 only; A/p: 180 BPM mix with 120 song refused | worse: below 0.5x and above 1.5x cannot be held |
| Each deck at its own tempo (sync off, free tempo) | tempo is per deck (p115, p150) | not shown in what was read | per-deck pitch (Basic controls) | every play follows the one mix tempo; "time" only 0.5/1/2 (A/p: 1.5 refused). Only "shots" run at own speed, 16 beats at most | missing: no polytempo or deliberate drift |
| Key lock / master tempo (voice, bass, melody) | [MT] (p115, p150) | Pitch 'n Time DJ (expansions) | key_lock / master_tempo (verbs) | automatic over 2%. ctl:test_the_other_parts_stay_with_the_drums_when_key_or_tempo_moves; up:test_a_bass_note_keeps_its_pitch_when_stretched_or_moved_in_key | equal: pitch held on test tones (quality not compared by ear) |
| Key lock on drums | MT covers the whole track (p150) | whole track (expansions) | whole track (verbs) | drums always run as a record: pitch moves with tempo (engine.py note) | worse: 6% tempo moves drum pitch one semitone; no switch |
| Key lock off (vinyl pitch follows tempo) | MT off (p150) | not shown in what was read | key_lock off (verbs) | at 2% or less automatic (ctl:test_under_two_percent...); above that "key": 12*log2(speed). A/p: 1000 Hz -> 1060 Hz at 1.06x | equal: written by hand, limit ±3 semitones (12 with wide) |
| Pitch bend / nudge (temporary push, CD-mode jog) | pitch bend buttons, jog (p115, p126) | not shown in what was read | Pitch Bend +/-, CD mode, nudge (Basic controls; verbs) | "nudge_ms" up to 100 ms on a whole play; combined: test_nudge_moves_the_whole_play_by_its_milliseconds_with_a_loop_and_a_brake | worse: a fixed offset for the play, no momentary push |
| Manual beat alignment offset | jog / pitch bend (p115) | not shown in what was read | nudge ms (verbs) | fractional "from" or "at" places a deck any amount early or late. A/p hotcue2 | equal: exact static offset |
| Beat sync (tempo and phase) | BEAT SYNC (p116, p162) | Sync (pricing page) | SYNC, play_sync (Basic controls; verbs) | every play is locked. base:test_a_song_at_another_tempo_lands_on_the_beats_of_the_mix | equal: within 12 ms on every tested beat |
| BPM sync without phase | BPM SYNC type (p234) | Simple and Smart Sync (pricing page) | match_bpm (verbs) | synced deck plus fractional offset in "from". base sync test; A/p hotcue2 | equal |
| Sync master choice / hand over master | [MASTER] (p162) | not shown in what was read | syncs to the other deck (Basic controls) | the "tempo" list is the master; it may move to either song's BPM. ctl:test_the_hits_follow_the_mix_tempo... | equal |
| Half / double sync (sync rate) | x1/x2/x1/2 (p163); p234 | not shown in what was read | not shown in what was read | "time": 0.5, 1 or 2. ctl:test_a_song_in_half_or_double_time_lands_on_the_mix_beats | equal |
| Phrase / bar sync (downbeat to downbeat) | not shown in what was read | not shown in what was read | phrase_sync, goto_bar (verbs) | "from" bar meets "at" bar. base:test_a_part_goes_off_and_comes_back_on_its_beat; A/p | equal: exact bar and phrase placement |
| Stay synced while scratching (beatlock) / resync after jump | quantize + sync (p154) | not shown in what was read | Beat Lock (Scratch mixer); smart_cue (verbs) | scratch on mix beats, deck runs on underneath. A/p slipscratch resume (err 0) | equal: cannot drift |
| Stabilise a drifting (fluid) track for mixing | Dynamic analysis (p91, p230) | Lucid Beatgrids move with the music (Pro page) | bpm_stabilizer, autoBpmStabilizer (verbs, options) | deck.make remakes the song to one tempo. ot:test_drifting_tempo_is_flattened_and_swing_is_kept, ot:test_large_drift_keeps_pitch... | equal: on synthetic drift; real songs not re-measured here |
| Ableton Link / external tempo sync | p149 | not shown in what was read | not shown in what was read | n/a | left out: network set-up |
| Automatic BPM and beat grid | analysis (p151, p230) | Lucid Beatgrids (Pro page) | CBG analysis (BPM editor) | deck.make. run:test_a_song_folder_loads_with_its_grid...; ot:test_straight_song_gets_one_ratio_and_a_whole_bpm | equal: tempo and grid found (accuracy not compared) |
| Move grid by milliseconds | 1/3 ms steps (p135) | not shown in what was read | drag anchor (BPM editor) | deck fix --shift-ms. up:test_bar_1_moves_by_milliseconds_too | equal: any amount |
| Set downbeat / move bar 1 by beats | set 1.1 Bars (p135, p152) | not shown in what was read | Downbeat buttons (BPM editor) | deck fix --shift-beats. up:test_a_wrong_grid_is_put_right_in_one_step... | equal |
| Halve / double grid BPM | p135 | not shown in what was read | /2 x2 (BPM editor) | deck fix --tempo half/double. same up test | equal |
| Type a BPM / widen or narrow grid spacing | BPM entry, ±1/3 ms (p135) | BPM edit in library (release notes) | BPM value, drag 2nd beat (BPM editor) | deck.fix has no BPM field. deck.make(beats=...) takes own beats; setting a BPM that way not tested | worse: no one-step BPM correction |
| Tap tempo for grid | [TAP] (p135) | not shown in what was read | Tap (BPM editor) | agent cannot tap; only deck.make(beats=...) | missing: needed only when the tracker is wrong; typed BPM covers it |
| Flexible / multi-anchor grid editing (by hand) | Dynamic mode; re-set grid from a position (p135-136, p152) | Flexible Beatgrid, Warp Markers (5.2.0 notes) | Fluid mode, add/move/delete anchors, add/delete beat (BPM editor) | one_tempo warps automatically; no anchor can be placed by hand | missing: a wrong automatic warp cannot be repaired |
| Keep a song's own tempo changes (not flattened) | dynamic grid follows them (p230) | Flexible Beatgrid (release notes) | Fluid grid (BPM editor) | song is flattened; the mix "tempo" list must be written to restore them | worse: original rubato/tempo changes are not kept |
| Metronome / hear the grid | p135-136 | not shown in what was read | Metronome (BPM editor) | "shots": a kick on chosen bars over the song. up:test_a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on | equal: audible click; agent itself cannot hear it (check.py measures grid) |
| Grid edit undo / redo | p135 | not shown in what was read | UNDO (BPM editor) | the opposite fix puts it back. up:test_a_wrong_grid_is_put_right... | equal |
| Analysis lock (protect a corrected grid) | p153 | not shown in what was read | not shown in what was read | deck.make rewrites song.json; no lock | missing: re-adding a song drops the grid fix |
| Quantize (snap cues, loops, jumps to beat) | [Q], 1/16 to 1 beat (p154, p238) | Quantize (pricing page) | quantize loop / cue, globalQuantize (Loops; options) | the score holds exact beat places. base:test_a_part_goes_off...; A/p | equal: always exact; off-grid also writable |
| Key shift in semitones, -12 to +12 | semitone up/down, KEY SHIFT (p164-165) | Pitch 'n Time DJ (expansions) | key -12..+12 (verbs) | "key": n with "wide": true beyond 3. ctl:test_key_moves_the_pitch_and_not_the_drums; up:test_wide...; A/r +7, -5 | equal: drums stay put; large moves not judged by ear |
| Fractional (fine) key shift | not shown in what was read | not shown in what was read | key_smooth (verbs) | "key": 1.0087 accepted. A/p vinyl-pitch render (1060 Hz) | equal |
| Key sync / key match | KEY SYNC (p164) | key sync (expansions) | Auto Key Match, match_key (Basic controls; verbs) | song text suggests the "key" move. up:test_the_sheet_says_which_key_move_makes_two_songs_go_together | equal: suggestion within ±3; rests on estimated keys |
| Key reset | KEY RESET (p126) | not shown in what was read | key_match_button reset (verbs) | leave "key" out. ctl:test_key_moves... | equal |
| Keyboard / Pitch Play / Keycue (play a cue at chosen pitches) | KEYBOARD mode (p165) | Pitch Play pad mode (expansions) | Keycue pads (Pads) | short plays of one cue, each with "key". A/r: 0/+3/+7/-5 on one-beat hits | equal: within 15 cents on one-beat test tones |
| Free jog / record hand (any scratch motion) | jog, vinyl mode (p125, p161) | scratching with Slip and DVS (pricing page) | Jog vinyl mode, scratch (Basic controls; verbs) | "scratches": moves in ms of record with shape, 16th or finer. tt:test_a_written_bar_is_exactly_one_bar_and_every_note_and_fader_is_on_time | equal: notes within 5 ms; a turntable sound is not judged by ear |
| Fader cuts while scratching | mixer crossfader (p141) | not shown in what was read | crossfader (Scratch mixer) | "fader": [[open, close]] in beats. same tt test | equal: cuts within 2 ms |
| Built-in scratch patterns / scratch pads | not shown in what was read | not shown in what was read | Scratch pad page, automated (Pads) | "spec": {"pattern": name}: 21 names. A/p renders all; A/q spin_back with sound; tt:test_the_existing_patterns_play_through_the_same_door (4 of them) | equal: baby, chirp, transformer, tear, flare, orbit, crab and more |
| Make and edit a scratch routine (Scratch DNA) | not shown in what was read | not shown in what was read | DNA Scratch Editor | agent writes moves and fader itself; keeps it in the score. tt:test_a_written_bar... | equal: finer than letter lengths and beat grid |
| Scratch over the running track, or cut it | slip scratch (p161) | not shown in what was read | 'Over' option (Pads) | scratch adds on top; the deck's "level" move cuts it. A/p slipscratch | equal |
| Slip scratch (track runs on underneath) | p161 | Slip Mode (pricing page) | SLIP (Basic controls) | deck keeps mix time under the scratch. A/p slipscratch resume (err 0) | equal |
| Mute reverse / smart scratch (backward silent) | not shown in what was read | not shown in what was read | MUTE REVERSE (Scratch mixer); smartScratch (options) | fader opened on forward moves only. tt:test_a_written_bar... (fader on time) | equal: by fader writing |
| Scratch one stem while the rest plays | STEMS (p207) | not shown in what was read | stems_split, unlink (verbs) | scratch "part": voice/drums/bass/melody; deck part level off. ctl:test_a_scratch_in_the_mix_keeps_its_note_on_the_beat; A/p | equal |
| Sample scratch / Scratch bank (scratch a sample from another source) | SAMPLE SCRATCH (p206) | Sampler, 32 slots (pricing page) | Scratchbank pads and editor (Pads; Scratch bank editor) | any loaded song, part and "cue_bar". ctl:test_a_scratch_in_the_mix... | worse: no bank of loose samples (ahh, fresh) that are not full songs |
| Effects on the scratched deck only (echo, filter, reverb) | FX assigned per deck (p137) | FX (Pro page) | per-deck effects (Advanced controls) | a scratch takes only "level"; master echo hits the whole mix | missing: no echo-out or filtered scratch |
| Crossfader curve / half-open fader while scratching | CROSSFADER Curve (p235) | not shown in what was read | crossfader_curve (verbs) | fader is open or shut with a fixed 2 ms ramp | missing: no soft curve or volume swell inside a scratch |
| Scratch reaching far along the record | whole track (p161) | not shown in what was read | whole track (jog) | engine._scratch loads 1 s before and 4 s after "cue_bar" only (code) | worse: longer pulls or runs meet silence |
| Crossfader hamster / reverse | not shown in what was read | not shown in what was read | crossfader_hamster (verbs) | n/a | left out: hand/hardware orientation |
| DVS: timecode vinyl/CD control | DVS (p125, p242) | Serato DVS (expansions) | Timecode (audio setup) | records and hands are replaced by written "moves" (row Free jog) | left out: hardware set-up; the musical result is the Free jog row |
| DVS modes: absolute / relative / smart, needle drop | DVS guide, not read | not shown in what was read | Timecode modes | jump = any "from" (A/p) | left out: turntable set-up |
| Jog feel: sensitivity, touch, motor wheel | p234 | not shown in what was read | jogSensitivity, motorwheel (options; verbs) | n/a | left out: hardware set-up |
| Brake / vinyl stop (normal lengths) | Vinyl Speed Adjust brake (p234); V.BRAKE (p204) | Braker FX (expansions) | rampStopTime, brakespeed (options; verbs) | "brake": {"at","beats"}. up:test_a_brake_or_spinback_takes_the_whole_deck_and_then_it_is_silent | equal |
| Very short or very long brake | V.BRAKE 1/16 to 32 beats (p204) | not shown in what was read | brake speed, any (verbs) | 0.5 to 8 beats only; one brake a play (score.py) | worse: no 1/16-1/4 beat brake, no 16-32 beat brake |
| Brake on one part only (instrumental braker) | DRUM RELEASE FX on the drums stem (p213) | instrumental braker (pricing page) | not shown in what was read | two plays of the song: one carries the braked part, one the rest. A/r: melody stops, drums go on | equal |
| Spin-up (motor start) | Release/Start speed (p234) | not shown in what was read | rampStartTime, startupspeed (options; verbs) | "spinup": {"beats"}. up:test_a_spin_up_starts_from_standstill_and_lands_on_the_grid | equal: 0.5-8 beats, lands on grid |
| Backspin / spinback | not shown in what was read | not shown in what was read | backspin with length (verbs) | "spinback": {"at","beats","speed"} or scratch pattern spin_back. up:test_a_brake_or_spinback..., up:test_a_spinback_takes_the_speed_written | equal: 0.5-8 beats, speed 1-8 |
| Slip mode in general (hot cue, pause, loop) | [SLIP] (p161-162) | Slip Mode (pricing page) | SLIP / slip (Basic controls; verbs) | write the detour, then resume at "from" = where it would be. A/p censor and slicer resume (err 0) | equal: agent does the arithmetic; exact |
| Slip release delay | not shown in what was read | Slip Release setting (release notes) | slip_release 1bt (verbs) | resume play written on any later beat. A/p | equal |
| Reverse playback | REVERSE (p161, p165) | not shown in what was read | reverse (verbs) | "reverse": true. ctl:test_reverse_plays_the_same_frames_backwards; up reversed-pass test | equal |
| Censor / slip reverse (dump) | slip reverse (p161); REV ROLL censor (p204) | censor via Serato Flip (expansions) | dump (verbs) | three plays: normal, reversed slice, resume. A/p: reversed corr 1.000, resume err 0 | equal |
| Censor with trans / echo / brake | ACTIVE CENSOR effects (p204) | not shown in what was read | lyricsCensorAudio (options) | "gate", "echo" move or "brake" on the section, then resume. up:test_a_gate_opens_and_shuts_as_written; ctl:test_the_echo_comes_back_on_its_beats_and_dies_away; up brake test | equal: each effect written at the word |
| Preset censor regions stored on a track / auto censor | ACTIVE CENSOR sections (p203-205) | not shown in what was read | word-list auto censor from lyrics (options) | agent writes it per mix from the heard words; nothing stored per song | worse: not remembered between scores |
| Auto beat loop (set length in beats) | p97, p157 | Cue Loops; loops (pricing page) | auto loop (Loops) | "loop": bars. base:test_a_loop_repeats_the_same_beats_without_a_click; ctl:test_a_loop_repeats_its_bars_down_to_a_sixteenth | equal |
| Manual loop in/out (any length, off-beat) | p157-158 | not shown in what was read | Loop IN/OUT (Loops) | "from" = in, "loop" = length. A/p manual loop 3/16 bar, 4th pass (err 0) | equal |
| Smallest and largest loop size | 1/64 to 512 beats (p97) | not shown in what was read | 1/32 to 128 beats pads (Pads) | 1/32 beat to the play length. up:test_a_loop_of_a_32nd_of_a_beat...; A/p 1/64 beat refused | worse: rekordbox goes to 1/64 |
| Loop halve / double | p97 | not shown in what was read | halve/double arrows (Loops) | consecutive plays with loop 0.25, 0.125, 0.0625. A/p half, quarter (err 0) | equal: build-ups writable |
| Loop move | beat < > moves the loop (p87, p130) | not shown in what was read | loop_move, Loops Adjust (Loops) | next play with a later "from". A/p moved loop | equal |
| Loop in/out fine adjust | IN/OUT adjust (p205 censor); loop adjust not shown | not shown in what was read | Loop IN/OUT adjust, jog (Loops) | any fractional "from"/"loop". A/p manual loop | equal |
| Loop back mode (loop what was just heard) | not shown in what was read | not shown in what was read | Loop Back (Loops) | "from" = here minus the loop length. A/p loop renders | equal |
| Smart loop (auto-correct to seamless) | not shown in what was read | not shown in what was read | Smart Loop (Loops) | loop is exact on the grid with 4 ms crossover. ctl:test_a_loop_cut_does_not_click | equal |
| Loop exit / reloop | EXIT/RELOOP (p96, p158) | not shown in what was read | reloop_exit (verbs) | end the looped play; a later play with the same from/loop. A/p (loops then other material) | equal |
| Loop roll (slip loop) | slicer/PAD roll; slip auto loop (p161) | Slip Roll Beat FX named (release notes) | Loop Roll pads and mode (Pads; Loops) | "roll": {"at","beats","slice"}. up:test_a_roll_repeats_its_slice_and_the_song_then_is_where_it_would_have_been | equal: slice 1/8-2 beats, up to 16; shorter via loop plus resume (A/p) |
| Saved loop: call | memory loop, hot loop (p158-160) | saved loops (pricing page) | Saved Loops (Pads; POI editor) | "from" + "loop" with the noted numbers. A/p loop renders | equal |
| Saved loop: store and name on the track | 10 memory loops (p97, p158) | saved loops, Pro (pricing page) | POI editor | no store in the song folder; only the score holds it | missing |
| Active loop (engages when playback reaches it) | p159 | not shown in what was read | auto-trigger saved loop (POI editor) | split the play at that bar and loop the second. A/p | equal: per score, not stored |
| Export loop / capture loop or slice to sampler | WAV export (p97); CAPTURE (p200-202) | not shown in what was read | loop record (Loops) | "shots" cut any piece of any song. up:test_a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on | equal: capture and replay; no separate WAV file needed |
| Cue loop (hot cue that loops, hold or toggle) | HOT CUE LOOP (p127, p160) | Cue Loops, 4 Lite / 8 Pro (pricing page) | CueLoop pads (Pads) | play "from" the cue with "loop". A/p loop renders | equal |
| Hot cue: jump and play | HOT CUE (p127, p160) | cue points (pricing page) | Hot Cues pads (Pads) | play "from" the place. A/p hotcue1/2 (err 0) | equal: unlimited places |
| Hot cue: store, name, colour, delete | 16 per track (p160) | 8, named and coloured (pricing page) | unlimited, colour (Pads; POI editor) | the song text lists measured cues; the agent cannot save its own | missing: favourite spots are not remembered |
| Gate hot cue (plays while held) | GATE playback (p99, p234) | not shown in what was read | hotcueMode stutter (Pads) | short play of the held length. A/p stutter | equal |
| Hot cue bank across tracks | p100-101 | not shown in what was read | not shown in what was read | a score draws from any song at any place. A/p | equal |
| Memory cue: call | 10 memory cues (p155-156) | not shown in what was read | not shown in what was read | play "from" the place. A/p | equal |
| Memory cue: store and comment; convert to hot cues | p134, p156, p161 | not shown in what was read | remix points (Pads) | no store | missing |
| Automatic cue points by phrase (intelligent cue / remix points) | p41-42 | not shown in what was read | Remix Points, automix points (Pads; POI editor) | section and cue list in the song text. sounds:test_cue_points_say_where_sections... | equal: places given; not compared for accuracy |
| Action points (run a command at a song position) | not shown in what was read | not shown in what was read | Actions (POI editor) | moves, scratches, effects written at the bar. ctl:test_every_effect_is_there_and_ends_or_starts_on_its_beat | equal: by mix bar |
| Beat jump forward/back (1/8 to 128 beats and fine) | FINE 5 ms to 128 (p163-164) | Beat Jump (pricing page) | beatjump (Pads; verbs) | next play with "from" moved by the jump. A/p beatjump (err 0) | equal: any size |
| Loop jump (beat jump while looping) | p130 | not shown in what was read | loop_move (verbs) | as Loop move. A/p moved loop | equal |
| Beat juggle (two copies, alternate jumps) | instant doubles (p163) | Instant Doubles (release notes) | beat_juggle, clone_deck (verbs) | two plays of one song with offset "from". A/p slicer/stutter; A/r doubles | equal |
| Slicer: 8 slices, re-order by pads | SLICER (p129, p197-198) | Slicer, 8 slices (pricing page) | Slicer pads (Pads) | eight 1/8-bar (or any) plays in chosen order, then resume. A/p slice pads and resume (err 0) | equal: score is longer but result exact |
| Slicer loop mode (range repeats) | p197-199 | not shown in what was read | Slicer Hold (Pads) | repeat the same slice plays or "loop". A/p | equal |
| Slicer range and roll length | LENGTH; ROLL 1/64-1/8 (p198) | not shown in what was read | slice length and step (Pads) | any slice "bars" down to 1/128 bar. up 32nd-loop test; A/p | equal: down to 1/32 beat (rekordbox roll can be shorter on short ranges) |
| Pad mode: Pad FX hold / release | PAD FX (p128, p182-184) | Pad FX (pricing page) | effect pads; loop pad Hold (Pads) | "colour", "gate", "roll", echo moves with start and beats. up:test_a_colour_effect_acts_only_where_it_is_written | equal: hold/release timing only; the effect list is another section |
| Pad mode: Release FX (echo out, back spin, vinyl brake on release) | p179, p183 | not shown in what was read | not shown in what was read | brake, spinback, echo moves; up brake and echo tests | equal: for these three; other release effects in the FX section |
| Pad mode: Sampler / Sequence Call (pattern of hits) | sequencer, SEQ. CALL (p132, p188-196) | Sampler (pricing page) | Sampler pads (Pads) | "shots" with a list of "at" bars. up shot test | equal: programmed hits; sampler details are another section |
| Pad modes: custom pads, pad editor, MIDI mapping | Pad Editor, MIDI Learn (p123) | MIDI Mapping (pricing page) | Custom pads, Pads Editor, VDJScript (Pads; Custom buttons) | the agent writes the score directly | left out: controller set-up |

## Effects, mixer, stems, sampler

| Function | rekordbox (page) | Serato | VirtualDJ (page) | Ours: what the agent writes; proof | Verdict: reason |
|---|---|---|---|---|---|
| delay: echo (beat-synced, feedback) | Beat FX ECHO, FX LEVEL/DEPTH + beats (p137, p177-178); PAD FX ECHO 1/1 (p128) | 'echos' in Serato FX (expansions page); beats and parameters not read | Echo: colour FX and Mix FX (V:audio); default effect (V8 guide p18); padfx echo, strength + length in beats (V:verbs) | moves echo (or part.echo) in dB, echo_beats 0.0625-4, echo_feedback 0-0.9; T: controls::test_the_echo_comes_back_on_its_beats_and_dies_away, upgrade::test_echo_feedback_sets_how_long_the_echo_lasts | equal: spacing, level, feedback and tail measured; spacing is one value per play |
| delay: echo out / release echo | Release FX applied by holding, beats set (p179); PAD FX release ECHO 1/8 (p128); ACTIVE CENSOR ECHO (p204) | Echo Out: not read (no public page read names it) | Mix FX 'Echo Out' (V:audio); padfx 'echo out' (V:verbs) | echo send up, then level to -60: the repeats go on; T: booth::test_the_echo_goes_on_after_the_fader_is_shut | equal: tail survives the cut |
| delay: single delay | PAD FX DELAY 1/1 (p128) | 'delays' (expansions page) | not shown in what was read | echo with echo_feedback 0 gives one repeat; P: test_delay_is_one_repeat | equal: one repeat on the beat, nothing after |
| delay: ping pong | not shown in what was read | Ping Pong Delay (Hex FX plugin, not DJ Pro) | not shown in what was read | echo_pingpong true; T: upgrade::test_a_ping_pong_echo_goes_left_then_right; name: Backspn README | equal: repeats measured left, right, left |
| delay: low cut echo | not shown in what was read | not shown in what was read | not shown in what was read | every echo already high-passes its repeats at 250 Hz (fixed); P: test_echo_repeats_are_low_cut; name: Backspn README | equal: 55 Hz comes back over 20 dB under 1 kHz; cut frequency cannot be set |
| delay: dub echo (filtered, saturated repeats) | SOUND COLOR FX DUB ECHO, one knob both ways (p180-181) | Dub Echo channel FX (DJ-808 hardware page) | not shown in what was read | long feedback echo only; repeats have a fixed 250 Hz high-pass, no low-pass, saturation or knob that changes the tone | worse: repeats cannot be darkened or driven |
| delay: tape delay (pitch slides with the time, warm) | not shown in what was read | Tape Delay (Hex FX plugin); 'dubbed out tape echos' (expansions page) | not shown in what was read | none: echo_beats is fixed per play and the delay never glides; name: Backspn README | missing |
| delay: reverse delay / reverse grain | not shown in what was read | Reverse Delay (Hex FX plugin) | not shown in what was read | none: only a whole play can be reversed; name: Backspn README (Reverse Delay, Reverse Grain) | missing |
| delay: multi tap, ramp and beat delay | not shown in what was read | not shown in what was read | not shown in what was read | none: one spacing per play; name: Backspn README (Delay II, Beat Delay, Multi Tap, Ramp Delay, Coil Echo) | missing |
| delay: pitch echo / rising echo | not shown in what was read | not shown in what was read | not shown in what was read | none: no pitch shift in the feedback path, feedback capped at 0.9; name: Backspn README (Pitch Echo, Low Cut Pitch Echo, Rising Echo) | missing |
| reverb: reverb (size, damping) | Beat FX REVERB, a parameter in % instead of beats (p137, p177) | reverb inside 'Epic Reverb Drop' (SP, expansions) | Reverb: colour FX, Mix FX (V:audio), default effect (V8 guide p18) | moves reverb (or part.reverb), reverb_size, reverb_damping; also master; T: controls::test_reverb_leaves_a_tail_that_dies, upgrade::test_reverb_size_sets_how_long_the_tail_is, ::test_reverb_damping_dulls_the_tail | worse: size fixed per play, no pre-delay |
| reverb: SPACE colour (knob sets reverb and its tone) | SOUND COLOR FX SPACE (p180) | not read | Reverb on the colour knob (V:audio) | ride the reverb send; the return has a fixed 200 Hz high-pass and no filter of its own | worse: the knob's tone change on the tail only cannot be written |
| reverb: reverb drop / release reverb | not shown in what was read | Epic Reverb Drop (SP, expansions) | not shown in what was read | reverb send up then level cut leaves a tail; no reverse/pitched/throw-and-duck macro and the drop effect's recipe was not read | worse: only the plain version |
| reverb: plate, spring, inverse, pitch (shimmer), gated | not shown in what was read | Inverse, Pitch, Spring, Plate reverbs (Hex FX plugin) | not shown in what was read | one Freeverb only; name: Backspn README (Glass, Beat Reverb) | missing |
| filter: hp / lp colour filter with resonance | SOUND COLOR FX FILTER, centre = off (p180-181) | Filter channel FX (DJ-808 page); Lite: two channel FX (Lite page) | FILTER knob low/high-pass, filter_resonance (V:audio, V:verbs) | moves hp, lp (deck, one part, master) in Hz, resonance 0.5-8; T: controls::test_a_filter_cuts_its_side_and_leaves_the_other, ::test_a_filter_sweep_falls_steadily, upgrade::test_resonance_lifts_what_is_at_the_cutoff | equal: cut, sweep and resonance measured |
| filter: filter LFO / beat filter / SVF and ladder pulse | PAD FX FILTER LFO 4/1 (p128) | Combo Filter with LFO (Hex FX plugin) | not shown in what was read | write one hp/lp point per half beat with shape scurve; P: test_filter_lfo_and_wah; name: Backspn README | equal: cutoff opens and shuts every beat; ladder/SVF colour itself is not modelled |
| filter: wah wah | not shown in what was read | not shown in what was read | Wah Wah default effect (V8 guide p18) | same written resonant lp sweep; P: test_filter_lfo_and_wah | equal: rhythmic resonant sweep measured (low-pass form) |
| filter: SWEEP (pad / sweep FX) | PAD FX SWEEP 50 (p128); behaviour not described | Infinity Filter, endless peaks (Hex FX plugin) | not shown in what was read | no effect of that name; endless (Shepard-type) sweep cannot be written | missing |
| filter: formant, peak and drive filter | not shown in what was read | Drive Filter (Hex FX plugin) | not shown in what was read | none: only hp and lp; name: Backspn README (Formant, Peak Filter) | missing |
| filter: noise (white noise swept by the knob) | SOUND COLOR FX NOISE (p181) | Noise channel FX (DJ-808 page); 'noise synths' (expansions) | Noise: colour FX and Mix FX (V:audio) | effects uplifter/downlifter/whoosh: preset noise sweeps with one level each, not a knob to ride; T: controls::test_every_effect_is_there_and_ends_or_starts_on_its_beat | worse: noise level and filter cannot be ridden |
| modulation: flanger / jet | SOUND COLOR FX JET (p180-181); Beat FX Flanger (DDJ-REV7 diagram) | Jet channel FX (DJ-808 page); flangers (Hex FX plugin) | Flanger: colour FX, Starter dial, default effect (V:audio, V:effects, V8 guide p18) | colour flanger: at, beats, amount, every 0.25-32 beats, mix; T: upgrade::test_a_colour_effect_acts_only_where_it_is_written; P: test_flanger_notches_sweep_on_the_beat | equal: delay sweeps 0.5-5 ms once per written period |
| modulation: phaser | not shown in what was read | swirling phasers (Hex FX plugin) | Phaser default effect (V8 guide p18) | colour phaser (amount, every); T: upgrade::test_a_colour_effect_acts_only_where_it_is_written[phaser] | equal: acts where written; sweep uses the same beat clock proven on autopan and flanger |
| modulation: flanger/phaser hold and pulse, barber pole, Shepard | not shown in what was read | Infinity Flanger (Hex FX plugin) | not shown in what was read | none: sweep cannot be frozen, stepped or endlessly rising; name: Backspn README | missing |
| modulation: auto pan | not shown in what was read | auto-panning (Hex FX plugin) | not shown in what was read | colour autopan; T: upgrade::test_width_closes_a_wide_sound_to_mono_and_autopan_moves_it_from_side_to_side; name: Backspn README (Pan) | equal: side to side on the beat |
| modulation: tremolo / pumping (ducking shape) | not shown in what was read | pumping, vintage tremolo (Hex FX plugin) | not shown in what was read | level (or part) moves per beat with shapes; P: test_tremolo_pumping_by_level | equal: -18 dB dip and full level on every beat |
| modulation: chorus | not shown in what was read | rich choruses (Hex FX plugin) | not shown in what was read | none (score refuses chorus) | missing |
| modulation: ring modulator | not shown in what was read | not shown in what was read | not shown in what was read | none; name: Backspn README (Ringmod) | missing |
| slicing: loop roll / slip loop / beat loop roll | PAD FX SLIP LOOP 1/4, 1/2 (p128); BEAT LOOP 1/64-512 (Pad Editor guide p13) | Slip Roll is a Beat FX on one controller (downloads release note); sizes not read | Loop Roll pads, loop Roll mode, loops 1/32-128 (V:pads, V:loops); Loop Roll colour and Mix FX (V:audio) | roll {at, beats<=16, slice 0.125-2 beats}, once per play; T: upgrade::test_a_roll_repeats_its_slice_and_the_song_then_is_where_it_would_have_been | worse: smallest slice 1/8 beat and one roll per play (others go to 1/32 beat or finer) |
| slicing: roll build (1, 1/2, 1/4 beat) | beats changed while held (p183) | not read | Loop Roll colour knob shortens the roll (V:audio, knob mapping not shown) | consecutive looped plays with loop 0.25, 0.125, 0.0625 bars; P: test_loop_roll_build | equal: each size repeats exactly |
| slicing: slicer (8 slices, any order) | SLICER mode, 8 sections, roll length 1/64-1/8 of range (p197-198) | Slicer pad mode (public FAQ on SP); details not read | SLICER pads, 8 steps; Slicer effect (V:pads, V8 guide p18) | one short play per slice taken from any place in the song; P: test_slicer_reorders_eight_slices | equal: slices land in the written order; wordy to write |
| slicing: gater / trans / cut / beat chopper | ACTIVE CENSOR TRANS 1/8, 1/4 (p204) | Shredder named (SP, expansions), behaviour not read | Cut: colour FX and Starter dial (V:audio, V:effects) | gate {at, beats<=64, every 0.125-2, open 0.1-0.9}; T: upgrade::test_a_gate_opens_and_shuts_as_written; name: Backspn README (Gater, Trans, Beat Chopper) | worse: one gate per play, hard on and off only |
| slicing: beat grid / gate pattern (uneven steps) | not shown in what was read | not shown in what was read | Beatgrid default effect (V8 guide p18); Beat Grid on instrumental stem (V:pads) | level or part.level points per step; P: test_tremolo_pumping_by_level (same mechanism) | equal: any step pattern can be written as points |
| slicing: step stutter / auto step stutter | not shown in what was read | not shown in what was read | not shown in what was read | consecutive looped plays or a roll; P: test_loop_roll_build; name: Backspn README | equal: stepped repeats of chosen sizes measured; no auto pattern |
| slicing: reverse roll / censor / slip reverse | ACTIVE CENSOR REV ROLL (p204); reverse (p203-204) | censor actions in Serato Flip (expansions) | Mute reverse (V:scratch); reverse with slip not read | split the play: forward, reverse:true piece, forward again at the place it would be; P: test_reverse_censor_with_slip; name: Backspn README (Reverse Roll) | equal: backwards audio, then back on time |
| slicing: FlippinDouble, Overloop | not shown in what was read | not shown in what was read | default effects (V8 guide p18); behaviour not described | no effect of these names; behaviour unknown | missing |
| pitch/time: vinyl brake (platter stop) | Release FX VINYL BRAKE 3/4 (p137, p179); ACTIVE CENSOR V.BRAKE 1/16-32 (p204) | Braker (SP, expansions) | Brake default effect (V8 guide p18); brakespeed (V:verbs) | brake {at, beats 0.5-8}; T: upgrade::test_a_brake_or_spinback_takes_the_whole_deck_and_then_it_is_silent, ::test_a_brake_in_a_looped_play_takes_over_without_a_bump | worse: rekordbox goes 1/16 to 32 beats; we stop at 0.5-8 and on the whole deck |
| pitch/time: backspin / spinback | PAD FX release BACKSPIN 1/1 (p128) | spin control in braker effects (Hex FX plugin) | backspin verb with length in ms or beats; Backspin default effect (V:verbs, V8 guide p18) | spinback {at, beats, speed 1-8}; T: upgrade::test_a_brake_or_spinback_takes_the_whole_deck_and_then_it_is_silent, ::test_a_spinback_takes_the_speed_written | equal: backwards, slowing to a stop on the written beats |
| pitch/time: spin up / brake start | not shown in what was read | not shown in what was read | BrakeStart/soft start not in pages read | spinup {beats}; T: upgrade::test_a_spin_up_starts_from_standstill_and_lands_on_the_grid | equal: starts from standstill and lands on the grid |
| pitch/time: Roll Out | not shown in what was read | 'legendary Rollout' (Hex FX page) | not shown in what was read | no effect of that name; its recipe was not read | missing |
| pitch/time: PITCH effect, swept while playing | Beat FX PITCH in % (p137); SOUND COLOR FX PITCH (p180) | not read | Pitch colour FX (V:audio); Keycue pads, semitones per hit (V:pads) | key -3..3 (12 with wide), one value per play, drums never move; no glide; T: controls::test_key_moves_the_pitch_and_not_the_drums | worse: steps only by cutting the play; no sweep |
| pitch/time: half time / stretch / retro stretch | not shown in what was read | Half Time, Retro Stretch (Hex FX plugin) | not shown in what was read | time 2 with wide true plays a deck at half speed, voice keeps pitch, drums drop an octave; P: test_half_time_on_one_deck; name: Backspn README (Stretch, Transpose Stretch) | worse: half time works, but not as an effect on a chosen stretch of beats without splitting the play, and no grain stretch |
| pitch/time: turntable effect (scratch patterns on pads) | not shown in what was read | not read | scratch pads and DNA scratches (V:pads) | scratches [{at, song, part, cue_bar, spec or pattern}]; T: turntable::test_the_existing_patterns_play_through_the_same_door, controls::test_a_scratch_in_the_mix_keeps_its_note_on_the_beat | equal: named patterns and hand-written moves play on the beat |
| distortion: crush / bit crusher | SOUND COLOR FX CRUSH (p180) | Bitcrush (SP, expansions); bit rate, sampling, jitter controls (Hex FX plugin) | not shown in what was read | colour bitcrusher (amount, mix, part); T: upgrade::test_a_colour_effect_acts_only_where_it_is_written[bitcrusher]; P: test_bitcrusher_crushes | equal: 16-frame hold and 4-bit levels measured at amount 1; one knob only |
| distortion: distortion / drive | not shown in what was read | Asymmetric, Nasty, Smooth Drive with band control (Hex FX plugin) | Distortion colour FX and default effect (V:audio, V8 guide p18) | colour distortion (amount); T: upgrade::test_a_colour_effect_acts_only_where_it_is_written[distortion]; name: Backspn README (Drive) | worse: no band or type choice |
| distortion: lo-fi (vinyl, cassette wow/flutter/hiss) and tape/warm saturation | not shown in what was read | Lo-Fi, Tape and Warm Saturation (Hex FX plugin) | not shown in what was read | bitcrusher/distortion only; no wow, flutter, hiss or tape curve; name: Backspn README (LoFi) | missing |
| distortion: width (stereo) | not shown in what was read | stereo depth shapers (Hex FX plugin) | not shown in what was read | colour width 0..1; T: upgrade::test_width_closes_a_wide_sound_to_mono_and_autopan_moves_it_from_side_to_side | equal: closes to mono as written |
| distortion: compressor (effect) | not shown in what was read | Clean and Hex Compressor (Hex FX plugin) | not shown in what was read | play compressor and master compressor; T: upgrade::test_one_deck_takes_a_compressor_and_the_whole_mix_an_echo_a_reverb_and_colour | equal: levels held down; no parallel/character type |
| macro: MERGE FX / build-up + drop sample | MERGE FX 1-4: build FX, build sample/oscillator (repeat, repeat up), release FX, drop sample, one knob (p185-187) | not read | not shown in what was read | compose by hand: moves + roll + uplifter/riser/roll + brake + shot; no preset, no own drop sound, no rising repeated sample; T: controls::test_every_effect_is_there_and_ends_or_starts_on_its_beat, upgrade::test_a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on | worse: parts exist, repeat-up sample and sound bank do not |
| macro: riser, downlifter, snare build (build-up sounds) | MERGE FX oscillator/build samples (p185-186) | noise synths (expansions) | Noise (V:audio); DROPS sample bank (V:sampler) | effects [{kind: uplifter, whoosh, reverse_swell, tonal_riser, combo, sucker, roll, downlifter, beats, level}]; T: controls::test_every_effect_is_there_and_ends_or_starts_on_its_beat | equal: each kind ends or starts on its beat (no listening judgement) |
| macro: Mix FX tied to the crossfader | not shown in what was read | not read | Mix FX: Filter, Echo, Reverb, Loop Roll, Noise, Echo Out (V:audio) | write both the fade and the effect moves; Noise cannot be ridden (see noise row) | worse: no single fader-linked effect; noise variant not reachable |
| macro: Tunnel, Zap, Grain Sweep, Bass Machine, Dark, Flight etc. | not shown in what was read | 200+ multi-effect presets, Preset Builder (Hex FX plugin) | not shown in what was read | no saved multi-effect presets; name: Backspn README (Macros) | missing |
| modifier: beats, depth and parameter per effect, moving over time | beats, FX LEVEL/DEPTH, one parameter per effect, SNAPSHOT (p137, p178) | parameters, saved presets (expansions) | 2 parameters per slot, more in the effect window (V:effects) | send levels and filters are moves; colour amount and every are fixed per item (mix moves); echo/reverb settings fixed per play; T: upgrade::test_a_colour_effect_comes_in_over_time_and_can_sit_on_one_part | worse: beats and parameters cannot change inside an effect |
| modifier: BPM of effects AUTO / TAP | AUTO from the track, or TAP (p179) | not read | beat-length parameters (V:verbs) | all beat values follow the written tempo map; T: controls::test_the_hits_follow_the_mix_tempo_through_jumps_and_glides, upgrade::test_a_colour_sweep_stays_on_the_beat_while_the_tempo_moves | equal: beat clock exact; any other rate can be written in beats |
| modifier: filter and decay on an effect | not shown in what was read | not shown in what was read | not shown in what was read | reverb damping and echo feedback only; no filter knob on the effect return; name: Backspn README (Effect modifiers) | worse |
| modifier: chaining (units, slots, order) | FX1/FX2, 3 effects each or single mode (p176-178); PAD FX stack (p183) | chainable FX (Hex FX plugin); DJ Pro chain not read | x1/x3/x6 slots, many at once (V:effects) | up to 8 colour effects in written order + echo + reverb + filters + EQ + compressor; order of the latter fixed, sends always post-fader; T: upgrade::test_one_deck_takes_a_compressor_and_the_whole_mix_an_echo_a_reverb_and_colour | worse: order and pre/post-fader routing not selectable |
| modifier: effects on a deck | [1]-[4] (p137, p176) | FX per deck (hardware pages); Lite six FX presets | per deck (V:effects) | every effect is written inside a play (any number of decks); T: controls/upgrade suites | equal: see effect rows |
| modifier: effects on the master | [M] (p137, p176) | master video effects (expansions); audio effects on master not read | MASTER EFFECTS menu (V:master) | master: moves level/low/mid/high/hp/lp/echo/reverb, colour, compressor; no roll, gate, brake; T: upgrade::test_the_master_moves_and_compressor_act_on_the_whole_mix | worse: no roll, gate or brake on the whole mix |
| modifier: effects on the sampler | [S] (p137, p176) | not read | Show effects in sampler; samplerApplyEffectsOnDeckOutput (V:sampler, V:options) | a shot takes hp, lp, echo and fades; combined: test_a_shot_fitted_to_the_mix_lasts_its_beats_there_and_takes_filter_echo_and_fades_together | worse: filter and echo only |
| modifier: effects on the mic | mic effect select + level (p169) | not shown in what was read | not shown in what was read | no mic in the score | missing |
| modifier: external VST effects | not shown in what was read | not shown in what was read | VST/VSTi plugins (V:effects) | none | missing |
| stems: separation into parts | VOCAL, INST, DRUMS or + BASS (p207) | vocals, melody, bass, drums (SP) | vocal, instru, bass, hihat, kick (V:audio, V:pads) | drums, bass, voice, melody from stems made before (deck.py needs them as files); T: controls::test_a_part_goes_off_and_on_on_its_beat_and_the_others_stay | worse: no separate kick and hi-hat |
| stems: mute, solo, acapella, instrumental | ACTIVE STEM mute/solo (p207-208) | each stem on a pad (SP) | STEMS pads, remove or isolate (V:pads) | moves drums/bass/voice/melody -60; T: controls::test_a_part_goes_off_and_on_on_its_beat_and_the_others_stay, ::test_the_drums_go_off_and_on_on_their_beat | equal: off part over 40 dB down on its beat |
| stems: per-stem level (STEM ISO / stem EQ) | STEM ISO knobs (p208) | stem level controls (on named hardware, downloads page) | EZRemix, ModernEQ, Stems EQ modes (V:audio) | part moves in dB; T: controls::test_a_level_is_what_was_asked[voice] | equal: levels within 0.5 dB (kick/hat knobs: see separation row) |
| stems: stem FX (effect on one stem) | all Beat, Colour, Pad, Merge FX per stem (p209) | Stems FX (SP FAQ, Lite page); list not read | Stems FX, stem pads with Vocal Echo/Reverb, Instrument Echo (V:effects, V:pads) | part.hp/lp/echo/reverb and colour part; gate/roll/brake by writing the song twice, one play per stem group; T: upgrade::test_an_echo_on_one_part_repeats_only_that_part, ::test_a_filter_on_one_part_leaves_the_other_parts_as_they_were; P: test_one_stem_takes_a_roll_alone | equal: effect stays on its stem |
| stems: drum release FX | DRUM RELEASE FX on the drums stem, beats (p213) | not read | not shown in what was read | two plays of the song, brake on the drums-only one; P: test_drums_alone_take_a_brake | worse: brake length limits |
| stems: drum swap / StemSwap / drum capture | GROOVE CIRCUIT: swap or add drum loops, 8 slots, factory presets, capture 4-32 beats (p210-215) | not read | StemSwap sample banks replace the deck's stem (V:pads, V:sampler) | mute drums, add a looped drums-only play of any loaded song; no drum loop library; T: controls::test_the_drums_go_off_and_on_on_their_beat, ::test_a_loop_repeats_its_bars_down_to_a_sixteenth | worse: only drums of loaded songs, no presets or own loop files |
| mixer: channel gain / trim | [AUTO GAIN] knob, channel input level (p115, p141) | channel gain/trim knobs (downloads release note) | GAIN knob (V:audio) | trim_db -12..12; T: upgrade::test_trim_and_a_12_db_eq_boost_are_played_as_written | equal: -9 dB measured |
| mixer: auto gain | Auto Gain from analysis (p115, p235) | not read | autoGain to 0 dB (V:audio, V:options) | automatic: every song brought to -13 LUFS on its loud passages; P: test_autogain | equal: songs 10.5 dB apart come out level |
| mixer: 3-band EQ | HIGH/MID/LOW, DJM-900NXS/NXS2 curve types (p167, p235) | on-screen EQs (Serato Play, expansions) | HIGH/MID/LOW (V:audio) | moves low/mid/high -60..+12, eq_hz crossovers; T: controls::test_a_band_of_the_eq_kills_its_own_band_only, upgrade::test_the_eq_crossover_can_be_moved, ::test_trim_and_a_12_db_eq_boost_are_played_as_written | equal: kill, boost and crossover measured; the two DJM curves are not copied |
| mixer: isolator (full band kill) | EQ or ISOLATOR mode (p167) | not shown in what was read | band kill (V:verbs eq_kill) | low/mid/high -60; T: controls::test_a_band_of_the_eq_kills_its_own_band_only | equal: killed band over 30 dB down, others within 0.5 dB |
| mixer: crossfader curves (smooth, full, cut, scratch, custom) | CROSSFADER Curve setting (p141, p235) | crossfader (Serato Play, expansions); curves not read | Smooth, Full, Cut, Scratch, custom (V:audio, V:verbs) | write each deck's fade: fade_shape linear/equal_power/scurve/exp up to 30 s, level moves, jumps for cut; scratch fader openings; P: test_equal_power_crossfade; T: upgrade::test_a_cut_takes_the_length_and_shape_written | equal: equal-power mix within 0.1 dB measured |
| mixer: crossfader assign (which deck on which side) | left/right assign per channel (p141) | not read | assign buttons, thru (V:audio) | no crossfader: each play's level is written on its own; P: test_equal_power_crossfade | equal: any pairing of plays can be crossed |
| mixer: hamster (reversed crossfader) | not shown in what was read | not read | Hamster option (V:audio, V:verbs) | no physical fader to reverse; fader openings are written directly | left out: hand set-up of the hardware |
| mixer: cue mix / headphone pre-listen | [CUE] per channel, MIX and LEVEL knobs (p168) | split-cue monitoring (Serato Play, expansions) | PFL, headphone MIX and VOL (V:master) | booth.rehearse on chosen bars; test_lean_booth_rehearse.py | worse: numbers instead of headphones; no audio reaches the DJ |
| mixer: master level | MASTER volume (p141, p168) | not read | MASTER dial (V:master) | master moves level; T: upgrade::test_the_master_moves_and_compressor_act_on_the_whole_mix | equal: -6 dB measured |
| mixer: master limiter | limiter on clipping (p235) | not read | limiter always on (V:master) | always on, true peak held at -1 dB; T: controls::test_the_master_keeps_the_true_peak_under_minus_one | equal: true peak measured |
| mixer: booth output | [Booth Output] channel (p230) | not read | booth output, boothMicrophone (V:verbs, V:options) | n/a | left out: hardware set-up |
| mixer: microphone input, mic EQ and feedback reducer | mic on/off, EQ, FX, FEEDBACK REDUCER (p169-171) | vocal processing is on the DJ-808 hardware | MIC VOL, mic EQ, record mic (V:master, V:verbs) | no way to bring in a voice or any outside recording (feedback reducer itself is hardware) | missing: no outside voice or drop can enter the mix |
| mixer: talkover (duck the music under a voice) | TALKOVER Normal or Advanced (mids only) (p170) | Ducking is on the DJ-808 hardware | mic_talkover level + fade time (V:verbs) | "duck" under a kick or a voice; combined: test_a_play_ducks_under_anothers_kick_or_voice_and_comes_back | equal: ducks by itself under voice or kick |
| sampler: one-shot from a song (capture) | Oneshot mode, CAPTURE from a deck (p188-191, p200) | Sampler panel (SP) | record from deck to pad, Drop mode (V:sampler, V:sampleeditor) | shots [{song, part, from, beats 0.125-16, at[], level}]; T: upgrade::test_a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on, ::test_a_loop_of_a_32nd_of_a_beat_and_a_shot_of_the_whole_song | equal: any piece of any stem hit on the written bar |
| sampler: own sample files, banks, factory sounds | 4 banks of 16 slots, sample packs (p188, p139) | Sampler slots (4 in Lite, more in Pro) (Lite page, SP) | unlimited banks of 64; AUDIO FX, DROPS banks (V:sampler) | none: a shot can only cut a loaded song; no saved bank; openDJ and Backspn READMEs name sample decks | missing |
| sampler: gate / hold / stutter / unmute triggers | Gate mode (p191) | not read | On/Off, Hold, Stutter, Unmute (V:sampler) | length = beats (hold), repeat in at with beats no longer than the gap (stutter), level moves on a play (unmute); P: test_sequencer_and_one_shot_gate_and_slot_gain | equal: hit lengths as written; overlapping hits add instead of choking |
| sampler: loop mode | Play mode (Loop) (p189-191) | loops in Sampler (SP) | Loop mode (V:sampleeditor) | a shot does not loop (16 beats max); use a looped play; T: controls::test_a_loop_repeats_its_bars_down_to_a_sixteenth | equal: a looped play repeats any piece exactly (uses a deck) |
| sampler: sync, master tempo, key match | BPM SYNC, Slot SYNC, Master Tempo (p191-192) | not read | Pitched, Sync Start, Sync Lock, match key (V:sampleeditor) | "time": "mix" and "key" on a shot; combined: test_a_shot_plays_a_tune_from_one_note and test_a_shot_fitted_to_the_mix... | equal: sync and key on a shot, measured |
| sampler: quantize | [Q] on sampler deck, loop slots (p189) | Quantize (Lite vs Pro FAQ); on sampler not read | quantized triggers/sync modes (V:sampleeditor) | at is an exact mix bar; T: upgrade::test_a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on | equal: within 15 ms of the written place |
| sampler: slot gain, sampler master volume, cue | slot gain, GAIN, sampler fader and CUE (p190-191) | not read | per-sample gain, SAMPLER VOLUME (V:sampleeditor, V:audio) | level per shot entry; no sampler bus or fader; P: test_sequencer_and_one_shot_gate_and_slot_gain | worse: no one control over all shots |
| sampler: load a sample to a deck / scratch sample | SP.SCRATCH (Pad Editor guide p10) | not read | Scratchbank (V:pads, V:scratchbankeditor) | a scratch takes any loaded song at any cue_bar; no outside scratch sounds; T: controls::test_a_scratch_in_the_mix_keeps_its_note_on_the_beat | worse: no bank of classic scratch sounds |
| sampler: OSC sampler (oscillator / siren sounds) | OSC sampler, 4 slots (p139, p188) | not read | not shown in what was read | preset risers only; no playable tone or siren | missing |
| sampler: loop recorder (record the mix, overdub) | REC is file recording; loop capture to sampler (p199-200) | not read | loop REC to sampler, record Master to a sample (V:loops, V:master) | none: nothing can reuse the mix's own output; name: Backspn and openDJ READMEs (loop recorder / looper) | missing |
| sampler: sequencer (record, save, mute/erase per slot) | overdub, up to 8 sequences, mute, erase, load to deck (p193-196) | 16-step sequencer is on the DJ-808 hardware | not shown in what was read | the at lists of several shots are the pattern (64 hits per entry, any number of entries); edit the JSON to mute/erase; P: test_sequencer_and_one_shot_gate_and_slot_gain | equal: two interleaved slots play as written; no saved-pattern reuse |
| sampler: drum machine under a mix (kits, step patterns, duck) | not as such; sequencer + drum slots (p193, p211) | Roland TR-S drum machine is hardware (DJ-808 page) | not shown in what was read | only song hits as shots, one bar position at a time; no kits, step string, decay/pitch or duck; name: Backspn README (Drum Machine), openDJ README (Groove Box) | worse: possible by hand only with sounds cut from songs |
| sampler: metronome | metronome, 3 volumes (p140, p195) | not read | not shown in what was read | none in the score (a guide click for monitoring) | missing |
| macro: automatic hot cues on drops and breaks | INTELLIGENT CUE CREATION, up to 16 hot cues (p41-42) | not read | automatic Remix Points (V:pads) | sounds.py gives the DJ cue points: sections, drops, breaks, last bar before the voice; T: sounds::test_cue_points_say_where_sections_drops_and_the_voice_are | equal: cue points offered on synthetic songs; accuracy on real songs not judged |

## Automix, analysis, library, preparation, export

| Function | rekordbox (page) | Serato | VirtualDJ (page) | Ours: what the agent writes; proof | Verdict: reason |
|---|---|---|---|---|---|
| Mash-up: one song's voice over another's music (acapella / instrumental) | Stems split into VOCAL, INST, DRUMS (207); no mash-up function shown | Stems: vocals, melody, bass, drums in real time; acapellas in Sampler | EZRemix mode and stem pads for mashups and remixes (stems2, mixer/audio) | Two plays on the same bars; drums/bass/melody -60 on one, voice -60 on the other, key per play. own run Cwork/trans.py (voice B moved -2 st and heard at 983 Hz, 980 expected, over A's melody; A's voice gone); booth::test_a_part_goes_off_and_comes_back_on_its_beat | equal: proven on synthetic parts; stem separation quality is not judged here |
| Finding which songs mash together | Related tracks by BPM/Key and other criteria (32-33); no mash-up finder shown | not read | Filter folder 'Compatible songs' on BPM and key (smartfolders, filtersyntax) | library 'goes: key and tempo' and 'KEYS THAT GO TOGETHER', only after his first score and only for songs he used (hand_over); songs_text of the first turn passes no 'now' | worse: no pairwise list up front, no vocal/instrumental fit, no ranking |
| Automatic mix of a playlist, unattended | Automix a playlist on decks 1/2 (166) | Autoplay: not read | Automix from list or playlist (automix) | dj.make has the model write one score over the songs folder; dj::test_every_song_is_before_him_not_only_those_he_used uses a fake model. No playlist or order input; dj.py says no mix has come from it | worse: not one command from a list, unproven with a real model |
| Automix repeat, repeat one song, shuffle | Repeat and Random playback (166) | not read | Repeat, Repeat song, Shuffle, Shuffle once (automix) | Plays are written in any order and a song may be used again or looped; own run Cwork/trans.py; booth::test_a_loop_repeats_the_same_beats_without_a_click | equal: the order is whatever the score says |
| Crossfade transition of set length (beat-matched) | Automix transition type not shown in what was read | not read | Fade types with Automix Length; autoMixBeatMatchOnFade (automix, optionslist) | Overlapping plays with level moves of any length; own run Cwork/trans.py (A only at bar 8, both at 11, B only at 14, 126 BPM song on 120); booth::test_a_song_at_another_tempo_lands_on_the_beats_of_the_mix | equal: note a two-point dB fade dips to -30 dB each at its middle; an equal-power fade needs extra points (also run: proven) |
| Fade with intro/outro or silence removed | not shown in what was read | not read | Fade (remove intro/outro) and Fade (remove silence) (automix, poieditor) | 'from' and 'bars' skip them; the sheet shows silent bars as 0; own run Cwork/trans.py (2 silent bars at each end read as 0 and were left out) | equal: to the bar (fractions allowed); silence inside a bar is not listed |
| Fade keeping the whole track | not shown in what was read | not read | Fade (remove nothing) (automix) | from 1, bars = song length, level ramps; own run Cwork/trans.py (same fade arithmetic); booth::test_a_song_left_alone_is_its_own_mix | worse: the grid's lead-in reaches back one bar only |
| Fade out, cut in | not shown in what was read | not read | Fade out, Cut in (automix) | Level ramp down on A, B starts at 0 dB on the next bar; own run Cwork/trans.py (bar 12 silent, bar 13 B at full) | equal |
| Back to back (gapless) | not shown in what was read | not read | None (back-to-back) (automix) | Second play starts where the first ends, tempo jump on that bar; own run Cwork/trans.py (length exact to the frame, 120 then 126 BPM) | equal |
| Cut on the beat / mix now / skip to next | not shown in what was read (Automix stop only, 166) | not read | Mix now, Play next, mix_next, automixSkipLength (automix, verbs) | 'at' of the next play on any mix bar; own run Cwork/trans.py (cut exact at bar 9) | equal: the written-mix form of 'now' is moving 'at' |
| Bass-swap and filter transition styles | not shown in what was read | not read | not shown in what was read | low moves on both decks, hp/lp moves; controls::test_a_band_of_the_eq_kills_its_own_band_only; controls::test_a_filter_sweep_falls_steadily (style names from openDJ) | equal |
| Echo-out and other effect on the transition | not shown in what was read | Built-in FX (Epic Reverb Drop, Braker); in Automix: not read | Mix FX adds an effect while crossfading, e.g. Echo Out (mixer/audio) | echo/reverb sends, brake, spinback; booth::test_the_echo_goes_on_after_the_fader_is_shut; upgrade::test_a_brake_or_spinback_takes_the_whole_deck_and_then_it_is_silent | equal |
| Tempo after a transition (hold, glide back, keep BPM) | not shown in what was read | not read | automixTempoMode (optionslist) | tempo points, jumps and glides; controls::test_the_hits_follow_the_mix_tempo_through_jumps_and_glides | equal |
| Smart choice of mix point (outro into intro) | not shown in what was read | not read | Smart mode; Tempo/Cut/Fade/Full automix points made at analysis (automix, poieditor) | He picks bars himself from sheet, sections and CUE POINTS; nothing proposes a mix-out/mix-in pair and no test shows his picks are good | worse: no computed mix points |
| Editing each transition and keeping it | MIX POINT LINK holds mix points from cues (216-221) | not read | Automix Editor, saved per pair of tracks, preview, match BPM (automixeditor) | The score holds every transition and is kept in receipt.json and dj.json; run::test_the_command_writes_the_mix_the_receipt_and_the_next_question_and_its_status_follows_the_checks; run::test_a_second_run_remembers_the_version_before | equal for one mix: a pair's transition is not reapplied by itself in a new mix |
| Start the next song when the playing one reaches a point (mix point link) | MIX POINT LINK with silent start (216-221) | not read | Automix points (poieditor) | 'at' and 'from' of the two plays; own run Cwork/trans.py (B enters exactly on the written bar) | equal |
| Time each song will play | Play time not shown in what was read | not read | 'Will Play at' in Automix (automix) | Mix bar + tempo; mix.cue gives each start time; upgrade::test_the_run_writes_a_cue_sheet_by_song_number_and_a_flac | equal: after rendering |
| Try a transition privately before it goes out (sandbox / preview mix) | Preview a track (87-88); mix sandbox not shown in what was read | not read | Sandbox deck over headphones; editor pre-listen (sandbox, automixeditor) | booth.rehearse plays a few bars and reads the join beat by beat; test_lean_booth_rehearse.py | worse: measured, and nobody hears it |
| Phrase analysis (sections of a song) | Phrase analysis; shown on waveform (14, 68, 73) | Phrase: not read | 16-beat phrase indicator, downbeat 1:16 anchor (rhythmwave, bpmeditor) | structure.json sections from heard words + drum/bass levels, read in sheet; sections::test_a_pickup_word_gets_both_its_place_and_the_phrase_bar_and_a_short_gap_stays_in_the_verse | worse: needs sung words (none means 'sections: not known'); accuracy on real songs not compared |
| Editing phrases by hand | PHRASE EDIT: cut, retype, move, clear (135-136) | not read | Set local downbeat to 1:16 (bpmeditor) | No command; structure.json would be edited by hand, DJ has no tool | missing |
| Vocal detection | Vocal analysis; vocal parts on waveforms (14, 68, 228) | Vocal marks: not read | not shown in what was read (vocal waveform not on stems2) | sheet column 'voice' per beat plus 'sung'; booth::test_the_sheet_says_where_the_voice_and_the_drums_are | equal: proven on synthetic voice; real-song accuracy against the three not compared |
| BPM and beat-grid analysis | Normal/Dynamic/Auto, BPM range (14, 230) | Lucid Beatgrids analysis | BPM on analysis, rigid or fluid grid (analyze, bpmeditor) | deck.make tracks and remakes the song to one whole tempo; grid confidence shown. Own run Cwork/bpm.py: synthetic 120 BPM read as 120, confidence 'low' | worse: no accuracy comparison on real songs; no range or dynamic choice |
| Correcting the grid | Shift, TAP, BPM entry, x2 /2, undo, analysis lock (90-92, 135) | not read | Anchors, tap, BPM entry, x2 /2, metronome, undo (bpmeditor) | CLI 'deck fix' shift beats/ms, half, double; upgrade::test_a_wrong_grid_is_put_right_in_one_step_and_the_opposite_step_puts_it_back; upgrade::test_bar_1_moves_by_milliseconds_too | worse: no arbitrary BPM, no anchors, and the DJ model cannot call it from a score |
| Key analysis and display | Key analysis, can write to ID3 (14, 231) | Key Analysis | Key analysed, shown musical or Camelot, key from tag option (analyze, optionslist) | key + Camelot per song and per section, '~' when weak; screen::test_the_song_list_reads_every_folder_old_ones_too_and_says_not_known; upgrade::test_the_sheet_shows_each_sections_own_key | worse: accuracy unmeasured (docs/BOOTH-VS-MIXXX.md); no tag write or manual key |
| Waveform analysis / looking at the waveform | BLUE/RGB/3Band waveforms, preview waveform, cue marks (14, 88-89) | Dynamic Waveforms | Rhythm wave with beat grid, zoom, lyrics (rhythmwave) | No waveform: per-bar levels of 4 parts, voice per beat, 12 measured sounds with attack times; sounds::test_each_sound_is_found_on_its_attack_to_a_hundredth_of_a_beat_or_so | worse: bar resolution, no closer look at a chosen spot on demand |
| Automatic cue points | Intelligent Cue Creation, auto/manual, learns personal trend, comments on cues (41-44) | not read | Up to 8 automix points at analysis (poieditor) | CUE POINTS: section starts, drops, breaks, bar before the voice; sounds::test_cue_points_say_where_sections_drops_and_the_voice_are | equal: fixed rules, does not learn his habits |
| His own saved cues with comments, kept with the song | Memory/hot cues with comments, cue lists (44, 95, 99-102) | Cue points (Pro has more) | Points of interest editor (poieditor) | Nothing stored per song from the DJ; bar numbers live only in one score | missing |
| Key match / key sync | KEY SYNC, KEY RESET, semitone shift (164-165) | Key sync not shown in what was read (Smart Sync is listed) | autoKey up to 1 semitone, keyMatching, match_key, key -12..12 (deckbasics, optionslist, verbs) | 'key' per play -3..3 (12 with wide); 'play B with key -1' advice; controls::test_key_moves_the_pitch_and_not_the_drums; upgrade::test_the_sheet_says_which_key_move_makes_two_songs_go_together; own run Cwork/trans.py | equal: he writes the shift; it rests on estimated keys |
| Tempo match, half and double time | BEAT SYNC x1, x2, x1/2 (163) | Smart Sync | SYNC, Match, Auto Sync, smartPlay (deckbasics, optionslist) | tempo points and 'time' 1/2/0.5; booth::test_a_song_at_another_tempo_lands_on_the_beats_of_the_mix; controls::test_a_song_in_half_or_double_time_lands_on_the_mix_beats | equal |
| Track suggestion / related tracks, ranked, own criteria | Related Tracks: BPM, key, genre, rating, My Tag, rank (32-34) | Suggestions: not shown in what was read | Compatible songs filter; similar and recommended lists (smartfolders, remixes) | 'goes: key / tempo' yes-or-no against the last play; screen::test_the_song_list_reads_every_folder_old_ones_too_and_says_not_known | worse: two criteria, no rank, genre, energy, mood or tags; absent from the first question |
| Suggestions by sound, mood, era, label (Radar) | Collection Radar, Era, Mood, Association, with vocal yes/no (35-38) | not read | Similar songs; AI Prompt natural-language search (remixes, aiprompt) | The model judges from titles/words only when present; no similarity measure | missing |
| What other DJs play next | Streaming Radar (similarity, not other DJs) (35) | not read | GeniusDJ and Live Feedback (geniusdj, livefeedback) | The knowledge pool holds craft advice, not co-play data | missing: needs an outside data source |
| Linked / matching tracks (remember pairs that work) | Register 2 loaded tracks as Matching (32) | not read | Linked tracks; history counts of neighbours (remixes) | Nothing kept between mixes | missing |
| Playlists and folders | Playlists, folders, palette of 4 (39, 53-56) | Crates, Prepare panel | List folders, favorite folders, shortcuts (smartfolders, toolbar) | One songs folder; no lists. The only selection is which folders exist or what the task text says | missing |
| Smart lists / intelligent playlists | Intelligent Playlists with =, >, contains, range, last N days (56-58) | Smart Crates | Filter folders with scripts, any/all (smartfolders, filtersyntax) | None | missing |
| Scratch list / tag list / prepare queue | Tag List up to 100 (112-113) | Prepare panel | Sidelist, save as list (sidelist) | None | missing |
| Text search of the library | Search by column; Alphabet search (28-29) | Crate Search | Search artist, title, path, any order (search) | All songs are in every question (dj::test_every_song_is_before_him_not_only_those_he_used); no artist, and title only after a separate sections run | worse: nothing to search by; whole library in each prompt does not scale |
| Filters by BPM, key, rating, colour, genre, date | Track filter and category/collection filter (27, 29, 31) | not read | Quick filters, instant filters, colour rules (search) | He reads BPM, key, length, level, drums % per row and picks; no rating, colour, genre or date exists | worse |
| Sorting and columns | Sort by any column (29) | not read | Columns, sort, grid view (filelist, toolbar) | Rows in folder order; sorting only on the human screen (screen::test_sorting_matching_and_the_line_being_sung) | worse: the DJ cannot re-order his list |
| Song identity and tags: read title, artist, genre | ID3/RIFF/Vorbis tags shown (13) | not read | Tag Editor reads and saves ID3 (tageditor) | deck.make writes no title or artist (deck.py note); tags are read only as hints for sections; library shows numbers | missing: he chooses songs without knowing what they are |
| Editing tags, artwork, batch edit | Info tab, artwork, reload tag (25-26) | not read | Tag Editor, batch, rename from tags, Discogs fill (tageditor) | None | missing |
| Comments, ratings, colours, My Tags, energy marks | My Tag with AND/OR, comments, rating, colour (30-31, 72) | not read | Comment, 5 stars, colour, User 1/2 hashtags (tageditor, fileinfo) | None | missing |
| Play history and played marks | Histories by year/month (102) | History panel | History by date, play count, last played, load into Automix (history) | dj.json/receipt per output folder; no history across mixes, no 'already used' | missing |
| Preview a song before choosing (pre-listen) | Preview from waveform or artwork (87-88) | not shown in what was read | Prelisten player with cues and stems (fileinfo) | He reads the sheet, words and sound list; he hears nothing | missing |
| Duplicate files | Duplicated File Manager, merge (246) | not read | Duplicates filter; Remove duplicates (smartfolders, automix) | None | missing |
| Missing or broken files | Missing file manager, auto/manual relocate (23-24, 246) | not read | 'Missing' mark on the file (filelist) | A score naming an absent song is refused; a folder lacking mix.npy crashes library.rows (own run Cwork/trans.py: FileNotFoundError) | worse: one broken folder stops the whole list |
| Import files and folders, batch analysis | Import track/folder, auto analysis (13-15) | Streaming and crates; file import: not read | Batch add and batch analyze (search, analyze) | deck.make CLI, one recording with 4 ready stems per call; run::test_a_song_folder_loads_with_its_grid_parts_key_and_sheet; run::test_missing_stems_are_refused_in_words | worse: no folder import, stems must be made first |
| Import other DJ libraries, playlists, cues | iTunes, Apple Music, rekordbox xml, M3U/PLS (15-20, 40, 45) | not read | Shows iTunes, Serato, Traktor, rekordbox lists (playlists) | None | missing |
| Library backup and restore | Backup/restore library (22, 246) | not read | Database backup/restore (toolbar) | Song folders are plain files; no command | missing |
| Prep stages and library health (openDJ names) | not shown in what was read | not read | not shown in what was read | Grid confidence and warnings per song; screen::test_the_song_list_reads_every_folder_old_ones_too_and_says_not_known shows 'not known' | missing: no inbox/ready stage, no health report (not-music, long tracks, missing info) |
| Set builder: plan a set from crates with energy, BPM and key rules (openDJ name) | not shown in what was read | not read | AI Prompt finds track ideas (aiprompt) | The model orders songs from rows and task text; no rule input, no energy value, no real mix yet | worse: unproven |
| Track edit: cut, repeat, censor a section | Active Censor, live (203-205) | not read | Track Cleaner: censor, remove, stretch, instrumental loop, saved edit (trackcleaner) | Split plays, loop, reverse, voice -60; controls::test_reverse_plays_the_same_frames_backwards; booth::test_a_loop_repeats_the_same_beats_without_a_click; booth::test_a_part_goes_off_and_comes_back_on_its_beat | equal inside a mix: no saved edited file |
| Lyrics shown with timing | Lyrics not shown in what was read | Lyrics: not shown in what was read | Lyrics overlay on the wave, from the internet (rhythmwave, lyricseditor) | Lines heard by a speech model with bar.beat, marked unsure; sections::test_the_djs_next_question_carries_the_sections_and_words | equal: transcription only, may be wrong |
| Lyrics editing, censoring, word search / word play | not shown in what was read | not read | Lyrics editor, re-analyze, censor words on all tracks, lyric-assisted cues (lyricseditor, rhythmwave) | He reads lines and a few single words with times; no search, no edit; a word can be muted only where its time is listed | worse |
| Record the mix | WAV, auto start/stop, level, record input (119, 173-175) | Set recording | MP3/OGG/FLAC/WAV, 24-bit option (record, optionslist) | 24-bit WAV, FLAC, 320 MP3 with checked true peak; upgrade::test_the_run_writes_a_24_bit_wav_and_a_320_mp3_whose_peak_stays_under_the_ceiling | better: all three at once with a proven peak ceiling; no live input |
| Cue sheet of the mix | Cue sheet not shown in what was read | Cue sheet: not shown in what was read | recordWriteCueFile: times and titles (optionslist) | mix.cue, one track per play; upgrade::test_the_run_writes_a_cue_sheet_by_song_number_and_a_flac | worse: titles are 'song NN', no performer; scratches and shots not listed |
| Tracklist / history export (txt, csv, m3u8, xml) | Playlist to txt/m3u8, collection xml (40, 246) | History export: not read | Lists to txt, csv, html, M3U; export history entries (export, history) | Only mix.cue and the score JSON | missing |
| Split recording per track, tag the recording | Split on silence, tags on file (119-120) | not read | recordAutoSplit on crossfader; open in Tag Editor (optionslist, record) | One file, no tags | missing |
| Video, karaoke | Video files (254) | Serato Video | Video mixer, karaoke view, video recording | None | left out: video unrelated to the music |
| Streaming, shops, cloud and shared libraries, uploads | Streaming, Inflyte, Promo Locker, collaborative playlists, cloud sync, upload (17-18, 46-49, 59, 174) | Apple Music, Beatport, SoundCloud, Spotify, Tidal | Online catalogs, cloud drive | None | left out: accounts and shops |
| Export to USB players / mobile devices | USB/LAN export, mobile (58-59, 103-110) | not shown in what was read | CDJ export (export) | None | left out: hardware set-up |

## Sources

- rekordbox 7.2.8 manual: https://cdn.rekordbox.com/files/20251202174516/rekordbox7.2.8_manual_EN.pdf
- https://virtualdj.com/manuals/virtualdj/
- https://virtualdj.com/manuals/virtualdj/interface/decks/deckbasics.html
- https://virtualdj.com/manuals/virtualdj/interface/decks/decksadvanced.html
- https://virtualdj.com/manuals/virtualdj/interface/decks/decksadvanced/loops.html
- https://virtualdj.com/manuals/virtualdj/interface/decks/decksadvanced/pads.html
- https://virtualdj.com/manuals/virtualdj/interface/decks/decksadvanced/custombuttons.html
- https://virtualdj.com/manuals/virtualdj/interface/mixer/scratch.html
- https://virtualdj.com/manuals/virtualdj/interface/topsection/rhythmwave.html
- https://virtualdj.com/manuals/virtualdj/editors/bpmeditor.html
- https://virtualdj.com/manuals/virtualdj/editors/poieditor.html
- https://virtualdj.com/manuals/virtualdj/editors/dnaeditor.html
- https://virtualdj.com/manuals/virtualdj/editors/padseditor/scratchbankeditor.html
- https://virtualdj.com/manuals/virtualdj/settings/audiosetup/timecode.html
- https://virtualdj.com/manuals/virtualdj/appendix/vdjscriptverbs.html
- https://virtualdj.com/manuals/virtualdj/appendix/optionslist.html
- https://serato.com/dj/pro
- https://serato.com/dj/lite
- https://serato.com/dj/pro/expansions
- https://serato.com/dj/pro/pricing
- https://serato.com/dj/pro/downloads
- https://cdn.rekordbox.com/files/20251202174516/rekordbox7.2.8_manual_EN.pdf
- https://cdn.rekordbox.com/files/20251202174704/rekordbox7.2.8_pad_editor_operation_guide_EN.pdf
- https://cdn.rekordbox.com/files/20240314141400/DDJ-REV7_HardwareDiagram_rekordbox_en.pdf
- https://virtualdj.com/documents/Manuals/VirtualDJ8_User_Guide.pdf
- https://serato.com/hex-fx
- https://serato.com/dj/hardware/roland-dj-808
- https://github.com/suitux/Backspn
- https://github.com/openwave-studio/opendj
- https://virtualdj.com/manuals/virtualdj/interface/browser/sideview/automix.html
- https://virtualdj.com/manuals/virtualdj/editors/automixeditor.html
- https://virtualdj.com/manuals/virtualdj/editors/lyricseditor.html
- https://virtualdj.com/manuals/virtualdj/editors/tageditor.html
- https://virtualdj.com/manuals/virtualdj/editors/trackcleaner.html
- https://virtualdj.com/manuals/virtualdj/appendix/export.html
- https://virtualdj.com/manuals/virtualdj/appendix/filtersyntax.html
- https://virtualdj.com/manuals/virtualdj/interface/database/search.html
- https://virtualdj.com/manuals/virtualdj/interface/database/analyze.html
- https://virtualdj.com/manuals/virtualdj/interface/database/smartfolders.html
- https://virtualdj.com/manuals/virtualdj/interface/database/playlists.html
- https://virtualdj.com/manuals/virtualdj/interface/database/history.html
- https://virtualdj.com/manuals/virtualdj/interface/database/geniusdj.html
- https://virtualdj.com/manuals/virtualdj/interface/database/geniusdj/livefeedback.html
- https://virtualdj.com/manuals/virtualdj/interface/database/aiprompt.html
- https://virtualdj.com/manuals/virtualdj/interface/browser/filelist.html
- https://virtualdj.com/manuals/virtualdj/interface/browser/fileinfo.html
- https://virtualdj.com/manuals/virtualdj/interface/browser/toolbar.html
- https://virtualdj.com/manuals/virtualdj/interface/browser/folderlist.html
- https://virtualdj.com/manuals/virtualdj/interface/browser/sideview/sidelist.html
- https://virtualdj.com/manuals/virtualdj/interface/browser/sideview/remixes.html
- https://virtualdj.com/manuals/virtualdj/interface/mixer/audio.html
- https://virtualdj.com/manuals/virtualdj/interface/stems2.html
- https://virtualdj.com/manuals/virtualdj/interface/topsection/appcontrols/sandbox.html
- https://virtualdj.com/manuals/virtualdj/settings/record.html

Test names are in `tests/test_lean_booth*.py` (`base`, `ctl`, `up`, `run`, `ot` abbreviate the files). "A/p", "A/r" and "Bproof" name
throw-away renders made while writing the table; they are not in the repository.
