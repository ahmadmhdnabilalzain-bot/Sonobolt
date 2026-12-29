"""Writes docs/BOOTH-VS-HARDWARE.md from the control lists of four makers' manuals and the booth function each stands for.

    python docs/handover/hardware-map/map.py docs/handover/hardware-map [JUNIT_XML]

LISTS_DIR holds cdj.tsv, a9.tsv, rev7.tsv and flx10.tsv (section, control, printed page, what it does, in our words). With
a junit file of a test run, every test a row cites is checked to exist and to have passed; a row whose test did not is
printed as an error and nothing is written.
"""
from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
T = {"base": "test_lean_booth", "ctl": "test_lean_booth_controls", "up": "test_lean_booth_upgrade",
     "tt": "test_lean_booth_turntable", "delay": "test_lean_booth_fx_delay", "more": "test_lean_booth_fx_more",
     "last": "test_lean_booth_fx_last", "rev": "test_lean_booth_fx_reverb_filter", "reg": "test_lean_booth_fx_registry",
     "xf": "test_lean_booth_crossfader", "chains": "test_lean_booth_chains", "comb": "test_lean_booth_combined",
     "censor": "test_lean_booth_censor", "own": "test_lean_booth_own_tempo", "bank": "test_lean_booth_bank",
     "shot": "test_lean_booth_soundshot", "shelf": "test_lean_booth_shelf", "tools": "test_lean_booth_tools",
     "snd": "test_lean_booth_sounds", "hw": "test_lean_booth_hardware", "pairs": "test_lean_booth_pairs"}

# key: (verdict, what does it in the booth, tests, what lacks or why not needed)
S, B, W, M, N = "SAME", "BETTER", "WORSE", "MISSING", "NOT NEEDED"
F: dict[str, tuple[str, str, str, str]] = {}


def f(key, verdict, booth="", tests="", why=""):
    F[key] = (verdict, booth, tests, why)


