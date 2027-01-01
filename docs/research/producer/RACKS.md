# The racks beside their main sound

Written by `python -m djai.lean.producer.racks write`. One note of the role's usual pitch at velocity 0.8, rack | main layer alone.
Width: side against mid in dB, bands 20-150 / 150-1k / 1-5k / 5-16k Hz (- : next to nothing there). Bright: spectral centroid in Hz over
0-50 ms / 100-300 ms / 0.5-1 s. Cents and strike as the yardstick reads them. s/bar: seconds to render a bar of the usual part, warm.
Nothing here says which sounds better: nobody has heard them.

| rack | layers | width, rack | width, alone | bright, rack | bright, alone | cents | strikes ms | yardstick | s/bar (alone) |
|---|---|---|---|---|---|--:|--:|---|--:|
| festival_lead | lead.supersaw + pluck.festival + lead.supersaw | -16 -8 -8 -7 | - -8 -8 -7 | 1302 1421 1189 | 946 1395 1273 | -4 | 0 | octave | 0.14 (0.04) |
| wide_pluck | pluck.festival + lead.pluck + mallet.made_marimba | - -14 -8 -9 | - -13 -9 -9 | 980 821 443 | 1251 917 490 | -2 | 0 |  | 0.08 (0.02) |
| ney_over_pad | lead.ney + pad.warm | -13 -22 -17 -0 | - -53 -19 -0 | 748 729 821 | 840 793 873 | +2 | -2 |  | 0.12 (0.04) |
| oud_soft | string.oud + pluck.deep | -22 -17 -17 -7 | -26 -22 -17 -8 | 743 442 609 | 661 429 618 | +0 | 0 |  | 0.16 (0.02) |
| qanun_spark | string.qanun + zither.tranh + mallet.made_kalimba | - -13 -10 -10 | - -14 -12 -10 | 1138 1125 895 | 1659 2047 1477 | -2 | 0 |  | 0.10 (0.03) |
| violin_shine | strings.violin + strings.section | -13 -1 -2 -4 | -13 -0 -2 -4 | 1685 1369 1814 | 1720 1553 1785 | +11 | -0 | octave | 0.03 (0.00) |
| marimba_glass | mallet.marimba + bell.fm | -3 4 -11 -4 | -1 4 -12 - | 1080 445 440 | 1211 449 439 | +0 | 2 |  | 0.20 (0.01) |
| air_piano | piano.grand + pad.moving | -6 -5 -0 -1 | -5 -5 -0 -1 | 528 519 546 | 536 514 538 | +2 | 0 |  | 0.11 (0.01) |
| deep_chord | epiano.rhodes + pluck.deep + pad.warm | -21 -20 -10 - | -24 -23 - - | 270 263 262 | 261 262 262 | +1 | 0 |  | 0.21 (0.00) |
| brass_stab | brass.stabs + stab.brass + stab.saw | -13 -4 -6 -3 | -11 -2 -6 -3 | 1330 1707 430 | 1372 1738 943 | +4 | -4 |  | 0.21 (0.01) |
| warm_keys | keys.epiano + epiano.wurli | -14 -14 -20 - | -12 -12 -13 - | 603 514 356 | 541 290 274 | +2 | 0 |  | 0.05 (0.03) |
| supersaw_wall | chords.supersaw + stab.saw + pad.warm | -8 -7 -5 -5 | -7 -6 -5 -5 | 908 628 665 | 1114 602 716 | -3 | -2 |  | 0.16 (0.07) |
| house_organ | keys.organ + organ.pipe + stab.saw | -13 -10 -8 -3 | -14 -13 -12 - | 638 684 628 | 488 631 499 | -1 | 0 |  | 0.21 (0.04) |
| strings_swell | strings.section + pad.warm | -3 -6 -5 -6 | -2 -5 -6 -7 | 608 740 774 | 606 737 710 | +11 | 78 s |  | 0.12 (0.00) |
| dark_pad | pad.dark + pad.moving | -40 -14 -5 -5 | -37 -16 - - | 150 138 164 | 142 133 145 | -3 | 106 s |  | 0.06 (0.02) |
| log_sub | bass.808 + bass.log | -60 -60 -60 - | -60 -60 - - | 103 89 83 | 73 73 73 | -0 | 1 |  | 0.02 (0.01) |
| reese_sub | bass.sub + bass.reese | -35 -8 -3 - | -60 -60 - - | 114 118 116 | 74 74 74 | -0 | -0 |  | 0.03 (0.01) |
| growl_sub | bass.sub + bass.fm | -60 -60 -60 - | -60 -60 - - | 144 96 78 | 74 74 74 | +0 | -0 |  | 0.03 (0.01) |
| kick_festival | bass.808 + kick.hard + kick.slap | -60 -60 -60 -60 | -60 -60 - - | 106 49 0 | 79 49 49 |  | 2 |  | 0.07 (0.01) |
| kick_club | bass.808 + kick.punch | -60 -60 -60 - | -60 -60 - - | 77 55 0 | 75 55 55 |  | 4 |  | 0.04 (0.01) |
| kick_deep | bass.808 + kick.afro | -60 -60 - - | -60 -60 - - | 54 43 0 | 53 43 43 |  | 3 |  | 0.04 (0.01) |
| kick_dembow | bass.808 + kick.reggaeton | -60 -60 -60 - | -60 -60 - - | 78 58 0 | 75 58 58 |  | 4 |  | 0.04 (0.01) |
| clap_stack | clap.club + clap.snap + hit.clap_group | - -10 -10 -19 | - -9 -9 -20 | 4757 3190 2406 | 4790 3680 2420 |  | 0 |  | 0.10 (0.01) |
