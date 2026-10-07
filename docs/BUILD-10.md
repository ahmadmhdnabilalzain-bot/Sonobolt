# Build 10 — pitch modulation candidates and optional Cnn14

## Scope and current state

Installed engine version is **0.8.0**; the musical-map schema remains **0.2.0** with additive fields. This build advances B09 performance observations and a B04/B06 sound-model comparison. The autonomous DJ engine, reliable chorus instructions, musical-role recognition and universal music understanding remain unfinished. Fresh integrated verification passed **321 tests in 44.68 seconds**, exit 0.

## Periodic pitch modulation

`pitch_expression.py` describes periodic changes in detailed pitch tracks. The pitch worker includes the result as `modulation`; the verified bass-pitch wrapper also carries it on the original recording timeline. These are candidate observations, not identified intentional vibrato, ornaments or performer gestures.

The current policy uses two-second windows at one-second steps, a 3–12 Hz fitted rate, at least 20 cents sinusoidal peak-to-peak extent, and at least 0.6 of non-DC one-sided Hann spectral energy within the rate band. Valid runs require gaps no greater than 15 ms and adjacent changes no greater than 120 cents, with explicit floating-point comparison tolerances. Null pitch breaks a run. Analysis requires uniform time spacing. Linear detrending precedes the spectrum; bounded local frequency refinement reduces off-bin extent bias before a sinusoidal fit.

Adjacent observations overlap and must not be counted as distinct ornaments. The spectral energy fraction is not a probability of correctness. Tracking errors, interacting pitches and separation artifacts can create periodic changes. A result with no eligible windows is unavailable; eligible windows without events mean no candidate passed this policy, not absence of expressive performance.

Focused verification passed **20 tests in 0.96 seconds**. Stored real GuitarSet pitch replay had two eligible windows and zero events; the corresponding estimated bass track had zero eligible windows. These observations do not validate detection accuracy. A controlled full-worker modulation test is now complete; its limits are reported below.

## Explicit optional PANNs Cnn14

```powershell
.\.venv\Scripts\python.exe -m djai install-sound-model-cnn14
.\.venv\Scripts\python.exe -m djai analyze "C:\Music\track.wav" --sound-tags --sound-model cnn14
```

The installed optional checkpoint has **327,428,481 bytes**, publisher MD5 `541141fa2ee191a88f24a3219fff024e`, and local SHA-256 `0dc499e40e9761ef5ea061ffc77697697f277f6a960894903df3ada000e34b31`. Asset identities and provenance are retained in `models/panns-cnn14`. Installation is explicit; missing assets do not trigger a download or silent fallback. Cnn6 remains the default.

