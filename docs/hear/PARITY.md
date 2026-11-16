# hear against earshot: the parity table (DJAI-311)

The owner asked (DJAI-311): "by code, you should be able to decide if they are actually equivalent in what they can do
before testing. So, did you actually compare?" This is the comparison, made function by function, and the gate that
re-checks it in code (`python -m djai.lean.hear parity --text`, `tests/test_lean_hear_parity.py`).

**Answer in one paragraph.** On 16 Nov 2026 before this change we were not equivalent: of 88 functions and sub-steps
of earshot 20 were equal, 12 weaker, 50 missing and 6 are film sound
design that we do not need. The missing ones were everything that rests on a text-and-sound embedding model (calibrated
descriptions, match, rank, find inside a recording, typicality, ab, the embedding head of realness, event tags,
sections). After this change: **69 equal, 10 weaker, 3 missing, 6 out of
scope.** "Equal" means the same function exists in our code and was exercised; it does not mean it works as well on music.
Section 4 says how well, with numbers, and which parts of it are weak.

## 1. How the comparison was made

- earshot (`Leonxlnx/earshot`, 0.4.1, MIT) was read again on 16 Nov 2026 as untrusted data: nothing was run, imported,
  installed or copied (no code, prompts, vocabulary or data). The codeload tarball could not be fetched in this session
  (GitHub access to that repository was not enabled for the session and `add_repo` was refused), so its public file pages
  were read instead. `describe`, `match`, `search` (rank and find), `compare` (compare and ab), `features` and the MCP tool
  list were read in full or by function; for `vocab`, `realness` and `timeline` only function and constant lists were
  extracted, so their sub-steps rest on the earlier reading in `docs/research/earshot-LESSONS.md`.
- A row is **equal** when the function exists in our code and was exercised (on fixtures here, or when the figures were
  fitted), **weaker** when it exists but is smaller, rests on less evidence or is unmeasured (the note says how), **missing**
  when absent, **out of scope** when it exists for film sound design only.
