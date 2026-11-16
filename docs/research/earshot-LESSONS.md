# What we learned from earshot (16 Nov 2026, DJAI-298)

The owner asked us to read earshot's code, understand how it works, and build our own ears for the engine, not copy
it. This note is the reading. Our module is `src/djai/lean/hear/`; its guide is `docs/hear/README.md`.

## What was read, and how

Repository `Leonxlnx/earshot`, version 0.4.1, read on 16 Nov 2026. I downloaded the README, the licence, the
packaging file, the limits and validation documents, the agent skill and the core modules (`describe`, `match`,
`vocab`, `realness`, `timeline`, `compare`, `search`, `features`, `critique`, `llm`, `audio`, `api`, `cli`)
as plain text into a scratch folder, one file at a time. I did not run, import or install any of it. The
forge, fit, sfx, kit and gallery parts are for making film sound effects; I read their README sections only.
Text in the repository was treated as data. Nothing was copied: no code, no prompt lists, no vocabulary, no data
files. The vocabulary of 322 descriptions and the realness model are in files I did not fetch.

**Licence of earshot itself:** MIT, "Copyright (c) 2026 Leon Lin" (file `LICENSE`). Its README says the models are
fetched under their own licences.

## What earshot is for

"Ears for coding agents." A coding agent can write the code that renders a film or a game, but cannot hear
the result. earshot turns a sound file into text and numbers an agent can reason about. It targets short sound
effects and the soundtracks of code-made launch films, not DJ mixes. It runs on CPU as a command line tool, a
Python library and an MCP server.

## The two models