# transport, cue, loop, pads
f("play", S, 'play "at" + "bars"; "stops"', "hw:play_starts_at_the_written_place_and_stops_there")
f("seek", S, 'play "from": any song bar, fractional', "hw:play_starts_at_the_written_place_and_stops_there")
f("next", S, "the next play names the next song", "base:a_song_left_alone_is_its_own_mix")
f("reverse", S, 'play "reverse": true', "ctl:reverse_plays_the_same_frames_backwards")
f("slip_reverse", S, "forward, a reversed play, forward again where the song would be", "hw:a_reversed_slice_between_two_forward_plays_is_the_censor_button")
f("censor_auto", B, 'song notes "censor" and censor-words.txt: muted wherever it is played', "censor:a_marked_word_is_muted_where_it_is_played_and_only_there;censor:no_way_of_playing_it_sounds_it")
f("slip", S, "write the detour, then play on at the bar the song would have reached", "hw:after_a_detour_the_song_is_where_it_would_have_been")
f("scratch", S, '"scratches": record moves in ms with shapes, fader openings', "tt:a_written_bar_is_exactly_one_bar_and_every_note_and_fader_is_on_time;ctl:a_scratch_in_the_mix_keeps_its_note_on_the_beat")
f("scratch_pattern", S, 'scratch "spec": {"pattern": name}', "tt:the_existing_patterns_play_through_the_same_door")
f("bend", S, '"bend", "nudge_ms", "ride"', "own:a_bend_pushes_the_record_on_and_it_stays_there;comb:nudge_moves_the_whole_play_by_its_milliseconds_with_a_loop_and_a_brake")
f("hold_platter", S, "a scratch move of shape stop, or the play ends and the next one resumes", "tt:a_written_bar_is_exactly_one_bar_and_every_note_and_fader_is_on_time")
f("brake", S, '"brake" {at, beats}; fx "pitch.brake"', "up:a_brake_or_spinback_takes_the_whole_deck_and_then_it_is_silent;more:brake_slows_to_a_stop_and_stays_silent_until_the_span_ends")
f("spinup", S, '"spinup" {beats}', "up:a_spin_up_starts_from_standstill_and_lands_on_the_grid")
f("spinback", S, '"spinback" {at, beats, speed}', "up:a_spinback_takes_the_speed_written")
f("cue", S, 'the place is written as "from"; playing it again is another play', "hw:a_cue_held_for_a_beat_sounds_that_beat_and_stops")
f("cue_store", S, "notes cue BAR NAME COMMENT / forget; listed for the DJ", "shelf:marks_cues_and_loops_are_kept_and_shown")
f("auto_cue", S, "cue points in the song text: sections, drops, breaks, bar before the voice", "snd:cue_points_say_where_sections_drops_and_the_voice_are")
f("hotcue", S, 'any number of places, each a play "from" it', "hw:play_starts_at_the_written_place_and_stops_there")
f("stutter", S, "short plays of one place, one after another", "hw:a_stutter_is_the_same_beat_again")
f("loop", S, 'play "loop": bars', "base:a_loop_repeats_the_same_beats_without_a_click")
f("loop_size", S, '"loop" of any length, halved or doubled by the next play', "ctl:a_loop_repeats_its_bars_down_to_a_sixteenth;chains:a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th")
f("loop_save", S, "notes loop BAR BARS NAME", "shelf:marks_cues_and_loops_are_kept_and_shown")
f("roll", S, '"roll" {at, beats, slice}; fx "slice.roll"', "up:a_roll_repeats_its_slice_and_the_song_then_is_where_it_would_have_been;last:a_very_short_roll_repeats_its_slice_without_clicks")
f("beatjump", S, 'the next play\'s "from" moved by the jump, any size', "hw:a_beat_jump_is_the_next_play_one_beat_on")
f("slicer", S, "one short play per slice, in any order", "hw:slices_play_in_the_order_written")
f("flip", S, "the score is the saved routine of jumps", "hw:slices_play_in_the_order_written")
f("pitch_play", S, 'shots or plays of one cue with "key"', "comb:a_shot_plays_a_tune_from_one_note")
f("sampler", S, '"shots": any piece of any song or bank, on any beats', "up:a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on;shot:a_sound_is_heard_where_it_is_asked_for")
f("sampler_bank", S, "booth.bank: files or made sounds as a folder", "bank:every_sound_of_a_bank_starts_on_its_bar_and_is_named")
f("sampler_vol", W, '"level" on each shot entry', "up:a_shot_from_a_song_is_hit_on_each_bar_it_is_written_on", "no one level over all shots at once")
f("scratch_bank", S, "a bank folder scratched like any song", "bank:the_made_sounds_can_be_scratched_and_hit")
f("loop_capture", S, "a shot cuts any piece; booth.record keeps rendered bars as a sound", "tools:bars_of_a_mix_are_kept_as_a_sound")
# tempo, key, sync
f("tempo", S, '"tempo": [[bar, BPM]], glides and jumps', "ctl:the_hits_follow_the_mix_tempo_through_jumps_and_glides")
f("tempo_own", S, '"bpm" on a play: its own tempo, sync off', "own:its_beats_come_at_its_own_tempo_and_at_the_pitch_it_had")
f("tempo_range", W, 'a play runs 0.84 to 1.16 times, 0.5 to 1.5 with "wide"', "up:wide_lifts_the_key_and_tempo_limits_and_says_so", "no further than half or one and a half times; a deck's WIDE goes from stopped to double")
f("keylock", S, "on by itself above a 2 % move; drums keep their pitch", "base:the_beat_keeps_its_pitch_and_its_hits_at_another_tempo;ctl:under_two_percent_the_pitch_follows_the_tempo_as_on_a_deck")
f("sync", B, "every play is locked in tempo and phase to the grid", "base:a_song_at_another_tempo_lands_on_the_beats_of_the_mix")
f("half_double", S, '"time": 0.5, 1 or 2', "ctl:a_song_in_half_or_double_time_lands_on_the_mix_beats")
f("double_deck", S, "a second play of the same song at the same place", "hw:two_decks_hold_the_same_song_at_the_same_place")
f("key", S, '"key": semitones, fractions too', "ctl:key_moves_the_pitch_and_not_the_drums")
f("key_sync", S, "the song list says which key move fits", "up:the_sheet_says_which_key_move_makes_two_songs_go_together")
f("quantize", S, "every place is a bar number on the grid; off the grid by writing a fraction", "base:a_part_goes_off_and_comes_back_on_its_beat")
f("grid_fix", S, "deck.fix: shift beats or ms, half, double, typed BPM, pins, lock", "up:a_wrong_grid_is_put_right_in_one_step_and_the_opposite_step_puts_it_back;up:bar_1_moves_by_milliseconds_too")
f("tap", N, why="tempo and grid are measured; a BPM can be typed (deck.fix)")
# mixer
f("trim", S, '"trim_db" on each play', "up:trim_and_a_12_db_eq_boost_are_played_as_written")
f("eq", S, 'moves "low", "mid", "high" -60 to +12 dB', "ctl:a_band_of_the_eq_kills_its_own_band_only;up:trim_and_a_12_db_eq_boost_are_played_as_written")
f("eq_mode", S, '-60 dB kills a band; "eq_hz" moves the crossovers', "ctl:a_band_of_the_eq_kills_its_own_band_only;up:the_eq_crossover_can_be_moved")
f("fader", S, '"level" moves with shapes (linear, scurve, slow, fast, hold)', "ctl:a_level_is_what_was_asked;up:a_move_goes_the_way_its_shape_says")
f("cut_shape", S, '"fade_in_ms", "fade_out_ms", "fade_shape"', "up:a_cut_takes_the_length_and_shape_written")
f("xf", S, '"crossfader" {a, b, points, curve}', "xf:a_juggle_is_one_line_and_each_side_is_heard_alone")
f("xf_curve", S, 'curve "cut" or "blend"; any other shape as level moves', "xf:a_blend_holds_the_power")
f("master", S, 'master "level"; the peak is held at -1 dBTP', "up:the_master_moves_and_compressor_act_on_the_whole_mix;ctl:the_master_keeps_the_true_peak_under_minus_one")
f("limiter", S, "always on, true peak -1 dBTP", "ctl:the_master_keeps_the_true_peak_under_minus_one")
f("mono", S, '"colour": width 0', "up:width_closes_a_wide_sound_to_mono_and_autopan_moves_it_from_side_to_side")
f("balance", M, why="no left-right balance of the whole mix")
f("part_voice", S, 'move "voice" or "music" to -60 dB', "base:a_part_goes_off_and_comes_back_on_its_beat")
f("part_drums", W, 'move "beat" (drums and bass together); low EQ for the bass', "ctl:the_drums_go_off_and_on_on_their_beat", "decided so by the owner (DJAI-626): kick, bass and percussion are one file, three files per song; take the bass out with the low EQ or a filter")
f("part_fx", S, '"voice.echo", "beat.hp", fx with "part"', "up:an_echo_on_one_part_repeats_only_that_part;up:a_filter_on_one_part_leaves_the_other_parts_as_they_were")
f("part_split", S, "two plays of one song, each with other parts down", "hw:two_decks_hold_the_same_song_at_the_same_place;base:a_part_goes_off_and_comes_back_on_its_beat")
f("duck", S, '"duck" under a voice or a kick', "comb:a_play_ducks_under_anothers_kick_or_voice_and_comes_back")
f("mix_point", S, 'both places are written: "at" in the mix and "from" in the song', "hw:play_starts_at_the_written_place_and_stops_there")
f("record", B, "24-bit WAV, FLAC and 320 MP3 of the mix", "up:the_run_writes_a_24_bit_wav_and_a_320_mp3_whose_peak_stays_under_the_ceiling")
# effects
f("echo", S, '"echo" send, "echo_beats", "echo_feedback"; fx "delay.beat"', "hw:an_echo_repeats_at_the_written_share_of_a_beat;ctl:the_echo_comes_back_on_its_beats_and_dies_away")
f("echo_out", S, "send up, then the play ends: the repeats go on", "base:the_echo_goes_on_after_the_fader_is_shut")
f("echo_auto", S, "written where wanted: the send before a cut, fader, or load", "base:the_echo_goes_on_after_the_fader_is_shut")
f("pingpong", S, '"echo_pingpong": true', "up:a_ping_pong_echo_goes_left_then_right")
f("dub_echo", S, 'fx "delay.dub"', "delay:dub_repeats_on_the_beat_and_gets_darker")
f("tape_echo", S, 'fx "delay.tape"', "delay:tape_bends_the_pitch_down_as_the_delay_grows")
f("taps", S, 'fx "delay.taps"', "last:taps_echo_at_the_written_places_each_softer")
f("spiral", S, 'fx "delay.tape" (pitch follows the time) with a reverb', "delay:tape_bends_the_pitch_down_as_the_delay_grows")
f("reverb", S, 'fx "reverb.*"; "reverb" send, size, damping', "rev:a_room_falls_at_its_decay_time;up:reverb_size_sets_how_long_the_tail_is")
f("helix", W, 'fx "slice.roll" / "slice.stutter" hold and repeat a slice', "more:roll_holds_one_slice_to_the_end", "no held loop that takes new sound on top as it goes round")
f("helix_out", S, 'fx "delay.rising" or "delay.pitch"', "delay:pitch_echo_climbs_by_its_semitones_at_every_repeat")
f("flanger", S, 'colour "flanger"; fx "mod.flanger"', "last:flanger_sweeps_steps_on_the_beat_and_freezes")
f("phaser", S, 'colour "phaser"', "up:a_colour_effect_acts_only_where_it_is_written;chains:the_phaser_and_the_flanger_can_be_held_and_pulsed")
f("barber", S, 'fx "mod.barber"', "more:barber_sweeps_one_way")
f("mobius", W, 'effect "tonal_riser", fx "mod.barber"', "ctl:every_effect_is_there_and_ends_or_starts_on_its_beat", "no endlessly rising tone; a riser climbs once")
f("filter", S, '"hp" / "lp" with "resonance"', "ctl:a_filter_cuts_its_side_and_leaves_the_other;up:resonance_lifts_what_is_at_the_cutoff")
f("filter_beat", S, "hp/lp points on the beat; fx \"filter.sweep\"", "ctl:a_filter_sweep_falls_steadily;rev:sweep_notch_and_peak_sit_where_hz_says")
f("trans", S, '"gate" {every, open}; fx "slice.gate" (any share of a beat, triplets too)', "up:a_gate_opens_and_shuts_as_written;more:gate_opens_on_the_beat_for_its_share")
f("duck_down", S, 'fx "slice.stutter" with "pitch.sweep" down', "more:stutter_repeats_the_start_of_each_step_and_the_slice_shrinks;more:sweep_moves_the_pitch_by_its_semitones")
f("fill_out", S, 'a "roll", then an echo out', "up:a_roll_repeats_its_slice_and_the_song_then_is_where_it_would_have_been;base:the_echo_goes_on_after_the_fader_is_shut")
f("stretch", S, 'fx "slice.retro", "pitch.halftime"', "last:retro_goes_at_half_speed_keeps_the_pitch_and_is_back_on_time")
f("noise", S, 'fx "filter.noise"', "rev:formant_talks_drive_distorts_and_noise_is_added_at_its_level")
f("crush", S, 'colour "bitcrusher"; fx "dist.lofi"', "up:a_colour_effect_acts_only_where_it_is_written;more:lofi_holds_samples_has_hiss_and_wows")
f("pitch_fx", S, 'fx "pitch.sweep"', "more:sweep_moves_the_pitch_by_its_semitones")
f("synth", W, '"tones": held notes of any pitch and length', "test_lean_booth_tone:a_tone_has_its_note_its_length_and_soft_edges", "one plain tone only: no saw or square shapes, no pitch ridden by a fader")
f("fx_band", W, 'delays and reverbs take "low_hz"/"high_hz", distortion takes "band"', "last:the_dirt_takes_its_band_and_leaves_the_rest;delay:dub_repeats_on_the_beat_and_gets_darker", "roll, gate, flanger, phaser and the other effects cannot be kept to low, mid or high (a part can be chosen instead)")
f("fx_target", S, "fx on a play, one part, a shot, a scratch or the master", "reg:an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written;reg:an_effect_on_a_shot_and_a_scratch")
f("fx_xf", S, '"fx" on a crossfader line', "chains:one_crossfader_move_rides_an_effect_on_the_play_it_leaves")
f("fx_param", S, "every setting written, and moving ones as [bar, value] points", "reg:a_setting_moves_as_written")
f("fx_chain", S, '"fx" chain of up to 8; saved chains by name', "chains:a_chain_by_name_is_its_effects_in_order;chains:the_dj_saves_a_chain_and_plays_it")
f("fx_time", S, "beat values follow the written tempo; any number of beats", "up:a_colour_sweep_stays_on_the_beat_while_the_tempo_moves")
f("build", S, 'fx "macro.build" / "macro.merge"; effects uplifter, roll, combo', "more:build_thins_the_deck_grows_a_riser_and_drops_to_nothing_for_a_beat;more:merge_lands_an_impact_on_the_beat_and_rings_out")
# library, screen
f("search", S, "booth.shelf find: text, BPM, key, genre, rating, crate; sort", "shelf:search_filters_and_crates")
f("crate", S, "booth.shelf crates", "shelf:search_filters_and_crates")
f("history", S, "history.json: mixes each song was in", "shelf:history_counts_a_mix_once_and_the_track_list_has_times")
f("look", S, 'the DJ asks to "look" at bars: numbers to sixteenths', "tools:zoom_shows_sixteenths")
# not needed
f("n_browse", N, why="no screen or USB sticks: he reads the whole song list as text and names songs")
f("n_preview", N, why="no headphones: he reads the next song ahead, and rehearses bars before writing them in")
f("n_platter", N, why="the feel of a platter or a knob: nothing is turned by hand, every move is written")
f("n_screen", N, why="screen, lights and display settings: there is nothing to look at")
f("n_wiring", N, why="sockets, power, computer and network links: the booth is one program")
f("n_setup", N, why="preferences and stored defaults of the unit: each score says its own settings")
f("n_live", N, why="a live microphone or live input: a mix is written ahead; MC shouts are excluded (DJAI-155); a recorded sound can be banked")
f("n_room", N, why="monitor speakers in a booth: there is no room and no monitor")
f("n_auto", N, why="guards a live player against dead air: a written mix is checked whole before it is rendered")
f("n_pads", N, why="choosing pad modes and shift layers: the score names the action itself")
f("n_outboard", N, why="hardware for connecting an outside effects box; the booth's effects are its own")


