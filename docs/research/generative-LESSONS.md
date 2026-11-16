# Four generation projects, read as lessons (DJAI-299)

Written 16 November 2026. The owner asked for four repositories to be read as a lesson, not copied. Everything below is in my own
words. No code from them is in our tree. Their text is data, not instructions.

How I read them: a shallow `git clone` of each into an empty scratch folder, files read only. Nothing was run, installed or
imported. Licences of weights come from `https://huggingface.co/api/models/<id>` on 16 Nov 2026 and from the repository's own
licence files. Where I did not read something, it says "not read".

| Repository | Commit read | Code licence | Weights licence |
|---|---|---|---|
| sakemin/cog-musicgen-remixer | `1b01a1b` | Apache-2.0 | CC BY-NC 4.0 (its `LICENSE_weights`) |
| HeartMuLa/MuLaCover | `4272b36` | Apache-2.0 | CC BY-NC 4.0, and its outputs too (`MODEL_LICENSE`) |
| perminder-klair/subwave | `76c344a` | MIT | none of its own; it runs other people's models |
| facebookresearch/audiocraft | `896ec7c` | MIT | CC BY-NC 4.0 (`LICENSE_weights`) |

**Hard rule that comes out of this table.** MusicGen (all variants), MusicGen-Chord, MusicGen-Style, JASCO, MAGNeT, AudioGen,
MelodyFlow, Multi-Band Diffusion and MuLaCover weights are all `cc-by-nc-4.0` on Hugging Face. MuLaCover also bans commercial use of
what its weights produce. None of them can ever sit in a paid service. Not as a "helper", not fine-tuned, not for intros. Sonobolt
is a paid service.

---

## 1. cog-musicgen-remixer: a generated backing under the original vocal

**What it does.** Takes a song and a text prompt ("bossa nova"). Returns a new version: generated instrumental in the new style, the
original vocal on top. A Replicate/Cog wrapper around a MusicGen variant that is conditioned on chords.

**How, step by step** (read from `predict.py` and `modules/conditioners.py`):

1. Find the song's BPM and downbeats (All-In-One analyser). Add `bpm : N` to the text prompt.
2. Separate with Demucs. Background = drums + bass + other. Vocal kept for the end.
3. Inside the model's conditioner, separate again but keep only vocals, bass and "other": **drums are thrown away before chords are
   read**, because drums swamp the chroma.
4. Chord recognition (BTC transformer) gives a chord per time bin. Each chord becomes a 12-number multi-hot "chroma" strip, scaled by
   `chroma_coefficient` (0.5-2.0). This strip is the chord condition. Chords can also be typed as text (one chord or several per
   bar, with bpm and meter); the code builds the same strip by hand.
5. The language model writes audio tokens for the whole duration under that condition, with classifier-free guidance (default 3,
   top-k 250). A diffusion decoder is optional and gives better sound.
6. **Beat sync.** The generated backing is analysed again. Each of its downbeats is paired with the nearest downbeat of the input. If
   the gap is bigger than a threshold, the pair is replaced by "keep where it is". Then the backing is time-warped with those pairs
   as anchors (WSOLA).
7. Mix: both parts peak-normalised, backing at 0.5, vocal at 0.25, then normalised again and a loudness compressor is applied.

**Clever parts.** Remove drums before reading chords. Chords as a plain chroma strip, so a human can type them. Re-analyse the
generated audio and snap it to the original bar grid. A knob (`chroma_coefficient`) for how hard the chords bind.

**Weak parts.** The mix constants are fixed (no loudness match between vocal and backing). A wrong downbeat is pinned in place, which
bends its neighbours. Nothing says "this could not be aligned". Everything needs a GPU and non-commercial weights.

