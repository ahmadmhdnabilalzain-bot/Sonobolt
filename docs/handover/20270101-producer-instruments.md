# Producer: recorded instruments (`sounds_instruments.py`)

Implemented and measured. **Nobody has listened to any of it**: nothing here is accepted by ear.

## What it is
- `src/djai/lean/producer/sounds_instruments.py`: a small sampler of our own and a table of 31 instruments, registered as "notes"
  sounds. Per note: the nearest recording, shifted to the exact pitch (fractions of a semitone too), a velocity layer, round
  robin by the note's number, release fade, loops for bowed and blown sounds, short legato on the one-voice instruments.
- `pack_inst_*.json` (14 packs, pinned by SHA-256, read by the hits builder's `packs.py`). No audio in Git.
- Parameters of every instrument: `release` (s), `attack` (extra swell, s), `bright` (dB above 3 kHz).

Fetch (about 1.4 GB, once per machine; an instrument whose files are missing is left out of the manual):

    PYTHONPATH=src python -m djai.lean.producer.packs fetch inst_accordion inst_bagpipe inst_bbbass inst_blackgreen inst_classical \
      inst_erhu inst_meatbass inst_rhodes inst_salamander inst_shiny inst_vcsl inst_vsco inst_wurli inst_zither

## Licences
Read on 1 January 2027 from each repository's licence or readme file; the words are in each manifest (`evidence`) with a link
pinned to the commit. CC0: VCSL, VSCO 2 CE, the Karoryfer basses and guitars, erhu, Hungarian zither, FreePats guitar,
accordion and bagpipe. **CC-BY, credit must be shown** (`credits()` in `packs.py` writes it): Salamander Grand Piano by
Alexander Holm (3.0), jRhodes3d by Jeff Learman (4.0), Wurlitzer EP200 by Greg Sullivan (3.0). A reading of licence texts,
not legal advice.

Refused: OUD LAB (bans editing and redistributing the samples), Luciela-Qanun (no licence for the library), Florestan choir
soundfont (CC0 tag, origin unknown), NSynth (16 kHz mono), several Hugging Face sets without provenance.

## Measured
Container, 4 CPU cores, real recordings.

- **Before**: each recording against the note in its file name (top velocity layer, notes within the range), read by the
  sampler's tuner: the spacing of the strong overtones over the first 0.6 s.
- **After**: 14 notes over the range, every second one a quarter tone up, rendered and read by another method
  (autocorrelation). The two methods differ on short, ringing or stiff-stringed notes (the worst values). Read again by the
  tuner's own method the medians are 0.0 to 1.0 cents and the worst single note 8.4 cents; that only shows that the shifting
  is exact, not that the method is right. The 3-cent promise is tested on stand-ins; on real recordings it holds as a median
  for some instruments and not for others. Neither method says how it sounds.
- Names count octaves differently from set to set; this is corrected in the manifests (checked against the spectra).

| Sound | Range (MIDI) | Pack (licence) | Recordings off their named note, median / worst | Rendered off the asked pitch, median / worst |
|---|---|---|---|---|
| `piano.house` | 33-96 | vcsl CC0-1.0 | 2.6 / 12.3 c | 7.3 / 14.7 c |
| `piano.grand` | 24-103 | salamander CC-BY-3.0 | 6.3 / 37.9 c | 7.5 / 15.8 c |
| `epiano.rhodes` | 31-94 | rhodes CC-BY-4.0 | 4.1 / 16.1 c | 0.1 / 1.1 c |
| `epiano.wurli` | 36-90 | wurli CC-BY-3.0 | 2.6 / 9.4 c | 0.1 / 3.2 c |
| `epiano.fm` | 31-91 | vcsl CC0-1.0 | 1.1 / 3.1 c | 0.7 / 1.7 c |
| `organ.pipe` | 36-84 | vcsl CC0-1.0 | 2.1 / 4.8 c | 1.2 / 2.9 c |
| `organ.accordion` | 47-82 | accordion CC0-1.0 | 18.8 / 32.1 c | 7.9 / 12.1 c |
| `strings.section` | 36-86 | vsco CC0-1.0 | 2.8 / 9.9 c | 1.7 / 7.9 c |
| `strings.stabs` | 36-86 | vsco CC0-1.0 | 5.1 / 13.9 c | 5.4 / 15.2 c |
| `strings.pizz` | 36-84 | vsco CC0-1.0 | 4.8 / 12.9 c | 7.3 / 14.1 c |
| `strings.violin` | 55-93 | vsco CC0-1.0 | 5.7 / 19.6 c | 6.0 / 24.1 c |
| `strings.violin_short` | 55-93 | vsco CC0-1.0 | 3.1 / 9.3 c | 2.3 / 6.3 c |
| `guitar.nylon` | 40-84 | classical CC0-1.0 | 4.2 / 18.2 c | 1.9 / 11.7 c |
| `guitar.steel` | 40-84 | shiny CC0-1.0 | 2.1 / 7.1 c | 6.4 / 11.5 c |
| `guitar.electric` | 40-86 | blackgreen CC0-1.0 | 8.2 / 25.5 c | 1.0 / 4.7 c |
| `guitar.muted` | 40-86 | blackgreen CC0-1.0 | 5.4 / 24.6 c | 1.4 / 47.2 c |
| `zither.tranh` | 45-84 | vcsl CC0-1.0 | 4.8 / 38.1 c | 4.2 / 14.1 c |
| `zither.prime` | 67-96 | zither CC0-1.0 | 26.0 / 45.8 c | 5.1 / 8.7 c |
| `wind.flute` | 60-93 | vsco CC0-1.0 | 0.1 / 5.6 c | 0.3 / 2.8 c |
| `wind.flute_short` | 67-96 | vsco CC0-1.0 | 4.0 / 22.3 c | 4.0 / 24.1 c |
| `reed.oboe` | 58-86 | vsco CC0-1.0 | 1.9 / 3.9 c | 1.0 / 2.8 c |
| `reed.chanter` | 65-81 | bagpipe CC0-1.0 | 38.8 / 61.9 c | 2.0 / 5.8 c |
| `reed.sax` | 55-86 | vcsl CC0-1.0 | 1.2 / 5.1 c | 0.5 / 2.0 c |
| `fiddle.erhu` | 62-84 | erhu CC0-1.0 | 7.1 / 23.0 c | 4.1 / 25.2 c |
| `fiddle.erhu_short` | 62-84 | erhu CC0-1.0 | 11.3 / 48.2 c | 1.4 / 8.3 c |
| `brass.stabs` | 46-74 | vsco CC0-1.0 | 3.2 / 16.5 c | 2.5 / 10.5 c |
| `mallet.marimba` | 41-96 | vcsl CC0-1.0 | 1.5 / 4.3 c | 1.4 / 17.0 c |
| `mallet.kalimba` | 57-83 | vcsl CC0-1.0 | 19.9 / 42.4 c | 12.3 / 30.2 c |
| `mallet.vibes` | 53-89 | vcsl CC0-1.0 | 0.3 / 2.8 c | 4.7 / 73.6 c |
| `bass.upright` | 26-60 | meatbass CC0-1.0 | 8.5 / 25.6 c | 5.8 / 41.7 c |
| `bass.finger` | 28-67 | bbbass CC0-1.0 | 7.1 / 23.1 c | 3.1 / 7.7 c |

- Level: rendered notes within 0.0 to 2.0 dB (standard deviation) over each range, K-weighted loudest 400 ms; bowed and blown
  ones spread most because they swell.
- Clicks: held notes of 10 s and released notes, every instrument; a 5 ms frame counts when its sharpest turn stands 4 times
  above its neighbours'. Nothing at a loop seam or a release. What it flagged: pluck attacks (kalimba, upright bass) and one
  small noise that is in the solo violin's short-bow recording itself.
- Held level round the loop (1 to 10 s): within -4.1 to +2.5 dB; the string section and the chanter move most.
- Speed: a 2-minute part of 250 to 2000 notes renders in 0.6 to 1.0 s; under 0.6 GB memory in that run.
- Dense parts go over full scale (muted guitar chords peaked at 2.6): float, the renderer's balance and limiter must bring
  them down.
- Tests (`tests/test_lean_producer_instruments.py`, stand-in recordings with a known wrong pitch): pitch within 3 cents
  including quarter tones, the same score gives the same samples, held, looped, released and slurred notes do not click.

## Missing: no free note-by-note recording found
Searched GitHub, Hugging Face, and (by web pages only) Freesound, FreePats, the sfzinstruments list and Zenodo; not exhaustive.

| Wanted | What stands in here | For the synth builders |
|---|---|---|
| oud | `guitar.nylon` low and picked | a fretless double-course pluck |
| qanun | `zither.tranh`, `zither.prime` | a bright triple-string pluck with quick repeats |
| buzuq, saz | `guitar.steel` | a thin, buzzy long-neck pluck |
| mizmar, zurna | `reed.chanter`, `reed.sax`, `reed.oboe` | a piercing double reed |
| ney | `wind.flute`, played low and soft | a breathy rim-blown flute |
| choir "ah" | nothing | a formant choir |
| tonewheel organ | `organ.pipe`, `organ.accordion` | a drawbar organ and the house organ bass |
| held brass | `brass.stabs` (short only) | brass swells |

## To ask the lead for
1. **Host `cdn.freesound.org`** (preview files, no login). Three CC0 recordings would fill the Arabic gap; their pages were
   opened and link to CC0 1.0: kanun, every chromatic note in one MP3 (freesound.org/people/barisbozkurt/sounds/211133/);
   bouzouki, 64 files, 8 pitches, 4 strengths (freesound.org/people/JustMog/packs/31055/, one sound's page checked); baglama,
   30 notes (freesound.org/people/fcerim/packs/40093/, one sound's page checked). The originals need a Freesound login. The
   kanun file needs cutting into notes: a start and end per file key, which the sampler does not read yet.
2. **Choir from VocalSet** (CC BY 4.0, Hugging Face `ltuncay/earful-vocalset`): singers holding "a", inside tar files of several
   hundred MB. `packs.py` would need an optional byte range per file (an HTTP Range header); the dataset's manifest gives each
   file's offset and SHA-256.

## Limits
- Top layer and one or two round robins only for most sets, to keep the download small.
- Legato has no portamento: the new note takes over by a 60 ms cross-fade.
- `piano.house` is a Yamaha upright, brightened; there is no M1-style house piano among free recordings (a synth could make it).
- The FM piano and the saxello are CC0 uploads of a hardware synth and an unusual sax; they are what their names say.
