# The khaleeji, Arabic and desi rhythm set (DJAI-696)

`src/djai/lean/producer/rhythms.py`: maqsum, saidi, malfuf, khaliji, adani, bandari, bhangra, keherwa, dadra, each written as
a plain bar, a busier bar and a fill. `tracks(name, start, bars, bpm, seed=...)` returns score tracks (one a voice, clips of
`hits`): the first stroke of a bar on the grid, the others within 7 ms of it, velocities uneven, a flam 25 ms before the hard
strokes of the fills. Tests: `tests/test_lean_producer_rhythms.py` (35 passed on 1 January 2027 with the packs fetched; the
score tests skip sounds that are not in the tree).

**Implemented and measured. Not accepted by ear: nobody has heard it.** The producer reaches it through
`rhythm_choice` (below), which the agent builder has been asked to register in `agent.py`.

## Choosing for a song (`rhythm_choice.py`)
`tool(material, style, origin)` proposes one to three, each with a reason and where it enters; `written_out(score)` turns a
track `{"name": ..., "rhythm": ..., "play": [{"from", "to"}]}` into stroke tracks and a bus. It reads where the song's drum
part strikes (low and high, 48 places a bar), the script of its words and its maqam; the weights of origin, style and fit are
judgement. A script cannot tell Gulf from Egyptian: the caller passes `origin` when it knows. A desi rhythm leads only on a
desi song. Beside a clap the rhythm drops its claps and halves its strokes on two and four; beside hats it drops the
jingles; its bus dips 4 dB at 2.8 kHz. Tests: `tests/test_lean_producer_rhythm_choice.py`.

On the three songs (style club, origin not told: words were not read in this run, so the word-script path is tested only on
made words):

| song | drum bars | in threes (0 to 1) | proposed, with fit to the song's drums |
|---|---|---|---|
| 66 | 121 of 129 | 0.05 | khaliji 0.79, maqsum 0.65, malfuf 0.68 |
| 99 | 54 of 155 | 0.21 | maqsum 0.78, khaliji 0.62, saidi 0.75 |
| 100 | 31 of 133 | 0.52 | khaliji 0.34, adani 0.50, bandari 0.32 (few drum bars: the tool says the fit means little) |

Room for clap and hats, song 66 chorus, whole mix 1.6 to 4 kHz over the human remix's drop (mean of five third octaves):
beat alone -0.9 dB; maqsum -0.3 as written and -0.6 with the room made; khaliji -0.2 and -0.6. So the room takes back about
half of what a rhythm adds there, which was under 1 dB to begin with.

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
