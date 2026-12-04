# Deep dive: five open genre-classifier repos, and what Sonobolt should take from them

Date 3 December 2026. Research note, not a spec. Branch `claude/deep-genre-classifiers-20261203`, draft PR.
Everything in the five repos was read as data. Nothing was run, no weights or datasets were downloaded, and no code is
copied: every "build" below is our own implementation of an idea.

## 0. How to read this note

* **[R]** = *reported by the repo* (its README, comments or committed figures). **[C]** = *what the code does*, read by us at
  the cited `file:line`. **[M]** = *would need measuring by us*. Nothing in the five repos was re-measured here, so every
  accuracy number below is a claim of the repo and nothing more.
* Clones were shallow and read on 3 Dec 2026 at: `despoisj/DeepAudioClassification` 6425332 (Jul 2021),
  `mlachmish/MusicGenreClassification` (May 2018), `indrajithi/mgc-ai` (Jun 2024), `ruohoruotsi/LSTM-Music-Genre-Classification`
  (Sep 2021), `jazdev/genreXpose` (Apr 2018). All are Python 2 / TF1 / sklearn 0.18-era code or ports of it. Line numbers refer
  to those commits. Their licences (MIT, except DeepAudioClassification, which has no licence file; mgc-ai's root licence file is
  the MIT of the bundled jQuery uploader) do not matter to us because we copy nothing.
* "Library claims" about GTZAN faults, MTG-Jamendo, FMA, AudioSet, AcousticBrainz and Deej-AI come from our general knowledge,
  not from these repos and not re-checked online in this session. They are marked **[ext]**. Check each against the dataset's
  own page when the harness is built, and record the licence in the measurement note (`docs/analysis/LABELS.md` rule).
* Effort: S = under a day, M = 1-3 days, L = a week or more. Priority: P1 do first, P2 worthwhile, P3 only if cheap or
  informational.
* "Harness H" means the shared measurement harness of section 3. Each finding's test is a small piece of it.

## 1. What we already have (grepped on `main` and PR #370 before proposing)

| Area | What exists | Where |
|---|---|---|
| Rhythm/tempo genre families (17: house, techno, edm, hip_hop, dnb, dubstep, trap, rnb, pop, rock, metal, reggaeton, afrobeats, amapiano, arabic, latin, ballad) | 16-step bar templates from drum-stem onset lanes (low 25-150 Hz, mid 180-2500, high 5-11 kHz; hop 128 @ 22.05 kHz; tolerance 23 ms), hand-set weights rhythm 1.0 / tempo 0.2 / tags 1.0 / language 1.0 | PR #370 `src/djai/lean/genre.py:34-44`, `genre_rules.json` |
| Cnn14 AudioSet tags | 6 windows of 10 s at 32 kHz across 10-90 % of the song, mean of 527 sigmoid scores, relative-to-best-tag scaling (Cnn14 rarely passes 0.3 on a genre label) | `genre.py:41-43, 136-146, 221-231`; `tagger.py` (log-mel 64 bands, n_fft 1024, hop 320; `melW` 513x64) |
| Certainty words | margin of hand-set scores, `CLEAR_MARGIN` 0.30, `LIKELY_MARGIN` 0.15, "Fairly sure / Probably / Not sure"; says "not a probability"; close alternatives listed | `genre.py:148-176` |
| Measured level | Groove MIDI held-out drums, rhythm only: top-1 7.4 %, top-3 51.9 % (task brief); earlier rule layer 13/40 real songs | `tools/analysis/genre_eval.py` (PR #370), `genre_record.py:21` |
| Set ordering | `pair_cost` = tempo + chord clash - word-link bonus + energy step, plus positional energy/BPM shape terms. **No timbre, genre or similarity term.** | `reason/setlogic.py:232-237`, `setplan.py` |
| Analysis scorers | `top_k_hit`, `confusion`, BPM/key/beat/section scorers, loaders for BPM/key/beat/JAMS | `tools/analysis/metrics.py`, `datasets.py`. **No** genre-label loader (FMA/Jamendo), no group-aware split, no Wilson interval, no calibration (ECE) or risk-coverage code |
| File metadata | title/artist from ffprobe tags or filename. **The genre tag is not read.** | `analysis/metadata.py` |
| Embeddings | none. grep for `embedding`/`cosine`/`similar` in `src/djai/lean/mix`, `setplan.py`, `genre.py` finds nothing relevant | n/a |

**Most important single observation (N1).** `tagger.py:120` computes the 2048-d Cnn14 penultimate vector
(`x = relu(linear(x, fc1.weight, fc1.bias))`, `fc1.weight` is 2048x2048) and `:121` immediately throws it away after the 527-way
sigmoid. That vector is a ready-made, already-paid-for audio embedding. Nothing in the five repos is as useful to us as using it.

## 2. Findings per repo

Counts: DeepAudioClassification 9, MusicGenreClassification 11, mgc-ai 10, LSTM-Music-Genre-Classification 10,
genreXpose 10. Total 50. DeepAudioClassification is small (7 Python files, a 38-line README, no inference code), so its 9 are
all there is; the others carry the claimed accuracy numbers.

---

### 2.1 despoisj/DeepAudioClassification (spectrogram slices + CNN + vote)

Repo size: `config.py` 20 lines, `model.py` 32, `slice_spectrogram.py` 38, `song_to_data.py` 66, `main.py` 70, `tools.py` 141, README 39 lines. It
reports **no accuracy at all** in the repo; the Medium article it links was not read.

**A1. Slice constants. `config.py:8,11`.** [C] `pixel_per_second = 50`, `slice_size = 128` px, so one training example is
128/50 = **2.56 s** of audio, 128 frequency rows. [R] Voting over slices is the inference design (the `img/pipeline.png` in the
repo: mono, spectrogram, slice, classify each slice, vote, one genre per file). *Our gap:* our tagger already takes 6 windows of
10 s but averages scores; there is no evidence yet whether many short windows with majority/mean-logit voting beat 6 long ones.
*Build:* in harness H, a flag `--windows N --window-s S` so 6x10 s, 12x5 s and 24x2.5 s are scored on the same head and the same
split; aggregation both mean-logit and majority. Test: unit test that aggregation of a toy 3-window probability array
returns the expected class and that window starts cover 10-90 % of the span. Effort S. Priority P2. [M]

**A2. Spectrogram recipe. `song_to_data.py:21-32`.** [C] mono via `sox remix 1,2`, then `sox ... spectrogram -Y 200 -X 50 -m -r`
(200 pixel rows, 50 px/s, monochrome, raw: no axes), stored as **8-bit PNG**, so the dynamic range is quantised to 256 grey levels
before the model sees it. *Our gap:* none; we compute log-mel in float inside Cnn14. *Lesson only:* never store a quantised image
intermediate; keep float log-mel. No build. Priority P3.

**A3. Slicer bugs. `slice_spectrogram.py:11-12, 15, 26, 37`.** [C] The batch function loops `for spectrogram in ...` but calls
`slice_spectrogram(filename, ...)` (undefined name); line 26 is a dead expression; the TODO at :15 admits the tail of the song is
dropped; the crop box at :37 is `(start, 1, start+128, 129)`: 128 of the 199-200 rows. If row 0 is the top (high frequency) of a
sox PNG, as in a normal spectrogram image, this keeps the upper ~64 % of the band and drops the lowest ~36 % (all of the bass).
We did not run it, so the band claim is a reading of the code, not a measurement. *Why it matters to us:* genre families such
as house, dnb, dubstep, trap and amapiano are defined largely by sub-150 Hz content (our own `BANDS_HZ["low"] = 25-150 Hz`).
*Build:* guard test in harness H: any windower must cover the full band and the full time span; a unit test builds a synthetic
signal with energy only below 150 Hz and asserts the feature changes. Effort S. Priority P3.

**A4. Train/validation/test leakage. `tools.py:100-139`.** [C] Slices from all songs are put in one list (`data.append`), then
`shuffle(data)` (:119), then split by index: validation 0.3, test 0.1 (`config.py:15-16`). Slices of the *same song* land in
train, validation and test. Any accuracy from this split is inflated, in the way a near-identical neighbour in the training set
inflates it. *Our gap:* `tools/analysis/genre_eval.py` splits by the dataset's own split (good for Groove MIDI) but there is no
reusable group-aware splitter for the track/artist case we are about to build. *Build:* `tools/analysis/splits.py`:
`group_split(rows, key=("artist", "track"), fractions, seed)` that guarantees disjoint artists across train/val/test; test
asserts `set(artists(train)) & set(artists(test)) == set()` and fails the bench loudly otherwise. Effort S. Priority **P1**.

**A5. Per-genre truncation before shuffle. `tools.py:106-110`.** [C] `filenames = os.listdir(...)[:nb_per_genre]` is taken
(`files_per_genre = 1000`, `config.py:14`) and only *then* shuffled. Which songs are kept is the arbitrary directory order, and the
number of distinct songs behind the 1000 slices (about 10 songs at ~93 slices of 2.56 s per 4-minute song) is neither controlled
nor printed. *Our gap/lesson:* the harness must report **distinct tracks and distinct artists per class** next to every accuracy
and refuse to publish a per-class number when n < 30 test tracks. Test: unit test of the report function with a class of 12
tracks (must print "n too small"). Effort S. Priority P1.

**A6. The genre label is the file's own ID3 tag. `tools.py:21-27`, `song_to_data.py:49-56`, README line 2 ("fill the missing
genres").** [C] `eyed3` reads `tag.genre.name`; the class name is just that string (the docstring at `slice_spectrogram.py:18` shows
`Dubstep_19.png`). Untagged files get `None`. [R] The whole pipeline is "use your own tagged library to label your untagged
songs". *Our gap:* `analysis/metadata.py` reads title/artist only, and the customer's own genre tag is exactly the cheapest
prior we ignore. Tag strings are free text ("Hip-Hop/Rap", "R&B/Soul", "(17)" ID3v1 numeric codes, "Electronica", "House; Deep").
*Build:* `analysis/genre_tag.py`: read `genre` from the same ffprobe call; `normalise_genre_tag(text) -> family | None` using a
table `genre_tag_map.json` (ID3v1 numbers 0-79 plus Winamp extensions, common spellings, split on `;`, `,`, `/`); store in the
record as `genre.tag_hint` with its source. Use it two ways: (a) small prior weight in `classify` (default 0 until measured),
(b) **weak-label audit** on the owner's private songs: report agreement rate between tag and audio call, never accuracy.
Test: table-driven unit test (ID3v1 17 -> rock, "Hip-Hop/Rap" -> hip_hop, "" -> None, unknown -> None); harness H reports
agreement on the private set with a Wilson interval. Effort S-M. Priority **P1**. [M] for any claim that the prior helps.

