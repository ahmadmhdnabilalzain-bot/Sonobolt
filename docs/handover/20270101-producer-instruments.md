# Producer: recorded instruments (`sounds_instruments.py`)

Implemented and measured. **Nobody has listened to any of it**: nothing here is accepted by ear.

## What it is
- `src/djai/lean/producer/sounds_instruments.py`: a small sampler of our own and a table of 32 instruments, registered as "notes"
  sounds. Per note: the nearest recording, shifted to the exact pitch (fractions of a semitone too), a velocity layer, round
  robin by the note's number, release fade, loops for bowed, blown and sung sounds, short legato on the one-voice instruments,
  and a slow recording is started early so that it is there on the beat.
- `pack_inst_*.json`: pinned by SHA-256, read by the hits builder's `packs.py`. No audio in Git.
- Parameters of every instrument: `release` (s), `attack` (extra swell, s), `bright` (dB above 3 kHz).

## Which packs a machine needs
An instrument whose files are missing is left out of the manual, so a machine fetches only what it should play.
**Minimum for Arabic pop (`CORE_PACKS`), about 340 MB:**

    PYTHONPATH=src python -m djai.lean.producer.packs fetch

Credits owed, licence re-check and the set-up variable: `20270101-producer-credits.md`.

It gives `piano.house`, `strings.section`, `strings.violin`, `wind.flute` (+ short), `reed.oboe`, `zither.tranh`, `guitar.nylon`,
`bass.upright`. Everything is about 1.05 GB; the rest by need:

| Pack | MB | Instruments |
|---|---|---|
| `inst_strings_short` | 103 | `strings.stabs`, `strings.pizz`, `strings.violin_short` |
| `inst_salamander` | 94 | `piano.grand` |
| `inst_vcsl_keys` | 114 | `epiano.fm`, `organ.pipe`, `reed.sax` |
| `inst_mallets` | 95 | `mallet.*` |
| `inst_shiny`, `inst_blackgreen` | 85 | `guitar.steel`, `guitar.electric`, `guitar.muted` |
| `inst_choir` | 53 (350 downloaded, once) | `choir.ah` |
| `inst_bbbass`, `inst_erhu`, `inst_zither` | 110 | `bass.finger`, `fiddle.*`, `zither.prime` |
| `inst_rhodes`, `inst_wurli`, `inst_brass`, `inst_bagpipe`, `inst_accordion` | 62 | `epiano.rhodes`, `epiano.wurli`, `brass.stabs`, `reed.chanter`, `organ.accordion` |

## Licences
Read on 1 January 2027 from each repository's licence or readme file; the words are in each manifest (`evidence`) with a link.
CC0: VCSL, VSCO 2 CE, the Karoryfer basses and guitars, erhu, Hungarian zither, FreePats guitar, accordion and bagpipe.
**CC-BY, credit must be shown** (`credits()` in `packs.py` writes it): Salamander Grand Piano by Alexander Holm (3.0), jRhodes3d
by Jeff Learman (4.0), Wurlitzer EP200 by Greg Sullivan (3.0), and the choir: epic-choir by thepok, made from VocalSet
(Wilkins, Seetharaman, Wahl, Pardo 2018), CC BY 4.0. The choir pack is a third party's derived work: its credit names the
source, which I did not check file by file. A reading of licence texts, not legal advice.

Refused: OUD LAB (bans editing and redistributing), Luciela-Qanun (no licence for the library), the shehnai and sitar in the
Discord GM bank (stated CC0 by the contributor, but they cover ranges no such instrument plays, so their origin is unclear),
Florestan choir soundfont (origin unknown), NSynth (16 kHz mono), several Hugging Face sets without provenance.

## Measured
Container, 4 CPU cores, real recordings. One written 8-bar phrase (122 bpm, rast: its third and seventh are quarter tones) on
every instrument, placed low, middle and high in its range, at velocity 0.8 and 0.45.

- **Recordings off their named note**: what the tuner takes out (top layer, notes in the range).
- **Rendered pitch**: each note of the phrase alone, held 1.5 s. "By overtones" is the tuner's own method on the output: it
  shows the shifting and the choice of take are right, not that the method is. "By autocorrelation" is a second method; it
  reads short, ringing and stiff-stringed notes differently, which is most of its larger values. The choir has no single pitch:
  it is read as the average of its voices (the same method as its tuner). The 3-cent promise is tested on stand-ins.
- **Loudness**: K-weighted loudest 400 ms of each note's first half second, all at velocity 0.8.
- **Late**: time after the written start until the note is within 12 dB of its loudest, at its written length. "As recorded"
  is without the correction. The threshold is a measure, not what a listener calls the start.
- **Clicks**: the whole phrase with its legato; a 5 ms frame counts when its sharpest turn stands 4 times above its
  neighbours', away from the written starts. Ends and beginnings are silent.

