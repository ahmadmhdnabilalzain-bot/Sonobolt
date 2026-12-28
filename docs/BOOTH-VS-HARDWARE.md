# The booth against real DJ hardware

Every control on a player, a mixer, a scratch controller and an all-in-one controller, from the makers' own
manuals (read as documents; the wording here is ours, with the printed page), beside what does the same in our
booth and the test that shows it. The software comparison is in [SONOBOLT-VS-PRO.md](SONOBOLT-VS-PRO.md).

Verdicts: **SAME** the booth does it; **BETTER** it does more; **WORSE** it does part of it (what lacks is named);
**MISSING** it does not; **NOT NEEDED** there is nothing for it to do here (the reason is named). A row is one
control, so one booth function answers several rows. A test is written `file::name`: `tests/test_lean_booth_<file>.py::test_<name>` (`booth` is `tests/test_lean_booth.py`).
What a test shows is that the function does what is written, measured on made-up sound or on the booth's own
files; it does not show that it sounds like the unit, and nothing here was judged by ear. Rows about saved
cues and loops, search, crates, history and grid repair make no sound: their tests check the written data.

| device | rows | SAME | BETTER | WORSE | MISSING | NOT NEEDED |
|---|---|---|---|---|---|---|
| CDJ-3000 (player) | 191 | 109 | 1 | 1 | 0 | 80 |
| DJM-A9 (mixer) | 220 | 61 | 1 | 7 | 1 | 150 |
| DDJ-REV7 (scratch controller) | 251 | 145 | 1 | 6 | 0 | 99 |
| DDJ-FLX10 (all-in-one controller) | 266 | 132 | 3 | 8 | 0 | 123 |
| all | 928 | 447 | 6 | 22 | 1 | 452 |

## What is worse or missing

| what | verdict | rows | what lacks |
|---|---|---|---|
| Tempo range (WIDE, ±50 %) | WORSE | 3 | no further than half or one and a half times; a deck's WIDE goes from stopped to double |
| Drums alone, bass alone (stems, Part ISO, FX part) | WORSE | 4 | decided so by the owner (DJAI-626): kick, bass and percussion are one file, three files per song; take the bass out with the low EQ or a filter |
| Effects on one frequency band | WORSE | 3 | roll, gate, flanger, phaser and the other effects cannot be kept to low, mid or high (a part can be chosen instead) |
| Overdubbing loop (Helix) | WORSE | 3 | no held loop that takes new sound on top as it goes round |
| Endless rising tone (Mobius) | WORSE | 4 | no endlessly rising tone; a riser climbs once |
| Fader synth (saw, square, ridden pitch) | WORSE | 3 | one plain tone only: no saw or square shapes, no pitch ridden by a fader |
| One level for all shots | WORSE | 2 | no one level over all shots at once |
| Left-right balance of the master | MISSING | 1 | no left-right balance of the whole mix |

## CDJ-3000 (player)

Manual: <https://downloads.support.alphatheta.com/manuals/dj-players/CDJ-3000/CDJ-3000_DRI1586A_manual.pdf>

| control | page | what it does | verdict | in our booth, or why not | test |
|---|---|---|---|---|---|
| **transport** | | | | | |
| PLAY/PAUSE button | 46 | Starts the loaded track when paused, pauses it when playing. | SAME | play "at" + "bars"; "stops" | hardware::play_starts_at_the_written_place_and_stops_there |
| PLAY/PAUSE button (Slip on, Vinyl mode) | 64 | Pauses audibly while the hidden playback position keeps advancing. | SAME | write the detour, then play on at the bar the song would have reached | hardware::after_a_detour_the_song_is_where_it_would_have_been |
| SEARCH back/forward buttons | 47 | Held during play, rewinds or fast-forwards until released. | SAME | play "from": any song bar, fractional | hardware::play_starts_at_the_written_place_and_stops_there |
| SEARCH back/forward buttons (paused) | 47 | Moves the paused position in fine steps. | SAME | play "from": any song bar, fractional | hardware::play_starts_at_the_written_place_and_stops_there |
| TRACK SEARCH next button | 47 | Jumps to the start of the following track. | SAME | the next play names the next song | booth::a_song_left_alone_is_its_own_mix |
| TRACK SEARCH previous button | 47 | Returns to current track start; press twice for the previous track. | SAME | play "from": any song bar, fractional | hardware::play_starts_at_the_written_place_and_stops_there |
| DIRECTION lever: FWD | 14 | Normal forward playback position of the lever. | SAME | play "at" + "bars"; "stops" | hardware::play_starts_at_the_written_place_and_stops_there |
| DIRECTION lever: REV | 46 | Plays the track backwards, also reversing jog rotation behaviour. | SAME | play "reverse": true | controls::reverse_plays_the_same_frames_backwards |
| DIRECTION lever: SLIP REV | 64 | Reverses while hidden playback continues forward, even with Slip mode off. | SAME | forward, a reversed play, forward again where the song would be | hardware::a_reversed_slice_between_two_forward_plays_is_the_censor_button |
| **jog** | | | | | |
| JOG MODE button | 49 | Toggles between Vinyl and CDJ jog behaviour. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| Vinyl mode | 49 | Touching the platter top stops audio; turning while touching scratches. | SAME | "scratches": record moves in ms with shapes, fader openings | turntable::a_written_bar_is_exactly_one_bar_and_every_note_and_fader_is_on_time<br>controls::a_scratch_in_the_mix_keeps_its_note_on_the_beat |
| CDJ mode | 49 | Platter never stops or scratches; used mainly for bending speed. | SAME | "bend", "nudge_ms", "ride" | own_tempo::a_bend_pushes_the_record_on_and_it_stays_there<br>combined::nudge_moves_the_whole_play_by_its_milliseconds_with_a_loop_and_a_brake |
| Jog outer ring turn (playing) | 49 | Temporarily speeds up clockwise or slows counterclockwise. | SAME | "bend", "nudge_ms", "ride" | own_tempo::a_bend_pushes_the_record_on_and_it_stays_there<br>combined::nudge_moves_the_whole_play_by_its_milliseconds_with_a_loop_and_a_brake |
| Jog top turn (CDJ mode, playing) | 49 | Bends pitch the same way as turning the outer ring. | SAME | "bend", "nudge_ms", "ride" | own_tempo::a_bend_pushes_the_record_on_and_it_stays_there<br>combined::nudge_moves_the_whole_play_by_its_milliseconds_with_a_loop_and_a_brake |
| Jog top press (Vinyl mode) | 49 | Holds playback; releasing lets the track run normally again. | SAME | a scratch move of shape stop, or the play ends and the next one resumes | turntable::a_written_bar_is_exactly_one_bar_and_every_note_and_fader_is_on_time |
| Jog top press and turn (Vinyl mode) | 49 | Scratches the track by hand. | SAME | "scratches": record moves in ms with shapes, fader openings | turntable::a_written_bar_is_exactly_one_bar_and_every_note_and_fader_is_on_time<br>controls::a_scratch_in_the_mix_keeps_its_note_on_the_beat |
| Jog top scratch with Slip on | 64 | Scratching while the underlying track position keeps running silently. | SAME | write the detour, then play on at the bar the song would have reached | hardware::after_a_detour_the_song_is_where_it_would_have_been |
| Jog turn (paused) | 49 | Frame search: nudges the paused position finely. | SAME | play "from": any song bar, fractional | hardware::play_starts_at_the_written_place_and_stops_there |
| Jog turn while holding SEARCH | 49 | Winds through the track much faster. | SAME | play "from": any song bar, fractional | hardware::play_starts_at_the_written_place_and_stops_there |
| Jog turn while holding TRACK SEARCH | 49 | Skips quickly through tracks in the direction turned. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| JOG ADJUST knob | 50 | Sets platter resistance; clockwise makes it heavier. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| VINYL SPEED ADJ. TOUCH/BRAKE knob | 50 | Sets slow-down and/or restart ramp speed, depending on the utility choice. | SAME | "brake" {at, beats}; fx "pitch.brake" | upgrade::a_brake_or_spinback_takes_the_whole_deck_and_then_it_is_silent<br>fx_more::brake_slows_to_a_stop_and_stays_silent_until_the_span_ends |
| **cue** | | | | | |
| CUE button (paused) | 51 | Stores the current paused position as the cue point. | SAME | the place is written as "from"; playing it again is another play | hardware::a_cue_held_for_a_beat_sounds_that_beat_and_stops |
| CUE button (playing) | 51 | Jumps back to the cue point and pauses there. | SAME | the place is written as "from"; playing it again is another play | hardware::a_cue_held_for_a_beat_sounds_that_beat_and_stops |
| CUE button (hold at cue point) | 52 | Cue sampler: plays from the cue only while held. | SAME | the place is written as "from"; playing it again is another play | hardware::a_cue_held_for_a_beat_sounds_that_beat_and_stops |
| LOOP IN/CUE button (playing, set cue) | 51 | Marks a new cue point on the fly, replacing the previous one. | SAME | notes cue BAR NAME COMMENT / forget; listed for the DJ | shelf::marks_cues_and_loops_are_kept_and_shown |
| CUE/LOOP CALL back/forward buttons | 52 | Steps to a saved cue or loop point. | SAME | notes cue BAR NAME COMMENT / forget; listed for the DJ | shelf::marks_cues_and_loops_are_kept_and_shown |
| MEMORY button (cue) | 52 | Saves the current cue point to storage. | SAME | notes cue BAR NAME COMMENT / forget; listed for the DJ | shelf::marks_cues_and_loops_are_kept_and_shown |
| DELETE button (cue) | 53 | Erases the saved cue point currently called up. | SAME | notes cue BAR NAME COMMENT / forget; listed for the DJ | shelf::marks_cues_and_loops_are_kept_and_shown |
| TIME MODE/AUTO CUE button (hold) | 53 | Toggles automatic cueing at the first sound, skipping leading silence. | SAME | cue points in the song text: sections, drops, breaks, bar before the voice | sounds::cue_points_say_where_sections_drops_and_the_voice_are |
| **loop** | | | | | |
| LOOP IN/CUE button (loop start) | 54 | Marks where a manual loop begins. | SAME | play "loop": bars | booth::a_loop_repeats_the_same_beats_without_a_click |
| LOOP OUT button | 54 | Marks the loop end and starts looping. | SAME | play "loop": bars | booth::a_loop_repeats_the_same_beats_without_a_click |
| LOOP IN/CUE button (during loop) | 55 | IN ADJUST: fine-tune loop start with jog or SEARCH; press again to resume. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| LOOP OUT button (during loop) | 55 | OUT ADJUST: fine-tune loop end with jog or SEARCH; press again to resume. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| 4 BEAT LOOP button (playing) | 54 | Instantly loops four beats from the press point. | SAME | play "loop": bars | booth::a_loop_repeats_the_same_beats_without_a_click |
| 4 BEAT LOOP (1/2X) button (during loop) | 56 | Halves the loop length with each press. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| 8 BEAT LOOP button (playing) | 54 | Instantly loops eight beats from the press point. | SAME | play "loop": bars | booth::a_loop_repeats_the_same_beats_without_a_click |
| 8 BEAT LOOP (2X) button (during loop) | 56 | Doubles the loop length with each press. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| CUE/LOOP CALL back button (during loop) | 56 | Halves the active loop. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| CUE/LOOP CALL forward button (during loop) | 56 | Doubles the active loop. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| LOOP RELOOP/EXIT button (during loop) | 56 | Leaves the loop and carries on playing. | SAME | play "loop": bars | booth::a_loop_repeats_the_same_beats_without_a_click |
| LOOP RELOOP/EXIT button (after exit) | 56 | Returns to the loop start and loops again. | SAME | play "loop": bars | booth::a_loop_repeats_the_same_beats_without_a_click |
| MEMORY button (loop) | 57 | Saves the set loop points. | SAME | notes loop BAR BARS NAME | shelf::marks_cues_and_loops_are_kept_and_shown |
| CUE/LOOP CALL buttons (saved loop) | 57 | Recalls a stored loop on the loaded track. | SAME | notes loop BAR BARS NAME | shelf::marks_cues_and_loops_are_kept_and_shown |
| DELETE button (loop) | 57 | Erases the recalled saved loop. | SAME | notes loop BAR BARS NAME | shelf::marks_cues_and_loops_are_kept_and_shown |
| Active Loop | 56 | A rekordbox-flagged saved loop engages automatically when playback passes it. | NOT NEEDED | guards a live player against dead air: a written mix is checked whole before it is rendered |  |
| Emergency Loop | 57 | Auto-loops if the next track fails to start; load a track to cancel. | NOT NEEDED | guards a live player against dead air: a written mix is checked whole before it is rendered |  |
| Touch screen BEAT LOOP | 55 | Opens beat-length choices; touching one starts that loop. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| Touch screen BEAT LOOP (Slip on, hold) | 64 | Loops while the number is held, then rejoins the hidden position. | SAME | write the detour, then play on at the bar the song would have reached | hardware::after_a_detour_the_song_is_where_it_would_have_been |
| Loop playback with Slip on | 64 | Underlying track keeps advancing silently while looping. | SAME | write the detour, then play on at the bar the song would have reached | hardware::after_a_detour_the_song_is_where_it_would_have_been |
| **hot cue** | | | | | |
| HOT CUE A-H buttons (empty pad) | 58 | Stores the current point, up to eight per track. | SAME | any number of places, each a play "from" it | hardware::play_starts_at_the_written_place_and_stops_there |
| HOT CUE A-H buttons (empty pad, during loop) | 58 | Stores the running loop on the pad. | SAME | notes loop BAR BARS NAME | shelf::marks_cues_and_loops_are_kept_and_shown |
| HOT CUE A-H buttons (set pad) | 59 | Jumps to the stored point and plays. | SAME | any number of places, each a play "from" it | hardware::play_starts_at_the_written_place_and_stops_there |
| HOT CUE A-H buttons (Slip on, hold) | 64 | Plays from the point while held, then returns to the hidden position. | SAME | write the detour, then play on at the bar the song would have reached | hardware::after_a_detour_the_song_is_where_it_would_have_been |
| CALL/DELETE + HOT CUE pad | 59 | Clears that pad's stored hot cue. | SAME | notes cue BAR NAME COMMENT / forget; listed for the DJ | shelf::marks_cues_and_loops_are_kept_and_shown |
| CALL/DELETE button (auto load off) | 60 | Enters recall mode; stored pads blink until pressed or mode exits. | SAME | notes cue BAR NAME COMMENT / forget; listed for the DJ | shelf::marks_cues_and_loops_are_kept_and_shown |
| Blinking HOT CUE pad (recall mode) | 60 | Loads that saved hot cue onto the pad. | SAME | notes cue BAR NAME COMMENT / forget; listed for the DJ | shelf::marks_cues_and_loops_are_kept_and_shown |
| HOT CUE pad lights | 58 | Colour shows cue or loop content; unlit means empty. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| LOOP RELOOP/EXIT button (hot cue loop) | 59 | Exits a loop launched from a pad. | SAME | play "loop": bars | booth::a_loop_repeats_the_same_beats_without_a_click |
| Hot Cue Bank selection | 42 | Choosing a rekordbox bank loads its points onto pads A-H; not editable here. | SAME | notes cue BAR NAME COMMENT / forget; listed for the DJ | shelf::marks_cues_and_loops_are_kept_and_shown |
| **performance** | | | | | |
| SLIP button | 65 | Toggles Slip; lit when on, blinks while in use, loading a track cancels. | SAME | write the detour, then play on at the bar the song would have reached | hardware::after_a_detour_the_song_is_where_it_would_have_been |
| QUANTIZE button | 61 | Toggles snapping of cue, loop and hot cue points to the nearest beat. | SAME | every place is a bar number on the grid; off the grid by writing a fraction | booth::a_part_goes_off_and_comes_back_on_its_beat |
| BEAT JUMP back/forward buttons (playing) | 62 | Jumps the preset number of beats backwards or forwards. | SAME | the next play's "from" moved by the jump, any size | hardware::a_beat_jump_is_the_next_play_one_beat_on |
| BEAT JUMP buttons (during loop) | 62 | Shifts the whole loop by the preset beats. | SAME | the next play's "from" moved by the jump, any size | hardware::a_beat_jump_is_the_next_play_one_beat_on |
| CALL/DELETE + BEAT JUMP buttons | 62 | Changes the jump size in beats. | SAME | the next play's "from" moved by the jump, any size | hardware::a_beat_jump_is_the_next_play_one_beat_on |
| Touch screen BEAT JUMP | 62 | Opens size choices; touching one jumps that many beats, moving any loop. | SAME | the next play's "from" moved by the jump, any size | hardware::a_beat_jump_is_the_next_play_one_beat_on |
| MASTER button | 66 | Makes this player the tempo and beat reference for sync. | SAME | "tempo": [[bar, BPM]], glides and jumps | controls::the_hits_follow_the_mix_tempo_through_jumps_and_glides |
| BEAT SYNC/INST.DOUBLES button (press) | 66 | Toggles matching tempo and beat position to the sync master. | BETTER | every play is locked in tempo and phase to the grid | booth::a_song_at_another_tempo_lands_on_the_beats_of_the_mix |
| BEAT SYNC/INST.DOUBLES button (hold) | 67 | Copies the master's track and position onto this player. | SAME | a second play of the same song at the same place | hardware::two_decks_hold_the_same_song_at_the_same_place |
| KEY SYNC button | 69 | Shifts key to the nearest compatible match with the master; press again resets. | SAME | the song list says which key move fits | upgrade::the_sheet_says_which_key_move_makes_two_songs_go_together |
| Touch screen KEY SHIFT minus/plus | 70 | Moves the key down or up one semitone per press. | SAME | "key": semitones, fractions too | controls::key_moves_the_pitch_and_not_the_drums |
| Touch screen KEY SHIFT RESET | 70 | Restores the original key. | SAME | "key": semitones, fractions too | controls::key_moves_the_pitch_and_not_the_drums |
| **tempo** | | | | | |
| TEMPO slider | 47 | Raises playback speed toward plus, lowers it toward minus. | SAME | "tempo": [[bar, BPM]], glides and jumps | controls::the_hits_follow_the_mix_tempo_through_jumps_and_glides |
| TEMPO slider (after sync turned off) | 66 | Stays inactive until moved to match the current BPM. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| TEMPO range button | 47 | Cycles range 6, 10, 16 percent and WIDE (up to 100). | WORSE | a play runs 0.84 to 1.16 times, 0.5 to 1.5 with "wide"; no further than half or one and a half times; a deck's WIDE goes from stopped to double | upgrade::wide_lifts_the_key_and_tempo_limits_and_says_so |
| TEMPO RESET button | 47 | Plays at original speed regardless of slider position. | SAME | "tempo": [[bar, BPM]], glides and jumps | controls::the_hits_follow_the_mix_tempo_through_jumps_and_glides |
| MASTER TEMPO button | 48 | Keeps pitch constant while tempo changes; press again to disable. | SAME | on by itself above a 2 % move; drums keep their pitch | booth::the_beat_keeps_its_pitch_and_its_hits_at_another_tempo<br>controls::under_two_percent_the_pitch_follows_the_tempo_as_on_a_deck |
| MASTER TEMPO button (after Key Sync) | 69 | Returns the track to its original key. | SAME | "key": semitones, fractions too | controls::key_moves_the_pitch_and_not_the_drums |
| **waveform screen** | | | | | |
| Touch overall waveform (paused or platter held) | 46 | Plays from the touched spot; slide to move quickly. | SAME | play "from": any song bar, fractional | hardware::play_starts_at_the_written_place_and_stops_there |
| Touch overall waveform (playing) | 48 | Touch Cue: previews that spot in headphones without changing main output. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| Touch overall waveform (countdown) | 21 | Shows bars and beats from playhead to the touched spot. | SAME | the DJ asks to "look" at bars: numbers to sixteenths | tools::zoom_shows_sixteenths |
| Touch waveform/phase meter area | 22 | Switches between beat waveform and phase meter. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Track info (i) icon | 22 | Shows detailed information about the loaded track. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| Rotary selector turn (Zoom mode) | 22 | Zooms the waveform in or out. | SAME | the DJ asks to "look" at bars: numbers to sixteenths | tools::zoom_shows_sixteenths |
| Rotary selector hold | 68 | Toggles between Zoom and Grid Adjust modes. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Rotary selector turn (Grid Adjust) | 68 | Shifts the beatgrid. | SAME | deck.fix: shift beats or ms, half, double, typed BPM, pins, lock | upgrade::a_wrong_grid_is_put_right_in_one_step_and_the_opposite_step_puts_it_back<br>upgrade::bar_1_moves_by_milliseconds_too |
| Touch SNAP GRID(CUE) | 68 | Moves the grid's first beat onto a cue point. | SAME | deck.fix: shift beats or ms, half, double, typed BPM, pins, lock | upgrade::a_wrong_grid_is_put_right_in_one_step_and_the_opposite_step_puts_it_back<br>upgrade::bar_1_moves_by_milliseconds_too |
| Touch SHIFT GRID | 68 | Applies adjustments made during sync, such as pitch bend, to the grid. | SAME | deck.fix: shift beats or ms, half, double, typed BPM, pins, lock | upgrade::a_wrong_grid_is_put_right_in_one_step_and_the_opposite_step_puts_it_back<br>upgrade::bar_1_moves_by_milliseconds_too |
| Touch half-beat grid arrows | 68 | Moves the grid half a beat either way. | SAME | deck.fix: shift beats or ms, half, double, typed BPM, pins, lock | upgrade::a_wrong_grid_is_put_right_in_one_step_and_the_opposite_step_puts_it_back<br>upgrade::bar_1_moves_by_milliseconds_too |
| Touch grid RESET | 68 | Restores the original beatgrid. | SAME | deck.fix: shift beats or ms, half, double, typed BPM, pins, lock | upgrade::a_wrong_grid_is_put_right_in_one_step_and_the_opposite_step_puts_it_back<br>upgrade::bar_1_moves_by_milliseconds_too |
| **browse** | | | | | |
| SOURCE button | 35 | Lists connected devices so one can be chosen. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| BROWSE button | 19 | Opens the library browser. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| TAG LIST button | 19 | Opens the tag list view. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| PLAYLIST button | 19 | Opens the playlists view. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| SEARCH button | 36 | Opens keyword search with on-screen keyboard; rekordbox libraries only. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| Rotary selector turn (lists) | 24 | Moves the highlight. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| Rotary selector press | 24 | Confirms: opens a folder or loads the highlighted track. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| Rotary selector hold (alphabetical list) | 37 | Alphabet Jump: turning skips by first character. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| Rotary selector hold (other lists) | 37 | Page Jump: turning skips page by page. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| BACK button (press) | 25 | Goes up one level. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| BACK button (hold) | 25 | Returns to the top level. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| Touch list item | 25 | First touch highlights, second opens folder or offers LOAD. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| Touch LOAD | 25 | Loads the highlighted track. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| Touch back arrow | 19 | Goes up one level. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| Touch PREVIEW | 19 | Shows or hides preview waveforms in the list. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Touch preview waveform | 40 | Auditions the track from that point in headphones before loading. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| Touch font size | 19 | Changes list text size. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Touch INFO | 20 | Shows or hides details of the highlighted track. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| Touch list title row | 20 | Sorts the list. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| Touch sub-column icon | 20 | Picks which extra column is shown. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| MENU/UTILITY button (press on waveform screen) | 36 | Opens or closes the recently played track list. | SAME | history.json: mixes each song was in | shelf::history_counts_a_mix_once_and_the_track_list_has_times |
| MENU/UTILITY button (playlist category) | 41 | Can turn track names green as played, adding them to History. | SAME | history.json: mixes each song was in | shelf::history_counts_a_mix_once_and_the_track_list_has_times |
| MENU/UTILITY button (History list) | 41 | Opens deletion menu: remove selected history or all. | SAME | history.json: mixes each song was in | shelf::history_counts_a_mix_once_and_the_track_list_has_times |
| TRACK FILTER/EDIT button (press) | 38 | Applies the current filter to the track list. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| TRACK FILTER/EDIT button (hold) | 39 | Opens the filter editor. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| Filter: MASTER PLAYER | 39 | Copies BPM and key from the master player's track. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| Filter: check boxes | 39 | Enable individual filter conditions. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| Filter: BPM buttons and RESET | 39 | Steps target BPM by 1 or 10; reset gives 130. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| Filter: RANGE | 39 | Sets BPM tolerance from 0 to 6 percent. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| Filter: KEY | 39 | Limits results to related keys. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| Filter: RATING | 39 | Limits results by star rating. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| Filter: COLOR | 39 | Limits results by colour label. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| Filter: My Tag AND/OR | 39 | Sets how tags within one category combine; categories always combine with AND. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| Filter: My Tag selection | 39 | Picks rekordbox tags to filter by. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| Filter: RESET (hold) | 39 | Returns all filter conditions to defaults. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| Filter: BPM/KEY and MY TAG tabs | 39 | Switch between the two filter types. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| TAG TRACK/REMOVE button (press) | 43 | Adds highlighted or loaded track to the tag list (maximum 100). | SAME | booth.shelf crates | shelf::search_filters_and_crates |
| TAG TRACK/REMOVE button (press, already tagged) | 44 | Removes the track from the tag list from browse or waveform screens. | SAME | booth.shelf crates | shelf::search_filters_and_crates |
| TAG TRACK/REMOVE button (hold, tag list screen) | 43 | Removes the highlighted track from the tag list. | SAME | booth.shelf crates | shelf::search_filters_and_crates |
| TAG LIST MENU: REMOVE ALL TRACKS | 44 | Empties the tag list; reached via MENU/UTILITY. | SAME | booth.shelf crates | shelf::search_filters_and_crates |
| TAG LIST MENU: CREATE PLAYLIST | 45 | Turns tagged rekordbox tracks into a playlist. | SAME | booth.shelf crates | shelf::search_filters_and_crates |
| History recording | 41 | Automatically logs tracks played about a minute to the storage device. | SAME | history.json: mixes each song was in | shelf::history_counts_a_mix_once_and_the_track_list_has_times |
| **utility** | | | | | |
| MENU/UTILITY button (hold) | 73 | Opens the utility settings screen; a press closes it. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| SHORTCUT button | 79 | Opens or closes the quick settings screen. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| LOAD LOCK | 74 | Optionally blocks loading a new track while one plays. | NOT NEEDED | guards a live player against dead air: a written mix is checked whole before it is rendered |  |
| QUANTIZE BEAT VALUE | 74 | Snap resolution: 1/8, 1/4, 1/2 or 1 beat. | SAME | every place is a bar number on the grid; off the grid by writing a fraction | booth::a_part_goes_off_and_comes_back_on_its_beat |
| BEAT JUMP BEAT VALUE | 74 | Jump size from half a beat to 64 beats. | SAME | the next play's "from" moved by the jump, any size | hardware::a_beat_jump_is_the_next_play_one_beat_on |
| HOT CUE AUTO LOAD | 59 | Recalls hot cues on load: always, per rekordbox flag, or never. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| AUTO CUE LEVEL | 74 | Silence threshold for auto cue, or use the earliest saved cue. | SAME | cue points in the song text: sections, drops, breaks, bar before the voice | sounds::cue_points_say_where_sections_drops_and_the_voice_are |
| VINYL SPEED ADJUST | 50 | Chooses whether the knob affects stopping, restarting, or both. | SAME | "brake" {at, beats}; fx "pitch.brake" | upgrade::a_brake_or_spinback_takes_the_whole_deck_and_then_it_is_silent<br>fx_more::brake_slows_to_a_stop_and_stays_silent_until_the_span_ends |
| PLAY MODE | 75 | Stop after each track, or continue to the next automatically. | NOT NEEDED | guards a live player against dead air: a written mix is checked whole before it is rendered |  |
| **setup/display** | | | | | |
| HOT CUE COLOR | 74 | Toggles custom pad colours versus the standard ones. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| TIME MODE/AUTO CUE button (press) | 15 | Switches time readout between elapsed and remaining. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| USB STOP button (hold) | 34 | Safely stops the USB device before removal. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Power button | 17 | Turns the unit on or off. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| SD memory card slot | 33 | Holds an SD card with music and data. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| SD memory card indicator | 15 | Blinks during card access; do not remove then. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| USB port (top) | 34 | Connects a USB storage device. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| USB indicator | 15 | Blinks during USB access or over-current fault. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| SOURCE indicator | 15 | Lights in the device's colour, or in standby. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| VINYL/CDJ indicator | 16 | Shows which jog mode is active. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| TEMPO RESET indicator | 16 | Lit while tempo reset is on. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Jog ring illumination | 16 | Light ring around the jog wheel. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Jog display | 26 | Shows artwork, playhead position, cue markers, and Slip, Sync, Vinyl, Master status. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Waveform screen readouts | 21 | Shows waveforms, beat countdown, time, BPM, key, tempo and status indicators. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| AUDIO OUT L/R terminals | 17 | Analogue RCA stereo output. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| DIGITAL OUT terminal | 17 | Coaxial digital audio output. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| AC IN | 17 | Mains power input. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| LINK terminal | 17 | LAN connection for PRO DJ LINK. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| USB port (rear) | 17 | Cable connection to a computer. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Kensington security slot | 17 | Anchor point for a lock cable. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| SOURCE screen CONTROL MODE | 72 | Uses the unit to control computer DJ software over MIDI/HID. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| SOURCE screen BACKGROUND COLOR | 18 | Colour-codes a storage device on icons and indicators. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| SOURCE screen MY SETTINGS LOAD | 18 | Recalls settings saved on the storage device. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| SHORTCUT: WAVEFORM/PHASE METER | 80 | Chooses which display appears on the waveform screen. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| SHORTCUT: HOT CUE AUTO LOAD, brightness, beat values | 80 | Quick access to the matching utility settings. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| SHORTCUT: Device information | 80 | Shows the selected device and its name. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| SHORTCUT: WAVEFORM COLOR | 80 | Blue, RGB or three-band waveform colouring. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| SHORTCUT: WAVEFORM CURRENT POSITION | 80 | Places the playhead centre or left. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| SHORTCUT: MY SETTINGS SAVE | 81 | Writes current settings to SD or USB. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| SHORTCUT: MY SETTINGS LOAD | 82 | Applies saved settings; not possible while a track plays. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| LCD BRIGHTNESS | 75 | Touchscreen brightness, five levels. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| JOG LCD BRIGHTNESS | 75 | Jog display brightness, five levels. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| LANGUAGE | 75 | Chooses the interface language. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| SCREEN SAVER | 75 | Toggles the idle screen saver. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| TOUCH DISPLAY CALIBRATION | 75 | Recalibrates touch position by touching on-screen crosses. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| SLIP FLASHING | 76 | Whether Slip-capable buttons blink when Slip is enabled. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| ON AIR DISPLAY | 76 | Toggles on-air indication with a compatible mixer. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| JOG RING BRIGHTNESS | 76 | Ring light off, dim or bright. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| JOG RING INDICATOR | 76 | Ring blinks when the track is nearly over. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| PLAYER No. | 76 | Player ID, auto or 1-6; locked while storage is inserted. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| DUPLICATION | 76 | Copies settings to other linked players that are not playing. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| MIDI CHANNEL | 76 | MIDI channel 1-16 for software control. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| AUTO STANDBY | 78 | Sleeps after four idle hours with no devices or links. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| OUTPUT ATT. | 77 | Lowers output level by up to 12 dB. | SAME | "trim_db" on each play | upgrade::trim_and_a_12_db_eq_boost_are_played_as_written |
| HISTORY NAME | 77 | Names history lists, up to 32 characters. | SAME | history.json: mixes each song was in | shelf::history_counts_a_mix_once_and_the_track_list_has_times |
| DEFAULT | 77 | Restores factory values for copyable settings; unavailable during playback. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| VERSION No. | 77 | Shows software version. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| IP ADDRESS | 77 | Shows network address. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| SERIAL No. | 77 | Shows serial number. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| LICENSE | 77 | Shows licence information. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |

