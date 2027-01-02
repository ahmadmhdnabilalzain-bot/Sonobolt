# Producer: recorded instruments (`sounds_instruments.py`)

Implemented and measured. **Nobody has listened to any of it**: nothing here is accepted by ear.

## What it is
- `src/djai/lean/producer/sounds_instruments.py`: a small sampler of our own and a table of 32 instruments, registered as "notes"
  sounds. Per note: the nearest recording, shifted to the exact pitch (fractions of a semitone too), a velocity layer, round
  robin by the note's number, release fade, loops for bowed, blown and sung sounds, short legato on the one-voice instruments,
  and a recording that swells is cut in to where it is about half way up, so that it is on the beat and nothing sounds before
  (`attack` puts a swell back).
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
| `inst_choir` | 3 (175 downloaded, once) | `choir.ah` |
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
- **Late**: time after the written start until the note is within 12 dB of its loudest, at its written length.
- **Strikes**: the joined yardstick's reading, ms to half the peak. Nothing of any of these sounds before the written start.
- **Clicks**: the whole phrase with its legato; a 5 ms frame counts when its sharpest turn stands 4 times above its
  neighbours', away from the written starts. Ends and beginnings are silent.

| Sound | Range (MIDI) | Recordings off their named note: median / worst (c) | Rendered pitch by overtones: median / 95% / worst (c) | by autocorrelation: median / 95% (c) | Loudness note to note: sd / spread (dB) | Late: median (95%) ms | Strikes, joined yardstick (ms) | Clicks |
|---|---|---|---|---|---|---|---|---|
| `piano.house` | 33-96 | 3 / 12 | 0.1 / 1 / 1 | 5.1 / 14 | 0.4 / 1.7 | -1 (2) | 4.6 | 0 |
| `piano.grand` | 24-103 | 6 / 38 | 0.0 / 0 / 0 | 6.5 / 25 | 0.3 / 1.2 | 0 (3) | 4.3 | 0 |
| `epiano.rhodes` | 31-94 | 4 / 16 | 0.0 / 0 / 0 | 0.1 / 1 | 0.2 / 1.3 | -3 (2) | 1.2 | 0 |
| `epiano.wurli` | 36-90 | 3 / 9 | 0.0 / 0 / 1 | 0.2 / 1 | 0.1 / 0.4 | -2 (2) | 2.1 | 0 |
| `epiano.fm` | 31-91 | 1 / 3 | 0.0 / 1 / 1 | 1.2 / 3 | 0.1 / 0.3 | -3 (-2) | 0.8 | 0 |
| `organ.pipe` | 36-84 | 2 / 12 | 0.1 / 12 / 12 | 0.5 / 10 | 0.2 / 0.5 | 2 (8) | 5.9 | 0 |
| `organ.accordion` | 47-82 | 17 / 34 | 0.0 / 1 / 2 | 8.6 / 12 | 0.1 / 0.3 | 1 (3) | 6.0 | 0 |
| `strings.section` | 36-86 | 3 / 14 | 0.1 / 1 / 1 | 2.1 / 6 | 0.1 / 0.5 | 2 (5) | 5.4 | 0 |
| `strings.stabs` | 36-86 | 5 / 16 | 0.2 / 1 / 1 | 4.1 / 18 | 0.2 / 0.5 | -1 (1) | 2.2 | 0 |
| `strings.pizz` | 36-84 | 3 / 13 | 0.1 / 1 / 2 | 8.4 / 26 | 0.2 / 0.7 | 0 (2) | 4.8 | 0 |
| `strings.violin` | 55-93 | 6 / 20 | 0.1 / 2 / 2 | 3.9 / 23 | 0.2 / 0.8 | 1 (4) | 6.0 | 0 |
| `strings.violin_short` | 55-93 | 3 / 9 | 0.0 / 0 / 15 | 2.6 / 13 | 0.2 / 0.6 | -1 (0) | 3.7 | 0 |
| `guitar.nylon` | 40-84 | 4 / 18 | 0.0 / 0 / 0 | 1.9 / 12 | 0.0 / 0.2 | 1 (2) | 5.9 | 0 |
| `guitar.steel` | 40-84 | 2 / 7 | 0.0 / 0 / 0 | 4.6 / 13 | 0.1 / 0.4 | -3 (-1) | 0.7 | 0 |
| `guitar.electric` | 40-86 | 9 / 15 | 0.0 / 0 / 0 | 1.9 / 5 | 0.1 / 0.3 | 2 (3) | 6.4 | 0 |
| `guitar.muted` | 40-86 | 5 / 25 | 0.0 / 0 / 0 | 3.4 / 19 | 0.0 / 0.1 | 2 (2) | 6.0 | 0 |
| `zither.tranh` | 45-84 | 5 / 38 | 0.1 / 1 / 1 | 4.7 / 14 | 0.1 / 0.4 | 0 (2) | 5.0 | 0 |
| `zither.prime` | 67-96 | 26 / 46 | 0.0 / 3 / 3 | 3.4 / 8 | 0.0 / 0.1 | 0 (2) | 3.8 | 0 |
| `wind.flute` | 60-93 | 0 / 4 | 0.0 / 1 / 1 | 0.3 / 7 | 0.2 / 0.9 | 1 (5) | 5.9 | 0 |
| `wind.flute_short` | 67-96 | 5 / 22 | 0.1 / 5 / 11 | 6.1 / 26 | 0.2 / 0.6 | -1 (3) | 3.2 | 0 |
| `reed.oboe` | 58-86 | 2 / 4 | 0.1 / 0 / 3 | 0.9 / 4 | 0.3 / 1.0 | 2 (3) | 6.3 | 0 |
| `reed.chanter` | 65-81 | 39 / 62 | 0.0 / 1 / 1 | 1.8 / 9 | 0.1 / 0.4 | 1 (2) | 5.9 | 0 |
| `reed.sax` | 55-86 | 1 / 5 | 0.1 / 0 / 1 | 0.7 / 2 | 0.1 / 0.8 | 1 (2) | 6.2 | 0 |
| `fiddle.erhu` | 62-84 | 7 / 25 | 0.0 / 0 / 1 | 5.7 / 15 | 0.1 / 0.9 | 2 (9) | 5.9 | 0 |
| `fiddle.erhu_short` | 62-84 | 11 / 42 | 0.0 / 0 / 0 | 1.8 / 11 | 0.1 / 0.4 | -1 (1) | 3.1 | 0 |
| `brass.stabs` | 46-74 | 4 / 16 | 0.6 / 4 / 6 | 2.1 / 33 | 0.3 / 1.6 | -1 (2) | 5.9 | 0 |
| `choir.ah` | 50-59 | 12 / 14 | 4.4 / 10 / 10 | not read | 0.3 / 1.5 | 4 (5) | 6.1 | 0 |
| `mallet.marimba` | 41-96 | 2 / 4 | 0.0 / 1 / 2 | 1.3 / 16 | 0.2 / 0.9 | 0 (3) | 5.7 | 0 |
| `mallet.kalimba` | 57-83 | 20 / 42 | 0.0 / 19 / 19 | 14.0 / 46 | 0.1 / 0.8 | -1 (0) | 2.9 | 0 |
| `mallet.vibes` | 53-89 | 0 / 3 | 0.0 / 1 / 1 | 4.3 / 73 | 0.1 / 0.5 | 1 (3) | 5.8 | 0 |
| `bass.upright` | 26-60 | 8 / 26 | 0.2 / 1 / 1 | 4.5 / 46 | 0.1 / 0.5 | 0 (2) | 6.3 | 0 |
| `bass.finger` | 28-67 | 6 / 21 | 0.0 / 0 / 0 | 1.3 / 10 | 0.1 / 0.4 | 2 (3) | 5.9 | 0 |
- Held notes of 10 s: no click at any loop seam or release; level round the loop within -4.0 to +2.5 dB (string section and
  chanter move most). One small noise near 1 s in the solo violin's short-bow recording is in the file itself.