- "Before" is the branch this one grew from (`claude/listener-perceive-20261116`, PR #300).

## 2. The model, its licence, where it lives

| | |
|---|---|
| Model | LAION CLAP `larger_clap_general` (audio: Swin transformer over a 64-band log-mel at 48 kHz, 10 s windows; text: RoBERTa; 512-number joint space) |
| Card licence | `apache-2.0` (huggingface.co/api/models/laion/larger_clap_general, README front matter, read 16 Nov 2026) |
| Weights | `model.safetensors` at Hub revision `16c8cc3`, 776 327 440 bytes, sha256 `c3d0e564a97cb5eccea412f11d5c51c8a1ccceb80c51e3c6957bb5a796b423b6` (equals the Hub's own LFS hash). The pickle on `main` is never read. |
| Where | `/home/user/models/laion-larger-clap-general` (`DJAI_CLAP_DIR`), outside Git, with a `manifest.json` of sizes and SHA-256 written by `python -m djai.lean.hear.clap manifest DIR`; `models.verify_dir` refuses it unless licence, sizes and hashes match. Address recorded in `docs/SETUP.md`. |
| Runtime | our own numpy implementation (`clap.py`): no torch, no transformers, no network. About 1.1 s per 10 s window on 4 CPU cores. |
| Checked against | the ONNX export of the same checkpoint (scratch only, deleted): audio tower cosine 0.99999996 to 0.9999999991 on three inputs (max abs difference under 4e-6), text tower cosine 1.0000 (max abs difference 2.4e-7) on ten sentences, tokenizer identical on 11 of 11 strings including non-ASCII, front end within 2e-6 dB of the published feature extractor |
| Training data | not released by LAION (same position as the Cnn14 tagger already in use). The authors' README for the larger checkpoints says "take your own risk"; the owner decided in DJAI-311 to accept CLAP on the same terms as Cnn14. |

## 3. The table (88 rows)

| id | earshot function or sub-step | before | now | ours (module:function) | note |
|---|---|---|---|---|---|
| m01 | integrated loudness, BS.1770 K-weighting with gating | equal | **equal** | `measure:loudness_track` |  |
| m02 | loudness range | equal | **equal** | `measure:loudness_track` | same 10th to 95th percentile method on gated short-term blocks |
| m03 | true peak (oversampled) | equal | **equal** | `measure:true_peak_dbtp` |  |
| m04 | peak and RMS | equal | **equal** | `measure:levels` |  |
| m05 | noise floor from the quiet frames | equal | **equal** | `measure:noise_floor` | ours also says whether the figure is informative |
| m06 | exact digital silence share | weaker | **equal** | `shape:measure_shape` | before: frame share only |
| m07 | stereo width (side to mid) and correlation | equal | **equal** | `measure:stereo` |  |
| m08 | attack time (10 to 90 %) | missing | **equal** | `shape:envelope_times` |  |
| m09 | decay time (30 dB down) | missing | **equal** | `shape:envelope_times` |  |
| m10 | brightness (spectral centre) and bandwidth | equal | **equal** | `measure:balance` |  |
| m11 | 95 % roll-off | missing | **equal** | `shape:spectrum_numbers` |  |
| m12 | band split (seven bands, sub to 16 kHz) | equal | **equal** | `measure:balance` | ours has eight bands, with empty and weak bands named |
| m13 | flatness and tonal peak ratio | weaker | **equal** | `shape:spectrum_numbers` |  |
| m14 | pitch of tonal sounds (yin) | missing | **equal** | `shape:pitch` | single steady notes only |
| m15 | DC offset | missing | **equal** | `shape:measure_shape` |  |
| m16 | clipped sample count | equal | **equal** | `measure:levels` | as a share of samples |
| m17 | onsets | weaker | **equal** | `events:detect_onsets` | before: a coarse librosa detector without attack refinement |
| m18 | tempo and beats | equal | **equal** | `rhythm:analyse` |  |
| m19 | key (Krumhansl profiles on CQT chroma) | equal | **equal** | `rhythm:key_of` | ours adds Camelot and a confidence margin |
| d01 | embed the file, or the mean of up to six evenly spaced 10 s windows | missing | **equal** | `semantic:windows` | clap:window_spans; repeat-fill of short audio |
| d02 | tags from a calibrated vocabulary (322 descriptions) | missing | **weaker** | `semantic:describe_clip` | our vocabulary is 125 descriptions written for music and DJ use, smaller than theirs |
| d03 | closest readings from other categories | missing | **equal** | `semantic:tags` |  |
| d04 | unvalidated music hints listed apart from validated tags | missing | **equal** | `semantic:tags` | validated = labelled audio exists (vocab.VALIDATED_KEYS) |
| d05 | AudioSet labels from a second model | equal | **equal** | `classes:tag_clip` | Cnn14, 527 classes, needs torch |
| d06 | windows that read differently from each other | missing | **equal** | `semantic:describe_clip` |  |
| d07 | shape words for short sounds (transient, swell, tonal, noise-like) | missing | **equal** | `shape:words` |  |
| d08 | near-silence and too-short guards | weaker | **equal** | `describe:describe` | ours refuses under 50 ms; model tags skipped under -70 dBFS |
| d09 | plain-language summary first, numbers behind, limits per field | equal | **equal** | `api:handle` |  |
| c01 | per-description bias over a reference set | missing | **equal** | `calib:fit_all` | fitted on his songs, a DJ mix and half of a CC0 kit |
| c02 | per-sound z-score over the vocabulary | missing | **equal** | `calib:raw_scores` |  |
| c03 | short audio repeated to fill the window | missing | **equal** | `clap:repeat_pad` |  |
| c04 | several prompt phrasings per description, averaged | missing | **equal** | `calib:description_embeddings` | four or five per description |
| c05 | pinned model revision, safetensors only, offline after install | missing | **equal** | `clap:Clap.load` | SHA-256 manifest; pickles never read |
| c06 | reference set of 241 real recordings | missing | **weaker** | `calib:fit_all` | ours is a smaller, music-only set (see figures.calibration.reference_windows) |
| c07 | verdict bands with precision measured on held-out audio | missing | **weaker** | `calib:lr_table` | measured on constructed probes and kit one-shots, not on 125 labelled recordings |
| s01 | cosine, z, percentile and rank of a query among the vocabulary | missing | **equal** | `match:match` |  |
| s02 | forced choice against alternatives; several queries compete | missing | **equal** | `semantic:query_rows` |  |
| s03 | closest vocabulary descriptions, validated flag, evidence sentence | missing | **equal** | `match:match` |  |
| s04 | near-silent warning | missing | **equal** | `match:match` |  |
| s05 | sort many files by calibrated z; silent last; unreadable skipped and listed | weaker | **equal** | `match:rank` | before: AudioSet words only, no calibration |
| f01 | stroke candidates (onset until 35 dB decay) | missing | **equal** | `moments:stroke_candidates` |  |
| f02 | event candidates (strokes that belong together) | missing | **equal** | `moments:stroke_candidates` |  |
| f03 | sliding windows with a count cap | missing | **equal** | `moments:window_candidates` |  |
| f04 | edge snapping of windows onto the sound | missing | **equal** | `moments:snap_window` |  |
| f05 | head cut and tail cut flags, ranked lower | missing | **equal** | `moments:find_moments` |  |
| f06 | query read as one-shot, continuous or either | missing | **equal** | `moments:query_kind` | cut-offs fitted on our own vocabulary |
| f07 | two stages for long recordings | missing | **weaker** | `moments:find_moments` | caps are 16 windows and 20 events, theirs about 40 and 48 |
| f08 | never merge across an edit gap (digital silence between takes) | missing | **missing** | `moments:find_moments` | not needed for mixes; sample packs are not our input |
| f09 | start and end restrict the search | missing | **weaker** | `moments:find_moments` | we crop; they read 0.1 s earlier so an attack at the boundary is whole |
| f10 | candidate embeddings cached across queries | missing | **equal** | `moments:_embed` | per Clip object, in memory only |
| f11 | two sounds in one window never returned for a one-shot query | missing | **equal** | `moments:multi_sound` |  |
| p01 | nearest references by embedding cosine | weaker | **equal** | `compare:_clap_block` | before: Cnn14 cosine, needs torch |
| p02 | typicality of the clip among the references (z, percentile) | weaker | **equal** | `calib:typicality` | before: spectral-shape percentile |
| p03 | robust z of measurements against the references, in words | equal | **equal** | `compare:differences` | ours adds key relation and grouped bands |
| p04 | judge only a trim of the clip | missing | **equal** | `compare:compare` | start and end |
| p05 | two sounds: closer to a query or references, how B differs from A | missing | **equal** | `match:ab` |  |
| l01 | head on the embedding | missing | **equal** | `realclap:head_z` | ours separates records from our own renders, a different question from theirs (real recordings against code-made effects) |
| l02 | signal head on synthesiser traces | equal | **equal** | `realness:score_features` |  |
| l03 | fusion of the two heads fitted on held-out predictions | missing | **equal** | `realclap:fuse` |  |
| l04 | zero-shot sentences as weak context | missing | **weaker** | `realness:_clap_part` | one reading from the character category instead of twelve sentences |
| l05 | dead steady pure tone is never read as real | weaker | **equal** | `realness:realness` |  |
| l06 | long files scored as windows | equal | **equal** | `realness:realness` |  |
| l07 | verdict thresholds with held-out precision | weaker | **weaker** | `realclap:fit` | accuracy at the thresholds is measured on few sources |
| l08 | a folder or glob gives one row per file | missing | **missing** | `api:handle` | call the op once per file |
| l09 | lift quiet audio before scoring | missing | **missing** | `realness:realness` | ours reads near-silence as silent instead |
| t01 | spectral-flux onset detector | weaker | **equal** | `events:detect_onsets` |  |
| t02 | refine each onset to the attack on a 1 ms envelope | missing | **equal** | `events:detect_onsets` |  |
| t03 | rise over the background just before each event | missing | **equal** | `events:describe_events` |  |
| t04 | band of each event | missing | **equal** | `events:_band_rise` |  |
| t05 | event tags from a damped event vocabulary | missing | **weaker** | `events:event_scores` | damped by the mean on reference onsets from our songs, fewer than their 536 |
| t06 | sections from window similarity and novelty | missing | **equal** | `events:sections` |  |
| t07 | loudness over time | weaker | **equal** | `timeline:_detail` | short-term LUFS every second |
| t08 | tempo and beat grid with a downbeat guess | equal | **equal** | `rhythm:analyse` | librosa dynamic programming with a 120 BPM prior; theirs is its own autocorrelation tracker |
| t09 | alignment of events with cuts, in milliseconds early or late | missing | **equal** | `events:cut_alignment` | cue times instead of picture cuts |
| t10 | measured event timing and tag accuracy | missing | **weaker** | `parity:run` | timing on synthetic hits only; no labelled music events exist here |
| i01 | Python functions per command | equal | **equal** | `api:handle` |  |
| i02 | command line: summary, JSON, one-line errors | equal | **equal** | `cli:main` | ours prints JSON by default (summary first inside it), --text or --both for the paragraph |
| i03 | MCP server that keeps the models warm | missing | **weaker** | `api:handle` | models stay cached inside one process; an authenticated HTTP route is planned instead of MCP |
| i04 | doctor: what is installed and usable | missing | **equal** | `parity:doctor` |  |
| i05 | limits document | equal | **equal** | `parity:run` | docs/hear/README.md and PARITY.md |
| i06 | agent skill file saying which command answers which question | missing | **equal** | `parity:run` | docs/hear/SKILL.md |
| i07 | file names kept out of the output | weaker | **equal** | `audio:load_clip` | ours is stricter: names off unless asked |
| o01 | sheet: annotated picture of a film | out of scope | **out of scope** |  | needs picture frames |
| o02 | critique: scorecard against seven launch films | out of scope | **out of scope** |  | ours: taste.judge against the reference DJs (PERCEPTION.md) |
| o03 | profile: your own scorecard from films you admire | out of scope | **out of scope** |  | ours: compare against your own reference set |
| o04 | llm: upload audio to a hosted audio model | out of scope | **out of scope** |  | refused on purpose: audio stays on our machines |
| o05 | forge, fit, sfx, kit, gallery: sound-effect synthesis and banks | out of scope | **out of scope** |  | film sound design |
| o06 | video: picture cuts read from a video | out of scope | **out of scope** |  | ours takes cue times as numbers |

Counts: before 20 equal / 12 weaker / 50 missing / 6 out of scope; now
69 / 10 / 3 / 6. The gate fails if an `ours` address does not exist or a
fixture check fails.

## 4. Measured numbers next to earshot's published ones

**Read this first.** earshot's published figures are for sound effects and film soundtracks (125 held-out real recordings,
about 3% of candidate pairs true). Ours are for music and one-shot drum samples, on audio we could label by
construction. These are **not the same task**, the held-out sets are small, and nobody listened to any clip.

### 4.1 Vocabulary and calibration

- Vocabulary: 125 descriptions written by us for DJ and music use
  (instruments, voices, DJ techniques and transitions, song parts, genres, production faults, plain test sounds), 501
  phrasings, four or five per description, averaged (`vocab.py`). earshot: 322 descriptions.
- Calibration (`calib.py`, fitted by `calibfit.py`): per-description bias over 180 reference windows (20 of his playlist
  songs with six 10 s windows each, the 90s DJ mix, half of a CC0 sound kit), then a z-score over the descriptions for each
  sound. earshot: 241 reference recordings.
- Fixed before fitting: songs 03, 06, ..., 30 and the Mr Viktor freestyle and every second kit sample are held out; the
  bands were tuned on probes made from the other songs and on the kit samples used as references.
- Bands fitted on tuning audio: strong z >= 3.7, plausible >= 3.1, weak >= 2.2
  (earshot: 3, 2.5, 2). With earshot's own cut-offs our strong band was right only 0.68 of the time in
  these pairs, so the bands are not portable.

Held-out audio: 357 clips, 5212 (clip, description) pairs, 406 true (lenient: a closely related description counts) and
337 true (strict: the exact description). Contents: 18 CC0 one-shots (kick, snare, clap, hats, toms, shaker, bongo, conga,
darbuka), 4 plain signals (sine, low sine, noise, clicks), 15 windows of the scratch freestyle, and 320 windows of 10 held-out
songs, 20 of them untouched and 300 damaged or processed by us (`probes.py`: clipping, EQ, sidechain pumping, separation
artefacts, filter sweep, echo-out, riser, backspin, fader chops, stutter loop, impact, crossfade).

| band | ours, lenient | ours, strict | earshot published (lenient / strict) |
|---|---|---|---|
| strong | 11 true / 0 wrong, precision 1.00 in these pairs (95% lower bound 0.74), 0.89 at a 3% base rate, recall at or above 0.03 | 10 true / 1 wrong, precision 0.91 in these pairs (95% lower bound 0.62), 0.82 at a 3% base rate, recall at or above 0.03 | 0.98 / 0.61 at a 3% base rate; recall at or above 0.51 |
| plausible | 14 true / 10 wrong, precision 0.58 in these pairs (95% lower bound 0.39), 0.34 at a 3% base rate, recall at or above 0.06 | 6 true / 18 wrong, precision 0.25 in these pairs (95% lower bound 0.12), 0.13 at a 3% base rate, recall at or above 0.05 | 0.41 / 0.22 |
| weak | 52 true / 55 wrong, precision 0.49 in these pairs (95% lower bound 0.39), 0.26 at a 3% base rate, recall at or above 0.19 | 27 true / 80 wrong, precision 0.25 in these pairs (95% lower bound 0.18), 0.13 at a 3% base rate, recall at or above 0.13 | 0.28 / 0.17 |

Reading: our **strong** band was right in all 11 pairs it fired on (one near miss in the strict reading), which is
in the same range as earshot's 0.98, but it rests on 11 pairs only (95% lower bound
0.74) against their 248, and it fires rarely: recall at or above strong is 0.027 against their 0.51.
All 11 strong pairs are one-shot drum samples; **no damaged-music probe and no plain signal reached strong**.