## DJM-A9 (mixer)

Manual: <https://downloads.support.alphatheta.com/manuals/DJM_A9_DRI1785B_manual.pdf>

| control | page | what it does | verdict | in our booth, or why not | test |
|---|---|---|---|---|---|
| **channel** | | | | | |
| Input selector switch (CH 1-4) | 24 | Chooses which source feeds each channel strip. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Input position: Bluetooth | 25 | Feeds the channel from a wirelessly paired computer or mobile device. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Input position: USB A / B | 25 | Feeds the channel from a computer on either USB port. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Input position: DIGITAL | 25 | Takes the coaxial digital input, normally from a multi player. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Input position: LINE | 25 | Takes the analogue line-level input. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Input position: PHONO | 25 | Takes the turntable input. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Input position: RETURN | 25 | Brings the external effects unit's return onto this channel. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Input position: mobile USB | 25 | Brings the MULTI I/O mobile device's effected sound onto this channel. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| TRIM knob | 25 | Sets the channel's input gain. | SAME | "trim_db" on each play | upgrade::trim_and_a_12_db_eq_boost_are_played_as_written |
| Channel level meter | 25 | Shows signal level ahead of the channel fader. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| EQ/ISO HI knob | 25 | Cuts or boosts highs, listed as -26 to +6 dB. | SAME | moves "low", "mid", "high" -60 to +12 dB | controls::a_band_of_the_eq_kills_its_own_band_only<br>upgrade::trim_and_a_12_db_eq_boost_are_played_as_written |
| EQ/ISO MID knob | 25 | Cuts or boosts mids, listed as -26 to +6 dB. | SAME | moves "low", "mid", "high" -60 to +12 dB | controls::a_band_of_the_eq_kills_its_own_band_only<br>upgrade::trim_and_a_12_db_eq_boost_are_played_as_written |
| EQ/ISO LOW knob | 25 | Cuts or boosts lows, listed as -26 to +6 dB. | SAME | moves "low", "mid", "high" -60 to +12 dB | controls::a_band_of_the_eq_kills_its_own_band_only<br>upgrade::trim_and_a_12_db_eq_boost_are_played_as_written |
| CUE A button | 32 | Sends the channel to headphone output A for monitoring. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| CUE B button | 32 | Sends the channel to headphone output B for monitoring. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| Beat FX indicator (channel) | 25 | Lit on whichever channel Beat FX is assigned to. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Channel fader | 25 | Sets channel output volume, up louder, following the selected curve. | SAME | "level" moves with shapes (linear, scurve, slow, fast, hold) | controls::a_level_is_what_was_asked<br>upgrade::a_move_goes_the_way_its_shape_says |
| **crossfader/fader curve** | | | | | |
| CROSSFADER ASSIGN switch: A | 25 | Routes the channel to the left side of the crossfader. | SAME | "crossfader" {a, b, points, curve} | crossfader::a_juggle_is_one_line_and_each_side_is_heard_alone |
| CROSSFADER ASSIGN switch: THRU | 26 | Makes the channel ignore the crossfader. | SAME | "crossfader" {a, b, points, curve} | crossfader::a_juggle_is_one_line_and_each_side_is_heard_alone |
| CROSSFADER ASSIGN switch: B | 26 | Routes the channel to the right side of the crossfader. | SAME | "crossfader" {a, b, points, curve} | crossfader::a_juggle_is_one_line_and_each_side_is_heard_alone |
| Crossfader | 26 | Blends the channels assigned to sides A and B. | SAME | "crossfader" {a, b, points, curve} | crossfader::a_juggle_is_one_line_and_each_side_is_heard_alone |
| CH FADER curve switch | 26 | Picks how channel volume rises over fader travel. | SAME | "level" moves with shapes (linear, scurve, slow, fast, hold) | controls::a_level_is_what_was_asked<br>upgrade::a_move_goes_the_way_its_shape_says |
| Channel curve: late rise | 26 | Most of the volume increase happens near the top of travel. | SAME | "level" moves with shapes (linear, scurve, slow, fast, hold) | controls::a_level_is_what_was_asked<br>upgrade::a_move_goes_the_way_its_shape_says |
| Channel curve: even rise | 26 | Volume increases progressively across the whole travel. | SAME | "level" moves with shapes (linear, scurve, slow, fast, hold) | controls::a_level_is_what_was_asked<br>upgrade::a_move_goes_the_way_its_shape_says |
| Channel curve: early rise | 26 | Volume increases sharply just off the bottom position. | SAME | "level" moves with shapes (linear, scurve, slow, fast, hold) | controls::a_level_is_what_was_asked<br>upgrade::a_move_goes_the_way_its_shape_says |
| CROSSFADER curve switch | 26 | Picks how the two crossfader sides trade level. | SAME | curve "cut" or "blend"; any other shape as level moves | crossfader::a_blend_holds_the_power |
| Crossfader curve: sharp cut | 26 | Opposite side comes in abruptly as soon as the fader leaves an end. | SAME | curve "cut" or "blend"; any other shape as level moves | crossfader::a_blend_holds_the_power |
| Crossfader curve: intermediate | 27 | Behaviour halfway between the gradual blend and the sharp cut. | SAME | curve "cut" or "blend"; any other shape as level moves | crossfader::a_blend_holds_the_power |
| Crossfader curve: gradual blend | 27 | One side fades up while the other fades down smoothly. | SAME | curve "cut" or "blend"; any other shape as level moves | crossfader::a_blend_holds_the_power |
| **isolator/EQ** | | | | | |
| EQ CURVE switch | 26 | Makes the three band knobs act as isolator or equaliser for the channels. | SAME | -60 dB kills a band; "eq_hz" moves the crossovers | controls::a_band_of_the_eq_kills_its_own_band_only<br>upgrade::the_eq_crossover_can_be_moved |
| EQ CURVE: ISO | 47 | Isolator mode; panel drawing marks full cut (minus infinity) on the band knobs. | SAME | -60 dB kills a band; "eq_hz" moves the crossovers | controls::a_band_of_the_eq_kills_its_own_band_only<br>upgrade::the_eq_crossover_can_be_moved |
| EQ CURVE: EQ | 47 | Equaliser mode; cut stops at -26 dB, boost reaches +6 dB. | SAME | -60 dB kills a band; "eq_hz" moves the crossovers | controls::a_band_of_the_eq_kills_its_own_band_only<br>upgrade::the_eq_crossover_can_be_moved |
| **master** | | | | | |
| MASTER LEVEL knob | 26 | Sets main output volume. | SAME | master "level"; the peak is held at -1 dBTP | upgrade::the_master_moves_and_compressor_act_on_the_whole_mix<br>controls::the_master_keeps_the_true_peak_under_minus_one |
| CLIP indicator | 26 | Warns that the analogue master outputs are overloading. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Master level meter | 26 | Shows level going to both analogue and digital master outputs. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| **booth** | | | | | |
| BOOTH EQ HI knob | 33 | Booth monitor treble, -12 to +6 dB. | NOT NEEDED | monitor speakers in a booth: there is no room and no monitor |  |
| BOOTH EQ LOW knob | 33 | Booth monitor bass, -12 to +6 dB. | NOT NEEDED | monitor speakers in a booth: there is no room and no monitor |  |
| BOOTH LEVEL knob | 33 | Sets booth monitor volume. | NOT NEEDED | monitor speakers in a booth: there is no room and no monitor |  |
| **headphones** | | | | | |
| LINK CUE button (A and B) | 31 | Monitors the Link Monitor feed from rekordbox or a player. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| MONO SPLIT button (A and B) | 31 | Lit: cue left, master right. Unlit: cued channel in stereo. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| MIX knob (A and B) | 31 | Balances cued sound against master in the headphones. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| Headphone LEVEL knob (A and B) | 31 | Sets headphone volume. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| CUE button press-again off | 32 | Pressing an active cue button a second time stops monitoring it. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| **mic** | | | | | |
| MIC 1 LEVEL knob | 34 | Volume of microphone input 1. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC 2 LEVEL knob | 34 | Volume of microphone input 2. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC EQ HI knob | 34 | Microphone treble, -12 to +12 dB. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC EQ LOW knob | 34 | Microphone bass, -12 to +12 dB. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| TALKOVER button | 34 | Toggles ducking of other channels while someone speaks into the mic. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC FX: ECHO button | 35 | Adds repeating, decaying echoes to the voice. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC FX: PITCH button | 35 | Shifts the voice's pitch. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC FX: MEGAPHONE button | 35 | Makes the voice sound like a megaphone. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC FX PARAMETER knob | 35 | Sets the amount for the chosen mic effect. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC REVERB button | 35 | Toggles reverb on the microphone. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC REVERB PARAMETER knob | 35 | Sets the reverb amount. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC BEAT FX indicator | 35 | Lit when Beat FX targets the mic; blinks while processing it. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC on/off button | 35 | Tap toggles the mic; holding gives push-to-talk. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC 1 PHANTOM ON/OFF button | 35 | Hold to switch 48 V phantom power on XLR mic 1. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| **sound color fx** | | | | | |
| SPACE button | 40 | Reverb: left feeds mids and lows, right mids and highs; PARAMETER is feedback. | SAME | fx "reverb.*"; "reverb" send, size, damping | fx_reverb_filter::a_room_falls_at_its_decay_time<br>upgrade::reverb_size_sets_how_long_the_tail_is |
| DUB ECHO button | 40 | Decaying echo: left on mids, right on highs; PARAMETER is feedback. | SAME | fx "delay.dub" | fx_delay::dub_repeats_on_the_beat_and_gets_darker |
| SWEEP button | 40 | Left widens a notch, right narrows a bandpass; PARAMETER sets centre frequency. | SAME | hp/lp points on the beat; fx "filter.sweep" | controls::a_filter_sweep_falls_steadily<br>fx_reverb_filter::sweep_notch_and_peak_sit_where_hz_says |
| NOISE button | 41 | Adds filtered white noise; COLOR moves cutoff, PARAMETER sets noise volume, EQ shapes noise. | SAME | fx "filter.noise" | fx_reverb_filter::formant_talks_drive_distorts_and_noise_is_added_at_its_level |
| CRUSH button | 41 | Left crushes; right high-passes the crushed sound; PARAMETER sets crush effect. | SAME | colour "bitcrusher"; fx "dist.lofi" | upgrade::a_colour_effect_acts_only_where_it_is_written<br>fx_more::lofi_holds_samples_has_hiss_and_wows |
| FILTER button | 41 | Left sweeps low-pass, right sweeps high-pass; PARAMETER sets resonance. | SAME | "hp" / "lp" with "resonance" | controls::a_filter_cuts_its_side_and_leaves_the_other<br>upgrade::resonance_lifts_what_is_at_the_cutoff |
| Sound Color FX selection behaviour | 39 | One effect at once across CH 1-4; press the active button again to disable. | SAME | every setting written, and moving ones as [bar, value] points | fx_registry::a_setting_moves_as_written |
| PARAMETER knob | 38 | Adjusts the selected effect's secondary amount. | SAME | every setting written, and moving ones as [bar, value] points | fx_registry::a_setting_moves_as_written |
| COLOR knob (per channel) | 38 | Drives the selected effect on that channel; direction changes the character. | SAME | "hp" / "lp" with "resonance" | controls::a_filter_cuts_its_side_and_leaves_the_other<br>upgrade::resonance_lifts_what_is_at_the_cutoff |
| CENTER LOCK switch | 38 | When ON, a fast turn to centre holds the COLOR knob until released. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| CENTER LOCK indicator | 38 | Lit while centre locking is enabled. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| **beat fx** | | | | | |
| DELAY | 52 | Single repeat; main parameter delay time (1-4000 ms). Beats 1/16,1/8,1/4,1/3,1/2,2/3,3/4,1,2,4,8,16. | SAME | "echo" send, "echo_beats", "echo_feedback"; fx "delay.beat" | hardware::an_echo_repeats_at_the_written_share_of_a_beat<br>controls::the_echo_comes_back_on_its_beats_and_dies_away |
| ECHO | 52 | Fading repeats; main parameter delay time (1-4000 ms). Beats 1/16,1/8,1/4,1/3,1/2,2/3,3/4,1,2,4,8,16. | SAME | "echo" send, "echo_beats", "echo_feedback"; fx "delay.beat" | hardware::an_echo_repeats_at_the_written_share_of_a_beat<br>controls::the_echo_comes_back_on_its_beats_and_dies_away |
| PING PONG | 52 | Fading left/right-offset echoes; delay time 10-4000 ms. Beats 1/16,1/8,1/4,1/3,1/2,2/3,3/4,1,2,4,8,16. | SAME | "echo_pingpong": true | upgrade::a_ping_pong_echo_goes_left_then_right |
| SPIRAL | 53 | Reverberant repeats; delay time 10-4000 ms, depth also sets feedback. Beats 1/16,1/8,1/4,1/3,1/2,2/3,3/4,1,2,4,8,16. | SAME | fx "delay.tape" (pitch follows the time) with a reverb | fx_delay::tape_bends_the_pitch_down_as_the_delay_grows |
| HELIX | 53 | Loops captured audio; effect time 10-4000 ms, depth sets overlay. Beats 1/16,1/8,1/4,1/2,1,2,4,8,16. | WORSE | fx "slice.roll" / "slice.stutter" hold and repeat a slice; no held loop that takes new sound on top as it goes round | fx_more::roll_holds_one_slice_to_the_end |
| REVERB | 53 | Reverb; BEAT/TIME set amount 1-100%, X-PAD filter cutoff. Stored: 1,10,20,30,40,50,60,70,80,90,100. | SAME | fx "reverb.*"; "reverb" send, size, damping | fx_reverb_filter::a_room_falls_at_its_decay_time<br>upgrade::reverb_size_sets_how_long_the_tail_is |
| FLANGER | 54 | Tempo-synced flange; main parameter sweep period 10-32000 ms. Beats 1/16,1/8,1/4,1/2,1,2,4,8,16,32,64. | SAME | colour "flanger"; fx "mod.flanger" | fx_last::flanger_sweeps_steps_on_the_beat_and_freezes |
| PHASER | 54 | Tempo-synced phasing; main parameter sweep period 10-32000 ms. Beats 1/16,1/8,1/4,1/2,1,2,4,8,16,32,64. | SAME | colour "phaser" | upgrade::a_colour_effect_acts_only_where_it_is_written<br>chains::the_phaser_and_the_flanger_can_be_held_and_pulsed |
| FILTER | 54 | Cutoff sweeps in tempo; main parameter sweep period 10-32000 ms. Beats 1/16,1/8,1/4,1/2,1,2,4,8,16,32,64. | SAME | hp/lp points on the beat; fx "filter.sweep" | controls::a_filter_sweep_falls_steadily<br>fx_reverb_filter::sweep_notch_and_peak_sit_where_hz_says |
| TRIPLET FILTER | 55 | Triplet-based filter sweep; period 10-32000 ms. Beats 1/12,1/6,1/3,2/3,4/3,8/3,12/3. | SAME | hp/lp points on the beat; fx "filter.sweep" | controls::a_filter_sweep_falls_steadily<br>fx_reverb_filter::sweep_notch_and_peak_sit_where_hz_says |
| TRANS | 55 | Rhythmic gating; time 10-16000 ms, depth also sets duty. Beats 1/16,1/8,1/4,1/2,1,2,4,8,16. | SAME | "gate" {every, open}; fx "slice.gate" (any share of a beat, triplets too) | upgrade::a_gate_opens_and_shuts_as_written<br>fx_more::gate_opens_on_the_beat_for_its_share |
| ROLL | 55 | Captures at ON and repeats; loop time 10-4000 ms. Beats 1/16,1/8,1/4,1/2,1,2,4,8,16. | SAME | "roll" {at, beats, slice}; fx "slice.roll" | upgrade::a_roll_repeats_its_slice_and_the_song_then_is_where_it_would_have_been<br>fx_last::a_very_short_roll_repeats_its_slice_without_clicks |
| TRIPLET ROLL | 56 | Captures at ON and repeats in triplets; loop 10-4000 ms. Beats 1/12,1/6,1/3,2/3,4/3,8/3,12/3. | SAME | "roll" {at, beats, slice}; fx "slice.roll" | upgrade::a_roll_repeats_its_slice_and_the_song_then_is_where_it_would_have_been<br>fx_last::a_very_short_roll_repeats_its_slice_without_clicks |
| MOBIUS | 56 | Endlessly rising/falling oscillator; period sign sets direction. Beats 1/16 to 64, plus negatives. | WORSE | effect "tonal_riser", fx "mod.barber"; no endlessly rising tone; a riser climbs once | controls::every_effect_is_there_and_ends_or_starts_on_its_beat |
| MOBIUS extra controls | 56 | LEVEL/DEPTH sets oscillator volume; X-PAD changes its waveform; negative time to -32000 ms. | WORSE | effect "tonal_riser", fx "mod.barber"; no endlessly rising tone; a riser climbs once | controls::every_effect_is_there_and_ends_or_starts_on_its_beat |
| HELIX overlay trick | 53 | Depth fully left then right changes decay; fully right freezes the output. | WORSE | fx "slice.roll" / "slice.stutter" hold and repeat a slice; no held loop that takes new sound on top as it goes round | fx_more::roll_holds_one_slice_to_the_end |
| Effect tail and cue footnote | 56 | Delay-type and reverb tails survive fader at zero; channel effects cannot be pre-cued. | SAME | send up, then the play ends: the repeats go on | booth::the_echo_goes_on_after_the_fader_is_shut |
| Beat FX selector switch | 48 | Rotary choosing one of fourteen effects. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| CH SELECT: 1-4 | 48 | Applies Beat FX to one of the four channels. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| CH SELECT: MIC | 48 | Applies Beat FX to the microphone. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| CH SELECT: CF.A / CF.B | 48 | Applies Beat FX to a crossfader side. | SAME | "fx" on a crossfader line | chains::one_crossfader_move_rides_an_effect_on_the_play_it_leaves |
| CH SELECT: MST | 48 | Applies Beat FX to the master mix. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| TIME knob | 48 | Adjusts the effect's time or period value. | SAME | every setting written, and moving ones as [bar, value] points | fx_registry::a_setting_moves_as_written |
| LEVEL/DEPTH knob | 48 | Sets effect amount; fully left leaves the original sound. | SAME | every setting written, and moving ones as [bar, value] points | fx_registry::a_setting_moves_as_written |
| ON/OFF button | 48 | Toggles Beat FX; blinks while active. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| BEAT left/right buttons | 47 | Steps the beat fraction; also shows parameters for some effects. | SAME | beat values follow the written tempo; any number of beats | upgrade::a_colour_sweep_stays_on_the_beat_while_the_tempo_moves |
| TAP button | 47 | Tap repeatedly to enter tempo by hand. | NOT NEEDED | tempo and grid are measured; a BPM can be typed (deck.fix) |  |
| AUTO/TAP button | 48 | Switches automatic BPM detection (70-180) or manual; auto at power-on. | NOT NEEDED | tempo and grid are measured; a BPM can be typed (deck.fix) |  |
| BPM entry by TIME knob | 51 | Holding TAP and turning TIME sets tempo manually. | NOT NEEDED | tempo and grid are measured; a BPM can be typed (deck.fix) |  |
| BPM fine adjust | 51 | Holding TAP with AUTO/TAP or BEAT buttons changes tempo in 0.1 steps. | NOT NEEDED | tempo and grid are measured; a BPM can be typed (deck.fix) |  |
| QUANTIZE/UTILITY (WAKE UP) button | 47 | Press toggles quantize or wakes unit; hold opens utility menu. | SAME | every place is a bar number on the grid; off the grid by writing a fraction | booth::a_part_goes_off_and_comes_back_on_its_beat |
| Quantize (PRO DJ LINK) | 46 | Snaps effect timing to the track's rekordbox beat grid. | SAME | every place is a bar number on the grid; off the grid by writing a fraction | booth::a_part_goes_off_and_comes_back_on_its_beat |
| FX FREQUENCY LOW button | 48 | Includes or excludes the low band from Beat FX processing. | WORSE | delays and reverbs take "low_hz"/"high_hz", distortion takes "band"; roll, gate, flanger, phaser and the other effects cannot be kept to low, mid or high (a part can be chosen instead) | fx_last::the_dirt_takes_its_band_and_leaves_the_rest<br>fx_delay::dub_repeats_on_the_beat_and_gets_darker |
| FX FREQUENCY MID button | 48 | Includes or excludes the mid band from Beat FX processing. | WORSE | delays and reverbs take "low_hz"/"high_hz", distortion takes "band"; roll, gate, flanger, phaser and the other effects cannot be kept to low, mid or high (a part can be chosen instead) | fx_last::the_dirt_takes_its_band_and_leaves_the_rest<br>fx_delay::dub_repeats_on_the_beat_and_gets_darker |
| FX FREQUENCY HI button | 48 | Includes or excludes the high band from Beat FX processing. | WORSE | delays and reverbs take "low_hz"/"high_hz", distortion takes "band"; roll, gate, flanger, phaser and the other effects cannot be kept to low, mid or high (a part can be chosen instead) | fx_last::the_dirt_takes_its_band_and_leaves_the_rest<br>fx_delay::dub_repeats_on_the_beat_and_gets_darker |
| Beat FX indicator | 47 | Marks the assigned channel; blinks while the effect runs. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| **x-pad** | | | | | |
| X-PAD | 47 | Touch engages effect, release stops; sliding changes time or amount. | SAME | every setting written, and moving ones as [bar, value] points | fx_registry::a_setting_moves_as_written |
| X-PAD per-effect mapping | 52 | Controls delay/loop/cycle time; reverb cutoff and Mobius waveform differ. | SAME | every setting written, and moving ones as [bar, value] points | fx_registry::a_setting_moves_as_written |
| **send/return** | | | | | |
| INSERT SOURCE switch | 44 | Chooses RETURN jacks or mobile USB as the insert effect's source. | NOT NEEDED | hardware for connecting an outside effects box; the booth's effects are its own |  |
| SEND CH switch | 44 | Assigns MULTI I/O to a channel, mic, crossfader side or master. | NOT NEEDED | hardware for connecting an outside effects box; the booth's effects are its own |  |
| SEND LEVEL knob | 44 | Sets how much signal goes to the external processor. | NOT NEEDED | hardware for connecting an outside effects box; the booth's effects are its own |  |
| INSERT button | 44 | Toggles insert routing; blinks when active. | NOT NEEDED | hardware for connecting an outside effects box; the booth's effects are its own |  |
| Mobile device USB port | 44 | Connects a phone or tablet running effect apps. | NOT NEEDED | hardware for connecting an outside effects box; the booth's effects are its own |  |
| Mobile USB indicator | 44 | Solid for a compatible device, blinking for an incompatible one. | NOT NEEDED | hardware for connecting an outside effects box; the booth's effects are its own |  |
| Insert method | 42 | Effected signal replaces the original in the chosen path. | NOT NEEDED | hardware for connecting an outside effects box; the booth's effects are its own |  |
| Return method | 43 | Effect comes back on a separate channel to blend with the dry one. | NOT NEEDED | hardware for connecting an outside effects box; the booth's effects are its own |  |
| MULTI I/O automatic off | 45 | Disables itself when the send and RETURN selections would feed each other. | NOT NEEDED | hardware for connecting an outside effects box; the booth's effects are its own |  |
| **usb/midi** | | | | | |
| MIDI ON/OFF button | 58 | Toggles sending of controller messages to DJ software. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| MIDI START/STOP button | 58 | Alternately sends start and stop, even with MIDI off. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| MIDI timing clock | 58 | Tempo clock is transmitted regardless of the MIDI button. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| USB connection indicator | 57 | Blinks with computer connected; slower blink means driver software missing. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| USB A and B port pairs | 57 | Each side has Type-B and Type-C; only the first connected works. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| **bluetooth** | | | | | |
| BLUETOOTH PAIRING button | 59 | Hold about two seconds to pair; short press reconnects a known device. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Bluetooth status light | 59 | Blinking while waiting, steady once connected. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Single Bluetooth pairing | 60 | Remembers one device; pairing another replaces it. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| **settings** | | | | | |
| L/R BALANCE | 29 | Shifts stereo balance on all outputs; L128 to R127, X-PAD adjustable. | MISSING | no left-right balance of the whole mix |  |
| Master peak limiter | 76 | Limits analogue master: off, 21, 18, 15 or 12 dB; default 21. | SAME | always on, true peak -1 dBTP | controls::the_master_keeps_the_true_peak_under_minus_one |
| Master ATT | 76 | Lowers analogue master outputs, 0 to -12 dB in 3 dB steps. | SAME | always on, true peak -1 dBTP | controls::the_master_keeps_the_true_peak_under_minus_one |
| Master MONO/STEREO | 76 | Sums or keeps stereo on analogue master; default stereo. | SAME | "colour": width 0 | upgrade::width_closes_a_wide_sound_to_mono_and_autopan_moves_it_from_side_to_side |
| Digital master reference level | 76 | Sets dBFS matching meter zero, -30 to -6; default -21. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Digital master sampling rate | 76 | 44.1, 48, 88.2 or 96 kHz; default 96. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Digital master peak limiter | 77 | Reduces distortion on digital output; default on. | SAME | always on, true peak -1 dBTP | controls::the_master_keeps_the_true_peak_under_minus_one |
| Digital master MONO/STEREO | 77 | Mono or stereo digital output; default stereo. | SAME | "colour": width 0 | upgrade::width_closes_a_wide_sound_to_mono_and_autopan_moves_it_from_side_to_side |
| Booth ATT | 77 | Lowers booth output, 0 to -12 dB. | NOT NEEDED | monitor speakers in a booth: there is no room and no monitor |  |
| Booth MONO/STEREO | 77 | Mono or stereo booth output; default stereo. | NOT NEEDED | monitor speakers in a booth: there is no room and no monitor |  |
| Booth mute when mic on | 77 | Silences booth while the mic is live; default off. | NOT NEEDED | monitor speakers in a booth: there is no room and no monitor |  |
| Mic to master peak limiter | 77 | Limiter for mic in master, 0-21 dB steps or off (default). | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| Mic to booth attenuation | 77 | Mic level in booth, silent to 0 dB; default 0. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| Mic to booth peak limiter | 78 | Limiter for mic in booth, 0-21 dB steps or off. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| Exclude mic from REC OUT | 78 | When on, recordings omit the microphone; default off. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| Mic phantom lock | 78 | Disables the phantom power button until unlocked; locked by default. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| Mixer settings lock | 78 | Prevents changes to mixer settings; default unlocked. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Owner setting save | 78 | Stores mixer and personal settings as the power-on defaults. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Owner setting load | 78 | Recalls the stored owner settings. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Load stored Beat FX setting | 79 | Resets beats and FX frequency bands to saved personal defaults. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Store Beat FX setting | 79 | Saves current beats and frequency bands as personal defaults. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Headphones A default mode | 79 | Stereo (default), mono split, or none meaning unchanged on import. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| Headphones B default mode | 79 | Stereo, mono split, or none (default) meaning unchanged on import. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| Beat FX quantize default | 79 | Quantize on or off for Beat FX; default on. | SAME | every place is a bar number on the grid; off the grid by writing a fraction | booth::a_part_goes_off_and_comes_back_on_its_beat |
| Mic low cut | 80 | Removes mic lows; off or on for MC use (default). | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| Mic echo beats | 80 | Echo timing 1/8,1/4,1/2,3/4,1,2,4,8 beats; default 1. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| Talkover mode | 80 | Advanced (default) ducks only mids; normal ducks everything else. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| Talkover level | 80 | Ducking depth: silent, -24, -18 (default), -12 or -6 dB. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIDI channel | 80 | Chooses channel 1-16. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| MIDI button type | 80 | Buttons send toggle (default) or trigger messages. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Stored default: DELAY/ECHO/PING PONG/SPIRAL | 81 | Default beat (1) and per-band on/off for these four effects. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Stored default: HELIX/TRANS/ROLL | 81 | Default beat (1) and per-band on/off. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Stored default: REVERB | 81 | Default level (50) and per-band on/off. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Stored default: FLANGER/PHASER/FILTER | 81 | Default beat (4) and per-band on/off. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Stored default: TRIPLET FILTER | 82 | Default beat (4/3) and per-band on/off. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Stored default: TRIPLET ROLL | 82 | Default beat (1/3) and per-band on/off. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Stored default: MOBIUS | 82 | Default signed beat (4) and per-band on/off. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| **setup/display** | | | | | |
| Power button | 10 | Switches the unit on and off; located on the rear. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| RETURN jacks | 10 | Quarter-inch inputs from external effects; left alone feeds both channels. | NOT NEEDED | hardware for connecting an outside effects box; the booth's effects are its own |  |
| SIGNAL GND terminal | 10 | Turntable earth connection to reduce hum. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| PHONO inputs (RCA) | 11 | Turntable inputs for moving-magnet cartridges; fit shorting plugs when unused. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| LINE inputs (RCA) | 11 | Line-level inputs for players. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| MIC 1 input (XLR/TRS) | 11 | First microphone socket, phantom-capable on XLR. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| MIC 2 input (TRS) | 11 | Second microphone socket. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Kensington slot | 11 | Anti-theft cable lock point. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| AC IN | 11 | Mains power inlet. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| SEND jacks | 11 | Outputs to external effects; left only gives mono. | NOT NEEDED | hardware for connecting an outside effects box; the booth's effects are its own |  |
| REC OUT (RCA) | 11 | Output to a recorder. | BETTER | 24-bit WAV, FLAC and 320 MP3 of the mix | upgrade::the_run_writes_a_24_bit_wav_and_a_320_mp3_whose_peak_stays_under_the_ceiling |
| MASTER 2 (RCA) | 11 | Unbalanced main output. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| MASTER 1 (XLR) | 11 | Balanced main output only. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| BOOTH jacks | 11 | Balanced booth monitor outputs; left only gives mono. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| DIGITAL MASTER OUT (RCA) | 12 | Coaxial S/PDIF copy of the master. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| DIGITAL CH IN (RCA) | 12 | Coaxial digital inputs from players. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| LINK (LAN) port | 12 | Network connection to rekordbox computers and multi players. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Wireless antenna | 12 | Raise for Wi-Fi or Bluetooth. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Antenna attach/detach | 62 | Screw-on antenna; remove for transport. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| PHONES A jacks | 31 | Headphone sockets (quarter-inch and mini) for monitor bus A. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| PHONES B jacks (front) | 10 | Front-panel headphone sockets for monitor bus B. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| USB top ports A/B | 22 | Computer audio and control connections. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Beat FX screen | 49 | Shows effect, tempo, beat value and pad position. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Screen: QUANTIZE status | 49 | Red when on, grey without grid data, hidden when off. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Screen: AUTO/TAP status | 49 | Shows tempo mode; BPM blinks if auto detection is unreliable. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Screen: BPM value | 49 | Current tempo readout. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Screen: effect name | 49 | Names the selected Beat FX. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Screen: beat/parameter | 49 | Highlights chosen beat and its time; blinks when out of range. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Screen: X-PAD status | 49 | Shows the touched position. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| UTILITY screen | 74 | Menu with Wi-Fi strength, lock marker and page number. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Utility navigation | 75 | TIME or BEAT scrolls, TAP confirms, AUTO/TAP cancels, UTILITY closes. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Power management | 84 | Sleeps after 20 minutes without audio or link; default on. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Power management wake | 84 | Press QUANTIZE/UTILITY to leave sleep mode. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Display brightness | 81 | Touch screen brightness 1-5 (default 5) or white. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Indicator brightness | 81 | LED brightness 1-3; default 3. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| MY SETTINGS save to storage | 85 | Writes personal preferences to a USB drive or rekordbox. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| MY SETTINGS load from storage | 86 | Imports preferences from a player's drive or rekordbox over PRO DJ LINK. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Sound check: source | 84 | White noise (default) or sine; X-PAD picks sine frequency. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Sound check: stereo side | 84 | Test signal left, right or both. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Sound check: volume | 84 | Level of the test signal. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Sound check: output | 84 | Chooses which output gets the test signal. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Sound check: start/stop | 87 | TAP starts and stops the test tone. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Factory reset | 88 | Hold UTILITY while pressing power, confirm, then switch off. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Wi-Fi on/off | 64 | Enables wireless networking; default off, reconnects to known access points. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Wi-Fi WPS push-button | 65 | Joins using the router's WPS button. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Wi-Fi WPS PIN | 66 | Joins by entering the mixer's code into the router. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Wi-Fi SSID search | 68 | Pick a found network, encryption type and password. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Wi-Fi manual entry | 70 | Type network name, encryption and password. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Wi-Fi information | 72 | Shows network name, IP and MAC addresses. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Wired LAN information | 73 | Shows wired IP and MAC addresses. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| PRO DJ LINK | 7 | Networks up to four players and two computers through a switch. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Link Monitor | 7 | Preview tracks from rekordbox or players in headphones. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| On-air status | 7 | Shares channel on-air state with players. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Stagehand app | 8 | Tablet status viewing and remote control. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Driver / Setting Utility install | 13 | Windows gets driver and utility; Mac gets utility only. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Utility: MIXER INPUT tab | 15 | Shows the positions of the input selectors. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Utility: audio output routing | 19 | Assigns mixer signals to computer USB channel pairs. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Utility: USB Output Level | 16 | Sets level sent to the computer. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Utility: ASIO buffer (Windows) | 17 | Trades dropout safety against latency. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Utility: About tab | 18 | Shows firmware and software versions. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |

