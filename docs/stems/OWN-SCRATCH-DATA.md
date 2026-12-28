# From-scratch splitter: usable training data (read 27-28 December 2026)

**Owner's rules (28 December 2026):** only real recordings and human performances whose licence allows commercial use.
No computer-made or rendered music. Nothing bought. Training mixes ARE assembled by us from real parts (a real singer
over another real instrumental recording); that is mixing, not composing by program.

"Z" = licence id read from `https://zenodo.org/api/records/<id>` on 28 December. No bundled LICENSE file inside an audio
archive was opened, so re-read it in each download. A licence field is the uploader's statement, not legal advice.

**Arabic singing: 0 hours. Arabic oud, qanun, ney: 0. Played darbuka or riq grooves: 0.**

## Singing (about 31 h; the second list's total, VocalSet and others counted)

| Source | Hours | Licence | Address | Note |
|---|---|---|---|---|
| VocalSet | 10.1 | CC BY 4.0 (Z) | zenodo.org/records/1442513 | exercises, not songs |
| JaCRC (Chinese opera) | about 9 | CC BY 4.0 (Z); "All the artists... manifested their written consent" | zenodo.org/records/6536490 | excluded recordings named in its text are research-only; drop SVAD files |
| URSing (pop) | 4.1 | CC BY 4.0 (Z) | zenodo.org/records/6404999 | take the solo voice only |
| LM-SSD (pop) | 3.5 | CC BY 4.0 (Z) | zenodo.org/records/20287765 | close microphone only |
| Kurdish maqam, 13 singers | 1.8 | CC BY 4.0 (Z); "informed consent for public release" | zenodo.org/records/21628262 | 22 kHz |
| EMVD (metal) | 1.7 | CC BY 4.0 (Z) | zenodo.org/records/17813678 | |
| vocadito | under 1 | CC BY 4.0 (Z) | zenodo.org/records/5578807 | |
| lem-singing-corpus (not on the second list) | 10.0 | "only obligation is attribution" (CC BY 4.0) | huggingface.co/datasets/wik-wav/lem-singing-corpus | recorded phoneme strings of a voice bank; not in the 31 h |

Consent is stated only for JaCRC and the Kurdish set.

## Drums and hand percussion (about 5 h, without E-GMD)

| Source | Hours | Licence | Address |
|---|---|---|---|
| BRID (Brazilian percussion) | 2.2 | CC BY 4.0 (Z) | zenodo.org/records/14051323 |
| 4-way tabla | 1.6 | CC BY 4.0 (Z) | zenodo.org/records/24908253 |
| DynamicPercussion | not stated | CC BY 4.0 (Z) | zenodo.org/records/3780109 |
| VCSL one-shots (darbuka, frame drum, conga, cajon) | minutes | CC0 | github.com/sgossner/VCSL |
| Freesound Loop Dataset, CC0 and BY items | not stated | per loop | zenodo.org/records/3967852 (how each loop was made is not stated: check before use) |
| **E-GMD: the owner decides** | 444 | CC BY 4.0 | storage.googleapis.com/magentadata/datasets/e-gmd/ . People played it; the sounds come from electronic kits |

## Melody, bass, full songs

| Source | Hours | Licence | Address | Note |
|---|---|---|---|---|
| EG-IPT | 28 | CC BY 4.0 (Z) | zenodo.org/records/15205644 | one guitar, playing techniques |
| GuitarSet | not stated | CC BY 4.0 (Z) | zenodo.org/records/3371780 | |
| URMP | 44 pieces | CC0 (Z) | zenodo.org/records/5034983 | classical |
| FSD50K | per clip | CC0 and BY clips only | zenodo.org/records/4060432 | filter each clip |
| Bass, all sources | up to 0.6 | | | no 808 at all |
| AlbumDB, 10 songs, real multitrack | about 0.7 | CC BY 4.0 (Z) | zenodo.org/records/19683001 | 9 of them are already in our 30 |
| Our 30 licence-safe multitracks | 1.8 (training half about 0.9) | per track | `tools/qa/stembench/licence_safe_index.json` | 15 are the test and are never trained on |

## Real songs without singing (for mixing real vocals over)

Counts reported by the first search; the addresses answer, the counts were **not re-checked here**.

| Source | Amount | Licence | Address |
|---|---|---|---|
| FMA | CC0 or CC BY: 8,049 tracks, 553 h; of them instrumental 2,209 tracks, 150 h | per track, declared by the uploader | metadata: os.unil.cloud.switch.ch/fma/fma_metadata.zip (358 MB) |
| JamendoMaxCaps | instrumental, about 5 % CC BY, about 1,260 h (extrapolated) | per track | huggingface.co/datasets/amaai-lab/JamendoMaxCaps |

An "instrumental" tag can be wrong, so each track needs a voice check before use.

## Ask first, or refused

Ask: ROD (17851882), HAR (8252222), Berklee BISA darbuka pack.
Refused: StemGMD, WaivOps, SPDMX, Slakh, AAM and rendered PDMX (computer-made); Good-sounds, Jingju part 2, SB 1.0
Turkish (NC); SingStyle111, GTSinger, M4Singer, OpenSinger, Children's Song Dataset, Choral Singing/Cantoria/ESMUC,
Dagstuhl ChoirSet (NC); NUS-48E (unknown origin); HHDS (commercial vocals inside); MUSDB18, MoisesDB, MedleyDB,
MAESTRO. Not reachable from this session: archive.org, ccMixter (refuses scripts), Wikimedia Commons, openslr.

`tools/stemtrain/scratch/sources.json` predates the second list: it lacks JaCRC, URSing and the percussion sets and has
no FMA or Jamendo fetcher.