- Speed: a 2-minute part of 250 to 2000 notes renders in 0.6 to 1.0 s (measured before the pack split; same code path).
- Dense parts go over full scale (muted guitar chords peaked at 2.6): float, the renderer's balance and limiter must bring
  them down.

## The choir (measured again, 1 January, after the joined yardstick disagreed)
**Two recordings of forty are left, D3 to B3 (MIDI 50 to 59).** The joined yardstick read `choir.ah` 48 cents flat at one note
where my phrase test had said 3.8 cents on average. Read note by note over the old range of 47 to 80, by each of the first four
overtones, at the start and round the loop: the overtones of one note stand up to 70 cents apart, because several singers at
different pitches lead different overtones. The mean over the voices was more than 10 cents off on 11 of 34 notes at the start
(worst 29): my 3.8 was a median over one phrase and hid them. The yardstick reads the strongest voice, not the mean; its value
jumps by up to 64 cents on such a recording, but it was right that notes were off.

Now, on every note from 50 to 59, by both readings, at the start (0.06-1 s), the middle (1-3 s) and in the loop (5.5-8.5 s):
the mean of the voices within 6 cents, the strongest voice within 8. The other 38 recordings had more than 10 cents between
the two readings or off the note somewhere. A choir over a wider range needs another source, or a made one.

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
| choir above B3 or below D3 | `choir.ah` in D3-B3 only | a formant choir |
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
- `piano.house` is a Yamaha upright, brightened; there is no M1-style house piano among free recordings.
- The FM piano and the saxello are CC0 recordings of a hardware synth and an unusual sax; they are what their names say.

## Real oriental and African recordings (first batch, 1 January 2027)

Implemented and measured; **nobody has heard them**. Recordings are fetched, never in Git.