**A7. Architecture and size. `model.py:11-29`.** [C] input 128x128x1; four conv blocks, kernel 2x2, 64-128-256-512 filters, ELU,
Xavier init, each followed by 2x2 max-pool (128 -> 8); FC 1024 ELU, dropout 0.5; softmax. Parameter count by our arithmetic:
conv ~0.69 M, **FC 8*8*512*1024 = 33.6 M**, total about **34 M**, i.e. almost all in one dense layer. For scale: Cnn14 is ~80 M
and was trained on AudioSet. *Verdict:* training 34 M parameters from scratch on a few thousand songs is the wrong shape for us.
No build; keep as the reference for "what not to train". Priority P3.

**A8. Training recipe. `config.py:19-21`, `model.py:29`, `main.py:44-51`.** [C] RMSprop, learning rate 0.001, batch 128,
20 epochs, categorical cross-entropy, shuffle each epoch, validation set used only for display, no early stopping, no
class weights, the single saved checkpoint is the last epoch (`main.py:56`). `main.py:69` reports one test accuracy
(`evaluate(...)[0]`), no confusion matrix, no per-class numbers. *Our gap:* harness reports (see section 3) top-1, top-3,
macro-F1, per-family AUC and a confusion matrix, never one number. Priority P1 (part of H); effort included in H.

**A9. No inference code. README:37; `pipeline.png`.** [R] "I haven't implemented the pipeline to label new songs." [C] There is
no slice-and-vote code at all. The vote is the figure only. *Our gap/lesson:* when we vote, we must decide and test: majority vs
mean logit, ties, and what happens when most windows are silent or drumless (our `QUIET_BAR_DB = -35` idea applies to windows).
*Build:* `aggregate_windows(scores, energies, floor_db)` in `genre.py` that ignores windows below the floor and returns
`windows_used`; test with three windows (one silent). Effort S. Priority P2.

---

### 2.2 mlachmish/MusicGenreClassification (MFCC vs mel-spectrogram CNN, Tel Aviv University)

Two parallel code trees (`mfcc/`, `mel-spec/`) that differ in a handful of lines each in `preproccess.py`, `formatInput.py`, `train.py`
(checked with `diff`). Reported result image (README `assets/results_mine.png`): **mel CNN 46.87 %, MFCC CNN 17.18 %**, ten
GTZAN-style classes; `*/output/train_log.txt` ends `Testing Accuracy: 0.46875` and `0.17188`.

**B1. Frame and window constants. `preproccess.py:15-17, 41-55`.** [C] `SOUND_SAMPLE_LENGTH = 30000` ms, `HAMMING_SIZE = 100` ms,
`HAMMING_STRIDE = 40` ms, loop stops at 599 windows (`:55`), so the model sees the first 599*40+100 ms = **24.06 s** of each 30 s
clip. Each 100 ms window is 2205 samples at 22.05 kHz, i.e. with librosa defaults (n_fft 2048, hop 512) about 5 frames of
128 mel bands. [R] README:58 "best result for a size of 100 ms and a stride of 40 ms" (no table of the other tries). *Our gap:*
our timbre front end is Cnn14's (10 ms hop, 1024 window, 64 mel) over 10 s windows, i.e. a longer context than 100 ms. No build;
the 100/40 ms numbers are a data point for an ablation only. Priority P3. [M]

