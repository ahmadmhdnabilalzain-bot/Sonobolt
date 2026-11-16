# Sonobolt's own music generator: design and plan

Written 16 November 2026 for ledger DJAI-302. The owner's words: "for music generation, we have to build ours. consider those
as lessons for you." Our architecture, our code, our trained weights. The four projects read in
`docs/research/generative-LESSONS.md` are lessons only. No code from them is here or will be.

This is a plan. Nothing in it has been trained, run or heard. Every number says how it was found and what it does not cover.
Words used the project's way: **implemented** (code and tests pass), **measured** (on named audio), **listening accepted**
(the owner heard it and said yes). Today all of Stage 2 is none of the three.

Standing rules that shape every section:

- No copied code. Ideas from papers and the four lessons, written fresh.
- Customer audio stays on our machines. It is never training data (DJAI-157 deletes it at ready; DJAI-190 excludes it from
  learning). The product generates on our own server's CPU. GPUs are rented only to train on licence-clean data.
- Training data is data we own, or whose licence allows training **and** commercial use of the outputs.
- No audio and no weights in Git (DJAI-037). Weights go to a private draft release, like the stems fine-tune.
- No money is spent by this document. Every paid step below waits for the owner's yes on its budget.

## 0. The recommendation in ten lines

1. Two stages. Stage 1 is a CPU symbolic composer and renderer (built now by a parallel agent). Stage 2 is our own small
   neural model, trained only after Stage 1 works and the owner approves each budget.
2. Stage 1 ships first and stays the fallback forever. Anything Stage 2 makes that fails a check is replaced by Stage 1.
3. Stage 2 design: our own small audio autoencoder (about 30 M parameters, continuous latent near 21.5 frames a second)
   plus a conditioned latent flow-matching transformer (about 100-150 M parameters).
4. It makes **loops and stems of 4 to 16 bars**, not songs. Stage 1 arranges them, locks them to the grid and mixes them.
5. Conditions are the lead sheet on its 16th-note grid: chords, drum hits, bass notes, bar position, tempo, genre, energy.
   Any part may be missing. Optionally the song's own stems as context, so an intro sounds like its song.
6. Data: Stage-1 renders (exact labels, ours), CC0 sounds whose uploaders allow commercial training, Free Music Archive
   tracks under CC0 and CC BY (with a public training-data list), our 30 licence-safe multitracks, and commissioned kits
   with stems and MIDI under a written buy-out. Nothing else.
7. Cost to a first full model: about US$120 to US$450 of rented GPU (estimates, factor 2). Commissioned data adds
   about US$500 to US$1,500 for a 10-kit pilot. A general text-to-music model is out of reach (section 3.1).
8. First paid step: a short smoke run (at most US$1), then a codec pilot (at most US$5) on one RTX A5000.
9. Inference: about 20-30 s of CPU per 16-s clip (estimate), so a few CPU minutes per mix hour. No GPU needed in production.
10. Honest ceiling: on-tempo, on-chord loops in two to four genres, below commercial sample-pack polish. The owner's
    blind listening decides whether it ever replaces Stage 1 anywhere.

---

## 1. What the product needs generated

Sources for the needs: ledger DJAI-011 (intro at most 8 bars), DJAI-053 (tempo meets at the midpoint, at most 10 BPM),
DJAI-090 (vary the fills), DJAI-235 and DJAI-285 (BPM-gap bridge with scratches), DJAI-295 (loudness continuity, empty
bands, hype vocals later), `docs/REMIX-RESEARCH.md` (remix backings) and `docs/SOUND-LIBRARY.md` (fills, risers).

