# The producer's fifty steps

The owner's list of 1 January 2027 (DJAI-699: "all these are needed i believe"). It is the order the producer works in. Every step needs four things before it counts: a knowledge entry, a tool or a decision the producer makes, a measured check, and a test. The state column is filled from the joined code, not from memory; an empty state means nobody has checked it yet.

Filled by the checks builder from the joined code of 1 January 2027. Check names are lines of `producer/checks.py`; the test in brackets is in
`tests/test_lean_producer_checks.py` and fires the line on a broken made-up remix. `tests/test_lean_producer_steps.py` holds the list of empty cells; it may only
shrink. Known limit of the knowledge column: a planning turn puts only 60 of the remix entries before him (`brief.PLANNING_ENTRIES`), so a
named entry may not reach him. Nothing here has been judged by ear.


## 1. Prep, rights and sourcing

| Step | What | The owner's words, shortened | Knowledge | Tool | Check and test | State |
|---|---|---|---|---|---|---|
| 1 | Confirm rights or scope | official remix stems, contest rules, or an unmonetized bootleg or DJ edit |  |  |  | a person's step: ask whose permission the remix rests on; the producer does not ask yet |
| 2 | Pick the remix lane | subgenre (house, techno, garage, trance, drum and bass) and energy arc | remix.style-near-the-song, remix.ladder-of-energy | score `style`, `variant`, `sections[].energy`; `styles.fits` | `tempo` (test_a_tempo_the_style_does_not_play_and_a_singer_rushed) | partly: five styles (no techno, garage, trance, drum and bass); nothing makes the render follow the energy arc |
| 3 | Audit the original | hook, vocal phrasing, chords, emotional peak | remix.measured-plan-from-the-bars, remix.emotional-phrases | `material.Material.text` (phrases, lines that come back, tunes, chords, sections); ears `hearing.meet` | `hook` (test_a_hook_that_comes_once) | partly: nothing reads the emotional peak |
| 4 | Source audio files | official stems, multitracks or a clean WAV reference |  | `material.load` (reads a prepared booth song folder) |  | partly: never asks or records whether the audio is official stems, multitracks or a clean WAV |
| 5 | Split stems if needed | vocals, drums, bass and instruments, when official stems are not available |  | `splitter.mega` (outside the producer) |  | built, not wired: the producer only loads stems split before |
| 6 | Verify BPM and key | original tempo and key, and tempo drift | remix.find-the-key-first | `material.load` (tempo from the song folder, key and chords read, tuning in cents) | `tuning` (test_new_instruments_out_of_tune_with_the_singer) | partly: tempo is taken as given and drift is never told to him |
| 7 | Set up the project | club metering, buses, named tracks |  | score `tracks[].name`, `buses`; `render_mix.BUSES`; the desk text with LUFS and peak | `loudness` (test_loudness_peak_and_clipping), `true_peak` (test_loudness_peak_and_clipping), `clipping` (test_loudness_peak_and_clipping) | works |
| 8 | Set club BPM | a dancefloor tempo (124 to 130 for house and tech, faster for trance, garage, drum and bass) | remix.style-near-the-song, remix.style-house | score `bpm`; `render_parts.Clock` | `tempo` (test_a_tempo_the_style_does_not_play_and_a_singer_rushed) | works |
| 9 | Warp and time-stretch | vocals and melodic stems on the grid, clean stretch | remix.stretch-comfort, production.voice-lands-on-the-bar | score `take` with `stretch`; `voice.take`, `voice.warp` | `voice_time` (test_a_voice_that_is_late_and_one_that_drifts) | works |
| 10 | Check key fit | keep the original key or transpose to match the new bassline | remix.pitch-moves-timbre, production.voice-pitch-is-limited | score `key`, take `pitch`; `render_parts.transposition`; `pattern_tools.clashes` | `pitch_clash` (test_chords_a_semitone_off_rub_against_the_voice), `tuning` (test_new_instruments_out_of_tune_with_the_singer) | works |

## 2. Vocal and hook surgery