**B2. 599 file decodes per track. `preproccess.py:42`.** [C] `librosa.load(audioPath, offset=i/1000, duration=0.1)` is called
**inside the window loop**: 599 decodes/seeks per 30 s clip. CPU cost is dominated by decode overhead, not features (estimate,
not measured: librosa is not installed in this container). *Lesson:* decode once, slice in memory; our analysis context
already loads once. Guard in the cost benchmark of H: records decodes per track (must be 1). Effort S. Priority P3.

**B3. Per-window peak normalisation. `preproccess.py:48`.** [C] `logamplitude(S, ref_power=np.max)`: every 100 ms window is
normalised to **its own peak**, discarding absolute and relative loudness between windows (the dynamics that separate
a compressed trap/EDM master from a jazz recording). *Our gap:* `energy.py` already fits loudness-related features; Cnn14 uses
fixed `10*log10(clamp(power @ melW, 1e-10))` plus batchnorm, so global level survives. Lesson: pool loudness (integrated LUFS,
crest, dynamic range) as explicit features for the fusion head. *Build:* `loudness_stats()` feature group (we have
`loudness.py`); test: a gain change of +6 dB moves the feature by 6 dB and leaves the Cnn14 embedding's cosine to the original
> 0.99 (measures invariance). Effort S. Priority P2. [M]

**B4. Two feature sets, MFCC far worse than mel. README:60-66; `mfcc/` vs `mel-spec/` `train.py:38-39, 91`.** [R] "extremely
better results using just the mel-frequencies": 46.87 vs 17.18 %. [C] but the MFCC net has 4x4x5 -> 149 filters and a 10,950x1024
dense layer, the mel net a 10,640x8192 dense layer (~87 M weights), and **both initialise every weight with
`tf.random_normal` of default stddev 1.0** (`train.py:128-146`), which is a very hot start for ReLU nets. A 17.18 % result
(10 classes, chance 10 %) probably says more about training than about MFCC. We cannot tell from the repo. *Our gap:* the
question "mel vs MFCC vs pretrained embedding on the same head and split" is open for us. *Build:* harness H feature
registry `{mfcc13_stats, logmel64_stats, cnn14_emb2048}` each into the same standardised logistic-regression head; test: registry
returns fixed-length vectors on a 12 s synthetic signal; the bench prints one table. Effort M. Priority P2. [M]

**B5. Architecture and size. `mel-spec/code/train.py:79-147`.** [C] input [599,128,2]; conv 4x4 2->149, pool 4; conv 4x4
149->73, pool 2; conv 4x4 73->35, pool 2; dense 38*8*35 = 10,640 -> 8192; out 8192 -> 10; keep-prob 0.75 on every layer; Adam
lr 0.001; batch 64; `training_iters = 100000` samples, i.e. `while step*64 < 100000` = **1,562 steps** (about 125 passes over 800 tracks).
Weights: conv ~0.22 M, dense **87.2 M**, total ~87.5 M. MFCC variant: dense 75*2*73 -> 1024, total ~11.4 M. The reshape to
`[599,128,2]` (2 frames) does not obviously match the ~5 frames per 100 ms window the preprocessor produces with librosa
defaults, so the shipped code may not be what produced the reported number; not run, unresolved. *Verdict:* same as A7: do not
train from scratch. Priority P3.

**B6. How honest is 46.87 %? `train.py:34, 60-70, 193-195`, README:24 vs `preproccess.py:78`, `formatInput.py:68`.** [C]/[R] mixed:
(a) the README narrative says the data are 30 s previews of the Million Song Dataset from 7digital with tagtraum labels, but the
code reads **`.au` files and takes the label from the file name prefix** (`blues.00000.au` style) and divides progress by 1000,
i.e. GTZAN. (b) The split is a random permutation of tracks (`train.py:61-67`): `train_size = 800`, the rest is test; **no artist
filter, no fault filter, no separate validation set**. (c) Both reported accuracies are exact multiples of 1/64 (30/64 = 0.46875;
11/64 = 0.17188), which suggests a test set of only about 64 tracks (not verified); at n = 64 the 95 % interval around 47 % is
roughly +/-12 percentage points. (d) the README compares its 10-class number with a 9-genre benchmark paper (README:106-110),
a different task and split. *Our gap/lesson:* H must refuse to report a metric without n and an interval. *Build:* `wilson(k, n)`
and `bootstrap_by_group(...)` in `tools/analysis/stats.py`; test: `wilson(30, 64)` ~ (0.35, 0.59); bootstrap over groups
reproduces it within 0.02. Effort S. Priority **P1**.

**B7. t-SNE as a sanity check of the features. `formatInput.py:91-111`, README:67-75.** [C] t-SNE (Barnes-Hut, perplexity 30)
of the flattened features, coloured by genre. [R] used to compare MFCC with mel before training. *Our gap:* no automated check
that an embedding clusters by genre. *Build:* replace the picture by numbers: **k-NN leave-one-artist-out accuracy and
silhouette per family** of the embedding (and a plot saved for people, never as the gate). Test: on a synthetic set of three
well-separated Gaussian clusters the k-NN accuracy is 1.0 and on shuffled labels it is near 1/3 (+/- 0.1). Effort S. Priority P2.

**B8. Data route: MSD + tagtraum + 7digital previews. README:20-25, `lib/previewDownloader.py:32-54`.** [R]/[C] labels from
tagtraum's genre annotation of the Million Song Dataset (labels derived from several tag sources), audio fetched through the
7digital preview API (30 s random preview) with developer credentials. About 1 % of MSD (2.8 GB) was used. The audio is not
licence-safe for us (commercial previews); the **label idea** is: tagtraum keeps a label only when sources agree. *Our gap:* we
have one voice (our own call). *Build:* "agreement label" rule for the private-library audit: a song counts as labelled only
when the ID3 tag family and an independent source (a lookup the owner already allows in `energy.py`, or the Cnn14 top genre tag)
agree; report both the agreed subset accuracy and the coverage. Test: unit test of `agreement_label` on toy rows. Effort S. P3.

**B9. One example per track, one decision per track. README:79-85, `train.py:91`.** [C] The 599x128 matrix is **one** input per
track, giving 1000 training examples total (800 train). The DeepAudioClassification route (A1) multiplies examples ~35x by
slicing. For a head on frozen embeddings the multiplier is free: use many windows per track as training rows, aggregate per
track at test time, and split by track. *Build:* `train_head(windows_by_track, ...)` in `tools/analysis/` (training stays out of
`src/` until accepted); test: the number of rows = sum of windows, aggregation at evaluation is per track (assert
`len(preds) == n_tracks`). Effort S (inside H). Priority P1.

**B10. "Deep content-based music recommendation" lineage. README:20, refs [2], [3].** [R] The author cites van den Oord/Dieleman 2013
and Dieleman's Spotify post as the reason for CNNs on mel input and for the 30 s previews as input. That line of work **trains a
network to predict collaborative-filtering factors from audio**, which is the origin of audio embeddings for "sounds like".
We have no such supervision (no listening logs), so the faithful copy is impossible; the substitutes are in section 4.
Priority: see N1/N2. [ext]