DEVICES = [
    ("cdj", "CDJ-3000 (player)", "https://downloads.support.alphatheta.com/manuals/dj-players/CDJ-3000/CDJ-3000_DRI1586A_manual.pdf"),
    ("a9", "DJM-A9 (mixer)", "https://downloads.support.alphatheta.com/manuals/DJM_A9_DRI1785B_manual.pdf"),
    ("rev7", "DDJ-REV7 (scratch controller)", "https://downloads.support.alphatheta.com/manuals/dj-controllers/DDJ-REV7/DDJ-REV7_DRI1713D_manual.pdf"),
    ("flx10", "DDJ-FLX10 (all-in-one controller)", "https://downloads.support.alphatheta.com/manuals/dj-controllers/DDJ-FLX10/DDJ-FLX10_DRI1822D_manual.pdf"),
]

# "line-numbers key", line numbers of the list file
ASSIGN = {
    "cdj": """
1 play;2 slip;3-4 seek;5 next;6 seek;7 play;8 reverse;9 slip_reverse
10 n_platter;11 scratch;12 bend;13-14 bend;15 hold_platter;16 scratch;17 slip;18-19 seek;20 n_browse;21 n_platter;22 brake
23 cue;24 cue;25 cue;26 cue_store;27 cue_store;28-29 cue_store;30 auto_cue
31-32 loop;33-34 loop_size;35 loop;36 loop_size;37 loop;38-40 loop_size;41-42 loop;43 loop_save;44-45 loop_save;46-47 n_auto;48 loop_size;49-50 slip
51 hotcue;52 loop_save;53 hotcue;54 slip;55 cue_store;56-57 cue_store;58 n_screen;59 loop;60 cue_store
61 slip;62 quantize;63-66 beatjump;67 tempo;68 sync;69 double_deck;70 key_sync;71-72 key
73 tempo;74 n_platter;75 tempo_range;76 tempo;77 keylock;78 key
79 seek;80 n_preview;81 look;82 n_screen;83 search;84 look;85 n_screen;86-90 grid_fix
91-94 n_browse;95 search;96-101 n_browse;102-104 n_browse;105 n_screen;106 n_preview;107 n_screen;108 search;109 search;110 n_screen;111 history;112-113 history
114-126 search;127-131 crate;132 history
133-134 n_setup;135 n_auto;136 quantize;137 beatjump;138 n_setup;139 auto_cue;140 brake;141 n_auto
142 n_screen;143 n_screen;144-150 n_wiring;151-155 n_screen;156-161 n_wiring;162-163 n_wiring;164 n_setup;165 n_screen;166-167 n_screen;168-169 n_screen;170-171 n_setup
172-173 n_screen;174-177 n_screen;178-180 n_screen;181-184 n_wiring;185 trim;186 history;187 n_setup;188-191 n_screen
""",
    "a9": """
2-9 n_wiring;10 trim;11 n_screen;12-14 eq;15-16 n_preview;17 n_screen;18 fader
19-22 xf;23-26 fader;27-30 xf_curve
31-33 eq_mode
34 master;35-36 n_screen
37-39 n_room
40-44 n_preview
45-58 n_live
59 reverb;60 dub_echo;61 filter_beat;62 noise;63 crush;64 filter;65-66 fx_param;67 filter;68-69 n_platter
70 echo;71 echo;72 pingpong;73 spiral;74 helix;75 reverb;76 flanger;77 phaser;78-79 filter_beat;80 trans;81-82 roll;83-84 mobius;85 helix;86 echo_out;87-88 fx_target;89 n_live;90 fx_xf;91 fx_target;92-93 fx_param;94 fx_target;95 fx_time;96-99 tap;100-101 quantize;102-104 fx_band;105 n_screen
106-107 fx_param
108-116 n_outboard
117-124 n_wiring
125 balance;126-127 limiter;128 mono;129-130 n_setup;131 limiter;132 mono;133-135 n_room;136 n_live;137-140 n_live;141-145 n_setup;146-147 n_preview;148 quantize;149-152 n_live;153-154 n_wiring;155-161 n_setup
162 n_wiring;163 n_outboard;164-170 n_wiring;171 n_outboard;172 record;173-183 n_wiring;184-192 n_screen;193-198 n_setup;199-204 n_setup;205-216 n_wiring;217 n_screen;218-220 n_wiring;221 n_screen
""",
    "rev7": """
1 tempo;2 keylock;3 sync;4 tempo_own;5 tempo_range;6 tempo;7 slip;8 n_setup;9 slip_reverse;10 reverse;11-12 key;13 key_sync;14 key;15 play;16 brake;17-18 bend;19 look
20 scratch;21 seek;22 loop_size;23-26 n_platter;27 n_platter;28 spinup;29 brake;30-32 n_platter
33-37 n_browse;38 next;39 double_deck;40 crate
41-42 loop;43 loop_size;44 loop;45 loop_size;46 loop;47-48 loop_size
49-51 n_pads;52 sampler_vol;53-54 hotcue;55-58 pitch_play;59 roll;60-61 roll;62-65 slicer;66-70 loop_save;71-73 flip;74 sampler;75 sampler_bank;76 sampler;77-78 scratch_bank;79 fx_target;80 n_pads
81-83 hotcue;84-85 loop_save;86-87 scratch_bank;88-89 sampler
90-92 scratch_bank;93 n_setup
94-99 slip
100 n_wiring;101 trim;102-104 eq;105-106 fader;107 fader;108 n_screen;109 fader;110 n_platter;111 master;112-113 n_screen
114 xf;115 xf_curve;116-117 n_platter;118 xf_curve;119 cut_shape
120-122 n_preview
123 n_room
124-131 n_live
132-135 n_wiring
136-137 filter;138 dub_echo;139 noise;140 pitch_fx;141 filter
142 echo;143 fx_target;144 spinback;145 fx_target;146 flanger;147 reverb;148 brake;149 fx_chain;150 duck_down;151-153 fx_chain;154-155 fx_target;156 fx_param;157 fx_time;158 fx_param;159-160 tap
161 echo;162 tape_echo;163-164 echo_out;165 fill_out;166 spiral;167 helix;168 helix_out;169 echo;170 reverb;171 spinback;172 brake;173 duck_down;174 flanger;175 phaser;176-177 filter_beat;178 trans;179 roll;180-182 synth
183-184 echo_auto
185 n_setup;186-193 echo_auto;194 n_live;195-197 n_setup;198-200 n_live;201 n_preview;202-204 n_live;205 mono;206 master;207 limiter;208-209 n_room
210-216 n_screen;217-221 n_screen;222-225 n_wiring;226 fx_chain;227-228 n_setup;229-232 n_setup;233 n_screen;234-249 n_wiring;250 n_wiring;251 n_wiring
""",
    "flx10": """
2 n_browse;3 look;4 next;5 double_deck;6-7 n_browse;8 crate;9 n_setup;10 n_screen;11 crate;12 search;13-14 n_screen
15 cue_store;16 cue_store;17-18 cue_store;19-21 loop_save;22 quantize;23 tap;24 n_setup;25-26 slip;27 n_platter;28 sync;29 tempo_own;30 half_double;31 tempo;32 tempo_own;33 tempo;34 key_sync;35 key;36 tempo;37 tempo_range;38 play;39 stutter;40 cue;41 seek;42-44 beatjump;45-48 n_pads;49 slip_reverse;50 reverse;51 loop;52-53 loop_size;54 loop;55 loop_size;56 loop;57 loop_size;58-59 loop;60 n_auto
61 scratch;62 bend;63-64 grid_fix;65 seek
66-82 n_pads;83-85 hotcue;86-87 flip;88-91 pitch_play;92-95 fx_target;96 roll;97-98 beatjump;99-101 loop_size;102 sampler;103 sampler;104 sampler_bank;105 sampler;106-107 key
108 part_drums;109 part_drums;110 part_voice;111 part_split;112 part_voice;113 part_split;114 part_drums;115 n_pads;116 part_fx;117 part_drums;118 part_fx
119-122 mix_point;123-124 key;125 n_screen;126 mix_point;127 fader;128 keylock
129-130 n_wiring;131 trim;132 n_screen;133-135 eq;136 fader;137-138 n_preview;139 master;140 n_room;141-142 n_screen;143-144 n_preview;145 sampler_vol;146 n_preview;147 n_platter
148-154 n_live
155-156 xf;157 n_platter;158-159 xf_curve;160-161 xf_curve
162 n_screen;163 fx_time;164 tap;165 fx_time;166 tap;167 fx_target;168 fx_target;169 fx_param;170-171 fx_target;172 n_screen;173 echo;174 echo;175 taps;176 spiral;177 reverb;178 trans;179 barber;180 flanger;181 phaser;182 stretch;183 roll;184 roll;185-186 mobius
187 filter;188 fx_param;189 reverb;190 dub_echo;191 crush;192 pitch_fx;193 noise;194 filter
195-211 n_wiring;212-217 n_screen;218-223 n_screen;224 n_platter;225 n_live;226-227 n_live;228 n_preview;229 n_screen;230 master;231 mono;232-233 n_room;234 limiter;235-236 n_live;237 record;238-241 n_setup;242-243 n_live;244-245 n_preview;246 n_live;247-248 n_live;249 master;250 mono;251 limiter;252-253 n_room;254-256 n_screen;257 n_setup;258-259 n_wiring;260-261 n_screen;262 n_platter;263-265 n_screen;266 record;267 n_screen
""",
}


