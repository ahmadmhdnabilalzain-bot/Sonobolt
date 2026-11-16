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
* Voices (16 Nov 2026): drums and pitched voices are layered (shell + snap, metallic hat layer, detuned twins, octave-down body),
  saturated and attack-shaped (`polish.py`); hats, shaker and crash are decorrelated to stereo; pads, chords, arp and lead are
  widened with the side signal high-passed at 120 Hz (mono low end); a short seeded room reverb (drums 0.35 s, harmony 0.7-0.8 s)
  is sent from the clap, snare, percussion, open hat and shaker and from chords, arp and lead; chords, arp and lead go through a
  low-pass that follows the energy curve (about 1.2-1.8 kHz at energy 0.1 up to 16 kHz at 1); velocity (about 4 %) and timing
  (about 2 ms on harmony, 1.5 ms on drums) get seeded jitter, with kick, dum and bass exactly on the grid and chord tones starting together.
* Recorded kit (optional, `kit.py`): with a verified kit the renderer uses recorded CC0 one-shots for every drum role the kit has
  and the built-in synth for the rest. See "Recorded kit" below.
* Mix balance (`balance.py`), measured, replaces the old fixed `VOICE_TRIM_DB`: (1) each stem's gated RMS is set relative to the
  drums (per-style table `STEM_REL_DB`, measured before the sidechain so the duck survives); (2) the sum's eight band shares
  (same bands and definition as `hear`) are pulled towards a per-family target (`BAND_TARGET_DB`, medians of 30 real songs
  measured with `hear`; air +3 dB because the references are mp3) by a minimum-phase FFT equaliser, limited to 8 dB cut and 4 dB
  boost per band, the same filter on every stem. `Rendered.meta["balance"]` holds the measurements. `render(..., mix_balance=False)`
  uses the preset `gains_db` instead. Then: kick sidechain on bass/chords/arp, then one gain and one `limiter.gain_curve` (ceiling -1 dBFS) shared by
  all stems, iterated until BS.1770 integrated loudness (`loudness._lufs`) is within 0.05 LU of the target (default -14). The
  stems therefore sum to the mix.

## Recorded kit (`kit.py`)

`Kit.load(folder)` verifies a folder with `kit.json` (schema `djai-compose-kit/1`) and WAV files: every file's SHA-256, licence
(CC0-1.0, public domain, PDDL only), `source_url` (https on github.com, raw.githubusercontent.com or sfzinstruments.github.io),
relative path inside the folder, known role. One bad file refuses the kit (`KitError`). `render(arr, kit=kit)` and
`generate(cond, kit=kit)` use it; roles the kit lacks fall back to the synth; roles may be per style (`kick.boom_bap`). The
render meta lists the kit's sounds with SHA-256, source and licence.

Where the sounds come from: nothing is in Git. `python -m djai.lean.generative.compose.kit fetch OUT` runs the engine's sound-library
pipeline (`python -m djai.lean.sounds`, pinned-commit sparse git checkouts from github.com, about 0.35 GB of temporary files, removed
afterwards) for two packs, then writes a 3 MB kit of curated one-shots with trimmed tails: Sonic Pi bundled samples (CC0, LICENSE.md
at pinned commit `df6f17e`: kicks `bd_haus/tek/klub/fat/sone`, snares `elec_snare/sn_generic/sn_dub/drum_snare_*`, hats `hat_*`,
toms) and the Versilian Community Sample Library (CC0, README at `c1ea7bc`: hand claps, small shakers, darbuka, bongos, congas).
`kit.py verify KITDIR` re-checks a kit. Residual risk and the longer licence table are in docs/SOUND-LIBRARY.md (Sonic Pi's samples
come from Freesound uploaders who marked them CC0). Other CC0 candidates there (Karoryfer kits, SM Drums) can be added to `PICKS`.
Freesound (needs a login and an API key) is documented, not scripted. The private draft releases of docs/SETUP.md hold the owner's
songs and stems, not sounds, and cannot be downloaded from a session without the owner's `gh` login; no sound was taken from them.
Never Pixabay, never sample packs that forbid commercial use or redistribution (99Sounds, TidalCycles Dirt-Samples and the others in SOUND-LIBRARY.md).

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

Kit, voice polish and balance tests (`tests/test_lean_generative_compose_kit.py`, synthetic tones and noise): the loader accepts a
verified kit and refuses a wrong licence, a host that is not allowed (pixabay, http), a tampered, missing or traversing file, an
unknown role and a bad schema; one bad file refuses the whole kit; the renderer plays the kit's 777 Hz kick instead of the synth's and
is deterministic; `build` refuses a non-CC0 library entry; `widen` keeps the side signal's low end out and `decorrelate` makes mono
stereo; the reverb tail decays and is seeded; the transient raises only the attack; the energy-following low-pass is darker where
the cutoff is low; stem gains reach the style's relative levels; the gate ignores silence; the tonal EQ moves band shares towards
the target within its limits, adds no pre-ringing and is linear (stems still sum); a balanced render reports its numbers.

## Measured against real songs (16 Nov 2026, `hear.describe`, no listening)

Seven 16-bar demos (seed 7), before and after the voice and balance work, against 30 one-minute excerpts of the owner's real test songs
(private, never committed; numbers only). Mean absolute distance of the eight band shares from the references' medians: 2.0 to 3.9 dB
before (all styles), 0.7 to 1.6 dB after (built-in voices) and 1.2 to 2.2 dB after (recorded kit). Side-to-mid: -21 to -30 dB (near mono) in four
styles before, -8.6 to -11.6 dB after (references: median -11, 10 to 90 percent -15 to -7.5). Air share: 6 to 11 dB above the references
before, 3 to 5 dB after (references are mp3, which flatters this). Integrated loudness is the -14 LUFS target in every case (references: median -12.4);
loudness range 2.5 to 5.0 before, 3.3 to 6.5 after (references: median 3.1; tech_house is 6.1 to 6.5, above the references' 90th percentile 6.4).
`hear.realness` reads 0.46 to 0.51 ("mixed or cannot tell") before and after: it cannot tell the demos from records. These are measurements
on long-term spectra and levels; they say nothing about groove, timbre or taste.

## Not validated

Nothing has been listened to (including the recorded kit and the new layering, reverb, width and balance): tempo-feel, groove, mix balance, sound quality and musical taste are open. The chord and onset checks
use the engine's own analysers on its own synthetic output, so they prove the notes are where they should be, not that they are good.
Key recovery needs a progression that resolves (Am F C G reads as C major, correctly). Harmony is triads and sevenths with fixed
loops; the lead is a plain motif engine; there is no vocal; 4/4 only; the genre presets are rules of thumb, not measured against
real records. Loudness is whole-piece integrated, not short-term.
