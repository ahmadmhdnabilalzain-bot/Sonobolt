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

Fetch once: `python -m djai.lean.producer.packs fetch keys_grand keys_tine` (226 MB). A set-up with
`DJAI_PRODUCER_PACKS=all` takes them. Licences were read at the pinned commits: Salamander's LICENSE is CC BY 3.0, jRhodes'
says "License for samples: CC BY". Credit lines are in the manifests.

Touch picks a recorded layer and a filter fills the step between layers; a repeated key takes the neighbouring layer; each
note is off by up to 1.5 cents, 2.5 ms and 2 % of velocity (the same every run). Parameters: `release`, `bright`, `room`,
`wear`, `noise`, `width`, `air`, `spread`. All width is in the sides only.

## In a beat, beside a human remix
`python -m djai.lean.producer.keys_judge SONG_FOLDER OUT` plays the song's own riff and chorus chords on each sound inside a
house beat at 128 BPM and measures the two keys tracks as `docs/research/producer/remix-parts.json` measured the `other`
part of the drop of a human remix of store song 66.

| | remix | grand | house piano | tine | lofi |
|---|---|---|---|---|---|
| level against the whole, dB | -5.8 | -10.3 | -10.5 | -10.1 | -10.0 |
| peak over average, dB | 14.9 | 18.1 | 18.5 | 14.3 | 15.3 |
| side against middle 500 Hz to 2 kHz, dB | -0.9 | 0.1 | -1.1 | -2.1 | -1.8 |
| mean gap of the band shape 100 Hz to 10 kHz, dB | 0 | 7.2 | 6.8 | 12.2 | 12.2 |

Before the shaping rounds the gaps were 10.2, 9.4, 18.4 and 12.6 dB. What is still off: 250 to 650 Hz is 6 to 16 dB over the
remix's shape, and the top is 8 to 29 dB under it. Part of that is not the sound: the reference holds every pitched
instrument of the record (and what the splitter leaked of hats and bass), and the judge voices its chords from G3. The level
is the style's balance for chords, not the sound.

## Limits and what is next
- The "round robin" is a neighbouring layer: these sets have one take a layer.
- `keys.house_piano` is a made-bright grand, not a recording of a house piano.
- To come: upright felt, reed electric piano, clavinet, drawbar organ, house organ stab. No free clavinet recording is
  known to me yet; it and the organs will be made from published methods.
- `credits.py` (the instruments builder's) does not know `keys.*` yet, so a score naming one stops at the credits step.
  `sounds_keys.files_of(name)` is there for it; asked for.
