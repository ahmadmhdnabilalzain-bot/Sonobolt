# Own composer, stage 1 (`src/djai/lean/generative/compose/`)

Owner decision DJAI-302: "for music generation, we have to build ours. consider those as lessons." Stage 1 is a **symbolic
composer plus a built-in renderer**: CPU only, no neural weights, no downloads, deterministic for a seed. It is also the data
factory for the learned stage (an arrangement plus its stems is a free, licence-clean, perfectly labelled training pair).

Status: **implemented and unit-tested on synthetic checks** (`tests/test_lean_generative_compose.py`). **Measured** only on
the synthetic checks listed below. **Not listened to by anyone**: whether it sounds good is unknown.

## Interface

```python
from djai.lean.generative.compose import Conditioning, compose, render, generate

cond = Conditioning(style="house", key="A minor", bars=16, seed=1,
                    progression="Am F C G",        # text, list of names (one per bar) or a LeadSheet
                    energy=[0.3, 0.6, 0.9, 1.0],   # any length, resampled to bars; None = the style's section curve
                    target_grid=None)              # downbeat seconds of a song to sit under
arrangement = compose(cond)                        # events only
audio = render(arrangement, 44100, target_grid=cond.target_grid, target_lufs=-14.0)
arrangement, audio = generate(cond, out_dir="out/h1")   # both; writes files
```

`Conditioning` fields: `style`, `bpm` (None = preset), `key` ("A", "F#", "Bb", "A minor", "Am"; None = from the first chord, else
A), `mode` (minor, major, dorian, phrygian_dominant), `bars`, `progression`, `energy`, `target_grid`, `rhythm` (Arabic only:
maqsum / baladi / mixed), `tracks` (subset of drums, bass, chords, arp, lead, fx), `seed`. 4/4 only. A `LeadSheet` as
`progression` gives its chords, and its melody becomes the lead line. A `target_grid` sets the tempo (median bar length) and
the bar times.

`Arrangement` (`events.py`): `n_steps` (16ths), `bpm`, `key_pc`, `mode`, `style`, `swing`, `chords` [(step, length, name)],
`energy` per bar, `sections` [(first bar, bars, label)], `notes` = `Note(track, step, length, pitch, vel, voice)`. Conversions:
`to_leadsheet()` (chords, lead line as melody, drums folded to kick/snare/hat; `generative/leadsheet.py` format), `to_midi()`
(type 1, one track per part, drums on channel 10), `to_dict()` / `from_dict()` / `dumps()` (JSON, version 1). Swing is not in
the steps: it is `Arrangement.swing`, a render-time delay of the off 16ths.

`render` returns `Rendered(rate, stems, mix, bar_times, meta)`; `.write(dir, arrangement)` writes `stems/<track>.wav`,
`mix.wav`, `meta.json`, `arrangement.json`, `arrangement.mid`. CLI: `python -m djai.lean.generative.compose --style house --out DIR`.

For the Stage 2 data factory: sample `Conditioning` at random (style, key, mode, bpm in the preset range, energy curve, seed);
the pair (conditioning, arrangement.to_leadsheet(), stems) is the training row. Everything needed is in `meta.json` and
`arrangement.json`; nothing depends on the file system layout. Output is bit-identical for the same arrangement and seed on the
same library versions.

## Presets (`presets.py`, patterns written by us from general music knowledge)

| style (aliases) | bpm | feel |
| --- | --- | --- |
| `house` | 124 | four on the floor, clap on 2 and 4, off-beat open hat, 7th-chord stabs, sub bass, kick sidechain |
| `tech_house` (tech-house) | 128 | same floor, syncopated rim/percussion, rolling off-beat bass, 16th arp |
| `boom_bap` (hip-hop) | 90 | swung 8ths and 16ths (0.28 step), kick/snare variants with ghost snares, 808 sub, electric-piano chords |
| `pop_dance` (pop, dance) | 120 | major, kick + backbeat snare/clap, off-beat hats, 8th bass pump, pad and pluck arp, lead hook |
| `amapiano` | 112 | log-drum bass in a 3-3-2 figure (steps 0,3,6,8,11,14), shuffled shaker (0.2 swing), piano chords |
| `afro_house` (afro) | 122 | four on the floor, shaker and conga-like percussion, light shuffle, pad and pluck |
| `arabic_pop` (arabic, maqsum, baladi) | 100 | maqsum dum-tak-.-tak-dum-.-tak-. or baladi dum-dum-.-tak-dum-.-tak-.; hijaz-scale lead; i / bII loops |