| Step | What | The owner's words, shortened | Knowledge | Tool | Check and test | State |
|---|---|---|---|---|---|---|
| 11 | Choose the anchor | only the phrases, riffs or motifs that carry instant recognition | remix.emotional-phrases, remix.one-line-people-hum | score `take`, `tune`, `chops`, chosen from `material.Material.text` | `voice_present` (test_a_voice_that_is_hardly_there), `hook` (test_a_hook_that_comes_once), `singer` (test_the_singer_is_found_where_the_score_puts_them), `tune` (test_a_tune_with_the_wrong_notes_is_not_the_songs_tune) | works |
| 12 | Comp and clean edits | breaths, pops, clicks and bleed out of the isolated vocal | production.split-voice-leftovers | `voice.clean` (declick, 75 Hz high-pass, gate, evenness) | `clicks` (test_a_click), `gaps` (test_a_dead_gap), `old_drums_quiet` (test_old_drums_left_in_the_voice_are_heard) | partly: no breath or pop removal, no comping; bleed is gated only between phrases |
| 13 | De-ess and tame harshness | before club processing | production.voice-sibilance | `voice.de_ess` inside `voice.clean`; strip `deesser`, `dynamic_eq` | `sibilance` (test_sharp_s_sounds) | partly: no test shows de-essing in a render |
| 14 | Pitch and timing correction | tighten stray notes, or formant-shift for character |  | `voice.take` (syllable timing on large tempo changes), take `pitch` with formants, track `nudge_ms` | `voice_time` (test_a_voice_that_is_late_and_one_that_drifts), `tuning` (test_new_instruments_out_of_tune_with_the_singer) | partly: no correction of stray notes |
| 15 | Chop hooks | rhythmic stabs or call and response | production.chops-from-vowels, production.chops-make-a-hook | score `chops` and the `chop.` sounds (`voice.chop`) |  | works |
| 16 | Vocal dub and ad-lib layer | key syllables for risers, fills and pre-drops | remix.voice-leads-the-build, remix.stutter-at-the-end | score `chops` hits with semitones; track `fx` slice and delay |  | works |
| 17 | Sidechain and ducking | room for the kick, vocals that pump naturally | production.duck-not-everything, production.duck-depth-by-intent | score `tracks[].duck`; `render_mix.duck_curve`, `render_mix.Room` | `voice_masked` (test_a_lead_on_top_of_the_voice), `kick_bass` (test_kick_and_bass_fighting) | works |
| 18 | Design vocal space | tempo-synced delays, plate and hall, stereo throws | production.throw-the-last-word, production.tails-out-of-the-voices-way | score `sends`, send `moves`, track `fx` reverb and delay |  | works |

## 3. Low end and drum architecture

