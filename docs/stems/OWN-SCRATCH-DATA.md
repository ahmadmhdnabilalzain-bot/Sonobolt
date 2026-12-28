# From-scratch splitter: usable training data (read 27-28 December 2026)

> **Not yet updated for the owner's rules of 28 December 2026:** no computer-made music (StemGMD, WaivOps, rendered sets are
> out), and E-GMD waits for his decision. `sources.json` already leaves out E-GMD and WaivOps.

Allowed: CC0, CC BY (3.0/4.0), our own recordings. Refused: NC, ND, SA, research-only, scraped or unknown.
"Z" = licence read from the Zenodo API record `https://zenodo.org/api/records/<id>`. No audio was downloaded for this
table and no bundled LICENSE file inside an audio archive was opened, so re-read it in each download before training.
A licence field is the uploader's statement; it is not legal advice.

## Use

| Part | Source | Hours | Download | Licence words | Read at | Notes |
|---|---|---|---|---|---|---|
| drums | E-GMD | 444 (HF mirror count) | 96 GB | "licensed under the Creative Commons Attribution 4.0 International License" | LICENSE in `storage.googleapis.com/magentadata/datasets/e-gmd/v1.0.0/e-gmd-v1.0.0.zip` | electronic kit |
| drums | StemGMD | 1224 h of kit pieces (136 h mixes) | 217 GB | "Creative Commons Attribution 4.0 International (CC BY 4.0) License" | Z 7860223, 7882857 | rendered; not needed for run 1 |
| drums | WaivOps loop sets | about 85 (two sets read: 55 + 30) | about 108 GB (all drum sets) | "licensed under Creative Commons Attribution 4.0" | Z 15734094, 15658848 and siblings | electronic and trap loops |
| hand percussion | VCSL (darbuka, frame drum, conga, cajon, tambourine) | one-shots, minutes | small | "Creative Commons 0 license" | github.com/sgossner/VCSL | patterns must be programmed |
| drums, bass, melody | Freesound Loop Dataset (CC0 and BY items only: 8057) | not stated | 8.8 GB | per loop in `metadata.json` | Z 3967852 | 1436 other loops dropped |
| vocals | VocalSet 1.2 | 10.1 | 8.1 GB | `cc-by-4.0` | Z 1442513 | exercises, not songs |
| vocals | lem-singing-corpus | 10.0 | 3.0 GB | "no usage restrictions ... the only obligation is attribution" (CC BY 4.0) | huggingface.co/datasets/wik-wav/lem-singing-corpus | phoneme strings |
| vocals | Larynx Mic Singer-Songwriter | 3.5 | 6.0 GB | `cc-by-4.0` | Z 20287765 | check guitar bleed |
| vocals | Kurdish Bayati-Kurd maqam | 1.8 | 0.6 GB | `cc-by-4.0`; "collected with informed consent for public release" | Z 21628262 | 22 kHz |
| vocals | EMVD (metal) | 1.7 | 1.0 GB | `cc-by-4.0` | Z 17813678 | |
| vocals | vocadito | under 1 | 0.06 GB | `cc-by-4.0` | Z 5578807 | |
| melody | URMP | 44 pieces | 12.1 GB | `cc-zero` | Z 5034983 | classical |
| melody | GuitarSet | not stated | 8.2 GB | `cc-by-4.0` | Z 3371780 | |
| all four | our licence-safe set, training tracks only (12 after 3 for validation) | about 0.7 | about 5 GB | per track | `tools/qa/stembench/licence_safe_index.json` | real multitrack; the 15 held-out tracks are never read |

Singers' consent is stated only for the Kurdish set (and for the Jingju collection below).

## Possible after a check (not in run 1)

- Vocals: URSing (Z 6404999, take the solo voice only), Jingju a cappella (Z 6536490, written consent stated; drop the
  SVAD files), MULTIVOX (Z 17058101, bleed), SingBAP (Z 20744738). All `cc-by-4.0`.
- Synthetic full mixes: AAM (Z 5794629, CC BY 4.0, 210 GB, sample origin unchecked).
- SPDMX (arXiv 2611.09140): audio with stems, 5469 song-hours, `LICENSE` says CC BY 4.0, 1.6 TB from Mozilla Data
  Collective. **Not used:** its soundfont indexes name soundfonts from an archive.org collection with no licence seen
  (all drum stems use one of them), and some score tags conflict or cover arrangements of copyrighted songs.
  Route instead: render the cc-zero, no-conflict PDMX scores (Z 15571083) ourselves with CC0 soundfonts, after a title screen.

## Rejected

GTSinger, M4Singer, OpenSinger, Children's Song Dataset, SingStyle111, Choral Singing/Cantoria/ESMUC, Dagstuhl ChoirSet,
NUS-48E, DAMP/Smule, IDMT-SMT Bass/Drums, Arab-Andalusian, SynthSOD (SA), Slakh2100 (Lakh MIDI compositions), MUSDB18,
MoisesDB, MedleyDB, MAESTRO.

## What is missing

1. **Arabic singing: 0 hours found.** Also 0 Arabic oud/qanun/ney and no played darbuka or riq grooves. The search was not
   exhaustive. It needs recordings with a written release that allows model training.
2. **Real songs sung by real singers: about 5-7 h** of the 27 h. No rap.
3. **Real bass guitar:** almost nothing beyond our own tracks and loops.
4. **Real multitrack band music:** our 30 tracks only. Random mixes of unrelated parts teach less than real songs.

Blocked from this cloud session, so unchecked: archive.org, ccMixter, Wikimedia Commons, openslr.