| Sound | Range (MIDI) | Recordings off their named note: median / worst (c) | Rendered pitch by overtones: median / 95% / worst (c) | by autocorrelation: median / 95% (c) | Loudness note to note: sd / spread (dB) | Late, median ms: as recorded → corrected (worst) | Clicks |
|---|---|---|---|---|---|---|---|
| `piano.house` | 33-96 | 3 / 12 | 0.1 / 1 / 1 | 5.1 / 15 | 0.4 / 1.7 | 3 → 3 (9) | 0 |
| `piano.grand` | 24-103 | 6 / 38 | 0.0 / 0 / 0 | 6.5 / 25 | 0.3 / 1.2 | 5 → 5 (8) | 0 |
| `epiano.rhodes` | 31-94 | 4 / 16 | 0.0 / 0 / 0 | 0.1 / 1 | 0.2 / 1.3 | -3 → -3 (4) | 0 |
| `epiano.wurli` | 36-90 | 3 / 9 | 0.0 / 0 / 1 | 0.2 / 1 | 0.1 / 0.4 | -2 → -2 (8) | 0 |
| `epiano.fm` | 31-91 | 1 / 3 | 0.0 / 1 / 1 | 1.2 / 3 | 0.1 / 0.3 | -3 → -3 (-2) | 0 |
| `organ.pipe` | 36-84 | 2 / 5 | 0.1 / 1 / 1 | 0.6 / 3 | 0.2 / 0.7 | 13 → 7 (8) | 0 |
| `organ.accordion` | 47-82 | 19 / 32 | 0.1 / 3 / 3 | 8.3 / 13 | 0.1 / 0.3 | 25 → 8 (10) | 0 |
| `strings.section` | 36-86 | 3 / 10 | 0.1 / 2 / 2 | 1.7 / 6 | 0.2 / 0.7 | 11 → 8 (9) | 0 |
| `strings.stabs` | 36-86 | 5 / 14 | 0.4 / 5 / 21 | 4.6 / 19 | 0.2 / 0.5 | 28 → 8 (9) | 0 |
| `strings.pizz` | 36-84 | 5 / 13 | 0.2 / 2 / 10 | 6.0 / 38 | 0.2 / 0.7 | 12 → 8 (9) | 0 |
| `strings.violin` | 55-93 | 6 / 20 | 0.1 / 7 / 7 | 6.4 / 24 | 0.2 / 0.8 | 9 → 8 (8) | 0 |
| `strings.violin_short` | 55-93 | 3 / 9 | 0.1 / 1 / 2 | 3.5 / 12 | 0.2 / 0.7 | 12 → 8 (8) | 0 |
| `guitar.nylon` | 40-84 | 4 / 18 | 0.0 / 1 / 1 | 1.9 / 13 | 0.0 / 0.2 | 8 → 8 (8) | 0 |
| `guitar.steel` | 40-84 | 2 / 7 | 0.0 / 0 / 0 | 4.6 / 13 | 0.1 / 0.4 | -3 → -3 (-1) | 0 |
| `guitar.electric` | 40-86 | 9 / 15 | 0.0 / 0 / 0 | 2.0 / 5 | 0.1 / 0.3 | 6 → 6 (8) | 0 |
| `guitar.muted` | 40-86 | 5 / 25 | 0.3 / 2 / 15 | 3.4 / 18 | 0.0 / 0.1 | 17 → 8 (8) | 0 |
| `zither.tranh` | 45-84 | 5 / 38 | 0.1 / 1 / 1 | 5.1 / 14 | 0.1 / 0.4 | 3 → 3 (8) | 0 |
| `zither.prime` | 67-96 | 26 / 46 | 0.0 / 3 / 3 | 3.4 / 8 | 0.0 / 0.1 | 1 → 1 (6) | 0 |
| `wind.flute` | 60-93 | 0 / 7 | 0.0 / 3 / 3 | 0.2 / 11 | 0.2 / 0.9 | 18 → 8 (8) | 0 |
| `wind.flute_short` | 67-96 | 3 / 22 | 0.5 / 9 / 16 | 3.4 / 19 | 0.1 / 0.6 | 33 → 8 (8) | 0 |
| `reed.oboe` | 58-86 | 2 / 4 | 0.1 / 1 / 3 | 0.7 / 2 | 0.3 / 0.9 | 10 → 8 (9) | 0 |
| `reed.chanter` | 65-81 | 39 / 62 | 0.0 / 1 / 1 | 1.9 / 9 | 0.1 / 0.4 | 8 → 8 (8) | 0 |
| `reed.sax` | 55-86 | 1 / 5 | 0.1 / 0 / 1 | 0.6 / 2 | 0.1 / 0.8 | 7 → 7 (9) | 0 |
| `fiddle.erhu` | 62-84 | 7 / 23 | 0.1 / 1 / 2 | 5.6 / 15 | 0.1 / 1.0 | 16 → 8 (10) | 0 |
| `fiddle.erhu_short` | 62-84 | 11 / 48 | 0.2 / 5 / 33 | 1.8 / 8 | 0.1 / 0.4 | 30 → 8 (9) | 0 |
| `brass.stabs` | 46-74 | 3 / 16 | 0.8 / 6 / 7 | 1.7 / 38 | 0.4 / 2.3 | 14 → 8 (14) | 0 |
| `choir.ah` | 47-80 | 12 / 21 | 3.8 / 16 / 30 | not read | 0.2 / 0.8 | 10 → 8 (8) | 0 |
| `mallet.marimba` | 41-96 | 2 / 4 | 0.0 / 1 / 2 | 1.4 / 16 | 0.2 / 0.9 | 1 → 1 (6) | 0 |
| `mallet.kalimba` | 57-83 | 20 / 42 | 0.0 / 19 / 19 | 14.0 / 46 | 0.1 / 0.8 | -1 → -1 (0) | 0 |
| `mallet.vibes` | 53-89 | 0 / 3 | 0.0 / 1 / 1 | 4.4 / 74 | 0.1 / 0.5 | 3 → 3 (7) | 0 |
| `bass.upright` | 26-60 | 8 / 26 | 0.2 / 1 / 1 | 5.2 / 50 | 0.1 / 0.5 | 1 → 1 (4) | 0 |
| `bass.finger` | 28-67 | 6 / 21 | 0.0 / 0 / 0 | 1.3 / 11 | 0.1 / 0.4 | 9 → 8 (8) | 0 |

