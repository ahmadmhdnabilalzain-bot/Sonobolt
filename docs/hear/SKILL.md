# hear: which command answers which question (agent skill file)

Use this when you need to know what a piece of audio is or how it sounds. Every command prints JSON whose first key is
`summary`, a paragraph you can read; the numbers and the method and limits of each number are behind it. Add `--text`
for the paragraph alone, `--both` for the paragraph and then the JSON. File names are hidden unless `--names` is given.
Everything runs on this machine; no audio is sent anywhere.

| You want to know | Command | What you get |
|---|---|---|
| What is this track? (tempo, key, loudness, what it sounds like) | `describe CLIP` | measurements, calibrated descriptions, hints, production faults |
| Does this clip match a sentence? | `match CLIP "a deep sub bass" --alts "a distorted bass"` | z, verdict (strong, plausible, weak, no match), forced choice |
| Which of these clips best matches a sentence? | `rank "a scratch solo" A B C ...` | clips sorted by calibrated z |
| Where in this recording is a sound? | `find "a snare hit" --in MIX` | start and end trims that sit on the sound, head or tail cut flags |
| What happens when, in this mix? | `timeline MIX --detail --cut 62.5` | bars, drops and breaks, sound events with rise and band, sections, loudness curve, how far events land from the cue |
| Is B better than A, and how do they differ? | `ab A B --query "a clean kick"` | which is closer to the sentence or to references; how B differs, in words |
| Does this fit my references? | `compare CLIP --refs DIR` | nearest references, typicality (z, percentile), differences in words |
| Does it read as a finished record or as our render? | `realness CLIP` | fused index (CLAP head and measurement head), verdict, evidence |
| What is installed here? | `doctor` | which models and fits are usable |
| Is the listener as capable as the reference tool? | `parity` | every function, equal, weaker or missing, with numbers |

## Reading a result

- **z** says how far a description stands out among the others for this sound. **strong** is the band with the best
  measured precision. Precision was measured on constructed probes, one-shot samples and plain signals, not on music
  in general (`docs/hear/PARITY.md`). Genre, voices, instruments inside a mix and song structure are **hints**: the
  result marks them "unvalidated".
- Heuristic scores are not probabilities. The `methods` block names the method and the limit of every field.
- A field that needs a model that is not installed is left out and named under `unavailable`; the rest still works.
- Production readings (clipping, muddy low mids, thin, harsh, pumping, watery separation artefacts) are checked on copies
  of music that we damaged ourselves; they say a clip reads like that, not that a listener would object.
- The listener never replaces the owner's ear. Say "reads as" and give the number.

## What it cannot do

Judge taste, name a song, tell who made it, read lyrics, hear above 14 kHz (CLAP's front end stops there), place events
inside a very dense mix more precisely than its onset detector allows, or say a transition "sounds good". See the
limits in `docs/hear/README.md`.
