# The khaleeji, Arabic and desi rhythm set (DJAI-696)

`src/djai/lean/producer/rhythms.py`: maqsum, saidi, malfuf, khaliji, adani, bandari, bhangra, keherwa, dadra, each written as
a plain bar, a busier bar and a fill. `tracks(name, start, bars, bpm, seed=...)` returns score tracks (one a voice, clips of
`hits`): the first stroke of a bar on the grid, the others within 7 ms of it, velocities uneven, a flam 25 ms before the hard
strokes of the fills. Tests: `tests/test_lean_producer_rhythms.py` (35 passed on 1 January 2027 with the packs fetched; the
score tests skip sounds that are not in the tree).

**Implemented and measured. Not accepted by ear: nobody has heard it.** The producer reaches it through
`rhythm_choice` (below), which the agent builder has been asked to register in `agent.py`.

## Choosing for a song (`rhythm_choice.py`)
`tool(material, style, origin)` proposes up to three, each with a reason and where it enters, **or says why it proposes
none**; `written_out(score)` turns a track `{"name": ..., "rhythm": ..., "play": [{"from", "to"}]}` into stroke tracks and a
bus. Beside a clap the rhythm drops its claps and halves its strokes on two and four; beside hats it drops the jingles; its
bus dips 4 dB at 2.8 kHz. Tests: `tests/test_lean_producer_rhythm_choice.py`.

It reads where the drum part strikes (under 150 Hz, and 700 to 3500 Hz) in 48 places a bar and correlates that with each
rhythm's dum and tek places. A rhythm is proposed when the fit is 0.7 or more and beats four plain western beats by over 0.05,
and the drums strike in 32 bars or more (half of a short part), and the two halves do not read differently. Words' script, maqam, style and a passed `origin` only order
what fits; a desi rhythm needs a desi origin. **All figures are judgement, set on the loops below.**

Asked against chosen, 8-bar loops made with the producer's own sounds (fit in brackets):

| loop | wanted | chosen |
|---|---|---|
| straight four, clap 2+4, 124 BPM | none | none |
| western pop, 100 | none | none |
| half-time pop, 140 | none | none |
| funk, 96 | none | none |
| boom bap, 90 | none | none |
| trap half-time, 142 | none | none |
| disco, 118 | none | none |
| dembow, 95 | none | malfuf (0.79): the two strike the same places |
| maqsum, 98 / dum and tek only, 120 | maqsum | maqsum (0.96 / 0.98) |
| saidi, 106 / 88 | saidi | saidi (0.98 / 0.98) |
| khaliji, 134 / 100 | khaliji | khaliji (0.85, malfuf 0.84 close behind / 0.92) |
| malfuf, 92 / 128 | malfuf | malfuf (0.98 / 0.99) |

The rhythm loops are made from the chooser's own patterns, and four of the western loops are close to its western beats, so
this shows it tells them apart, not that it reads records well. No builder had split drums of a western pop record for it.

The three songs (style club; words not read in this run: the speech model's weights come from a blocked host; at run time the song folder
has its words already, and only their script is used, `origin_of`):

| song | drum bars | best western beat | chosen |
|---|---|---|---|
| 66 | 121 of 129 | a backbeat, 0.87 | none (best rhythm maqsum, 0.60) |
| 99 | 56 of 155 | a backbeat, 0.40 | saidi 0.87, maqsum 0.79 |
| 100 | 8 of 133 | - | none (drums barely strike; best fit 0.09) |

