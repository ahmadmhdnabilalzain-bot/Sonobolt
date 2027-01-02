# Which form house takes for six songs (2 January 2027)

No paid model, nothing rendered: forms laid on each song by `forms.plan` and judged by `choose.py`. **Measured. Nobody has
heard it.**

The rule: a form fits when the first drop comes 8 to 44 bars after the DJ intro and by 93 s, 70 % or more of the singing
stays (`voice_plan.share`, through the forms tool) and every run of drops has a build of 8 bars or more right before it. Of
those that fit, the nearest to example set 1 wins (16 bars of DJ intro, the first drop 23 bars on). Tried: house's seven
forms and its seven arrangements, each at the tempo the style takes the song in. No value was set by hand.

| Song | Form | Laid | Why | Fit |
|---|---|---|---|---|
| 66 | one hook bar in the drop | 158 bars, drop 32 bars after the intro, 93 s, keeps 71 % | nearest of those that fit (9 bars off set 1) | 12 of 14 |
| 99 | one hook bar in the drop | 166 bars, drop +32, 93 s, keeps 74 % | nearest (9 off) | 11 of 14 |
| 100 | one hook bar in the drop | 146 bars, drop +32, 93 s, keeps 70 % | nearest (9 off) | 12 of 14 |
| 41 | one hook bar in the drop | 122 bars, drop +28, 85 s, keeps 71 % | nearest (5 off) | 12 of 14 |
| 95 | one hook bar in the drop | 178 bars, drop +32, 90 s, keeps 73 % | nearest (9 off); most others lose too many lines | 5 of 14 |
| 123 | one hook bar in the drop | 154 bars, drop +32, 90 s, keeps 84 % | nearest (9 off) | 12 of 14 |

## What this does and does not show
- All six take the first form house lists, so taking `forms[0]` (what `draft` does today) gives the same answer here. It is
  not safe on other songs: `draft` does not look whether the form fits.
- Three drops (66, 99, 100) land 0.1 s inside the 93 s limit, and song 100 sits on the 70 % line. A small change in the
  forms or in the lyric count can move these songs to another form.
- The distance counts only where the first drop lies. It says nothing about which form sounds best.

## Run
    python choose.py SONG_FOLDER [SONG_FOLDER ...]

About 15 s per form and song, so some 4 minutes a song. Without the cache in the script it is 145 s per form: the forms
tool measures the same silent stretches of the voice hundreds of times.