## DDJ-REV7 (scratch controller)

Manual: <https://downloads.support.alphatheta.com/manuals/dj-controllers/DDJ-REV7/DDJ-REV7_DRI1713D_manual.pdf>

| control | page | what it does | verdict | in our booth, or why not | test |
|---|---|---|---|---|---|
| **deck** | | | | | |
| TEMPO slider | 41 | Changes track speed; toward plus is faster, minus is slower. | SAME | "tempo": [[bar, BPM]], glides and jumps | controls::the_hits_follow_the_mix_tempo_through_jumps_and_glides |
| KEY LOCK button | 43 | Toggles keeping the original pitch while tempo changes; lit when active. | SAME | on by itself above a 2 % move; drums keep their pitch | booth::the_beat_keeps_its_pitch_and_its_hits_at_another_tempo<br>controls::under_two_percent_the_pitch_follows_the_tempo_as_on_a_deck |
| SYNC button | 44 | Matches this deck's tempo and beat position to the other deck. | BETTER | every play is locked in tempo and phase to the grid | booth::a_song_at_another_tempo_lands_on_the_beats_of_the_mix |
| SHIFT + SYNC | 44 | Switches Beat Sync off. | SAME | "bpm" on a play: its own tempo, sync off | own_tempo::its_beats_come_at_its_own_tempo_and_at_the_pitch_it_had |
| TEMPO RANGE button | 42 | Cycles the slider's span through 8, 16 and 50 percent. | WORSE | a play runs 0.84 to 1.16 times, 0.5 to 1.5 with "wide"; no further than half or one and a half times; a deck's WIDE goes from stopped to double | upgrade::wide_lifts_the_key_and_tempo_limits_and_says_so |
| RESET button | 42 | Returns the track to original speed, whatever the slider position. | SAME | "tempo": [[bar, BPM]], glides and jumps | controls::the_hits_follow_the_mix_tempo_through_jumps_and_glides |
| SLIP button | 65 | Toggles Slip; blinks while slipping; loading a track also cancels it. | SAME | write the detour, then play on at the bar the song would have reached | hardware::after_a_detour_the_song_is_where_it_would_have_been |
| SLIP button (WAKE UP), left deck | 101 | Wakes the unit from its power-saving Off mode. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| CENSOR button | 42 | Plays backwards while held, then resumes where playback would have been. | SAME | forward, a reversed play, forward again where the song would be | hardware::a_reversed_slice_between_two_forward_plays_is_the_censor_button |
| SHIFT + CENSOR (reverse) | 42 | Latches reverse playback and jog direction; repeat the combination to restore normal. | SAME | play "reverse": true | controls::reverse_plays_the_same_frames_backwards |
| KEY - button | 41 | Adjusts the track's musical key downward. | SAME | "key": semitones, fractions too | controls::key_moves_the_pitch_and_not_the_drums |
| KEY + button | 41 | Adjusts the track's musical key upward. | SAME | "key": semitones, fractions too | controls::key_moves_the_pitch_and_not_the_drums |
| SHIFT + KEY - (Key Sync) | 45 | Matches this deck's key to a compatible key of the other deck. | SAME | the song list says which key move fits | upgrade::the_sheet_says_which_key_move_makes_two_songs_go_together |
| SHIFT + KEY + (key reset) | 45 | Restores the track's original key. | SAME | "key": semitones, fractions too | controls::key_moves_the_pitch_and_not_the_drums |
| START/STOP button | 42 | Plays or pauses the loaded track; platter spins during playback. | SAME | play "at" + "bars"; "stops" | hardware::play_starts_at_the_written_place_and_stops_there |
| STOP TIME knob | 44 | Sets how long playback and platter take to halt; clockwise is longer. | SAME | "brake" {at, beats}; fx "pitch.brake" | upgrade::a_brake_or_spinback_takes_the_whole_deck_and_then_it_is_silent<br>fx_more::brake_slows_to_a_stop_and_stays_silent_until_the_span_ends |
| PITCH BEND - button | 41 | Temporarily lowers pitch while adjusting a mix. | SAME | "bend", "nudge_ms", "ride" | own_tempo::a_bend_pushes_the_record_on_and_it_stays_there<br>combined::nudge_moves_the_whole_play_by_its_milliseconds_with_a_loop_and_a_brake |
| PITCH BEND + button | 41 | Temporarily raises pitch while adjusting a mix. | SAME | "bend", "nudge_ms", "ride" | own_tempo::a_bend_pushes_the_record_on_and_it_stays_there<br>combined::nudge_moves_the_whole_play_by_its_milliseconds_with_a_loop_and_a_brake |
| SHIFT + PITCH BEND - / + | 16 | Zooms the detailed waveform on the jog screen out or in. | SAME | the DJ asks to "look" at bars: numbers to sixteenths | tools::zoom_shows_sixteenths |
| **jog** | | | | | |
| Jog wheel platter (motorised) | 43 | Touch the top and turn during playback to scratch; release to resume. | SAME | "scratches": record moves in ms with shapes, fader openings | turntable::a_written_bar_is_exactly_one_bar_and_every_note_and_fader_is_on_time<br>controls::a_scratch_in_the_mix_keeps_its_note_on_the_beat |
| SHIFT + jog top (Jog Skip) | 43 | Skips quickly through the track in the turning direction. | SAME | play "from": any song bar, fractional | hardware::play_starts_at_the_written_place_and_stops_there |
| Jog wheel in loop adjust mode | 48 | Turning finely moves the selected loop-in or loop-out point. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| 33 button | 43 | Sets platter rotation to 33 rpm. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| 45 button | 43 | Sets platter rotation to 45 rpm. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| SHIFT + 33 or 45 | 15 | Changes jog screen view: waveform, virtual deck, artwork or DJ logo. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| 33 or 45 pressed twice | 16 | Shows or hides the rotating digital position marker, hidden by default. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| Motor torque setting (MOTOR TORQUE) | 99 | Utility choice of low or high platter torque; high is factory. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| Start time (fixed specification) | 106 | Platter reaches 33 rpm in 0.7 seconds; no adjustment is described. | SAME | "spinup" {beats} | upgrade::a_spin_up_starts_from_standstill_and_lands_on_the_grid |
| Stop time (STOP TIME knob) | 44 | Braking length is set per deck with this knob. | SAME | "brake" {at, beats}; fx "pitch.brake" | upgrade::a_brake_or_spinback_takes_the_whole_deck_and_then_it_is_silent<br>fx_more::brake_slows_to_a_stop_and_stays_silent_until_the_span_ends |
| Electronic brake and direct drive | 106 | Servo direct-drive brushless motor, electronic braking, 207 mm aluminium platter. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| Slip sheets under top plate | 103 | Swap sheets, with power off, to change platter feel when scratching. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| Marking sticker | 7 | Stick-on platter marker showing playback position. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| **browse** | | | | | |
| Rotary selector turn | 38 | Scrolls up and down through library or crates. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| Rotary selector press | 38 | Switches panes, opens file levels, or steps to the right category. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| BACK button | 38 | Moves between library and crates, opens subcrates, or goes back a level. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| SHIFT + BACK (VIEW) | 38 | Changes the Serato screen layout. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| BACK button held | 97 | Opens or closes the settings menu on the jog screen. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| LOAD button | 39 | Loads the highlighted track onto this deck. | SAME | the next play names the next song | booth::a_song_left_alone_is_its_own_mix |
| LOAD pressed twice (Instant Doubles) | 39 | Copies the other deck's track here at the same position. | SAME | a second play of the same song at the same place | hardware::two_decks_hold_the_same_song_at_the_same_place |
| SHIFT + LOAD | 39 | Sends the track to Serato's Prepare pane. | SAME | booth.shelf crates | shelf::search_filters_and_crates |
| **loop** | | | | | |
| AUTO LOOP button | 46 | Starts a set-length loop or Auto Beat Loop, depending on utility setting. | SAME | play "loop": bars | booth::a_loop_repeats_the_same_beats_without_a_click |
| SHIFT + AUTO LOOP | 46 | Turns a loop on or off. | SAME | play "loop": bars | booth::a_loop_repeats_the_same_beats_without_a_click |
| 1/2X button | 47 | Halves the current loop length. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| SHIFT + 1/2X during playback | 47 | Sets the loop-in point. | SAME | play "loop": bars | booth::a_loop_repeats_the_same_beats_without_a_click |
| 2X button | 47 | Doubles the current loop length. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| SHIFT + 2X during playback | 47 | Sets the loop-out point and starts looping. | SAME | play "loop": bars | booth::a_loop_repeats_the_same_beats_without_a_click |
| SHIFT + 1/2X during a loop | 48 | Enters loop-in adjustment; exits on repeat press or ten idle seconds. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| SHIFT + 2X during a loop | 48 | Enters loop-out adjustment using the jog wheel. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| **performance pads** | | | | | |
| PARAMETER 1 left/right buttons | 49 | Change the active pad mode's main parameter. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| SHIFT + PARAMETER 1 (PARAMETER 2) | 55 | Changes a second parameter in modes such as Pitch Play and Slicer. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| SHIFT button | 49 | Held with other controls to reach their secondary functions. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| SAMPLER VOLUME knob | 49 | Sets sampler loudness. | WORSE | "level" on each shot entry; no one level over all shots at once | upgrade::a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on |
| HOT CUE mode (HOT CUE button) | 50 | Eight pads set cues on empty pads and play from stored ones. | SAME | any number of places, each a play "from" it | hardware::play_starts_at_the_written_place_and_stops_there |
| HOT CUE mode: SHIFT + pad | 50 | Deletes that pad's cue. | SAME | any number of places, each a play "from" it | hardware::play_starts_at_the_written_place_and_stops_there |
| PITCH PLAY mode (SHIFT + HOT CUE) | 54 | Pads replay a chosen cue at different semitone pitches; needs Pitch 'n Time. | SAME | shots or plays of one cue with "key" | combined::a_shot_plays_a_tune_from_one_note |
| PITCH PLAY: SHIFT + pad | 54 | Chooses which stored cue the mode plays. | SAME | shots or plays of one cue with "key" | combined::a_shot_plays_a_tune_from_one_note |
| PITCH PLAY: PARAMETER 1 | 54 | Cycles upper, middle and lower pitch ranges. | SAME | shots or plays of one cue with "key" | combined::a_shot_plays_a_tune_from_one_note |
| PITCH PLAY: SHIFT + PARAMETER 1 | 55 | Moves the pitch range by one semitone. | SAME | shots or plays of one cue with "key" | combined::a_shot_plays_a_tune_from_one_note |
| ROLL mode (ROLL button) | 51 | Holding a pad loop-rolls its beat length; release rejoins the running track. | SAME | "roll" {at, beats, slice}; fx "slice.roll" | upgrade::a_roll_repeats_its_slice_and_the_song_then_is_where_it_would_have_been<br>fx_last::a_very_short_roll_repeats_its_slice_without_clicks |
| ROLL: PARAMETER 1 | 51 | Shifts pad lengths among sets spanning 1/32 up to 32 beats. | SAME | "roll" {at, beats, slice}; fx "slice.roll" | upgrade::a_roll_repeats_its_slice_and_the_song_then_is_where_it_would_have_been<br>fx_last::a_very_short_roll_repeats_its_slice_without_clicks |
| ROLL: 1/2X or 2X while rolling | 51 | Changes the current roll length. | SAME | "roll" {at, beats, slice}; fx "slice.roll" | upgrade::a_roll_repeats_its_slice_and_the_song_then_is_where_it_would_have_been<br>fx_last::a_very_short_roll_repeats_its_slice_without_clicks |
| SLICER LOOP mode (SHIFT + ROLL) | 55 | Splits a beat range into eight slices; held pad loops one. | SAME | one short play per slice, in any order | hardware::slices_play_in_the_order_written |
| SLICER LOOP: SHIFT + PARAMETER 1 | 55 | Sets the sliced range from 2 to 64 beats. | SAME | one short play per slice, in any order | hardware::slices_play_in_the_order_written |
| SLICER LOOP: PARAMETER 1 | 56 | Sets how much of a slice loops: 1/8, 1/4, 1/2 or whole. | SAME | one short play per slice, in any order | hardware::slices_play_in_the_order_written |
| SLICER LOOP exit | 57 | Pressing ROLL, HOT CUE or SAMPLER leaves the mode. | SAME | one short play per slice, in any order | hardware::slices_play_in_the_order_written |
| SAVED LOOP mode (SAVED LOOP button) | 52 | Pads store the playing loop to eight slots and recall them. | SAME | notes loop BAR BARS NAME | shelf::marks_cues_and_loops_are_kept_and_shown |
| SAVED LOOP: SHIFT + filled pad | 52 | Plays the stored loop from its start. | SAME | notes loop BAR BARS NAME | shelf::marks_cues_and_loops_are_kept_and_shown |
| SAVED LOOP: press active pad again | 52 | Cancels the playing loop. | SAME | notes loop BAR BARS NAME | shelf::marks_cues_and_loops_are_kept_and_shown |
| SAVED LOOP: PARAMETER 1 during loop | 52 | Changes loop length and overwrites the saved version. | SAME | notes loop BAR BARS NAME | shelf::marks_cues_and_loops_are_kept_and_shown |
| SAVED LOOP: SHIFT + 1/2X or 2X | 52 | Moves the loop without resizing it, overwriting the save. | SAME | notes loop BAR BARS NAME | shelf::marks_cues_and_loops_are_kept_and_shown |
| SAVED FLIP mode (SHIFT + SAVED LOOP) | 57 | Pads save recorded cue sequences and play them; needs purchased Serato Flip. | SAME | the score is the saved routine of jumps | hardware::slices_play_in_the_order_written |
| SAVED FLIP: pad during Flip | 58 | Restarts the playing Flip from its beginning. | SAME | the score is the saved routine of jumps | hardware::slices_play_in_the_order_written |
| SAVED FLIP: SHIFT + pad | 58 | Queues a Flip until its start point, or cancels one already playing. | SAME | the score is the saved routine of jumps | hardware::slices_play_in_the_order_written |
| SAMPLER mode (SAMPLER button) | 53 | Eight pads trigger sampler slots. | SAME | "shots": any piece of any song or bank, on any beats | upgrade::a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on<br>soundshot::a_sound_is_heard_where_it_is_asked_for |
| SAMPLER: PARAMETER 1 | 53 | Switches among sample banks A to D. | SAME | booth.bank: files or made sounds as a folder | bank::every_sound_of_a_bank_starts_on_its_bar_and_is_named |
| SAMPLER: SHIFT + pad | 54 | Stops that sample slot. | SAME | "shots": any piece of any song or bank, on any beats | upgrade::a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on<br>soundshot::a_sound_is_heard_where_it_is_asked_for |
| SCRATCH BANK mode (SHIFT + SAMPLER) | 59 | Pads load one of eight scratch bank slots onto the deck. | SAME | a bank folder scratched like any song | bank::the_made_sounds_can_be_scratched_and_hit |
| SCRATCH BANK: SHIFT + pad | 59 | Reloads the previously loaded track. | SAME | a bank folder scratched like any song | bank::the_made_sounds_can_be_scratched_and_hit |
| FX TRIGGER mode | 94 | Without a computer or in Instant Scratch, held pads fire Beat FX at preset beats. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| Pad mode button pressed twice (option) | 28 | Utility option allowing mode changes by double-pressing a mode button. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| **deck pads** | | | | | |
| SLOT/PAD 1-4 buttons | 60 | Four deck-side buttons acting on the selected deck pad mode. | SAME | any number of places, each a play "from" it | hardware::play_starts_at_the_written_place_and_stops_there |
| HOT CUE mode (deck HOT CUE button) | 60 | SLOT/PAD buttons set and play Hot Cues 1 to 4. | SAME | any number of places, each a play "from" it | hardware::play_starts_at_the_written_place_and_stops_there |
| Deck HOT CUE: SHIFT + SLOT/PAD | 60 | Deletes that cue. | SAME | any number of places, each a play "from" it | hardware::play_starts_at_the_written_place_and_stops_there |
| SAVED LOOP mode (SHIFT + deck HOT CUE) | 62 | SLOT/PAD buttons store loops in slots 1 to 4. | SAME | notes loop BAR BARS NAME | shelf::marks_cues_and_loops_are_kept_and_shown |
| Deck SAVED LOOP: SHIFT + SLOT/PAD | 62 | Plays the stored loop from its start; pressing again cancels. | SAME | notes loop BAR BARS NAME | shelf::marks_cues_and_loops_are_kept_and_shown |
| SCRATCH BANK mode (SCRATCH BANK button) | 61 | SLOT/PAD buttons load scratch bank slots 1 to 4. | SAME | a bank folder scratched like any song | bank::the_made_sounds_can_be_scratched_and_hit |
| Deck SCRATCH BANK: SHIFT + SLOT/PAD | 61 | Reloads the previously loaded track. | SAME | a bank folder scratched like any song | bank::the_made_sounds_can_be_scratched_and_hit |
| SAMPLER mode (SHIFT + SCRATCH BANK) | 63 | SLOT/PAD buttons play sampler slots 1 to 4. | SAME | "shots": any piece of any song or bank, on any beats | upgrade::a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on<br>soundshot::a_sound_is_heard_where_it_is_asked_for |
| Deck SAMPLER: SHIFT + SLOT/PAD | 63 | Stops that sample slot. | SAME | "shots": any piece of any song or bank, on any beats | upgrade::a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on<br>soundshot::a_sound_is_heard_where_it_is_asked_for |
| **instant scratch** | | | | | |
| INSTANT SCRATCH button | 66 | Toggles the built-in scratch sound mode; lit when on. | SAME | a bank folder scratched like any song | bank::the_made_sounds_can_be_scratched_and_hit |
| SLOT/PAD 1-4 in Instant Scratch | 67 | Load one of four internal scratch sounds, looping if deck is running. | SAME | a bank folder scratched like any song | bank::the_made_sounds_can_be_scratched_and_hit |
| START/STOP in Instant Scratch | 67 | Starts looping the loaded scratch sound; requires input switch set to A or B. | SAME | a bank folder scratched like any song | bank::the_made_sounds_can_be_scratched_and_hit |
| Instant Scratch fixed limits | 66 | Range 8 percent; key lock, sync, slip, reverse, deck pads, Silent Cue, Smooth Echo disabled. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| **slip** | | | | | |
| Slip Pause | 64 | Pausing keeps the track position advancing silently. | SAME | write the detour, then play on at the bar the song would have reached | hardware::after_a_detour_the_song_is_where_it_would_have_been |
| Slip Braking | 64 | Braked stops also keep position advancing underneath. | SAME | write the detour, then play on at the bar the song would have reached | hardware::after_a_detour_the_song_is_where_it_would_have_been |
| Slip Scratch | 64 | Track position advances while you scratch. | SAME | write the detour, then play on at the bar the song would have reached | hardware::after_a_detour_the_song_is_where_it_would_have_been |
| Slip Loop | 64 | After looping, playback resumes where the track would be. | SAME | write the detour, then play on at the bar the song would have reached | hardware::after_a_detour_the_song_is_where_it_would_have_been |
| Slip Reverse | 64 | Reverse play returns to the forward position afterwards. | SAME | write the detour, then play on at the bar the song would have reached | hardware::after_a_detour_the_song_is_where_it_would_have_been |
| Slip Hot Cue | 64 | Held cue pad plays from cue, then returns to the running position. | SAME | write the detour, then play on at the bar the song would have reached | hardware::after_a_detour_the_song_is_where_it_would_have_been |
| **mixer** | | | | | |
| Input selector switch (per channel) | 69 | Chooses computer A, computer B, or the external phono/line input. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| TRIM knob | 69 | Sets channel input level. | SAME | "trim_db" on each play | upgrade::trim_and_a_12_db_eq_boost_are_played_as_written |
| HI knob | 69 | Channel treble isolator, from full cut to plus 6 dB. | SAME | moves "low", "mid", "high" -60 to +12 dB | controls::a_band_of_the_eq_kills_its_own_band_only<br>upgrade::trim_and_a_12_db_eq_boost_are_played_as_written |
| MID knob | 69 | Channel mid isolator, from full cut to plus 6 dB. | SAME | moves "low", "mid", "high" -60 to +12 dB | controls::a_band_of_the_eq_kills_its_own_band_only<br>upgrade::trim_and_a_12_db_eq_boost_are_played_as_written |
| LOW knob | 69 | Channel bass isolator, from full cut to plus 6 dB. | SAME | moves "low", "mid", "high" -60 to +12 dB | controls::a_band_of_the_eq_kills_its_own_band_only<br>upgrade::trim_and_a_12_db_eq_boost_are_played_as_written |
| SILENT CUE button | 69 | Mutes the deck's track; press again to unmute. | SAME | "level" moves with shapes (linear, scurve, slow, fast, hold) | controls::a_level_is_what_was_asked<br>upgrade::a_move_goes_the_way_its_shape_says |
| Silent Cue release by Hot Cue | 70 | Triggering a cue also unmutes a silenced deck. | SAME | "level" moves with shapes (linear, scurve, slow, fast, hold) | controls::a_level_is_what_was_asked<br>upgrade::a_move_goes_the_way_its_shape_says |
| Channel fader | 69 | Sets channel output level following the chosen curve. | SAME | "level" moves with shapes (linear, scurve, slow, fast, hold) | controls::a_level_is_what_was_asked<br>upgrade::a_move_goes_the_way_its_shape_says |
| Channel level indicator | 69 | Meters channel level before the fader. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| CH 1/2 CURVE knob | 71 | Chooses how volume rises along each channel fader. | SAME | "level" moves with shapes (linear, scurve, slow, fast, hold) | controls::a_level_is_what_was_asked<br>upgrade::a_move_goes_the_way_its_shape_says |
| CH fader REVERSE switch | 71 | Inverts channel fader direction. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| MASTER LEVEL knob | 69 | Sets master output volume. | SAME | master "level"; the peak is held at -1 dBTP | upgrade::the_master_moves_and_compressor_act_on_the_whole_mix<br>controls::the_master_keeps_the_true_peak_under_minus_one |
| CLIP indicator | 69 | Blinks when master output is overdriven. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Master level indicator | 70 | Meters the master output. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| **crossfader** | | | | | |
| Crossfader | 69 | Balances decks 1 and 2 from left to right. | SAME | "crossfader" {a, b, points, curve} | crossfader::a_juggle_is_one_line_and_each_side_is_heard_alone |
| CURVE knob | 72 | Sets crossfader response from gradual blend to sharp cut. | SAME | curve "cut" or "blend"; any other shape as level moves | crossfader::a_blend_holds_the_power |
| FEELING ADJUST knob | 72 | Changes how heavy the crossfader feels mechanically. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| Crossfader REVERSE switch | 72 | Swaps crossfader direction. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| Crossfader cut range (utility software) | 28 | Sets silent dead zone width at both ends; ignored if both channels external. | SAME | curve "cut" or "blend"; any other shape as level moves | crossfader::a_blend_holds_the_power |
| Crossfader volume smoothing (utility software) | 28 | Sets ramp time softening abrupt level jumps; disabled in some two-computer or external setups. | SAME | "fade_in_ms", "fade_out_ms", "fade_shape" | upgrade::a_cut_takes_the_length_and_shape_written |
| **headphones** | | | | | |
| Headphones LEVEL knob | 74 | Sets headphone volume. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| Headphones MIX knob | 74 | Balances cued channel against master in headphones. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| Headphones cue fader | 74 | Blends channel 1 and channel 2 in the cue signal. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| **booth** | | | | | |
| BOOTH LEVEL knob | 75 | Sets booth monitor volume. | NOT NEEDED | monitor speakers in a booth: there is no room and no monitor |  |
| **microphone** | | | | | |
| OFF/ON/TALKOVER switch | 77 | Disables mic, enables it, or enables it while ducking other audio when speaking. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC indicator | 77 | Dark is off, steady is on, blinking is talkover. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC 1 LEVEL knob | 77 | Sets microphone 1 volume. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC 2 LEVEL knob | 77 | Sets microphone 2 volume. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC EQ HI knob | 78 | Boosts or cuts mic treble by up to 12 dB. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC EQ LOW knob | 78 | Boosts or cuts mic bass by up to 12 dB. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| ECHO knob (microphone) | 78 | Adds echo to the microphone. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| ATT. knobs (rear) | 14 | Trim microphone input level to suit the microphone used. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| **aux and external** | | | | | |
| AUX OFF/LINE/PORTABLE switch | 80 | Mutes aux, or selects line source or mobile device input level. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| AUX LEVEL knob | 80 | Sets aux input volume. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| LINE/PHONO selector switches (rear) | 79 | Match each external input to line source or MM turntable. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| External mixing without computer | 79 | Channels set to PHONO/LINE mix connected players or turntables standalone. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| **filter effects** | | | | | |
| FILTER knob (per channel) | 81 | Controls the filter or effect currently assigned to that channel. | SAME | "hp" / "lp" with "resonance" | controls::a_filter_cuts_its_side_and_leaves_the_other<br>upgrade::resonance_lifts_what_is_at_the_cutoff |
| FILTER effect | 82 | Low-pass turning left, high-pass turning right; second setting is resonance. | SAME | "hp" / "lp" with "resonance" | controls::a_filter_cuts_its_side_and_leaves_the_other<br>upgrade::resonance_lifts_what_is_at_the_cutoff |
| DUB ECHO effect | 82 | Echo on mids turning left, highs turning right; second setting feedback. | SAME | fx "delay.dub" | fx_delay::dub_repeats_on_the_beat_and_gets_darker |
| NOISE effect | 82 | Mixes in filtered white noise swept by the knob; second setting noise level. | SAME | fx "filter.noise" | fx_reverb_filter::formant_talks_drive_distorts_and_noise_is_added_at_its_level |
| PITCH effect | 83 | Lowers or raises pitch; second setting limits range, up to two octaves. | SAME | fx "pitch.sweep" | fx_more::sweep_moves_the_pitch_by_its_semitones |
| WIDE FILTER effect | 83 | Stronger low/high-pass that fully silences at the extremes; second setting resonance. | SAME | "hp" / "lp" with "resonance" | controls::a_filter_cuts_its_side_and_leaves_the_other<br>upgrade::resonance_lifts_what_is_at_the_cutoff |
| **effects** | | | | | |
| FX SELECT: ECHO | 84 | Selects the effect on this button, Echo by default. | SAME | "echo" send, "echo_beats", "echo_feedback"; fx "delay.beat" | hardware::an_echo_repeats_at_the_written_share_of_a_beat<br>controls::the_echo_comes_back_on_its_beats_and_dies_away |
| SHIFT + ECHO (BEAT FX) | 86 | Switches the buttons to built-in Beat FX. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| FX SELECT: SPIN | 84 | Selects the effect on this button, Spin by default. | SAME | "spinback" {at, beats, speed} | upgrade::a_spinback_takes_the_speed_written |
| SHIFT + SPIN (SOFTWARE FX) | 86 | Switches the buttons to Serato software effects. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| FX SELECT: FLANGER | 84 | Selects the effect on this button, Flanger by default. | SAME | colour "flanger"; fx "mod.flanger" | fx_last::flanger_sweeps_steps_on_the_beat_and_freezes |
| FX SELECT: REVERB | 84 | Selects the effect on this button, Reverb by default. | SAME | fx "reverb.*"; "reverb" send, size, damping | fx_reverb_filter::a_room_falls_at_its_decay_time<br>upgrade::reverb_size_sets_how_long_the_tail_is |
| FX SELECT: BRAKE | 84 | Selects the effect on this button, Brake by default. | SAME | "brake" {at, beats}; fx "pitch.brake" | upgrade::a_brake_or_spinback_takes_the_whole_deck_and_then_it_is_silent<br>fx_more::brake_slows_to_a_stop_and_stays_silent_until_the_span_ends |
| SHIFT + BRAKE (BANK A) | 93 | Loads effect bank A. | SAME | "fx" chain of up to 8; saved chains by name | chains::a_chain_by_name_is_its_effects_in_order<br>chains::the_dj_saves_a_chain_and_plays_it |
| FX SELECT: DUCK DOWN | 84 | Selects the effect on this button, Duck Down by default. | SAME | fx "slice.stutter" with "pitch.sweep" down | fx_more::stutter_repeats_the_start_of_each_step_and_the_slice_shrinks<br>fx_more::sweep_moves_the_pitch_by_its_semitones |
| SHIFT + DUCK DOWN (BANK B) | 93 | Loads effect bank B. | SAME | "fx" chain of up to 8; saved chains by name | chains::a_chain_by_name_is_its_effects_in_order<br>chains::the_dj_saves_a_chain_and_plays_it |
| Multiple software effects | 86 | One Beat FX plus up to five software effects can run together. | SAME | "fx" chain of up to 8; saved chains by name | chains::a_chain_by_name_is_its_effects_in_order<br>chains::the_dj_saves_a_chain_and_plays_it |
| FX SELECT held + rotary selector | 27 | Changes the effect assigned to that button; unavailable with two computers. | SAME | "fx" chain of up to 8; saved chains by name | chains::a_chain_by_name_is_its_effects_in_order<br>chains::the_dj_saves_a_chain_and_plays_it |
| Effect lever ON (per channel) | 84 | Applies effect only while held; springs back to centre. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| Effect lever LOCK ON | 85 | Keeps effect applied until lever is returned to centre. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| LEVEL/DEPTH knob | 85 | Sets effect amount; fully left leaves the sound dry. | SAME | every setting written, and moving ones as [bar, value] points | fx_registry::a_setting_moves_as_written |
| Beat left/right buttons | 85 | Step the effect's beat length or value. | SAME | beat values follow the written tempo; any number of beats | upgrade::a_colour_sweep_stays_on_the_beat_while_the_tempo_moves |
| SHIFT + beat left/right (PARAMETER) | 87 | Adjusts the effect's secondary parameter. | SAME | every setting written, and moving ones as [bar, value] points | fx_registry::a_setting_moves_as_written |
| TAP button | 86 | Sets tempo manually by tapping. | NOT NEEDED | tempo and grid are measured; a BPM can be typed (deck.fix) |  |
| SHIFT + TAP (AUTO BPM) | 86 | Returns to automatic tempo detection. | NOT NEEDED | tempo and grid are measured; a BPM can be typed (deck.fix) |  |
| **beat fx** | | | | | |
| ECHO | 87 | Fading beat-timed repeats, 1/32 to 16 beats; high-pass secondary; not cue-monitored. | SAME | "echo" send, "echo_beats", "echo_feedback"; fx "delay.beat" | hardware::an_echo_repeats_at_the_written_share_of_a_beat<br>controls::the_echo_comes_back_on_its_beats_and_dies_away |
| TIME SWEEP ECHO | 87 | Echo whose delay stretches to the chosen beat value; rate secondary. | SAME | fx "delay.tape" | fx_delay::tape_bends_the_pitch_down_as_the_delay_grows |
| DUCKING ECHO | 87 | Echo emerging when faders mute the sound; high-pass secondary. | SAME | send up, then the play ends: the repeats go on | booth::the_echo_goes_on_after_the_fader_is_shut |
| ECHO OUT | 88 | Cuts the input and leaves fading echoes; high-pass secondary. | SAME | send up, then the play ends: the repeats go on | booth::the_echo_goes_on_after_the_fader_is_shut |
| FILL OUT | 88 | Plays a rhythmic roll fill, mutes input, then echoes out; seven fills or random. | SAME | a "roll", then an echo out | upgrade::a_roll_repeats_its_slice_and_the_song_then_is_where_it_would_have_been<br>booth::the_echo_goes_on_after_the_fader_is_shut |
| SPIRAL | 88 | Reverberant delay, 1/16 to 16 beats; speed secondary. | SAME | fx "delay.tape" (pitch follows the time) with a reverb | fx_delay::tape_bends_the_pitch_down_as_the_delay_grows |
| HELIX | 89 | Layers a repeating captured loop; full-right knob freezes it; speed secondary. | WORSE | fx "slice.roll" / "slice.stutter" hold and repeat a slice; no held loop that takes new sound on top as it goes round | fx_more::roll_holds_one_slice_to_the_end |
| HELIX OUT | 89 | Captured repeats rising in speed and pitch like reverb; fade-out secondary. | SAME | fx "delay.rising" or "delay.pitch" | fx_delay::pitch_echo_climbs_by_its_semitones_at_every_repeat |
| DELAY | 89 | Single beat-timed repeat, 1/32 to 4 beats; swing secondary. | SAME | "echo" send, "echo_beats", "echo_feedback"; fx "delay.beat" | hardware::an_echo_repeats_at_the_written_share_of_a_beat<br>controls::the_echo_comes_back_on_its_beats_and_dies_away |
| REVERB | 90 | Adds room reverb, 1 to 100 percent; high-pass secondary. | SAME | fx "reverb.*"; "reverb" send, size, damping | fx_reverb_filter::a_room_falls_at_its_decay_time<br>upgrade::reverb_size_sets_how_long_the_tail_is |
| ONE-SHOT SPIN | 90 | Fast backspin on the playing sound, 1/16 to 64 beats; brake speed secondary. | SAME | "spinback" {at, beats, speed} | upgrade::a_spinback_takes_the_speed_written |
| ONE-SHOT BRAKE | 90 | Gradually slows to a stop, 1/16 to 64 beats; spin speed secondary. | SAME | "brake" {at, beats}; fx "pitch.brake" | upgrade::a_brake_or_spinback_takes_the_whole_deck_and_then_it_is_silent<br>fx_more::brake_slows_to_a_stop_and_stays_silent_until_the_span_ends |
| DUCK DOWN | 90 | Roll that fades while pitch falls, up to 2 beats or random. | SAME | fx "slice.stutter" with "pitch.sweep" down | fx_more::stutter_repeats_the_start_of_each_step_and_the_slice_shrinks<br>fx_more::sweep_moves_the_pitch_by_its_semitones |
| FLANGER | 91 | Beat-cycled flanging, 1/16 to 64 beats; depth secondary. | SAME | colour "flanger"; fx "mod.flanger" | fx_last::flanger_sweeps_steps_on_the_beat_and_freezes |
| PHASER | 91 | Beat-cycled phasing, 1/16 to 64 beats; depth secondary. | SAME | colour "phaser" | upgrade::a_colour_effect_acts_only_where_it_is_written<br>chains::the_phaser_and_the_flanger_can_be_held_and_pulsed |
| HP FILTER | 91 | High-pass sweeping in time with the beat; fine cycle secondary. | SAME | hp/lp points on the beat; fx "filter.sweep" | controls::a_filter_sweep_falls_steadily<br>fx_reverb_filter::sweep_notch_and_peak_sit_where_hz_says |
| LP FILTER | 91 | Low-pass sweeping in time with the beat; fine cycle secondary. | SAME | hp/lp points on the beat; fx "filter.sweep" | controls::a_filter_sweep_falls_steadily<br>fx_reverb_filter::sweep_notch_and_peak_sit_where_hz_says |
| TRANS | 92 | Rhythmically chops the sound, 1/16 to 16 beats; duty secondary. | SAME | "gate" {every, open}; fx "slice.gate" (any share of a beat, triplets too) | upgrade::a_gate_opens_and_shuts_as_written<br>fx_more::gate_opens_on_the_beat_for_its_share |
| ROLL | 92 | Captures audio at activation and repeats it, 1/16 to 16 beats. | SAME | "roll" {at, beats, slice}; fx "slice.roll" | upgrade::a_roll_repeats_its_slice_and_the_song_then_is_where_it_would_have_been<br>fx_last::a_very_short_roll_repeats_its_slice_without_clicks |
| FADER SYNTH (SINE) | 92 | Sine tone generator, pitch level -3 to +3; scale secondary; fader can't adjust. | WORSE | "tones": held notes of any pitch and length; one plain tone only: no saw or square shapes, no pitch ridden by a fader | tone::a_tone_has_its_note_its_length_and_soft_edges |
| FADER SYNTH (SAW) | 92 | Sawtooth version of the synth, with nine selectable scales. | WORSE | "tones": held notes of any pitch and length; one plain tone only: no saw or square shapes, no pitch ridden by a fader | tone::a_tone_has_its_note_its_length_and_soft_edges |
| FADER SYNTH (SQUARE) | 92 | Square-wave version of the synth, with nine selectable scales. | WORSE | "tones": held notes of any pitch and length; one plain tone only: no saw or square shapes, no pitch ridden by a fader | tone::a_tone_has_its_note_its_length_and_soft_edges |
| **smooth echo** | | | | | |
| SMOOTH ECHO ON button | 95 | Arms automatic echo on chosen trigger actions; lit when on. | SAME | written where wanted: the send before a cut, fader, or load | booth::the_echo_goes_on_after_the_fader_is_shut |
| SHIFT + SMOOTH ECHO (SAMPLER FX label) | 12 | Panel label shows Sampler FX; manual text never explains it. | SAME | written where wanted: the send before a cut, fader, or load | booth::the_echo_goes_on_after_the_fader_is_shut |
| **utility** | | | | | |
| Settings menu navigation | 97 | Hold BACK, turn and press selector to edit; BACK cancels or closes. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| SMOOTH ECHO trigger: CROSSFADER | 98 | Echo when crossfader mutes the deck; on by default. | SAME | written where wanted: the send before a cut, fader, or load | booth::the_echo_goes_on_after_the_fader_is_shut |
| SMOOTH ECHO trigger: CH FADER | 98 | Echo when channel fader mutes; on by default. | SAME | written where wanted: the send before a cut, fader, or load | booth::the_echo_goes_on_after_the_fader_is_shut |
| SMOOTH ECHO trigger: HOT CUE | 98 | Echo when a cue fires; off by default. | SAME | written where wanted: the send before a cut, fader, or load | booth::the_echo_goes_on_after_the_fader_is_shut |
| SMOOTH ECHO trigger: SILENT CUE | 98 | Echo when Silent Cue is used; on by default. | SAME | written where wanted: the send before a cut, fader, or load | booth::the_echo_goes_on_after_the_fader_is_shut |
| SMOOTH ECHO trigger: LOAD | 98 | Echo when a track loads; on by default. | SAME | written where wanted: the send before a cut, fader, or load | booth::the_echo_goes_on_after_the_fader_is_shut |
| SMOOTH ECHO BEATS | 98 | Echo length from 1/8 to 8 beats, default 1/4. | SAME | written where wanted: the send before a cut, fader, or load | booth::the_echo_goes_on_after_the_fader_is_shut |
| SMOOTH ECHO number of beats to trigger (crossfader) | 98 | Sets 0 to 4 beats for crossfader triggering, default 0. | SAME | written where wanted: the send before a cut, fader, or load | booth::the_echo_goes_on_after_the_fader_is_shut |
| SMOOTH ECHO LEVEL | 98 | Echo volume, steps 0 to 36, default 18. | SAME | written where wanted: the send before a cut, fader, or load | booth::the_echo_goes_on_after_the_fader_is_shut |
| MIC ECHO BEATS | 98 | Microphone echo timing, 1/8 to 8 beats, default 1. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| POWER MANAGEMENT | 99 | Idle auto-off, on by default. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| DEMO/S.SAVER | 99 | Disabled, demo after 1, 5 or 10 minutes, or screen saver; default 10. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| MOTOR TORQUE | 99 | Platter torque low or high (default). | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| TALKOVER MODE | 99 | Advanced ducks only mids (default); normal ducks everything. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| TALKOVER LEVEL | 99 | Ducking depth 6, 12, 18 (default) or 24 dB. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC LOW CUT | 99 | Removes microphone low frequencies; on by default. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| PHONES OUT | 99 | Headphones stereo (default) or split mono. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| MIC TO BOOTH | 99 | Sends mic to booth output; on by default. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC LMT (MSTR) | 99 | Limits mic in master output; on by default. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC LMT (BOOTH) | 100 | Limits mic in booth output; on by default. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MASTER OUT | 100 | Master stereo (default) or mono. | SAME | "colour": width 0 | upgrade::width_closes_a_wide_sound_to_mono_and_autopan_moves_it_from_side_to_side |
| MASTER ATT. | 100 | Master attenuation 0 (default), -6 or -12 dB. | SAME | master "level"; the peak is held at -1 dBTP | upgrade::the_master_moves_and_compressor_act_on_the_whole_mix<br>controls::the_master_keeps_the_true_peak_under_minus_one |
| MASTER LIMITER | 100 | Master distortion protection; on by default. | SAME | always on, true peak -1 dBTP | controls::the_master_keeps_the_true_peak_under_minus_one |
| BOOTH OUT | 100 | Booth stereo (default) or mono. | NOT NEEDED | monitor speakers in a booth: there is no room and no monitor |  |
| BOOTH ATT. | 100 | Booth attenuation 0 (default), -6 or -12 dB. | NOT NEEDED | monitor speakers in a booth: there is no room and no monitor |  |
| **setup/display** | | | | | |
| JOG DISP. BRT. | 100 | Jog screen brightness 1 to 5, default 5. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| LED BRIGHTNESS | 100 | Brightness of buttons, pads and effect screen, 1 to 3, default 3. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| SLIP FLASHING | 100 | Whether slip-capable buttons blink on pressing SLIP; enabled by default. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| SLIP LIT TYPE | 101 | SLIP lamp steady, blinking during slip (default), or blinking whenever enabled. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| MIDI MODE | 101 | Auto controller behaviour for Serato (default) or always generic MIDI. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| FACTORY RESET | 101 | Restores factory settings. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Power Management behaviour | 101 | Off mode after 20 silent idle minutes; left SLIP button wakes. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Jog screen: waveform view | 15 | Shows speed, tempo, key, time, loop, both detailed waveforms and marker. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Jog screen: virtual deck view | 17 | Shows times, speed, key shift, Slip, Key Sync, Hot Cue and playback point. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Jog screen: artwork view | 18 | Shows track artwork with speed, time, loop, BPM and key. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Jog screen: DJ logo view | 19 | Shows a custom logo with track figures. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Effect section display | 85 | Small screen showing bank, effect name, BPM mode, BPM, beats and sub-parameter. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Setting Utility: DDJ INPUT tab | 23 | Checks input selector positions from the computer. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Setting Utility: DDJ OUTPUT audio routing | 24 | Chooses which signals go to the computer over each USB pair. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Setting Utility: USB Output Level | 24 | Raises level sent to computer; too high distorts. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Setting Utility: ASIO buffer size | 25 | Windows buffer slider trading dropouts against latency. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Setting Utility: FX BANK editor | 26 | Assigns FILTER and FX button effects into banks A or B. | SAME | "fx" chain of up to 8; saved chains by name | chains::a_chain_by_name_is_its_effects_in_order<br>chains::the_dj_saves_a_chain_and_plays_it |
| FX bank option: HOLD PARAMETER | 27 | Keeps parameter changes made after loading a bank. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| FX bank option: SMOOTHING | 27 | Fades back to dry gradually when an effect stops. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Preference: LOOP options | 28 | Chooses fixed-length loop or Auto Beat Loop for the AUTO LOOP button. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Preference: Time Mode | 28 | Elapsed or remaining time in waveform, artwork and logo views. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Preference: Display HOT CUE INDICATOR | 29 | Checked shows the cue indicator; unchecked mirrors Serato's virtual deck cue information. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Preference: DJ LOGO DISPLAY image | 29 | Transfers or deletes a custom bmp, jpeg, png or gif logo. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Setting Utility: About tab | 29 | Shows firmware and software versions. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| USB audio output options | 30 | Routable feeds include record mixes, post-fader, crossfader sides, mic and aux. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| USB FX send channels | 30 | USB channels 4 and 5 are fixed as effect sends. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| USB ports A and B | 14 | Connect up to two computers. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| MASTER 1 outputs (XLR) | 13 | Balanced main output to amplifier or speakers. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| MASTER 2 outputs (RCA) | 14 | Unbalanced main output. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| BOOTH outputs (TRS) | 14 | Balanced booth monitor output. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| PHONES jacks (6.3 and 3.5 mm) | 13 | Front headphone outputs. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| CH 1 inputs (RCA) | 14 | External line or phono source for channel 1. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| CH 2 inputs (RCA) | 14 | External line or phono source for channel 2. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Signal GND terminal | 14 | Turntable ground wire connection. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| AUX inputs (RCA) | 14 | Line-level auxiliary source. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| MIC 1 input (XLR/TRS combo) | 14 | First microphone connection. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| MIC 2 input (TRS) | 14 | Second microphone connection. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Power button (rear) | 14 | Turns the unit on and off. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| DC IN terminal | 14 | Power from the supplied AC adapter. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Cord hook | 32 | Secures the adapter cable against accidental unplugging. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Kensington security slot | 13 | Attaches a cable lock. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Use with other DJ software (MIDI) | 105 | Works as a MIDI controller; some buttons may not be usable. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |

