# Tagging, genre and similarity: deep dive of five repos

Date: 2026-12-03. Method: shallow clones read as data (nothing run, no weights downloaded). Five helper agents read one repo each; the coordinator spot-checked constants (musicnn 188-frame windows, Deej-AI n_fft 2048 / hop 512, our `energy.py:399`). "Reported by repo" = read from its code/config/docs. "Would need measuring by us" = nothing here is verified on Sonobolt data. External facts (licences, dataset terms) are labelled and some are from memory.

Finding counts: recognize 12, Deej-AI 12, musike 8, jellyfin-smartlists 17, WB Navidrome guide 6 (a guide with no config or .nsp samples; honest short count).

## Summary

- Only two of the five repos contain audio ML: **recognize** (a musicnn-style 15-class CNN) and **Deej-AI** (audio-to-playlist-embedding). musike is a YouTube-Music player with no audio analysis; the Jellyfin plugin and the Navidrome guide are metadata/rules only.
- **No repo gives accuracy we can trust.** recognize reports none; Deej-AI reports a validation cosine of 0.70 on a random (not artist-filtered) 80/20 split.
- recognize's 15 labels (Rock, Rap, Latin, Jazz, Electronic, Pop, Metal, RnB, Country, Reggae, Blues, Folk, Punk, World, New Age) collapse house/techno/dnb/dubstep/trap into "Electronic" and have no afro, arabic, amapiano, soul or reggaeton. Its weights have no licence file and training data is undisclosed: do not adopt them.
- The reusable value is in **method**: per-window softmax averaging, per-class thresholds with abstention, a coarse-family then sub-genre cascade, an embedding term for Mix ordering, and exact (not substring) genre-string matching.
- Our existing pieces: Cnn14 tagger (`src/djai/lean/tagger.py`), an embedding cosine in `src/djai/lean/hear/compare.py:53,260` (a comparison tool, not used by ordering), and `setplan.transition_score` (`setplan.py:564`) with key, BPM and energy only.

## Top 5

1. **Timbre/"sounds like" term in Mix ordering from the Cnn14 embedding** (Deej-AI F-series, recognize F9). Mean the 2048-d fc1 vector over windows, L2-normalise, add a soft cosine term to `transition_score` AND to the search cost (`reason/setlogic.py` `pair_cost`, cost matrix at `setplan.py:753-762`). Measure with artist-disjoint same-artist/same-album precision@k and tag-Jaccard@k. P1, M.
2. **Window voting with agreement as certainty** (recognize F3/F5). Average per-window probabilities over windows spread across the whole track, report the share of windows agreeing with the winner, and map to the customer certainty word. P1, S-M.
3. **Per-class thresholds and an "unclear" abstain rule fitted on validation data** (recognize F5). Replace hand-set `family_score` weights. P1, M.
4. **Genre head trained on frozen Cnn14 embeddings with a coarse-family then electronic-sub-genre cascade**, evaluated on artist-disjoint MTG-Jamendo/FMA splits (recognize F4/F8, Deej-AI "training without playlists"). P1, L.
5. **Genre/metadata string normalisation: exact whole-element membership, alias/family table, Unicode-safe title keys** (Navidrome F1, jellyfin F4/F9/F10). Includes fixing `energy.py:399`, which erases Arabic/Cyrillic/CJK titles with `encode("ascii","ignore")`. P1, S.

## Recommendation: how Sonobolt should do genre

Stop treating drum-stem rhythm as the genre classifier; keep it as one feature. Build genre as: (a) the Cnn14 embedding we already compute, averaged over windows sampled across the whole track (not only the first 60 s), (b) a small trained head (multi-label, sigmoid) on top, trained only on licence-safe labelled data (MTG-Jamendo for tags, FMA for genre; both with artist-disjoint splits), (c) a two-level cascade: coarse family (electronic / hip-hop / pop-rock / r&b-soul / latin / world), then sub-genre for electronic using tempo and rhythm templates as features, since tempo separates dnb/dubstep/house/techno well, (d) per-class thresholds and a margin/window-agreement rule that yields the customer certainty word and abstains ("unclear") rather than guessing. Customer-file genre tags and metadata are normalised and used as a prior, never as an override of audio. Acceptance is automated only: top-1/top-3, macro-F1 and abstention coverage-vs-accuracy on a held-out artist-disjoint split, with the current 7.4%/51.9% as the baseline to beat. Caveats: Jamendo/FMA likely lack amapiano, afro, arabic and reggaeton in volume (inference), so those stay rule/template based and must be reported as such; MTG-Jamendo is non-commercial research data (external), so trained weights need a licence check before shipping.

---

## Repo: nextcloud/recognize (v13.2.1) - music genre part (musicnn) and other audio parts

Repo path: /tmp/claude-0/s/982443862436/scratchpad/repos/recognize. Everything below was read from files only; nothing run, no weights loaded (only `models/musicnn/model.json` topology/manifest parsed with `python -I`). Line numbers verified with `cat -n`/`grep -n`.

### What the repo is
- Nextcloud app (PHP backend + Node.js/TensorFlow.js classifier scripts + Vue admin UI). 625 files, 2.2 GB checkout (almost all model weights: efficientnet, landmarks x6, movinet, musicnn 31 MB). package.json version 13.2.1 (package.json:3); HEAD commit dated 2026-11-23.
- Licence: code AGPL-3.0-or-later (COPYING; PHP headers; `package.json:25` says "MIT", conflicting, as a fact). Model weight licence: NOT stated anywhere in the repo. Training data: NOT named (README.md:50-59 rates music genre "yellow: training data is not freely available").
- Music part is small: 1 PHP classifier (`lib/Classifiers/Audio/MusicnnClassifier.php`, 50 lines), 1 Node script (`src/classifier_musicnn.js`, 173 lines), 1 model wrapper (`src/musicnn/MusicnnModel.js`, 122 lines), 15-label list (`src/musicnn/classes.js`), mel matrix (`src/musicnn/mel_matrix.js`, 257x96), rules (`src/musicnn_rules.yml`, 59 lines), graph model (`models/musicnn/model.json` + 8 shards).
- It is the ONLY audio ML in this repo. There is no AudioSet tagger, no embeddings export, no training code, no evaluation code, no accuracy numbers. (The Nextcloud 35 admin docs, external and not in repo, say a newer ExApp backend uses an Audio Spectrogram Transformer + a Hugging Face genre model; that is not in this checkout.)
- Non-music parts (brief): ImageNet EfficientNetV2 object tags, 6 landmark models, face detection/clustering (face-api.js), MoViNet-A3 video action tags, geo tagging, Nextcloud TaskProcessing glue, DB queue, background jobs, admin UI.

### Reported by the repo
- README.md:13 "Recognizes music genres"; README.md:25 model size "50MB" (actual musicnn dir is ~31 MB: 7x4194304 + 2693044 bytes shards); README.md:80 "a Musicnn neural network architecture ... see the original musicnn repository" (Pons & Serra, arXiv 1909.06654).
- CHANGELOG.md: 1.12.0 "Add newly trained musicnn model"; later "Fine-tune musicnn"; "Musicnn: Cut off shorter audio clip in wasm mode"; "Musicnn: Increase WASM timeout". A maintainer forum post (external, via web search, not in repo) says "15 top genres" and that classical music performed poorly.
- Test: `tests/ClassifierTest.php:765` only asserts that `Rock_Rejam.mp3` (file not in checkout; tests/res has only famous_people.json) gets tag `electronic` (line 729). No accuracy, no confusion matrix, no held-out set. Nothing about artist filtering or leakage can be assessed: no numbers are reported at all.

### Findings

### F1 Model = musicnn-style CNN with 15-way softmax head, 8.0M parameters
- **Where**: `models/musicnn/model.json` (signature/topology), `src/musicnn/MusicnnModel.js:39` (`tf.loadGraphModel`), `src/musicnn/classes.js:1`.
- **What it does**: TF.js graph model, format graph-model, generatedBy TF 2.8.0, converter 3.13.0 (reported by repo, model.json). Input `input_1` shape [-1, 188, 96, 1] (frames x mel bands), output `Identity` [-1, 15] (reported). Weight tensors read from manifest: front-end 1x1 temporal branches 51-channel x3 (BN 51), timbral convs 7x38 (204 filters) and 7x67 (204 filters), mid-end conv 7x561 -> 512, then two 7x1x512x512 convs with BN, back-end pooled feature BN [4194], dense 4194->512 (ReLU) + BN, dense 512->15 (all read from the weight manifest). Sum of all weight-tensor elements = 8,013,293 (my sum over the manifest, includes tiny int constants). 4194 = 2 x (561 + 3x512) (inferred: max+mean pooling of concatenated mid-end layers, the standard musicnn back-end). So this is the published MSD_musicnn topology with the 50-tag head replaced by 15 (inferred; the original 50-tag head is external knowledge). Output is raw dense logits (last op BiasAdd, no sigmoid/softmax in graph); softmax is applied in JS (`MusicnnModel.js:82`), i.e. classes are treated as mutually exclusive (single-label), not multi-label tags.
- **Our gap**: we have no learned genre/tag model except PANNs Cnn14 (`src/djai/lean/tagger.py:1`, 527 AudioSet classes, 32 kHz). Nothing musicnn-like.
- **Build proposal**: do not adopt these weights (unnamed training data, no licence statement, 15 coarse classes). If we want a small CPU backbone, implement the musicnn architecture ourselves in `src/djai/lean/hear/musicnn_like.py` and train/fine-tune on MTG-Jamendo (CC BY-NC-SA audio, genre/mood tags) or FMA. Test: shape/param-count unit test (expected 8.0M for the same config), and a measurement on MTG-Jamendo genre split (ROC-AUC/PR-AUC per tag, artist-disjoint official split). Effort L.
- **Helps**: genre accuracy, track similarity (embedding from the 512-d dense layer)
- **Priority**: P2

### F2 Front-end: 8 kHz mono, 512-point STFT, hop 256, 96-band mel matrix, log magnitude
- **Where**: `src/musicnn/MusicnnModel.js:49-60` (ffmpeg), `:72` (STFT), `:73` (mel + log), `src/musicnn/mel_matrix.js` (257 rows x 96 cols, max entry 0.9932).
- **What it does**: ffmpeg decodes to `-f wav -ac 1 -ar 8000 -acodec pcm_s16le` (reported; 8 kHz mono 16-bit), read with `wav-decoder`, channel 0 as float32. `tf.abs(tf.signal.stft(song, 512, 256, 512))` = frame 512 samples (64 ms), hop 256 (32 ms), fft 512, so 257 bins, 31.25 steps/s (reported; window function is tfjs default, a Hann window - inferred from tfjs API, not set in repo). Mel: `tf.matMul(spectrogram, MEL_MATRIX)` where the matrix is 257x96 with triangular filters; I measured the first filter peaking at bin 2 (31.2 Hz) and the last filter peaking at bin 249 = 3890 Hz, covering bins 243..255, so fmax is about 4 kHz = Nyquist (inferred from my parse of the matrix, bin = k*8000/512). Then `log(clip(mel, 1e-6, MAX))` (reported). Note this is log of the magnitude mel, no power, no `log10(10000*x+1)` compression that the original musicnn uses (external knowledge, unverified) - the model was retrained/fine-tuned on this front-end (CHANGELOG), so the two are not interchangeable with original musicnn weights.
- **Our gap**: our tagger is 32 kHz (`tagger.py:105`: 32000 <= samples <= 32000*10). An 8 kHz front-end throws away everything above 4 kHz (hi-hats, air, brightness), which matters for house/techno vs trap hats; we have none of this.
- **Build proposal**: when training our own small genre head, compute log-mel at 16 kHz or 22.05 kHz, n_fft 1024, hop 256..512, 96-128 mels in `src/djai/lean/hear/logmel.py` (pure numpy, reuse librosa-free code if already in repo; check `src/djai/lean/hear/` first). Test: unit test that mel filterbank rows sum/peaks match a reference computed with an independent implementation to 1e-5; round-trip of a 1 kHz sine lands in the expected mel band. Effort S.
- **Helps**: genre accuracy (front-end for any new model)
- **Priority**: P3

### F3 Clip length, windows and aggregation (mean of per-window softmax)
- **Where**: `src/musicnn/MusicnnModel.js:55` (`-t`), `:75-84`.
- **What it does** (all reported by code, durations inferred): decodes only the FIRST 120 s of the file (`-t 120`; 12 s in pure-JS/WASM mode). That is 960,000 samples -> 3748 STFT frames (inferred: floor((960000-512)/256)+1). Frames are cut into non-overlapping windows of 188 frames = 188*256/8000 = 6.016 s (inferred). The code drops the remainder at the START: `tf.slice(mel, [min(188*30, T - floor(T/188)*188)])` (line 75) - for 3748 frames the remainder is 176, so it skips the first 176 frames (~5.6 s) and keeps 19 windows (~114 s). The `188*30` bound is never reached because T is capped at ~3748 (dead branch; inferred). All windows are stacked into ONE batch (`tf.stack`, line 78), one `predict` call, then softmax per window (line 82) and `tf.mean(probabilities, 0)` over windows (line 84) = soft vote / average of probabilities. No median, no confidence-weighted voting, no per-window reporting, no variance. WASM mode: 12 s gives exactly 1 window of 6.0 s.
- **Our gap**: our PANNs path uses "up to 6 windows x 10 s" (task brief; `tagger.py:105`). We have window averaging there; we do not sample across the whole song (musicnn also only takes the first 2 minutes, which is intro-biased for DJ tracks with long intros).
- **Build proposal**: for any new genre model sample windows across the full track (e.g. at 10/30/50/70% positions or inside detected sections from `src/djai/lean/sections.py`) and keep per-window probabilities so we can report window agreement (share of windows whose top-1 equals the final label) as an honest confidence. File: `src/djai/lean/hear/window_vote.py`. Test: synthetic per-window probability arrays -> expected top-1, agreement and entropy; plus on FMA-small compare "first 2 min" vs "spread windows" top-1 accuracy. Effort S.
- **Helps**: genre accuracy, certainty wording
- **Priority**: P1

### F4 The exact 15 labels and how they map to DJ genres
- **Where**: `src/musicnn/classes.js:1`, `src/musicnn_rules.yml:1-59`.
- **What it does**: output index order (reported): `['Rock','Rap','Latin','Jazz','Electronic','Pop','Metal','RnB','Country','Reggae','Blues','Folk','Punk','World','New Age']`. Labels are lower-cased and cut at the first comma (`classifier_musicnn.js:96`), then tag names in Nextcloud are the same words (rap, jazz, pop, rock, country, folk, new age, rnb, latin, electronic, metal, reggae, blues, punk, world). Mapping to our DJ targets (my judgement, inferred, not in repo): Electronic -> house/techno/dnb/dubstep/trap (all collapsed, cannot be separated); Rap -> hip-hop and trap (partly); Latin -> latin/reggaeton (partly); Reggae -> reggaeton/dancehall (weak); RnB -> r&b and soul (partly); Pop -> pop; Rock/Metal/Punk -> rock; World -> afro/arabic/amapiano (very coarse, unknown); no label for afro, arabic, amapiano, dnb, dubstep, house, techno, trap, soul, disco, funk, dance. Four of our target classes (house, techno, dnb, dubstep) are all "electronic".
- **Our gap**: our rhythm templates (`genre_rules.json` on branch claude/analysis-pr7-genre-20261203) have the fine electronic classes but not rock/pop/soul; musicnn's label set has the opposite coverage (coarse electronic, good rock/pop/rap/jazz/country split). They are complementary only in principle; the 15-label head is not enough for DJ use.
- **Build proposal**: a two-stage cascade in `src/djai/lean/genre_cascade.py`: stage 1 coarse family (electronic / hip-hop / rock / pop-rnb-soul / latin / world / jazz-blues / folk-country) from a learned model; stage 2 electronic sub-genre from drum-stem rhythm templates. Test: measurement on MTG-Jamendo genre tags (e.g. house, techno, drumnbass, hiphop, rock, pop, soul, rnb, latin, reggae, world available among its 87 genres) with an artist-disjoint split; report top-1/top-3 per family. Effort M.
- **Helps**: genre accuracy
- **Priority**: P1