- Held notes of 10 s: no click at any loop seam or release; level round the loop within -4.0 to +2.5 dB (string section and
  chanter move most). One small noise near 1 s in the solo violin's short-bow recording is in the file itself.
- Speed: a 2-minute part of 250 to 2000 notes renders in 0.6 to 1.0 s (measured before the pack split; same code path).
- Dense parts go over full scale (muted guitar chords peaked at 2.6): float, the renderer's balance and limiter must bring
  them down.

## Missing: no free note-by-note recording found
Searched GitHub, Hugging Face, and (by web pages only) Freesound, FreePats, the sfzinstruments list and Zenodo; not exhaustive.
The synth builder makes these:

| Wanted | What stands in here meanwhile | As a made sound |
|---|---|---|
| **oud** | `guitar.nylon` low and picked | plucked string, fretless, double course |
| **qanun** | `zither.tranh`, `zither.prime` | bright triple-string pluck with quick repeats |
| **buzuq, saz** | `guitar.steel` | thin buzzy long-neck pluck |
| **mizmar, zurna** | `reed.chanter`, `reed.sax`, `reed.oboe` | piercing double reed (blown pipe) |
| **nay** | `wind.flute`, low and soft | breathy rim-blown pipe |
| tonewheel organ | `organ.pipe`, `organ.accordion` | drawbar organ and the house organ bass |
| held brass | `brass.stabs` (short only) | brass swells |

## For later: what Freesound would add
Not taken up: the lead allows no new hosts for now (1 January 2027). The synth builder makes oud, qanun, nay, buzuq and mizmar.
`cdn.freesound.org` serves preview files without a login (originals need one). Nothing below was downloaded or heard.

Page opened by me, linking to CC0 1.0 (`freesound.org/people/<user>/sounds|packs/<id>/`):

| Gives | User and id | What the page says | Checked |
|---|---|---|---|
| qanun | `barisbozkurt/sounds/211133` | every chromatic note, one MP3, 160 kbit/s mono; needs cutting into notes | that sound |
| bouzouki (near buzuq) | `JustMog/packs/31055` | open strings and octaves of G, D, A, E; pick and thumb at several strengths, WAV | sound 553595 |
| baglama / saz | `fcerim/packs/40093` | short-neck baglama notes, 2 s, 96 kbit/s MP3 | sound 719281 |

Reported by a research helper with licences as the pages state them; **not opened by me**, so check before use:
santoor `batchku/packs/581` (CC0, 15 pitches, mostly rolls), oud `hammondman/sounds/172682`, `172683`, `172684` (CC0, 3 notes
only), duduk `blood_of_a_pomegranate/sounds/479213` (CC0, 1 note), zurna `cdrk/sounds/18661` (CC BY 4.0, 4 short samples),
bansuri `sankalp/sounds/179694`-`179696` (CC BY 4.0, one note), accordion `Miles_Thompson/packs/31477` (CC0). No usable nay:
the CC0 ones are melodies, not notes.

The sampler reads one file per note; the qanun file needs a start and end per note, or cutting when it is fetched.

## Limits
- One or two layers and round robins, and some sets thinned to every third semitone, to keep the download small.
- Legato has no portamento: the new note takes over by a 60 ms cross-fade.
- A note on the very first instant cannot start early; its swell is cut short instead.
- `piano.house` is a Yamaha upright, brightened; there is no M1-style house piano among free recordings.
- The FM piano and the saxello are CC0 recordings of a hardware synth and an unusual sax; they are what their names say.
