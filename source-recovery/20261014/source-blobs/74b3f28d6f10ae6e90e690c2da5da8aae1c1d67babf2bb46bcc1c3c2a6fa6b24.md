# Every-anchor CLI submission experiment

This inactive candidate changes one supplied-input scheduling boundary in the exact official Rubber Band 3.1.2 CLI. It submits the next block up to the next original time-map anchor, retaining the existing 1024-frame maximum and frequency-map shortening. Every positive anchor is treated alike. It does not choose a smaller fixed block size against a marker result.

The upstream tag is v3.1.2 at fa8a918d8a613540381e571a6aba4a323174dce6. The unaltered main is retained at upstream/main-main.cpp.txt. ONLY-PATCH.diff and SOURCE-MANIFEST.json describe the sole insertion and the five direct compilation files. The public libsndfile header comes from exact 1.2.0 commit 2ed38b57c5838ba6b7c8e726a62855845bd42ec5. All primary text bodies were retrieved over TLS, hashed and reread after writing. Original notices/licenses remain in notices/.

## Timing limitation

The CLI counts supplied source frames. R3 counts frames consumed from its buffered analysis windows, including internal offline padding, and updates map ratio before consuming the new supplied input. These are distinct counters. Anchor-aligned submissions therefore do not guarantee that R3 changes a ratio exactly at an anchor, nor that a filtered transient-energy maximum lands on the ideal interpolated position. This is a generic scheduling hypothesis, not a proven remedy.

The experiment is outcome-informed: the retained-upload candidate completed a genuine render but failed one incoming return marker at +4783/49 frames against the unchanged 88-frame oracle. The existing-output diagnostic measured 15 original markers at -2 native frames; raw/restored peak positions matched. Backend transport versus transformed-estimator bias remains unseparated. No constant correction, marker recentering, guessed latency, map sparsification, amplitude or detector tuning follows from that result.

## Build and verification boundary

BUILD-PROPOSAL.json declares an unexecuted compiler argv using existing shared libraries. Headers are vendored, so the proposal needs no SDK install. The compiler and libraries' actual byte identities, ABI and native closure are still pending root admission. NDEBUG and NO_TIMING_COMPLETE_NOOP use the upstream profiler's existing inline no-op branch; this disables CLI profile dumping without changing shared R3 DSP.

No compile, backend execution, media decoding, DSP, numerical test, cloud action or activation occurred during source preparation. Root must first review/freeze this packet and separately qualify the build/ABI. Meaningful generic controls and a distinct withheld waveform fixture must precede any remedy claim. Original 600-second/3072-MiB/256-MiB/1536-MiB limits and original 88/882/176-frame waveform criteria remain unchanged. The old binary, failed campaign, detectors, grids and frozen numerical tests are untouched.

This developer experiment supplies no customer detector flags, automatic intro, natural beat calibration, artistic acceptance or merge clearance.