### F5 Thresholds, "confidence" and (lack of) abstention
- **Where**: `src/musicnn_rules.yml:1-59`, `src/classifier_musicnn.js:87-119`, `:120-158`.
- **What it does** (reported): per-class thresholds on the averaged softmax probability: rap 0.18, jazz 0.2, pop 0.15, rock 0.10, country 0.3, folk 0.12, new age 0.15, rnb 0.2, latin 0.25, electronic 0.35, metal 0.3, reggae 0.2, blues 0.1, punk 0.6, world 0.2. Take `topK: 6` classes (line 87-89), keep each whose probability >= its own threshold (lines 103-111; `probability < 0.0` is a no-op). Output is zero to six genre words, a list of strings; no scores are stored, only tags. Because softmax sums to 1 and thresholds are low (0.10 for rock, blues), several tags per track are common. A second "category sum of squares" aggregation (lines 120-158, sqrt of the sum of p^2 per category, needs `catCount > 1`) can never fire here because each rule has only one `label` and no `categories` (inferred dead code, copied from the image classifier). Abstention = returning `[]` when nothing passes; no calibration, no margin check, no entropy. The thresholds look hand-tuned (thresholds differ per class, rock 0.10 vs punk 0.6) with no measurement in the repo.
- **Our gap**: we show a certainty word in the UI (brief); `tagger.py` is "uncalibrated" (brief). We have no per-class thresholds learned from data. Grep of src/djai/lean found no calibration of genre scores.
- **Build proposal**: per-class thresholds and an abstain rule fitted on a validation split: temperature scaling + per-class F1-optimal threshold + "top1-top2 margin < m or window agreement < a -> say 'mixed/unclear'". File `src/djai/lean/genre_calibrate.py`; data from MTG-Jamendo/FMA validation set; store a small JSON next to `genre_rules.json`. Test: ECE and risk-coverage curve on held-out artist-disjoint split; unit test that abstention rises monotonically as margin threshold rises. Effort M.
- **Helps**: genre accuracy (honest certainty), metadata
- **Priority**: P1

### F6 ffmpeg decode settings and CPU threading
- **Where**: `src/musicnn/MusicnnModel.js:49-62`; `lib/Classifiers/Classifier.php:191-197`; `lib/Service/SettingsService.php:71,87` (`ffmpeg_binary`).
- **What it does**: uses the bundled `ffmpeg-static` ^4.4.0 (package.json:36), args `-i path -f wav -ac 1 -ar 8000 -acodec pcm_s16le -t 120 [-threads N] -` piped to stdout (reported). Down-mix is ffmpeg default (plain channel average), no loudness normalization, no resampling filter options, no start offset. PHP sets `RECOGNIZE_CORES` from setting `tensorflow.cores` and pins the node process with `taskset -cp 0,1,...` (Classifier.php:197), and runs under optional `nice` (`nice_binary`, `nice_value`). Allowed audio mimetypes: audio/mpeg, mp4, ogg, vnd.wav, flac (`lib/Constants.php:12`). Ignore marker `.nomusic` (Constants.php:18).
- **Our gap**: we already decode at 32 kHz for PANNs (`tagger.py`) and have our own decode; nothing missing except that we never trim to a fixed region.
- **Build proposal**: none beyond F3; at most note that loudness-normalizing the clip before logmel would make the model robust to quiet masters (test: genre top-1 invariant under +-12 dB gain on 50 FMA clips). Effort S.
- **Helps**: other
- **Priority**: P3

### F7 CPU cost, batch size, timeouts
- **Where**: `lib/Classifiers/Audio/MusicnnClassifier.php:21-22,39`; `lib/Classifiers/Classifier.php:191`; `lib/Service/SettingsService.php:66,80`; `src/classifier_musicnn.js:9-27,167`.
- **What it does**: PHP process timeout = number of files x `AUDIO_TIMEOUT` 40 s (native tfjs-node), or x `AUDIO_PUREJS_TIMEOUT` 420 s in pure-JS/WASM mode (reported constants). Those are upper bounds from the code, not measured per-track speeds: they imply the authors expect well under 40 s per 2-minute clip on CPU (inferred). Queue batch size `musicnn.batchSize` = 100 files per job (default, SettingsService.php:66; 20 in the "concurrency"/PUREJS defaults, :80). One node process is started per batch and the model is loaded once, files are processed sequentially via stdin paths (classifier_musicnn.js:81-85). Inside a file all ~19 windows go through one forward pass (MusicnnModel.js:78-80). Backends: tfjs-node (native TF CPU, AVX needed per README), tfjs-node-gpu (`RECOGNIZE_GPU`), or tfjs pure-JS cpu backend (`RECOGNIZE_PUREJS`, 12 s clip). Tests skip musicnn in WASM mode ("Cannot run musicnn with purejs/WASM mode", ClassifierTest.php:590,672).
- **Our gap**: n/a (Python/torch). For cost see "CPU cost per track".
- **Build proposal**: if we add a small CNN (F1), benchmark ms/track on the session CPU and record it in a measurement note; unit test with a time budget on a 30 s clip. Effort S.
- **Helps**: other
- **Priority**: P3

### F8 Single-label softmax head vs multi-label tagging (design warning)
- **Where**: `src/musicnn/MusicnnModel.js:81-84`.
- **What it does**: softmax over 15 genres forces probabilities to sum to 1, so a track that is genuinely house with a pop vocal gets split mass (electronic 0.4 / pop 0.3), and a track not in any class still gets confident mass on the nearest class. Threshold electronic = 0.35 (yml:162) is therefore a tight bar for electronic-heavy but mixed tracks (reported constant; effect is inferred). With only the argmax-style softmax output, the repo cannot tell "out of vocabulary" from "mixed".
- **Our gap**: PANNs AudioSet output is sigmoid multi-label (527), so we already have independent scores, but uncalibrated. No genre classifier of ours handles out-of-vocabulary.
- **Build proposal**: use sigmoid (multi-label) heads with an explicit "other/none" calibration from validation negatives. Test: on FMA/Jamendo held-out tracks outside the label set, false-positive rate at the chosen threshold must be under a stated bound; report it. File `src/djai/lean/genre_calibrate.py` (same as F5). Effort M.
- **Helps**: genre accuracy
- **Priority**: P2

### F9 Embedding / similarity: the repo gives none, but the graph shows where to cut
- **Where**: `models/musicnn/model.json` topology (dense 4194->512 then BN then dense 512->15); `MusicnnModel.js:42-44` only returns the final output.
- **What it does**: only the 15 logits are exposed. Penultimate layer (512-d after ReLU+BN) and the 4194-d pooled feature exist in the graph but are never used. In the original musicnn paper (external) these penultimate/pooled features are used as embeddings for transfer; here nobody does.
- **Our gap**: for set ordering `src/djai/lean/setplan.py` uses key, BPM and energy only (no timbre; confirmed by grep: no embedding/cosine in setplan.py). We already have an embedding cosine for a different purpose at `src/djai/lean/hear/compare.py:53` (mean PANNs Cnn14 2048-d clip embedding cosine, up to 6 windows) and `compare.py:260`, but it is not used in Mix ordering.
- **Build proposal**: reuse our existing PANNs embedding (`tagger.py`) in `src/djai/lean/setplan.py` as a timbre-distance term in `transition_score`, weight capped (e.g. 0.15 of score) and off when the tagger is not installed. Test: unit test that transition_score is unchanged when embeddings are None, and that adjacent-track cosine improves monotonically in a toy set; measurement: on MTG-Jamendo tracks of the same genre/mood, mean cosine of same-tag pairs minus different-tag pairs (AUC of cosine for "shares genre tag"), to show the embedding carries "sounds like". Effort M. No need for the musicnn weights.
- **Helps**: track similarity for Mix ordering
- **Priority**: P1

### F10 Tag-to-label settings in PHP (how labels become Nextcloud tags)
- **Where**: `lib/Classifiers/Audio/MusicnnClassifier.php:44-48`, `lib/Service/TagManager.php:75-84`.
- **What it does**: classifier output (list of strings) goes to `TagManager::assignTags(fileId, tags)`: each string becomes a collaborative system tag (created if missing), plus a "processed" tag; tags are merged with existing ones (`array_unique(array_merge(...))`), never removing old tags. Status keys `musicnn.status`, `musicnn.lastFile`. There is no mapping table in PHP: label strings are the tags, thresholds live only in `musicnn_rules.yml`. Per-model enable flag `musicnn.enabled` default 'false' (SettingsService.php:46).
- **Our gap**: n/a. For us the equivalent is storing genre + certainty word + per-class scores in the track analysis record; no tag layer needed.
- **Build proposal**: none needed; keep scores (not just tags) in our record so thresholds can be re-tuned without re-running inference. Effort S.
- **Helps**: metadata
- **Priority**: P3

### F11 TaskProcessing "audio classification" glue (non-music-ML)
- **Where**: `lib/TaskProcessing/AudioClassificationTaskType.php:18-71`, `lib/Classifiers/TaskProcessing/AudioClassifier.php`, `lib/Classifiers/AbstractTaskProcessingClassifier.php:23` (`BATCH_SIZE = 256`).
- **What it does**: registers a Nextcloud TaskProcessing task type `recognize:audio:classification` with input ListOfAudios and output ListOfTexts ("comma separated list of categories" per audio); when `taskprocessing.enabled` is true the queue files are sent to an external provider instead of local musicnn (`ClassifyMusicnnJob.php:44-50`), 256 files per batch. It implements no model itself.
- **Our gap**: none relevant.
- **Build proposal**: none.
- **Helps**: other
- **Priority**: P3

### F12 Test and evaluation practice (what is missing)
- **Where**: `tests/ClassifierTest.php:670-731,765`.
- **What it does**: one integration test: one MP3 expected to yield `electronic`. No labelled corpus, no held-out set, no metric.
- **Our gap**: our rhythm genre has a measured number (Groove MIDI: top-1 7.4%, top-3 51.9%, from the brief); the audio-model path has none.
- **Build proposal**: an evaluation harness `tools/eval_genre_fma.py` (name is a proposal; check `tools/` for an existing harness first) running our genre function over FMA-small (8000 x 30 s, 8 balanced genres, CC per track) and MTG-Jamendo genre subset, with artist-disjoint folds, reporting top-1, top-3, macro-F1, ECE; GTZAN only as a sanity check (known duplicates, mislabels and artist leakage). Test is the harness itself plus a unit test on the metric code. Effort M.
- **Helps**: genre accuracy
- **Priority**: P1

### Would need measuring by us
- Whether this exact model (if we ever used it) gets any DJ genre right: no accuracy is reported. The only test claim is one MP3 -> `electronic`.
- Real CPU seconds per track (the 40 s / 420 s constants are timeouts, not benchmarks).
- Effect of first-120-s-only sampling on tracks with long intros.
- Whether an 8 kHz front-end is enough for house vs techno vs dnb vs trap (probably not for hat-based cues; inferred).
- Model weight licence and training data: unknown, cannot be established from the repo.

### CPU cost per track
- Repo gives no benchmark. Constants: timeout 40 s per file (native), 420 s per file (WASM, 12 s clip) (reported). Work per track (inferred): ffmpeg decode + resample of 120 s to 8 kHz mono (well under 1 s on a modern CPU), STFT of ~3750 frames, a 257x96 matmul, then 19 windows x (188x96) through a ~8M-parameter CNN. Rough MAC estimate (inferred, my arithmetic from layer shapes, treat as an order of magnitude): the 7x561x512 conv over ~(188 x 1) time positions and the two 7x512x512 convs dominate, about 0.1-0.5 GMAC per 6 s window, so a few GMAC per track, i.e. roughly 1-5 s per track on one modern CPU core (inferred, unmeasured). Memory: whole 120 s spectrogram plus all windows in one batch (inferred ~20 MB tensors). Model load once per batch of up to 100 files.
- For comparison our PANNs Cnn14 is ~80M parameters (inferred from the architecture, not read here), so a musicnn-sized model is about 10x smaller.

### Dataset facts
- Training data of `models/musicnn`: NOT stated in the repo. The label set looks like a coarse genre taxonomy of the Million Song Dataset family (MSD Allmusic/Tagtraum-style, inferred from names, unverified; original musicnn weights are MSD- or MTT-trained, external knowledge). CHANGELOG says "newly trained" and "fine-tuned" by the Recognize maintainers on unnamed data. README.md:55 admits the training data is not freely available. Known flaw (external, forum post found by web search): poor results on classical music because training lacked diverse samples.
- Datasets named elsewhere are image/video only (ImageNet, Landmarks v1, MoViNet/Kinetics); not relevant for music.
- Licence facts: repo code AGPL-3.0-or-later (COPYING), package.json says MIT (inconsistent); musicnn architecture/original repo licence (external: ISC-style for code, MSD/MTT data have their own terms) not in this repo; the shipped musicnn weights have no licence file, so their reuse terms are undetermined. Owner does not care about licences, but a model with unknown training data also has unknown bias, so I would not rely on it.

### Things the repo does NOT give us
- No music accuracy numbers, no confusion matrix, no held-out evaluation, no data-leakage information.
- No fine DJ genres (no house, techno, dnb, dubstep, trap, afro, arabic, amapiano, soul, reggaeton labels; "electronic" is one bucket).
- No embedding export, no similarity code, no tempo/key/energy/mood tags.
- No calibration beyond hand-set per-class thresholds; no confidence or abstention logic besides "empty list".
- No training code or data, no model card, no weight licence.
- No AudioSet / audio-event tagging in this checkout (only musicnn); no stem or drum analysis.
- Pure ideas worth taking (our own implementation): (1) mean of per-window softmax over non-overlapping ~6 s windows (F3), (2) per-class thresholds with an empty-result abstention (F5, but we should fit them on data), (3) cascade design (F4), (4) keep scores, not only tags (F10).

---

## Repo: Deej-AI (teticio/Deej-AI) — findings for Sonobolt

Labels: "reported" = read from code/config/README/notebook output. "inferred" = my reasoning. "external" = not in repo.
All paths are under /tmp/claude-0/s/982443862436/scratchpad/repos/Deej-AI (omitted below).

### What the repo is
- Playlist-supervised audio embedding for "sounds like" recommendation, ordering and "join the dots" paths. Master's project by R. Dargavel Smith (MBIT); website deej-ai.online (separate repo).
- Size: 3,774 lines of Python in 28 files (root scripts + `train/`), 17 notebooks, Makefile, 2 YAML configs. Python, TensorFlow/Keras (2018 original, inference), PyTorch Lightning + gensim (2023 retrain in `train/`), Dash UI.
- Licence: GPL-3.0 (`LICENSE`, reported). Model weights are not in the repo: README links a Google Drive file (line ~60 "downloaded the model weights"), and the retrain uses the `audiodiffusion` pip package's `AudioEncoder` class (`train/requirements.txt`, `train_mp3tovec.py:11`). That package/HF model "teticio/audio-encoder" licence: NOT verified (huggingface.co is not reachable from this session; it needs allowing in the network settings).
- Training data: scraped Spotify playlists. Not redistributed (README: "drop me an email"). Training on scraped Spotify metadata and 30 s previews is not licence-safe for us.
- Honest scale: 240,000 playlists / 3.98 M unique tracks (original); 1 M playlists and 1 M tracks (2023 retrain, README UPDATE line 7).

### Pipeline in one paragraph
1. Word2Vec on playlists ("Track2Vec"): track id = word, playlist = sentence, 100-d. 2. A CNN regresses the Track2Vec vector from a 5 s log-mel image (cosine loss), so it generalises to audio without playlists. 3. For a whole file: cut it into 5 s slices, run the CNN on each slice (one 100-d vector per slice), combine slices with a TF-IDF weighted sum into one vector ("MP3ToVec"). 4. Similarity = cosine. Playlists = repeated nearest-neighbour of the sum of the last 3 vectors. Join-the-dots = nearest tracks to points on the line between two track vectors.