**B11. Filters and what CNNs learn. README:87-97.** [R] reproduces Dieleman's filter reading (vibrato singing, ringing ambience,
vocal thirds, bass-drum types). Relevance: timbre/instrument evidence is learnable at the first layers, which supports using
a pretrained network for instrument and mood tags rather than hand-built rules. *Build:* evaluate the Cnn14 AudioSet instrument
and mood labels (section 5) against MTG-Jamendo instrument tags with per-tag AUC. Effort M. Priority P3. [M]

---

### 2.3 indrajithi/mgc-ai (Django app, MFCC statistics + SVM)

Files read: `mysvm/feature.py`, `featureExtract.py`, `svm.py` (335 lines), `acc.py`, `fileupload/response.py`, README (191
lines). The model files (`classifier_*.pkl`, `Xall.npy`) are committed. [R] Accuracy table (README:36-47): KNN 53 %,
logistic regression 54 %, SVM linear 52 %, SVM RBF **12 %**, SVM poly 64 %, **6-class poly 85 %**; conclusion says 65 % for 10
classes.

**C1. Train/serve mismatch: the first 30 s. `feature.py:120`.** [C] An upload is cut to `song[:30*1000]`, the **first** 30 s, but
GTZAN training clips are 30 s excerpts from the middle of songs ([ext] GTZAN clips were cut from random parts of the tracks;
this is the usual reading). The first 30 s of a real song is often an intro with no drums or vocals. *Our gap:* none for the
tagger (`np.linspace(0.1*span, 0.9*span, 6)`), but the rhythm path uses bars from the grid and we must keep the **training
windows drawn the same way as serving windows**. *Build:* a harness check that training and serving use the same window
sampler; test: `window_starts(n, span)` is imported by both and unit-tested. Effort S. Priority P2.

**C2. MFCC parameters. `feature.py:127`.** [C] `python_speech_features.mfcc(data, rate)` with the library defaults
(as we recall them, [ext]: 25 ms window, 10 ms step, 13 cepstra, 26 mel filters, 512-point FFT, pre-emphasis 0.97, lifter 22,
c0 replaced by log energy), so 100 frames/s (README:83 says "13*(100*sec)"). The wav is **not** down-mixed to mono first
(`:126-127`), and the effect of a 2-channel array is not tested in the repo. *Our gap:* none; we would take MFCC from librosa or
our own mel only as a fallback feature (C3). Priority P3. [M] if used.

**C3. Track descriptor: mean + covariance diagonals = 104-d. `feature.py:129-136`, README:96-106.** [C] transpose to 13 x n
frames; take the mean of each coefficient (13) and then the **diagonals 0..12 of the 13x13 covariance** (13+12+...+1 = 91):
13 + 91 = **104 numbers per track**. A compact, CPU-only, fixed-length timbre vector (no deep model). *Our gap:* we have no
track-level timbre vector at all (neither for genre nor for similarity) and no fallback when torch or the Cnn14 file is absent
(`tagger_available()` is false in CI). *Build:* `lean/timbre.py::mfcc_stats(y, rate) -> np.ndarray(104,)` with our own MFCC
(from the existing mel code), used (a) as the always-available baseline in H and (b) as a fallback similarity vector. Test:
fixed length 104; invariant to a 0.5 s leading silence within a tolerance; two same-class synthetic timbres closer than two
different-class ones. Effort S. Priority **P2**. [M] for its accuracy vs Cnn14 (hypothesis: worse).