The [official checkpoint record](https://zenodo.org/records/3987831) licenses the checkpoint under CC BY 4.0. The [upstream implementation](https://github.com/qiuqiangkong/audioset_tagging_cnn/tree/d2f4b8c18eab44737fcc0de1248ae21eb43f6aa4) is MIT licensed; its full pinned `LICENSE.MIT` is retained locally and checked as an asset. These are separate licenses for separate materials.

The local adapter uses the checkpoint's stored STFT/mel weights and matching six-block convolution architecture, restricted weights-only loading and verified labels/ontology. The vocabulary remains the same 527 AudioSet classes, grouped into 44 voice and 79 disjoint instrument classes by the existing development policy. It adds no Arabic instrument vocabulary or language coverage guarantee. Better published AudioSet aggregate performance does not establish better singing recognition here.

Focused adapter verification passed **8 tests in 1.92 seconds**. A first real vocal-worker run using ten-second context completed in **4.672 seconds**, with measured peak worker RSS **1,007.39 MiB**. Its maximum vocal score was **0.4962**, so the result remained uncertain at the existing threshold. This is a resource and execution observation, not a quality improvement. The completed fourteen-case development comparison is reported below; no default promotion is made.

## Remaining verification

The full suite passed **321 tests in 44.68 seconds**, exit 0; evidence is saved in `.runtime/verification/build10-tests.txt`. Only package metadata changed afterward to version **0.8.0**. Editable installation and CLI `--version` both verified 0.8.0. Existing static report checks do not establish interactive browser behavior; clean optional-model setup on a fresh runtime remains unverified. Broader reference coverage, calibration and independent singing evaluation remain necessary.


## Completed development comparisons

The sound-model comparison used fixed ten-second context for both models, unchanged taxonomy and thresholds, and the same sources. It is saved in `benchmarks/sound-model-development/evaluation-86e5de853d514655bf76a2bc3791782a/results.json`. Both Cnn6 and Cnn14 recognized majority voice in only **1 of 6** known vocal recordings. Vocal-only recognition was **0 of 6** for Cnn6 and **1 of 6** for Cnn14. Both had **0 of 8** guitar false-voice cases and classified **8 of 8** as instrumental. This small development sample does not establish broad accuracy; the larger model did not resolve the observed singing-recognition weakness.

Cnn14 took **65.205 seconds** in total worker time versus **46.736 seconds** for Cnn6, with maximum measured Cnn14 worker RSS **1,223.98 MiB**. Cnn6 remains the default. These measurements are specific to this local pilot.

The controlled four-second pitch-worker result is `outputs/job-d741850262844fd7a2c16ca1eed66b80/pitch.json`: **400 frames**, **3 overlapping modulation windows**, **6.984 seconds** and **245.379 MiB** peak worker RSS. For the known 5 Hz, 80-cent peak-to-peak input, estimated rates were **4.9967–5.0022 Hz**, while extents were **69.427–70.033 cents**. The approximately 10–11-cent extent underestimate shows that these observations describe the estimated pitch trajectory and inherit tracking error; accurate rate recovery alone does not validate extent accuracy.

Direct vocal workers now check source identity before and after processing. Three focused regression tests passed in **0.39 seconds**. Integrated verification subsequently passed 321 tests in 44.68 seconds, exit 0, before the metadata-only 0.8.0 update. No further code fixes remained.


### Estimated vocal-stem energy development pilot

All fourteen fresh HDemucs separation jobs completed with two-second segments and 25% overlap. Frozen selection, identity checks, stem hashes, full quarter-second distributions and results are retained in `benchmarks/stem-vocal-development/evaluation-8145f3953f34427da1d1800a08e97ece/results.json`; the readable record is `benchmarks/stem-vocal-development/RESULTS.md`. No download, reused separation, threshold fitting or new content classifier was involved.

The predeclared whole-clip metric divides duration/frame-weighted estimated vocal-stem energy by the sum of all four estimated stem energies. It is not an average of window fractions and not a contribution to original mixture energy, because leakage and cross terms prevent that interpretation. Whole-clip vocal fractions ranged from **0.99976244 to 0.99999304** for six VocalSet singing clips, versus **0.00000498 to 0.03164621** for eight GuitarSet recordings. Vocal RMS ranges were −39.29 to −19.15 dBFS and −89.43 to −48.26 dBFS respectively. All 48 positive-negative pairs ranked in the expected direction, giving threshold-free pairwise rank AUC **1.0 on this frozen development sample only**.

Quarter-second fractions do not support the same separation. Guitar 01 solo had a duration-weighted 95th-percentile vocal fraction of **0.82785** despite a whole-clip value of **0.03165**; guitar 05 solo had **0.75953** at that percentile despite a whole-clip value of **0.000962**. Female1 singing had a 5th-percentile fraction of **0.38798** despite a whole-clip value above **0.99995**. These windows must not be relabeled as voice or non-voice from the fraction alone. Retained RMS trajectories expose low-energy behavior and separator leakage.

Total worker time was **166.392 seconds**, with peak sampled process-tree RSS **826.56 MiB**. Each job used a 3,072 MiB ceiling, 600-second deadline and 256 MiB available-RAM floor. Independent analytic checks covered unequal-duration aggregation and all-zero input.

These are recording-protocol labels, not annotated activity timings. The sample contains six narrow singing examples and eight related guitar recordings sharing one lead sheet; exact training overlap is unknown. The publisher reports MUSDB-HQ training. Estimated vocal stems are not ground-truth voice signals. No general classifier, mixed-music accuracy, safe threshold or default change follows from this result. Loop-region work is next and remains underway; the full engine is unfinished.