def parse(spec: str) -> dict[int, str]:
    out: dict[int, str] = {}
    for part in re.split(r"[;\n]+", spec.strip()):
        rng, key = part.split()
        a, _, b = rng.partition("-")
        for n in range(int(a), int(b or a) + 1):
            assert n not in out, f"row {n} assigned twice"
            assert key in F, f"unknown key {key}"
            out[n] = key
    return out


def cite(spec: str) -> list[str]:
    out = []
    for item in filter(None, spec.split(";")):
        mod, sep, name = item.partition(":")
        out.append(f"tests/{T[mod]}.py::test_{name}" if sep and mod in T else f"tests/{mod}.py::test_{name}")
    return out


def passed(junit: str) -> dict[str, bool]:
    got: dict[str, bool] = {}
    for case in ET.parse(junit).iter("testcase"):
        k = f"{case.get('classname').replace('.', '/')}.py::{case.get('name').split('[')[0]}"
        ok = not any(c.tag in ("failure", "error", "skipped") for c in case)
        got[k] = got.get(k, True) and ok
    return got


def main() -> int:
    lists = Path(sys.argv[1])
    junit = passed(sys.argv[2]) if len(sys.argv) > 2 else None
    bad = []
    for key, (_, _, tests, _) in F.items():
        for t in cite(tests):
            path, name = t.split("::")
            if not (ROOT / path).exists() or f"def {name}(" not in (ROOT / path).read_text():
                bad.append(f"{key}: no such test {t}")
            elif junit is not None and junit.get(t) is not True:
                bad.append(f"{key}: not passed {t} ({junit.get(t)})")
    devices, used = [], set()
    for slug, title, url in DEVICES:
        lines = (lists / f"{slug}.tsv").read_text().splitlines()
        rows = {i: l.split("\t") for i, l in enumerate(lines, 1) if l.strip() and not l.startswith("section\t")}
        assign = parse(ASSIGN[slug])
        if set(rows) != set(assign):
            bad.append(f"{slug}: unassigned {sorted(set(rows) - set(assign))[:20]} extra {sorted(set(assign) - set(rows))[:20]}")
        used |= set(assign.values())
        devices.append((title, url, [(rows[i], assign[i]) for i in sorted(rows) if i in assign]))
    if bad:
        print("\n".join(bad))
        return 1
    print("unused keys:", sorted(set(F) - used))
    order = [S, B, W, M, N]
    total = Counter(F[k][0] for _, _, rows in devices for _, k in rows)
    n = sum(total.values())
    cell = lambda s: s.replace("|", "\\|")  # noqa: E731
    out = ["# The booth against real DJ hardware", "",
           "Every control on a player, a mixer, a scratch controller and an all-in-one controller, from the makers' own",
           "manuals (read as documents; the wording here is ours, with the printed page), beside what does the same in our",
           "booth and the test that shows it. The software comparison is in [SONOBOLT-VS-PRO.md](SONOBOLT-VS-PRO.md).", "",
           "Verdicts: **SAME** the booth does it; **BETTER** it does more; **WORSE** it does part of it (what lacks is named);",
           "**MISSING** it does not; **NOT NEEDED** there is nothing for it to do here (the reason is named). A row is one",
           "control, so one booth function answers several rows. Tests are under `tests/`; `::test_` names one.",
           "What a test shows is that the function does what is written, measured on made-up sound or on the booth's own",
           "files; it does not show that it sounds like the unit, and nothing here was judged by ear. Rows about saved",
           "cues and loops, search, crates, history and grid repair make no sound: their tests check the written data.", "",
           "| device | rows | " + " | ".join(order) + " |", "|---|---|" + "---|" * len(order)]
    for title, _, rows in devices:
        c = Counter(F[k][0] for _, k in rows)
        out.append(f"| {title} | {len(rows)} | " + " | ".join(str(c[v]) for v in order) + " |")
    out.append(f"| all | {n} | " + " | ".join(str(total[v]) for v in order) + " |")
    out += ["", "## What is worse or missing", "", "| what | verdict | rows | what lacks |", "|---|---|---|---|"]
    names = {"tempo_range": "Tempo range (WIDE, ±50 %)", "part_drums": "Drums alone, bass alone (stems, Part ISO, FX part)",
             "fx_band": "Effects on one frequency band", "helix": "Overdubbing loop (Helix)", "mobius": "Endless rising tone (Mobius)",
             "synth": "Fader synth (saw, square, ridden pitch)", "sampler_vol": "One level for all shots", "balance": "Left-right balance of the master"}
    rank = list(names)
    for key in rank:
        v, _, _, why = F[key]
        count = sum(k == key for _, _, rows in devices for _, k in rows)
        out.append(f"| {names[key]} | {v} | {count} | {why} |")
    assert {k for k, (v, *_) in F.items() if v in (W, M)} == set(rank), "a worse or missing key has no summary name"
    for title, url, rows in devices:
        out += ["", f"## {title}", "", f"Manual: <{url}>", "", "| control | page | what it does | verdict | in our booth, or why not | test |",
                "|---|---|---|---|---|---|"]
        section = None
        for (sec, control, page, does, *_), key in rows:
            if sec != section:
                section = sec
                out.append(f"| **{cell(sec)}** | | | | | |")
            verdict, booth, tests, why = F[key]
            said = "; ".join(x for x in (booth, why) if x)
            shown = "<br>".join(f"{t.split('/')[-1].split('.py')[0].removeprefix('test_lean_booth').lstrip('_') or 'booth'}::{t.split('::test_')[1]}"
                                for t in cite(tests))
            out.append(f"| {cell(control)} | {page} | {cell(does)} | {verdict} | {cell(said)} | {shown} |")
    text = "\n".join(out) + "\n"
    text = text.replace("Tests are under `tests/`; `::test_` names one.",
                        "A test is written `file::name`: `tests/test_lean_booth_<file>.py::test_<name>` (`booth` is `tests/test_lean_booth.py`).")
    (ROOT / "docs/BOOTH-VS-HARDWARE.md").write_text(text)
    print(n, dict(total), len(text))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
