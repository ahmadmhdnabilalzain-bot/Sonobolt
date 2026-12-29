# DJ drill sentences judged against the knowledge pool

Method: one reader compared each sentence with knowledge/topics/*.toml, ways.md, mentality.md and the booth code. It is a judgement, not a measurement. "Thin" marks an agrees that rests on a nearby entry only. Nothing was listened to.

| family | agrees | silent | against | total |
|---|---|---|---|---|
| moves/mixer/master | 15 | 4 | 2 | 21 |
| deck | 25 | 11 | 0 | 36 |
| scratch+turntable | 28 | 3 | 2 | 33 |
| fx | 31 | 17 | 2 | 50 |
| effect one-shots | 7 | 1 | 0 | 8 |
| shots | 3 | 0 | 1 | 4 |
| all | 109 | 36 | 7 | 152 |

| line | task | control | family | verdict | entry | what differs or note | control fact flag |
|---|---|---|---|---|---|---|---|
| 1 | start-mid-bar | from | deck | silent | - | No entry on placing a song mid-bar with "from". Nearest: phrasing.one-stays-with-the-groove (count, not placement) |  |
| 2 | bring-in-earlier | at | deck | agrees | phrasing.carry-the-whole-pickup; vocals.never-two-voices; groove.one-bass-swap-on-a-phrase | Entries cover the pickup, phrase line, two voices/basses |  |
| 3 | cut-short | bars | deck | agrees | transitions.cut-on-the-one | Same conditions |  |
| 4 | hold-first-beat | loop | deck | agrees | effects.roll-short-then-release (the roll craft only) | Holding one sung word for four bars: no entry against | The drill played this with "roll" (slice 1, 16 beats), not "loop". "The song goes on where it would have been" is roll behaviour; a play's loop repeats and does not catch up (engine._pieces/_rolled) |
| 5 | ring-out-the-record | pickup_before_bar_1 | deck | silent | - | No entry on ringing a last record out past its bar line. Nearest: sets.last-song (let the ending play out) |  |
| 6 | two-down | key | deck | agrees | harmony.shift-limit; harmony.shift-small | Entry limit is one semitone; he allows two for short or instrumental passages. See next column | Tension, not flagged as against: harmony.shift-limit says "here shift one at most"; his "I would use this [two down] for a short passage or instrumental" goes past it |
| 7 | up-a-fifth | wide | deck | silent | - | No entry on a large pitch move as an effect (harmony.shift-small only lets a deliberate effect pass) |  |
| 8 | other-algorithm | stretcher | deck | silent | - | No entry on the choice of stretch algorithm (groove.stretch-by-material speaks of stretch limits and stems) |  |
| 9 | half-time | time | deck | agrees | transitions.half-double-time; genres.half-time-count | Same |  |
| 10 | sync-off | bpm | deck | silent | - | No entry on running a deck with sync off; groove.no-drums-do-not-beatmatch is near |  |
| 11 | platter-push | bend | deck | silent | - | No entry on a platter push (bend); groove.flam-window speaks of nudging |  |
| 12 | ride-late-and-back | ride | deck | agrees | genres.disco-song-form ("ride the pitch"); ways.md 1B | Thin: no entry says when to ride |  |
| 13 | nudge-later | nudge_ms | deck | agrees | groove.flam-window; groove.drift-adds-up | Constant offset nudge, drift not |  |
| 14 | speed-up | tempo | deck | agrees | transitions.meet-in-the-middle; sets.hide-the-tempo-journey; transitions.tempo-step | Same |  |
| 15 | echo-dotted | echo_beats | deck | agrees | transitions.echo-out | Same |  |
| 16 | echo-once | echo_feedback | deck | agrees | vocals.throw-the-line-end; transitions.echo-out | echo-out asks a long tail across a tempo change; his single repeat is for a different case |  |
| 17 | echo-left-right | echo_pingpong | deck | agrees | effects.survive-the-phone; levels.width-must-survive-mono | Same |  |
| 18 | screaming-low-cut | resonance | deck | agrees | effects.filter-sweep-and-return; groove.no-hole-in-the-bottom | No entry on filter resonance itself |  |
| 19 | huge-hall | reverb_size | deck | agrees | transitions.big-gap-breath; effects.keep-tails-darker-and-out-of-the-way | Same |  |
| 20 | dark-tail | reverb_damping | deck | agrees | effects.keep-tails-darker-and-out-of-the-way | Same |  |
| 21 | pump-under-kick | duck | deck | agrees | effects.pumped-riser-and-pads | Same genre limit |  |
| 22 | gain-down | trim_db | deck | agrees | levels.masking-pick-a-leader | Cut the colliding band, do not lower whole |  |
| 23 | move-the-split | eq_hz | deck | silent | - | Nothing on moving the EQ crossover (eq_hz) |  |
| 24 | phase-cancel | polarity | deck | agrees | groove.layer-attacks-and-polarity; effects.mute-only-with-something-in-it | Same |  |
| 25 | slow-fade-in | fade_in_ms | deck | silent | - | No entry on a fade-in on a play |  |
| 26 | slow-fade-out | fade_out_ms | deck | agrees | transitions.keep-the-level; transitions.manual-fade | Same |  |
| 27 | equal-power-out | fade_shape | deck | agrees | phrasing.join-under-held-sound; vocals.cut-in-a-held-note | Same rule |  |
| 28 | stutter | roll | deck | agrees | effects.roll-short-then-release; effects.vary-by-join | Same |  |
| 29 | chop | gate | deck | agrees | effects.gate-the-sustained | Same |  |
| 30 | hit-stop | brake | deck | agrees | effects.brake-and-tape-stop | Same; entry limit: closed at joins (DJAI-521) |  |
| 31 | rewind | spinback | deck | agrees | effects.spinback; genres.dancehall-rewind | Same; closed (DJAI-521) |  |
| 32 | dead-platter-start | spinup | deck | silent | - | Nothing on starting a platter from standstill (spinup) |  |
| 33 | squash-one-deck | compressor | deck | silent | - | No entry says when to compress one deck; levels.old-keeps-its-dynamics only warns for old recordings |  |
| 34 | leave-it-sharp | tune_off | deck | agrees | harmony.fine-tuning | Same |  |
| 35 | tune-the-night-to-it | tune_to | deck | agrees | harmony.fine-tuning | Same |  |
| 36 | bass-swap | moves.low | moves/mixer/master | agrees | transitions.bass-swap-eight; harmony.bass-swap-does-not-cure | In the regular transition the bass changes hands slowly over 8 bars (groove.one-bass-swap-on-a-phrase); his sentence does not name that join |  |
| 37 | echo-out | moves.echo | moves/mixer/master | agrees | transitions.echo-out; effects.echo-out-on-a-phrase-end; vocals.tail-before-next-voice | Same |  |
| 38 | reverse | reverse | deck | silent | - | Nothing on playing a deck backwards (effects.reverse-into-the-one is a reversed swell) |  |
| 39 | fx-pulse | fx.slice.gate | fx | agrees | effects.gate-the-sustained | Same |  |
| 40 | fx-new-groove | fx.slice.chop | fx | agrees | effects.gate-the-sustained | Nearest entry (rhythmic gating, not over words); nothing on a written chop pattern as a new groove |  |
| 41 | fx-tighten | fx.slice.stutter | fx | agrees | effects.roll-short-then-release; effects.riser-must-pay-off | Same |  |
| 42 | fx-drag | fx.slice.retro | fx | silent | - | Nothing on the retro (old sampler stretch) effect |  |
| 43 | fx-catch-word | fx.slice.roll | fx | agrees | effects.roll-short-then-release | Thin: entry is about shortening into a landing |  |
| 44 | fx-jet-steps | fx.mod.flanger | fx | agrees | effects.sweep-or-rhythm | Same |  |
| 45 | fx-soften | fx.mod.chorus | fx | silent | - | Nothing on chorus |  |
| 46 | fx-robot | fx.mod.ring | fx | silent | - | Nothing on ring modulation |  |
| 47 | fx-endless-up | fx.mod.barber | fx | against | effects.end-on-the-one | He: a long build of eight bars or more. Entry: a sweep two bars, a riser up to three, stop on the 1 (effects.riser-length agrees for intros) |  |
| 48 | fx-lift | fx.macro.build | fx | agrees | effects.riser-must-pay-off; effects.mute-only-with-something-in-it | Same |  |
| 49 | fx-crash-change | fx.macro.merge | fx | agrees | transitions.big-gap-effect; effects.riser-must-pay-off | Same |  |
| 50 | fx-delay-darker | fx.delay.dub | fx | agrees | transitions.echo-out; vocals.keep-repeats-behind | Same |  |
| 51 | fx-delay-sag | fx.delay.tape | fx | silent | - | Nothing on a tape delay bend (genres.seventies-drum-sound names tape delay only as drum colour) | The control bends the tail up or down (to_time); he describes only the fall |
| 52 | fx-delay-suck | fx.delay.reverse | fx | agrees | effects.reverse-into-the-one | Same idea |  |
| 53 | fx-delay-climb | fx.delay.pitch | fx | agrees | effects.tune-the-pitched | Same |  |
| 54 | fx-delay-pile | fx.delay.rising | fx | agrees | effects.riser-must-pay-off | Same |  |
| 55 | fx-delay-written | fx.delay.taps | fx | agrees | effects.keep-tails-darker-and-out-of-the-way; vocals.throw-the-line-end | Same |  |
| 56 | fx-delay-switch | fx.delay.beat | fx | agrees | effects.sweep-or-rhythm; effects.echo-time-by-tempo | Thin: nothing on changing echo time while it runs |  |
| 57 | fx-reverb-leave | fx.reverb.hall | fx | agrees | transitions.big-gap-breath; effects.keep-tails-darker-and-out-of-the-way | Same |  |
| 58 | fx-reverb-sheen | fx.reverb.plate | fx | silent | - | Nothing on plate reverb as a sheen |  |
| 59 | fx-reverb-boing | fx.reverb.spring | fx | silent | - | Nothing on spring reverb |  |
| 60 | fx-reverb-backwards-room | fx.reverb.inverse | fx | agrees | vocals.reverse-reverb-lead-in; effects.reverse-into-the-one | Same craft (reversed room) |  |
| 61 | fx-reverb-slam | fx.reverb.gated | fx | agrees | effects.match-the-era | Gated reverb for eighties |  |
| 62 | fx-reverb-halo | fx.reverb.shimmer | fx | silent | - | Nothing on shimmer |  |
| 63 | fx-reverb-release | fx.reverb.drop | fx | agrees | effects.riser-must-pay-off | Same; the effect's tail rings on, while effects.end-on-the-one excepts only a high-passed echo tail |  |
| 64 | oneshot-air-climb | effect.uplifter | effect one-shots | agrees | effects.riser-must-pay-off; effects.audible-but-under; effects.vary-by-join | Same |  |
| 65 | oneshot-pass | effect.whoosh | effect one-shots | agrees | effects.survive-the-phone | Phone/mono half covered; thin on when a pass helps |  |
| 66 | oneshot-cymbal-back | effect.reverse_swell | effect one-shots | agrees | effects.reverse-into-the-one; effects.pick-by-song | Same |  |
| 67 | oneshot-climbing-note | effect.tonal_riser | effect one-shots | agrees | effects.tune-the-pitched | Same |  |
| 68 | oneshot-everything-up | effect.combo | effect one-shots | agrees | effects.riser-must-pay-off; sets.hold-something-back | Same |  |
| 69 | oneshot-gulp | effect.sucker | effect one-shots | silent | - | Nothing on the sucker |  |
| 70 | oneshot-faster-hits | effect.roll | effect one-shots | agrees | effects.pick-by-song; genres.iraqi-choubi-rattle | Same |  |
| 71 | oneshot-fall-away | effect.downlifter | effect one-shots | agrees | effects.riser-must-pay-off | Same (names the downlifter) |  |
| 72 | fx-jet | fx.colour.flanger | fx | agrees | effects.sweep-or-rhythm | Same |  |
| 73 | fx-soft-turn | fx.colour.phaser | fx | agrees | effects.sweep-or-rhythm | Same |  |
| 74 | fx-walk | fx.colour.autopan | fx | agrees | effects.survive-the-phone; levels.mono-the-bottom | Same |  |
| 75 | fx-crush | fx.colour.bitcrusher | fx | silent | - | Nothing on bitcrushing |  |
| 76 | fx-grit-push | fx.colour.distortion | fx | silent | - | Nothing on distortion as a lead-in (effects.riser-must-pay-off covers build only) |  |
| 77 | fx-fold-in | fx.colour.width | fx | agrees | levels.width-must-survive-mono | Mono caution; nothing on narrowing to make room |  |
| 78 | fx-slice-of-sound | fx.filter.sweep | fx | agrees | effects.filter-sweep-and-return; groove.no-hole-in-the-bottom | Same |  |
| 79 | fx-hollow | fx.filter.notch | fx | agrees | effects.sweep-or-rhythm | Filter as movement |  |
| 80 | fx-scream | fx.filter.peak | fx | agrees | levels.harsh-upper-mids; effects.sweep-or-rhythm | Same |  |
| 81 | fx-talking | fx.filter.formant | fx | silent | - | Nothing on a talking (formant) filter |  |
| 82 | fx-muffled-dirt | fx.filter.drive | fx | silent | - | Nothing on the drive filter |  |
| 83 | fx-wind | fx.filter.noise | fx | against | effects.sound-part-of-the-record | He lays wind noise under a plain loop or long blend. Entry: "No constant noise" (unless a noise sweep the style expects, shaped to the song) | The control holds hz and level unless they are drawn moving: the rise and "sinks away before the landing" come from the drill's hz points. Registry words: "a wind of noise under a build" |
| 84 | fx-flat-tops | fx.dist.hard | fx | silent | - | Nothing on hard clipping |  |
| 85 | fx-torn | fx.dist.fuzz | fx | silent | - | Nothing on fuzz | "Sits on the lows of beat and bass only" is the drill's setting (part beat, band 1); default band 0 is all of the sound |
| 86 | fx-worn | fx.dist.lofi | fx | silent | - | Nothing on lo-fi |  |
| 87 | fx-climb-into | fx.pitch.sweep | fx | agrees | effects.tune-the-pitched; effects.riser-must-pay-off | Same |  |
| 88 | fx-heavy-half | fx.pitch.halftime | fx | silent | - | Nothing on the half-time effect |  |
| 89 | fx-chords-die | fx.pitch.brake | fx | agrees | effects.brake-and-tape-stop | Deliberate stop; needs "part": "music", or the drums brake too |  |
| 90 | fx-bounce-away | fx.pitch.rollout | fx | agrees | transitions.echo-out; ways.md 6B | Same craft of exit; 6B names pitch.rollout |  |
| 91 | hands-baby | scratch.baby | scratch+turntable | agrees | scratching.baby-rub | Same |  |
| 92 | hands-forward | scratch.forward | scratch+turntable | agrees | scratching.forward-drop; scratching.plain-over-clever | Same |  |
| 93 | hands-backward | scratch.backward | scratch+turntable | silent | - | No entry names the backward cut |  |
| 94 | hands-drag | scratch.drag | scratch+turntable | agrees | scratching.drag-scribble | Same |  |
| 95 | hands-tear | scratch.tear | scratch+turntable | agrees | scratching.tear | Same |  |
| 96 | hands-chirp | scratch.chirp | scratch+turntable | agrees | scratching.chirp; scratching.where-it-fits | Same |  |
| 97 | hands-stab | scratch.stab | scratch+turntable | agrees | scratching.stab | Same | The cut-on-beat-4 remark is true of the drill's "beats": 3; the manual's "beats": 4 puts the release on beat 4 and cuts on the next 1 (same for 98, 99, 102, 103) |
| 98 | hands-transformer | scratch.transformer | scratch+turntable | agrees | scratching.transform | Same |  |
| 99 | hands-flare-1 | scratch.flare_1 | scratch+turntable | agrees | scratching.flare | Same |  |
| 100 | hands-orbit | scratch.orbit | scratch+turntable | agrees | scratching.flare; scratching.plain-over-clever | Same |  |
| 101 | hands-crab | scratch.crab | scratch+turntable | agrees | scratching.crab | Same |  |
| 102 | hands-twiddle | scratch.twiddle | scratch+turntable | silent | - | Nothing on the twiddle |  |
| 103 | hands-scribble | scratch.scribble | scratch+turntable | agrees | scratching.drag-scribble | Same |  |
| 104 | hands-release | scratch.release | scratch+turntable | agrees | scratching.forward-drop | Same |  |
| 105 | hands-slow-down | scratch.slow_down | scratch+turntable | agrees | effects.brake-and-tape-stop | Same craft of a stop | The scratch slows only the cued sample; it does not stop the playing song (that is the deck's "brake") |
| 106 | hands-spin-back | scratch.spin_back | scratch+turntable | agrees | effects.spinback | Same | The scratch throws only the cued sample; it does not throw the song out (that is the deck's "spinback") |
| 107 | hands-chirp-out | scratch.chirp_out | scratch+turntable | agrees | scratching.forward-drop; scratching.chirp | Same |  |
| 108 | hands-baby-out | scratch.baby_out | scratch+turntable | agrees | scratching.baby-rub | Same |  |
| 109 | hands-transform-out | scratch.transform_out | scratch+turntable | agrees | scratching.transform | Same |  |
| 110 | hands-orbit-triplets | scratch.orbit_triplets | scratch+turntable | agrees | scratching.flare; groove.swung-over-straight | Orbit and swing covered |  |
| 111 | hands-combo | scratch.combo | scratch+turntable | agrees | scratching.vary-the-strokes | Same |  |
| 112 | hands-two-beat-tease | scratch.two_beat_tease | scratch+turntable | agrees | scratching.phrase-lengths | Same |  |
| 113 | hands-chain | scratch.chain | scratch+turntable | agrees | scratching.tear; scratching.follow-the-beat-and-voice | Same hard-attack caution |  |
| 114 | hands-level | scratch.level | scratch+turntable | against | scratching.level | He: a quiet hint behind a thin passage. Entry: about as loud as the music it rides on; the owner refused far under |  |
| 115 | hands-part | scratch.part | scratch+turntable | agrees | scratching.sound-from-the-next-song | Pitched hit that fits the key; sample-choice "avoid melodic material" pulls the other way |  |
| 116 | hands-first-word | scratch.cue_onset | scratch+turntable | agrees | scratching.sample-choice | Cue exactly at its start |  |
| 117 | hands-own-push | turntable.hand | scratch+turntable | agrees | scratching.hide-turns | Open swoop for contrast |  |
| 118 | hands-platter-caught | turntable.motor | scratch+turntable | silent | - | Nothing on letting go and catching the platter |  |
| 119 | hands-let-go | turntable.release | scratch+turntable | agrees | scratching.forward-drop | Same |  |
| 120 | hands-held-still | turntable.stop | scratch+turntable | agrees | scratching.tear; scratching.leave-gaps | Stop as accent |  |
| 121 | hands-mixer-pattern | turntable.fader | scratch+turntable | agrees | scratching.transform | Same |  |
| 122 | hands-part-open | turntable.part_open | scratch+turntable | agrees | scratching.fader-curve (its unless) | Entry: fader is a switch unless a fade is wanted |  |
| 123 | hands-loose | turntable.human | scratch+turntable | against | scratching.vary-the-strokes; scratching.short-build-into-the-one | He: loose playing is not for bars on end. Entries: long figures must vary | Wrong about the control: "human" (0 to 1) varies move ends and travel; it is not a figure. His sentence describes the baby rocking the drill played it on |
| 124 | voice-out | moves.voice | moves/mixer/master | agrees | vocals.let-the-line-finish; vocals.never-two-voices | Same |  |
| 125 | instruments-out | moves.music | moves/mixer/master | agrees | harmony.bass-swap-does-not-cure | Mute one side's melodic parts; harmony.dip-the-melody prefers lowered, not removed (incoming only) |  |
| 126 | acapella | moves.beat | moves/mixer/master | agrees | expected.reference-beat-away | Same |  |
| 127 | old-song-back | moves.level | moves/mixer/master | silent | - | Nothing on bringing the old song back after the new one led (transitions.long-blend-room limits overlap to 8 bars) |  |
| 128 | scoop | moves.mid | moves/mixer/master | agrees | vocals.make-room-under-the-voice; levels.masking-pick-a-leader | Entry lowers "a little" |  |
| 129 | top-off | moves.high | moves/mixer/master | agrees | transitions.filter-move; levels.masking-pick-a-leader | Same craft |  |
| 130 | thin-out | moves.hp | moves/mixer/master | agrees | effects.filter-sweep-and-return; groove.no-hole-in-the-bottom | Same |  |
| 131 | next-door | moves.lp | moves/mixer/master | agrees | transitions.filter-move | Thin: nothing on a low-passed breakdown alone |  |
| 132 | last-word-hall | moves.reverb | moves/mixer/master | agrees | transitions.big-gap-breath; effects.keep-tails-darker-and-out-of-the-way | Same |  |
| 133 | muffled-singer | moves.part.control | moves/mixer/master | silent | - | Nothing on muffling the singer |  |
| 134 | late-drop | moves.shapes | moves/mixer/master | silent | - | Nothing on the shape of a level curve (transitions.manual-fade shapes a fade for another case) |  |
| 135 | room-down | master.moves | moves/mixer/master | agrees | transitions.keep-the-level (its unless) | Deliberate breath before a drop |  |
| 136 | glue | master.compressor | moves/mixer/master | agrees | levels.old-keeps-its-dynamics | Covers the "not"; nothing on glue as a use |  |
| 137 | room-swings | master.colour | moves/mixer/master | agrees | levels.mono-the-bottom; effects.survive-the-phone | Same | master.colour is any colour effect; he describes autopan only |
| 138 | fader-chops | crossfader.cut | moves/mixer/master | silent | - | Nothing on crossfader chops between two songs (showcase.juggle-loop uses two copies) |  |
| 139 | fader-ride | crossfader.blend | moves/mixer/master | agrees | transitions.kind-normal-blend; groove.one-bass-swap-on-a-phrase | Same |  |
| 140 | silent-bar | stops | moves/mixer/master | against | effects.mute-only-with-something-in-it | He: a full silent bar in a showcase. Entry: never render bare digital silence, no gap over 50 ms the song lacks (showcase.silence-is-a-tool bans it for customers only) | "stops" makes no silence, it only declares one; the drill made it with level -60 |
| 141 | bass-wall | meant | moves/mixer/master | against | groove.one-bass-swap-on-a-phrase; groove.no-hole-in-the-bottom; mentality.md 10 | He: two basses together as a rare effect. Entry: never two full basses | "meant" only declares a clash as intended; it makes no bass wall |
| 142 | held-note | tones | moves/mixer/master | agrees | harmony.maqam-join; effects.tune-the-pitched | Same |  |
| 143 | throw-word | shots | shots | agrees | vocals.never-two-voices; showcase.live-remix | Same |  |
| 144 | word-tune | shots.key | shots | agrees | showcase.tone-play-how; transitions.tone-play | Same; closed (DJAI-521) |  |
| 145 | fit-phrase | shots.time | shots | against | vocals.voice-over-instrumental-fit | He: a slower song's line over ours, limit only that the voice not sound rushed at a fifth faster, key not mentioned. Entry: same or compatible key, tempo within about 5 BPM |  |
| 146 | phone-word | shots.filter_echo | shots | agrees | vocals.tail-before-next-voice; vocals.keep-repeats-behind | Same |  |
| 147 | colour-flanger | colour.flanger | fx | agrees | effects.sweep-or-rhythm | Over four bars; effects.end-on-the-one says a sweep two bars (that is a lead-in sweep) |  |
| 148 | colour-phaser | colour.phaser | fx | agrees | effects.sweep-or-rhythm; effects.vary-by-join | Same |  |
| 149 | colour-autopan | colour.autopan | fx | agrees | effects.survive-the-phone; levels.mono-the-bottom | Same |  |
| 150 | colour-bitcrusher | colour.bitcrusher | fx | silent | - | Nothing on bitcrushing |  |
| 151 | colour-distortion | colour.distortion | fx | silent | - | Nothing on distortion (levels.dj-headroom is about level) |  |
| 152 | colour-width | colour.width | fx | agrees | levels.width-must-survive-mono; levels.mono-the-bottom | Same | "Enlarges the sway" relies on the autopan the drill put before it |