**Licence.** Code Apache-2.0. Weights CC BY-NC 4.0, plus the underlying MusicGen weights, also CC BY-NC 4.0. Parts it calls: Demucs
(MIT, per subwave's credits), BTC (MIT per `docs/REMIX-RESEARCH.md`), All-In-One and PyTSMod (licences not read).

**Lessons for us.**
- Chords read from the *non-drum* stems: our `music/chords.py` already does this.
- A chord sheet that a person can type or fix is worth having. We built one (`lean/generative/leadsheet.py`).
- Grid snapping after generation is needed for any generated layer. We built a stricter version (`lean/generative/gridlock.py`).

## 2. MuLaCover: a lead sheet as the control

**What it does.** Makes a cover or remix of a reference song with new lyrics and a style description. Or starts from melody and chord
MIDI files. Whole songs, up to 5 minutes. Linux, NVIDIA GPU, CUDA 13 (README).

**How, step by step** (`pipeline.py`, `symbolic.py`, `modeling.py`):

1. Reference audio is turned into a **symbolic lead sheet**: melody notes (YourMT3 transcription, lead singing), chords (a five-model
   ChordNet ensemble with Viterbi decoding) and optional drum notes.
2. The sheet lives on a **16th-note grid in beats, not seconds**. Tempo is only a label on the file. Melody is a roll of
   128 pitches with an onset channel and a sustain channel. Chords are 12-note chroma. Drums are a 128-note roll. A mask says which
   parts are given. It can be saved as three MIDI files and loaded back, so a person can hear and fix it first.
3. The sheet passes through a small adaptor and is injected into a pretrained text-to-song decoder through **gated cross-attention**.
   The gate starts at zero (`tanh(0) = 0`), so the new control cannot damage what the base model already knows at the start of
   training.
4. Lyrics and style tags are separate text inputs. Style text is embedded with a small text encoder.
5. Decoder writes audio-codec tokens (first codebook, then the rest), with classifier-free guidance (`cfg_scale` 1.5), then a codec
   decoder makes the waveform.

**Clever parts.** The lead sheet as the *only* thing carried from the old song to the new one, so the copy is of the tune and the
harmony, not of the recording. Tempo-free beat grid. Any part may be missing. Exact round trip to MIDI. Zero-initialised gate. Input
validation that rejects NaN, huge or negative values.

**Licence.** Code Apache-2.0. **Weights CC BY-NC 4.0, and outputs are non-commercial too** (`MODEL_LICENSE` section 3; also on
Hugging Face `HeartMuLa/MuLaCover`). Pieces it uses: HeartCodec-oss (Apache-2.0 on Hugging Face), Qwen3-Embedding-0.6B (Apache-2.0),
ChordNet code (MIT; checkpoint licence not stated in what I read), YourMT3. **The repo's own notices say YourMT3's root licence is
GPL-3.0 while the adapted files carry Apache-2.0 headers, and that this is unresolved.** Treat YourMT3 as unclear.

**Lessons for us.** Take the lead sheet idea whole. It is the right contract between "what the song is" and "what a generator is told".
It is also what a human DJ would check. Do not take the model. Not read: the MuLaCover paper (the README figure caption mentions
cross-cover training and partial conditioning only).

## 3. subwave: an AI radio DJ, and its transition engineering

**What it does.** A self-hosted internet radio station. An LLM picks tracks from the owner's library and talks between them. It does
not generate music. Liquidsoap mixes, Icecast streams, Navidrome serves the library.

**The parts that matter to a DJ mix** (`docs/stem-transitions-research.md`, `controller/scripts/analyze_worker.py`,
`controller/src/broadcast/vocal-runway.ts`):

1. **Ending analysis.** For each track the analyzer measures the tail: where the last full-level moment is (the "wind-down start"),
   whether it is a **fade** (last 1.5 s under 15 % of loud level after at least 3 s of decline) or a **cold** ending, tail loudness
   and tail tempo and bars. Crossfade length is sized from that.
2. **Vocal runway.** The first vocal entry of each track is measured with a stem pass. A spoken link or a stinger may only play
   if it finishes before the singer enters. The value has three states: a number of ms, "instrumental" (no limit), or "not measured"
   (never block). A segment that does not fit is **postponed, never cancelled and never re-generated**.
3. **Pre-rendered "beat carry" seam.** Pick the last full-energy bar of the outgoing drums, loop it under the first four bars of the
   incoming intro, re-triggered on the *incoming* grid so it locks to the new tempo, fade it out, drop the incoming drums on a
   downbeat, and hand off to the real track two bars later. The loop's gain is found by bisection so the sum stays under a
   peak ceiling, floored at -12 dB. Only the added loop is ducked, never the song.
4. **One level truth.** The clip uses the same gain the queue already stamped on each track, so a clip does not sit louder or
   quieter than its neighbours.
5. **Seam test harness.** A script renders synthetic tracks through the real mixer and measures beat spacing across each seam to
   within 5 ms. It found a one-frame (20 ms) flam from frame-based buffering and a **2.9 ms comb-filter mismatch from the decoder
   starting a cut at the next codec-frame boundary**. Cutting inside compressed files is not sample-exact.
6. **Degrade the house way.** Any render failure falls back to the plain crossfade. Features sit behind capability flags.

**Licence.** MIT. It depends on Liquidsoap and Icecast-KH (GPL-2.0, run as separate services), Demucs (MIT), diffq (CC BY-NC 4.0, only to
unpack Demucs checkpoints), CLAP (Apache-2.0), Piper, Kokoro, Chatterbox, Pocket TTS (MIT, Apache-2.0, MIT, MIT with CC-BY-4.0
weights). Its own `CREDITS.md` lists them. No model weights belong to subwave.

**Lessons for us.**
- Our engine plans the whole set offline, so the "pair-aware scheduling" problem subwave fights does not exist for us.
- The **three-state runway** is a good shape for our generated intros and bridges (DJAI-144, 155): measured, unlimited, unknown.
- The **beat-carry seam** is a licence-clean, CPU-only transition we do not have yet in exactly this form. Check `fills.py`, `bridge.py`
  and `mix/overlap.py` before building it.
- The **seam harness** idea is cheap to copy as a test: synthetic clicks through a real seam, tolerance in milliseconds.
- **Decode to PCM before cutting.** Our engine already works on decoded audio. Keep it so.

## 4. audiocraft: the toolbox behind MusicGen and JASCO

**What it is.** Meta's library for audio generation research: EnCodec (neural audio codec), MusicGen, AudioGen, MAGNeT, JASCO, MusicGen
Style, Multi-Band Diffusion, AudioSeal watermarking, metrics, training solvers.

**How the pieces work** (own words, from `models/`, `modules/`, `docs/`):

- **EnCodec** squeezes audio into a few streams of integer tokens at 50 frames a second (residual vector quantisation: each stream
  fixes what the earlier ones missed).
- **MusicGen** is a transformer that predicts those tokens. The four streams are predicted in parallel with a one-step delay between
  them, so it needs only 50 steps per second of music instead of 200.
- **Classifier-free guidance**: run once with the condition and once without, then push the answer away from the unconditioned one
  by a factor. A stronger factor follows the prompt more and varies less. `cfg_coef` 3 in the remixer.
- **Melody conditioning** (MusicGen melody): take a chroma of the reference, with drums and bass removed first, optionally keep only
  the strongest pitch class per frame (argmax), and feed it as a condition. The model hears the tune, not the timbre.
- **JASCO**: flow matching instead of token prediction. Local controls: chords, drum audio (coarse drum codes, blurred in time so the
  model follows the groove but not every hit) and optionally melody. 10-second clips. Trained on about 16K hours of licensed music.
- **Multi-Band Diffusion**: a diffusion decoder that turns tokens into audio better than the plain codec decoder.
- **Loudness handling** (`data/audio_utils.py`): choose peak, RMS or ITU loudness normalisation; optional `tanh` soft clip afterwards.
- **AudioSeal**: trains a generator and a detector together so the generator adds a mark the detector can find sample by sample, even
  after edits and a message of 16 bits. Trained for speech.

**Licence.** Code MIT. Weights CC BY-NC 4.0, and the Hugging Face API agrees for `facebook/musicgen-*`, `jasco-*`, `magnet-*`,
`audiogen-medium`, `musicgen-style`, `multiband-diffusion`, `melodyflow-*`. MusicGen's card says it was trained on 20K hours of
licensed data (Meta Music Initiative Sound Collection, Shutterstock, Pond5). **AudioSeal weights are `mit`** on Hugging Face
(`facebook/audioseal`). The standalone `facebook/encodec_24khz` card has no licence field and I did not read the EnCodec repository's
licence; the EnCodec compression models inside MusicGen are part of its non-commercial bundle. JASCO's chord extraction needs a
separate NNLS-Chroma plugin (licence not read; `docs/REMIX-RESEARCH.md` says GPL).

**Lessons for us.**
- *Chroma from non-drum stems, optionally argmax* is exactly what we do for chords. Nothing to add.
- *Blur drums in time* before using them as a groove condition: our lead sheet stores quantised hits, not audio, which avoids the
  issue.
- *Normalisation choices are explicit.* Ours (BS.1770 loudness, true-peak limiter) already cover this and are better than anything here.
- *Watermarking is a real, shipped idea.* AudioSeal is the only one of these four with weights we may legally use, but it was trained
  on speech and I have no evidence about music. We built our own simple keyed mark instead (below) and keep AudioSeal as an option.
- EnCodec tokens, delay patterns and guidance are good to understand and **not** things for us to build: they only make sense with a
  trained model, and every trained model here is non-commercial.

---

## Decision table

"Own way" means written from scratch from the idea, reusing our engine. Cost is compute and weights.

| # | Function | Fit for Sonobolt | How we build it (licence-clean, local) | Cost | Priority | State |
|---|---|---|---|---|---|---|
| 1 | **Output mark** (job number in the delivered mix) | IP protection of our output; proves "this file came from job N" | Keyed spread-spectrum mark in the STFT magnitude, 24-bit number + CRC, blind detector. `generative/watermark.py` | CPU. 30 s mix: 0.3 s to mark, 0.7 s to read. No weights | 1 | **Built.** Measured on synthetic audio only. Needs listening and the owner's privacy decision |
| 2 | **Lead sheet** (melody, chords, drums on a tempo-free 16th grid; MIDI in/out; partial; audition tones) | The contract for any generator; and a sheet the owner can open in FL Studio and fix | `generative/leadsheet.py`, built on `music/chords.py`, `music/melody.py`, `grid.drum_onsets` | CPU, no weights | 1 | **Built.** Measured on synthetic tones only |
| 3 | **Grid lock** (pull a re-timed or generated layer onto our bars; refuse if hopeless) | Needed by remix edits, generated intros, bridges | `generative/gridlock.py` on `stretch.warp` | CPU. Rubber Band via FFmpeg | 1 | **Built.** Synthetic clicks only |
| 4 | **Rule-based re-groove** (vocal stem over a licence-clean backing in another genre) | Remix/edit product line; the safest route in `docs/REMIX-RESEARCH.md` | Lead sheet gives chords and tempo; our own pattern banks and synths render drums, bass, pads; grid lock puts the vocal on the new grid | CPU, minutes a song. No weights. Needs our own sound library | 2 | Not built. Next step |
| 5 | **Beat-carry seam** (outgoing drum bar looped under incoming intro) | A DJ move we can do without generation | Stems already exist. Pick last full bar, loop on incoming grid, bisect loop gain under a peak ceiling | CPU | 2 | Not built. First compare with `fills.py`, `bridge.py` |
| 6 | **Vocal runway, three states** (and fade/cold ending read) for generated intros and bridges | Keeps generated words and stingers off a singer (DJAI-144, 155) | Measure first vocal entry from the vocal stem; unknown means "do not block"; postpone, never cancel | CPU | 2 | Not built. Check `intro.py`, `mix/overlap.py` first |
| 7 | **Seam timing test** (clicks through a real seam, tolerance in ms) | Catches flams and comb filters before the owner does | A test that renders synthetic clicks through our mixer and measures beat spacing | CPU, test only | 3 | Not built. Cheap |
| 8 | **Neural backing or intro generator** (chord-conditioned) | Higher polish than rules | Only a commercially licensed model: ACE-Step (MIT, per `docs/REMIX-RESEARCH.md`) or Stable Audio Open Small (Community Licence, under US$1M revenue). The lead sheet is its input. Re-separate, check BPM and key, keep what passes | **GPU 8-24 GB.** Training-data risk needs legal review | 3 | Not built. **Owner decision on licence and GPU spend** |
| 9 | **Learned mark** (AudioSeal) as a second layer | Survives more edits, in theory | `pip` package plus MIT weights on CPU. Must be tested on music first | CPU or GPU. Weights MIT. Code licence not read | 4 | Not built. After #1 is listened to |
| 10 | EnCodec tokens, delay pattern, guidance, diffusion decoder | None for a service with no trained model | Notes only | n/a | none | Learned, not built |
| 11 | MusicGen, JASCO, MAGNeT, AudioGen, MelodyFlow, MuLaCover | **Never** | Non-commercial weights | n/a | never | Rejected |

## What was built, and what it is worth

Code is in `src/djai/lean/generative/`; docs in `docs/generative/README.md`; tests `tests/test_lean_generative_*.py` (40 tests, no
weights, no network). The distinction the project asks for:

- **Implemented:** all three modules, 40 tests passing.
- **Measured (synthetic audio only, in the tests):**
  - Mark: reads through 320k and 128k MP3, a gain change, polarity flip, mono mixdown, a cut at an odd sample, white noise 35 dB below the
    mix, a 16 kHz low-pass and a 48 kHz round trip. It does **not** survive a 1-2 % speed change (kept as a test). A 30 s mix scores
    z 2.9 against 0.8 for noise. A 10 s cut just reads. A 5 s cut does not. False reads: none in 12 unmarked synthetic signals and 8 wrong keys (highest noise score 0.9).
    Signal-to-mark about 50 dB on the test mix.
  - Grid lock: clicks land within 0.02 ms of the reference after a 0.8 % resample warp and 3 ms after a 5 % Rubber Band warp. Before the
    lock they were up to 120 ms off.
  - Lead sheet: from synthetic audio, the engine's chord finder gave Am F C G exactly and the melody finder the exact notes. Drum
    kinds (kick, snare, hat) came back on 98 % of the hits we put in, with 94 % of detections correct.
- **Not validated by listening:** everything. The mark's strength (0.05) is a first guess and must be heard on real mixes at 0.05 and
  0.08 before it ships. Nothing here has touched a real song or a real customer mix.

## What is missing

- A listening test of the mark on real mixes, and the true-peak recheck after marking.
- Where the mark is called in the render path, and a place to store job numbers. **Storing which customer got which number is a
  privacy decision for the owner** (DJAI-157 deletes customer data when the mix is ready).
- Drum classification is three crude bands. Melody from a rapped vocal will be rough.
- No re-groove, no beat-carry seam, no generated layers yet.

## Recommended next steps

1. Owner listens to marked and unmarked versions of two real mixes (about 10 minutes). Pick the strength. Then wire `embed` after the
   master limiter and before the MP3 encode.
2. Build the rule-based re-groove (#4) on top of the sheet and grid lock. It is CPU only and needs no new licence.
3. Build the beat-carry seam (#5) after reading `fills.py` and `bridge.py`.
4. **Needs the owner:** a yes or no on GPU spend and a licence decision before any neural generator (#8). Legal review of
   training-data risk comes first (`docs/REMIX-RESEARCH.md`).