| Need | Length | Tempo | Key and chords | Drums | Quality bar (machine checks, then his ear) | Who does it well |
|---|---|---|---|---|---|---|
| **Intro** (only when a song has no usable intro bed of its own; `intro.py` uses the song's own stems first) | 8 bars at most (DJAI-011): 14-19 s at 100-135 BPM | The song's own grid, exact | The song's first chords, from its lead sheet | The song's own groove (drum grid from its drum stem) or the genre template | Lands on the song's first downbeat within 5 ms; no vocals; level into the song within 1 LU; spectrum continuous into the song (DJAI-295). His ear: "sounds like the song's own intro" | Stage 1 for drums and bass. Timbre match to the song is where Stage 2 (with the song's stems as context) can help most |
| **BPM-gap bridge** (gap over 10 BPM) | 16 bars (DJAI-235) | Ramps from A to B over bars 1-8, then B's tempo | Near B's key; B's intro chords | A beat that builds, scratches on top (DJAI-285) | Tempo per bar as planned (`ears/bridgecheck`); no hole: short-term loudness within 1 LU of A, momentary dips under 3 LU (DJAI-295). His v1 verdict: "not perfect, but actually good" | **Stage 1.** A tempo ramp is exact when every hit is placed by a scheduler. A neural model works at one tempo; its loops would be sliced per beat to follow the ramp |
| **Bed under scratches** | 2-8 bars | The join's tempo | A's or B's chords, or none | Kick, hat, bass pulse | Leaves 0.4-4 kHz free for the scratch (that is where scratch energy sat in the reference, DJAI-290); on the grid | Stage 1 |
| **Fills, risers, impacts, downlifters** | 1-4 bars | Tempo-synced | Pitched risers follow the key; the rest none | Rolls on the grid | Audible but not dominant, no tail spill (`ears/fxcheck`); not the same one twice in a row (DJAI-090) | Stage 1 and the synth in `sounds.py`. Stage 2 adds variety only |
| **Remix backing** (later product line) | Song length, built from 8- and 16-bar sections | Genre template, stretch of the vocal at most 10-15 % | The original's chords, re-voiced for the genre | Genre patterns (REMIX-RESEARCH 1.2) | On grid and in key by construction; vocal in front; club or stream loudness. First bar: "DJ bootleg" level; later: "produced" | Stage 1 arranges. **Stage 2 sections give the biggest gain here**, because a whole song exposes thin sound |
| **Hype vocals** ("put your hands up", cheering; later, DJAI-295) | 1-2 s phrases | On the grid | none | none | Never over a singer: the three-state vocal runway from the lessons (measured, none, unknown) | Not this model. Record our own phrases with a hired voice under a written buy-out. Note DJAI-155 ruled MC shouts out on 5 Nov; DJAI-295 (10 Nov) brings hype vocals back "later" |

**Symbolic or neural, in one line each.**

- Timing, tempo ramps, bar counts, key, chord changes, drum patterns, levels: a symbolic composer is exact by construction.
  A neural model only approximates them and must be checked and re-locked.
- Timbre, feel, "produced" glue, matching a song's own sound: this is what a neural model can add. It is also exactly what
  needs the most data.
- So the split is: Stage 1 decides **what** plays and **when**. Stage 2, later, changes **how it sounds**, one part at a time.

---

## 2. Stage 1: symbolic composer and renderer

### 2.1 What it is

Code lives in `src/djai/lean/generative/compose/` (the parallel agent's folder; this document does not edit it). CPU only.
No weights. It turns a request ("8-bar intro, 124 BPM, Am F C G, house, energy rising") into a score, then into audio.

Pieces, in order:

1. **Lead sheet** (`generative/leadsheet.py`, built): melody, chords and drums on a tempo-free 16th-note grid. From the
   song's analysis (`from_music_analysis`), typed chords (`from_text_chords`) or a drum stem (`drums_from_stem`).
2. **Arrangement rules**: genre templates (drum grids per element, bass rhythm, chord rhythm, section shapes in bars) from
   `docs/REMIX-RESEARCH.md` section 1.2 and `genre_rules.json`. Rules for builds: take an element out before a riser, bring
   it back on the one, fill every 4 or 8 bars, never the same fill twice running (DJAI-090).
3. **Voicing**: chords re-voiced per genre (min7 and min9 for deep, afro and amapiano; triads for EDM), checked against the
   melody notes so nothing rubs.
4. **Sounds**: our library (`sounds.py`, 1,222 files on 4 Nov, CC0 plus our own synthesis) and our own small synths for bass,
   pads and keys. For anything that becomes **training data**, CC0 and our own synthesis only (section 4).
5. **Grid lock to the songs**: hits are scheduled sample-exactly on the target grid, including tempo ramps. When a part is
   stretched afterwards, `generative/gridlock.py` locks it and refuses when it cannot.
6. **Mix**: per-part gain, kick-driven sidechain envelope, high-pass on non-bass parts, then the engine's own loudness and
   true-peak tools. The output mark (`generative/watermark.py`) is applied once, on the final mix, not here.

### 2.2 Interface that Stage 2 depends on

This is the contract proposed for Stage 1. **If Stage 1's code lands with different names, its code wins and this section
is updated to match.** Only the shape matters: a request, a symbolic score, a render, and one data-factory record.

```python
# Illustrative stub only. Stage 1 owns the real code in src/djai/lean/generative/compose/.
from dataclasses import dataclass, field
import numpy as np
from djai.lean.generative.leadsheet import LeadSheet

KINDS = ("intro", "bridge", "bed", "fill", "riser", "backing")
PARTS = ("drums", "bass", "chords", "lead", "fx")

@dataclass(frozen=True)
class TempoMap:
    bpm_per_bar: tuple[float, ...]        # one value per bar; a ramp is a sequence
    curve: str = "linear"                 # "step" or "linear" inside a bar

@dataclass(frozen=True)
class Request:
    kind: str                             # one of KINDS
    bars: int                             # intro <= 8 (DJAI-011); bridge 16 (DJAI-235)
    tempo: TempoMap
    genre: str                            # a family name from genre_rules.json
    sheet: LeadSheet | None = None        # chords / drums / melody to follow; any part may be empty
    key: str | None = None                # "Am"; None means "from the sheet"
    energy: tuple[float, ...] = (0.5,)    # 0..1, scalar or one per bar
    parts: tuple[str, ...] = PARTS
    ref_downbeats: tuple[float, ...] | None = None   # seconds on the song's grid, to lock to
    seed: int = 0
    rate: int = 44100

@dataclass
class NoteEvent:
    step: int                             # 16th-note step from the start
    pitch: int | str                      # MIDI number, or a drum kind ("kick", "clap", "hat_open", ...)
    length: int                           # in steps
    velocity: float                       # 0..1

@dataclass
class Score:
    sheet: LeadSheet                      # final chords, melody, and drums folded to kick/snare/hat
    parts: dict[str, list[NoteEvent]]     # full detail per part
    tempo: TempoMap
    sections: list[tuple[int, int, str]]  # (start_bar, end_bar, label), e.g. (0, 4, "groove"), (4, 8, "build")
    reasons: list[str]                    # why, in plain words, like the engine's join reasons

@dataclass
class Render:
    stems: dict[str, np.ndarray]          # part -> (frames, 2) float32
    mix: np.ndarray                       # (frames, 2) float32, before the master
    rate: int
    downbeats: list[float]                # seconds, exact by construction
    score: Score
    sounds: list[dict]                    # sha256, source id, licence of every library sound used
    report: dict = field(default_factory=dict)   # loudness, true peak, method, limits

def compose(request: Request) -> Score: ...
def render(score: Score, library_root: str, rate: int = 44100) -> Render: ...
def export_example(render: Render, out_dir: str) -> str: ...   # one data-factory record, outside Git
```

How Stage 2 plugs in: Stage 2 is **another renderer for the same `Score`**. It reads `Score`, returns `Render` with the same
stems, rate and downbeats. Stage 1's mixer, the grid lock, the critic and the watermark treat both the same way. If Stage 2's
output fails any check in section 5.1, the engine uses Stage 1's `render` for that part and records why.

```python
# Illustrative stub only. Stage 2 would live in src/djai/lean/generative/neural/ (not built).
class Renderer:                            # both stages implement this
    def render(self, score: Score, *, context: dict[str, np.ndarray] | None = None) -> Render: ...
```

### 2.3 Stage 1 as a data factory for Stage 2

`export_example` writes one record per render, outside Git (the owner's PC, or a private store; audio never in Git):

- `example.json`: the request, the score, the seed, the code commit, every sound's sha256 and licence.
- `sheet.mid`: the lead sheet as MIDI (`LeadSheet.to_midi`), so a person can open it in FL Studio.
- `stems/<part>.flac` and `mix.flac`: 44.1 kHz, 24-bit.

Why this is valuable:

- **Exact labels.** Every chord, note and hit is known. A model learns the link between "this chord" and "this sound" without
  the label noise that analysing real songs brings.
- **Unlimited variety for free.** Tempo 85-175 BPM, all 12 keys, swing, velocity, sound swaps, mix settings, genre templates.
  Every combination is a new example. Rendering is CPU work; my estimate is 50-200 times faster than real time per core
  (judgement, not measured, because Stage 1 is not built). 500 hours of audio would then take 3-10 CPU-hours.
- **Licence-clean by construction**, when only CC0 sounds and our own synths are used.
- **Control probes for testing.** A held-out set of renders with known chords and hits measures whether Stage 2 obeys its
  conditions (section 5).
- **Pairs for a "learned producer".** When a commissioned kit arrives with MIDI and the producer's audio, Stage 1 renders the
  same MIDI with our sounds. The pair (our render, the producer's audio) teaches Stage 2 to turn a plain render into a produced
  one.

The limit, said plainly: **a model trained only on Stage-1 renders learns to sound like Stage 1.** It cannot get better than
its targets. Renders teach control. Real recordings teach polish. Section 4 is where polish comes from.

---

## 3. Stage 2: our own model

### 3.1 What a small budget cannot buy

The open model that is closest to "licence-clean text-to-audio" was trained on 7,300 hours of Creative Commons audio
(486,492 recordings from Freesound and the Free Music Archive). Its paper says the autoencoder (156 M parameters) trained for
183 h on 32 A100s and then its decoder 273 h more on 32 A100s; the diffusion transformer (1,057 M parameters) trained 338 h
on 64 A100s ([paper, section 4](https://arxiv.org/html/2407.14358v2)). That is about 36,000 A100-hours: 32 x (183 + 273) +
64 x 338. At RunPod's A100 SXM price on 16 Nov 2026 (US$1.39 Community, US$2.19 Secure an hour,
[pricing](https://www.runpod.io/pricing), [comparison read 14 Nov](https://computeprices.com/providers/runpod)) that is about
US$50,000 to US$80,000 of compute alone. Limits: list prices, no discounts, no failed runs counted.

So we do **not** build a general model. We build a narrow one: short loops, a few genres, strong symbolic conditions. Strong
conditions make the task much smaller: the model does not have to invent harmony, rhythm or tempo, only the sound.

Closer reference points for what one GPU can do:

| Project (own words) | Data | Model | Training compute | Inference | Source |
|---|---|---|---|---|---|
| Accompaniment generator conditioned on the other tracks (latent diffusion) | 12,000 licensed multitracks, cut into 1 M ten-second pairs | about 500 M parameters with its 58 M autoencoder | 1 M iterations, batch 256: "2 weeks on a single RTX 3090" | 95 s of audio in 73 s on a server CPU at 10 steps | [Diff-A-Riff](https://arxiv.org/html/2406.08384v2) |
| Music generator built for a small data budget (two autoencoders and a latent GAN) | 200 h of piano; about 10,000 techno songs (scraped, which we would never do) | not read | 1.5 M iterations, batch 32, "a single consumer GPU" | 40 times faster than real time on a CPU | [Musika](https://arxiv.org/pdf/2208.08706) |
| Neural audio codec | general audio and music | 76 M parameters | ablations: batch 12, 250 k iterations, "about 30 hours ... on a single GPU"; final: batch 72, 400 k iterations | fast | [DAC paper, section 4](https://arxiv.org/pdf/2306.06546) |
| Realtime audio autoencoder | single-domain sets | 17.6 M parameters | 3 M steps, "approximately 6 days on a single TITAN V" | 20 times faster than real time on a laptop CPU at 48 kHz | [RAVE](https://arxiv.org/pdf/2111.05011) |
| Neural instrument from signal-processing parts | 13 minutes of solo violin | 6 M parameters | not given in what I read | real time | [DDSP](https://arxiv.org/pdf/2001.04643) |

A 2026 survey of the field ([tutorial, 26 Oct 2026](https://arxiv.org/html/2610.38252v1)) says the two main families,
codec-token language models and latent diffusion or flow, "trade off differently on quality, speed, and controllability, so
the choice between them depends on the deployment target". Ours: CPU in production, strict timing, short clips.

### 3.2 Three designs compared

Costs use the RTX A5000 24 GB at US$0.27 an hour (Secure Cloud, our first-choice card in `tools/runpod/jobs.json`, price
measured in `docs/GPU-TEST.md`) and the A40 48 GB at US$0.59 (Secure, [pricing](https://www.runpod.io/pricing)). Both are under
the runner's `max_price_per_hr` of 0.60. GPU-hours are my estimates, scaled from the table above; treat each as uncertain by a
factor of 2. I count an RTX 3090 as roughly one A5000 (same chip family; judgement, not measured).

| | **D1. Neural instruments** | **D2. Own autoencoder + conditioned latent flow (recommended)** | **D3. Own token codec + small language model** |
|---|---|---|---|
| What it is | One small model per instrument (bass, keys, pad, lead), DDSP-style or a small realtime autoencoder, driven by Stage 1's notes. Drums stay samples | A continuous audio autoencoder (about 30 M) and a transformer (about 100-150 M) that turns noise into latent frames along a learned flow, conditioned on the lead-sheet grid, per part (drums, bass, music) or a full bed | A discrete codec (residual quantiser, 4-8 codebooks) and a transformer (about 100-300 M) that predicts tokens one frame at a time under the same conditions |
| Quality it can reach | Realistic single instruments. Production and mix polish stay Stage 1's | Loops with real-sounding texture and glue. On chord and on grid if the conditioning works. Below commercial packs | Similar ceiling to D2. Timing drifts more; needs re-locking more often |
| Data need | Minutes to hours **per instrument** (13 min for the violin above) | Hundreds of hours in total; more for more genres | More than D2 for the same quality (judgement from the survey and the lessons) |
| GPU-hours, pilot / full | 5-20 / 50-150 per instrument (RAVE-scale) | codec 15 / 60-150; flow 40 / 300-500 | codec 15 / 60-150; LM 60 / 400-800 |
| Cost on A5000, pilot / full (one run each, no redo) | US$1.5-5 / US$15-40 per instrument | US$15 / US$100-175 | US$20 / US$125-260 |
| CPU inference for a 16 s clip | under 1 s (realtime designs) | about 20-30 s (estimate below) | about 1-3 min (one forward per frame, 344+ frames, several codebooks; estimate) |
| Grid and tempo | Exact (Stage 1 places notes) | Good with a bar-position condition, then locked by `gridlock` | Weakest; needs locking every time |
| Copy risk (memorising training audio) | Very low (it only learns an instrument) | Medium; must be tested (section 5.3) | Medium to high for small data |
| What it does not solve | Anything beyond single instruments | Long songs (Stage 1 arranges sections) | Same |

**Why D2.** It is the smallest design that can change the sound of whole beds and sections, which is what the product most
lacks. It runs on CPU at product speed. Continuous latents and flow models handle time-aligned conditions well (the survey
above names JASCO's flow matching for "temporally precise joint conditioning"). It needs one autoencoder that we train once and
reuse. D1 stays a cheap option for a single instrument if the owner hears that Stage 1's bass or keys are the weak part. D3 is
not recommended now.

### 3.3 D2 in more detail (still a plan)

**Autoencoder ("SB-AE").** About 30 M parameters, 44.1 kHz stereo in, continuous latent of 64 channels near 21.5 frames a
second (2,048 samples a frame; the same rate the large open model used, which kept quality there). Trained with
reconstruction losses on multi-resolution spectra plus a small adversarial loss, as the codec papers do. Latents of all
training data are computed once. Size: 64 x 21.5 x 2 bytes = about 2.75 KB a second, so 500 h of audio is about 5 GB of latents.
A pod then downloads 5 GB, not hundreds of GB of audio.

**Flow model ("SB-Flow").** A transformer over latent frames, about 100-150 M parameters. It learns the velocity that carries
noise to data along a straight path (flow matching), so 10-25 steps are enough at inference, and fewer after distillation.

**Conditions**, all derived from `Score` and aligned to latent frames:

| Condition | Shape | Source |
|---|---|---|
| Chord chroma | steps x 12 | `LeadSheet.chord_chroma()` |
| Drum grid | steps x K (kick, snare/clap, closed hat, open hat, perc) | `Score.parts["drums"]` (Stage 1); `drums_from_stem` for real audio |
| Bass and lead rolls | steps x 128 x onset/sustain | `LeadSheet.melody_roll()` and the bass part |
| Bar position | step within the bar, one-hot of 16 | the grid |
| Tempo | BPM per step | `TempoMap` |
| Genre, energy, part mask | small embeddings | the request |
| Context (optional) | latent frames of the song's own stems | our autoencoder, run on our server only |

**Lessons applied, in our own words** (from `docs/research/generative-LESSONS.md`):

- Chords are read from the non-drum parts of real audio, because drums swamp chroma. Our `music/chords.py` already does this.
- Drums are given as quantised hits, not audio, so the model follows the groove without copying a recording.
- Each condition can be dropped during training (masks), so any part may be missing at inference, and each condition gets its
  own guidance strength (classifier-free guidance per condition, as the accompaniment model does with context and text).
- New conditions enter through a gate that starts at zero, so adding a condition later cannot break what the model knows.
- After generation, re-analyse the output (tempo, downbeats, chords), lock it with `gridlock`, and refuse it when it fails.
- Any failure degrades to Stage 1, the house way.

**Inference cost per mix (estimate).** Method: FLOPs per forward pass are about 2 x parameters x frames.
For 150 M parameters and an 8-bar clip at 124 BPM (15.5 s, about 333 frames) that is about 1.0 x 10^11. With guidance (two
passes) and 25 steps: about 5 x 10^12 FLOPs. A server CPU sustaining 200 GFLOP/s in PyTorch (assumption, not measured) needs
about 25 s, plus 2-4 s for the decoder. Cross-check: the accompaniment model above ran 95 s of audio in 73 s on a CPU at 10
steps with 500 M parameters, about 0.8 s of compute per audio second; ours at 25 steps with guidance and a third of the size
comes out near 1.2 s per audio second, about 18 s per clip. So: **about 20-30 s of CPU per 16-s clip.** A one-hour mix with
10 generated clips needs about 3-5 CPU-minutes; an 8-hour mix about 25-40 minutes, or about 2 hours if we generate 4
candidates per clip and keep the best. On an A5000 the same work is seconds, under one US cent. Limits: no part of this has
been built or timed; batch effects, memory and real CPU speed can move it by 2 to 3 times either way.

### 3.4 What quality to expect, and how long it takes

Honest judgement, not a measured probability:

- **Will be good:** tempo, bar position and chord changes, because they are given, not invented, and checked afterwards.
- **Likely weak:** kick and hat transients (smeared), high frequencies (metallic or dull), stereo width, long-range
  development inside a clip. Stage 1's drums are real one-shot recordings; Stage 2 may not beat them at all. Its likely win is in
  tonal parts (pads, keys, textures) and in "glue".
- **Genre coverage follows data.** There is no licence-clean khaleeji, Egyptian pop or trap material today
  (`docs/stems/LICENCE-SAFE-SET.md`, searched 10 Nov). Without commissioned kits, Stage 2 will not do those genres well.
- My judgement: somewhere between one chance in three and one in two that the first full model (phase 4 below) beats Stage 1
  in the owner's blind test for beds in its trained genres. It is a guess from the reference points, not a number to plan on.
- **Time:** Stage 1, 1-2 weeks (in progress). Stage 2 code and CPU rehearsals, 1-2 weeks. Pilots, 1-2 weeks including his
  listening. Full model, 2-4 weeks. Commissioned data, 2-6 weeks depending on producers. About **2-3 months** of calendar time
  to a Stage 2 that could be switched on for beds, if every gate passes. Any gate may stop it.

---

## 4. Training data

### 4.1 The rule

A source qualifies only if all of these hold:

1. The licence or a written contract allows **copying for training** and **commercial use of what the model makes**.
2. The person granting it is the rights holder (not a re-uploader). For music this means both the recording and the
   composition, and no uncleared samples inside.
3. No ShareAlike: a trained model might count as an adaptation, and SA would then force our weights under the same licence
   ([Creative Commons on AI training](https://creativecommons.org/using-cc-licensed-works-for-ai-training-2/), 28 May 2025).
4. No NonCommercial: Creative Commons says NC applies "from copying the data during training to sharing the trained model"
   (same page).
5. CC BY is allowed only if we publish the list of training sources. Creative Commons says attribution "could be a simple link
   to the source of the dataset used to train the model" (same page). Freesound's reading: CC BY sounds "require disclosure of
   the training set" ([Freesound FAQ](https://freesound.org/help/faq/)). Publishing that list is an owner decision (section 6).
6. Every file is recorded before use: source URL, licence, uploader, sha256, date read. The same discipline as
   `docs/stems/LICENCE-SAFE-SET.md`. A source we could not read is treated as "not verified" and not used.

We are not lawyers. A UAE lawyer should read the data list and the output policy before any Stage 2 output reaches a paid mix
(DJAI-105 already asks for a lawyer on the product's terms).

### 4.2 Sources

| Source | Licence and evidence | What it permits | Size (how known) | Risks | Use |
|---|---|---|---|---|---|
| **Stage-1 renders** | Our own work, made with CC0 sounds and our own synths | Everything | Unlimited; 200-500 h planned (our choice) | Teaches control, not polish (section 2.3). Sounds narrow if the library is narrow | Autoencoder and flow pretraining; control probes |
| **Our CC0 sound library** (`docs/SOUND-LIBRARY.md`: VCSL, Sonic Pi samples, three Karoryfer kits, our synthesis) | CC0, evidence per pack in that doc | Everything | 1,222 files, 764 MB (built 4 Nov) | Sonic Pi's samples came from Freesound uploaders who marked them CC0; one remove from the source | Stage 1 sounds; autoencoder data |
| **Freesound, CC0 only, uploader preference "No additional preferences"** | Since July 2026 each uploader sets a generative-AI preference on top of the licence: no additional preferences, open-source models only, non-commercial open-source models only, or no generative AI ([FAQ](https://freesound.org/help/faq/); [discussion, Mar and Jul 2026](https://github.com/MTG/freesound/issues/2073)). Our model is closed and commercial, so only the first qualifies | CC0: "no restrictions" (FAQ) | Not measured. The large open model kept 266,324 CC0 Freesound recordings of 472,618 (its Freesound part was 6,330 h) ([paper, section 3](https://arxiv.org/html/2407.14358v1)). Proportionally about 3,500 h of CC0, of which loops and musical one-shots are a fraction. My guess: 300-1,500 usable hours. To be counted through the API before any decision | The preference has no legal deed yet (Freesound says so); we follow it anyway. Mislabelled uploads exist: filter with a music tagger as that project did, and drop famous-recording matches | Loops and one-shots; autoencoder; drum and texture beds |
| **Freesound CC BY** (same preference filter) | CC BY 3.0/4.0 | Training if the training set is disclosed (FAQ) | Not measured; about 194,840 CC BY recordings in that model's filtered set | Needs the public training-data list | Only if the owner approves the list |
| **Free Music Archive, CC0 and CC BY tracks only** | Per-track licence chosen by the artist; "FMA does not own the copyright to these original works" ([licence guide](https://freemusicarchive.org/License_Guide)). The FMA dataset lists 31 licence classes per track, most of them NC, ND or SA ([dataset card](https://huggingface.co/datasets/benjamin-paine/free-music-archive-full)) | CC0 freely; CC BY with the published list | The open model kept 4,907 CC0 and 8,967 CC BY tracks, 970 h ([paper, section 3](https://arxiv.org/html/2407.14358v1)). Proportionally about 340 h CC0 and 630 h CC BY | Uploader claims are not proof (four Zenodo records in our stems search carried wrong labels). Mostly electronic, experimental, ambient: useful for beds, thin for afro, amapiano, Arabic pop. Full mixes only: conditions must be derived by our analysers, which adds label noise | Real-music polish for the flow model; held-out artists for testing |
| **Our 30 licence-safe multitracks** (`docs/stems/LICENCE-SAFE-SET.md`) | CC0 and CC BY 3.0/4.0, evidence per track; attribution in `third_party/licence-safe-music/NOTICE.md` | As above | 30 tracks, about 2.5 h of mix plus stems | Few artists; 9 from one album | Context-conditioned pairs (stem given the rest); evaluation |
| **Commissioned kits** (loops with stems and MIDI) | A written contract: work-for-hire or full assignment of recording and composition, explicit right to train models and to use outputs commercially, warranty of no third-party samples | Everything the contract says | Price: Fiverr lists custom loop kits "starting at" US$25-75 with WAV and MIDI ([listing, read 16 Nov](https://www.fiverr.com/gigs/loop-kit)). Those prices do not include a buy-out with training rights; my estimate with it is US$50-150 a kit of 10-20 loops, to be replaced by real quotes | Contract wording; producers who use commercial sample packs inside (most "royalty-free" pack licences forbid AI training, e.g. Splice per `docs/REMIX-RESEARCH.md`) | **The only route to khaleeji, Egyptian pop, trap and amapiano**, and the best "learned producer" pairs (section 2.3) |
| **The owner's own productions** (DJ Zaino), if he owns recording and composition and they hold no uncleared samples | His own rights | Everything | Unknown; his to say | Samples inside old projects | Possibly the most valuable data per hour. His decision |
| **Public-domain recordings** (Musopen and Wikimedia Commons, per recording) | Licences differ per item ([Commons music resources](https://commons.wikimedia.org/wiki/Commons:Free_media_resources/Music)) | Per item | Not measured | Mostly classical; little DJ use | Low priority: strings and piano timbre only |

### 4.3 Must not be used

- **Customer songs and stems**, ever (DJAI-157, DJAI-190). Also not their analysis numbers as training targets.
- **Our 40 test songs** (commercial recordings, private release) and the MVSEP reference stems. They may be used only as
  private evaluation contexts on the owner's PC, never as training data.
- **Outputs of any third-party generator**, including the commercial-allowed ones named in DJAI-302. Training on them would make
  our model a copy of theirs, which the owner ruled out. The non-commercial ones (MusicGen and its variants, JASCO, MelodyFlow,
  MuLaCover and the rest in the lessons) are excluded twice over.
- **Pixabay**: "Pixabay content (including AI-generated) can't be used to train machine learning models or incorporated into AI
  generation tools" ([Pixabay, 6 Oct 2025](https://pixabay.com/blog/posts/intellectual-property-explained-441/)).
- **Splice and most sample packs**: no AI training ([Splice FAQ](https://intercom.help/splice-b7a2d5b83f2e/en/articles/8652642-splice-sounds-licensing-faq),
  per `docs/REMIX-RESEARCH.md`); 99Sounds: no redistribution (`docs/SOUND-LIBRARY.md`).
- **Research-only sets**: MUSDB18 and HQ, MedleyDB, MoisesDB, DSD100, Cambridge-MT, Slakh and Lakh MIDI, Jamendo and the
  datasets built on it (mostly NC or ND), YouTube-based sets (AudioSet, MusicCaps), Song Describer audio
  (`docs/stems/LICENCE-SAFE-SET.md` has the evidence for most of these).
- **Any NC, ND or SA item**, on any site, and any Freesound sound whose uploader chose anything other than "No additional
  preferences".
- **Internet Archive items labelled CC0 or CC BY by people who are not the artists** (famous recordings re-uploaded).
- **Anything we could not read the licence of.**

### 4.4 How the data is held

- Audio stays outside Git: the owner's PC or a private store. Weights go to a private draft release
  (`djai-private-gen-weights-<date>`), never the artifact or Git, as `tools/runpod/jobs.json` does for stems.
- A data index (no audio) records every file's source, licence, uploader preference, sha256 and split. It decides what a pod
  may download. Splits are by **source** (artist, uploader, kit, seed), fixed by a hash before any number is computed, so no
  artist appears in both training and test.
- Pods get precomputed latents and condition arrays, not raw audio, where possible (section 3.3).

---

## 5. Evaluation

The project's lesson stands: "the judge cannot hear musical" (DJAI-289). Machine checks only stop bad output. **The owner's
ear is the final gate** for every step that would reach a customer.

### 5.1 Our own checks on every generated clip (they also run in production)

| Check | Tool we have | Pass line (first guess, uncalibrated) |
|---|---|---|
| Tempo and downbeats | `grid.py`, `downbeat.py`, then `gridlock.plan` and `alignment_error_ms` | lock plan `ok`; downbeats within 5 ms after locking (grid lock measured 3 ms on clicks) |
| Chords | `music/chords.py` on the non-drum parts, compared with the sheet | 85 % of beats with the right root and quality (REMIX-RESEARCH section 5 used 85-90 % for vocal notes in scale) |
| Drums | `leadsheet.drums_from_stem` on the drum part, compared with the drum grid | onset F1 at least 0.8 at plus or minus one step |
| Key | the engine's key finder | same key, or relative key when asked |
| Loudness and peaks | `loudness.py`, the master's true-peak measure | within 1 LU of the target; never over the -3 dBTP ceiling after the master |
| Spectrum continuity | `ears/spectrum.py` (on the bridge branch, DJAI-295) | no empty band that the plan did not ask for |
| Loop seam | `intro.loop_seam` | no click at the loop point |
| Fit in the mix | `ears` critique and `listener` on the join it sits in | no new blocking finding |

Any failure: the clip is dropped and Stage 1 renders that part. The reason is written down.

### 5.2 Quality checks during development

- **Autoencoder**: multi-resolution mel distance and SI-SDR on held-out clips; the owner hears 10 reconstructions against
  their originals. An autoencoder he can hear through is a stop.
- **`hear/`** (DJAI-298, being built on `claude/agent-ears-20261116`): `describe` and `timeline` for what plays per bar;
  `compare` against licence-clean genre references, in words; `realness` as a heuristic "recorded or made in code" reading. It
  is a heuristic, not a probability.
- **Production quality axis** from `ears/learned.py` (CC BY weights, already in the tree; it catches gross damage but did not
  rank DJ work on 5 Nov).
- **Distribution distance**: a Fréchet distance between embeddings of generated and held-out real loops, with an embedding we
  may use commercially (the Cnn14 tagger, CC BY weights). Only to compare our own versions with each other.

### 5.3 Copy check (memorisation)

Before any output ships, and on every evaluation set: nearest neighbour of each generated clip in the training set, by Cnn14
embedding and by a chroma-and-onset fingerprint. A clip too close to any training clip is dropped, and the threshold is set
from the distances between unrelated training clips. Small models trained for many passes over small data do memorise; this
check is not optional. We also publish the training-source list if CC BY data is used.

### 5.4 Held-out tests

- Held-out sources: Freesound uploaders, FMA artists, commissioned kits and Stage-1 seeds that never appear in training.
- Control probes: 200 Stage-1 renders with known chords and hits, to measure obedience (section 5.1 numbers).
- In-the-mix test: 10 real joins from the private test songs, rendered on the owner's PC with Stage 1 and with Stage 2 beds.
  Test songs never leave his machine and never train anything.

### 5.5 The owner's ear

The same pattern as the stems `listen-render` job: a private draft release with clips and a listening sheet.

- 20 clips per gate. For each lead sheet: Stage 1 and Stage 2, in random order, names hidden; a real reference where one exists.
- He rates 1-5 and may add words. About 15 minutes.
- Pass lines are his to set. Suggestion: he prefers Stage 2 on at least 13 of 20, and rates at least 4 on at least 15 of 20.
- Nothing reaches a customer mix until he says yes, and then only for the kinds and genres he heard.

---

## 6. Phased plan, budgets and decisions

Prices: A5000 US$0.27 an hour Secure (`docs/GPU-TEST.md`), A40 US$0.59 Secure ([pricing](https://www.runpod.io/pricing),
16 Nov). Hours are estimates, uncertain by a factor of 2. Every paid run goes through the allow-listed runner
(`tools/runpod/runner.py`) with a read-only run first, a per-run cap and self-deleting pods, as for the stems fine-tune. The
stems budget in `tools/runpod/budget.json` (US$24 total) is **not** for this; the generator needs its own cap from the owner.

| Phase | What | Gate to pass before the next | GPU budget (US$) | Other cost | Calendar |
|---|---|---|---|---|---|
| **P0** | Stage 1 composer, renderer and `export_example` (parallel agent); evaluation harness of 5.1 on CPU | Owner hears 10 Stage-1 intros, beds and a bridge and says which are usable | 0 | 0 | 1-2 weeks |
| **P1** | Stage 2 code (autoencoder, flow model, conditions, data loader) with tests; CPU rehearsal of a tiny model on 1 hour of renders; data index; counting Freesound and FMA candidates through their APIs (no training) | Tests pass; the CPU rehearsal loss falls; the data list with sizes goes to the owner | 0 | A free Freesound API key | 1-2 weeks |
| **P2: first paid step** | (a) Smoke run on one A5000: install, data download, 30 training steps, resume round trip, no weights back. (b) Autoencoder pilot: about 15 A5000-hours on 50 h of renders and CC0 loops | (a) all steps pass. (b) mel distance and SI-SDR on held-out clips; the owner hears 10 reconstructions | (a) at most **1**; (b) at most **5** | 0 | 2-3 days |
| **P3** | Flow-model pilot: one genre (house or afro house, 118-128 BPM), 4-bar loops, drums and music parts, trained on renders and CC0 loops; about 40 A5000-hours | Control probes meet 5.1; copy check clean; owner's blind test of 20 clips against Stage 1 (he may say "not yet") | 10-25 (one redo included) | 0 | 1-2 weeks |
| **P4** | Full autoencoder (60-150 h) and flow model (300-500 h) on all approved data, 2-4 genres, per-part stems; optional GPU labelling of FMA tracks (chords and drums from separated parts: about US$0.10 per audio hour on an A5000, `docs/GPU-TEST.md`) | 5.1 and 5.3 pass on held-out sources; owner's blind test passes his lines | 100-400 (the high end includes one redo of the flow model and labelling all 970 h of FMA, about US$97) | 0 | 2-4 weeks |
| **P5** | Commissioned pilot: 10 kits with stems and MIDI under a written buy-out, in the genres no free source covers (khaleeji or Egyptian pop percussion, amapiano, trap). Fine-tune and "learned producer" pairs | Kits pass the licence check; fine-tune beats P4 in his blind test for those genres | 20-60 | **500-1,500** for 10 kits (estimate, section 4.2) | 2-6 weeks |
| **P6** | Speed: fewer steps by distillation, CPU timing on the product server, wiring behind an off-by-default flag, per kind and genre he accepted | CPU time per clip measured; nothing over budget; his yes per kind | 20-60 | 0 | 1-2 weeks |

Totals: **P2 to P4 about US$120 to US$450** of GPU. With P5 and P6, about **US$650 to US$2,100**, most of it data, not compute.
Stop rules: any gate that fails stops the next paid phase until the owner decides. No phase starts without his written budget.

The optional labelling in P4 runs the product's stem separator on FMA tracks only to read chords and drum hits. Those weights
carry the licence risk the owner accepted for the product (DJAI-182, DJAI-185). The separated audio is never a training target;
only the derived numbers are kept. If he prefers no third-party weights anywhere near training, chords can be read from the
full mix and drums from our own band-split onsets, with noisier labels.

### Decisions only the owner can make

1. **Direction.** D2 (own autoencoder and flow model, loops, few genres), or D1 (cheap neural instruments only), or Stage 1 only
   for now.
2. **Data list** (section 4.2). In particular: may we use CC BY material, which means publishing the list of training sources?
3. **His own productions** as training data, where he holds every right.
4. **Commissioned kits**: yes or no, how many, which genres, and who drafts the contract (training rights and commercial
   outputs written in). A lawyer should read it.
5. **GPU budget per phase**, and a cap separate from the stems US$24. First request: **US$6 for P2** (US$1 smoke plus US$5
   pilot), the same size as one stems run.
6. **Card and cloud.** Stay on Secure Cloud under US$0.60 an hour (A5000, A40), or allow Community Cloud for training on public
   data only (cheaper, e.g. A5000 about US$0.16, [comparison](https://computeprices.com/providers/runpod)). No customer audio is
   ever involved in training, so this is a cost and trust question, not a privacy one.
7. **First genres** for P3 and P4.
8. **Listening time**: about 15 minutes per gate (20 clips).
9. **Legal review** of the data list and the output policy before any Stage 2 output reaches a paid mix.
10. **The output mark** (DJAI-301) stays on every delivered mix, generated parts included. Recommended: yes.

---

## 7. What this document is not

- Not code. The two stubs in section 2.2 show shapes only.
- Not a promise of quality. Every quality statement in section 3.4 is a judgement.
- Not a licence opinion. Section 4 records what each source says on the date read, with links. A lawyer decides.
- Not a spend. Nothing here was run, rented or downloaded beyond reading web pages on 16 November 2026.