Top-1 (does the best description in the clip's own group name it): kit one-shots 0.89 exact and 1.00 related
(n=18); plain signals 1.00 (n=4); the scratch freestyle windows 1.00 for any scratch-family
description and 0.27 for exactly "scratching" (n=15); damaged-music probes 0.16 (n=300, chance 0.07).

### 4.2 Which descriptions are validated (held-out AUC of their z for their own clips against the others)

A description is called **validated** only when its held-out AUC reaches 0.7 (with five or more clips) or 0.9
(with fewer). Everything without labelled audio (genre, voices, instruments inside a mix, song structure, character) is an
unvalidated hint, as in earshot. Validated: backspin, bongo, clap, clicks, clipping, conga, darbuka_dum, echo_out, fader_cuts, hihat_closed, hihat_open, impact, kick, loop_stutter, riser, scratching, shaker, sine_tone, sine_tone_low, snare, tom, white_noise.
**Tested and not detected** by a text match in our construction: crossfade, darbuka_tak, dull_muffled, filter_sweep, harsh_highs, muddy_low_mids, pumping, thin_no_bass, watery_artefacts. EQ changes
(muddy, thin, harsh, dull), sidechain pumping and separation artefacts do not move CLAP's text match; for those use the
measurement differences (`compare`, `ab`) instead. The `describe` summary marks a production reading as not validated for
those keys.

| key | domain | held-out AUC | clips with it | validated |
|---|---|---|---|---|
| clicks | basic | 1.00 | 1 | yes |
| sine_tone | basic | 1.00 | 1 | yes |
| sine_tone_low | basic | 1.00 | 1 | yes |
| white_noise | basic | 1.00 | 1 | yes |
| clap | kit | 1.00 | 2 | yes |
| conga | kit | 1.00 | 1 | yes |
| darbuka_dum | kit | 1.00 | 1 | yes |
| hihat_closed | kit | 1.00 | 2 | yes |
| hihat_open | kit | 1.00 | 1 | yes |
| kick | kit | 1.00 | 3 | yes |
| shaker | kit | 1.00 | 1 | yes |
| snare | kit | 1.00 | 2 | yes |
| tom | kit | 1.00 | 2 | yes |
| bongo | kit | 0.94 | 1 | yes |
| darbuka_tak | kit | 0.84 | 2 | no |
| loop_stutter | probe | 0.95 | 20 | yes |
| riser | probe | 0.80 | 20 | yes |
| fader_cuts | probe | 0.80 | 20 | yes |
| impact | probe | 0.76 | 20 | yes |
| backspin | probe | 0.75 | 20 | yes |
| echo_out | probe | 0.74 | 20 | yes |
| clipping | probe | 0.73 | 20 | yes |
| thin_no_bass | probe | 0.66 | 20 | no |
| filter_sweep | probe | 0.64 | 20 | no |
| harsh_highs | probe | 0.64 | 20 | no |
| watery_artefacts | probe | 0.52 | 20 | no |
| dull_muffled | probe | 0.41 | 20 | no |
| muddy_low_mids | probe | 0.39 | 20 | no |
| pumping | probe | 0.39 | 20 | no |
| crossfade | probe | 0.38 | 20 | no |
| scratching | scratch | 1.00 | 15 | yes |

Restricted to validated keys the strong band is 11 true / 0 wrong, precision 1.00 in these pairs (95% lower bound 0.74), 0.88 at a 3% base rate, recall at or above 0.05.

### 4.3 Realness (CLAP head fused with the measurement head)

Labelled set: 413 windows from 153 files in 61 groups: his 30 playlist songs and the two reference DJ mixes against our own renders
(scratch v1 to v7, bridge v1 and v2, composer demos), all of which count as below reference (DJAI-309). Leave-one-group-out
(a song, a reference, or a family of renders leaves together).

| | held-out AUC, windows | held-out AUC, files |
|---|---|---|
| CLAP head (logistic on the 512-number embedding) | 0.970 | 0.988 |
| fused with the measurement head | 0.963 | 0.986 |
| measurement head alone (as stored; it saw part of these windows) | 0.685 | 0.739 |
| earshot published (real recordings against code-made sound effects) | 0.92 | not given |

The comparison is not like for like: ours asks "finished record or one of our renders", theirs "real recording or simple
code-made sound". The fusion weights are 1.82 for the CLAP head and 0.07 for the
measurement head: the measurement head adds nothing on this set, and the fused AUC is slightly below the CLAP head alone, so the
fusion is kept for the evidence words, not for accuracy. Few sources and one synthesiser family: this says the head separates
our renders from the references, not that it would catch another generator.

### 4.4 Other measured items (synthetic fixtures, no model)

Run by `parity` on every call: loudness against the reference BS.1770 meter (difference 0.00 LU on a 997 Hz sine); onset
times of 40 synthetic clicks: all found, all within 30 ms (earshot published 93% within 30 ms, median 0.5 ms, on placed effects in
a film mix: not the same task); tempo of a click track 120.2 BPM; section boundary of a noise-tone-noise clip within 2 s;
cue alignment arithmetic; stroke, event and edge-snapping logic on three synthetic hits; typicality z of -1.5 for a member and
far below -2 for an outlier on synthetic embeddings.

## 5. Real audio, as the tools answer (nobody listened; file names hidden by default)

`describe` on a 243 s song (words only): "No validated description stands out ... Unvalidated hints: a polished pop song
(z +3.4 [plausible])". `describe` on 20 s of the scratch freestyle: "Reads as (calibrated, weak): a DJ scratching a record on
turntables (z +2.4)". `rank` of the CC0 kit for "a deep kick drum hit": the three kick samples first (z +4.2, +4.0, +3.8, strong);
for "a snare drum hit": three snare samples first (z +3.7, +3.6, +3.4, plausible). `find --in` for a snare inside a song
returned only weak strokes (z +2.1 at best): **short snippets inside dense music are not found reliably**, which matches
earshot's own warning that tags under a bed of music are right about one time in four. `realness` read a song window as
recorded (fused index 0.01) and a composer render as code-made (1.00).

## 6. What is still not equivalent, and why

- **d02** tags from a calibrated vocabulary (322 descriptions) (weaker): our vocabulary is 125 descriptions written for music and DJ use, smaller than theirs
- **c06** reference set of 241 real recordings (weaker): ours is a smaller, music-only set (see figures.calibration.reference_windows)
- **c07** verdict bands with precision measured on held-out audio (weaker): measured on constructed probes and kit one-shots, not on 125 labelled recordings
- **f07** two stages for long recordings (weaker): caps are 16 windows and 20 events, theirs about 40 and 48
- **f08** never merge across an edit gap (digital silence between takes) (missing): not needed for mixes; sample packs are not our input
- **f09** start and end restrict the search (weaker): we crop; they read 0.1 s earlier so an attack at the boundary is whole
- **l04** zero-shot sentences as weak context (weaker): one reading from the character category instead of twelve sentences
- **l07** verdict thresholds with held-out precision (weaker): accuracy at the thresholds is measured on few sources
- **l08** a folder or glob gives one row per file (missing): call the op once per file
- **l09** lift quiet audio before scoring (missing): ours reads near-silence as silent instead
- **t05** event tags from a damped event vocabulary (weaker): damped by the mean on reference onsets from our songs, fewer than their 536
- **t10** measured event timing and tag accuracy (weaker): timing on synthetic hits only; no labelled music events exist here
- **i03** MCP server that keeps the models warm (weaker): models stay cached inside one process; an authenticated HTTP route is planned instead of MCP

Beyond the table:

- **Evidence is thin.** Only 11 strong pairs, one to three labelled clips per kit key, labels by construction or by title, no listening.
  The bands and the validated list should be refitted when labelled real mixes exist.
- **Damaged-music probes are mostly not recognised by text match**, which is a finding about CLAP, not a bug: use measured differences for EQ, dynamics and artefacts.
- **Events inside dense mixes**: onset times are measured and good on clean material; tags and text search for short sounds inside a full mix are weak.
- **Vocabulary size** (125 against 322) and **reference set** (180 windows of music against 241 sound effects) are smaller on purpose and in a different domain.
- **The tarball was not read**; two of earshot's files were read as function lists only.
- **No MCP transport**: the process keeps models loaded, an authenticated HTTP route is planned (README).

## 7. Re-running

```sh
python -m djai.lean.hear doctor
python -m djai.lean.hear parity --text            # the gate; live CLAP checks when the weights are installed
python -m djai.lean.hear.calibfit extract --manifest M.json --kit KIT.json --cache DIR --snippets
python -m djai.lean.hear.calibfit fit --cache DIR --out-dir src/djai/lean/hear --report REPORT.json --measure-cache TASTE_CACHE.jsonl
```

`calibration.json` (description embeddings, biases, a reference matrix, bands, held-out evidence) and `realness_clap.json`
hold numbers only, no audio and no weights, and are tied to the CLAP weights by SHA-256.