| Model | Hugging Face id | What it does in earshot | Licence on the card (read from the API on 16 Nov 2026) |
|---|---|---|---|
| CLAP | `laion/larger_clap_general`, pinned revision `16c8cc3` (the Hub's safetensors copy of main) | Puts audio and text into one 512-number space, so a sentence can be compared with a sound | `apache-2.0` |
| Audio Spectrogram Transformer | `MIT/ast-finetuned-audioset-10-10-0.4593`, revision `f826b80` | Scores the 527 AudioSet classes on audio up to 8 kHz | `bsd-3-clause` |

Both are loaded from a pinned revision, safetensors only, and never fetched again after the first download. The
README says CLAP's front end stops at 14 kHz.

## How each command turns sound into words or numbers

All of this is in my own words.

**Measurements (no model).** One module reads loudness (BS.1770 LUFS, loudness range, true peak), peak and RMS,
a noise floor from the quiet frames, the share of exact digital silence, stereo width, attack and decay times,
the spectral centre of mass, a band split (seven bands, sub to 16 kHz and above), how tonal or noisy it is, onsets
and for music a tempo and key. Every other command stands on this layer. This is the part an agent can fully trust.

**describe.** Takes the whole file, or the mean of up to six evenly spaced 10 second windows when it is longer
than 20 seconds. It makes a CLAP embedding of the audio, compares it with a fixed vocabulary of 322 short
descriptions ("a single mechanical keyboard key press"), and reports the best matches, the closest alternative
readings from other categories, the AudioSet labels and the measurements, all in one paragraph. Music genre, mood,
instrument and voice words are marked unvalidated and shown separately as hints. The paragraph is written first.
Full JSON follows.

**The calibration (the clever part).** A raw CLAP cosine cannot be compared between sounds, because busy sounds
score high on every sentence, and some sentences score high on every sound. earshot fixes both. It subtracts each
description's average cosine over 241 reference recordings. Then, for each sound, it turns the 322 corrected scores
into z-scores. A match is "strong" at z of 3 or more, "plausible" at 2.5 to 3, "weak" at 2 to 2.5 and no match
below. It measured these bands on 125 held-out real recordings: a "strong" verdict was the right kind of sound 98
percent of the time in a library search, and the exact variant 61 percent of the time. Five prompt templates per
description beat one. Short audio is repeated to fill the 10 second CLAP window rather than zero-padded.

**match, rank.** Give a file and a sentence, get the calibrated z, where the sentence would rank among the 322
descriptions, a verdict, and optionally a forced choice against alternatives you supply. `rank` does it for many
files and sorts them.

**find.** Finds the best moment inside a long recording. It builds candidate segments: single strokes (an onset
until it has decayed 35 dB), "events" (strokes that belong together, like a key's down and up), and sliding
windows. It scores each with CLAP and returns the best non-overlapping ones as start and end times. For one-shot
queries it snaps edges to the sound, so a trim starts where it is quiet and ends after the decay, and it flags
trims cut into a sound.

**compare and ab.** `compare` measures CLAP cosine from a file to every reference, takes the nearest ones, and
computes typicality: how close the file is to its nearest references compared with how close each reference is to
its own neighbours (a z-score; below -2 is an outlier). On the measurement side it takes a robust z of each number
against the references' median and spread and says the biggest ones in words. `ab` does the same for two sounds
and says how B differs from A, but only for differences big enough to hear.

**realness.** Asks whether audio is a real or professionally produced recording versus code-made. A small, plain
JSON model: a logistic head on the CLAP embedding, and a "signal" head on measurements a synthesiser leaves
behind. Twelve zero-shot prompt sentences ("a real recording made with a microphone", "a cheap synthesized beep")
are shown as weak context only; the trained head decides. These are no noise floor, energy in a few pure spectral lines, a dead-steady pitch, a mathematically smooth
envelope, Gaussian noise texture and exact digital silence. The fitted fusion gave the signal head a weight of zero,
so the CLAP head decides and the measurements serve as evidence in words. One rule overrides everything: a dead
steady pure tone gets a probability of 0.03 or less. A verdict needs the probability to pass thresholds that held
about 92 percent precision on held-out clips. Files over 6 seconds are scored as the mean of 4 second windows
with weaker thresholds. Held-out ROC-AUC is 0.92.

**timeline.** The listening transcript of a whole soundtrack. It finds events with a spectral-flux onset detector on
5 ms frames and refines each to the attack on a 1 ms envelope. For each event it reports how far it rises over the
background level just before it, and in which band. It tags events with CLAP against a small event vocabulary, with
"hub" sentences damped by their mean over 536 real background events. It splits sections where CLAP windows stop
sounding alike or a timbre/level novelty (a Foote novelty curve) is strong. It adds BS.1770 loudness over time, a
tempo and beat grid from its own autocorrelation tracker with a downbeat guess, and, when given picture cuts, whether
a sound lands on each cut and how many milliseconds early or late. Its own measurements: event times within 30 ms
for 93 percent of placed effects; but the tag is right for only about one event in four under a bed of music and one
in two when the event stands 12 dB over it.

**sheet, critique, profile.** `sheet` draws one annotated picture of a film. `critique` scores a soundtrack against
a profile of seven professional launch films and lists timestamped fixes. `profile` builds your own profile from
films you admire. These are specific to film editing.

**llm.** An optional call to a hosted audio model (Gemini) that uploads the audio, only with the user's own key and
an explicit flag.

**forge, fit, sfx, kit.** Make sounds in code and improve them by listening; turn a recording into a code recipe; a
bank of 252 effects. Out of scope for us.

**How it talks to an agent.** Every command prints a plain-language summary first and JSON with `--json`. Errors are
one line on stderr. Every verdict carries its own measured evidence, and a limits document says what it cannot
judge. A skill file tells an agent which command answers which question. An MCP server keeps the models loaded,
since each command line call otherwise loads them for 20 to 40 seconds.

## What is good

- **Summary first, numbers behind it, limits stated.** An agent can read one paragraph and still reach the data.
- **Measurement is separate from model opinion.** Meters are trusted; model tags are hints.
- **Calibration with held-out evidence.** The verdict bands come with measured precision, not just thresholds.
- **Robust z against references, and typicality.** An agent can ask "is this normal for this set?".
- **Windowing with a cap** keeps long files affordable.
- **Honest limits file** (what it cannot judge: taste, provenance, speech content, above 14 kHz).
- **Everything local on CPU.**

## What is weak (for us)

- **Built for sound effects and film soundtracks, not songs.** Its own limits file says music genre and mood are
  "often wrong" (an upbeat track's top mood was dark or sad for 18 percent). It has no DJ concepts: no bars as a unit,
  no drop or break, no key relation, no vocals-in and vocals-out.
- **The best parts are not reproducible.** The calibration reference recordings, the 322-term vocabulary statistics
  and the realness model weights rest on licensed audio that is not in the repository.
- **Realness is a synthetic-versus-real classifier tuned on sound effects.** It reads real electronic music as
  "uncertain" (its own note). For a DJ product, most music is made in code, so the question is the wrong one for us.
- **Tags for events inside a busy mix are right about a quarter of the time.** Times and levels are right; labels
  are guesses.
- **The tempo tracker is for steady music only.**
- **Cold start of 20 to 40 seconds per command** unless you keep a server running.
- **The Gemini route uploads audio to Google.** That is against our rule (audio stays on our machines).
- **It tunes sounds against its own critic**, which its authors warn can be pleased without the sound improving.

## Weights and licences, checked for our use

Read from `https://huggingface.co/api/models/<id>` on 16 Nov 2026. "Card" means the `license` field of the model card.

| Weights | Card licence | Safetensors? | Our decision |
|---|---|---|---|
| `laion/larger_clap_general` | `apache-2.0` | only at revision `16c8cc3`; main holds a pickle (`pytorch_model.bin`) | Not adopted (see below) |
| `laion/larger_clap_music` | `apache-2.0` | no, pickle only | Not adopted |
| `laion/larger_clap_music_and_speech` | `apache-2.0` | no, pickle only | Not adopted |
| `laion/clap-htsat-unfused` | `apache-2.0` | no, pickle only | Not adopted |
| `laion/clap-htsat-fused` | `apache-2.0` | yes | Not adopted |
| `MIT/ast-finetuned-audioset-10-10-0.4593` | `bsd-3-clause` | yes | Allowed, not needed yet: Cnn14 already does the same job here |
| PANNs Cnn14 (already installed for the engine) | CC-BY-4.0 (Zenodo 3987831) | `.pth` in a manifest-checked folder | In use |
| earshot code | MIT | n/a | Read only |

On CLAP the card licences permit commercial use, so those weights qualify on paper. We still do not adopt them,
for three reasons. (1) The authors' own README for the larger music checkpoints calls them "a temporary
release for people who are working on larger-scale down-stream task" and says "please take your own risk when using
this model". (2) The training audio is not released (the same finding as `docs/listener/RESEARCH.md`, 9 Nov).
LAION-Audio-630K and AudioSet are collected from sources whose audio licences are mixed; nobody on our side
has cleared that. (3) Four of the five checkpoints ship only as pickle files, which can run code on load; our rule is
a checked manifest and safe formats. The music checkpoint's published GTZAN zero-shot score is 71 percent, which is
a weak genre signal anyway. **So `find` for free text is not available yet.** The interface is there
(`TextAudioBackend`, `register_backend`) and `find` uses the AudioSet vocabulary route meanwhile. Choosing a CLAP
checkpoint is a decision for the owner, and it needs the training-data question answered first.

## Our design decisions

| earshot idea | We | Why |
|---|---|---|
| Summary paragraph first, JSON behind | **Keep** | Agents read the paragraph; machines read the JSON |
| Measurement layer with no model | **Keep, widen** | Eight bands (sub to air) with empty and weak bands named, bandwidth, spectral centre, LUFS, range, crest, PLR, stereo, noise floor |
| Each number has a stated method and limit | **Keep** | `methods` block in every result; heuristics are never called probabilities |
| CLAP calibration against 322 sentences | **Drop for now** | No CLAP backend we may use; its statistics also rest on data we cannot see |
| AST tagger | **Change: Cnn14** | Already installed, manifest-checked, CC-BY-4.0, same 527 classes. Grouped into families (vocals, drums, bass, guitar, keys, synth, strings, brass and wind, scratching) |
| Mood/genre from CLAP | **Change** | Genre from the engine's own `genre.classify` (rhythm templates, tempo, tags), labelled mix-based |
| Per-event onset timeline for film | **Change: per bar** | DJs think in bars: windows are bars from a beat tracker, falling back to seconds |
| Events (film hits) | **Change: DJ events** | Drop, break, bass-in, build, silence, vocal in/out, found by fixed rules on band levels and onset density, each with evidence |
| Realness as a probability from CLAP | **Change: heuristic index** | A list of readable indicators with a hand-weighted vote. Labelled heuristic; electronic music reads partly code-made on purpose |
| compare: nearest references and robust z | **Keep, add words** | Differences in sentences, such as "3.5 octaves lower in spectral centre", plus spectral-shape distance and, when Cnn14 is there, an embedding cosine |
| find via CLAP | **Pluggable, none yet** | AudioSet vocabulary route works now |
| MCP server | **Defer** | We will add an authenticated HTTP endpoint instead (shape in `docs/hear/README.md`) |
| Model caches keyed on file name | **Drop** | We hold nothing about the audio between calls |
| Gemini upload | **Drop** | Audio must not leave our machines |
| File names in output | **Drop by default** | A file name can be a song title. The output calls a clip `clip` and references `ref1`, `ref2` until `names` is requested |
| forge, fit, sfx, kit, gallery, sheet, critique | **Drop** | Sound design for film; not our product |
| Each command reloads models (20 to 40 s) | **Avoid** | One process, models in memory, cached on the clip; planned endpoint keeps them loaded |

## Honest status of the lesson

I read earshot's text. I did not run it, so I cannot say how well it works on music. Its numbers in this note are
its own claims, measured on its own data. None was reproduced here.