## DDJ-FLX10 (all-in-one controller)

Manual: <https://downloads.support.alphatheta.com/manuals/dj-controllers/DDJ-FLX10/DDJ-FLX10_DRI1822D_manual.pdf>

| control | page | what it does | verdict | in our booth, or why not | test |
|---|---|---|---|---|---|
| **browse** | | | | | |
| Rotary selector: turn | 11 | Moves the library cursor up and down. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| Rotary selector: SHIFT+turn | 11 | Zooms the enlarged waveform in or out; right enlarges. | SAME | the DJ asks to "look" at bars: numbers to sixteenths | tools::zoom_shows_sixteenths |
| Rotary selector: press | 11 | Loads highlighted track to deck, or opens folder or list. | SAME | the next play names the next song | booth::a_song_left_alone_is_its_own_mix |
| Rotary selector: press twice | 11 | Copies the other deck's track here; if playing, same position (instant double). | SAME | a second play of the same song at the same place | hardware::two_decks_hold_the_same_song_at_the_same_place |
| BACK button: press | 12 | Moves cursor between folder tree and track list (Serato: library and crates). | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| BACK button: SHIFT+press | 12 | rekordbox: shows or hides the playlist palette. | NOT NEEDED | no screen or USB sticks: he reads the whole song list as text and names songs |  |
| BACK button: SHIFT+press (Serato) | 13 | Sends a track to the Prepare panel. | SAME | booth.shelf crates | shelf::search_filters_and_crates |
| BACK button: hold | 154 | Opens Utilities mode; unavailable while connected to running rekordbox (Serato entry: page 13). | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| VIEW button: press | 12 | rekordbox: enlarges browser and shrinks decks; press again to restore. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| VIEW button: hold | 12 | rekordbox: adds or removes selected track from Tag List. | SAME | booth.shelf crates | shelf::search_filters_and_crates |
| VIEW button: SHIFT+press | 12 | rekordbox: jumps cursor to Related Tracks. | SAME | booth.shelf find: text, BPM, key, genre, rating, crate; sort | shelf::search_filters_and_crates |
| VIEW button: press (Serato) | 13 | Changes the Serato screen layout. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| VIEW button: SHIFT+press (Serato) | 13 | Cycles the Serato panel display. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| **deck** | | | | | |
| CUE/LOOP CALL left: press | 14 | Calls a stored cue or loop point. | SAME | notes cue BAR NAME COMMENT / forget; listed for the DJ | shelf::marks_cues_and_loops_are_kept_and_shown |
| CUE/LOOP CALL left: SHIFT+press | 14 | Saves the current cue or loop point. | SAME | notes cue BAR NAME COMMENT / forget; listed for the DJ | shelf::marks_cues_and_loops_are_kept_and_shown |
| CUE/LOOP CALL right: press | 14 | Calls a stored cue or loop point. | SAME | notes cue BAR NAME COMMENT / forget; listed for the DJ | shelf::marks_cues_and_loops_are_kept_and_shown |
| CUE/LOOP CALL right: SHIFT+press | 15 | Deletes the called cue or loop point. | SAME | notes cue BAR NAME COMMENT / forget; listed for the DJ | shelf::marks_cues_and_loops_are_kept_and_shown |
| CUE/LOOP CALL left/right: press (Serato) | 24 | Chooses a loop slot. | SAME | notes loop BAR BARS NAME | shelf::marks_cues_and_loops_are_kept_and_shown |
| CUE/LOOP CALL left: SHIFT+press (Serato) | 24 | Locks the loop slot. | SAME | notes loop BAR BARS NAME | shelf::marks_cues_and_loops_are_kept_and_shown |
| CUE/LOOP CALL right: SHIFT+press (Serato) | 24 | Deletes the loop slot. | SAME | notes loop BAR BARS NAME | shelf::marks_cues_and_loops_are_kept_and_shown |
| QUANTIZE button: press | 16 | Toggles Quantize. | SAME | every place is a bar number on the grid; off the grid by writing a fraction | booth::a_part_goes_off_and_comes_back_on_its_beat |
| QUANTIZE button: SHIFT+tap | 16 | Tap tempo for that deck. | NOT NEEDED | tempo and grid are measured; a BPM can be typed (deck.fix) |  |
| QUANTIZE button (left deck): press in Off mode | 16 | Wakes the unit from automatic power-off. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| SLIP button: press | 16 | Toggles Slip mode; underlying playback keeps advancing during scratches, loops, hot cues. | SAME | write the detour, then play on at the bar the song would have reached | hardware::after_a_detour_the_song_is_where_it_would_have_been |
| SLIP button: SHIFT+press | 16 | Toggles Vinyl mode. | SAME | write the detour, then play on at the bar the song would have reached | hardware::after_a_detour_the_song_is_where_it_would_have_been |
| JOG FEEL knob | 16 | Sets jog wheel resistance; clockwise is heavier. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| BEAT SYNC button: press | 16 | Matches tempo and beatgrid to master deck (Serato: syncs multiple decks). | BETTER | every play is locked in tempo and phase to the grid | booth::a_song_at_another_tempo_lands_on_the_beats_of_the_mix |
| BEAT SYNC button: press while synced | 16 | Turns Beat Sync off. | SAME | "bpm" on a play: its own tempo, sync off | own_tempo::its_beats_come_at_its_own_tempo_and_at_the_pitch_it_had |
| BEAT SYNC button: hold while synced | 16 | rekordbox Sync Rate: playing deck at original, double or half BPM. | SAME | "time": 0.5, 1 or 2 | controls::a_song_in_half_or_double_time_lands_on_the_mix_beats |
| BEAT SYNC button: SHIFT+press | 17 | rekordbox: makes this deck the master. | SAME | "tempo": [[bar, BPM]], glides and jumps | controls::the_hits_follow_the_mix_tempo_through_jumps_and_glides |
| BEAT SYNC button: SHIFT+press (Serato) | 25 | Turns Sync off. | SAME | "bpm" on a play: its own tempo, sync off | own_tempo::its_beats_come_at_its_own_tempo_and_at_the_pitch_it_had |
| TEMPO slider | 17 | Changes playback speed. | SAME | "tempo": [[bar, BPM]], glides and jumps | controls::the_hits_follow_the_mix_tempo_through_jumps_and_glides |
| KEY SYNC button: press | 17 | Shifts track key to match the other deck. | SAME | the song list says which key move fits | upgrade::the_sheet_says_which_key_move_makes_two_songs_go_together |
| KEY SYNC button: SHIFT+press | 17 | Returns playing track to its original key. | SAME | "key": semitones, fractions too | controls::key_moves_the_pitch_and_not_the_drums |
| TEMPO RESET button: press | 17 | Restores original speed regardless of slider position. | SAME | "tempo": [[bar, BPM]], glides and jumps | controls::the_hits_follow_the_mix_tempo_through_jumps_and_glides |
| TEMPO RESET button: SHIFT+press | 17 | Cycles tempo range: rekordbox 6, 10, 16, WIDE; Serato 8, 16, 50 (percent). | WORSE | a play runs 0.84 to 1.16 times, 0.5 to 1.5 with "wide"; no further than half or one and a half times; a deck's WIDE goes from stopped to double | upgrade::wide_lifts_the_key_and_tempo_limits_and_says_so |
| PLAY/PAUSE button: press | 19 | Starts or pauses the track. | SAME | play "at" + "bars"; "stops" | hardware::play_starts_at_the_written_place_and_stops_there |
| PLAY/PAUSE button: SHIFT+press (Serato) | 28 | Stutter: restarts playback from the temporary cue. | SAME | short plays of one place, one after another | hardware::a_stutter_is_the_same_beat_again |
| CUE button: press | 19 | Sets cue when paused; returns and pauses when playing; hold to preview. | SAME | the place is written as "from"; playing it again is another play | hardware::a_cue_held_for_a_beat_sounds_that_beat_and_stops |
| CUE button: SHIFT+press | 19 | Jumps to the start of the track. | SAME | play "from": any song bar, fractional | hardware::play_starts_at_the_written_place_and_stops_there |
| 4 BEAT JUMP left/right: press | 19 | Jumps back or forward four beats in rhythm. | SAME | the next play's "from" moved by the jump, any size | hardware::a_beat_jump_is_the_next_play_one_beat_on |
| 4 BEAT JUMP left/right: hold | 19 | Fast-reverses or fast-forwards until released. | SAME | the next play's "from" moved by the jump, any size | hardware::a_beat_jump_is_the_next_play_one_beat_on |
| 4 BEAT JUMP left/right: SHIFT+press | 19 | Jumps 16 beats. | SAME | the next play's "from" moved by the jump, any size | hardware::a_beat_jump_is_the_next_play_one_beat_on |
| SHIFT button: hold | 20 | Gives other controls their secondary functions. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| SHIFT button: press twice | 20 | Shows or hides the Digital Marker on the jog display. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| DECK SELECT button: press | 20 | Switches the deck this side controls (1/3 or 2/4). | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| DECK SELECT button: SHIFT+press | 20 | Toggles Dual Deck mode. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| SLIP REVERSE button: press and hold | 21 | Momentary reverse with slip return; ends automatically after eight beats. | SAME | forward, a reversed play, forward again where the song would be | hardware::a_reversed_slice_between_two_forward_plays_is_the_censor_button |
| SLIP REVERSE button: SHIFT+press | 21 | Latched reverse; SHIFT+press again cancels. | SAME | play "reverse": true | controls::reverse_plays_the_same_frames_backwards |
| LOOP IN 1/2X button: press | 21 | Sets the loop start. | SAME | play "loop": bars | booth::a_loop_repeats_the_same_beats_without_a_click |
| LOOP IN 1/2X button: press during loop | 21 | Halves loop length. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| LOOP IN 1/2X button: SHIFT+press during loop | 21 | Lets the jog wheel move the loop start. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| LOOP OUT 2X button: press | 21 | Sets loop end and starts looping. | SAME | play "loop": bars | booth::a_loop_repeats_the_same_beats_without_a_click |
| LOOP OUT 2X button: press during loop | 21 | Doubles loop length. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| LOOP OUT 2X button: SHIFT+press | 22 | Returns to last loop start and resumes looping. | SAME | play "loop": bars | booth::a_loop_repeats_the_same_beats_without_a_click |
| LOOP OUT 2X button: SHIFT+press during loop | 22 | Lets the jog wheel move the loop end. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| 4 BEAT/EXIT button: press | 22 | Starts a four-beat auto loop. | SAME | play "loop": bars | booth::a_loop_repeats_the_same_beats_without_a_click |
| 4 BEAT/EXIT button: press during loop | 22 | Exits the loop. | SAME | play "loop": bars | booth::a_loop_repeats_the_same_beats_without_a_click |
| 4 BEAT/EXIT button: SHIFT+press | 22 | Toggles the loop's active state (Active Loop). | NOT NEEDED | guards a live player against dead air: a written mix is checked whole before it is rendered |  |
| **jog** | | | | | |
| Jog wheel: top, Vinyl on | 20 | Scratches the track. | SAME | "scratches": record moves in ms with shapes, fader openings | turntable::a_written_bar_is_exactly_one_bar_and_every_note_and_fader_is_on_time<br>controls::a_scratch_in_the_mix_keeps_its_note_on_the_beat |
| Jog wheel: outer ring, or top with Vinyl off | 20 | Pitch bend: nudges speed faster or slower. | SAME | "bend", "nudge_ms", "ride" | own_tempo::a_bend_pushes_the_record_on_and_it_stays_there<br>combined::nudge_moves_the_whole_play_by_its_milliseconds_with_a_loop_and_a_brake |
| Jog wheel: SHIFT+turn top | 20 | Adjusts beatgrid spacing. | SAME | deck.fix: shift beats or ms, half, double, typed BPM, pins, lock | upgrade::a_wrong_grid_is_put_right_in_one_step_and_the_opposite_step_puts_it_back<br>upgrade::bar_1_moves_by_milliseconds_too |
| Jog wheel: SHIFT+turn side | 20 | Slides the whole beatgrid earlier or later. | SAME | deck.fix: shift beats or ms, half, double, typed BPM, pins, lock | upgrade::a_wrong_grid_is_put_right_in_one_step_and_the_opposite_step_puts_it_back<br>upgrade::bar_1_moves_by_milliseconds_too |
| Jog wheel: with 4 BEAT JUMP held | 20 | Faster search in the turning direction (Serato: Skip mode). | SAME | play "from": any song bar, fractional | hardware::play_starts_at_the_written_place_and_stops_there |
| **pads** | | | | | |
| Performance pads (8 per side) | 19 | Trigger the functions of the selected pad mode. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| HOT CUE mode button: press | 17 | Selects Hot Cue mode. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| HOT CUE mode button: SHIFT+press | 17 | rekordbox: selects Keyboard mode. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| HOT CUE mode button: hold (Serato) | 26 | Selects Saved Flip mode. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| HOT CUE mode button: SHIFT+press (Serato) | 26 | Selects Pitch Play mode. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| PAD FX1 mode button: press | 17 | Selects Pad FX mode 1 (Serato: Pad FX). | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| PAD FX1 mode button: SHIFT+press | 18 | rekordbox: selects Pad FX mode 2. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| PAD FX1 mode button: SHIFT+press (Serato) | 27 | Selects Roll mode. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| BEAT JUMP mode button: press | 18 | Selects Beat Jump mode. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| BEAT JUMP mode button: SHIFT+press | 18 | rekordbox: selects Beat Loop mode. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| BEAT JUMP mode button: SHIFT+press (Serato) | 27 | Selects Auto Loop mode. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| SAMPLER mode button: press | 18 | Selects Sampler mode. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| SAMPLER mode button: SHIFT+press | 18 | Selects Key Shift mode. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| PAGE left/right: press | 18 | rekordbox: changes pad page; Serato: adjusts mode parameter (page 27). | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| PAGE left/right: hold | 18 | Shows pad assignments on the jog display. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| PAGE left/right: SHIFT+press | 18 | rekordbox: changes jog display screen. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| PAGE left/right: SHIFT+hold (Serato) | 27 | Changes jog display screen. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| Pad mode: Hot Cue (rekordbox) | 78 | Sets or plays hot cues; pages A-H and I-P; loops storable. | SAME | any number of places, each a play "from" it | hardware::play_starts_at_the_written_place_and_stops_there |
| Pad mode: Hot Cue, SHIFT+pad | 79 | Clears the hot cue or loop on that pad. | SAME | any number of places, each a play "from" it | hardware::play_starts_at_the_written_place_and_stops_there |
| Pad mode: Hot Cue (Serato) | 126 | Sets or plays eight hot cues; SHIFT+pad clears. | SAME | any number of places, each a play "from" it | hardware::play_starts_at_the_written_place_and_stops_there |
| Pad mode: Saved Flip (Serato, expansion) | 134 | Saves and plays recorded hot cue sequences in six slots. | SAME | the score is the saved routine of jumps | hardware::slices_play_in_the_order_written |
| Pad mode: Saved Flip, SHIFT+pad | 135 | Starts Flip when playback reaches its start; during Flip playback, cancels it. | SAME | the score is the saved routine of jumps | hardware::slices_play_in_the_order_written |
| Pad mode: Keyboard (rekordbox, SHIFT+HOT CUE) | 84 | Plays one hot cue at semitone pitches; PAGE changes pitch set. | SAME | shots or plays of one cue with "key" | combined::a_shot_plays_a_tune_from_one_note |
| Pad mode: Pitch Play (Serato, expansion) | 129 | Plays chosen hot cue at different pitches; PAGE changes range. | SAME | shots or plays of one cue with "key" | combined::a_shot_plays_a_tune_from_one_note |
| Pad mode: Pitch Play, SHIFT+pad | 129 | Chooses which hot cue is pitched. | SAME | shots or plays of one cue with "key" | combined::a_shot_plays_a_tune_from_one_note |
| Pad mode: Pitch Play, SHIFT+PAGE | 130 | Moves the pitch range by semitones. | SAME | shots or plays of one cue with "key" | combined::a_shot_plays_a_tune_from_one_note |
| Pad mode: Pad FX 1 (rekordbox) | 80 | Hold pad for effect; pages A-H and I-P. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| Pad mode: Pad FX 2 (rekordbox, SHIFT+PAD FX1) | 81 | Second effect bank, Q-X and Y-AF. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| Pad mode: Pad FX Release FX (rekordbox) | 82 | While holding an effect, tap a Release FX pad to end with it. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| Pad mode: Pad FX (Serato) | 127 | Effect A-H sounds while pad held. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| Pad mode: Roll (Serato, SHIFT+PAD FX1) | 131 | Hold for loop roll, 1/8 to 16 beats; track continues underneath. | SAME | "roll" {at, beats, slice}; fx "slice.roll" | upgrade::a_roll_repeats_its_slice_and_the_song_then_is_where_it_would_have_been<br>fx_last::a_very_short_roll_repeats_its_slice_without_clicks |
| Pad mode: Beat Jump (rekordbox) | 82 | Pads jump 1, 2, 4, 8 beats backward or forward; PAGE changes sizes. | SAME | the next play's "from" moved by the jump, any size | hardware::a_beat_jump_is_the_next_play_one_beat_on |
| Pad mode: Beat Jump (Serato) | 128 | Jump left/right, halve or double size, previous track, search, censor. | SAME | the next play's "from" moved by the jump, any size | hardware::a_beat_jump_is_the_next_play_one_beat_on |
| Pad mode: Beat Loop (rekordbox, SHIFT+BEAT JUMP) | 85 | Latching loops 1/64 to 2 beats; same pad cancels; PAGE changes sizes. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| Pad mode: Auto Loop (Serato, SHIFT+BEAT JUMP) | 132 | Loops 1/8 to 16 beats; same pad cancels; PAGE halves or doubles. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| Pad mode: Auto Loop, SHIFT+PAGE | 132 | Shifts the loop by its own length. | SAME | "loop" of any length, halved or doubled by the next play | controls::a_loop_repeats_its_bars_down_to_a_sixteenth<br>chains::a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th |
| Pad mode: Sampler (rekordbox) | 82 | Plays 16 slots per bank across decks; PAGE changes bank. | SAME | "shots": any piece of any song or bank, on any beats | upgrade::a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on<br>soundshot::a_sound_is_heard_where_it_is_asked_for |
| Pad mode: Sampler, SHIFT+pad (rekordbox) | 83 | Loads selected track into slot; during playback stops it (page 84). | SAME | "shots": any piece of any song or bank, on any beats | upgrade::a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on<br>soundshot::a_sound_is_heard_where_it_is_asked_for |
| Pad mode: Sampler (Serato) | 128 | Plays slots in four banks of eight; PAGE changes bank. | SAME | booth.bank: files or made sounds as a folder | bank::every_sound_of_a_bank_starts_on_its_bar_and_is_named |
| Pad mode: Sampler, SHIFT+pad (Serato) | 129 | Stops the playing slot. | SAME | "shots": any piece of any song or bank, on any beats | upgrade::a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on<br>soundshot::a_sound_is_heard_where_it_is_asked_for |
| Pad mode: Key Shift (rekordbox, SHIFT+SAMPLER) | 86 | Changes playing track's key by semitones; SHIFT+KEY SYNC restores. | SAME | "key": semitones, fractions too | controls::key_moves_the_pitch_and_not_the_drums |
| Pad mode: Key Shift (Serato, expansion) | 133 | Changes track key; PAGE cycles up, middle and down ranges. | SAME | "key": semitones, fractions too | controls::key_moves_the_pitch_and_not_the_drums |
| **stems** | | | | | |
| ACTIVE PART DRUMS: press | 22 | Mutes or solos drums, per software setting (Serato: mute). | WORSE | move "beat" (drums and bass together); low EQ for the bass; decided so by the owner (DJAI-626): kick, bass and percussion are one file, three files per song; take the bass out with the low EQ or a filter | controls::the_drums_go_off_and_on_on_their_beat |
| ACTIVE PART DRUMS: SHIFT+press twice | 22 | Doubles track to other deck: drums only here, drums muted there. | WORSE | move "beat" (drums and bass together); low EQ for the bass; decided so by the owner (DJAI-626): kick, bass and percussion are one file, three files per song; take the bass out with the low EQ or a filter | controls::the_drums_go_off_and_on_on_their_beat |
| ACTIVE PART VOCAL: press | 23 | Mutes or solos vocals, per software setting (Serato: mute). | SAME | move "voice" or "music" to -60 dB | booth::a_part_goes_off_and_comes_back_on_its_beat |
| ACTIVE PART VOCAL: SHIFT+press twice | 23 | Doubles track to other deck: vocals only here, vocals muted there. | SAME | two plays of one song, each with other parts down | hardware::two_decks_hold_the_same_song_at_the_same_place<br>booth::a_part_goes_off_and_comes_back_on_its_beat |
| ACTIVE PART INST: press | 23 | Mutes or solos instrumental (Serato: mutes bass and melody). | SAME | move "voice" or "music" to -60 dB | booth::a_part_goes_off_and_comes_back_on_its_beat |
| ACTIVE PART INST: SHIFT+press twice | 23 | Doubles track to other deck: instrumental only here, muted there. | SAME | two plays of one song, each with other parts down | hardware::two_decks_hold_the_same_song_at_the_same_place<br>booth::a_part_goes_off_and_comes_back_on_its_beat |
| EQ knobs in Part ISO mode | 51 | Set part levels: rekordbox HI=inst, MID=vocal, LOW=drums; Serato HI=vocal, MID=bass/melody. | WORSE | move "beat" (drums and bass together); low EQ for the bass; decided so by the owner (DJAI-626): kick, bass and percussion are one file, three files per song; take the bass out with the low EQ or a filter | controls::the_drums_go_off_and_on_on_their_beat |
| Headphones CUE (channel): SHIFT+press | 52 | Switches that channel's EQ knobs between EQ and Part ISO. | NOT NEEDED | choosing pad modes and shift layers: the score names the action itself |  |
| FX PART SELECT VOCAL | 54 | Applies Beat and Colour FX to vocals when lit; combinable. | SAME | "voice.echo", "beat.hp", fx with "part" | upgrade::an_echo_on_one_part_repeats_only_that_part<br>upgrade::a_filter_on_one_part_leaves_the_other_parts_as_they_were |
| FX PART SELECT DRUMS | 54 | Applies Beat and Colour FX to drums when lit; combinable. | WORSE | move "beat" (drums and bass together); low EQ for the bass; decided so by the owner (DJAI-626): kick, bass and percussion are one file, three files per song; take the bass out with the low EQ or a filter | controls::the_drums_go_off_and_on_on_their_beat |
| FX PART SELECT INST | 54 | Applies Beat and Colour FX to instrumental when lit; all three lit means everything. | SAME | "voice.echo", "beat.hp", fx with "part" | upgrade::an_echo_on_one_part_repeats_only_that_part<br>upgrade::a_filter_on_one_part_leaves_the_other_parts_as_they_were |
| **mix point** | | | | | |
| MIX POINT SELECT left: press | 15 | rekordbox: picks mix point from the other deck's cue or hot cues. | SAME | both places are written: "at" in the mix and "from" in the song | hardware::play_starts_at_the_written_place_and_stops_there |
| MIX POINT SELECT left: SHIFT+press | 15 | Cancels Mix Point Link. | SAME | both places are written: "at" in the mix and "from" in the song | hardware::play_starts_at_the_written_place_and_stops_there |
| MIX POINT SELECT right: press | 15 | rekordbox: picks mix point from the other deck's cue or hot cues. | SAME | both places are written: "at" in the mix and "from" in the song | hardware::play_starts_at_the_written_place_and_stops_there |
| MIX POINT SELECT right: SHIFT+press | 15 | Chooses which playing deck to mix with. | SAME | both places are written: "at" in the mix and "from" in the song | hardware::play_starts_at_the_written_place_and_stops_there |
| MIX POINT SELECT left: press (Serato) | 24 | Lowers track key. | SAME | "key": semitones, fractions too | controls::key_moves_the_pitch_and_not_the_drums |
| MIX POINT SELECT right: press (Serato) | 24 | Raises track key. | SAME | "key": semitones, fractions too | controls::key_moves_the_pitch_and_not_the_drums |
| MIX POINT SELECT right: SHIFT+press (Serato) | 24 | Changes the other deck shown in jog waveform view. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| MIX POINT LINK button: press | 15 | rekordbox: opens and confirms linked automatic start; press again cancels or relinks (page 103). | SAME | both places are written: "at" in the mix and "from" in the song | hardware::play_starts_at_the_written_place_and_stops_there |
| MIX POINT LINK button: SHIFT+press | 15 | Silent: mutes incoming track from its start until the chosen point; toggles. | SAME | "level" moves with shapes (linear, scurve, slow, fast, hold) | controls::a_level_is_what_was_asked<br>upgrade::a_move_goes_the_way_its_shape_says |
| MIX POINT LINK button: press (Serato) | 24 | Toggles Key Lock. | SAME | on by itself above a 2 % move; drums keep their pitch | booth::the_beat_keeps_its_pitch_and_its_hits_at_another_tempo<br>controls::under_two_percent_the_pitch_follows_the_tempo_as_on_a_deck |
| **mixer** | | | | | |
| Input selector A/LINE/B (channels without phono) | 50 | Chooses deck A side, line input or deck B side. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Input selector A/PHONO-LINE/B (CH3/CH4) | 50 | Chooses deck A side, rear phono/line input or deck B side. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| TRIM knobs (4) | 51 | Set each channel's input gain. | SAME | "trim_db" on each play | upgrade::trim_and_a_12_db_eq_boost_are_played_as_written |
| Channel level meters (4) | 51 | Show channel level before the fader. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| EQ HI knobs (4) | 51 | Boost or cut highs per channel (EQ mode). | SAME | moves "low", "mid", "high" -60 to +12 dB | controls::a_band_of_the_eq_kills_its_own_band_only<br>upgrade::trim_and_a_12_db_eq_boost_are_played_as_written |
| EQ MID knobs (4) | 51 | Boost or cut mids per channel (EQ mode). | SAME | moves "low", "mid", "high" -60 to +12 dB | controls::a_band_of_the_eq_kills_its_own_band_only<br>upgrade::trim_and_a_12_db_eq_boost_are_played_as_written |
| EQ LOW knobs (4) | 51 | Boost or cut lows per channel (EQ mode). | SAME | moves "low", "mid", "high" -60 to +12 dB | controls::a_band_of_the_eq_kills_its_own_band_only<br>upgrade::trim_and_a_12_db_eq_boost_are_played_as_written |
| Channel faders (4) | 52 | Set each channel's volume. | SAME | "level" moves with shapes (linear, scurve, slow, fast, hold) | controls::a_level_is_what_was_asked<br>upgrade::a_move_goes_the_way_its_shape_says |
| Headphones CUE buttons (4 channels) | 52 | Send that channel to headphones. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| Headphones CUE button (master) | 52 | Sends master to headphones. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| MASTER LEVEL knob | 51 | Sets master output volume. | SAME | master "level"; the peak is held at -1 dBTP | upgrade::the_master_moves_and_compressor_act_on_the_whole_mix<br>controls::the_master_keeps_the_true_peak_under_minus_one |
| BOOTH LEVEL knob | 51 | Sets booth output volume. | NOT NEEDED | monitor speakers in a booth: there is no room and no monitor |  |
| CLIP indicator | 51 | Flashes slowly near distortion, fast when distorting. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Master level meter | 51 | Shows master output level. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| HEADPHONES LEVEL knob | 52 | Sets headphone volume. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| HEADPHONES MIX knob | 52 | Balances cued channels against master in headphones. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| SAMPLER VOL knob | 52 | Sets sampler volume. | WORSE | "level" on each shot entry; no one level over all shots at once | upgrade::a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on |
| SAMPLER CUE button | 53 | Sends sampler to headphones. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| Channel fader start: SHIFT+fader | 91 | Raising starts from cue; lowering returns and pauses; software setting applies. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| **mic** | | | | | |
| MIC OFF/ON/TALKOVER switch | 53 | Turns mics on or off; talkover ducks music while you speak. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC indicator | 104 | Lit for ON, flashing for TALKOVER. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC EQ HI knob | 105 | Cuts or boosts mic highs, 12 dB range at 10 kHz. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC EQ LOW knob | 105 | Cuts or boosts mic lows, 12 dB range at 100 Hz. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC1 LEVEL knob | 53 | Sets microphone 1 volume. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC2 LEVEL knob | 53 | Sets microphone 2 volume. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| MIC FX reverb (rekordbox screen) | 105 | Software-only reverb for the microphone. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| **crossfader** | | | | | |
| Crossfader assign switches (A/THRU/B) | 52 | Routes each channel to crossfader side A, side B, or bypass. | SAME | "crossfader" {a, b, points, curve} | crossfader::a_juggle_is_one_line_and_each_side_is_heard_alone |
| Crossfader | 52 | Blends channels assigned to sides A and B. | SAME | "crossfader" {a, b, points, curve} | crossfader::a_juggle_is_one_line_and_each_side_is_heard_alone |
| Crossfader Start: SHIFT+crossfader | 91 | Moving from end starts from cue; moving back returns and pauses. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| Crossfader curve (rekordbox) | 108 | Software setting: gradual or sharp rise. | SAME | curve "cut" or "blend"; any other shape as level moves | crossfader::a_blend_holds_the_power |
| Crossfader curve (Serato) | 153 | Set in Serato mixer tab, slow to fast. | SAME | curve "cut" or "blend"; any other shape as level moves | crossfader::a_blend_holds_the_power |
| Crossfader Cut Lag (rekordbox) | 109 | Silent zone at each edge, 0.3 to 5.5 mm; default 1.0 mm. | SAME | curve "cut" or "blend"; any other shape as level moves | crossfader::a_blend_holds_the_power |
| Utility CR FDR CUT LAG | 157 | Edge silent zone, steps 0 to 52; default 7. | SAME | curve "cut" or "blend"; any other shape as level moves | crossfader::a_blend_holds_the_power |
| **beat fx** | | | | | |
| Effects section display | 54 | Shows effect name, AUTO/TAP, BPM, channel and parameter (detail page 92). | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| BEAT left: press | 54 | Shortens the Beat FX beat value. | SAME | beat values follow the written tempo; any number of beats | upgrade::a_colour_sweep_stays_on_the_beat_while_the_tempo_moves |
| BEAT left: SHIFT+press | 54 | Auto BPM mode. | NOT NEEDED | tempo and grid are measured; a BPM can be typed (deck.fix) |  |
| BEAT right: press | 55 | Lengthens the Beat FX beat value. | SAME | beat values follow the written tempo; any number of beats | upgrade::a_colour_sweep_stays_on_the_beat_while_the_tempo_moves |
| BEAT right: SHIFT+press | 55 | Tap BPM mode; tap to enter tempo. | NOT NEEDED | tempo and grid are measured; a BPM can be typed (deck.fix) |  |
| BEAT FX select knob | 55 | Chooses the Beat FX. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| BEAT FX CH select knob | 55 | Targets sampler, mic, channel 1-4 or master. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| BEAT FX LEVEL/DEPTH knob | 55 | Adjusts effect amount or parameter. | SAME | every setting written, and moving ones as [bar, value] points | fx_registry::a_setting_moves_as_written |
| BEAT FX ON/OFF button: press | 55 | Toggles the effect; flashes while on. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| BEAT FX ON/OFF button: SHIFT+press | 55 | rekordbox: toggles Release FX. | SAME | fx on a play, one part, a shot, a scratch or the master | fx_registry::an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written<br>fx_registry::an_effect_on_a_shot_and_a_scratch |
| BEAT FX indicators | 55 | Show target channels; flash when effect is on. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Beat FX: LOW CUT ECHO | 94 | Fading repeats with low end removed; 1/16-16 beats. | SAME | "echo" send, "echo_beats", "echo_feedback"; fx "delay.beat" | hardware::an_echo_repeats_at_the_written_share_of_a_beat<br>controls::the_echo_comes_back_on_its_beats_and_dies_away |
| Beat FX: ECHO | 94 | Fading beat-timed repeats; 1/16-16 beats. | SAME | "echo" send, "echo_beats", "echo_feedback"; fx "delay.beat" | hardware::an_echo_repeats_at_the_written_share_of_a_beat<br>controls::the_echo_comes_back_on_its_beats_and_dies_away |
| Beat FX: MULTI TAP DELAY | 94 | Up to seven delays in eighth-beat units. | SAME | fx "delay.taps" | fx_last::taps_echo_at_the_written_places_each_softer |
| Beat FX: SPIRAL | 95 | Reverberant delay whose pitch bends when time changes. | SAME | fx "delay.tape" (pitch follows the time) with a reverb | fx_delay::tape_bends_the_pitch_down_as_the_delay_grows |
| Beat FX: REVERB | 95 | Reverb; BEAT sets size 1-100 percent, LEVEL/DEPTH the mix. | SAME | fx "reverb.*"; "reverb" send, size, damping | fx_reverb_filter::a_room_falls_at_its_decay_time<br>upgrade::reverb_size_sets_how_long_the_tail_is |
| Beat FX: TRANS | 95 | Rhythmically chops the sound. | SAME | "gate" {every, open}; fx "slice.gate" (any share of a beat, triplets too) | upgrade::a_gate_opens_and_shuts_as_written<br>fx_more::gate_opens_on_the_beat_for_its_share |
| Beat FX: ENIGMA JET | 95 | Flanger with endlessly rising or falling pitch. | SAME | fx "mod.barber" | fx_more::barber_sweeps_one_way |
| Beat FX: FLANGER | 96 | One-cycle flanger sweep, 1/16-64 beats. | SAME | colour "flanger"; fx "mod.flanger" | fx_last::flanger_sweeps_steps_on_the_beat_and_freezes |
| Beat FX: PHASER | 96 | Beat-timed phaser sweep, 1/16-64 beats. | SAME | colour "phaser" | upgrade::a_colour_effect_acts_only_where_it_is_written<br>chains::the_phaser_and_the_flanger_can_be_held_and_pulsed |
| Beat FX: STRETCH | 96 | Records input and plays it time-stretched. | SAME | fx "slice.retro", "pitch.halftime" | fx_last::retro_goes_at_half_speed_keeps_the_pitch_and_is_back_on_time |
| Beat FX: SLIP ROLL | 96 | Repeats a captured slice; recaptures when length changes. | SAME | "roll" {at, beats, slice}; fx "slice.roll" | upgrade::a_roll_repeats_its_slice_and_the_song_then_is_where_it_would_have_been<br>fx_last::a_very_short_roll_repeats_its_slice_without_clicks |
| Beat FX: ROLL | 97 | Repeats a slice captured at switch-on. | SAME | "roll" {at, beats, slice}; fx "slice.roll" | upgrade::a_roll_repeats_its_slice_and_the_song_then_is_where_it_would_have_been<br>fx_last::a_very_short_roll_repeats_its_slice_without_clicks |
| Beat FX: MOBIUS (SAW) | 97 | Mixes in endlessly rising or falling saw tone; works without input. | WORSE | effect "tonal_riser", fx "mod.barber"; no endlessly rising tone; a riser climbs once | controls::every_effect_is_there_and_ends_or_starts_on_its_beat |
| Beat FX: MOBIUS (TRI) | 98 | Same endless sweep using a triangle tone. | WORSE | effect "tonal_riser", fx "mod.barber"; no endlessly rising tone; a riser climbs once | controls::every_effect_is_there_and_ends_or_starts_on_its_beat |
| **colour fx** | | | | | |
| COLOR knobs (4) | 55 | Set Sound Color FX amount and direction per channel. | SAME | "hp" / "lp" with "resonance" | controls::a_filter_cuts_its_side_and_leaves_the_other<br>upgrade::resonance_lifts_what_is_at_the_cutoff |
| SOUND COLOR FX buttons | 56 | Choose one effect for all channels; press flashing button to cancel (page 99). | SAME | every setting written, and moving ones as [bar, value] points | fx_registry::a_setting_moves_as_written |
| Colour FX: SPACE | 99 | Reverb; left favours lows and mids, right mids and highs. | SAME | fx "reverb.*"; "reverb" send, size, damping | fx_reverb_filter::a_room_falls_at_its_decay_time<br>upgrade::reverb_size_sets_how_long_the_tail_is |
| Colour FX: DUB ECHO | 100 | Echo; left on mids, right on highs. | SAME | fx "delay.dub" | fx_delay::dub_repeats_on_the_beat_and_gets_darker |
| Colour FX: CRUSH | 100 | Crushing distortion; right side adds high-pass. | SAME | colour "bitcrusher"; fx "dist.lofi" | upgrade::a_colour_effect_acts_only_where_it_is_written<br>fx_more::lofi_holds_samples_has_hiss_and_wows |
| Colour FX: PITCH | 100 | Lowers pitch leftward, raises it rightward. | SAME | fx "pitch.sweep" | fx_more::sweep_moves_the_pitch_by_its_semitones |
| Colour FX: NOISE | 100 | Adds filtered white noise; knob sweeps its cutoff. | SAME | fx "filter.noise" | fx_reverb_filter::formant_talks_drive_distorts_and_noise_is_added_at_its_level |
| Colour FX: FILTER | 101 | Low-pass to the left, high-pass to the right. | SAME | "hp" / "lp" with "resonance" | controls::a_filter_cuts_its_side_and_leaves_the_other<br>upgrade::resonance_lifts_what_is_at_the_cutoff |
| **setup/display** | | | | | |
| MASTER 1 output (XLR) | 58 | Balanced main output. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| MASTER 2 output (RCA) | 58 | Unbalanced main output. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| BOOTH output (1/4 inch TRS) | 58 | Balanced booth monitor output. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| SIGNAL GND terminal | 58 | Turntable ground wire connection. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| LINE/PHONO switches (CH3/CH4, rear) | 59 | Match the input to turntable or line source. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| LINE/PHONO input terminals | 59 | Turntable or line source for CH3/CH4. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| LINE input terminals | 59 | Line-level source inputs. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| DMX output | 59 | Drives lighting fixtures from rekordbox. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| USB-B port | 59 | Computer connection. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| USB-A port | 60 | Computer connection via USB Type-A socket. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| MIC 1 input | 60 | Microphone socket. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| MIC 2 input | 60 | Second microphone socket. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Power switch | 60 | Turns the unit on or off. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| DC IN | 60 | Supplied AC adapter socket. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Cord hook | 60 | Secures the power cord against accidental unplugging. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Kensington slot | 58 | Anti-theft cable lock point. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| PHONES outputs (6.35 mm and 3.5 mm) | 61 | Front headphone sockets; 32 ohms or higher. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Jog display: Deck Info mode (rekordbox) | 33 | BPM, key, markers, time, speed, sync, stem status and waveform. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Jog display: Virtual Deck mode (Serato) | 43 | BPM, speed, loop, times, key, hot cue and position. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Jog display: Waveform mode | 36 | Enlarged waveforms of this deck and the mix deck (Serato page 45). | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Jog display: Artwork mode | 40 | Track artwork with deck status (Serato page 47). | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Jog display: DJ Logo mode | 41 | Logo with deck status (Serato page 48). | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Jog display: pad function view | 42 | Pad mode, pad assignments, colours and time (Serato page 49). | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| rekordbox Ring Brightness | 107 | Jog ring light off or levels 1-3. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| rekordbox Ring Color | 107 | Ring colour follows active part (two styles) or fixed custom colour. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| rekordbox Display Brightness (jog) | 107 | On Jog Display brightness 1-5. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| rekordbox Time Mode | 108 | Elapsed or remaining time on jog display. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| rekordbox Slip Mode Flashing | 108 | Enables flashing of slip-capable buttons. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| rekordbox Slip button LED | 108 | SLIP light steady or always blinking in Slip mode. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| rekordbox Fader Start | 108 | Enables SHIFT-based fader and crossfader start. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| rekordbox Booth Output: mic | 109 | Allows or blocks mic in booth output. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| rekordbox Talkover Mode | 109 | Advanced ducks mids only; Normal ducks everything (page 110). | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| rekordbox Talkover Level | 110 | Ducking depth: -6, -12, -18 or -24 dB. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| rekordbox Headphones output | 110 | Stereo or mono split, with optional left/right swap. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| rekordbox Display Brightness (effects) | 110 | Effects display brightness 1-3. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| rekordbox Master attenuator | 111 | Master output 0, -6 or -12 dB. | SAME | master "level"; the peak is held at -1 dBTP | upgrade::the_master_moves_and_compressor_act_on_the_whole_mix<br>controls::the_master_keeps_the_true_peak_under_minus_one |
| rekordbox Master mono/stereo | 111 | Master output mode. | SAME | "colour": width 0 | upgrade::width_closes_a_wide_sound_to_mono_and_autopan_moves_it_from_side_to_side |
| rekordbox Booth attenuator | 111 | Booth output 0, -6 or -12 dB. | NOT NEEDED | monitor speakers in a booth: there is no room and no monitor |  |
| rekordbox Booth mono/stereo | 111 | Booth output mode. | NOT NEEDED | monitor speakers in a booth: there is no room and no monitor |  |
| rekordbox Peak Limiter: Master/Booth | 111 | Guards main and booth outputs against digital clipping. | SAME | always on, true peak -1 dBTP | controls::the_master_keeps_the_true_peak_under_minus_one |
| rekordbox Peak Limiter: mic (master) | 111 | Limits mic added to master. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| rekordbox Peak Limiter: mic (booth) | 112 | Limits mic added to booth. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| rekordbox REC OUT | 112 | Includes mic in recording output. | BETTER | 24-bit WAV, FLAC and 320 MP3 of the mix | upgrade::the_run_writes_a_24_bit_wav_and_a_320_mp3_whose_peak_stays_under_the_ceiling |
| rekordbox Demo/Screen saver | 112 | Demo after 1, 5, 10 minutes, saver after 30, or disabled. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| rekordbox Power Management | 113 | Auto power-off after 20 idle minutes. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Utility POWER MANAGEMENT | 155 | Auto power-off on or off; default on (details page 157). | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Utility DEMO/S.SAVER | 155 | Demo delay, screen saver or disabled; default demo at 10 minutes. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Utility TALKOVER MODE | 155 | Advanced (default) or Normal ducking (explained page 158). | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| Utility TALKOVER LEVEL | 155 | Ducking depth -6 to -24 dB; default -18. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| Utility PHONES OUT | 155 | Stereo (default) or mono split headphones. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| Utility SPLIT CUE OUTPUT | 155 | Normal or swapped sides in mono split. | NOT NEEDED | no headphones: he reads the next song ahead, and rehearses bars before writing them in |  |
| Utility MIC TO BOOTH | 155 | Mic in booth output on (default) or off. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| Utility MIC LMT (MSTR) | 156 | Mic limiter on master; default on. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| Utility MIC LMT (BOOTH) | 156 | Mic limiter on booth; default on. | NOT NEEDED | a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked |  |
| Utility MASTER ATT. | 156 | Master attenuation 0, -6 or -12 dB. | SAME | master "level"; the peak is held at -1 dBTP | upgrade::the_master_moves_and_compressor_act_on_the_whole_mix<br>controls::the_master_keeps_the_true_peak_under_minus_one |
| Utility MASTER OUT | 156 | Master stereo (default) or mono. | SAME | "colour": width 0 | upgrade::width_closes_a_wide_sound_to_mono_and_autopan_moves_it_from_side_to_side |
| Utility MASTER LIMITER | 156 | Reduces master distortion; default on. | SAME | always on, true peak -1 dBTP | controls::the_master_keeps_the_true_peak_under_minus_one |
| Utility BOOTH ATT. | 156 | Booth attenuation 0, -6 or -12 dB. | NOT NEEDED | monitor speakers in a booth: there is no room and no monitor |  |
| Utility BOOTH OUT | 156 | Booth stereo (default) or mono. | NOT NEEDED | monitor speakers in a booth: there is no room and no monitor |  |
| Utility JOG RING BRT. | 156 | Ring light off or 1-3. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Utility JOG DISP. BRT. | 156 | Jog display brightness 1-5. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Utility DISPLAY BRT. | 157 | Effects display brightness 1-3. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Utility FACTORY RESET | 157 | Restores factory settings. | NOT NEEDED | preferences and stored defaults of the unit: each score says its own settings |  |
| Setting Utility: ASIO buffer size | 160 | Windows: trades latency against dropout risk. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Setting Utility: Software | 161 | Chooses which software's preference items are listed. | NOT NEEDED | sockets, power, computer and network links: the booth is one program |  |
| Setting Utility: Slip Mode Flashing | 161 | Serato: enables flashing of slip-related lights. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Setting Utility: Slip button LED | 162 | Serato: SLIP light steady or blinking. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Setting Utility: Fader Start options | 162 | Serato/other: enables fader start, optionally with Sync. | NOT NEEDED | the feel of a platter or a knob: nothing is turned by hand, every move is written |  |
| Setting Utility: JOG RING COLOR | 162 | Serato: ring colour mode 1, 2 or 3. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Setting Utility: Time Mode | 162 | Serato: elapsed or remaining on jog waveform screen. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Setting Utility: Display HOT CUE INDICATOR | 162 | Serato: hot cue display style in Virtual Deck view. | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
| Setting Utility: REC OUT | 162 | Serato/other: record with or without mic. | BETTER | 24-bit WAV, FLAC and 320 MP3 of the mix | upgrade::the_run_writes_a_24_bit_wav_and_a_320_mp3_whose_peak_stays_under_the_ceiling |
| Setting Utility: DJ Logo image | 163 | Transfers a custom picture to the jog displays; can delete (page 164). | NOT NEEDED | screen, lights and display settings: there is nothing to look at |  |