Variation rules (so 16 bars are not one bar repeated): bar 1 of each 4-bar phrase takes the anchor pattern variant, the last
bar the turnaround variant, the others a seeded pick; ghost 16th hats at high energy; a fill (roll / tom run / gap) in the last
bar of most phrases; a crash and an impact where energy jumps and a riser over the build; a downlifter where it falls; a
chromatic approach note in the bass before a chord change; chord voicings by least movement; a second time round a loop may end
on the dominant; two-bar lead motifs, answered with a changed ending, a second motif on alternate phrases; layers enter by
energy (drums first, then bass and chords, arp, lead).

## How it renders (`synth.py`, `render.py`)

* Sounds: our own synth. Drum primitives are reused from the engine (`sounds._kick/_clap/_hat/_noise_hit/_log_drum/
  _talking_drum/_impact`, the CC0 "djai-synth" source of docs/SOUND-LIBRARY.md); risers and downlifters are `fx.render_fx`.
  Snare, rim, toms, darbuka dum/tak/ka, shaker, crash, and the bass, stab, pad, pluck, electric-piano, piano and lead voices are
  new. The repository holds no audio (DJAI-037), so the sample library is not assumed; a sampled voice can replace any voice.
* Timing: events are placed on bar times (nominal, or the target song's downbeats, interpolated inside each bar), so music
  follows a drifting tempo with no time-stretching. `gridlock.plan` vets the grid first (every bar within 1/1.15 to 1.15 of
  nominal, at least 70 % matched) and the render refuses a hopeless one. Frame 0 is the grid's time 0.
* Mix: preset balance, kick sidechain on bass/chords/arp, then one gain and one `limiter.gain_curve` (ceiling -1 dBFS) shared by
  all stems, iterated until BS.1770 integrated loudness (`loudness._lufs`) is within 0.05 LU of the target (default -14). The
  stems therefore sum to the mix.

## What the tests check (all synthetic, no network, no weights)

Events on the grid and in range; every style has a checked multitrack arrangement; 16 bars give at least 4 distinct drum
bars, 3 bass bars, 3 chord bars; determinism and seed sensitivity; layers independent of each other; JSON / LeadSheet / MIDI
round trips; progression as text, list or LeadSheet; given melody becomes the lead; lead in key and on chord tones on bar
downbeats; the rhythms (house floor and clap, boom-bap snare, maqsum and baladi, amapiano 3-3-2, bass roots); chords and key
recovered by `music/chords.py` from the chords+bass stems (4 style/key cases, at least 85 % of beats, key exact); kick onsets
found by `grid.drum_onsets` land on the 16th grid (std < 4 ms) and `grid.comb_fit` recovers the tempo (within 0.5 %); a drifting
target grid is followed downbeat by downbeat (within 6 ms of its own spread, 3 ms of the flat render's offset); a hopeless grid
is refused; loudness within 0.3 LU of -14 and 0.5 LU of -18 and -10; no clipping (peak at or below -1 dBFS); stems sum to the mix
(error under 1e-5); the sidechain lowers the bass.

## Not validated

Nothing has been listened to: tempo-feel, groove, mix balance, sound quality and musical taste are open. The chord and onset checks
use the engine's own analysers on its own synthetic output, so they prove the notes are where they should be, not that they are good.
Key recovery needs a progression that resolves (Am F C G reads as C major, correctly). Harmony is triads and sevenths with fixed
loops; the lead is a plain motif engine; there is no vocal; 4/4 only; the genre presets are rules of thumb, not measured against
real records. Loudness is whole-piece integrated, not short-term.
