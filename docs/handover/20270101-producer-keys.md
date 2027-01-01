# Producer: the keys set (builder `style-house`, 1 January 2027)

**Files:** `producer/sounds_keys.py`, `producer/keys_judge.py`, `producer/pack_keys_grand.json`, `producer/pack_keys_tine.json`,
`tests/test_lean_producer_keys.py`. Branch `claude/producer-style-house-20270101`.
**State:** implemented and measured; **nobody has heard any of it**.

## Sounds so far
| sound | made from | what is added |
|---|---|---|
| `keys.grand` | Salamander grand (CC BY 3.0), 6 of its 16 touch layers, its key-release and pedal noises | finish chain |
| `keys.house_piano` | the same grand, hard layers only | bright, dense, dry; new overtones on top |
| `keys.tine` | jRhodes3d tine piano (CC BY), up to 5 layers | made width, new overtones from 900 Hz |
| `keys.lofi` | the tine, soft layers | wow, flutter, hiss under the notes, closed top, drive |
| `keys.felt` | the grand's two softest layers | low-pass at 2.6 kHz, a knock under each note, pedal noise, narrow |
| `keys.reed` | Wurlitzer EP200 (the instruments' `inst_wurli`, CC BY 3.0), 3 layers | 5.5 Hz tremolo, made width |
| `keys.clav` | made here: a struck and damped string with two pickups (Karplus-Strong) | drive, made width |
| `keys.drawbar` | made here: drawbar sines, contact click, quint ping | turning speaker, drive |
| `keys.organ_stab` | made here: a hollow drawbar setting with a fast fall | click, drive, made width |

Fetch once: `python -m djai.lean.producer.packs fetch keys_grand keys_tine inst_wurli` (228 MB). A set-up with
`DJAI_PRODUCER_PACKS=all` takes them. Licences were read at the pinned commits: Salamander's LICENSE is CC BY 3.0, jRhodes'
says "License for samples: CC BY". Credit lines are in the manifests.

Touch picks a recorded layer and a filter fills the step between layers; a repeated key takes the neighbouring layer; each
note is off by up to 1.5 cents, 2.5 ms and 2 % of velocity (the same every run). Parameters: `release`, `bright`, `room`,
`wear`, `noise`, `width`, `air`, `spread`. All width is in the sides only.

## In a beat, beside a human remix
`python -m djai.lean.producer.keys_judge SONG_FOLDER OUT` plays the song's own riff and chorus chords on each sound inside a
house beat at 128 BPM and measures the two keys tracks as `docs/research/producer/remix-parts.json` measured the `other`
part of the drop of a human remix of store song 66.

| sound | level | peak over average | side 120-500 | side 500-2k | side 2k-8k | mean band gap |
|---|---|---|---|---|---|---|
| the remix's `other` part | -5.8 | 14.9 | -3.3 | -0.9 | -0.4 | 0 |
| grand | -10.3 | 18.1 | -1.1 | 0.1 | -2.2 | 7.2 |
| house_piano | -10.5 | 18.5 | -2.2 | -1.1 | -3.2 | 6.8 |
| felt | -10.0 | 16.2 | -3.8 | -2.6 | -5.1 | 14.9 |
| tine | -10.1 | 14.3 | -5.0 | -1.7 | 0.7 | 12.2 |
| lofi | -10.0 | 15.3 | -6.5 | -1.7 | 0.3 | 12.2 |
| reed | -10.3 | 14.4 | -3.2 | -3.2 | -3.0 | 10.8 |
| clav | -12.6 | 19.2 | -3.0 | -4.0 | -3.2 | 10.1 |
| drawbar | -10.1 | 15.2 | -5.1 | -4.1 | 0.3 | 8.8 |
| organ_stab | -10.7 | 17.1 | -3.9 | -2.4 | -3.8 | 7.1 |

All in dB; level is against the whole passage, side against the middle by band, the gap is between band shapes from 100 Hz to
10 kHz. Measured after the touch fix (fixed gains and compressor threshold), on the joined tree.

Still off: the pianos and electric pianos are over the remix's shape in the low middle and far under it above 4 kHz (felt by
design). Part of that is not the sound: the reference holds every pitched instrument of the record (and what the splitter
leaked of hats and bass), and the judge voices its chords from G3. The level is the style's balance for chords.

## Limits and what is next
- The "round robin" is a neighbouring layer: these sets have one take a layer.
- `keys.house_piano` is a made-bright grand, not a recording of a house piano.
- The clavinet and organs are plain first models: no body, no pickup response, one drawbar setting each.
- `credits.py` (the instruments builder's) does not know `keys.*` yet, so a score naming one stops at the credits step.
  `sounds_keys.files_of(name)` is there for it; asked for.

## The board's row 19 (later the same day)
- Keys answer velocity (8 to 16 dB from 0.3 to 1.0 on the join at `c7f551a7`); the yardstick test's old exception for four of
  them is taken out.
- `brass.stabs` peaked at +5.6 dBFS: trimmed 6 dB at its source (now -0.4), its table row moved to match, and the
  `rack.brass_stab` layer raised 6 dB so the rack sounds as before. The renderer levels each track by its measured loudness,
  so a mix is not changed by this where no device works at a fixed threshold.
- `latin.timbale_shell` is in the level table on the join; nothing to repair.
