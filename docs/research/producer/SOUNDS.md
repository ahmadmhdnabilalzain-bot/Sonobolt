# The producer's sounds on one yardstick

Written by `python -m djai.lean.producer.yardstick write`; do not edit the tables. Measured on this machine, nothing heard.

**How.** Level: BS.1770 loudness (the renderer's own) of the role's usual two bars at 124 bpm, velocity 0.8, usual settings. Offset: dB to the role's level. Peak: highest sample at velocity 1. Heard / strikes: ms from the written start to 30 dB under the peak / to where it strikes: for a drum the steepest rise (as the checks time a drum track), for a pitched sound half the peak of the first 150 ms (`s` after it: a slow attack by design, not to be shifted). Vel: loudness at velocity 1.0 minus at 0.3. Cents: worst of four notes (usual, a quarter tone above a fifth up, near the lowest, near the highest); Oct: octaves off. Low side: side against mid below 120 Hz, dB (empty: hardly anything there). 4 min: seconds to render 124 bars of the usual part, sounds measured side by side on all cores.

Role levels (LUFS): bass -15.8, chords -16.3, fx -23.0, hats -17.0, kick -12.9, lead -19.3, percussion -19.8, snare -19.1, texture -25.2

## bass (14; levels as built -17.0 to -13.8 LUFS)

| sound | LUFS | offset | peak | heard | strikes | vel | cents | oct | low side | 4 min | faults |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|---|
| bass.808 | -15.4 | -0.4 | -9.3 | -1 | 1 | 15.7 | +0 |  | -90 | 0.2 |  |
| bass.acid | -16.1 | +0.3 | -8.1 | -1 | 1 | 15.9 | -4 |  | -90 | 0.3 |  |
| bass.festival | -15.8 | -0.0 | -6.6 | -1 | 4 | 15.7 | -0 |  | -79 | 0.3 |  |
| bass.finger | -17.0 | +1.2 | -0.4 | 6 | 13 | 15.1 | -2 |  | -90 | 0.4 |  |
| bass.fm | -15.7 | -0.1 | -8.7 | -1 | 2 | 15.7 | +0 |  | -90 | 0.4 |  |
| bass.house | -15.2 | -0.6 | -7.9 | -1 | 2 | 15.7 | -0 |  | -90 | 0.4 |  |
| bass.log | -15.1 | -0.7 | -8.6 | -1 | 4 | 15.7 | +0 |  | -90 | 0.3 |  |
| bass.pluck | -13.8 | -2.0 | -2.5 | -1 | 1 | 15.7 | -4 |  | -90 | 0.3 |  |
| bass.reese | -15.8 | +0.0 | -6.8 | -0 | 3 | 15.7 | -1 |  | -56 | 0.5 |  |
| bass.rolling | -14.6 | -1.2 | -6.5 | -1 | 1 | 15.7 | +0 |  | -90 | 0.3 |  |
| bass.slap | -15.3 | -0.5 | -9.2 | -1 | 1 | 15.7 | +0 |  | -90 | 0.3 |  |
| bass.sub | -15.9 | +0.1 | -9.4 | -0 | 2 | 15.7 | +0 |  | -90 | 0.2 |  |
| bass.upright | -16.3 | +0.5 | -0.2 | -0 | 9 | 14.8 | +5 |  | -90 | 0.4 |  |
| bass.wobble | -15.9 | +0.1 | -8.2 | 1 | 2 | 15.7 | +0 |  | -90 | 0.3 |  |

## chords (22; levels as built -25.8 to -14.0 LUFS)

| sound | LUFS | offset | peak | heard | strikes | vel | cents | oct | low side | 4 min | faults |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|---|
| brass.stabs | -14.8 | -1.5 | 3.8 | 1 | 25 | 14.4 | +4 |  |  | 0.7 | peak, late |
| chords.supersaw | -23.0 | +6.7 | -8.5 | 1 | 8 | 12.6 | -9 |  |  | 9.1 |  |
| epiano.fm | -15.4 | -0.9 | 0.0 | -1 | 1 | 14.5 | -1 |  |  | 0.3 |  |
| epiano.rhodes | -14.2 | -2.1 | -2.6 | -1 | 1 | 15.3 | +1 |  |  | 0.5 |  |
| epiano.wurli | -14.5 | -1.8 | -0.4 | -0 | 2 | 14.7 | -3 |  |  | 0.4 |  |
| guitar.muted | -14.0 | -2.3 | 9.6 | 11 | 21 | 14.6 | -8 |  | -90 | 0.3 | peak, late |
| guitar.nylon | -16.2 | -0.1 | -0.3 | 5 | 11 | 14.6 | -2 |  | -90 | 0.4 |  |
| guitar.steel | -16.4 | +0.1 | 4.3 | -1 | 1 | 14.3 | -2 |  |  | 0.6 | peak |
| keys.epiano | -24.2 | +7.9 | -6.6 | -1 | 2 | 13.7 | -3 |  |  | 5.1 |  |
| keys.organ | -23.0 | +6.7 | -8.0 | -0 | 2 | 12.6 | -2 |  |  | 5.3 |  |
| keys.piano | -25.3 | +9.0 | -6.9 | -1 | 2 | 12.5 | -0 |  |  | 5.0 |  |
| mallet.vibes | -16.3 | +0.0 | 0.9 | 5 | 6 | 13.4 | +2 |  |  | 0.5 |  |
| organ.pipe | -14.4 | -1.9 | -2.7 | 4 | 23 s | 14.6 | -2 |  |  | 0.7 |  |
| pad.moving | -24.3 | +8.0 | -11.1 | 22 | 80 s | 12.6 | -7 |  |  | 10.5 |  |
| pad.warm | -25.4 | +9.1 | -12.3 | 84 | 99 s | 12.6 | -3 |  |  | 10.0 |  |
| piano.grand | -16.2 | -0.1 | 0.4 | 6 | 10 | 14.6 | +3 |  | -13 | 1.0 |  |
| piano.house | -15.7 | -0.6 | 3.5 | -0 | 10 | 14.9 | -5 |  |  | 0.9 | peak |
| pluck.deep | -25.2 | +8.9 | -5.7 | -0 | 1 | 12.1 | -3 |  |  | 5.1 |  |
| stab.brass | -23.5 | +7.2 | -10.5 | 2 | 8 | 12.6 | -3 |  |  | 6.4 |  |
| stab.noise | -25.8 | +9.5 | -4.7 | -1 | 0 | 12.6 | -10 |  | -56 | 7.3 | early |
| strings.pizz | -15.0 | -1.3 | 3.0 | 0 | 20 | 14.9 | +6 |  |  | 0.5 | late |
| strings.stabs | -15.4 | -0.9 | 2.0 | 0 | 47 | 14.7 | +8 |  |  | 0.5 | late |

## fx (4; levels as built -31.8 to -19.0 LUFS)

| sound | LUFS | offset | peak | heard | strikes | vel | cents | oct | low side | 4 min | faults |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|---|
| hit.china | -24.0 | +1.0 | -1.3 | -0 | 3 | 15.9 |  |  |  | 0.2 |  |
| hit.crash | -31.8 | +8.8 | -1.3 | -0 | 2 | 12.9 |  |  |  | 0.3 |  |
| hit.crash_club | -21.9 | -1.1 | -0.9 | -1 | 2 | 15.7 |  |  |  | 0.2 |  |
| hit.crash_sizzle | -19.0 | -4.0 | -0.7 | -0 | 38 | 18.0 |  |  |  | 0.2 |  |

## hats (22; levels as built -24.8 to -9.2 LUFS)

| sound | LUFS | offset | peak | heard | strikes | vel | cents | oct | low side | 4 min | faults |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|---|
| hat.bright | -20.8 | +3.8 | -3.0 | -1 | 2 | 15.7 |  |  |  | 0.6 |  |
| hat.closed | -22.6 | +5.6 | -3.0 | -1 | 2 | 15.7 |  |  |  | 0.5 |  |
| hat.groove | -22.7 | +5.7 | -2.9 | -1 | 2 | 22.4 |  |  |  | 0.7 |  |
| hat.open | -15.3 | -1.7 | -2.9 | -1 | 2 | 15.7 |  |  |  | 1.1 | cut |
| hat.soft | -21.8 | +4.8 | -3.0 | -1 | 2 | 15.7 |  |  |  | 0.5 |  |
| hat.tight | -24.7 | +7.7 | -3.0 | -1 | 2 | 15.7 |  |  |  | 0.3 |  |
| hit.hat_crisp | -17.2 | +0.2 | -0.6 | -1 | 2 | 15.7 |  |  |  | 0.1 |  |
| hit.hat_dark | -16.9 | -0.1 | -0.6 | -1 | 2 | 15.7 |  |  |  | 0.1 |  |
| hit.hat_long_closed | -15.3 | -1.7 | -0.6 | -1 | 1 | 15.7 |  |  |  | 0.1 |  |
| hit.hat_real | -14.7 | -2.3 | -0.8 | -0 | 3 | 19.2 |  |  |  | 0.1 |  |
| hit.hat_tick | -17.1 | +0.1 | -0.6 | -1 | 2 | 15.7 |  |  |  | 0.2 |  |
| hit.hat_tight | -19.1 | +2.1 | -0.6 | -1 | 2 | 15.7 |  |  |  | 0.2 |  |
| hit.ohat_club | -10.7 | -6.3 | 0.2 | -1 | 2 | 15.7 |  |  |  | 0.1 |  |
| hit.ohat_dark | -11.7 | -5.3 | 0.0 | -1 | 2 | 15.7 |  |  |  | 0.1 |  |
| hit.ohat_long | -9.2 | -7.8 | 1.5 | -1 | 2 | 15.7 |  |  |  | 0.1 |  |
| hit.ohat_real | -10.4 | -6.6 | 0.9 | -0 | 9 | 15.7 |  |  |  | 0.2 |  |
| hit.ohat_short | -13.0 | -4.0 | -0.5 | -1 | 1 | 15.7 |  |  |  | 0.1 |  |
| hit.ride | -24.7 | +7.7 | -0.4 | -0 | 2 | 14.9 |  |  |  | 0.6 |  |
| hit.ride_bell | -24.8 | +7.8 | -0.8 | -0 | 2 | 16.1 |  |  |  | 0.4 |  |
| hit.ride_sizzle | -21.6 | +4.6 | -0.6 | -0 | 2 | 14.8 |  |  |  | 0.6 |  |
| ride.bell | -12.2 | -4.8 | -1.1 | -1 | 2 | 15.7 |  |  |  | 0.8 |  |
| ride.bright | -13.9 | -3.1 | -1.5 | -1 | 2 | 15.7 |  |  |  | 1.2 |  |

## kick (24; levels as built -23.0 to -8.0 LUFS)

| sound | LUFS | offset | peak | heard | strikes | vel | cents | oct | low side | 4 min | faults |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|---|
| hit.kick_808 | -23.0 | +10.1 | -0.9 | -1 | 3 | 15.7 |  |  | -90 | 0.1 | dc |
| hit.kick_amapiano | -11.9 | -1.0 | -1.0 | -1 | 2 | 15.7 |  |  | -90 | 0.1 |  |
| hit.kick_bigroom_click | -9.7 | -3.2 | -1.0 | -1 | 2 | 15.7 |  |  | -90 | 0.1 |  |
| hit.kick_club_short | -12.0 | -0.9 | -1.1 | -1 | 2 | 15.7 |  |  | -90 | 0.1 |  |
| hit.kick_deep | -12.5 | -0.4 | -0.7 | -1 | 2 | 15.7 |  |  | -90 | 0.1 |  |
| hit.kick_dembow | -12.5 | -0.4 | -0.8 | -1 | 2 | 15.7 |  |  | -90 | 0.1 |  |
| hit.kick_distorted | -12.9 | -0.0 | -0.8 | -1 | 2 | 15.7 |  |  | -90 | 0.1 |  |
| hit.kick_festival | -8.0 | -4.9 | -0.7 | -1 | 2 | 15.7 |  |  | -90 | 0.1 |  |
| hit.kick_haus | -14.6 | +1.7 | -1.0 | 4 | 48 | 15.7 |  |  | -90 | 0.1 | late |
| hit.kick_house | -10.6 | -2.3 | -0.7 | -1 | 2 | 15.7 |  |  | -90 | 0.1 |  |
| hit.kick_house_punch | -11.6 | -1.3 | -0.8 | -1 | 2 | 15.7 |  |  | -90 | 0.1 |  |
| hit.kick_snappy | -18.4 | +5.5 | -0.8 | -1 | 2 | 15.7 |  |  | -90 | 0.1 |  |
| hit.kick_tech | -11.4 | -1.5 | -0.8 | -1 | 2 | 15.7 |  |  | -90 | 0.1 |  |
| hit.kick_tech_tight | -12.4 | -0.5 | -0.8 | -1 | 2 | 15.7 |  |  | -90 | 0.1 |  |
| hit.kick_techno | -10.3 | -2.6 | -0.4 | -1 | 2 | 15.7 |  |  | -90 | 0.1 |  |
| hit.kick_thud | -17.3 | +4.4 | -0.9 | -1 | 2 | 15.7 |  |  | -90 | 0.1 |  |
| kick.afro | -16.1 | +3.2 | -3.0 | -1 | 2 | 15.7 |  |  | -90 | 0.6 |  |
| kick.amapiano | -18.8 | +5.9 | -3.0 | -1 | 2 | 15.7 |  |  | -90 | 0.4 |  |
| kick.hard | -12.9 | +0.0 | -3.0 | -1 | 2 | 15.7 |  |  | -90 | 0.4 |  |
| kick.house | -16.0 | +3.1 | -3.0 | -1 | 2 | 15.7 |  |  | -90 | 0.4 |  |
| kick.punch | -15.5 | +2.6 | -3.0 | -1 | 2 | 15.7 |  |  | -90 | 0.4 |  |
| kick.reggaeton | -18.0 | +5.1 | -3.0 | -1 | 2 | 15.7 |  |  | -90 | 0.3 |  |
| kick.slap | -15.5 | +2.6 | -3.0 | -1 | 2 | 15.7 |  |  | -90 | 0.3 |  |
| kick.tech | -16.1 | +3.2 | -3.0 | -1 | 2 | 15.7 |  |  | -90 | 0.3 |  |

## lead (27; levels as built -25.3 to -15.5 LUFS)

| sound | LUFS | offset | peak | heard | strikes | vel | cents | oct | low side | 4 min | faults |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|---|
| bell.fm | -22.6 | +3.3 | -12.8 | -1 | 1 | 12.8 | +0 |  |  | 21.0 |  |
| fiddle.erhu | -18.8 | -0.5 | -6.3 | 4 | 43 s | 14.6 | +5 |  |  | 0.4 |  |
| fiddle.erhu_short | -16.0 | -3.3 | -4.9 | 7 | 59 | 14.6 | -4 |  |  | 0.4 | late |
| guitar.electric | -16.7 | -2.6 | -0.5 | 5 | 6 | 14.9 | -1 |  | -90 | 0.5 |  |
| lead.flute | -24.9 | +5.6 | -16.5 | 7 | 32 | 12.6 | +1 |  |  | 6.7 | late |
| lead.ney | -24.7 | +5.4 | -12.1 | 14 | 58 | 12.6 | +8 |  |  | 7.4 | late |
| lead.rave | -24.5 | +5.2 | -17.6 | -0 | 2 | 12.7 | -5 |  |  | 2.5 |  |
| lead.supersaw | -24.4 | +5.1 | -12.5 | 0 | 5 | 12.6 | -8 |  |  | 6.3 |  |
| lead.vocal | -25.0 | +5.7 | -12.7 | 2 | 10 | 12.6 | -2 |  |  | 3.3 |  |
| mallet.kalimba | -15.7 | -3.6 | 1.4 | 1 | 3 | 14.6 | +0 |  |  | 0.6 |  |
| mallet.made_kalimba | -22.8 | +3.5 | -10.5 | -1 | 1 | 12.6 | +0 |  |  | 5.4 |  |
| mallet.made_marimba | -22.8 | +3.5 | -8.9 | -1 | 0 | 12.6 | +0 |  |  | 4.0 |  |
| mallet.marimba | -15.9 | -3.4 | -1.5 | 5 | 8 | 14.9 | +1 |  |  | 0.4 |  |
| organ.accordion | -19.2 | -0.1 | -7.1 | 4 | 32 | 14.6 | +6 |  |  | 0.4 | late |
| pluck.festival | -24.6 | +5.3 | -8.8 | -1 | 1 | 12.6 | -5 |  |  | 3.6 |  |
| reed.chanter | -19.0 | -0.3 | -8.9 | 4 | 21 | 14.6 | -1 |  |  | 0.6 | late |
| reed.oboe | -18.3 | -1.0 | -9.9 | 4 | 17 | 15.5 | +2 |  | -10 | 0.7 | late |
| reed.sax | -17.9 | -1.4 | -6.4 | 4 | 12 | 14.6 | -2 |  |  | 0.5 |  |
| string.guitar | -24.7 | +5.4 | -14.5 | -1 | 0 | 12.6 | -1 |  |  | 3.2 |  |
| string.oud | -24.7 | +5.4 | -11.0 | -1 | 1 | 12.6 | -1 |  |  | 4.1 |  |
| string.qanun | -25.3 | +6.0 | -10.4 | -0 | 0 | 12.5 | -2 |  |  | 6.1 |  |
| strings.violin | -20.0 | +0.7 | -5.5 | 3 | 44 | 19.1 | -16 |  |  | 1.1 | late |
| strings.violin_short | -15.5 | -3.8 | -0.9 | 1 | 45 | 14.6 | +4 |  |  | 0.4 | late |
| wind.flute | -19.3 | +0.0 | -9.9 | 4 | 42 | 13.9 | +4 |  |  | 1.0 | late |
| wind.flute_short | -15.7 | -3.6 | -4.1 | 6 | 66 | 14.6 | -4 |  |  | 0.4 | late |
| zither.prime | -16.1 | -3.2 | 0.0 | 3 | 7 | 14.6 | +3 |  |  | 0.7 |  |
| zither.tranh | -16.0 | -3.3 | -3.1 | -0 | 5 | 14.6 | +2 |  |  | 0.6 |  |

## percussion (79; levels as built -27.1 to -10.7 LUFS)

| sound | LUFS | offset | peak | heard | strikes | vel | cents | oct | low side | 4 min | faults |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|---|
| hit.agogo_high | -21.7 | +1.9 | -0.9 | -0 | 2 | 14.7 |  |  |  | 0.2 |  |
| hit.agogo_low | -17.4 | -2.4 | -0.6 | -0 | 3 | 13.6 |  |  |  | 0.2 |  |
| hit.bongo_high | -20.9 | +1.1 | -0.8 | -0 | 8 | 15.6 |  |  |  | 0.1 |  |
| hit.bongo_low | -19.4 | -0.4 | -0.8 | 1 | 6 | 15.3 |  |  |  | 0.1 |  |
| hit.cabasa | -23.8 | +4.0 | -0.7 | 7 | 10 | 15.7 |  |  |  | 0.1 |  |
| hit.cajon_bass | -22.0 | +2.2 | -0.7 | -1 | 3 | 17.1 |  |  | -23 | 0.1 |  |
| hit.cajon_slap | -19.8 | -0.0 | -0.9 | -1 | 12 | 15.3 |  |  | -30 | 0.1 |  |
| hit.castanets | -27.1 | +7.3 | -0.8 | -1 | 1 | 15.7 |  |  |  | 0.2 |  |
| hit.claves | -24.2 | +4.4 | -0.5 | -0 | 3 | 11.2 |  |  |  | 0.2 |  |
| hit.conga | -17.6 | -2.2 | -1.0 | -1 | 5 | 14.1 |  |  | -18 | 0.1 |  |
| hit.conga_high | -16.4 | -3.4 | 0.0 | -1 | 21 | 13.3 |  |  | -20 | 0.1 | late |
| hit.conga_low | -18.3 | -1.5 | -0.5 | -1 | 36 | 15.5 |  |  | -14 | 0.1 | late |
| hit.conga_mute | -18.1 | -1.7 | -1.1 | -1 | 2 | 15.7 |  |  | -90 | 0.1 |  |
| hit.conga_slap | -18.7 | -1.1 | -0.7 | -1 | 26 | 15.4 |  |  | -19 | 0.2 | late |
| hit.cowbell | -21.7 | +1.9 | -0.5 | 0 | 3 | 12.6 |  |  |  | 0.2 |  |
| hit.cowbell_muted | -22.3 | +2.5 | -0.4 | 0 | 3 | 14.4 |  |  |  | 0.2 |  |
| hit.darbuka2_1 | -16.8 | -3.0 | -0.5 | -1 | 2 | 13.5 |  |  | -20 | 0.2 |  |
| hit.darbuka2_3 | -23.2 | +3.4 | -0.8 | -1 | 2 | 15.4 |  |  |  | 0.1 |  |
| hit.darbuka2_5 | -24.5 | +4.7 | -0.8 | -1 | 60 | 13.1 |  |  | -9 | 0.1 | late, stereo_low |
| hit.darbuka_dum | -21.8 | +2.0 | -0.7 | -1 | 2 | 15.7 |  |  | -90 | 0.2 |  |
| hit.darbuka_pa | -24.0 | +4.2 | -0.8 | 1 | 10 | 15.7 |  |  |  | 0.1 |  |
| hit.darbuka_tek | -19.8 | -0.0 | -0.8 | -1 | 2 | 15.7 |  |  |  | 0.2 |  |
| hit.djembe | -20.7 | +0.9 | -0.4 | -1 | 2 | 14.9 |  |  | -90 | 0.2 |  |
| hit.finger_cymbal | -18.7 | -1.1 | 0.1 | 0 | 38 | 15.7 |  |  | -15 | 0.4 | late, dc |
| hit.frame_hand | -19.4 | -0.4 | -0.4 | 0 | 7 | 15.7 |  |  | -8 | 0.2 | stereo_low |
| hit.frame_muted | -23.5 | +3.7 | -0.7 | -0 | 5 | 12.8 |  |  | -15 | 0.1 |  |
| hit.frame_open | -17.9 | -1.9 | -0.2 | 1 | 5 | 14.1 |  |  | -18 | 0.2 |  |
| hit.frame_small | -21.3 | +1.5 | -0.9 | 0 | 9 | 10.0 |  |  | -9 | 0.1 | stereo_low |
| hit.guiro | -23.1 | +3.3 | -0.7 | 1 | 4 | 15.7 |  |  | -8 | 0.1 | stereo_low |
| hit.maracas | -18.8 | -1.0 | -0.7 | 0 | 37 | 15.7 |  |  |  | 0.1 | late |
| hit.perc_blip | -14.5 | -5.3 | -0.7 | -1 | 2 | 15.7 |  |  |  | 0.1 |  |
| hit.perc_metal | -17.8 | -2.0 | -0.4 | -1 | 1 | 15.7 |  |  |  | 0.1 |  |
| hit.perc_wood | -16.1 | -3.7 | -0.6 | -1 | 2 | 15.7 |  |  |  | 0.1 |  |
| hit.shaker_big | -21.0 | +1.2 | -0.9 | 0 | 12 | 15.7 |  |  |  | 0.1 |  |
| hit.shaker_down | -20.3 | +0.5 | -0.7 | -0 | 40 | 15.7 |  |  | -13 | 0.1 | late, dc |
| hit.shaker_fast | -18.5 | -1.3 | -0.8 | 4 | 24 | 15.7 |  |  |  | 0.1 | late |
| hit.shaker_slow | -18.7 | -1.1 | -0.8 | -1 | 48 | 15.7 |  |  |  | 0.1 | late |
| hit.shaker_soft | -17.2 | -2.6 | -0.8 | -1 | 43 | 15.7 |  |  |  | 0.1 | late |
| hit.shaker_up | -20.4 | +0.6 | -0.8 | -1 | 7 | 15.7 |  |  | -13 | 0.1 | dc |
| hit.slit_high | -19.0 | -0.8 | -0.5 | -1 | 2 | 11.8 |  |  | -29 | 0.2 |  |
| hit.slit_low | -19.2 | -0.6 | -0.5 | -1 | 2 | 14.7 |  |  | -35 | 0.2 |  |
| hit.snap | -20.6 | +0.8 | -0.6 | 1 | 14 | 15.7 |  |  | -72 | 0.1 |  |
| hit.snap_double | -17.9 | -1.9 | -0.9 | 3 | 14 | 15.7 |  |  | -50 | 0.1 |  |
| hit.stomp | -20.9 | +1.1 | 0.6 | -0 | 59 | 13.8 |  |  | -6 | 0.1 | late, stereo_low |
| hit.tabla_ghe | -17.8 | -2.0 | -0.7 | -0 | 15 | 15.7 |  |  | -90 | 0.1 | dc |
| hit.tabla_ke | -20.8 | +1.0 | -0.6 | -1 | 1 | 15.7 |  |  | -90 | 0.1 | dc |
| hit.tabla_na | -19.3 | -0.5 | -0.7 | -1 | 2 | 15.7 |  |  |  | 0.1 |  |
| hit.tabla_te | -22.6 | +2.8 | -0.6 | 0 | 4 | 15.7 |  |  | -90 | 0.1 |  |
| hit.tabla_tun | -10.7 | -9.1 | 0.6 | 3 | 7 | 15.7 |  |  | -90 | 0.3 |  |
| hit.tambourine | -16.9 | -2.9 | -0.9 | 2 | 6 | 13.9 |  |  |  | 0.1 |  |
| hit.tambourine_jingle | -19.3 | -0.5 | -0.8 | -0 | 14 | 15.7 |  |  |  | 0.1 |  |
| hit.tambourine_shake | -16.1 | -3.7 | -0.8 | 1 | 3 | 15.7 |  |  |  | 0.1 |  |
| hit.tom_high | -12.6 | -7.2 | 0.6 | -1 | 2 | 15.7 |  |  | -37 | 0.1 |  |
| hit.tom_low | -11.9 | -7.9 | 1.2 | -1 | 2 | 15.7 |  |  | -90 | 0.1 |  |
| hit.triangle_muted | -23.2 | +3.4 | -0.8 | -0 | 3 | 14.5 |  |  |  | 0.1 |  |
| hit.triangle_open | -15.3 | -4.5 | -0.1 | -0 | 3 | 15.4 |  |  |  | 0.3 |  |
| hit.woodblock | -23.6 | +3.8 | -0.8 | 0 | 8 | 13.3 |  |  |  | 0.1 |  |
| perc.bongo | -21.2 | +1.4 | -3.0 | -1 | 3 | 15.7 |  |  |  | 0.3 |  |
| perc.clave | -22.5 | +2.7 | -3.0 | -1 | 2 | 15.7 |  |  |  | 0.2 |  |
| perc.conga_high | -17.6 | -2.2 | -2.4 | -1 | 2 | 15.7 |  |  | -90 | 0.4 |  |
| perc.conga_low | -16.7 | -3.1 | -2.2 | -1 | 2 | 15.7 |  |  | -90 | 0.4 |  |
| perc.conga_slap | -24.1 | +4.3 | -3.0 | -1 | 2 | 15.7 |  |  | -90 | 0.2 |  |
| perc.cowbell | -24.9 | +5.1 | -3.0 | -1 | 2 | 15.7 |  |  |  | 0.3 |  |
| perc.doum | -18.7 | -1.1 | -2.8 | -1 | 9 | 15.7 |  |  | -90 | 0.3 |  |
| perc.frame_doum | -15.0 | -4.8 | -1.9 | -1 | 2 | 15.7 |  |  | -90 | 0.8 |  |
| perc.frame_tek | -23.7 | +3.9 | -3.0 | -1 | 5 | 15.7 |  |  |  | 0.2 |  |
| perc.ka | -24.9 | +5.1 | -3.0 | -1 | 2 | 15.7 |  |  |  | 0.2 |  |
| perc.riq_doum | -18.4 | -1.4 | -3.0 | -1 | 2 | 15.7 |  |  | -90 | 0.5 |  |
| perc.riq_jingle | -19.3 | -0.5 | -3.0 | -1 | 2 | 15.7 |  |  |  | 0.3 |  |
| perc.riq_tek | -21.8 | +2.0 | -3.0 | -1 | 2 | 15.7 |  |  |  | 0.3 |  |
| perc.tek | -23.9 | +4.1 | -3.0 | -1 | 2 | 15.7 |  |  |  | 0.3 |  |
| perc.tom_high | -16.3 | -3.5 | -3.0 | -1 | 2 | 15.7 |  |  | -90 | 0.3 |  |
| perc.tom_low | -15.6 | -4.2 | -1.5 | -1 | 2 | 15.7 |  |  | -90 | 0.5 |  |
| perc.tom_mid | -15.5 | -4.3 | -2.1 | -1 | 2 | 15.7 |  |  | -90 | 0.5 |  |
| perc.woodblock | -22.4 | +2.6 | -3.0 | -1 | 2 | 15.7 |  |  | -90 | 0.2 |  |
| shaker.bright | -25.9 | +6.1 | -3.0 | 1 | 13 | 15.7 |  |  |  | 0.2 |  |
| shaker.soft | -25.9 | +6.1 | -3.0 | 2 | 12 | 15.7 |  |  |  | 0.2 |  |
| shaker.tambourine | -21.9 | +2.1 | -3.0 | -1 | 5 | 15.7 |  |  |  | 0.3 |  |
| snare.rim | -22.0 | +2.2 | -3.0 | -1 | 1 | 15.7 |  |  | -90 | 0.3 |  |

## snare (27; levels as built -28.8 to -13.0 LUFS)

| sound | LUFS | offset | peak | heard | strikes | vel | cents | oct | low side | 4 min | faults |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|---|
| clap.afro | -23.8 | +4.7 | -3.0 | -1 | 29 | 15.7 |  |  |  | 0.2 | late |
| clap.big | -21.3 | +2.2 | -3.0 | -1 | 39 | 15.7 |  |  |  | 0.3 | late |
| clap.club | -23.2 | +4.1 | -3.0 | -1 | 27 | 15.7 |  |  |  | 0.3 | late |
| clap.house | -22.7 | +3.6 | -3.0 | -1 | 31 | 15.7 |  |  |  | 0.2 | late |
| clap.snap | -24.4 | +5.3 | -3.0 | -1 | 2 | 15.7 |  |  |  | 0.2 |  |
| clap.tight | -25.0 | +5.9 | -3.0 | -1 | 2 | 15.7 |  |  |  | 0.2 |  |
| hit.clap_body | -27.4 | +8.3 | -0.8 | -0 | 3 | 19.9 |  |  | -90 | 0.1 |  |
| hit.clap_bright | -16.2 | -2.9 | -0.5 | -1 | 36 | 15.7 |  |  |  | 0.1 | late |
| hit.clap_dry | -25.6 | +6.5 | -0.7 | -0 | 3 | 15.7 |  |  |  | 0.1 |  |
| hit.clap_group | -23.8 | +4.7 | -0.9 | -0 | 19 | 15.7 |  |  |  | 0.1 | late |
| hit.clap_house | -15.3 | -3.8 | -0.5 | -1 | 35 | 15.7 |  |  |  | 0.1 | late |
| hit.clap_solo | -28.8 | +9.7 | -0.5 | 0 | 3 | 14.5 |  |  |  | 0.1 |  |
| hit.clap_tight | -16.4 | -2.7 | -1.0 | -1 | 35 | 15.7 |  |  |  | 0.1 | late |
| hit.clap_wide | -15.5 | -3.6 | -0.5 | -1 | 35 | 15.7 |  |  |  | 0.1 | late |
| hit.rim_cross | -24.9 | +5.8 | -1.0 | -0 | 3 | 15.7 |  |  | -90 | 0.1 |  |
| hit.snare_acoustic | -20.3 | +1.2 | -0.9 | -0 | 9 | 16.2 |  |  |  | 0.1 |  |
| hit.snare_big | -13.0 | -6.1 | -0.7 | -1 | 2 | 15.7 |  |  |  | 0.1 |  |
| hit.snare_club | -16.6 | -2.5 | -0.6 | -1 | 2 | 15.7 |  |  |  | 0.1 |  |
| hit.snare_crack | -17.0 | -2.1 | -0.7 | -1 | 2 | 15.7 |  |  |  | 0.1 |  |
| hit.snare_dembow | -16.4 | -2.7 | -0.7 | -1 | 2 | 15.7 |  |  |  | 0.1 |  |
| hit.snare_low | -14.9 | -4.2 | -0.9 | -1 | 2 | 15.7 |  |  |  | 0.1 |  |
| snare.big | -16.9 | -2.2 | -3.0 | -1 | 2 | 15.7 |  |  | -51 | 0.7 |  |
| snare.dembow | -19.1 | +0.0 | -3.0 | -1 | 2 | 15.7 |  |  | -78 | 0.3 |  |
| snare.house | -16.8 | -2.3 | -3.0 | -1 | 2 | 15.7 |  |  | -62 | 0.5 |  |
| snare.rimshot | -20.3 | +1.2 | -3.0 | -1 | 2 | 15.7 |  |  | -75 | 0.3 |  |
| snare.soft | -19.1 | +0.0 | -3.0 | -1 | 2 | 15.7 |  |  | -72 | 0.4 |  |
| snare.tight | -17.9 | -1.2 | -3.0 | -1 | 2 | 15.7 |  |  | -75 | 0.3 |  |

## texture (2; levels as built -29.6 to -20.8 LUFS)

| sound | LUFS | offset | peak | heard | strikes | vel | cents | oct | low side | 4 min | faults |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|---|
| pad.dark | -29.6 | +4.4 | -17.6 | 85 | 104 s | 12.2 | -3 |  |  | 5.2 |  |
| strings.section | -20.8 | -4.4 | -7.1 | 3 | 31 | 18.6 | +12 |  |  | 0.3 | late |
