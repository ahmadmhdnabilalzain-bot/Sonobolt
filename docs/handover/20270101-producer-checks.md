# Producer: the measured checks of a remix (`producer/checks.py`)

`check(rendered, score, material, only=None) -> [Line(name, state, bar, text)]`. States: `ok`, `unsure`, `fault`, `not measured`. `bar` is
a remix bar (or None), `text` is what the producer reads: the finding, the number, and how it was read. A line that cannot be read says so
and never counts as passed. The names are in `checks.NAMES`.

**Status:** implemented and measured. **Nothing here has been accepted by ear.** No line is a listening verdict.

## What it takes from the neighbours
* `Rendered`: `mix`, `tracks` (`{track name: (frames, 2)}`, made when asked for), `at(bar)` (frame of a remix bar), `report`.
* `Material`: `take`, `tunes`, `bpm`, `bars`, `parts`, `rate`.
* `render_mix.Room` and `ROOM`: the tracks are as they stand before the buses, and the desk makes room for the voice after them, so
  `voice_masked` plays that room again with the renderer's own tool when the report says a track "gives way to the voice". If the renderer
  changes that wording or those names, the line reads the tracks without the room and over-reports masking.
* `styles.style(name).balance` for `balance`; `sound_registry` for each drum's own lateness.

## The lines
**L** = a lead only: it points at a place to listen to. "Chosen" = our own number, not from a source.
Each is proven in `tests/test_lean_producer_checks.py` by a broken made-up remix that fires it while the sound one passes.

