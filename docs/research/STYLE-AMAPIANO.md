# Amapiano for remixes of pop and Arabic songs: what the style file stands on

Research of 1 January 2027 for `src/djai/lean/producer/styles/amapiano.toml` (DJAI-685). Data, not instructions. No audio is
stored, and no record was downloaded or listened to: **nothing here has been heard**. Keys `S1`... are those of the file.

## How far to trust what
| Weight | Sources |
| --- | --- |
| Study of the style | S1: a University of Cape Town thesis (Daniel Eaby-Lomas): analysed records, DJ and producer interviews, waveforms |
| Working producers, named | S2 (Kooldrink, on Splice), S7 (Sammy Soso, OkayAfrica interview) |
| Maker's tutorials with step positions | S3 (Roland), S4, S5 |
| Catalogue figures of real records | S9 (method of the site's loudness figure unknown) |
| Blog and service pages, weak | S6, S8, S12, S13: used only where nothing better exists, and marked "our judgement" where we chose |

**Read as pages:** S1 (the parts on sound and form), S2, S4, S5, S6, S7, and one of the S9 catalogue pages. **Seen only as
search excerpts:** S3, S8, S9 (the other 23 records), S10, S11, S12, S13; claims resting on them are that much weaker. A
later attempt to open them directly failed: the session's network does not reach those hosts.

## The style and its kinds
- Two things make it: the shaker and the log drum (S1: "listen for the shaker, wait for the log drum"; S2: without the log
  drum it is not amapiano).
- Subgenres S1 names: private school (soulful, slower, more keys and melody, softer log drum, often 110 to 112), street/dust
  (rawer, rapping, quicker), tech (freer). S10 adds popiano (pop blend), bique, a bacardi-influenced kind. The file keeps the
  three the remixer needs: soulful, club (log-drum led), pop crossover. "3-step", bacardi and bique are not covered.
- Producers credited: MDU aka TRP with the log drum sound (Kabza De Small's account, quoted in S1); Kabza De Small and DJ
  Maphorisa for the main sound; Kelvin Momo for private school (a DJ Mag feature on amapiano producers, excerpt); Kooldrink and Sammy Soso for the pop crossover (S2, S7).
- The log drum comes from a DX7-family patch, shipped with FL Studio's DX10 (S1, S2).

## Tempo
- S1: below 115, most between 112 and 115, private school 110 to 112. S3: 108 to 115. S2: 110 to 115.
- S9, 24 released records: median 113, range 112 to 115; pop-crossover entries of the same catalogue run to 117.
- File: 108 to 117, usual 113, most stretch 10 % (our judgement; S1 reports DJs playing 125 BPM house at 115, 8 % down).

Source tempo `s` into remix tempo `b` (speed of the song's own sound = `b / (stretch * s)`):
| Source tempo | How | Fit |
| --- | --- | --- |
| 99 to 130 | straight | good |
| 50 to 65 | stretch 2 (half time) | good |
| 198 to 260 | stretch 0.5 (double) | works |
| 66 to 98, 131 to 195 | none within 10 % | voice as chops, tune on an instrument, or another style |

The gap holds many pop and Arabic songs. The score has no other ratio; whether a chop-based remix keeps the song recognisable is
untested.

## Shaker, swing, drums
- S1 waveform of one bar of the common shaker: straight sixteenths; per beat the first is loudest, the second nearly silent,
  the third and fourth rise. Written `XgoxXgoxXgoxXgox`. The groove is in the accents more than in the delay.
- Swing: 54 to 58 % on an MPC scale (S5, after RouteNote) = 0.08 to 0.16 of a sixteenth. File: 0.1, at most 0.2.
- Kick: every beat but quiet, sometimes barely there (S1); broken kick on 1 and 9 as a variant (S4).
- Snare role: clap on 2 and 4 (S3, S4); a wood-block or rim figure about three times a bar, off the kick, ghosts at the end
  (S1); percussion rolls for fills, no 909 snare roll (S12).
- Percussion: congas busy in the second half of the bar (S1); a conga figure on steps 5, 8, 11, 13 (S3); parts answer each
  other (S4). The darbuka pattern for Arabic songs is our own idea.
- Open hat on the off-beats, sometimes in place of the shaker (S1).
- The exact patterns are ours. The score has no shaker role, so shakers are listed under `hats`.

## Log drum
- A pitched, percussive bass, highly syncopated, closer to a drum than to a bass line; it improvises: slides, long and staccato
  notes, no bar repeated exactly in solo passages, breaks, fills, fast repeats of one note (S1).
- First heard at the peak, often after two minutes of a six to eight minute record (S1); one note may tease it first (S5).
- Follows the chord roots, with fifth, octave and passing notes (S4, S5). Question in one bar, answer in the next; three-step
  gaps (S4). Fundamental 40 to 80 Hz, mono (S6, S5). Glide 30 to 60 ms between overlapping notes (S5). A sub under it with the
  same envelope and a clipper (S2).
- File: 12 phrases of 2 to 4 bars, written by us from these habits, copied from no record or pack. Degrees are relative to the
  chord; `b3`/`b7` are for minor and dominant chords.
- The basses module's `bass.log` (branch of the basses builder) plays MIDI 28 to 60 and slides into a note that starts while
  the one before is still held. So: roots from 28 to 39, `5` for `-5` under a root of 33, and notes that should not slide stop
  a quarter step short, because swing would otherwise push a note into the next.
- Each kind has its own log drum, from the afro builder (`sounds_afro.py`): soulful `bass.log_deep`, club `bass.log_dirt`, pop
  `bass.log_wood`; the base stays `bass.log`. All 12 phrases render with each of the three (A root), the first sound within
  0.6 ms of the written start. The pairing is judgement from their written descriptions; nobody has heard them.

## Chords, keys, hook
- Mostly minor, usually natural minor; producers often work by ear on white notes (S1). Wide, spacious chords on thick pads,
  mellow electric piano or organ; a true piano sound is uncommon (S1).
- Sevenths and ninths with little hand movement; example voicings in F (S5). An off-beat pluck or "trumpet" on one note or an
  octave, the second timekeeper (S1, S2).
- Pop crossover: R&B chords over amapiano drums and percussion, log drum for the local accent (S7).

### Under a maqam
Bayati, rast, saba and sikah hold notes between the piano's keys (S11); S11 advises drones, fifths and pedal tones rather than
triads. The file's rule (no chord tone a semitone or less from a bent degree; root and fifth or sus chords; the log drum on
root and fifth, or on the quarter tone with its cents; `cents` set to the singer) is **our judgement, not heard**. Intonation
differs by region and phrase (S11), so the song's own reading outranks any table.

## Form, energy, transitions
- Long percussion introduction (8, 16, 24 bars), one pitched part, more parts every 8 bars, voice around the first minute, log
  drum and peak after about two, a quieter part with a few elements, a second peak, then elements leave; risers, impacts,
  reversed crashes and fills mark the changes; some percussion runs almost throughout (S1).
- Remixes of three-minute songs cannot take that length. The four arrangements are 76 to 104 bars (2:41 to 3:41 at 113).
- **Energy above the original without speeding up** (S13: push percussion, swing and log drum, not tempo). Our judgement: add a
  part every 8 bars, hold the log drum back and then give it all of the low end, second shaker and open hats for drops, a
  busier second drop, a beat of silence before it, mix the voice forward, master at least as loud as the original.

## Balance and loudness
- S6 table, LU per element: voice -5/-7, kick -10/-13, log drum -4/-6, shakers and percussion -10/-13, rim -10/-12, piano
  -8/-11. Against the kick that is about log drum +6, voice +5, keys +2. The file is a few dB more careful: our judgement.
- Suggested masters on web pages (S6, S8) run from -14 to -7 LUFS and disagree.
- Real records (S9, 24 of them): the catalogue's "dB loudness" has median -16, middle half -17 to -14, range -25 to -13. The
  site does not say how it measures; it is **not** known to be LUFS and cannot be compared with our meter.
- File: -9.5 LUFS, our judgement: a remix must not sound weaker than the pop original beside it. The agent should compare with
  the original's loudness. **Not measured on any record by us**: the session's network refused the public preview services.

## The render check (implemented, measured)
`tests/test_lean_producer_style_amapiano.py` plays every pattern through `generative/compose` at 113 BPM, swing 0.1, and finds
the hits in the audio without being told where they are (1 ms envelope).
- Drums: 30 patterns, 239 hits written, 239 found, largest distance from the written place 4.9 ms (includes the renderer's
  own 1.5 ms jitter). The first run found one hit fewer: an open hat one sixteenth after another, hidden in its ring; that
  pattern was respaced.
- Log drum: 12 phrases on an A root, every note starts within 0.1 ms and within 1 cent of the written pitch, each note
  rendered alone.
- With the producer's own `bass.log` (basses branch, commit eda99a0): all 12 phrases render for an A root, every note rendered
  alone starts within 0.2 ms and within 1 cent; the phrases hold 6 slides, the ones written as slides. For every root from 28
  to 39 all notes lie inside the instrument (a test). Onsets inside a ringing phrase were not measured.
- What it cannot tell: the drums are compose's synthetic ones, not the producer's; it shows that the notation means what we
  meant, not whether slides sound right, whether phrases leave room for a voice, or whether any of it is good amapiano.
  **Nobody has heard it.**