### Reported by the repo (claims) vs honesty
- Claims (README line 29, notebooks): baseline (one constant vector, no audio) cosine 0.52 (notebook output loss -0.5275, `Speccy_2D.ipynb` cell 19); trained CNN best val cosine 0.70 (train -0.7014 / val -0.6969 in cell 13 output, then val worsens to -0.6784 = overfit). So the audio model explains only 0.70 vs 0.52 trivial baseline: weak regression, author says "The score, of course, is still very low".
- No retrieval metric anywhere (no precision@k, no same-artist test, no tag/genre test, no listening test). `Compare_results.ipynb` and `Deej-A.I.ipynb` are eyeballed neighbour lists. README says "Perhaps a crowd sourced Coca Cola test is called for".
- Split: `train_mp3tovec.py:127` random 80/20 `random_split` over tracks, no artist or album grouping; `deduplicate.py:439-443` merges only exact same (artist,title). Same-album/remaster/live duplicates leak across train/val and inflate val cosine. Original notebooks use train/val/test directories of unknown split (not stated).
- Fair negatives the author reports: a randomly initialised CNN (no training) already "good at spotting genres and structurally similar songs" (README line 37). So part of the benefit is the spectrogram and TF-IDF, not playlist learning. The trained net mainly changes behaviour "when in doubt".
- README line 37: "particularly good at recognizing classical music, spoken word, hip-hop and electronic music": subjective, no numbers.

### Findings

### F1. Mel front end and slicing constants
- **Where**: `MP3ToVec.py:52-57,74-80`; `Deej-A.I.py:218-223,231-237`; `config/mp3tovec.yaml` (mel block); `notebooks/Get_spectrograms.ipynb` cell 0.
- **What it does** (reported): `librosa.load(path, mono=True)` at librosa default 22050 Hz; `melspectrogram(n_fft=2048, hop_length=512, n_mels=96, fmax=sr/2)`; slice = 216 frames = 216*512/22050 = 5.016 s (computed). Per slice: `power_to_db(ref=np.max)` then min-max to [0,1] (`MP3ToVec.py:77-80`; skip scaling if flat). Slices non-overlapping; trailing partial slice dropped (`S.shape[1] // 216`). A 30 s preview gives 5 slices (inferred). Retrain version uses `audiodiffusion.mel.Mel` (x_res 216, y_res 96, n_fft 2048, hop 512), 8-bit PNG per slice, scaled to [-1,1] (`train_mp3tovec.py:34`) and `ref=n_fft//2` (`calc_spectrograms.py:161`). The original used scipy `toimage` PNG of the whole 5 s log-mel (min-max to 0-255). Note per-slice min/max normalisation removes absolute loudness; slice contrast is relative.
- **Our gap**: we have a 22050 Hz analysis rate (`energy.py:66`) and librosa mel (`energy.py:206`), MFCC bar features (`sections.py:341-375`) but no timbre/"sounds like" vector per track, and no per-slice embedding.
- **Build proposal**: new `src/djai/lean/similarity.py` with `slice_logmel(y, sr)` using these constants (our own code). Test: unit test for shape (96,216), range [0,1], slice count for 30 s = 5. S.
- **Helps**: track similarity for Mix ordering.
- **Priority**: P2.

### F2. CNN architecture (the "audio to embedding" net)
- **Where**: `train/pt_to_tf.py:62-104` (full layer list, reported), `notebooks/Speccy_2D.ipynb` cell 10 (Keras summary output); PyTorch `AudioEncoder` is external code.
- **What it does** (reported): input (96,216,1). 3 blocks of [SeparableConv2D(k=3, same, 32/64/128 filters) -> LeakyReLU(0.2) -> BatchNorm -> MaxPool 2x2 -> Dropout 0.2/0.3/0.4]; Flatten (12*27*128 = 41,472); Dense 1024 -> LeakyReLU -> BN -> Dropout 0.5; Dense 100 (linear, embedding). Params: notebook summary 42,587,213 total / 42,584,717 trainable; I recomputed trainable = 42,584,717 (exact match). 99.7% of params are the flatten->Dense(1024) layer (42.47 M). Compute (inferred): ~67 M multiply-adds per 5 s slice.
- **Our gap**: nothing similar. Our only deep model is PANNs Cnn14 (`tagger.py:52-121`).
- **Build proposal**: do not copy the 42 M-param flatten head (overfits: val worsens after epoch ~2 in the notebook). If we train our own, use a small conv trunk + global mean/max pooling over time and frequency (like Cnn14 `tagger.py:118-119`) so any clip length works. File `src/djai/lean/similarity_net.py`. Test: parameter count < 5 M, output (B,D), invariance to clip length. M.
- **Helps**: track similarity.
- **Priority**: P3 (see F10 for the cheaper route).

### F3. Training target: Word2Vec on playlists (Track2Vec)
- **Where**: `train/train_track2vec.py:127-134`, `config/track2vec.yaml`; original `notebooks/Track2Vec.ipynb` cells 4 and 6; dedupe `train/deduplicate.py:432-443`.
- **What it does** (reported): gensim Word2Vec(sentences=playlists, min_count=1 in the retrain after the dedupe step already dropped tracks with <10 playlist appearances [`deduplicate.py:432`, default 10]; original `min_count=10`), `window=2`, `vector_size=100` (`size` in old gensim), `batch_words=10000`, `epochs=15` (`iter=15` original), `sg=0` (CBOW). Unset = gensim defaults (inferred, from the docstring pasted in notebook cell 5): negative sampling `negative=5`, `hs=0`, `alpha=0.025`, `sample=0.001`, `ns_exponent=0.75`, `cbow_mean=1`. Original data: 238,593 playlists (Spotify-owned playlists excluded), 3,981,436 unique tracks, vocab 452,130 after min_count 10 (notebook outputs). Only 320,952 had a preview URL (`Get_spectrograms.ipynb` output). Retrain: ~1 M playlists, ~1 M tracks (README). The word2vec loss is printed per epoch but no downstream metric exists.
- **Our gap**: no playlist data; none licence-safe.
- **Build proposal**: replace with a co-occurrence signal on licence-safe data (see section "Training without playlists"). Same gensim recipe is trivial to re-implement for any "bag of related items". Test: neighbour recall vs held-out group co-membership. M.
- **Helps**: track similarity.
- **Priority**: P2.

### F4. Audio -> Track2Vec regression: loss, optimiser, epochs, data
- **Where**: `train/train_mp3tovec.py:86-107,127,288-300`, `config/mp3tovec.yaml`; original `Speccy_2D.ipynb` cell 13.
- **What it does** (reported): loss = mean(1 - cosine(y_hat, y)) (`:89`), y = the track's Track2Vec vector; Adam lr 1e-3 (`:107`); batch 1024, 8 workers, `max_epochs: 500`, GPU; checkpoint best `val_loss` only (`:288-294`); random 80/20 split (`:127`). Input = ONLY the first 5 s slice of the 30 s preview (`calc_spectrograms.py:161`, `slice=0`; README: "first 5 seconds"). The author concedes the first 5 s can be unrepresentative (README line 29: Queen "Don't stop me now" got Brian May's guitar solo). Original: Keras fit_generator, batch 32, 1000 steps/epoch (~600 s/epoch on a GPU), val 100 steps, `epochs=5000`; best val -0.6969 then overfit.
- **Our gap**: nothing. It is a distillation of a collaborative-filtering embedding into an audio net. Pure sign: no negative pairs, no triplet loss, no siamese (README says a siamese net was left as future work).
- **Build proposal**: if we train, the equivalent is regress-to-teacher (teacher = tag-vector or co-occurrence embedding) or a triplet/InfoNCE loss on same-album or same-tag pairs. `tools/qa/similarity_train.py` (not in src). Test: held-out artist-disjoint retrieval (F9). L.
- **Helps**: track similarity.
- **Priority**: P3.