| Step | What | The owner's words, shortened | Knowledge | Tool | Check and test | State |
|---|---|---|---|---|---|---|
| 19 | Select the kick | matched to sub weight and transient | production.kick-pick-do-not-rescue, production.kick-short-under-heavy-bass | score `tracks[].sound` among the `kick.` sounds | `kick_bass` (test_kick_and_bass_fighting), `kick_phase` (test_a_bass_that_cancels_the_kick), `tone` (test_the_tone_of_the_human_remixes_passes_and_a_bump_is_named) | partly: nothing helps him match the kick to the bass before he renders |
| 20 | Dial kick tuning | the body complements the key or sits clear of it | production.kick-tune-to-the-key | score `values.tune`, `cents`; `render_track` tunes the drum | `kick_key` (test_a_kick_whose_body_is_off_the_key) | works |
| 21 | Program the core pattern | four on the floor or breakbeat | remix.style-house, production.reggaeton-dembow | score `pattern`, `hits` | `drums_time` (test_a_kick_clap_shaker_or_darbuka_20_ms_late_is_a_fault), `mix_ends` (test_an_intro_a_dj_cannot_mix) | works |
| 22 | Layer claps and snares | crisp transients with roomier tails | production.clap-layers, production.clap-spread-a-few-ms | `clap.` and `snare.` sounds, `sends`, the usual transient strip | `drums_time` (test_a_kick_clap_shaker_or_darbuka_20_ms_late_is_a_fault), `balance` (test_a_role_far_from_the_styles_balance) | works; a style's send levels are only text to him, the render does not apply them |
| 23 | Add hi-hats | closed, open, off-beat lift | production.open-hat-off-beat, production.hats-velocity-and-accent | `hat.` sounds, track `choke`; `pattern_tools.hat_tracks`, `pattern_tools.open_hats` | `drums_time` (test_a_kick_clap_shaker_or_darbuka_20_ms_late_is_a_fault), `balance` (test_a_role_far_from_the_styles_balance) | works |
| 24 | Groove and swing | micro-shifts or groove templates | production.swing-who-swings, production.swing-numbers | score `swing`, `groove` (the song's own drummer), `nudge_ms` | `drums_time` (test_a_kick_clap_shaker_or_darbuka_20_ms_late_is_a_fault) | works |
| 25 | Percussion loops | shakers, rims, congas, metallic foley | production.percussion-round-the-voice, production.afro-house-percussion | `perc.`, `shaker.`, `latin.` sounds with patterns | `drums_time` (test_a_kick_clap_shaker_or_darbuka_20_ms_late_is_a_fault), `balance` (test_a_role_far_from_the_styles_balance) | works |
| 26 | Design the sub and bassline | rolling, Reese, acid or hybrid, driving the drop | remix.measured-one-note-bass, remix.bright-bass-in-the-drop | `bass.` sounds with `notes`; `pattern_tools.bass_follow` | `low_steady` (test_a_low_end_that_comes_and_goes_in_the_drop), `energy_low` (test_a_tame_remix_is_not_more_energy), `pitch_clash` (test_chords_a_semitone_off_rub_against_the_voice) | works |
| 27 | Lock bass to kick phase | phase alignment and transient overlap | production.kick-layers-must-add, production.low-end-one-owner | `render_mix.LOW_ROOM`, `duck`, identical kick and bass hits, `nudge_ms` | `kick_phase` (test_a_bass_that_cancels_the_kick), `kick_bass` (test_kick_and_bass_fighting) | partly: nothing aligns bass to kick, it is only measured afterwards |

## 4. Reharmonization and synths

| Step | What | The owner's words, shortened | Knowledge | Tool | Check and test | State |
|---|---|---|---|---|---|---|
| 28 | Strip old chords | mute original pads and guitars that clash | remix.room-for-additions, remix.measured-new-around-the-voice | score `tracks` (a part of the song plays only when written), strip `eq` | `pitch_clash` (test_chords_a_semitone_off_rub_against_the_voice) | works; old chords that bled into the voice stay while it sings |
| 29 | Reharmonize | minor, modal or tension chords for a fresh mood | remix.relative-minor-under, remix.chord-tones-on-strong-beats | score `chords` and `comp`; `pattern_tools.chords_clip` | `pitch_clash` (test_chords_a_semitone_off_rub_against_the_voice) | works |
| 30 | Layer stabs and chords | piano house chords, FM plucks, detuned saws | production.supersaw-stack, production.stabs-keep-the-middle | `keys.`, `stab.`, `pluck.` sounds with `notes` or `comp` | `pitch_clash` (test_chords_a_semitone_off_rub_against_the_voice), `balance` (test_a_role_far_from_the_styles_balance) | works |
| 31 | Drop lead or motif | a counter-melody or riff that answers the vocal | remix.call-and-answer, remix.new-wordless-hook | `lead.` sounds; `pattern_tools.answer`, `pattern_tools.gaps`, `pattern_tools.sung` |  | works; no test shows a lead answering the voice in a render |
| 32 | Atmospheric pads | evolving textures, filter sweeps |  | `pad.` sounds, `moves` lowpass and highpass |  | works |
| 33 | Mangle select stems | a small piece of the original through granular, formant or bitcrusher |  | track `fx` bitcrush, grain and pitch; chop `formant`; strip saturation |  | works |

## 5. Arrangement and DJ utility

| Step | What | The owner's words, shortened | Knowledge | Tool | Check and test | State |
|---|---|---|---|---|---|---|
| 34 | Map DJ mix sections | 8 or 16 bar intro and outro | remix.dj-intro-outro, remix.intro-has-a-face | score `sections` intro and outro with their plays | `mix_ends` (test_an_intro_a_dj_cannot_mix), `phrases` (test_sections_off_the_phrases) | partly: nothing in the render makes an 8 or 16 bar mix-in, it is only checked |
| 35 | Build tension risers | noise sweeps, pitch lifters, snare rolls | production.snare-roll-densifies, production.riser-ends-on-the-one | score `fx` riser, snare_roll, downlifter (`risers.make`); `pattern_tools.roll` | `tension` (test_nothing_that_builds_before_a_drop) | works |
| 36 | Craft the breakdown | drums out, vocal or chords breathe | remix.break-not-too-long, production.contrast-in-parts | score plays with the drums left out, fx `silence` with `but` | `breaks_lower` (test_a_full_break_is_not_lower) | works |
| 37 | Engineer the pre-drop | silence, gated reverb or fills right before impact | production.gap-before-the-drop, remix.gap-before-the-one | fx `silence`, `snare_roll`, `reverse`; `reverb.gated`; `pattern_tools.fill` | `tension` (test_nothing_that_builds_before_a_drop), `gaps` (test_a_dead_gap) | works |
| 38 | Execute the first drop | low-end clarity, groove contrast | production.what-returns-at-the-drop, remix.hold-something-back | drop section tracks, fx `impact` and `crash`, automatic low room | `drop_strongest` (test_a_weak_drop_is_not_the_strongest_place), `energy_sections` (test_a_tame_remix_is_not_more_energy), `voice_bare` (test_a_singer_who_never_stands_without_the_low_end), `low_steady` (test_a_low_end_that_comes_and_goes_in_the_drop) | works |
| 39 | B-section and variation | other fills, bass octaves or chops on the second drop | remix.second-drop-differs, production.phrase-end-variation | separate plays per drop; `pattern_tools.fill`, `pattern_tools.transpose`, `chops` | `second_drop` (test_a_second_drop_that_is_the_first_again) | works |
| 40 | Trim fat | cut bars where energy dips | remix.sections-by-ear | score `bars`, `sections`, take spans | `unchanged` (test_a_long_stretch_in_which_nothing_changes) | partly: no tool finds where energy dips before a check says so |

## 6. Mixing, effects and club translation

| Step | What | The owner's words, shortened | Knowledge | Tool | Check and test | State |
|---|---|---|---|---|---|---|
| 41 | Gain-stage tracks | raw levels balanced, no bus clipping before processing |  | `render_mix.BALANCE`, the style's balance, track `level` | `clipping` (test_loudness_peak_and_clipping), `balance` (test_a_role_far_from_the_styles_balance) | works |
| 42 | Subtractive EQ | high-pass what is not bass, notch boxy resonances | production.one-main-low-source, production.low-mid-pile-up | `devices_presets.chain_for` (role high-pass and cuts), strip `eq` | `tone` (test_the_tone_of_the_human_remixes_passes_and_a_bump_is_named), `low_mono` (test_a_wide_low_end) | works; resonances get fixed cuts, none are detected |
| 43 | Bus compression and glue | drums, synths and vocals on their own buses | production.bus-compression-light | `render_mix.BUS_STRIPS`, score `buses[].strip` |  | works; no test asserts the usual glue in a render |
| 44 | Automate effect sends | throws into transitions, not static washes | production.throw-the-last-word, production.big-space-in-the-break-only | score `moves` room, hall, echo |  | works |
| 45 | Mono-check the low end | sub centred | production.low-end-mono, production.mono-fold-check | `devices_presets` mono_below on bass and master; kick and bass width 0 | `low_mono` (test_a_wide_low_end) | partly: forced mono, no render test shows it |
| 46 | Widen selectively | percussion, effects and doubles wide, leads focused | production.width-above-the-lows, production.voice-width-double | style widths, `moves` width and pan, strip `doubler` | `width` (test_channels_against_each_other), `tone` (test_the_tone_of_the_human_remixes_passes_and_a_bump_is_named) | works |
| 47 | A/B with references | loudness, tonal balance and drop punch against current club releases | production.compare-with-a-reference, production.judge-at-equal-loudness | `drum_judge.reference` (drums only), `hearing.compare` (his own ways only) | `tone` (test_the_tone_of_the_human_remixes_passes_and_a_bump_is_named), `loudness` (test_loudness_peak_and_clipping) | partly: the drops' tone is held against four human remixes; no A/B against current releases |

## 7. Mastering and deliverables

| Step | What | The owner's words, shortened | Knowledge | Tool | Check and test | State |
|---|---|---|---|---|---|---|
| 48 | Master for headroom | gentle EQ, stereo control, limiting that keeps transients | production.club-loudness-range, production.loudness-floor-of-dynamics | `devices.master`, score `master.lufs` | `true_peak` (test_loudness_peak_and_clipping), `loudness` (test_loudness_peak_and_clipping), `clipping` (test_loudness_peak_and_clipping), `energy_loud` (test_a_flat_remix_has_less_contrast_than_its_original), `tone` (test_the_tone_of_the_human_remixes_passes_and_a_bump_is_named) | works |
| 49 | Export DJ and streaming versions | extended club mix, radio edit, instrumental and acapella | remix.two-lengths, remix.radio-cold-open |  |  | missing: only the full mix is written; no extended, radio, instrumental or a cappella export |
| 50 | Check on real systems | headphones, monitors, car, club-style setup | production.small-speaker-check, production.quiet-check | `listen_page.make` (a page to listen on, outside the producer) |  | a person's step: listening on headphones, monitors, car and club system; the producer does not ask yet |
