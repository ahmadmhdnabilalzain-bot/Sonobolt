# The bass generator in a full drop, beside a human remix

Written by `python -m djai.lean.producer.bass_judge write`. The method and its limits head `bass_judge.py`. **Nobody has heard any of it.**
Level: the bass against the whole drop, dB. Peak: highest over average, dB. Rise: dB gained in 10 ms at a strike (our own way of reading
it; the remix file's is not written down, so its figure is not compared). Side: under 120 Hz, side against middle. Then the third octaves
at 50, 100, 200 and 400 Hz against the part's own level, the mean distance of the shape from the remix's (50 Hz to 2 kHz), and how many
thirds are over 5 dB off.

| bass | level | peak | rise | side<120 | 50 | 100 | 200 | 400 | mean gap | off |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| the human remix | -9.9 | 16.0 | (25.0) | -11.1 | -3 | -7 | -10 | -21 | 0 | 0 |
| bass.rolling (ours before) | -5.6 | 10.6 | 58.6 | -120 | -1 | -14 | -22 | -31 | 12.3 | 14/17 |
| bass.808_long | -6.9 | 13.6 | 13.6 | -120 | -3 | -9 | -17 | -19 | 2.4 | 1/17 |
| bass.808_punch | -8.0 | 18.0 | 17.2 | -120 | -5 | -8 | -15 | -16 | 3.1 | 3/17 |
| bass.808_drill | -7.6 | 14.8 | 13.8 | -120 | -5 | -8 | -15 | -16 | 2.4 | 4/17 |
| bass.sub_club | -6.2 | 12.5 | 10.3 | -120 | -2 | -12 | -22 | -22 | 3.5 | 4/17 |
| bass.reese_wide | -6.7 | 14.0 | 7.0 | -120 | -2 | -9 | -17 | -17 | 2.4 | 2/17 |
| bass.donk | -9.2 | 20.5 | 13.5 | -120 | -6 | -10 | -14 | -12 | 3.9 | 4/17 |
| bass.log_drum | -6.8 | 14.8 | 10.1 | -120 | -2 | -11 | -19 | -20 | 3.3 | 2/17 |
| bass.latin_pluck | -7.3 | 17.6 | 13.3 | -120 | -2 | -10 | -17 | -21 | 3.0 | 3/17 |
| bass.khaleeji | -7.4 | 16.3 | 13.7 | -120 | -4 | -9 | -17 | -16 | 3.7 | 6/17 |