| Sound | Recording | Licence and where its words were read (1 January 2027) | Notes in the set | Open points |
|---|---|---|---|---|
| `zither.qanun` | Barış Bozkurt's qanun, cut by FUNtasia Audio ([release](https://github.com/funtasiaaudio/Luciela-Qanun/releases/tag/v1.0.0)) | CC0 1.0: the release's `CREDITS.txt`; the [recording's own page](https://freesound.org/people/barisbozkurt/sounds/211133/) linked CC0 1.0 | 36, every semitone 53–88, one strength | roll is computer-timed real plucks; only the needed part of the 401 MB archive is fetched; 5 takes trimmed where they sound twice |
| `lute.sitar`, `lute.sitar_slide` | [Discord SFZ GM Bank](https://github.com/sfzinstruments/Discord-SFZ-GM-Bank) @7a9c478, sitar | its `readme.md`: "Sitar samples and SFZ contributed by Dr. Narayan Bhagawan Raikar with CC0 license." | 26 plain (36–79), 19 slides (48–79) | **origin doubtful**: most notes sit within 1 c of equal temperament, and nobody says how they were recorded. Owner's ear decides |
| `wind.bamboo` | [NeoSoundFonts SP-Bamboo-Flute](https://github.com/NeoSoundFonts/SP-Bamboo-Flute) @bffe30a | `LICENSE`: CC0 1.0 Universal; README: "recorded by Simone Piervergili" | 12 (72–90), one strength | higher than a bansuri; README says some notes are distorted; its two trills are not used yet |
| `mallet.balafon`, `mallet.balafon_muted` | [Hugo Kant's balafon](https://hugokant.com/samples/balafon) | the maker's page: "v1.0 - CC BY 3.0" (needs its credit line) | 22 pitches (MIDI 58–94), 4 strengths, 3 takes; damped strokes, 1 take | peaks reach +9 dBFS before the mix |

Measured by the written 8-bar phrase (rast, two quarter tones, low/middle/high, two velocities): pitch worst 5 c or less by
overtones (balafon by fundamental), loudness sd 0.4 dB or less, strike 3 ms or less after the written start, no clicks. That
says nothing about how real or good they sound.

What the sampler gained for them: a repeated note goes round its neighbours' recordings (`borrow`), soft notes are duller
where there is one strength only (`touch`), `tremolo` strikes a long note again and again (qanun, sitar), a take that sounds
twice is cut (`once`), bars are tuned by their fundamental (`bars`). `packs.py` can take one recording out of a Fantasia
instrument file (`zip!file.fmsi!name.wav`). The four new packs are in `CORE_PACKS` (about 437 MB now). Of an archive over 64 MB only the members asked for are fetched.

Refused: OUD LAB (GeorgeNaser/OUD-LAB): "Extract the samples for redistribution or use in another sampler or instrument" is
forbidden. Not used: SP-Kora (CC0, but 7 files of 1 s or less).

### What the hosts opened later on 1 January 2027 gave

- `hugokant.com`: used (the balafon above).
- `zenodo.org`: answers, with rate limits. No oud, ney or zurna audio with a usable licence was found there.
- `remix.berklee.edu`: the [collection page](https://remix.berklee.edu/bisa/) says "These sounds are accessible for all under a
  CC BY License" and links CC BY 4.0, but its file downloads answer with a Cloudflare "are you human" check (403). Not got
  round. Nothing from it is used.
- `freesound.org`: its search answers 403 to this machine and its `robots.txt` shuts `ClaudeBot` out of the whole site, so
  nothing is fetched from it.

**Closed (DJAI-715):** the owner does not download recordings file by file, and buying or commissioning is not on the table.
What only those two sites had is **missing**: oud, riq, zurna, harmonium, Persian tar. Where an oud is wanted the producer
uses a recording under its own name (`guitar.nylon`, `zither.qanun`, `lute.sitar`), never as an oud; for a riq,
`hit.tambourine` is a tambourine.

No free recording found: oud, ney, mizmar or zurna, buzuq, santur, rababa, bansuri, harmonium, riq, mirwas, tabl, talking
drum, kora, tres.

### Played by hand, softer, and heard by the machine listener (1 January 2027)

The oriental instruments are now played unevenly (timing, strength, a few cents) with grace notes and rolls (plucked), scoops
and falls (flute), set by `ornament`; their usual tone is softer (`bright` down 3 to 5 dB). The qanun no longer borrows
neighbouring notes: with borrowing Qwen heard a banjo, without it a zither.

Test: the song's own instrumental figure (`Material.figure`, store song 66, 1 bar looped 8 times, 125 BPM, with its quarter
tones), asked openly and then in pairs against a computer-made sound of the same notes, both orders. Listener
`qwen3.8-omni-flash`, about US$0.14 in all (token counts at the adapter's prices, not a bill). It is a weak listener
(DJAI-682): these are leads, not verdicts, and no person has judged the sounds.

| Sound | Named, alone / in a beat | Pair: "more like a real instrument" | Reading |
|---|---|---|---|
| `zither.qanun` (final setting) | koto; its second half alone: banjo / (beat, earlier setting: synthesizer) | real, in both orders | **borderline: goes back** |
| `lute.sitar` | sitar / sitar | real, in both orders | named right twice |
| `wind.bamboo` | flute / flute | "second" both times | named right; the pair says nothing |
| `mallet.balafon` | xylophone / xylophone | "second" both times | its family only; the pair says nothing |

Limits of the qanun naming: Qwen also calls the untouched qanun recordings "guzheng" and "koto", never "qanun", and calls them
a "synthesizer" once a beat is under them. So a zither name is the best it can give, and its in-beat naming of a qanun tells
nothing.

### Row 20 of the board: under the recorded hook, and what is real

Implemented and measured; nobody has heard it.

- **`{"under": "melody", "song": [a, b], "from": x, "to": y}`** on a track with a sound (`doubling.py`): the sound plays on the
  strokes of the song's own instrumental part, at their places in the bar, and the renderer sets it 7.5 dB under the take of
  that part (`level` comes on top). Never under the singer (refused by the score check). Where a stroke lies in the song's
  figure (`Material.figure`) it takes that figure's agreed pitch, quarter tone included; elsewhere it is read on its own and
  folded to the figure's register. Song 66, bars 41 to 56: 143 strokes, 93 of them with a figure pitch.
- **Played by hand**: uneven strikes, grace notes, rolls, short trills, slides from the note before, scoops and falls; plucked
  strings ring on (qanun 1.8 s, sitar 1.5 s after the key).
- **Honest names**: no sound's words say it is, or is near, another instrument. The producer's brief ends the sound list with
  which instrument fits which song and what is missing (`sounds_instruments.GUIDE`).

| Oriental instrument | Real recording (set, licence) |
|---|---|
| qanun | `zither.qanun`: Barış Bozkurt, CC0 |
| sitar | `lute.sitar`, `lute.sitar_slide`: Discord SFZ GM Bank, CC0; origin unproven |
| balafon | `mallet.balafon`: Hugo Kant, CC BY 3.0 |
| darbuka | `hit.darbuka_*`: FreePats and VCSL, CC0 |
| frame drum | `hit.frame_*`: VCSL, CC0 (not recorded as a daff) |
| tabla | `hit.tabla_*`: Sonic Pi, CC0 on its word only |
| oud, ney, mizmar or zurna, buzuq, santur, rababa, bansuri, harmonium, riq, mirwas, tabl, dhol, talking drum, kora, tres | **missing** |

Made imitations carry some of the missing names (the synth builder's to rename), and the racks `rack.oud_soft`,
`rack.ney_over_pad` and `rack.qanun_spark` do too (their builder's).
Other recorded zithers and reeds are called by their own names: `zither.tranh` (Vietnamese dan tranh), `zither.prime`
(Hungarian prime zither), `fiddle.erhu` (erhu), `reed.chanter` (bagpipe), `wind.bamboo` (a bamboo flute).


### Which instrument for the song's own tune (row 12, `instrument_fit.best`)

At most three recorded instruments, or none: from the instrumental figure (`Material.figure`), its quarter tones or maqam,
range, speed, and what the original is heard to play. Each comes with the play that puts it under the recording
(`{"under": "melody"}`), no ornament or looseness added, and the share of ornaments that would suit it alone. No figure on an
instrument, or only a sung line, gives nothing. The points are our judgement, not measured.

The qanun's notes were measured against the raw recordings (song 66's figure): same decay to 200 ms; 300 to 400 ms after the
strike they were 1.9 dB lower because the key-off fade damped them, now 1.2 dB with the longest ring (3 s). The two halves of
the riff measure alike (decay within 0.4 dB, brightness 1991 and 1999 Hz), so the listener's "banjo" on the second half is
not in the notes.

In a full beat (kick, clap, hats, sub; house style) the usual strip of a lead (EQ, saturation) moves no band of the qanun by
more than 2 dB, and the renderer finds it not masked (no range where the rest is 12 dB louder in every band it lives in). Nothing
was changed there. The listener also calls the untouched recordings a "synthesizer" under a beat.

### Songs 66, 99 and 100: the instrument offered, and the drop's level (1 January 2027)

`instrument_fit.best`: song 66 gets `zither.qanun`, then `strings.violin`, then `strings.violin_short`, all in the song's own
octave (its figure has quarter tones; the reader marks it "unsure"). Songs 99 and 100 get **nothing**: the only figure that
returns is in the bass, so the recorded tune stands alone.

Share of each part in what lies over 150 Hz, first drop of the demo builder's full beat (house), with the recorded melody part
leading. Not a real remix score, and no person has heard it.

| Song | Music at tune level +0 / +2 / +4 / +6 dB | Voice, drums, bass at +4 |
|---|---|---|
| 66 (qanun under) | -5.4 / -4.5 / -3.5 / -2.6 | -5.6, -6.0, -15.9 |
| 99 | -5.3 / -4.3 / -3.4 / -2.5 | -6.0, -5.6, -16.4 |
| 100 | -5.3 / -4.3 / -3.3 / -2.5 | -5.9, -6.0, -15.8 |

The released remix of song 66 has music -3.7, drums -6.8, voice -9.9, bass -9.7 (the lead's split). So a tune that leads a drop
wants about +4 on its track (or the house lead balance raised: production's table). The bass over 150 Hz is about 6 dB short in
all three.

## The second way: the sung hook on a real instrument (1 January 2027, on train 2)

For a song whose instrument has no figure (99, 100). The hook is the 4-bar sung loop the material marks, never the whole line
(DJAI-702). `instrument_fit.sung(material)` gives candidates and refusals with reasons; `lead` plays it in bars where no voice
is taken; `gaps` puts its notes only where the taken voice is silent (a sixteenth of air each side); `approaches` reads where
the singer comes into a note from another pitch, and only there is a grace note written. No ornament is added. Implemented and
measured; **nobody has heard it**, and the points say nothing about taste.

Songs 99 and 100 (shortest notes 81 and 123 ms at the tenth percentile), the same list for both:

| Candidate (points) | Octave | Speaks in (ms), 99 / 100 | Its recordings allow |
|---|---|---|---|
| `zither.qanun` (3.0) | +1 | 8 / 11 | grace notes, rolls, slides |
| `strings.violin` (2.5) | +1 | 20 / 18 | grace notes, smooth joins, held |
| `strings.violin_short` (2.0) | +1 | 9 / 8 | grace notes |
| `organ.accordion` (1.5) | 0 | 17 / 23 | grace notes, held |
| `wind.bamboo` (1.0) | +2 | 9 / 9 | grace notes, scoops, falls |
| `zither.tranh` (1.0) | 0 | 12 / 5 | grace notes |

Refused: `guitar.nylon`, `piano.house`, `mallet.marimba`, `mallet.balafon` (the hook has notes between semitones);
`fiddle.erhu` on 99 (speaks in 394 ms).

The singer comes into 9 of 27 notes (99) and 12 of 32 (100) from another pitch. A slide is written as a grace note: a score
note cannot yet glide.

Demo beat, drop without the singer, qanun leading with the hook, share of what lies over 150 Hz:

| Song | Lead at level +0 / +4 / +6 | All music at +0 / +4 / +6 | Verse: gap notes on top of the singer |
|---|---|---|---|
| 99 | -7.2 / -4.3 / -3.2 | -3.2 / -2.2 / -1.7 | 0 of 7 |
| 100 | -7.6 / -4.6 / -3.4 | -3.2 / -2.3 / -1.8 | 0 of 44 |

### Wired in, the lead against the drums, and how much was recorded (1 January 2027)

- A score plays it as `{"hook": "lead", "from", "to", "octave"}` or `{"hook": "gaps", "song": [a, b], "from", "to", "octave"}`;
  the producer's brief lists the candidates and refusals only when the song's instrument has no figure
  (`instrument_fit.said`). `score.py`, `render_parts.py`, `checks.py` and `brief.py` were edited; `agent.py` was not.
- Each candidate's line now says its recordings: qanun 36 notes, violin 15, accordion 17, bamboo 12, tranh 16, all with
  **one loudness layer and one take**; only `strings.violin_short` has 2 layers and 2 takes. A repeated note takes another
  take or the neighbouring note's recording, strikes are at most 10 ms late, and the hook's beat notes are leant on.
- Lead against the drums above 150 Hz, demo beat, qanun at level +4: **-0.1 dB** on 99 and 100 (the rule asks 3 to 7 over).
  The drums there are 70 % kick, and 68 % of their power lies at 150 to 500 Hz, where the lead hardly plays; 2 to 5 kHz holds
  11 %, so cutting it changes nothing. Kick -6 dB at 150 to 500 Hz: +2.3 (99), +1.9 (100); -9 dB: +2.9, +2.6. Drum bus
  -4 dB: +3.9, +3.5. The drums are production's and the hits builder's; nothing was changed.

### Second strengths and takes (looked once, 1 January 2027)

| Instrument | Recorded now | Found | Made where not recorded |
|---|---|---|---|
| `strings.violin` | 15 notes, **2 strengths** (soft and loud added), 1 take | VSCO 2 CE, CC0, same commit; it also has a real tremolo set, not used yet | a repeated note from the neighbour's recording |
| `zither.tranh` | 16 notes, **3 strengths** (f and ff added), 1 take | VCSL, CC0, same commit; tremolo, vibrato and glissando sets not used yet | as above |
| `zither.qanun`, `lute.sitar` | 1 strength, 1 take | nothing further in the sources we may use | softer notes duller and up to 20 ms slower to speak, neighbour's recording on a repeat, timing within 10 ms, pitch within 4 cents |
| `organ.accordion`, `wind.bamboo` | 1 strength, 1 take | nothing further (the accordion has release noises; the flute two trills) | as above, without the pitch and timing differences on the accordion |

The usual fetch is now about 500 MB. Nothing of it has been heard.


## Recorded tremolo, and fetching by need (the lead's request, 1 January; train 3)

**Tremolo (implemented, measured; nobody has heard it).** The track value `tremolo_from` (seconds, 0 never) on
`strings.violin` and `zither.tranh`: a note that long or longer plays the recorded tremolo, looped, instead of one bow or
pluck. A beat is 60 / BPM, so ask for about a beat in a break or the last bars of a build. It is a recording, not
repeated strikes (a test fails if a made roll is used). Violin: VSCO 2 CE, solo violin tremolo, CC0. Tranh: VCSL dan
tranh tremolo, CC0. The violin takes open with a bow accent: the first 0.5 s is left out and the note is levelled by
what follows. Measured by rendering every recorded note for 3 s at two velocities against the plain note:
pitch within 0.3 cent; median level difference +1.0 to +1.4 dB (violin) and -0.3 to +1.1 dB (tranh), single notes
-6 to +7 dB (violin) and -3 to +3 dB (tranh). The measurement does not say whether it sounds like good playing.

**Fetch by need (implemented, tested).** `tools/ops/setup_env.sh` turns it on by default: it writes the file
`fetch-by-need` in the sounds folder, and no longer fetches the instrument packs (`CORE_PACKS`). An instrument is
fetched when something first plays it: a render fetches everything its score names before it starts (a tremolo set
only when a track asks for it), and a choice or measurement that plays one instrument fetches that one. Every file is
checked by its SHA-256. A pack that cannot be fetched stops the render with the pack's name; no made sound takes its
place. `DJAI_PRODUCER_FETCH=all` (or any value but `need`) turns it off, `need` turns it on without the file.
`DJAI_PRODUCER_PACKS=core` now means the drum hits only: drums and the other builders' recorded sounds are still
fetched in advance, as by need covers the instruments of `sounds_instruments` alone. Checked once for real here: an
empty folder, a score naming wind.bamboo and organ.accordion, 29 files and 6.4 MB in about 1 s, nothing on the second
call. Not run as a whole set-up on a fresh server.

MB downloaded per instrument (from the manifests; muted or slide versions share files with their parent):

| instrument | MB | instrument | MB | instrument | MB |
|---|---|---|---|---|---|
| strings.section | 104 | piano.grand | 94 | piano.house | 84 |
| strings.violin | 74 (+34 tremolo) | guitar.steel | 56 | mallet.balafon | 54 |
| strings.stabs | 46 | epiano.fm | 45 | organ.pipe | 45 |
| strings.pizz | 44 | mallet.vibes | 42 | bass.finger | 40 |
| reed.oboe | 35 | zither.tranh | 34 (+25 tremolo) | zither.prime | 33 |
| mallet.marimba | 32 | bass.upright | 29 | fiddle.erhu | 28 |
| wind.flute | 26 | epiano.rhodes | 24 | reed.sax | 24 |
| guitar.electric | 22 | zither.qanun | 21 | mallet.kalimba | 21 |
| brass.stabs | 17 | reed.chanter | 15 | strings.violin_short | 13 |
| mallet.balafon_muted | 12 | fiddle.erhu_short | 10 | lute.sitar | 8 |
| guitar.muted | 7 | wind.flute_short | 7 | guitar.nylon | 5 |
| organ.accordion | 4 | wind.bamboo | 3 | choir.ah | 3 |
| epiano.wurli | 2 | lute.sitar_slide | 2 | all of them together | 1164 |

`packs fetch` with no names still takes the whole of `CORE_PACKS` (498 MB, no tremolo), for a machine that wants it all at once.

## Lead against drums with the hits builder's new kicks (1 January 2027; measured, nobody has heard it)

First drop of the demo builder's beat with the kit kick the chooser picks (house and club), lead at track level +4,
this branch with and without the hits builder's commit acec47b7. Lead minus drums, dB, house / club kick:

| Song | Lead | Over 150 Hz, before -> after | Over 500 Hz, after | Over 500 Hz with the under instrument |
|---|---|---|---|---|
| 66 | recorded take | +0.6 / +0.0 -> +1.2 / +0.7 | +3.6 / +3.5 | +4.1 / +3.9 |
| 99 | recorded take | +0.9 / +0.3 -> +1.4 / +0.9 | +2.7 / +2.6 | +3.6 / +3.5 |
| 100 | sung hook on zither.qanun | -0.6 / -1.2 -> -0.0 / -0.5 | +4.3 / +4.2 | none |

Read from 150 Hz, all six miss 3 dB; the kick is 66 to 72 % of the drum power there. **Since then** (the hits
builder's report): the lead has taken the low-middle cut out (`dip_db` 0, d4a79653) and reads the rule from 500 Hz,
at least 3 dB. The current kicks are therefore the "before" ones, whose from-500 figures are 66 +3.6 / +3.4,
99 +2.6 / +2.6, 100 +4.3 / +4.2, and with the under instrument 66 +4.1 / +3.9, 99 +3.6 / +3.5. Measured without the
later change of the kick's chord note. The figures say nothing about how it sounds.

## The lead share as ruled (1 January 2027; implemented and tested; nobody has listened)

Read above 500 Hz: at least 3 dB over the drums, else a fault; over 10 dB only a remark, and the engineer's loop moves
nothing for it; no part louder than the leader. One number, `standards.LEAD_OVER_HZ`, used by the standards, the checks
and the gate. What counts as the lead (`standards.lead_role`): a track with role lead; a take of the song's melody or
music with no role; an instrument that plays the song's own tune (`under`, `hook` or `tune`), whatever its sound's
role; a pad or chord sound in no other way, bass and drums never. The gate reads split stems and cannot tell an
instrument from a pad inside "melody". By this reading the table above says: 66 and 100 pass, 99 passes with its
under instrument counted. Lead levels stay at +4. The reading leaves out the kick's body, and the 3 and 10 dB are the
lead's ruling, not measurements of releases.


## `lead_level`: what to do about a drop's lead (1 January 2027; implemented and tested; nobody has listened)

`producer/lead_level.py`. Called by craft's `draft` and production's engineer: `for_render(score, rendered, material)`
gives one answer per drop; `apply(score, answer)` writes it. Read above 500 Hz; acts only under 3 dB, aims 3.5 so that
the rendered file lands over 3. Order, as the lead set it:

1. up to 2 dB out of the drums and chords where they cover the lead at its strongest band between 1 and 4 kHz;
2. a thin lead (less than a quarter of its power above 500 Hz: this page's reading of "thin") gets a second instrument;
3. the lead comes up, at most 4 dB on top of the level the score has (counted in the drop's level move);
4. where that is not enough, the second instrument.

The second instrument is a track of its own ("lead double ..."), in the drop only; 1.5 to 5 dB; rendered alone and
measured before it is offered. It is chosen by what suits the song first (one the score already plays and the chooser
offers, then `instrument_fit`'s order; Arabic words, a maqam or quarter tones make the chooser ask for the song's own
family), and then the first of up to three that gets the drop over 3. Nothing is raised or added where the singer sings
(the voice within 12 dB of the lead). A drop the singer leads is left alone. Still under 3: `fault` true.

The limiter is judged after (the lead's decision): `settle(score, rendered, material)` writes the answers, renders again
and keeps the change when the limiter takes no more than before or no more than 5.0 dB, whichever is larger; else it is
undone and the answer says why (at the cap before: lower the drum peaks, then run it again). Order for the caller: drum
peaks, then the lead, then loudness. Not in it yet: a made (synth) second sound; the synth builder's table was asked
for. The 12 dB and the quarter are choices, not measurements.

Proof with real renders, lead over drums from 500 Hz in the drops the lead track leads, before -> rendered after:

| Song, score | Lead over drums, dB | Limiter, dB | Second instrument |
|---|---|---|---|
| 66, hand-written tool score | -3.6 / -3.7 -> +4.2 / +4.2 | 1.02 -> 0.59 | guitar.nylon |
| 99, craft's draft | -2.6 / -2.7 -> +3.8 / +3.9 | 4.62 -> 4.54 | zither.qanun |
| 100, craft's draft | -0.2 / -0.2 -> +3.5 / +3.5 | 5.01 -> 4.95 | none needed |

The song folders used here hold no words, so the Arabic reading did not take part; with words, 66's chooser puts
zither.qanun first (checked with a made word).

## `lead_level` with the band double, step by step (2 January 2027; real renders, nobody has listened)

The order is now: level (cuts, then the raise); the synth builder's band double where a recorded take leads
(`doubling.band`, its level and pad unchanged, in the drop only); a partner instrument only where no take leads, or the
take's notes are sure and that was not enough. A thin lead gets the second layer first. All three songs' takes are
"unsure", so no partner played.

Lead over drums from 500 Hz in the drops the take leads (dB), the master's limiter (dB), and the drops' tone (third
octaves outside what released recordings hold, dB summed per drop, averaged over the four drops; lower is nearer):

| Song | As written | After level | After band double |
|---|---|---|---|
| 66 (hand-written tool score) | -3.6 / -3.7, limiter 1.18, tone 4.7 | +0.6 / +0.6, 0.54, 2.1 | +3.2 / +3.1, 0.35, 1.9 |
| 99 (craft's draft) | -2.6 / -2.7, limiter 4.76, tone 12.4 | +1.6 / +1.6, 4.21, 5.8 | +5.1 / +5.0, 4.96, 2.7 |
| 100 (craft's draft) | -0.2 / -0.2, limiter 5.01, tone 13.3 | +3.6 / +3.5, 4.95, 7.8 | not needed |

The tone figure in that table is this page's own sum. The synth builder's is the gate's `third_octaves` (dB outside the
releases' 10th to 90th percentile, all bands summed, limit 35) with `tone_slope`; on the same mixes, as written ->
after level -> after band double:

| Song | third_octaves (limit 35) | tone_slope, dB an octave |
|---|---|---|
| 66 | 35.2 (fault) -> 25.4 -> 18.5 | -1.96 -> -1.93 -> -1.66 |
| 99 | 50.1 (fault) -> 32.6 -> 25.3 | -2.67 (fault) -> -2.18 -> -1.88 |
| 100 | 39.8 (fault) -> 32.0 (level alone) | -2.25 -> -2.18 |

Since then (f3f4672c): a take that crosses the drop's edge is clipped to the drop (the synth builder found this by
reading; none of the three songs' drops had one measured here), and the synth builder's made doubles
(`doubling.made`) are tried as partners, first where every lead is a made sound.

**With words read** (local Whisper on copies of the three folders; no word leaves the machine): all three are heard as
Arabic. The chooser then puts zither.qanun first for 66 and 99, and offers nothing for 100, whose figure is in the bass.
Without words 66 was given guitar.nylon. A run should say "no words read: language not known" when there are none; that
is the start check's, not built here.

## `lead_level` on the other styles' drafts (2 January 2027; real renders, nobody has listened)

Newest full version of each builder's draft (the public copies with notes counted instead of written were replaced by
the version before, from the history, for measuring only), song folders with words heard.

| Draft | What `lead_level` did | third_octaves (limit 35) |
|---|---|---|
| house 99 | lead already +7.4 dB: nothing | 3.8 |
| house 100 | cuts on clap and piano, +2.8 -> +3.2 dB (predicted); kept | 8.3 -> 8.4 |
| Afro house 66 | singer leads: left alone | 6.8 |
| Afro house 100 | singer leads: left alone | 33.8 |
| amapiano 100 | singer leads: left alone | 42.2 (fault; not the lead's) |
| future rave 66 | lead +17 to +19 dB over the drums: a remark only | 15.8 |
| future rave 99 | lead +17 to +19 dB over the drums: a remark only | 12.8 |
| reggaeton 44 | -6.2 dB; cuts, lead +4, made partner synth.pluck_bright: +1.2 dB, open fault; kept | 26.6 -> 19.4 |

Drop edges on 66: the band double enters at full level on the first beat and ends with the drop; the pad's slow start
was the synth builder's and is mended there (attack 0.05 s).

## The lead's decisions of 2 January: both channels, loud leads down, another sound (nobody has listened)

**One reading.** `standards.part_power(x, rate)`: the power of a part over 500 Hz on both channels, (L² + R²) / 2,
never the mono sum. The checks' lead share, the gate's and `lead_level` call it; the desk's own figures are the
production builder's to switch. Read both ways, lead (or singer) over drums, dB:

| Passage | Both channels | Mono sum |
|---|---|---|
| released remix 1, drop: tune / voice (split parts on file) | +9.9 / +3.1 | +8.9 / +4.6 |
| released remix 2, drop: tune | +5.6 | +5.7 |
| our 66, drops the take leads / the singer leads | -0.2 / +3.6 | -3.8 / +3.9 |
| our 99, drops the take leads / the singer leads | -1.6 / +3.2 | -2.7 / +3.4 |

No limit was fitted from these (3 and 10 dB are the lead's rule), so none moves; readings move by up to 1.5 dB on the
released parts and 3.6 dB on a wide lead of ours. Of the seven released remixes only two have split parts on file; the
standards fitted on whole mixes already read both channels.

**A lead far over the drums** (above 10 dB) is brought down to 3.5, at most 12 dB, unless the style's rules say
`lead_alone = true` (added to `styles.RULES`). **A lead with notes that stays short** gets the lead sounds that would
reach 3 on its notes named, and takes the first; since the renderer evens each track's loudness, sounds are compared at
equal loudness. Reggaeton 44: no sound reaches 3 on that melody (the nearest, lead.flute, about -1.8 dB), so the made
partner is added: -5.3 -> +2.1 dB, still an open fault. Its drums stand heavy over any single sound on those notes.

### The same drafts again under these rules (2 January 2027; real renders, nobody has listened)

| Draft | Lead over drums, both channels | What `lead_level` did | third_octaves (limit 35) | limiter, dB |
|---|---|---|---|---|
| house 99 | +7.8 | nothing | 3.8 | 2.4 |
| house 100 | +4.8 / +4.9 | nothing (read on mono it stood at +2.8) | 8.3 | 3.8 |
| Afro house 66 / 100 | singer leads | left alone | 6.8 / 33.8 | 5.0 / 1.5 |
| amapiano 100 | singer leads | left alone | 31.1 | 0.5 |
| future rave 66 | +18 to +21 | lead down 12 dB: +6 to +9 | 15.8 -> 26.2 | 0.0 |
| future rave 99 | +18 to +21 | lead down 12 dB: +6 to +9 | 12.8 -> 31.1 | 0.0 |
| reggaeton 44 | -5.3 | cuts, lead +4, synth.pluck_bright beside it: +2.1, open fault | 26.6 -> 19.4 | 0.0 |

Bringing the future rave lead down costs tone: the drops lie further from the releases afterwards, still inside the
limit. The 12 dB is the most one answer takes.

## Reggaeton 44, future rave, and a sound per song (2 January 2027; measured, nobody has listened)

**Reggaeton 44.** The clap carries 66 % of the drop's drum power from 500 Hz to 4 kHz. With only the clap track 4.5 dB
lower, `lead_level` reaches +3.1 dB rendered (third_octaves 18.4, limit 35). Sent to the reggaeton builder.

**Future rave 66** (same band, parts before the master against their sum; released: the two split remixes):

| 500 Hz to 4 kHz against the whole | Released remixes | Our future rave drops |
|---|---|---|
| the tune / our lead | -11 | -4 (7 dB over) |
| drums | -22 to -23 | -27 to -28 (5 dB under) |

Both are off. Against the 243 releases, the lead alone lies above the 90th percentile of whole mixes, and the drums
there are only a kick and one snare. The lead down about 7 dB and claps or hats adding about 5 dB would give about
+8 dB over the drums; bringing the lead down 12 dB alone empties the band (the third_octaves rise noted above).

**A sound per song.** `lead_level` takes the synth builder's `tone_sets` choice first among made sounds (partners,
other sounds) and its pad for the band layer; recordings keep `instrument_fit`'s order, which now lets the song's
number choose among those within 1.5 points of the best (over songs 66, 99, 100, 41, 95, 123: three different first
recordings).

## `chord_body`: a chord part where a drop has a hole (2 January 2027; implemented and measured; nobody has listened)

`producer/chord_body.py`: `choose(score, material, drop, parts, mix=...)`, `for_render`, `apply`, `settle(score, rendered,
material)`. Call it after `lead_level` and before the loudness. `craft`'s draft calls it per drop (`like=` carries the first
drop's sound on).

* The hole: how far the third octaves 400 to 1000 Hz lie under the releases' 10th percentile, added up, read on the
  finished mix over the drop (the master moves this figure by several dB against the parts' plain sum). From 3 dB it is a hole.
* The part: the score's own chords on the style's own chord pattern ("off-beat stabs" in house), ducked as the style ducks
  chords. Quarter tones: root, fifth, octave only.
* The sound: a recording first (`BODIES`, per style), a made one only where no recording does the job; among those within
  1.5 dB of the best, the song's number picks. One sound per remix. All of a drop's candidates are heard in one render.
* The level: the least that closes the hole and brings `third_octaves` to 35 or under, kept 1 dB under what leads.
* Where somebody sings (the lead's rules of 2 January): cut above 1500 Hz, gives way to the voice by up to 12 dB, and only a
  level at which, in the finished balance, `voice_out.clarity` is at most 0.03 under what it is without the part (and not
  from 0.50 or over to under it), and the part is 4 dB under the singer at 300 to 4000 Hz in every sung bar (a bar within
  15 dB of his loudest). What is then left of the hole is a remark. A first version without this took song 66's clarity from
  0.80 to 0.59 while lying 4 to 6 dB under him: a level rule alone does not keep him heard.
* Estimates read before the master come out up to 0.04 kind (song 123's chopped drop lost 0.06 where 0.03 is allowed), so
  `for_render` then renders the drop with the part in, takes singer, part and rest as stems, and lowers the part until both
  bounds hold, or takes it out. The cost is one full render and three stems per drop with a part. The rows below other than
  song 123's were measured before this step and are within the bound without it.
* A drop that already has a struck chord part: that part is raised (at most 4 dB); a second one is added only if that is
  not enough. House: a drop the singer leads has the part even without a hole (house's rule).
* Clicks (the lead's rule): a chord's strike (notes within 30 ms) has no sample more than 12 dB over its own loudest 10 ms.
  Done in `sounds_instruments` for its chord instruments (the muted guitar's pick and the tres needed it); synth holds its
  made sounds to the same. A limit of "3 dB over the loudest note" was tried on paper and dropped: notes add 3 to 9 dB alone.
* Limits: the figures are about level, not whether the chords suit; tests are on made sound; `choose` fits on the mix with the
  gain the parts were given, so the master's later change shows only in the render after.

### Rows on real songs

First drop of chopped voice and first sung drop of a draft ("verses held back", the draft's chord tracks taken out), each
played as a short score of its own, `lead_level` first. Without the part -> with it. Clarity is `voice_out.clarity` on the
finished singer and rest.

| song, style | drop | clarity | `third_octaves` |
|---|---|---|---|
| 66 house | chopped / sung | 0.82->0.81 / 0.80->0.79 | 52.6->45.5 / 34.3->34.1 |
| 66 club | chopped / sung | 0.80->0.78 / 0.77->0.76 | 38.5->28.4 / 23.1->23.0 |
| 99 house | chopped / sung | 0.77->0.76 / 0.82->0.80 | 42.5->36.4 / 31.8->29.7 |
| 99 club | chopped / sung | 0.82->0.79 / 0.78->0.76 | 27.6->26.2 / 28.0->26.6 |
| 100 house | chopped / sung | 0.87->0.85 / 0.87->0.85 | 69.5->68.5 / 68.4->66.9 |
| 100 club | chopped / sung | 0.82->0.79 / 0.82->0.80 | 54.3->50.7 / 57.9->53.4 |
| 41 house | chopped / sung | 0.33->0.30 / 0.74->0.71 | 60.2->56.0 / 79.1->74.8 |
| 41 club | chopped / sung | 0.30->0.28 / 0.66->0.64 | 56.9->44.4 / 73.4->65.1 |
| 95 house | chopped / sung | 0.79->0.77 / 0.90->0.89 | 56.2->49.4 / 47.0->40.5 |
| 95 club | chopped / sung | 0.77->0.76 / 0.88->0.86 | 55.8->49.3 / 52.9->49.0 |
| 123 house | chopped / sung | 0.60->0.58 / 0.80->0.78 | 49.8->46.0 / 50.9->49.8 |
| 123 club | chopped / sung | 0.65->0.63 / 0.81->0.79 | 40.1->37.4 / 27.9->28.1 |
No row gained a gate fault. Where no part changed the figures much, the singer set the limit. Song 41's chopped drop is
under 0.50 without the part (with style-house). The test scripts lie outside the repository (they read private songs).