### F5. One vector per track: TF-IDF over slice vectors (the useful trick)
- **Where**: `MP3ToVec.py:130-186` (original); `train/calc_tfidf.py:152-246` (vectorised retrain); `Deej-A.I.py:250-280` (upload path).
- **What it does** (reported): CNN gives one 100-d vector per 5 s slice (so ~5 for a preview, ~40-50 for a full track, inferred). L2-normalise every slice vector. "Close" = cosine distance < epsilon, default `0.001` (`MP3ToVec.py:41`, `calc_tfidf.py:274`; note float16 distances are used at `calc_tfidf.py:233-242` so epsilon is near float16 resolution; inferred coarse). For slice i of track T: TF_i = number of slices of T within epsilon of slice i (counts itself, so >=1; counts repetition in the track); IDF_i = -log(#tracks in batch that contain a slice within epsilon of i / #tracks in batch); track vector = sum_i slice_i * TF_i * IDF_i (not a mean; scale irrelevant because cosine is used). IDF batch = 100 random tracks (`MP3ToVec.py:39`, `calc_tfidf.py:267` default 1000 in retrain); README: batching impact "negligible" (author-checked, no numbers). `--pool` option = plain mean (`calc_tfidf.py:311-312`). Upload path samples ~batch_size tracks randomly for IDF (`Deej-A.I.py:252-254`) and falls back to the mean on any exception (`:279-280`). The author states the comparison "neural net vs TF-IDF" and that randomly initialised CNN + TF-IDF already gives good genre matching (README line 37), so much of the quality may be the weighting, not the playlist training. The epsilon trades global genre vs local feel (README line 37).
- **Our gap**: we have no per-slice aggregation of timbre; our section code already finds repeated bars (`sections.py:406-412`, bar self-similarity) which is the same idea as TF.
- **Build proposal**: `similarity.py: track_vector(slice_vecs, idf_ref)` = repetition-weighted (TF from our bar self-similarity) and rarity-weighted (IDF against a fixed reference library of slice vectors, not a random batch per run) mean. Test: (a) unit: a track that repeats one slice 10 times + 1 odd slice weights the odd slice higher than the plain mean does; (b) measurement: pooled-mean vs TF-IDF on MTG-Jamendo tag retrieval (F9). S/M.
- **Helps**: track similarity for Mix ordering.
- **Priority**: P1 (cheap, no training).

### F6. Similarity metric and "playlist continuation"
- **Where**: `Deej-A.I.py:175-189` (`most_similar`), `:205-215` (`make_playlist`), defaults `:29-31`; `Join_the_dots.py:68-78`.
- **What it does** (reported): metric = plain cosine between track vectors. `most_similar(positive=playlist[-lookback:])` sums the last `lookback` (default 3, knob 0-10) track vectors, optionally adds Gaussian noise with sigma = noise * |sum| per component (`:181`, "Drunk" knob 0-1, default 0), scans the whole library (O(N*D) python loop), takes top 10 (`max_tries=10`; Join_the_dots 100) excluding the last track, appends the first not already in the playlist. No tempo, key or energy awareness; no end target. `Spotify.py:57-75,291` blends two spaces by weights `[creativity, 1-creativity]`, default creativity 0.5, mp3tovec space (audio) + tracktovec space (pure playlist Word2Vec): a linear blend of cosine scores from the two spaces.
- **Our gap**: `setplan.transition_score` (`setplan.py:564-604`, weights bpm 0.40 key 0.35 energy 0.25 at `:540`) and `setlogic.pair_cost` (`reason/setlogic.py:232-237`) have no timbre term. `_Problem.__init__` (`setplan.py:744-764`) builds the full n x n cost matrix `trans[d][i][j] = -pair_cost(...)` once per direction, which is exactly where a similarity matrix plugs in.
- **Build proposal**: see section "Plugging into setplan".
- **Helps**: track similarity for Mix ordering.
- **Priority**: P1.

### F7. Join the dots (path between two songs)
- **Where**: `Join_the_dots.py:80-98` (algorithm), `:55-66` (`in_playlist`), `:11` (`max_duration`), `Spotify.py:106-139`.
- **What it does** (reported): for consecutive waypoints (start,end) with n intermediate songs: for i in 0..n-1 the query vector is `(n-i+1)/n * start_vec + (i+1)/n * end_vec` (weights sum to (n+2)/n; direction matters, scale not; at i=n-1 the weight is 2/n start, 1 end, so it approaches but never equals end), find top-100 by cosine, take the first candidate that is not in the playlist, not within `1-epsilon` cosine of any playlist track (near-duplicate filter, epsilon 0.001), not the end track, and shorter than 600 s (`max_duration`, avoids long mixes). Greedy, no look-ahead, no global optimisation, no check that consecutive picks are close to each other. Same weighting also in `Spotify.py:119-125` plus a duplicate-title filter (`tracks[track_id] not in playlist_tracks`). Demo: soul -> funk -> hip-hop -> dnb -> techno with n=7 (`Join_the_dots.ipynb` cell 2). If the candidate loop finds none, the last candidate is appended anyway (bug: `playlist.append(candidate)` runs even when `break` never fires).
- **Our gap**: `setplan.py` orders a given set (`_solve_dp` `:804`, `_beam` `:844`, `_anneal` `:912`, `plan_order` `:1272`), but never selects songs from a library between two anchors.
- **Build proposal**: `src/djai/lean/journey.py`: given a candidate pool with embeddings + key/BPM/energy, pick a path start->end minimising sum of (1 - cos) steps and with a smooth progress term; do it as a shortest path / beam over the pool (better than greedy interpolation). Test: synthetic embeddings on a line: path is monotone; real: MTG-Jamendo, path between two different top-level genres passes through tracks whose tag-set overlap with both ends is >= the random baseline. M.
- **Helps**: other (set building / suggestions), Mix ordering.
- **Priority**: P3 (our customers supply the songs; useful for "fill gaps").

### F8. Candidate filtering and near-duplicate handling
- **Where**: `Join_the_dots.py:55-66,75,92`; `Deej-A.I.py:210-214`; `train/deduplicate.py:432-443`.
- **What it does** (reported): exclude last track, already-used tracks, tracks within cosine > 0.999 of used ones, tracks longer than 10 min (avoids pre-made mixes), tracks whose preview URL is missing, merge same (artist,title) pairs; training drops tracks with <10 playlist appearances.
- **Our gap**: `setplan` has `forbid` pairs (`setplan.py:~758`) but no embedding near-duplicate/remix filter.
- **Build proposal**: `similarity.py: near_duplicates(emb, thr)`; used to warn "these two songs sound the same (remix/version)" in Mix. Test: synthetic. S.
- **Helps**: metadata / Mix ordering.
- **Priority**: P3.

### F9. Evaluation (what the repo does not do, and what we should)
- **Where**: `train_mp3tovec.py:155-208` (`TestCallback` prints 8 neighbours of 16 hand-picked test tracks each epoch), `config/*.yaml` lists the 16 test tracks.
- **What it does** (reported): qualitative only. Test tracks are famous songs (Roxanne, Smells Like Teen Spirit...), i.e. very likely in the training vocab.
- **Our gap**: no similarity evaluation at all.
- **Build proposal** (our own automated metrics, `tools/qa/similarity_eval.py`): on MTG-Jamendo (or FMA), with an artist-disjoint and album-disjoint split: (1) same-artist / same-album precision@k and MRR on held-out tracks, (2) tag-set Jaccard@k (genre, mood, instrument) vs random pairs and vs a PANNs-only baseline, (3) genre-label kNN accuracy of the embedding (k=10), (4) hubness: share of tracks that appear in >10x average neighbour lists (cosine embeddings often have hubs), (5) ordering metric: for sets of 8 tracks from one genre mixed with 8 from another, adjacent-pair same-genre rate after planning with vs without the timbre term. Report each with "implemented / measured on N songs / listening accepted" separated. M.
- **Helps**: genre accuracy | track similarity.
- **Priority**: P1.

### F10. Cheapest embedding we already own: Cnn14 fc1 vector
- **Where (ours)**: `src/djai/lean/tagger.py:120-121`: `x = relu(fc1(...))` is 2048-d; only the 527 sigmoid scores are returned. `tagger.py:105` takes 32000 to 320000 samples per window.
- **What it does**: the 2048-d (post fc1) vector is the PANNs "embedding", widely used for similarity (external knowledge, not in this repo).
- **Our gap**: it is thrown away; `validate_state` (`:52-53`) even asserts `fc1.weight (2048,2048)`.
- **Build proposal**: return `(scores, embedding)` from the tagger (new function in `tagger.py`, no new weights), average the 6 windows (reuse existing window loop), L2-normalise, store `embedding` in the profile. Test: unit test that embedding shape is (2048,) and norm 1; measurement per F9 against MFCC-mean baseline and the Deej-AI-style TF-IDF aggregate. S.
- **Helps**: track similarity | genre accuracy (kNN / logistic head on tags; we already need uncalibrated tag calibration).
- **Priority**: P1.

### F11. Live "segue" idea and per-position slices
- **Where**: `notebooks/Live.ipynb` cell 0; README "Applications".
- **What it does** (reported): records 30 s from a microphone, computes the same slice vectors, builds TF-IDF vs only slices 10-15 (`sample_start=10, sample_end=16`) of every library track, "to take into account the beginning of each song, so the music segues more naturally".
- **Our gap**: our transitions are scored on whole-song profiles (`setplan.py:564`), not on the end of A vs the start of B.
- **Build proposal**: store per-slice vectors per track (first 30 s and last 30 s embeddings) and score transition timbre as cos(out_A, in_B), exactly the part of the song that is actually mixed. `similarity.py: edge_embeddings`. Test: A to A' (same song, shifted) gives cos ~1; measurement as F9 (5). M.
- **Helps**: Mix ordering.
- **Priority**: P2.

### F12. Serving/storage format (small but practical)
- **Where**: `MP3ToVec.py:81,91,187`; `train/install_model.py`; `Spotify.py:243-251`.
- **What it does** (reported): per-file pickle of slice vectors; library dict track -> 100-d float vector; brute-force cosine scan in Python. Vectors L2-normalised at load (`Spotify.py:243-251`).
- **Our gap**: we have no per-track vector store.
- **Build proposal**: store the vector as a float16/float32 list in each song's profile JSON; do the n x n similarity with one numpy matmul (n of a set is ~10-60). S.
- **Priority**: P3.

### Training without playlists, on licence-safe data (our proposal)
Facts about candidates (external, from the MTG-Jamendo GitHub page fetched in this session, not from the repo): audio under per-track CC licences (listed in `audio_licenses.txt`), annotations CC BY-NC-SA 4.0, code Apache 2.0; "made available solely for non-commercial research and academic use"; commercial use needs Jamendo S.A. authorisation; 55,525 tracks in autotagging splits, 87 genre / 40 instrument / 56 mood-theme tags in the splits; the page does not say the splits are artist-disjoint. => Fine for our internal evaluation; training weights we ship to customers on it needs a licence check (may be NC). FMA (not fetched; my recollection, unverified here): audio CC per track, some with NC/ND, metadata CC BY 4.0, fma_small 8,000 tracks 8 genres balanced; has artist/album ids; known issues: genre labels noisy, some artists repeated across splits unless the official split is used.

Substitutes for "playlist co-occurrence", cheapest first:
1. No training: use Cnn14 2048-d embedding (F10) + TF-IDF/repetition-weighted aggregation (F5). Evaluate per F9. Effort S.
2. Distil a tag teacher: co-occurrence of tags is the playlist analogue. Build a Word2Vec/PPMI vector for each track from its set of MTG-Jamendo tags (a track = a "sentence" of its tags, or each tag = a word and the track vector = mean of its tag vectors), then train a small head on the frozen Cnn14 embedding to regress it with the same cosine loss (F4). Gives "mood/genre aware" similarity without playlists. Effort M.
3. Same-album/same-artist contrastive loss (triplet or InfoNCE) on frozen Cnn14 or MFCC statistics with a small MLP, using artist/album ids from Jamendo/FMA metadata. Hold out artists. Risk: learns artist/production fingerprint rather than genre; combine with tag teacher. Effort M.
4. Tag-supervised classifier head (our genre targets mapped from Jamendo genre tags: electronic/house/techno/hiphop/rock/pop/soul/...) trained on frozen embeddings; this is also the missing genre classifier (genre = our weak point). Jamendo has no amapiano/afro/arabic/reggaeton tags in volume (inferred; check the tag list) so those classes need other data.
Playlist co-occurrence on public data that exists (external, unverified here): Million Playlist Dataset (Spotify, research use restricted, audio absent), 30Music, Art of the Mix; none give licensed audio, so co-occurrence is only usable as a text-side teacher if we can match to CC tracks (we cannot). Conclusion: use tag co-occurrence instead.

### Plugging into setplan.transition_score
- Add `emb` (L2-normalised D-vector, optionally `emb_in`, `emb_out`) to each profile dict.
- In `setplan.py:564` `transition_score`: `s_tim = cos(a.emb_out, b.emb_in)` mapped to 0..1 as `(cos - lo)/(hi - lo)` clipped, with lo/hi = 5th/95th percentile of cosines between random pairs from our reference library (calibrate; do not assume 0..1). Extend `TRANSITION_WEIGHTS` (`setplan.py:540`: bpm .40, key .35, energy .25) with `"timbre"`, e.g. 0.15 taken proportionally from the others, and report it in `parts` (`:604`) and the explain text.
- In `_Problem.__init__` (`setplan.py:753-762`) the matrix uses `setlogic.pair_cost` (`reason/setlogic.py:232-237`, cost form). Add `- TIMBRE_WEIGHT * s_tim` there so DP/beam/anneal see it (the planner does not call `transition_score` for the search, only for the final report at `setplan.py:1195`; both must change or the shown score disagrees with the search).
- Keep it a soft term (never feasibility): timbre should not veto a harmonically and tempo-compatible blend. Tell the customer in words ("sounds similar / contrasting") with the measured certainty from F9, not the raw cosine.
- Test: unit: with two equal-key/BPM/energy candidates, the one with the nearer embedding is ranked first; property: weight 0 reproduces current orders exactly (regression guard on existing tests); measurement F9 (5).

### CPU cost per track
- Reported: none in numbers. README line 31: unbatched TF-IDF is O(n^2) ("8,000 MP3s would have taken 10 days"), hence batches of 100; `MP3ToVec.py:139` allocates an n_slices^2 float16 matrix per batch ("takes up a lot of memory", "needs speeding up" `:141`). Retrain scripts use process pools (`calc_mp3tovecs.py:111`).
- Inferred: front end = decode + resample to 22050 + mel: ~1-2 s per 4 min track on one CPU core with librosa. CNN: ~67 M MACs per slice x ~46 slices (4 min) = ~3 G MACs, well under 1 s on CPU. TF-IDF within track: 46^2 distances, trivial; vs a reference library of L slices: 46 x L dots (L=100k slices -> 4.6 M dots of 100-d, ms with numpy). So per track < ~3 s total, dominated by decoding. Our Cnn14 option (F10) is already computed by `tagger.py` per track, so it adds ~0 s.
- Whole-library nearest neighbour in `Deej-A.I.py:183-188` is a Python loop (slow for 100k+ tracks); irrelevant for sets of 10-60.

### Dataset facts
- Scraped Spotify playlists (public playlists of crawled user ids; retrain README `train/README.md:34-46`: crawls user followers with an `sp_dc` web-player cookie, which the author calls "less legitimate"; needs proxy pool to avoid throttling). Do not use or imitate.
- 30 s previews from Spotify (~350 kB each, README). Previews exist for a subset only (320,952 of 452,130 vocab in 2018 run).
- Known flaws: popularity/Western/Spanish-language bias (neighbours in notebooks are Spanish pop, 80s rock etc.), playlist semantics mix genre with mood, occasion, language and "my favourites" (noise); first-5-seconds input; random (not artist) val split; duplicates across albums/remasters.

### Things the repo does NOT give us
- No weights, no data, no playlists; weights download is a Google Drive link, HF model licence unverified.
- No quantitative retrieval, genre or tag evaluation; no listening test; no artist-disjoint split.
- No genre classifier and no labels: the embedding is unsupervised-ish and cannot name house vs techno vs amapiano. For genre we need labelled data (F10 + point 4 above).
- No tempo/key/energy handling; no beat-aware slicing (slices are fixed 5.016 s, not bar-aligned), no stem input.
- No transition/mixing logic beyond ffmpeg `loudnorm=I=-14,concat` (`Join_the_dots.py:168-175`).
- GPL-3.0 code and an unknown-licence encoder: we write our own implementation anyway (owner's rule), copying nothing.
- Dash/TF versions are pinned to 2019-2023 (`requirements.txt`: tensorflow 2.13, dash_core_components 0.47): do not run.

---

## Repo: Musike (Ernani1234/musike): findings for Sonobolt

### What the repo is
- A personal YouTube-Music player ("Your music, uninterrupted"): Node/TypeScript server (`server/src`, 19 files, 3158 lines) that fetches streams via yt-dlp/youtubei.js and a React web UI (`web/`), plus Electron (`desktop/`), Android/iOS wrappers (`mobile/`). README.md line 21 badge says "TypeScript 100%".
- 248 tracked files: 57 .ts, 42 .tsx, 43 png, 14 json, 14 xml, 8 swift, 6 java, 6 md. (reported by `git ls-files`)
- Licence: MIT, "Copyright (c) 2026 Ernani Neto" (LICENSE:1-3). No model weights, no datasets, no Python.
- **Honest summary: it has NO audio analysis at all.** No decoding, no features, no ML. Grep for essentia|librosa|mfcc|chroma|onnx|tensorflow|musicbrainz|lastfm|embedding|bpm|energy in server/ web/ desktop/ finds only UI strings/CSS ("energy" none; "genre" = YouTube Music's own genre browse page). "Genre", "similar" and "radio" are all taken from YouTube Music's servers, not computed locally.
- `skills-lock.json` (data): 3 Claude-skill entries from `Leonxlnx/taste-skill` (brandkit, design-taste-frontend, high-end-visual-design) with sha256 hashes. They are front-end design-taste skills. Nothing about audio. `docs/` = `design-system.md`, `ux-benchmark.md` (Spotify web-player UI observation, Portuguese). Nothing about analysis. Roadmap (README.md:475-487) lists only cloud sync, Android video, desktop auto-update.
- Because it is a UI over YouTube, few findings are honestly extractable: 8 below, all weak-to-moderate, none improves genre classification or timbre similarity directly.

### Findings

### F1. Genre/mood taxonomy is borrowed from YouTube Music's "Moods & genres" page
- **Where**: server/src/browse.ts:152-163 (`genreList`), :80 (`GENRE_ID`), :220-275 (`genreState`); server/src/app.ts:89-103.
- **What it does**: browses `FEmusic_moods_and_genres` (a "moods" grid then a "genres" grid; picks the grid whose title matches `/g[eéê]ne?r/i`, else last grid), cached 6 h (`6 * 60 * MINUTE`). Per genre: `FEmusic_moods_and_genres_category` with opaque `params`; song shelf plus up to 2 (or 4 if the song shelf has <10 songs) editorial playlists (ids matching `/RDCLAK/`) read at 60 items each; track list capped `MAX_GENRE_TRACKS = 150`; artists ranked by weighted occurrence (song shelf weight 2, albums 2, playlists 1), pool cap `MAX_ARTISTS = 600`, page `ARTISTS_PAGE = 40`, `PLAYLISTS_PER_ROUND = 4`. All reported by repo. The genre label list is NOT in the repo (fetched live; README names "Rock, Pop, Hip-hop, Indie, Metal, Jazz...", README.md:60). Genre names are localised per session language.
- **Our gap**: Sonobolt has no external-label lookup for genre at all; genre is rhythm templates + Cnn14 tags (brief). Not a taxonomy we can reuse offline.
- **Build proposal**: Optional "prior from catalogue" only if a track has a YouTube/Spotify-style source id: `src/djai/lean/genre_prior.py` mapping a fetched genre/playlist name to our DJ genre list via a fixed dict; unit test = table-driven mapping test; measurement = agreement with MTG-Jamendo/FMA labels on a sample only if we ever fetch such priors. Probably not worth building (network dependency, customer app is `DJAI_PRODUCTION` offline-leaning per lyrics_ref.py:17). Effort S.
- **Helps**: metadata (weak). **Priority**: P3.

### F2. "Autoplay radio" = YouTube's up-next graph, not similarity computed by Musike
- **Where**: server/src/search.ts:246-252 (`radio`); web/src/player/player.ts:328-345 (`continueWithRadio`), :623-629 (`startRadio`), :547 (`autoRadio ?? true`).
- **What it does**: `yt.music.getUpNext(id, true)` returns the related-songs panel; server drops the seed id. Client filters ids already queued and appends `.slice(0, 25)`. Reported by repo: batch of 25, no scoring, no BPM/key/energy constraint, no abstention beyond "empty -> error". The similarity model is YouTube's (undocumented, inferred collaborative-filtering).
- **Our gap**: setplan.py orders by key/BPM/energy only; there is no "sounds like" term. Musike provides no such term either, only a remote black box.
- **Build proposal**: Not copyable. The design idea worth keeping: when extending a set, de-duplicate against already-queued ids/(title,artist) and cap the batch. We already order a fixed given set, so nothing to add. Skip.
- **Helps**: none for Mix ordering. **Priority**: P3.

### F3. Per-track loudness normalisation from a precomputed dB value (gain law, floor)
- **Where**: web/src/player/player.ts:131-141 (`GAIN_FLOOR = 0.3`, `gainFromDb`), :150-155 (`applyVolume`); server/src/directAudio.ts:76-104 (`loudnessOf`, memo max 2000); server/src/app.ts:167.
- **What it does**: reads `loudness_db` from YouTube adaptive audio formats ("dB above reference"); gain = `max(0.3, 10 ** (-db/20))` only when `db > 0` (attenuate-only), rounded to 0.01 dB. Reported by repo. No measurement in the repo itself; the number comes from YouTube.
- **Our gap**: we already measure integrated LUFS ourselves (src/djai/lean/audio_io.py:74 `integrated_lufs`) and master to -3 dBTP (src/djai/lean/cli.py:674). Per-track gain matching before a mix is covered by our render path; check src/djai/lean/mix.py rather than adding anything. Attenuate-only plus a floor is a sensible guard worth cross-checking against our own gain staging.
- **Build proposal**: none new; at most a unit test asserting our per-track trim is attenuate-only above a floor if mix.py lacks one (`tests/` unit test, effort S). Not verified against mix.py here.
- **Helps**: other (set rendering). **Priority**: P3.

### F4. Release-version red-flag lexicon for recognising "not the original recording"
- **Where**: server/src/search.ts:173-177 (`NOT_THE_CLIP`, `OFFICIAL_CLIP`, `NEUTRAL_EXTRA`), :210-241 (`pickClip`).
- **What it does**: regex lexicon (reported by repo): NOT_THE_CLIP = `cover|karaoke|nightcore|8d|slowed|reverb|sped up|lyrics?|letra|traducao|legendado|tutorial|reaction|ao vivo|live|version|versao|remix|mashup|parody|parodia|instrumental|metal`; NEUTRAL parenthetical = `official|oficial|video|clipe|audio|visualizer|part|feat|ft|with|com|hd|4k|remaster`. Scoring: clean "Artist - Title" +2, duration diff <=10 s +3 / <=30 s +1 / >90 s -2, red flag -3 (skipped if the wanted title itself has one), official-video +3, "audio" -1, each non-neutral parenthetical -2. Candidates: top 10 only. Returns null rather than a wrong clip ("Better to say 'no clip' than to play the wrong one", search.ts:~244) = explicit abstention. Ad-hoc weights, no accuracy reported.
- **Our gap**: grep of src/djai/lean shows no title/version normalisation (only lyrics_ref.py LRCLIB lookups at :179). We take local files, so version words in filenames (remix, live, instrumental, slowed, sped up, 8d) currently carry no signal for genre/energy/section handling.
- **Build proposal**: `src/djai/lean/title_meta.py`: parse filename/tag title into (clean_title, artist, flags{remix, live, instrumental, acapella, slowed, sped_up, cover, karaoke, radio_edit, extended}) using our own lexicon plus DJ terms ("extended mix", "club mix", "dub", "VIP", "intro edit"). Test: table-driven unit test on a hand-written list of 100 titles; no audio needed. Use flags as a genre prior (remix of an unknown genre does not change genre) and as a "do not trust lyrics/vocal assumption" signal (instrumental). Effort S.
- **Helps**: metadata. **Priority**: P2.

### F5. Title/artist normalisation and dedupe key
- **Where**: server/src/search.ts:162-171 (`flat`, `norm`); server/src/browse.ts:123-134 (`uniqueTracks`), :143 (`bareTitle`); server/src/lyrics.ts:127-165 (`NOISE`, `stripNoise`, `titleVariants`, `cleanArtist`).
- **What it does**: `flat` = NFD, strip U+0300-036F, lowercase, non-alphanumerics -> space. `norm` also removes `(...)` and `[...]`. `uniqueTracks` key = `title|artist` lowercased (pt-BR locale) plus video id. `stripNoise` removes noise words and `(feat|ft ...)`, clips to 200 chars; `titleVariants` adds the part after " - " (max 3 variants); `cleanArtist` takes text before first comma, drops "- Topic" and "vevo" suffixes. Reported by repo.
- **Our gap**: lyrics_ref.py already queries LRCLIB with title/artist/duration (:179 `search_lrclib`); check whether it strips "(feat. X)" and "- Topic" before the query (not verified). No general dedupe of the same song in a library/playlist (grep for dedup in src/djai/lean found nothing).
- **Build proposal**: fold into F4's `title_meta.py`: `canonical_key(title, artist)`; use it to catch the same song in a Mix playlist twice and to cache analysis. Test: unit test with accented/feat/Topic variants. Effort S.
- **Helps**: metadata. **Priority**: P2.

### F6. Duration-tolerance gate when matching external metadata (abstain instead of guessing)
- **Where**: server/src/lyrics.ts:157-172 (`pick`), :167 (15 s limit), :60-100 (`toLyrics`).
- **What it does**: among LRCLIB hits prefers timed lyrics, then closest duration; if the best timed hit differs from the playing track by more than 15 s (`> 15`, only when track >20 s) it returns null: "rather say nothing than highlight the wrong line". Cache 24 h (`CACHE_MS`), 400 entries. Reported by repo.
- **Our gap**: we already have LRCLIB (lyrics_ref.py:179). Not verified whether we apply a duration tolerance; downbeat.py:17 uses LRCLIB line onsets as one anchor source, so a wrong edition would corrupt alignment.
- **Build proposal**: if lyrics_ref.py lacks a tolerance, add a unit test + gate in `src/djai/lean/lyrics_ref.py` (hit duration vs our measured duration, threshold 15 s as a starting value to be tuned on MTG-Jamendo/own songs). Effort S.
- **Helps**: other (lyrics/timing correctness). **Priority**: P3.

### F7. Non-music segment skipping via community database queried by hash prefix
- **Where**: web/src/lib/sponsorblock.ts:1-60 (`API`, `CATEGORIES`, `fetchSegments`).
- **What it does**: SponsorBlock `music_offtopic` category, queried by first 4 hex chars of SHA-256(videoId) (k-anonymity), 6 s timeout, keeps segments with actionType skip/none and length >= 1 s; cache 500. Reported by repo.
- **Our gap**: we segment sections ourselves; spoken intros/skits in source videos are not handled (grep: none). Our inputs are local files, so this API does not apply.
- **Build proposal**: none for the API. Idea only: detect speech-only intro/outro (VAD or Cnn14 "Speech" class from tagger.py) to mark a non-music head/tail so Mix and intros trim it. Test: synthetic speech+music concat unit test. Effort M.
- **Helps**: other (mix quality). **Priority**: P3.

### F8. Client-side time-boxed memo cache with failure eviction and bounded size
- **Where**: server/src/browse.ts:91-103 (`cached`: TTL memo, evict oldest when size > 200, drop failed promises).
- **What it does**: a generic memo wrapper with per-call TTL (6 h genres, 30 min pages, 60 min albums). Reported by repo.
- **Our gap**: Sonobolt caches analysis per track on disk already (per-track cache for LRCLIB in lyrics_ref.py). No gap of substance.
- **Build proposal**: none. **Helps**: none. **Priority**: P3 (listed for completeness).

### Reported by the repo vs would need measuring by us
- Reported by repo: only feature claims in README (genre browse, radio, lyrics, loudness, SponsorBlock). No accuracy numbers, no evaluation data, no tests of recommendation quality found in repo (no test directory for server logic seen in the file list; CI "types and builds", README.md:493).
- Would need measuring by us: nothing here is a model; only F4/F5/F6 heuristics could be unit-tested, with thresholds (15 s, +/-10/30/90 s) tuned on our own tracks.

### CPU cost per track
- Zero audio DSP in the repo. Server work per track = a few HTTP calls (inferred). Nothing to compare with our Cnn14 (6 x 10 s windows) cost.

### Dataset facts
- None used. No labelled data, no models.

### Things the repo does NOT give us
- No audio features, embeddings, tagger, genre classifier, mood/energy/BPM/key estimation, similarity metric, smart-playlist or rule engine (Genre/radio are YouTube Music server results), no confidence/calibration, no taxonomy mapping to DJ genres, no evaluation harness.
- Nothing for set ordering beyond "ask YouTube for related songs".
- skills-lock.json and docs/ contain nothing relevant (UI design skills; Spotify UX notes).
- Recommendation for the team: do not spend more time on this repo; extract only the F4/F5 title-flag lexicon idea.

---

## Repo: jellyfin-smartlists-plugin (jyourstone/jellyfin-smartlists-plugin) - findings for Sonobolt

All repo paths below are relative to `/tmp/claude-0/s/982443862436/scratchpad/repos/jellyfin-smartlists-plugin/`
(`SL/` = `Jellyfin.Plugin.SmartLists/`, `SLT/` = `Jellyfin.Plugin.SmartLists.Tests/`). Line numbers verified with grep -n.
"reported by repo" = read from code/docs/changelog. "inferred" = my reasoning. Nothing was run.

### What the repo is

- A Jellyfin server plugin (C# / .NET) that builds "smart" playlists and collections from rules. HEAD `408b9b7` "changelog for v12.3.0.2-rc", 1 commit visible in the clone (shallow).
- Size: 208 `.cs` files, 67,198 lines of C# in total. Core engine: `SL/Core/QueryEngine/Engine.cs` (1951 lines), `Factory.cs` (5140, metadata extraction + similarity), `FieldRegistry.cs` (631); `SL/Core/SmartList.cs` (4458, filter/sort/limit pipeline). Tests: ~980 `[Fact]`/`[Theory]` attributes (counted with grep). Docs in `docs/content/` (mkdocs).
- Licence: **AGPL-3.0** (`LICENSE` header "GNU AFFERO GENERAL PUBLIC LICENSE Version 3"). Code only; no models, no datasets, no audio. Owner said licence does not matter for reading; we write our own code regardless.
- Domain: video AND music libraries. Music relevant fields exist (Genres, Artists, AlbumArtists, Album, TrackNumber, DiscNumber, ProductionYear, RuntimeMinutes, AudioBitrate...). It has NO audio analysis: no BPM, key, energy, timbre. All metadata comes from Jellyfin's already-parsed tags.
- Value to us: it is a mature, heavily tested rule-engine design (field registry with operator whitelists, missing-value semantics, date/relative-date handling, limits, multi-sort, random group pick). It is NOT a source for genre accuracy or sound similarity.

### Classification: which findings help which goal

| Goal | Findings |
|---|---|
| Genre label normalisation / taxonomy | F9 (normalisation key), F10 (genre inheritance + Jellyfin clean), F4 (substring trap). The repo has NO synonym/alias/hierarchy table (checked: no `.Split` on genres anywhere, only on `;` rule values - grep over Core/Services/Utilities). |
| Ordering (Mix selection / set ordering) | F6 (limits), F7 (multi-sort), F8 (random group), F11 (similarity - weak), F13 |
| Metadata record + rules layer | F1, F2, F3, F4, F5, F12, F14, F15 |
| Genre accuracy (the audio classifier) | nothing |

---

### Findings

### F1. Field registry: one table gives type, operator whitelist, extraction cost tier
- **Where**: `SL/Core/QueryEngine/FieldRegistry.cs:60-95` (ExtractionGroup flags), `:165-169` (CheapExtractionGroups), `:192-198` (operator arrays), `:240-352` (registrations), `SLT/Core/QueryEngine/FieldRegistryInvariantTests.cs:112,237,293,442,528,580,627`.
- **What it does** (reported by repo): every field is registered once with Name, DisplayLabel, `FieldType` (Text, Numeric, Date, Boolean, List, Resolution, AspectRatio, Framerate, UserData, Similarity, Simple), category, `ExtractionGroup` flags and `AllowedOperators`. Derived sets (date fields, list fields, numeric fields, expensive fields) are computed from it at static init. Extraction tiers: Tier 0 = direct property read "~0.01ms/item" (comment, `:17`); cheap groups (FileInfo, LibraryInfo, AudioMetadata, TextContent, ItemLists, UserData, Dates) extracted only when a rule uses them; expensive groups (people, collections, stream info, parent walks...) trigger two-phase filtering. Music fields registered: `Genres` (List, ItemLists, `:308`), `Artists` and `AlbumArtists` (List, AudioMetadata, `:312-313`), `Album` (Text, `:311`), `TrackNumber`/`DiscNumber` (Numeric, `:314-315`), `ProductionYear` (Numeric, `:257`), `RuntimeMinutes` (Numeric, `:292`), `AudioBitrate/SampleRate/BitDepth/Channels` (Numeric, `:276-281`), `AudioCodec` (Text). Invariant tests use reflection: every registered field has a matching member on `Operand`; every allowed operator is in the catalogue; every field is in exactly one category; field names are case-insensitively unique.
- **Our gap**: no rule/field registry anywhere. Mix selection today takes analysed songs and orders them (`src/djai/lean/setplan.py`); nothing filters by field. Closest: song profile dict (`setplan.py:418 song_profile`).
- **Build proposal**: new `src/djai/lean/rules/fields.py`: `FIELDS: dict[str, FieldSpec(type, operators, getter, missing)]` for the Sonobolt metadata record (title, artists[], album_artist, album, genres[], year, duration_s, bpm, bpm_conf, camelot, key_conf, energy, loudness_lufs, vocal_present, language, bitrate_kbps, sample_rate, added_at). Test `tests/test_rules_fields.py`: (a) every field's operators subset of the global operator list, (b) every field resolves on a sample record, (c) names unique case-insensitively (port of the repo's three invariants). Effort S.
- **Helps**: metadata, rules layer.
- **Priority**: P1.

### F2. Operator vocabulary and exact per-type operator sets
- **Where**: `SL/Core/QueryEngine/FieldRegistry.cs:192-198`, `SL/Core/Constants/Operators.cs:17-35`.
- **What it does** (reported by repo): 16 operators in total: `Equal, NotEqual, Contains, NotContains, IsIn, IsNotIn, GreaterThan, LessThan, GreaterThanOrEqual, LessThanOrEqual, MatchRegex, After, Before, NewerThan, OlderThan, Weekday`. Whitelists: Text and List = `Equal, NotEqual, Contains, NotContains, IsIn, IsNotIn, MatchRegex`; Numeric = `Equal, NotEqual, GreaterThan, LessThan, GreaterThanOrEqual, LessThanOrEqual` (NO range/between operator, NO IsIn on numbers); Date = `Equal, NotEqual, After, Before, NewerThan, OlderThan, Weekday`; Boolean and Simple = `Equal, NotEqual`; Similarity = `Equal, Contains, IsIn, MatchRegex`. Operator names are the JSON identifiers. `TargetValue` is always a string (even numbers/booleans) (`docs/content/development/integration-api.md:387`). Unsupported operator for a field throws at compile time (test `EngineOperatorTests.cs:143-150`, `:393-400`, `:674-680`).
- **Our gap**: none (no rule layer). Note "BPM 120-130" needs `Between` or two ANDed rules; the repo has no between.
- **Build proposal**: copy the operator NAMES (stable, readable) but add `Between` (inclusive, numeric) and `IsInList` as real list membership (see F4), plus `KeyCompatibleWith` (uses `setplan.camelot_distance`, `setplan.py:108`) and `BpmNear` (half/double aware via `setplan.bpm_gap`, `setplan.py:483`). New file `src/djai/lean/rules/operators.py`. Test: parametrised table `(field, op, value, record) -> bool`, and a "whitelist rejects op" test per type. Effort S.
- **Helps**: metadata, rules layer.
- **Priority**: P1.

### F3. Rule logic: AND within a group, OR between groups, no explicit NOT and no nesting
- **Where**: `SL/Core/SmartList.cs:596-690` (`GetMatchingGroupIndices`, "Rules within each group always use AND logic" at `:613`), `docs/content/user-guide/fields-and-operators.md:445-460`, `docs/content/development/integration-api.md:386-387`.
- **What it does** (reported by repo): `ExpressionSets` (list of groups) are ORed; `Expressions` in one set are ANDed; there is no `RuleLogic` property sent by clients (the enum `Core/Enums/RuleLogic.cs` exists but unused for evaluation per the integration doc). NOT exists only as negated operators (`NotEqual`, `NotContains`, `IsNotIn`). Depth is exactly 2 (OR of ANDs = DNF). A group with zero compiled rules and no similarity is skipped (`:628`). A rule that throws at evaluation counts as non-matching (`:637-645`, swallowed, "Conservative approach"). Evaluation order inside the group: compiled rules first, similarity last because it is the expensive half (`:650`). Each group can carry its own `MaxItems` (`Core/Models/ExpressionSet.cs:21`). Item remembers which groups matched (`_itemGroupMappings`, `:61`) so per-group limits and "Rule Block Order" sort work.
- **Our gap**: nothing. A DJ rule like "(house OR techno) AND BPM 120-130 AND key within 1" is DNF-expressible, which matches this shape; the "block order" idea (preserve rule-group order in the set) maps to "warm-up block, peak block".
- **Build proposal**: `src/djai/lean/rules/engine.py`: `Ruleset = list[Group]`, `Group = {rules: [...], max_items: int|None}`; `select(records, ruleset) -> list[(record, matched_group_indices)]`. Keep DNF (2 levels); add per-rule `negate: bool` instead of a NOT group. DO NOT swallow evaluation errors silently as the repo does (we need to show a refusal reason): return `(match=False, error=str)` and count errors in the manifest. Tests: AND/OR truth table; empty group skipped; group indices recorded; rule error is reported not hidden. Effort S-M.
- **Helps**: rules layer.
- **Priority**: P1.

### F4. List-field operator semantics (genres, artists, tags) and the substring trap
- **Where**: `SL/Core/QueryEngine/Engine.cs:1755-1769` (`AnyItemContains`, `AnyItemEquals`), `:1859-1893` (`AnyRegexMatch`), `:1897-1915` (`StringIsInList`), `:1921-1938` (`AnyItemIsInList`), `:1498-1590` (`BuildStringEnumerableExpression`); tests `SLT/Core/QueryEngine/EngineOperatorTests.cs:91-113` (strings), `:161-250` (lists).
- **What it does** (reported by repo, confirmed by tests): on a list field (Genres, Artists...): `Equal` = case-insensitive membership of a whole element (`["Action"]` equal `"Act"` is false); `NotEqual` = NOT(membership), true for an empty list; `Contains` = case-insensitive SUBSTRING of any element (`["Action"]` contains `"ion"` true, contains `""` true for non-empty list, false for empty list); `IsIn` = target is a `;`-separated string, split with `RemoveEmptyEntries`, trimmed, and an element matches if it CONTAINS (substring) any entry: `["Action"]` IsIn `"act"` is true, IsIn `""` false, `";;"` false (`EngineOperatorTests.cs:216-221`, `:91-99`). `IsNotIn` = NOT(IsIn), true for empty list. `MatchRegex` = any element, case-sensitive; an empty list is tested as the empty string, so `^$` matches items with no genre (`:244`). Docs confirm: "Matching is case-insensitive and by substring, so "Act" matches "Action". Commas are not separators" (`integration-api.md:389-391`). `NotEqual` on single strings compares with `OrdinalIgnoreCase`. `Equal` on lists is NOT "exactly these values": an exclusive variant `OnlyItemEquals` exists (`Engine.cs:1816`) but is for Collections/Playlists.
- **Our gap**: no matching semantics exist. For genres the substring behaviour is a trap: `Rock` IsIn matches `Punk Rock`, `Hard Rock`, `Rock en Espanol`; `House` matches `Deep House`, `Tech House`, but also `Warehouse`; `Pop` matches `K-Pop`, `Synthpop`, `Popular`.
- **Build proposal**: in `rules/operators.py` implement `Equal`/`IsIn` on lists as normalised EXACT membership (key = F9 normalisation) and make substring an explicit separate `Contains`. For "Rock family" semantics add taxonomy expansion (`genre in family("rock")`) that lives in our genre module, not in the operator. Tests: port the repo's table verbatim as expectations for the shared cases (membership, empty-list negations, empty-target behaviour) and add `Punk Rock` vs `Rock` and `Warehouse` vs `House` cases showing exact-vs-substring. Effort S.
- **Helps**: genre label normalisation/taxonomy (matching side), metadata.
- **Priority**: P1.

### F5. Missing-value semantics are explicit and pinned by tests
- **Where**: `SL/Core/QueryEngine/Engine.cs:1186-1246` (`BuildNullableNumberExpression`), tests `SLT/Core/QueryEngine/EngineOperatorTests.cs:369-380` (default-zero quirk), `:921-935` (nullable never matches), `:781-790`, `:544-575` (unknown dates), `:897-910` (unknown resolution); `SL/Core/QueryEngine/Operand.cs:13-18`; docs `fields-and-operators.md:34-38,148,409`.
- **What it does** (reported by repo): three missing-value policies, by field kind. (1) Nullable numerics (`TrackNumber`, `DiscNumber`, `SeasonNumber`, `Framerate`): `null` matches NO operator, including `NotEqual` (`HasValue && cmp`, `:1236-1243`); the Operand comment says season 0 is "Specials" so 0 cannot be "none". (2) Plain numerics with 0 default (`ProductionYear`, `AudioBitrate`, `RuntimeMinutes`): missing = 0, so `ProductionYear < 2000` MATCHES an untagged song; the test calls this out as a pinned quirk (`:365-380`). (3) Dates: unknown date (0) is excluded unless the rule has `IncludeUnknownDates` (`Expression.cs`, doc `fields-and-operators.md:38`). User rating: unrated never matches, even `NotEqual`/`LessThan`; rating 0 is real (`:148`). Resolution unknown matches nothing including NotEqual (`:897`).
- **Our gap**: a Sonobolt record will have many "unknown" values (BPM low confidence, key unknown, year missing). We have no policy.
- **Build proposal**: in `rules/fields.py` give every field a `missing` policy (`never_match`, default `NoneType` for all numerics; never a 0 sentinel) and make low-confidence analysis values (BPM confidence below a threshold, key confidence from `estimate_key` `confidence` at `setplan.py:137`) count as missing unless the rule says `allow_uncertain`. Tests: `BPM Between 120 130` with `bpm=None` -> False; `year < 2000` with `year=None` -> False (the repo's 0-sentinel bug avoided); `NotEqual` on None -> False. Effort S.
- **Helps**: metadata, rules layer (and it prevents silently wrong picks).
- **Priority**: P1.

### F6. Date handling and relative dates (units, boundaries)
- **Where**: `SL/Core/QueryEngine/Engine.cs:890-935` (`BuildRelativeDateCutoffExpression`), `:1326-1345`, `:1408-1470` (Equal/NotEqual on a whole UTC day), `:1719-1741` (`ConvertDateStringToUnixTimestamp`), weekday `:~800-850`; tests `EngineOperatorTests.cs:437-540`; `docs/.../integration-api.md:392-393`.
- **What it does** (reported by repo): date values are Unix seconds (double) in the Operand (`Operand.cs`: `DateCreated`, `ReleaseDate`, ... as `double`). Target date format is exactly `yyyy-MM-dd` (TryParseExact, InvariantCulture); `2024-1-15`, `15/01/2024`, `not-a-date` are rejected (test `:528-532`). `Equal` = same UTC day: `[00:00, +1 day)`; `NotEqual` is the complement. `After`/`Before` are strict against midnight UTC (`:462`). Relative: `NewerThan`/`OlderThan` take `number:unit`, `num` must be a non-negative int, unit in `hours | days | weeks | months | years` (case-insensitive; weeks = days x 7; months/years via `AddMonths/AddYears`) (`:911-915`). The cutoff is computed at EVALUATION (`DateTimeOffset.UtcNow` inside the expression tree) so a cached compiled rule does not go stale (comment `:887-889`, test `:503`). `NewerThan` is `>= cutoff` (inclusive), `OlderThan` is `< cutoff`. Malformed (`"7 days"`, `"7:fortnights"`, `"-7:days"`, `"days:7"`) throws (`:518-525`). `Weekday` takes integer 0-6, 0 = Sunday, evaluated on the UTC date; `"7"`, `"-1"`, `"Monday"` rejected (`:488-495`). Docs list only "days, weeks, months, years"; the code and integration doc also accept `hours`.
- **Our gap**: record has no date handling. Relevant fields: `added_at` (library add), `release_date`, `last_played`.
- **Build proposal**: `rules/dates.py` with `parse_iso_date`, `parse_relative("3:days") -> timedelta/relativedelta`, evaluated against an injected `now` (not wall-clock) so tests are deterministic; keep the repo's exact unit names and `>=` / `<` boundaries; evaluate relative cutoffs per run, never at rule-compile time. Tests: all four malformed forms, inclusive/exclusive boundary at exactly cutoff, UTC-day equality at 00:00 and 23:59:59, month-end (`1:months` from 31 Mar). Effort S.
- **Helps**: metadata, rules layer.
- **Priority**: P2.

### F7. Compile-and-cache architecture and what it costs
- **Where**: `SL/Core/QueryEngine/Engine.cs:140-345` (`BuildExpr`), `:1746-1753` (`CompileRule`), `SL/Core/SmartList.cs:75-79` (`_ruleCache`, `MAX_CACHE_SIZE = 1000`, `CLEANUP_THRESHOLD = 800`, `MIN_CLEANUP_INTERVAL = 5 min`), `:292-330` (`CompileRuleSets`), `:405-450` (cleanup), `:476-570` (`GenerateRuleSetHash`), `Engine.cs:20,119-135` (regex cache).
- **What it does** (reported by repo): each rule is turned into a `System.Linq.Expressions` tree and `.Compile()`d to `Func<Operand,bool>` (`Engine.cs:1746-1752`). Compiled rule sets are cached in a static `ConcurrentDictionary<string, List<List<Func<Operand,bool>>>>` keyed by a string built from playlist Id + group count + default user + every expression's member/operator/target + 18 option flags (`:476-570`). Cleanup: when count > 800 and 5 min since last cleanup, remove the first half of keys (not LRU; comment says compile is expensive so simple is better) (`:430-440`). The key includes the list Id, so two lists with identical rules compile twice (inferred). Items are processed in chunks of `ProcessingBatchSize` default 300, minimum 1 (`SL/Configuration/PluginConfiguration.cs:125-129`, `SmartList.cs:1341-1345`), with `Thread.Sleep(1)` between chunks when the library has more than 2 chunks (`:1384-1387`). Two-phase filtering: cheap rules run first on every item; expensive fields (people, stream info, parent walks, similarity) are only evaluated on survivors, plus a DB-backed candidate prefilter (`Core/QueryEngine/Prefilters/*`). Changelog claims: a Director rule that took "20+ minutes on a large library now finishes in seconds" (`docs/content/changelog/rc.md:194`, single user report, not a benchmark).
- **Our gap**: not applicable at DJ-library scale (hundreds to low thousands of songs), where an interpreted Python rule loop is microseconds per song. Do not copy expression-tree compilation; in Python it buys nothing at our N.
- **Build proposal**: keep interpretation: precompile each rule once to a closure (`functools.partial`) at ruleset load, evaluate cheap/numeric rules before regex and similarity rules (same ordering idea), and cache nothing across runs. Add a test that evaluating 10,000 synthetic records x 5 rules stays under a budget (measure on our box, record the number in the manifest; do not assert wall-clock in CI). Effort S.
- **Helps**: rules layer (perf only).
- **Priority**: P3.

### F8. Regex operator: .NET case-sensitive, 1000 ms match timeout, fail-loud, bounded input
- **Where**: `SL/Core/QueryEngine/Engine.cs:51` (`RegexMatchTimeout = 1000 ms`), `:73-90` (`RegexIsMatch`), `:119-135` (`GetOrCreateRegex`: `RegexOptions.Compiled`, `RegexOptions.None`), `:1859-1893`; `SL/Utilities/InputValidator.cs:17-27`; tests `SLT/Core/QueryEngine/EngineInternalsTests.cs:185-230`, `EngineOperatorTests.cs:122-141`, `InputValidatorTests.cs:349-356`.
- **What it does** (reported by repo): regex objects cached by pattern string; compiled with a mandatory 1000 ms timeout; a timeout throws `ArgumentException` that fails the whole refresh instead of returning "no match" (comment `:61-70`: item processing is serialised so swallowing would cost 1000 ms per item). Tests use `^(a+)+$` against 40 non-matching chars (~2^40 steps) as the catastrophic-backtracking probe. Matching is case-sensitive unless `(?i)` is in the pattern. Validation limits (reported by repo, `InputValidator.cs:17-27`): `MaxNameLength 500`, `MaxStringValueLength 2000`, `MaxRegexPatternLength 1000`, `MaxFieldNameLength 100`, `MaxOperatorLength 50`, `MaxExpressionSetsCount 100`, `MaxExpressionsPerSet 100`, `MaxMediaTypesCount 50`, `MaxSchedulesCount 100`, `MaxTagsCount 100`, `MaxTagLength 100`. Inconsistency: the similarity code compiles an UNCACHED regex without timeout (`Factory.cs:5125-5135`).
- **Our gap**: no regex rule. Python `re` has no timeout and is not immune to backtracking.
- **Build proposal**: either do not offer regex at all (our users are DJs, not admins) or accept only a restricted "wildcard" (`*`, `?`) translated by us; if regex is kept use the third-party `regex` module's `timeout=` argument (check it is already a dependency first; if not, skip regex). Adopt the validation constants as hard limits on rule JSON (100 groups, 100 rules/group, 2000-char values). Test: oversized ruleset rejected with a named reason; pathological pattern rejected or times out. Effort S.
- **Helps**: rules layer (safety).
- **Priority**: P3.

### F9. Title/artist normalisation key for matching tracks (`MusicMatchKey`) - the most reusable code for metadata
- **Where**: `SL/Services/ExternalList/MusicMatchKey.cs:21-139`, used by `SL/Services/ExternalList/IExternalListProvider.cs:257-330` and `SL/Core/SmartList.cs:1795-1873` (dedupe + rank). No dedicated unit test file for `MusicMatchKey` itself (grep over `SLT/`: only `ExternalListResultEntriesTests.cs` and `ExternalListScopeTests.cs` touch the keys).
- **What it does** (reported by repo): `Normalize(s, stripTrailingGroups)` in this exact order: (1) empty/whitespace -> `""`; (2) `Trim().ToLowerInvariant()`; (3) Unicode NFKD, drop code points of category `NonSpacingMark` (`:112-125`, so accents go, and Arabic harakat/Hebrew points go, but letters in any script stay); (4) delete feat segments with `\(\s*(?:featuring|feat|ft)\b\.?[^)]*\)` or `\[...\]` or the bare keyword `\b(?:featuring|feat|ft)\b\.?\s.*$` to end of string (`:131`); (5) TITLES ONLY: repeatedly delete a trailing `\s*(?:\([^()]*\)|\[[^\[\]]*\])\s*$` until stable (`:137`), so `Song (2011 Remaster)` -> `song`, but `(I Can't Get No) Satisfaction` keeps its leading group; artists keep trailing groups; (6) `&` -> ` and `; (7) keep only `char.IsLetterOrDigit` and collapse whitespace runs to one space. Key = `title + "|" + artist` (`:21`). Artists are keyed one per credited artist, and an artist that normalises to empty (e.g. `!!!`) is skipped so `title|` cannot cross-match unrelated artists (`IExternalListProvider.cs:268-274`). Match policy: an item with a MusicBrainz recording MBID matches by MBID ONLY and never falls back to title|artist ("the tag is authoritative", `:283-287`); untagged items match by key and return the minimum list position over all credited artists (`:305-330`). Duplicate versions of the same song (album, compilation, live) are collapsed to the best match: rank 0 = MBID, 1 = title|artist with clean title, 2 = match needed trailing-group stripping (`SmartList.cs:1795-1873`, rank at `:1866-1872`).
- **Our gap**: we already have three partial copies: `src/djai/lean/lyrics_ref.py:45-61` (`_fold`, `clean_title`, `primary_artist`; keeps `\w` so non-Latin survives; drops feat/remaster/live/edit suffixes only after ` - `; no `&`->and; does not remove trailing `(...)` groups generally), `src/djai/lean/energy.py:398-408` (`_words` does `.encode("ascii","ignore")`, which ERASES Arabic, Cyrillic, CJK text entirely - an empty title key for our Arabic targets - and `clean_title` duplicates lyrics_ref), and `src/djai/lean/structure/tokens.py:16`. No shared module, no artist-credit splitting beyond `primary_artist`, no per-credited-artist keys, no duplicate-version ranking.
- **Build proposal**: new `src/djai/lean/metadata/names.py` with `title_key(s)`, `artist_key(s)`, `track_key(title, artist)` implementing steps 1-7 (our own code, Python `unicodedata`; `str.isalnum` instead of `IsLetterOrDigit`), plus `artist_credits(s) -> list[str]` splitting on `;`, ` / `, ` feat. `, ` ft. `, ` x `, `,`, ` & ` (only when not part of a known duo name list), then switch `lyrics_ref` and `energy` to it (deleting `energy._words` ascii-fold). Tests (`tests/test_names.py`), all licence-clean synthetic strings: `"Song (feat. X)"`, `"Song [2011 Remaster]"`, `"Song (Live) (Remastered)"` -> `song`; `"(I Can't Get No) Satisfaction"` keeps prefix; `"Tom & Jerry"` == `"Tom and Jerry"`; `"Beyonce"` == `"Beyoncé"`; Arabic `"أغنية"` and a harakat-marked variant compare equal; Cyrillic/CJK non-empty; `"!!!"` normalises to empty and is rejected as a key; trailing-group stripping rank. Measurement: dedupe our own library list and report how many duplicate groups are found (count, no ground truth claim). Effort M.
- **Helps**: metadata (duplicate detection, matching lyrics/energy lookups, de-duping Mix input); not genre accuracy.
- **Priority**: P1 (it fixes a real bug in `energy.py:399` for non-Latin titles).

### F10. Genre storage, Jellyfin's own clean key, and parent-genre inheritance (the genre-taxonomy-relevant part)
- **Where**: `SL/Core/QueryEngine/Prefilters/PrefilterValueCleaner.cs:17-60`, `SL/Core/QueryEngine/AncestorValueResolver.cs:12-110` (`AncestorValues.Union/Combine`), `SL/Core/QueryEngine/Engine.cs:365-406` (parent-aware genre expression, `OnlyAlbumGenres`), `SL/Core/QueryEngine/Factory.cs:2792` (`Genres = [.. baseItem.Genres]`), docs `fields-and-operators.md:261-296`, tests `SLT/Core/AlbumOnlyGenresTests.cs`, `SLT/Core/QueryEngine/AncestorWalkTests.cs`, changelog `rc.md:22,215-221`.
- **What it does** (reported by repo): (a) Genres are already a `string[]` supplied by Jellyfin (the plugin does NO splitting on `;`, `/`, `,` for genres or artists - tag splitting is Jellyfin's job; verified: no `.Split` on item metadata anywhere). (b) The plugin documents what Jellyfin core stores for genre matching: `GetCleanValue` in 10.11 = `RemoveDiacritics()` + `ToLowerInvariant()`; Jellyfin 12 adds punctuation stripping and whitespace collapse; `MatchNormalize` = clean + keep only letters/digits (`PrefilterValueCleaner.cs:17-60`, "COARSER than both ABIs' server cleans"). So Jellyfin itself groups `Hip-Hop`, `Hip Hop`, `hip hop`, `HipHop` together only on the 12 path/after alnum stripping. (c) Genre inheritance: a track's genre set can be extended by every ancestor (album -> artist folder -> parent folders -> library), union-deduped with `StringComparer.Ordinal` (deliberately not IgnoreCase because regex is case-sensitive, `AncestorValueResolver.cs:88-92`). Operators: positive operators OR the item's and parents' values, negative operators AND them (`Engine.cs:420-440`), `OnlyParent` and `OnlyAlbumGenres` (album's genres only, ignores track, artist and library) options; issue #580: a pop album by an "Electronic" artist must not match an Electronic rule. (d) There is no synonym/alias map, no hierarchy (house -> deep house), no canonical genre list anywhere.
- **Our gap**: our genre today is audio-derived (PR #370: `genre.py`, rhythm templates + PANNs tags). We have no tag-derived genre prior and no canonical label set shared between the genre module and a rules layer. Grep of `/home/user/Sonobolt/src` found no alias table (`genre_alias`, `synonym` returned nothing).
- **Build proposal**: (1) `src/djai/lean/metadata/genres.py`: `genre_key(s)` = NFKD, strip marks, casefold, alnum-only (the repo's `MatchNormalize`) so `Hip-Hop`/`Hip Hop`/`HipHop`/`hip hop` collide, plus `ALIASES: dict[key, canonical]` that WE author (`rnb`, `randb`, `r&b`->`r&b`; `dnb`, `drum and bass`, `drum n bass`; `uk garage`, ...) and a `FAMILY` tree for our target list (house, techno, dnb, dubstep, trap, hip-hop, afro, arabic, pop, r&b, latin, reggaeton, amapiano, rock, soul). Mark the alias table "author's judgement, not measured". (2) Tag-genre prior: when the file's tags carry genres, treat them as a labelled prior and report agreement/disagreement with the audio genre as a customer-visible confidence cue (inferred idea, not in repo). Test: pure-function table tests for key collisions and alias resolution; measurement on MTG-Jamendo genre tags (CC; label set differs, so map only the overlapping ones and report coverage) or FMA tracks.csv `genre_top` for key/alias coverage - coverage of tag spellings by our alias table, not classification accuracy. Effort M.
- **Helps**: genre label normalisation/taxonomy (strongly); genre accuracy only indirectly (a prior).
- **Priority**: P1.

### F11. Limits: MaxItems after sort, MaxPlayTime stops at first overshoot, per-group limits first
- **Where**: `SL/Core/SmartList.cs:3208-3282` (`ApplyLimits`), `:1683-1760` (`ApplyPerGroupLimits`), `:1461-1494` (pipeline order), `docs/content/user-guide/sorting-and-limits.md:389-430`.
- **What it does** (reported by repo): pipeline order inside `FilterPlaylistItems`: match -> container/collection expansion -> `ApplyRandomGroupSelection` (`:1430`) -> group-into-collections (`:1436`) -> `ApplyPerGroupLimits` (`:1461`) -> `ApplyMultipleOrders` (`:1486`) -> `ApplyLimits` (`:1491`). `MaxItems = 0` means unlimited (`:230`). `MaxPlayTimeMinutes = 0` means unlimited; item minutes = `RunTimeTicks` -> `TimeSpan.TotalMinutes` (double). In `ApplyLimits` the first item whose runtime would push `totalMinutes + itemMinutes > MaxPlayTimeMinutes` ENDS the list (`break`, `:3264-3268`), it does not skip to a shorter item that would still fit; docs say "the last item that would exceed the limit is excluded". Per-group limits: each rule group sorted by the list's sort, `Take(groupMax)`, results combined, then the global limit applies (docs: "3 rule groups x 50 = 150, then global 100 = 100"). An item matching several groups counts toward the first group with a free slot, never twice (doc note on similarity groups). The UI allows up to 3 sort options (`sorting-and-limits.md:5`). Per-group limit counts in `SmartList.cs:1752-1756` (`availableItems.Take(groupMaxItems)`).
- **Our gap**: Mix takes a fixed list; there is no "pick N songs / fill 60 minutes" step and no per-block quota. `setplan.py` solves ORDER (DP/beam/anneal), not SELECTION.
- **Build proposal**: `src/djai/lean/rules/limits.py`: `apply_limits(ordered, max_items, max_seconds, mode="stop"|"fill")`. Keep the repo's "stop" behaviour as default for predictability but add `fill` (continue past a too-long song, knapsack-lite) because a DJ set length target is the common case. Per-group quotas as in the repo (first-free-slot dedupe). Order of operations documented in the manifest. Tests: exact-fit, one-over, zero = unlimited, stop vs fill difference on `[3,5,2]` minutes with limit 6, quota dedupe when a song matches two groups. Effort S.
- **Helps**: ordering/selection (Mix input), rules layer.
- **Priority**: P1.

### F12. Multi-sort pipeline with tie-key simplification, natural sort, articles, composite music keys
- **Where**: `SL/Core/SmartList.cs:3051-3160` (`ApplySortingCore`; keys `:3086-3111`), `:3166-3195` (`IsDescendingOrder`), `:3930-3995` (`OrderMap`), `:4223-4330` (`NaturalStringComparer`), `:4412-4440` (articles), `SL/Core/Orders/TrackNumberOrder.cs:14-30`, `ArtistOrder.cs:15-40`, `NameIgnoreArticlesOrder.cs`, `ComparableTuple4.cs`; tests `SLT/Core/MultiSortPipelineTests.cs:127-312`, `SLT/Core/NaturalStringComparerTests.cs`, `SLT/Core/Orders/NameOrderTests.cs`.
- **What it does** (reported by repo): ~50 named orders in `OrderMap` (`Name`, `Name (Ignore Articles)`, `ProductionYear`, `DateCreated`, `ReleaseDate`, `CommunityRating`, `PlayCount (owner|all users)`, `LastPlayed (owner|all users)`, `Runtime`, `AlbumName`, `Artist`, `TrackNumber`, `Random`, `Similarity`, `Rule Block Order`, `External List Order`, round-robin variants, `NoOrder`; each with " Ascending"/" Descending" except directionless `Random`, `Random Round Robin`, `Shuffled Round Robin`, `Least Recently Watched Round Robin`, `NoOrder`, `:3995-4003`). Multi-sort builds a key list per item then `OrderBy/ThenBy`. Non-final keys are simplified so secondary sorts matter: `DateTime` keys are truncated to the DAY (`:3101-3104`) and composite keys keep only `PrimaryValue` (`:3106-3110`), tested at `MultiSortPipelineTests.cs:189-262`. Natural comparer: digit runs compared by numeric value without parsing (strip leading zeros by decimal digit value, then compare length then digits), Unicode decimal digits (Arabic-Indic, Devanagari) count as numbers, digit-before-letter in every script, zero-padding only as a final tie-break, shorter prefix first ("Rocky" < "Rocky 2"); known limit: supplementary-plane digits not recognised (pinned by a test). `Name (Ignore Articles)` strips only English "the" (other languages commented out in the source, `:4412-4420`). `TrackNumber` sorts Album (natural) -> Disc -> Track -> Name. `Artist` sorts by the FIRST element of the artists list only. Random: seed = `DateTime.Now.Ticks & 0x7FFFFFFF` per refresh; random keys are pre-generated per item Id (`:3065-3077`) so the key is stable within one sort; there is no user-settable seed.
- **Our gap**: Mix ordering is purely set-planning (`setplan.py`). There is no sort for the selected pool (e.g. "oldest first among equals"), no stable tie-break, no natural sort, and random uses no seed we can reproduce (check: `setplan._anneal(..., seed=0)` is seeded, at `setplan.py:912`, good).
- **Build proposal**: `src/djai/lean/rules/sorting.py`: `sort_records(records, keys=[("bpm","asc"),("year","desc")], seed=...)` with (a) None-last handling, (b) natural-string key function (our own, `re.split(r"(\d+)")` + int on `str.isdecimal` digit runs; unicodedata.decimal for non-ASCII digits), (c) at most 3 keys (same cap), (d) explicit `seed` for `random` so a Mix run is reproducible (the repo's time-seeded random is not). Tests: ports of `Season 2 < Season 10`, `Track 02 == Track 2` tie broken by padding, Arabic-Indic digits, `Rocky < Rocky 2`; `date` key truncation not needed (we have no mixed-precision dates) so skip that quirk; same seed -> same order, different seed -> different. Effort S.
- **Helps**: ordering of the candidate pool before limits (Mix selection), metadata.
- **Priority**: P2.

### F13. Random group selection: pick one random artist/album/genre, then continue
- **Where**: `SL/Core/Models/RandomGroupSelectionDto.cs:13-60`, `SL/Core/SmartList.cs:1573-1650` (`ApplyRandomGroupSelection`, `GetRandomGroupKeys`), docs `sorting-and-limits.md:295-346`.
- **What it does** (reported by repo): after rules match and before sorting/limits, group the matched items by one field and keep a single randomly chosen group. Supported `GroupBy` values (exact list, `:22-30`): `Artists`, `AlbumArtists`, `Album`, `SeriesName`, `Genres`, `Studios`, `Tags`. Multi-value fields put an item in EVERY group it belongs to (`:1615-1626`; keys trimmed, blank dropped, distinct case-insensitive, `:1640-1646`). `MinimumItems` (optional) drops groups smaller than N; if no group is eligible the result is empty (`:1655-1662`). Random = `new Random(DateTime.Now.Ticks & 0x7FFFFFFF)` (`:1665-1668`), choice is uniform over groups (not weighted by group size). Doc examples: "50 random tracks from one random artist", "least-listened tracks from one random artist".
- **Our gap**: nothing like it. For a DJ set it generalises to "one random era", "one random genre family", "one random key (camelot number)".
- **Build proposal**: `rules/limits.py: pick_group(records, group_by, min_items, seed)`; allow group_by in `{artist, album, genre, camelot_number, decade}`; add `weighted=False|True`. Test: seeded determinism; multi-genre song appears in both groups; `min_items` filter; empty-eligible returns `[]` (and reports why in the manifest, unlike the repo's log-only message). Effort S.
- **Helps**: ordering/selection variety (Mix).
- **Priority**: P3.

### F14. Metadata extraction details for music: artists vs album artists, bitrate, runtime, year, track/disc
- **Where**: `SL/Core/QueryEngine/Factory.cs:2658-2722` (`ExtractArtists`), `:1782-1830` (`ExtractAudioQuality`: bitrate/sample rate/bit depth/channels), `:2780-2840` (operand build; `ProductionYear`, numbering), `:2987-2995` (`RuntimeMinutes`), `SL/Core/QueryEngine/Engine.cs:1644-1678` (runtime equality in seconds), `SL/Core/QueryEngine/Operand.cs:13-18,80-95`, docs `fields-and-operators.md:252-256`.
- **What it does** (reported by repo): `Artists` and `AlbumArtists` are two separate list fields; the plugin reads the singular `Artist` string via reflection, then the plural `Artists` collection, dedupes with `List.Contains` (ordinal, case-SENSITIVE) (`:2680-2690`); album artist the same (`:2700-2718`). `Album` is a plain string. `TrackNumber` = Jellyfin `IndexNumber`, `DiscNumber` = `ParentIndexNumber`, both `int?`, left null for non-audio. `ProductionYear` = Jellyfin's int (0 if absent); no year parsing from strings in the plugin. `AudioBitrate` = first audio stream's `BitRate` (bps) integer-divided by 1000 -> kbps (`:1828`); only taken if > 0; sample rate Hz, bit depth, channels from the same stream. `RuntimeMinutes` = `RunTimeTicks` -> `TimeSpan.FromTicks(...).TotalMinutes` (double); items without ticks = 0.0. With `RuntimeUnit = "seconds"`, `Equal` becomes a half-second window: `[max(0, s-0.5), s+0.5)` converted to minutes (`Engine.cs:1648-1649`), so duration equality tolerates rounding; seconds parsed with invariant culture, rejects NaN/Infinity/negative. Float targets parsed with `CultureInfo.InvariantCulture` (test `:383-391`: "8.5" is 8.5 in a comma-decimal locale).
- **Our gap**: our "metadata record" has no definition. We know bitrate/sample rate only inside audio_io (not stored as a rule field), and have no album-artist vs artist distinction. Duration comes from the audio itself, bitrate from the file.
- **Build proposal**: `src/djai/lean/metadata/record.py`: `TrackRecord` dataclass: `title, artists: list[str], album_artists: list[str], album, track_no: int|None, disc_no: int|None, year: int|None, genres: list[str], duration_s: float, bitrate_kbps: int|None, sample_rate: int|None, bit_depth: int|None, channels: int|None` (tags) + analysis fields (`bpm`, `bpm_conf`, `camelot`, `key_conf`, `energy`, `loudness_lufs`, `genre_audio: [(label, score)]`, `language`) + provenance (`source: tag|analysis`, `tag_version`). Year parsing: accept `YYYY`, `YYYY-MM-DD`, `YYYY/MM/DD` -> int year, reject <1900 or > current year + 1 (our own sanity bound; repo has none). Duration equality helper with +-0.5 s tolerance. Tests: invariant-culture float parsing under a comma locale; `"1999-12-01"`->1999; `"0000"`->None; artists ordinal-dedup vs case-insensitive-dedup (we choose case-insensitive via key); bitrate floor division. Effort M.
- **Helps**: metadata.
- **Priority**: P1.

### F15. "Similar To": frequency-weighted tag overlap with fixed pass thresholds (weak; metadata-only similarity)
- **Where**: `SL/Core/QueryEngine/Factory.cs:4350` (`DefaultSimilarityComparisonFields = ["Genre","Tags"]`), `:4353-4400` (`ReferenceMetadata` incl. `GenreFreq`, `TagFreq`...), `:4426-4500` (`ResolveReferenceItems`: by NAME only), `:4809-5105` (`CalculateSimilarityScore`), `SL/Core/Orders/SimilarityOrder.cs:20-45`, `SL/Core/SmartList.cs:596-690`, docs `fields-and-operators.md:40-55`, `SLT/Core/SimilarToGroupMappingTests.cs`.
- **What it does** (reported by repo): references = library items whose NAME matches the rule (Equal / Contains / IsIn / MatchRegex; negative operators skipped). The reference metadata is the multiset of their genres/tags/etc. (duplicates kept as signal), then turned into a frequency dictionary. For each candidate: for every comparison field, every DISTINCT (case-insensitive) value found in the reference dictionary adds `frequency` to the score and counts as 1 match. Extra fields: `name` (exact = +2x frequency; partial = substring either way only if candidate name length >= 3 after trim, +count), `production year` (any reference within +-2 years adds the count of such years), `parental rating` (exact). Pass rule: needs at least 1 match if exactly 1 field was selected, otherwise at least 2 matches in total, and if `Genre` is selected at least 1 genre match is mandatory (`:5072-5105`). Score = raw integer sum (no normalisation by list length, no IDF, no cosine/Jaccard). Default sort is descending score with ties by natural name (`SimilarityOrder.cs`). Similarity is evaluated last inside a group's AND and the best score among matching groups is kept (`SmartList.cs:650-670`). No audio/timbre information at all.
- **Our gap**: our Mix ordering also has no "sounds like" similarity (setplan uses key, BPM, energy only). This repo does not help with timbre; it only shows a tag-overlap baseline.
- **Build proposal**: a cheap tag-side similarity for pre-selection ("songs like these 5 seeds") in `src/djai/lean/rules/similar.py`: `score = sum over shared genre keys of idf(key) * (1 + log count in seeds)`, normalised by `sqrt(len(a)*len(b))` (our own cosine, improves on the repo's unnormalised sum) with the repo's hard gate "at least one shared genre". Test with synthetic records: scale-invariance (a song with 12 genres does not beat one with 3 just by count), monotone in shared genres, and the genre gate. Measurement: none claimed; it is a candidate filter, not a measured similarity. Effort S.
- **Helps**: ordering/selection prefilter; not genre accuracy; not timbre similarity.
- **Priority**: P3.

### F16. Test patterns worth copying
- **Where**: `SLT/Core/QueryEngine/EngineOperatorTests.cs` (1285 lines, parametrised boundary tables), `FieldRegistryInvariantTests.cs` (688), `MultiSortPipelineTests.cs` (713), `NaturalStringComparerTests.cs` (349), `SLT/Support/TestItems.cs` (460, builders), `SLT/DateUtilsAndFilterTests.cs` (551).
- **What it does** (reported by repo): (a) one `[Theory]` per operator with `(input, target, expected)` rows including empty-string and empty-list cases; (b) tests that PIN known quirks and say why (`CompileRule_NumericDefaultZero_SatisfiesLessThanComparisons`, supplementary-plane digits not recognised); (c) registry invariants via reflection so adding a field without wiring fails CI (`EveryRegisteredField_HasAMatchingMemberOnOperand`); (d) deterministic randomness tests: permutation property ("output is always a permutation of input"), same keys -> same order, different keys -> different arrangement (`RandomAndNoOrderTests.cs:119-240`); (e) catastrophic regex test (F8); (f) invariants tying sort-name suffix to descending flag for EVERY registered sort name (`MultiSortPipelineTests.cs:531`).
- **Our gap**: no rules tests (no rules).
- **Build proposal**: when F1-F5 are built, mirror (a), (c), (d), (f) in `tests/test_rules_*.py` using `pytest.mark.parametrize`. Effort S, rides along with the F-tasks.
- **Helps**: all of the above (quality gate).
- **Priority**: P2.

### F17. Mapping to a Sonobolt Mix selection rule: "genre in X, BPM 120-130, key compatible"
This is a design synthesis (inferred), not in the repo.
- Rule shape (JSON, DNF, our own names): `{"groups":[{"max_items":20,"rules":[{"field":"genre","op":"IsIn","value":["house","tech house"]},{"field":"bpm","op":"Between","value":[120,130],"allow_half_double":true},{"field":"camelot","op":"KeyCompatibleWith","value":"8A","max_steps":1}]}],"sort":[{"by":"energy","dir":"asc"}],"limit":{"max_items":60,"max_minutes":null},"seed":1}`.
- `genre` field resolves through F10's `genre_key` plus family expansion; tag genres and audio genre are separate fields (`genre_tag`, `genre_audio`) so a rule can demand agreement.
- `bpm Between` uses `setplan.bpm_gap` (`setplan.py:483`, half/double aware, `MAX_BPM_GAP = 10.0` at `:64`) when `allow_half_double`; low-confidence BPM is "missing" (F5).
- `KeyCompatibleWith` = `camelot_distance(a,b) <= max_steps` (`setplan.py:108`) and optionally `camelot_relation` in `{same, adjacent, relative}` (`setplan.py:117`, scores at `:130`); key with low `confidence` (see `estimate_key`, `setplan.py:137`) is missing.
- Selection output feeds `setplan` (ordering) unchanged; the rule layer only decides WHICH songs enter the pool. Record which group admitted each song and why, into the run manifest.
- Test: end-to-end on 30 synthetic records with expected ID sets for 8 rule variants (including None BPM, low-confidence key, genre alias spellings, half-time BPM 65 vs 130). Effort M (after F1-F5).
- **Priority**: P1 (it is the integration of F1-F5).

---

### Reported by the repo (claims) vs would need measuring by us

Reported by the repo (not verified by me):
- Performance: "A Director rule that took 20+ minutes on a large library now finishes in seconds" (`docs/content/changelog/rc.md:194`), from one user discussion (#501). No benchmark in the repo; library size not stated. Not honest as a general number.
- Tier-0 extraction "~0.01ms/item" (`FieldRegistry.cs:17`): an unmeasured comment.
- ~980 tests pass in CI (not run by me; counted attributes only).
- No accuracy claims of any kind (nothing is a classifier).

Would need measuring by us:
- Whether our alias/family table (F10) covers real tag spellings: coverage on FMA `genre_top`/MTG-Jamendo tags (CC), reported as coverage, not accuracy.
- Whether title/artist keys (F9) collapse true duplicates without merging different songs: count merges on our own library, hand-review a sample of 50 merged groups.
- Rule engine speed at our N (target: 5 rules x 10k records within a budget on our machine).
- Tag genre vs audio genre agreement rate on our corpus (needs labelled songs; GTZAN only as a flawed sanity check).

### CPU cost per track

- Repo: no audio processing. Per item it reads tags and evaluates compiled predicates. Compile cost per rule set: not stated; Expression.Compile is typically sub-millisecond to a few ms per rule (inferred, not measured here). Chunks of 300 items, 1 ms sleep between chunks if > 2 chunks (`SmartList.cs:1341-1387`, reported by repo).
- Expensive paths (inferred from the tier table): people lookups, stream info (`MediaStreamsCache`, bitrate), ancestor walks (`AncestorValueResolver`), similarity with people fields; hence the two-phase filter.
- For Sonobolt (inferred): tag-side rule evaluation is microseconds per song in Python; the cost of a Mix selection is dominated by analysis already stored, not by rules. Nothing in this repo adds audio CPU cost.

### Dataset facts

- None used by the repo. External services referenced (not datasets): MusicBrainz recording IDs and ListenBrainz playlists for list import (`SL/Services/ExternalList/ListenBrainzListProvider.cs`, page size 25 `:25`, max rate-limit wait 10 s `:26`). Their licences were not checked here (MusicBrainz core data is CC0 per MusicBrainz's own statement; external, not in repo, not verified).
- Test data is synthetic (`SLT/Support/TestItems.cs`).

### Things the repo does NOT give us (honest negatives)

- No BPM, key, energy, loudness or any audio feature; no timbre/"sounds like" similarity (F15 is tag overlap only).
- No genre classifier, no genre synonym/alias table, no genre hierarchy, no tag splitting (all done by Jellyfin before the plugin sees values). The substring `IsIn`/`Contains` behaviour is a trap for genres (F4), not a model.
- No explicit NOT group or nested boolean groups; no between/range operator; no multi-value numeric `IsIn`.
- No seeded random; random is time-seeded and not reproducible (F12, F13).
- No artist-credit parsing (`feat.`, `&`, `x`) for rules; only `MusicMatchKey` strips `feat` from keys, and it treats each credited artist as a separate key supplied by the list provider (F9).
- Similarity regex path lacks the timeout the main engine has (`Factory.cs:5125-5135`).
- Documentation says relative-date units are "days, weeks, months, years" but code also accepts `hours` (doc/code mismatch, `fields-and-operators.md:420` vs `Engine.cs:911`).
- AGPL-3.0: we read ideas only; all code above must be reimplemented from scratch in Python.

---

## Repo: WBs-Guide-to-Navidrome (WB2024) - findings for Sonobolt

### What the repo is
- A setup guide, not code. Files: README.md (652 lines), README_FR.md (533 lines, French translation), .github/ (not read in depth). No licence file in the clone (`ls`): licence = none stated (facts only).
- Content: Docker compose for Navidrome (README.md:81-100), Picard tagging (128-188), genre fixing via two *other* repos by the same author (192-314), players, Tailscale, radio, a .nsp smart-playlist generator (447-506), Navidrome Wrapped (510-550), audio tips, alternatives (589-598).
- HONEST NOTE: the guide has NO Navidrome Tags/Scanner/Agents config (only env vars ND_MUSICFOLDER, ND_PORT, ND_SPOTIFY_ID/SECRET, ND_LASTFM_APIKEY/SECRET, ND_LOGLEVEL at :86-93), NO multi-value separator settings, NO .nsp rule syntax (no operator list, no JSON example), NO ListenBrainz/Deezer/instant-mix/AudioMuse mention (grep returned nothing), NO ReplayGain/BPM/key/composer tag handling beyond one phrase at :457. The brief's wish-list is mostly unsupported. Navidrome docs (navidrome.org) could not be fetched: host not in this session's allowed network list (needs allowing). So only 6 findings, all small.

### Findings

### F1 Genre string conventions: "Parent - Child", semicolon multi-value
- **Where**: README.md:243-246 (output example), :284-289 (enforcer picks), :312 (multi-genre row). Upstream (external, not in repo): github.com/WB2024/Essentia-to-Metadata page.
- **What it does**: Example written tags: `GENRE = Hip-Hop - Gangsta; Hip-Hop - East Coast Hip Hop`, `MOOD = Energetic; Dark` (reported by repo, :244-246). Upstream page (external) says raw Discogs labels are `Rock---Alternative Rock`, format options parent_child (default) / child_parent / child_only / raw, multi-values joined with `; `, default 3 genres per track (1-10), genre threshold 15%, mood threshold 0.5%.
- **Our gap**: no genre-string parser/normaliser found: grep of src/ and tools/ for genre alias/normalise maps found only unrelated chord aliases (src/djai/lean/generative/leadsheet.py:34) and style aliases for composition (generative/compose/presets.py:199). Customer-file genre strings are not parsed anywhere I found.
- **Build proposal**: `src/djai/lean/genre_tags.py`: split a raw tag on `;`, `/`, `\0`, `,`, ` - `, `---` into tokens, keep (parent, child) pair when "X - Y" or "X---Y" form is seen, lowercase/strip, fold `&`->`and`, `-`/`_` -> space. Test: unit table (e.g. "Hip-Hop - East Coast Hip Hop; Hip-Hop - Gangsta" -> [("hip hop","east coast hip hop"),("hip hop","gangsta")]; "R&B/Soul" -> ["r&b","soul"]). Caution: "/" and "&" are ambiguous ("Dance & EDM" is one label; "Hip-Hop/Rap" is two synonyms) so mapping must be a lookup of whole-string first, split second. Effort S.
- **Helps**: metadata, genre accuracy
- **Priority**: P1

### F2 Alias-collapse-by-artist rule (single canonical genre per artist)
- **Where**: README.md:256-261 ("no more 'Hip Hop' vs 'Hip-Hop' vs 'Rap'"), :307-312 table (single genre per artist), :314 (use Essentia baseline then override per artist).
- **What it does**: Folds spelling variants by letting a human assign one genre per artist and rewriting all files. Reported by repo as a tool claim; no code here (upstream script not read).
- **Our gap**: no artist-level genre prior or override store. Genre today is audio-only (rhythm templates + Cnn14 tags per brief).
- **Build proposal**: `src/djai/lean/genre_prior.py`: for a batch of customer files, group by artist tag, majority-vote the normalised tag genre, and use that vote as a prior/tiebreak against the audio estimate; owner-editable override JSON (same idea as :314, "run baseline then override"). Test: unit test on synthetic tag tables (majority, ties, "Various Artists" excluded - the guide's folder example has a `Various Artists/` directory, :304, which is exactly where per-artist voting is unsafe). Effort S.
- **Helps**: genre accuracy (when tags exist), metadata
- **Priority**: P2

### F3 Picard as the MusicBrainz tag source: what gets written, and its known weakness
- **Where**: README.md:130, :161-167 (workflow: add, cluster, lookup, review green = good, save), :194 (Picard genres "often generic or inconsistent (e.g. everything as Rock or Pop)").
- **What it does**: Picard looks files up against MusicBrainz and writes artist/album/title/track/cover tags. Guide itself says its genre output is weak. The guide does not list which MusicBrainz ID tags are written (no MBID names, no AcoustID mention). Not stated: "reported" = only the sentences above.
- **Our gap**: no MBID reading or lookup in src/ or tools/ (grep for musicbrainz/mbid in .py: no hits).
- **Build proposal**: `src/djai/lean/tagread.py` reading existing tags with mutagen if already a dependency (check; otherwise skip): title, artist, album, genre, bpm (TBPM/BPM), key (TKEY/INITIALKEY), musicbrainz_trackid, replaygain_track_gain, composer; store in the metadata record as "claimed by file", never overriding our analysed BPM/key. Test: generate tiny tagged WAV/FLAC/MP3 fixtures in tmp_path, assert round-trip. (Tag names are standard Vorbis/ID3 names from my own knowledge, not from this guide.) Effort M.
- **Helps**: metadata
- **Priority**: P2

### F4 Moods as a tag, from MTG-Jamendo model
- **Where**: README.md:203-205, :245-246. Upstream (external): mood = MTG-Jamendo multi-label, threshold 0.5% default (stored 0.005), examples energetic/dark/happy/sad/aggressive, full list not on the page I fetched.
- **What it does**: writes capitalised mood strings to MOOD, `; ` separated.
- **Our gap**: no mood output in the metadata record that I saw; genre-only. Cnn14 AudioSet has some mood-ish classes (e.g. "Happy music", "Sad music") but we do not map them (not verified by file:line; inferred).
- **Build proposal**: do not adopt the model (see Dataset/licence: CC BY-NC-ND weights); instead add optional `mood` to the record from our own features (energy + key mode + tempo) or from Cnn14 AudioSet mood classes. Test: measurement on MTG-Jamendo mood/theme tags (CC) - separate task. Effort M.
- **Helps**: metadata, similarity (mood as a soft Mix filter)
- **Priority**: P3

### F5 Smart playlists (.nsp): feature list only, useful as a set-ordering UX model
- **Where**: README.md:451-482 (wizard steps: logic AND/OR :478, rules field->operator->value with nested groups :479, multi-field sort each asc/desc :480, limit :481, name/description :482), :457 ("100+ fields ... MusicBrainz IDs and ReplayGain values"), :495 preset "Bangers Only", :502 (.nsp files anywhere in library folder, found on next scan, "refresh automatically when accessed"), :506 (Docker PlaylistsPath caveat).
- **What it does**: reported by repo: rules = nested all/any groups; sort = list of fields with direction; limit = integer. Exact JSON keys, operator names and field names are NOT in the guide (verified: no example JSON). Navidrome upstream docs not fetched (blocked), so I will not state them.
- **Our gap**: our "set" selection in setplan.py (per brief: Camelot distance, BPM gap, energy shape) is code-only; there is no declarative filter ("BPM 120-128 AND key in X AND genre house") for picking the candidate pool before ordering. Not verified by grep of setplan.py (not re-read).
- **Build proposal**: `src/djai/lean/setfilter.py`: tiny predicate tree (all/any, ops eq/range/in/contains) over the metadata record, applied before setplan; sort-key list + limit. Test: unit tests on synthetic records. Effort S. This borrows only the shape (nested AND/OR, multi-sort, limit) that the guide confirms.
- **Helps**: set ordering (candidate pool), metadata
- **Priority**: P3

### F6 Honest negative: no similarity / recommendation in the guide
- **Where**: whole file; grep for listenbrainz|deezer|instant|audiomuse|similar returned no hits. Last.fm only used for scrobbling (README.md:110-114, env :91-92) and Spotify for artist images (:104-108, env :89-90).
- **What it does**: nothing similarity-related. Essentia Discogs-Effnet embedding is mentioned only upstream (external) as "not used for tagging".
- **Our gap**: no timbre similarity for Mix (brief). 
- **Build proposal**: none from this guide. The one pointer: the Discogs-Effnet embedding exists as a model, but its weights are CC BY-NC-ND (external) so unsuitable for a commercial product; use our own Cnn14 embedding (tagger.py already runs Cnn14) for cosine similarity in transition_score. Test: unit test that same-track windows cosine > different-genre tracks on FMA small. Effort M.
- **Helps**: similarity for Mix ordering
- **Priority**: P2 (idea only, not from this repo)

### Reported by the repo
- Essentia tagger: "400 genre categories (Discogs taxonomy)", models ~87 MB (README.md:203, :222). No accuracy figure anywhere. Nothing is measured; no splits or leakage to judge. The guide claims "Accuracy: based on audio analysis" (:308), unquantified.
- Upstream Essentia-to-Metadata page (external): MIT repo licence; page states Essentia is AGPL-3.0 and the pretrained MTG models are CC BY-NC-ND 4.0 non-commercial; benchmark i3-4150T about 5-15 s/track, 2-3 GB RAM.

### Would need measuring by us
- Mapping accuracy of messy tag strings to our taxonomy on a real customer sample (no gold set exists in the guide).
- Whether tag genre agrees with our audio genre (use FMA genre labels + synthetic noisy tag variants).

### CPU cost per track
- Essentia tagger (external, reported upstream): about 5-15 s/track on an old i3 CPU. Everything else in the guide is a tag/config tool, negligible. Our own tag parsing: inferred under 50 ms/file.

### Dataset facts
- None in the repo. Discogs-400 taxonomy and MTG-Jamendo moods are named upstream; Discogs labels come from user-submitted release data (inferred, noisy, genre-style labels at release level, not track level). MTG-Jamendo audio is CC; the Essentia MTG model weights are CC BY-NC-ND (external).

### Things the repo does NOT give us
- No Navidrome Tags/Scanner/Agents config values, no separator lists, no BPM/key/composer/ReplayGain tag names, no .nsp operator or field names, no sort/limit syntax, no ListenBrainz/Last.fm similar/Deezer/Spotify recommendation setup, no instant mix, no AudioMuse-AI, no normalisation (loudness) settings, no Lidarr/beets/MP3Tag workflows beyond one-line verdicts (README.md:595-597). No genre taxonomy mapping table. To get the Navidrome specifics, the session needs navidrome.org allowed and a second pass.
- README_FR.md is a translation (533 lines); not read separately; no extra facts expected.