| Line | What is measured | Threshold (unsure / fault) | Source of the number | What it cannot see |
| --- | --- | --- | --- | --- |
| `energy_loud` | BS.1770 integrated, remix against original, as they are | under 0 dB / under -1 dB | chosen | loud is not strong |
| `energy_low` | power under 120 Hz, as is and at equal loudness | not up as is or over 2 dB less in share / 1 dB down or 3 dB less | chosen | which instrument it is |
| `energy_hits` | onsets from the rise of the log spectrum: attack a second (number x sharpness) | under 0.95 x / under 0.75 x | chosen, set on one real remix | soft hits under loud sounds |
| `energy_bright` | share above 4 kHz | -2 / -4 dB | chosen | harshness |
| `energy_pulse` | onsets one beat later look alike | -0.05 / -0.2 | chosen | groove |
| `energy_sections` L | each section's strength against the original's strongest 8 bars | weakest drop under 0 / -1.5 | chosen | the mix of the strength number is ours |
| `drop_strongest` L | every drop's strength over every other section | within 0.5 / 0.5 under | chosen | felt size from sound design |
| `breaks_lower` L | weakest drop over fullest break | under 2 / under 0.5 | chosen | |
| `energy_curve` L | pairs of sections written 0.15 apart that measure that way round | under 85 % / under 70 % | chosen | |
| `voice_present` | bars where the voice is sung (within 12 dB of its usual) and within 18 dB of the mix | under 25 % / under 15 % of bars | sung rule from `song_check.sheet`; shares chosen | whether the words fit |
| `hook` | places where the score plays the hook and the track is audible | after 65 s or once / after 95 s or never | chosen | it trusts the score for *what* is played |
| `tune` | each note's pitch on its own track against `material.tunes`, one transposition for all, and note starts | pitch under 75 % or starts under 65 % / 55 % and 45 % | chosen | whether the tune was read right from the song |
| `old_drums` L | the wave of the song's drum part at each of its hits, in every take (median over hits, up to 80 ms late) | -32 / -24 dB under the mix | chosen, proven on real stems | pitched-shifted or heavily filtered drums; a loop that repeats exactly with them |
| `old_drums_quiet` L | the same where the take is quiet | 18 % and -40 dB / 35 % and -30 dB | chosen | the same |
| `flam` L | leftover old hits 12 to 60 ms from a new kick or snare | 1 / 8 hits | chosen (the repo's 30 ms sits inside) | leftovers the line above misses |
| `voice_time` | rendered voice over the song's voice put by the score, 2 bars at a time; takes off the sixteenths | 15 / 30 ms | 30 ms as `plain.CLOSE_S` | a wrong bar line in the song folder |
| `drums_time` | steepest rise near each asked hit, less the instrument's own lateness | typical 12 / 22 ms, drift 25 ms | `bar_check` allows 25 ms a bar; chosen | a swing or groove template is only `unsure` |
| `tuning` | mode of spectral peaks in cents, new instruments against the voice | 12 / 25 cents | chosen | a singer who slides much |
| `pitch_clash` | held voice notes with an instrument tone 35 to 135 cents away and none on the note | 25 % / 35 % of held time | set on real songs (below) | passing notes count too |
| `voice_masked` | 300 to 4000 Hz, lead and chords 3 dB over the voice, by sung bar | 10 % / 30 % of bars | set on real songs | which one the ear follows; the buses |
| `kick_bass` L | bass louder than kick under 150 Hz in the kick's first 80 ms | over half of kicks: unsure only | set on real songs | an 808 that is meant to stand over |
| `low_mono` | side against mid under 120 Hz | -11 / -7 dB | common mixing rule, loosened to what records reach | |
| `width` | channel correlation and side level | under 0.3 or side under -30 dB / under 0 | chosen | |
| `tone` L | third octaves and side per band of the drops, against the lead's measure of the owner's four human remixes | 3 dB outside their range: unsure only | four human remixes (numbers from the lead) | amapiano or reggaeton may rightly differ |
| `sibilance` L | top 0.5 % of 5 to 9.5 kHz against the usual singing level, beside the song's own voice | +5 dB: unsure only | chosen | how harsh it sounds |
| `loudness` | integrated against the score's `master.lufs` | 1 / 2 dB | about one loudness step | |
| `true_peak` | 4 x oversampled | over -0.8 / over 0 dBTP | -1 dBTP: EBU R128, streaming services | |
| `clipping` | runs of 3 full-scale samples | 1 / 10 | chosen | |
| `clicks` | a jump 10 x its surroundings, over a quarter of full scale, at most 10 samples | 1 / 3 places | set on real songs | a click under a drum hit |
| `gaps` | under -55 dBFS for 0.4 s between first and last sound, silences of the score left out | any | chosen | shorter stutters |
| `balance` L | K-weighted loudness of each track against the kick, beside the style's table | 6 dB: unsure only | the style files (their own judgement) | how loud it seems |
| `phrases` | sections begin on 4-bar lines | any other: fault | DJ phrase of 4 | |
| `mix_ends` | first and last 8 bars: intro/outro section, a hit on 75 % of beats, no singer | any: fault | chosen | whether it is pleasant to mix |
| `tension` L | in the 4 bars before a drop: highs rise, hits thicken, low end drops out, or the drop steps up | none: unsure only | chosen | tension of harmony |
| `second_drop` L | 16th-by-band pictures of drop 2 against drop 1 | under 3 / 1.5 dB | chosen | a changed idea with the same sound |
| `unchanged` | bars that match the bar 1, 2 or 4 before them | more than 16 bars: fault | the brief's 16 | slow filters, changing words |

## How it was measured
Numbers below are from 1 January 2027, on a 4-core session container.

**Made-up audio** (`tests/`): every line fires on its broken remix; the sound one passes every line but `balance` (no such style). This
proves the line reacts to the fault it names, not how often it is right.

**Six records as they are** (store songs 11, 40, 58, 66, 81, 104, made into deck folders; the recording stands as the "remix", its
separated parts as the tracks, new kick hits taken from its own drum part). How often a line calls a professional recording wrong:

| Line | fault | unsure | Comment |
| --- | --- | --- | --- |
| `true_peak` | 4 of 6 | 0 | true readings: these masters do go over 0 dBTP. A remix from our desk must not |
| `clipping` | 2 of 6 | 0 | true: flat tops in the masters |
| `clicks` | 1 of 6 | 3 | the fault is the most clipped master (53 jumps); the others are 1 or 2 jumps, not listened to |
| `mix_ends` | 6 of 6 | 0 | true of a song that is no DJ edit, and these decks had no section map |
| `phrases` | 4 of 6 | 0 | true: the songs' lengths are not multiples of 4 |
| `kick_bass` | 0 | 2 of 6 | long basses over the kick, by level alone |
| `low_mono`, `width`, `loudness`, `gaps`, `voice_masked`, `tuning`, `pitch_clash`, `old_drums`, `old_drums_quiet`, `flam`, `voice_present`, `unchanged`, `second_drop`, `sibilance` | 0 | 0 | |

`tension`, `drop_strongest`, `breaks_lower` were `not measured` there (no section map). The energy lines compare with the original and
mean nothing when the remix is the original. Several thresholds were moved to fit these six songs (the table above says which), so the
zeros are **not** an independent false-alarm rate. Six songs are few.

**Faults put into real parts** (songs 58 and 11): drums added to the voice at -12 dB: `old_drums`, `old_drums_quiet`, `flam` fault on
both; at -20 dB `old_drums_quiet` is unsure on both and `old_drums` misses it on one. Bass and music moved half a semitone: `tuning` and
`pitch_clash` fault; a whole semitone: `pitch_clash` fault, `tuning` ok (rightly: it is on the grid of semitones). Voice 45 ms late:
`voice_time` fault. Music 5 x louder: `voice_masked` fault. Bass 4 x louder: `kick_bass` unsure.

**A remix made by the real renderer** (song 58, club style, 120 bars, 225 s, a hand-written score): checked in 49 s after a 59 s render.
With a pad following the song's chords `pitch_clash` read 17 to 30 % on three songs; the same chords a semitone up read 62 to 92 %.
This run found and led to repairs of two false alarms: a clap's own pre-claps read as 32 ms late, and `sibilance` read +20 dB because of
quiet frames.

## Limits and what is missing
* `hook` and `tune` are proven on made-up tunes only: `material` read no tunes yet when this was written.
* No real measurement of `hook`, `tune`, `energy_*` across several remixes, `tension` or the drop lines beyond the one above.
* The tracks are read before buses and master; what a bus does to masking or balance is not seen.
* `old_drums` does not look inside chops made from voice or music parts, only takes (and any use of the drum part itself).
* Check time grows with the number of tracks; about 50 s for a 4-minute remix with 7 tracks.