## Read twice on the stored songs
All 127 stored songs: the split drums, on a grid from Beat This downbeats of the instrumental (each bar stretched to the
median tempo; not the booth's own grid), read from the first and from the second half. 11 were set aside for an untrustworthy
grid (tempo outside 60 to 200 or under 24 bars tracked). Of the other 116:

| outcome | songs |
|---|---|
| none in both halves | 76 |
| the same rhythm in both halves | 5 (saidi 2, maqsum 2, malfuf 1) |
| a rhythm in one half, none in the other | 2 |
| two different rhythms | 1 |
| not read twice (a half has too few drum bars) | 32 |

So 81 of the 84 read twice agree, but that is mostly "none". **Where either half found a rhythm, the other found the same one
in 5 songs of 8.** The 3 that contradict now get none (the halves rule). The chooser proposes on 8 of 116 songs: maqsum 4,
saidi 3, malfuf 1; 3 of those 8 rest on one half only. No labels: this says the reading repeats, not that it is right, and how
many songs with a regional beat are missed is not known.

## The listening test
Withdrawn by the lead (the listening model failed as a judge). Proof for a rhythm is measurement and the owner's ear.

Room for clap and hats, measured on 66's chorus: whole mix 1.6 to 4 kHz over the human remix's drop: beat alone -0.9 dB,
maqsum -0.3 as written and -0.6 with the room made, khaliji -0.2 and -0.6.

## Where the patterns come from
Dum and tek places of maqsum, saidi, malfuf, khaliji and adani: two written charts (`source` in each entry). Keherwa and
dadra bols: NIOS book and Wikipedia, read as search excerpts only. Bandari and bhangra: **our judgement**, no written notation
was found. Every ornament, fill, clap, mirwas, daff and tabl line: our judgement. Human timing (7 ms), velocity spread (6 %),
flam gap (25 ms) and voice levels: our judgement.

## Recordings
The existing hit packs (`packs fetch hits-freepats hits-vcsl hits-sonic-pi hits-swirly hits-body`). Darbuka, claps and
tambourine have several takes, which the sampler plays in turn. The tabla strokes are one file each.
**Missing, played by a stand-in** (`stand_ins(name)`): riq (tambourine jingles), daff and tabl (frame drum), mirwas (second
darbuka), dhol (djembe and cajon slap). Dholak has no voice at all. Looked at and not taken: the BISA Middle Eastern pack at
remix.berklee.edu (says CC BY, version not confirmed, licence not read at source; has riq and davul). A repository with dhol,
dholak and tabla (funtasiaaudio/Soleria-Bhangra-Beats) could not be opened: this session's auto mode refused to add it, and
nothing of it was fetched. Also not to be got from here: Berklee's file downloads stop at a human check, and Freesound
refuses automated access (both as the instruments builder reported; the lead asked the owner for the Berklee files).
Seen on zenodo.org, not yet fetched: record 7110248, tabla playing with marked strokes (CC BY 4.0 read in the record, 170 MB;
single strokes would have to be cut out); records 19931555 (dhol supplement) and 3994999 (drum kits), both listed CC BY 4.0,
contents not read (rate limit).

## Measured under song 66's chorus
16 bars, remix 128 BPM, song bars 91 to 106 with the singer, kick `kick.punch`, clap `clap.tight`, hat `hat.closed`, `bass.sub`
and `pad.warm` on the song's chords, master -8.5 LUFS asked. Drum figures by `drum_judge.measure` against the drums of the
human remix's drop (`remix-parts.json`, bars 53 to 60). The remix figure is a split from a finished record and leaks; our
passage has the singer throughout and its drop has little of him, so the two are not the same kind of passage.

| beat | drums against whole, dB | peak over average, dB | side 120-500 / 500-2k, dB | bands over 5 dB off | rhythm alone, dB of whole |
|---|---|---|---|---|---|
| the remix | -4.0 | 12.5 | -29 / -11.4 | 0 | - |
| base beat only | -2.5 | 17.5 | -60 / -23 | 7 of 26 | - |
| + maqsum | -2.4 | 18.0 | -34 / -14 | 10 | -15.7 |
| + khaliji | -2.4 | 18.3 | -24 / -10 | 9 | -16.0 |
| + keherwa | -2.4 | 17.9 | -34 / -25 | 9 | -14.3 |

These are drum tracks before buses and master, against a part split from a finished record. In the **whole mix** the 1.6 to
4 kHz bands are within 2 dB of the remix's (above), so the 5 to 10 dB below is not what the finished file does.

What the numbers say: the rhythms bring the sides of the mids toward the remix's. Our drums are 5 to 6 dB spikier than the
remix's and 5 to 10 dB over its shape at 1.6 to 4 kHz with or without the rhythm set (that is the base kit and the bus
processing, not these patterns), and with maqsum and khaliji some bands from 500 Hz to 1.3 kHz stand 6 to 7 dB over it. The check list: no fault
but `mix_ends` (a 16-bar cut has no intro or outro) on maqsum and khaliji; keherwa also `energy_bright` (same reading as
the base beat alone, there marked unsure).

## Found on the way
- `render` refuses any `kit.*` sound: `credits.py` knows no licence for the made kits (`kit.khaleeji_clap`).
- `hit.clap_group` takes `Clap_rr1.wav` and `Clap_rr5.wav` start with a jump the `clicks` check counts as a click (5 in a
  16-bar khaliji). The claps here use `hit.clap_body` and `hit.clap_solo` instead.
- With khaliji at the others' level the mix had 3 more clicks, none in any single track; 3 dB down they were gone.