**C4. SVM settings and no feature scaling. `svm.py:46, 99, 183, 283`.** [C] `SVC(kernel='poly', C=1, probability=True)`: default
degree 3, default gamma, **no standardisation anywhere in the package** (no `StandardScaler`, no PCA at serving time although
the README's PCA step is Matlab-only). The covariance diagonals have a far larger scale than the MFCC means, so an RBF kernel
with default gamma collapses ("RBF 12 %", about chance for ten classes) while the polynomial kernel survives. [R] the 12 % vs 64 %.
*Our gap/lesson:* our baseline must standardise (fit scaler on train only) and compare linear vs RBF vs poly honestly.
*Build:* part of H head registry: `StandardScaler -> LogisticRegression(C grid on val)` first; poly SVM as a comparison.
Test: scaler fit on train only (a unit test mutates test data and asserts the scaler mean is unchanged). Effort S. P2.

**C5. Evaluation protocol. `svm.py:52-100, 136-192`, `feature.py:32-48, 181-272`.** [C] Per genre, 70 songs are drawn at random for
training and the remaining 30 form the test set; this is repeated `fold` times by random re-draw (not k-fold, not stratified
beyond that), **same GTZAN files, no artist or duplicate filter**. Test n = 300 for ten classes (so +/-5.5 pp at 95 %).
[R] 64-65 %. *Lesson:* when the unit of generalisation is the artist, repeated random song-level draws leak artist (and
GTZAN-duplicate) information. [ext] Sturm (2013, the LSTM repo's own README links arXiv 1306.1461) documents GTZAN repeats,
mislabels and artist repetition, so published GTZAN numbers are optimistic. *Build:* H uses artist-grouped K-fold and reports
the standard deviation across folds; test as A4. Priority P1 (shared with A4).

**C6. The 85 % headline is selection on the test data. `svm.py:235-307`, README:36-46, 187-189.** [C] `best_combinations`
fits and scores **every** combination of class_l classes (`findsubclass` enumerates them; C(10,6) = 210 for six classes), keeps the
best, and the web app ships `[classical, hip-hop, jazz, metal, pop, rock]`. [R] That subset scores 85 %. Choosing the subset by
its score on the same random splits is test-set selection; these six are the acoustically most distinct GTZAN classes.
Not an estimate of how it will do on anything else. *Our gap/lesson:* our taxonomy (17 families) must be fixed **before**
scoring, never searched; the bench rejects a run whose class list was chosen using test scores (we record the class list hash
in the report and require it to equal the committed `genre_map_*.json`). Test: unit test of the hash guard. Effort S. P1.

**C7. Abstention and multi-label rule. `svm.py:114-133`, README:74.** [C] `predict_proba` of the SVC (scikit-learn's internal
Platt scaling with 5-fold CV), then: sort classes by probability and keep a class if `p > 0.15` **or** it is the maximum, up to
**3 labels**. With 6 classes the uniform probability is 1/6 = 0.167, i.e. the threshold of 0.15 is *below chance*, so the cap of
3 does all the work and the app almost always shows three labels. There is no "unknown" outcome. [R] "has features of several
genres". *Our gap:* PR #370 already lists close alternatives within a margin (good) but the thresholds 0.30/0.15 are hand-set
"provisional". *Build:* **calibrate the certainty words on validation data**: bin the top-1 margin (or head probability) of val
tracks, measure the empirical top-1 accuracy per bin with Wilson intervals, and set the three word thresholds so that "Fairly
sure" >= a target (for example 80 % measured), "Probably" >= 60 %, below that "Not sure"; store the table and its n in
`genre_rules.json` with the date and dataset. Also report the risk-coverage curve (accuracy when abstaining on the lowest x %).
Tests: (1) ECE function matches a hand-computed example; (2) given a frozen val prediction file, the thresholds derived are the
committed ones (regression test); (3) the bench fails if the measured accuracy of "Fairly sure" falls under its target.
Effort M. Priority **P1**. [M]

**C8. Failure and silence handling. README:84, `feature.py:123-141`.** [R] MFCC produced `nan`/`inf` (log of zero frames); the
fix is to overwrite them with 0. [C] `except Exception as e: print(e)` and the function then returns `None`, which the caller
does not handle. *Lesson:* drop silent frames (below a floor) *before* pooling, never zero-fill; and every classifier path must
return an explicit "unknown" with a reason. We already do the second (PR #370 `certainty`); add the first for any pooled
statistics. Test: a track with 30 % digital silence gives the same pooled vector (within 1 %) as the same track without the
silent part. Effort S. P2.

**C9. Models as pickles in git. `mysvm/data/*.pkl`, `svm.py:16-35`.** [C] `joblib.load` of committed pickles. Loading pickles
executes code, and `AGENTS.md` forbids committed weights (DJAI-037). *Our rule:* a trained head is stored as plain numbers
(JSON/`.npz` with shapes, dtype, training-data address, metrics, hash), loaded with no pickle, kept in the private release with
its address in `docs/SETUP.md`. A 2048x17 float32 logistic head is 139 kB; whether even that counts as "model weights" for
DJAI-037 is a **decision for the coordinator/owner**, flagged in section 7. Test: loader rejects a file whose shape or label list
does not match the manifest (also the E7 bug). Effort S. P1.

**C10. Web product behaviour. README:67-75; `fileupload/response.py`.** [R] Upload in 1 MB blobs, convert to wav, extract,
classify, delete the file, return JSON with either the top label or up to three. *Relevance:* confirms the customer-facing
shape we already target (one family plus runners-up). *Build:* none. Priority P3.

---

### 2.4 ruohoruotsi/LSTM-Music-Genre-Classification (2-layer LSTM over frame features)

Keras, PyTorch and PyTorch-Lightning ports of one model. [R] README:42-59 accuracy table.

**D1. It only looks at the first ~3 s. `GenreFeatureData.py:100, 117-119, 190-193`.** [C] librosa defaults (22.05 kHz, n_fft 2048)
with `hop_length = 512` (23.2 ms); `timeseries_length = 128` frames; `mfcc.T[0:128]`. 128 frames cover (128*512 + 2048)/22050 =
**3.07 s** (the repo's own comment says "~3.065 seconds, which is a bit small!"). The other ~27 s of each clip are discarded;
`:112-115` shows a clip is 1290 frames = 29.95 s. Any genre information after second 3 is unused, and inference
(`predict_example.py:377-390`) takes the first 3 s of whatever file is passed. *Our gap:* none for the tagger; lesson: windows
across the song (we do), and the rhythm path must not be trained on intros only. Priority P3 (informational), tested by C1's
shared sampler.

**D2. The 33-d frame vector. `GenreFeatureData.py:169, 190-193`; `predict_example.py:386-389`.** [C] per frame: columns 0-12
13 MFCC, column 13 spectral centroid, 14-25 12 chroma bins (`chroma_stft`), 26-32 spectral contrast (7 rows: librosa default 6 bands
plus valley). [R] README:18-22. *Our gap:* we already compute chroma for key (`setplan.estimate_key`, CQT) but pool nothing of
centroid/contrast/chroma statistics for genre. *Build:* `timbre.py::frame_stats(y, rate)` returning mean and std of these 33
dimensions over the song's active frames (66-d) as another registry entry in H (hypothesis: adds a little over MFCC alone,
nothing over Cnn14). Test: shape (66,), finite, stable across a 0.5 s shift. Effort S. P3. [M]

**D3. Model and size. `lstm_genre_classifier_keras.py:302-304`, docstring :224-234.** [C] LSTM(128, dropout 0.05, recurrent
dropout 0.35, return sequences) -> LSTM(32) -> Dense(8, softmax); **103,816 parameters** (82,944 + 20,608 + 264; matches
4*(128*(33+128)+128) = 82,944). Adam default lr 0.001, batch 35, **400 epochs**, no early stopping, no checkpoint selection
(model saved after the last epoch, :340-343). Tiny model, so the CPU cost of inference is negligible; the cost is in the
features. *Verdict:* a tiny trained head is the right order of size for us (compare a 2048x17 head, 35 k weights); a sequence
model over 23 ms frames is the wrong temporal scale for DJ music (see D9). Priority P3.

**D4. Eight classes, not ten. `GenreFeatureData.py:72-81`.** [C] `genre_list` = classical, country, disco, hiphop, jazz, metal,
pop, reggae: **blues and rock are dropped** (the README says "GTZAN", `:3`). Blues and rock are among the classes ordinary
GTZAN systems confuse most with jazz/country/metal ([ext]); the 600 used files are 420/120/60 per `docstring :241-247`. The numbers
are not comparable with ten-class GTZAN or with our 17 families. *Lesson (same as C6):* a class list is part of the result;
the bench prints it with its hash. Priority P2 (rule folded into C6).

**D5. How honest is 68.3 %? README:42-59, `GenreFeatureData.py:83-86`.** [R] test accuracy **0.6833** in both runs (GPU Oct 2017,
CPU May 2019): 41/60 each time, validation 0.767 and 0.700, training 0.781 / 0.874. [C] fixed `_train/_validation/_test`
folders chosen by the author; 60 test files (7-8 per class); GTZAN has repeated excerpts and artists across them [ext]. Wilson
95 % interval for 41/60 is about **56-79 %**, so "68 %" cannot separate this model from several simpler baselines. The
README itself lists the weaknesses (:34-40: GTZAN problems, no normalisation, too little dropout). *Lesson:* nothing here
supports a claim better than "GTZAN-like clips, artist overlap, small n". Test: as B6.

**D6. No input scaling. README:36; `lstm_genre_classifier_keras.py` (nothing before the LSTM).** [C] MFCC 0 is of the order of
-100 to -300 while chroma is 0..1; features go in raw. *Lesson:* every head in H standardises per feature using **train
statistics stored in the model manifest** (C4, C9). Priority P2.

**D7. Inference: first 3 s, argmax, no confidence. `predict_example.py:393-397`.** [C] `argmax` of the softmax; no abstention,
no runner-up, no window voting. *Our gap:* none (we show a word and alternatives). *Lesson:* never ship argmax alone. P3.

**D8. The data and weights are in the repo. README:4, `gtzan/`, `weights/model_weights.h5`.** [R]/[C] GTZAN audio (`_train` etc.)
and the trained weights are committed. [ext] GTZAN's redistribution terms are unclear and its recordings are commercial music.
Our rule (DJAI-037) already forbids both. Priority P3 (record only).

**D9. Temporal scale. `GenreFeatureData.py:100-119`.** [C] 128 frames x 23 ms = 3 s = about 1.5 bars at 120 BPM (a bar is 2 s) or
one bar at 80 BPM. An LSTM over this window cannot learn bar-level patterns (kick/snare/hat placement across 16 steps), while
our `rhythm_features` explicitly bins onsets into 16 steps per bar over many bars at a 5.8 ms hop (`genre.py:36-37`).
*Verdict:* our rhythm layer is the better temporal model; do not add recurrent nets. The open question is **fusion**, not
architecture (section 6). Priority P3.

**D10. Three framework ports of one model. `lstm_genre_classifier_{keras,pytorch,pytorch_lightning}.py`.** [C] The PyTorch
version (`:29-50`) takes only the last time step into a linear layer (same as Keras `return_sequences=False`). No
algorithmic difference. *Lesson:* none for us. Priority P3 (counted so the count of reading is complete).

---

### 2.5 jazdev/genreXpose (MFCC means + logistic regression)

Python 2 code, 5 modules, README of 159 lines. [R] **No accuracy number is stated**; only a confusion-matrix image and ten ROC
images are committed.

**E1. Feature call. `ceps.py:25-27, 52-55`.** [C] `wavfile.read`, then `X[X==0] = 1` (a hack so the log in MFCC does not see
zeros), then `scikits.talkbox.features.mfcc(X)` with its defaults (as we recall, [ext]: window 256, overlap half, FFT 512,
**`fs=16000` default**, 13 cepstra). GTZAN is 22,050 Hz and the sample rate is not passed on (the wav's `sample_rate` is read at
:25 and unused), so the mel filter placement assumes 16 kHz. Not run; a reading of defaults. *Lesson:* always pass the true
rate and record it with the feature. Test: `mfcc_stats(y, rate)` raises or resamples if `rate` differs from the declared analysis
rate. Effort S. P3.

**E2. Aggregation: trimmed mean of 13 numbers. `ceps.py:31-44, 63-73`.** [C] per track: mean over frames between 10 % and 90 % of the
track (`ceps[num_ceps/10 : num_ceps*9/10]`), 13 dimensions, no variance, no deltas. Trimming the first and last 10 % is the
same idea as our `linspace(0.1*span, 0.9*span)` window starts (good, we already do it). *Gap:* we pool nothing else; C3's 104-d
(mean + covariance) is the richer version. Priority P3.

**E3. Destructive dataset conversion. `utils.py:253-275`.** [C] every `.au` is opened with the format hint `"mp3"`, cut to 30 s, written
as `.wav`, and then the second loop **`os.remove`s every file under the dataset directory that does not end in `wav`**: the
originals are deleted. *Our rule:* "Preserve original audio; write outputs to their own directories" (AGENTS.md). Guard test in
the bench: a read-only dataset directory (chmod) must not change the run; the bench writes only under `--out`. Effort S. P2.

**E4. One 70/30 random split, plain logistic regression. `classifier.py:118-141`.** [C] `ShuffleSplit(n_iterations=1,
test_fraction=0.3, random_state=0)` (an API long removed from scikit-learn), `LogisticRegression()` with its defaults on the 13-d
unscaled means; only mean train/test *error* is kept (`:172-178`); **no number is printed or documented**. *Lesson:* a single
unstratified split cannot show variance; H uses grouped K-fold and prints mean +/- std. Priority P1 (shared with C5).

**E5. Per-class ROC/AUC and a confusion matrix. `classifier.py:154-169, 188-194`; `utils.py:278-317`.** [C] one-vs-rest ROC and AUC
for each genre (`predict_proba[:, label]`), and a confusion matrix normalised by **column sums** (`cm_avg / sum(axis=0)`) while the
axes are labelled "True class" on the rows: the figure shows **precision**, not recall, under a recall-looking label. A reading of
the committed PNG: the diagonal cells run from about 0.3 (blues, jazz, rock) to about 0.7 (classical), no overall number [R image].
*Our gap/lesson:* we have `confusion()`; we lack per-family AUC and the row/column convention. *Build:*
`per_class_auc(y, proba)` and `confusion_report(..., normalise="true")` that always states which axis it normalised;
test with a 3-class hand example (AUC 1.0 for a perfect separator, 0.5 for a constant; row sums 1). Effort S. P1 (inside H).

**E6. The saved model is the last fold's model, trained on 70 %. `classifier.py:131-141, 176`.** [C] `joblib.dump(clf, ...)` inside
the loop after the final split. Fine with one split but the shipped model never sees the held-out 30 %. *Lesson:* the final model
is refit on train+val with the **hyper-parameters frozen from CV**, and the manifest records that. Test: manifest field
`fit_on = "train+val"` and a hash of the track list; the bench compares. Effort S. P2.

**E7. Class order can silently change. `ceps.py:38` vs `tester.py:362-366, 357`.** [C] training labels are indices into
`GENRE_LIST` order; the tester builds `traverse = list(set(dirs) & set(GENRE_LIST))` (a **set**, arbitrary order) and maps the
predicted index through `traverse`, so the printed genre name can be wrong. *Our rule:* the label list travels inside the model
file; the loader refuses a mismatch (C9). Test: shuffle the label list in a manifest and expect a loader error. Effort S. P1.

**E8. The "live" tester cannot run as shipped. `tester.py:330, 344-368`.** [C] it imports `plot_roc`, which `utils.py` does not define
(only `plot_roc_curves`); the function ignores its `file_path` argument and reads a global `test_file`, hard-coded to the author's
home directory (`:368`). So the usage described in README section 5 was not exercised by the shipped test. *Lesson:*
an end-to-end smoke test that classifies **one synthetic file** from the CLI must be part of CI. Test: `djai ... genre` on a 6 s
synthetic click track returns a record with `genre.family` or `unknown`. Effort S. P2.

**E9. Taxonomy switch by config. `config.cfg:15-20`.** [C] `GENRE_LIST` = the ten GTZAN names, with a commented five-class subset
(blues, jazz, metal, pop, rock). Swapping the subset changes the difficulty and so the headline number. Same rule as C6/D4: the
taxonomy is a committed, hashed artefact. Priority P2.

**E10. Claims without measurements. README:146-158.** [R] "songs of the same genre have similar spectrograms ... we can easily
design a classifier", "improved performance by using MFCC": no number backs either. [C] the only measured artefacts are PNGs. *Lesson:*
our `docs/analysis/measurements/genre.md` must state, per claim, which of implemented / measured on these songs / listening
accepted it is (AGENTS.md wording). Priority P3.

---

## 3. Harness H: how we measure, automatically, on licence-safe data

The owner verifies nothing; acceptance is a CI-style gate that runs on the owner's PC or the session workspace (DJAI-099) and a
small synthetic fixture in unit tests. Audio never enters Git. Dataset addresses go into `docs/SETUP.md`.

**Data (all [ext], check licence and split definitions on each dataset page before use)**

| Dataset | Use | Licence situation (as we recall) | Caveat |
|---|---|---|---|
| FMA small / medium (Free Music Archive; 8 k clips x 30 s, 8 balanced genres / 25 k clips, 16 genres, plus a genre hierarchy with sub-genres) | genre head training and test for electronic, hip-hop, pop, rock, soul-rnb, folk, international | metadata CC BY 4.0; **each track has its own CC licence** and some are NC | check which tracks are usable for "internal evaluation only"; published splits are meant to be artist-disjoint, verify |
| MTG-Jamendo (about 55 k full tracks; 87 genre, 56 mood/theme, 40 instrument tags; ready-made splits) | multi-label genre, **mood/theme and instrument** tags, embedding similarity | tracks CC (per-track terms, several NC); annotations CC BY-NC-SA-like, verify | verify that the splits are artist/album-filtered; tag set contains house, techno, trance, drum'n'bass, dubstep, hip-hop etc. but **no arabic, amapiano, reggaeton, afrobeats** class at useful size |
| Groove MIDI v1.0.0 | rhythm only (already used by `genre_eval.py`) | CC BY 4.0 | drums only, toy synth |
| AcousticBrainz genre-task style data (descriptors, no audio) | train/evaluate a *descriptor-based* head and the label taxonomy | features CC0-like, labels from several sources | **no audio**, so it cannot score our Cnn14 or rhythm path end to end; use for taxonomy and label-agreement ideas only |
| GTZAN | **do not use as a gate** | unclear redistribution; known repeats and mislabels [ext Sturm 2013] | at most a smoke test, never the headline |
| Owner's private songs (private draft release) | the only data for arabic, amapiano, reggaeton, afrobeats, latin, rnb, ballad as customers hear them | owner's | labels are the owner's ID3 tags, i.e. **weak**: report agreement rate with a Wilson interval, never "accuracy" |

**Protocol (one tool, `tools/analysis/genre_bench.py`, plus the small modules named in the findings)**

1. Taxonomy: `genre_map_<dataset>.json` maps dataset tags to our 17 families; unmapped tags are skipped, never forced (the same
   rule as `genre_eval.py`). The file's hash is printed in every report (C6/D4/E9).
2. Splits: grouped by artist (A4, C5); if the dataset gives artist-disjoint splits use them and assert the property.
3. Windows: `window_starts(n, span)` shared by training and serving (C1); N windows per track; per-track aggregation (B9, A9).
4. Report per run: n tracks and n artists per class; top-1, top-3, macro-F1; per-family one-vs-rest AUC; confusion (axis stated);
   Wilson intervals; bootstrap by artist for the macro-F1; ECE and the risk-coverage curve for the certainty words; the cost
   block (wall seconds per track per stage, number of decodes, peak memory) so CPU cost is **measured**, not guessed.
5. Acceptance (automatic, no human): a change is accepted when (a) the lower bootstrap bound of macro-F1 beats the current method's
   point estimate on the same split, (b) per-word measured accuracy meets its target (C7), (c) no family's recall falls by more
   than 10 points without a recorded reason, (d) cost per track within budget (for the embedding path we need the measured
   number first; none exists yet, because the Cnn14 weights are not in this container). Rhythm-only results stay labelled
   "weak test" as in PR #370.
6. CI unit tests (no audio): group-split disjointness, `wilson`, `ece`, label-order round trip, loader manifest checks,
   `aggregate_windows`, `normalise_genre_tag`, `mfcc_stats` shape. The real runs are local jobs.

**Similarity (Mix ordering) acceptance, same harness**

* Retrieval: precision@10 and mAP of "same genre, **different artist**" neighbours of each track in the embedding; compare
  `mfcc_stats` 104-d, `cnn14_emb2048` and random.
* Tag agreement: Jaccard overlap of Jamendo mood/theme and instrument tags between a track and its nearest neighbour versus a
  random pair; accept if the embedding beats random by a set margin with a bootstrap bound.
* Order test on synthetic "libraries": sample 12 tracks from FMA/Jamendo, let `setplan` order them with the new cost term off
  and on; report (i) mean adjacent embedding cosine distance (must fall), (ii) genre switches per set using ground-truth genre
  (must not rise), (iii) the existing hard rules (BPM gaps, energy drops, key clash): **no increase in violations**. A pure
  timbre term must only break ties among equally good musical joins, so it enters with a small weight and its weight is fixed by
  this test, not by ear.
* None of this is listening acceptance. Reports must say "implemented / measured on these sets / not listened".

## 4. Embeddings for "sounds like" ordering

**N1 (ours, from the repos' lineage). Keep the Cnn14 embedding.** The 2048-d `fc1` output at `tagger.py:120` is already computed
for the genre tags; return it (`Cnn14Inference.__call__` returns `(scores, embedding)` or a second method) and average it over
the same 6 windows. Cost: zero extra forward passes. Build: add `embedding` to the record's `genre` block (or a new `similarity`
block) as float16 base64 or a small `.npy` beside the record (a derived analysis file, not weights; ledger decision needed
if the record schema is versioned); L2-normalise; cosine distance. Test (CI): the function returns shape (2048,), finite, unit
norm, and a fake "model" fixture returns deterministic vectors; (bench) section 3 retrieval metrics. Effort M. Priority **P1**.
[M]: whether the embedding is *good* for DJ similarity (it was trained on AudioSet tagging, not on listening behaviour; it will
cluster genre/instrument/vocal presence well and tempo/harmony poorly).

**N2. Add the Mix term.** `setlogic.pair_cost` gets `+ TIMBRE_WEIGHT * cosine_distance(a, b)` only when both profiles carry an
embedding; weight fixed by the order test above. Where: `reason/setlogic.py:236` and the explain path (`explain.py`) so the
reason text can say "similar sound" or "a change of sound". Test: unit test with two fake profiles where the cheaper pair is
the closer one; explain output names the term. Effort M. Priority P2 (after N1 is measured useful).

**N3. Deej-AI-style learned embeddings [ext].** Deej-AI trains a siamese network on short mel-spectrogram slices so that slices
from songs that appear near each other in **real playlists** get nearby vectors (word2vec-style), then orders tracks by distance.
We have no playlist data and public playlist dumps are not licence-safe. A *licence-safe approximation*: positive pairs = two
windows of the same track or tracks of the same artist/album in FMA/Jamendo, negatives = other artists (contrastive, small head on
frozen Cnn14 windows). That teaches "same production/performance", not "plays well after". **Not recommended yet**: it needs a
training pipeline and a bench before it can beat N1; keep as P3 behind N1's measurement.

**N4. Cheap fallbacks.** `mfcc_stats` (C3) when torch or Cnn14 is not installed; tempo/key/energy already exist.

## 5. Taxonomy, mood and energy, smart rules

**Mapping labels to DJ families (what each source can feed)**

| Our family | Open labelled audio | Notes |
|---|---|---|
| house, techno, edm/trance, dnb, dubstep | FMA electronic sub-genres and Jamendo tags (verify exact names in each tag file); AudioSet labels "House music", "Techno", "Electronic dance music", "Drum and bass", "Dubstep" via Cnn14 (PR #370 table) | sufficient to *train and test*; BPM and the rhythm templates already separate dnb/dubstep from the rest |
| hip_hop, trap | FMA hip-hop; Jamendo hip-hop/rap tags; AudioSet "Hip hop music", "Rapping" | trap vs hip_hop needs tempo+hat-roll rhythm evidence (existing), not available as an open label at size |
| rnb, pop, rock, metal, ballad | FMA soul-rnb, pop, rock; Jamendo pop/rock/metal | rock vs pop vs soul cannot be separated by rhythm (the brief); this is where a timbre/vocal embedding head helps most |
| reggaeton, afrobeats, amapiano, arabic, latin | **none at useful size in the open sets** (Jamendo/FMA have "world/international" buckets) | keep the rule layer (templates, tempo, sung language) and measure only on the private set as weak-label agreement; say so on the certainty word |

Do not merge families only to raise accuracy: C6/D4/E9 show how class-list choices inflate numbers.

**Mood and energy.** None of the five repos does either (they predict genre only). Cnn14's 527 AudioSet classes include mood
labels (e.g. "Happy music", "Sad music", "Tender music", "Exciting music", "Angry music", "Scary music" in the AudioSet
ontology, [ext]), which cost nothing extra since `tag_scores` already returns every score at or above 0.005. Mix already has a
fitted energy (`energy.py`, nested leave-one-out MAE about 0.08); mood is an optional second axis for the ordering (avoid
jumping "Sad" to "Angry" inside a build). Build: `mood_scores(tags)` returning those labels, evaluated on Jamendo mood/theme
tags with per-tag AUC (B11). Effort S-M. Priority P3 (not needed for genre).

**Smart-playlist rules and metadata normalisation.** The repos offer only two things: genre-as-free-text-ID3 (A6) and the
top-3 / 0.15 display rule (C7). Our additions: (1) normalise tag strings (A6); (2) normalise **artist/title** already done in
`metadata.py`; (3) rule layer for the *customer-visible* family: show the family with its word only if the word is calibrated
(C7), else "Not sure" plus the runners-up; (4) never let the tag override the audio unless the audio word is "Not sure" and the
tag maps to a family (a decision to record in the ledger by the coordinator, not here).

## 6. CPU cost per track

Nothing could be measured here: librosa and torch are not installed in this container and no Cnn14 weights were downloaded. What
the code says (estimates labelled as such):

| Pipeline | Per-track work (code) | Estimate (not measured) |
|---|---|---|
| DeepAudioClassification | sox spectrogram of the whole file, ~93 slices of 128x128 through a 34 M-param CNN (TF1) | seconds on CPU; training days |
| MusicGenreClassification | **599 librosa decodes** + 599 mel/MFCC calls, then an 87 M-param dense layer | dominated by decode overhead; slowest by far |
| mgc-ai | pydub decode of 30 s, `python_speech_features` MFCC (~3000 frames), 104-d stats, SVM `predict_proba` | well under a second |
| LSTM | whole-file `librosa.load` + 4 librosa feature extractors, only 128 frames kept, 104 k-param LSTM | about a second, wasted on the unused 27 s |
| genreXpose | `talkbox` MFCC + logistic regression | tens of milliseconds after decode |
| **Ours today** | 6 x 10 s Cnn14 forward passes (2 torch threads) + stems-based rhythm features | **unknown; the harness cost block (section 3, item 4) must measure it** |

The embedding route adds no passes; the 104-d MFCC fallback is the cheap path. Budget decisions wait for the measurement.

## 7. Open questions for the coordinator (not decided here)

1. A trained head (2048x17 floats, about 139 kB) is "model weights" under DJAI-037? Proposal: keep it in the private release,
   record its address in `docs/SETUP.md`, load from JSON/npz with a manifest.
2. Where the embedding is stored: in the analysis record or a beside-file; the record schema version bump is a ledger matter.
3. Whether the ID3 genre tag may influence the customer-visible family (section 5, point 4).
4. Licence review of FMA/Jamendo tracks used even for *internal* evaluation (NC terms).

## 8. Top 5

1. **N1: keep and use the Cnn14 2048-d embedding** (already computed at `tagger.py:120`, discarded at `:121`); feeds both the genre head and Mix similarity. P1, M.
2. **Honest harness H** (A4, A5, B6, C5, C6, D5, E4, E5): artist-grouped splits, per-track aggregation, n and Wilson/bootstrap intervals, hashed taxonomy, per-family AUC, cost block. Every accuracy claim in the five repos fails at least one of these checks. P1, M.
3. **Calibrated certainty words and abstention** (C7): thresholds derived from validation margin-vs-accuracy with ECE and risk-coverage gates, replacing the hand-set 0.30/0.15. P1, M.
4. **Light supervised head on frozen embeddings with multi-window training and per-track aggregation** (B9, C4, D3, A1/A9), trained on FMA/Jamendo for the families open data covers, fused late with the rhythm/tempo/tag scores; stored as JSON with a label-order manifest (C9, E7). P1, M.
5. **ID3 genre-tag normalisation** as a weak prior and as the weak-label audit set for the families with no open data (A6, B8). P1, S-M.

Next in line: `mfcc_stats` 104-d fallback (C3, P2), Mix `timbre` cost term (N2, P2), mood tags (P3), learned playlist-style embeddings (N3, P3).

## 9. Recommendation: how Sonobolt should do genre

**Do not train a genre CNN or LSTM from scratch, and do not copy any of the five systems.** Their numbers (17 %-85 %) come
from GTZAN-like data with song-level random splits, test sets of 60-300 clips, class lists chosen after scoring, and in two
cases leakage or no reported number; none of them tells us what a customer's library will see.

Build a three-layer stack, measured by harness H before any word changes:

1. **Evidence** (all already or almost computed): (a) the rhythm/tempo template score (PR #370), the only evidence for dnb,
   dubstep, trap, reggaeton, amapiano; (b) the AudioSet tag scores; (c) the **Cnn14 embedding**, mean over the 6 windows;
   (d) the normalised ID3 genre tag as a weak, optional prior.
2. **A small supervised head** (standardised multinomial logistic regression, then an MLP only if it beats it) on the embedding
   for the families that open data covers (house, techno, trance/edm, dnb, dubstep, hip_hop, rnb, pop, rock, metal, ballad),
   trained with many windows per track, split by artist, label list and scaler stored in a manifest. Fuse with (a) and (b) by
   a few fusion weights fitted on validation data, not hand-set. Families without open labels keep the rule evidence, and the
   certainty word for them is capped at "Probably" until the owner's private set gives an agreement rate.
3. **Honest words:** the customer-facing certainty word is derived from the measured validation accuracy of the margin bucket
   (C7), "Not sure" below the threshold, runners-up shown, and the sentence "a measured chance on open music, not a guarantee"
   until the private-library audit exists.

Hypothesis, not a result: this should lift rock/pop/soul separation, which rhythm cannot do (rhythm alone gave top-1 7.4 % on Groove
drums), and it gives Mix a similarity vector at no extra network cost. What it will not fix without data is arabic, amapiano,
reggaeton and afrobeats. The first deliverable should therefore be the harness (small, testable, no audio in CI), then N1, then the head.
