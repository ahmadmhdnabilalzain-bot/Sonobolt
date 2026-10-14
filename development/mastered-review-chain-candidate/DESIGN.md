# Mastered saved-audio review chain candidate

This independent development wrapper reviews a mastered derivative after a fresh
review of the actual saved parent arrangement. It does not generate audio or
change the production renderer.

## Verified behavior

1. Bind the caller's parent request, mastering receipt, mastered WAV and encoded
   file by SHA-256. The receipt must bind the same parent, WAV and MP3 and the
   explicit -3 dBTP policy with a 0.1 dB measurement guard.
2. Verify published saved-reviewer source blobs at commit
   `ac8e04fcada9ec37e2cc9d72529ab4f94fdfbb71` and all 121 production source blobs
   at commit `25895a79fe0328fe981e8564ac95d897c324376d`. Imports must resolve to
   that measurement engine.
3. Run the parent reviewer again against its actual full file, intro and canonical
   file. A saved pass or a human approval does not replace this check.
4. Compare every sample of the mastered WAV against the saved parent FLOAT32
   samples promoted to FLOAT64, multiplied by the declared master gain, then
   rounded to FLOAT32. The earlier parent gain remains a distinct rounding
   stage. Check unchanged frames, native sample rate and channels.
5. Measure the complete mastered WAV and encoded file again, require true peaks
   at or below -3.1 dBTP, check a complete native encoded sample-peak scan and
   geometry, and rerun the measured loudness handoff.
6. Retain the parent's unqualified musical dimensions and release hold. A physical
   pass cannot certify professional quality, groove, first vocal, voice leakage,
   melody treatment or codec fidelity.

## Actual cloud evidence

The unchanged existing natural-song master passed the technical chain under
guard `56559a9b6310487783e2e63977809357`: child exit 0, 19.633 seconds, peak process
tree RSS 99.059 MiB. Its status remains uncertain and its release decision hold.

Twelve controls passed under guard `bab91b699fcb40f0bca94a7005960a43`: child exit 0,
1.420 seconds, peak RSS 61.930 MiB. Controls exercise actual saved PCM: an
inserted frame, an equal-length internal gap, a variable gain in the final block,
a different parent with identical geometry, a false declared gain, collapsed
rounding stages, changed native rate, quantized derivative, forged encoded and
parent receipts, and a spike at the final frame of a complete scan.

Synthetic control PCM is temporary cloud test data. Customer recordings, caller
requests, private source names and full review details are excluded from the
publication packet. It contains code, design, hashes and sanitized receipts only.

## Current status and use

The wrapper is a verified development candidate. It has not been merged into the
production engine or granted professional approval authority. The original
supervisor's 3 GiB ceiling, 600-second deadline and launch guard remain unchanged.

Call `review_mastered_chain` with pinned reviewer and engine repositories,
immutable parent request, full-file/receipt identity map, master and encoded
paths. It returns technical evidence and a preserved musical hold. The CLI
writes a fresh file and binds its implementation and request hash. A process exit
of zero alone is not approval; inspect the technical classification.

Remaining verification: broader mastered-derivative formats are unsupported by
the exact FLOAT32 comparison; independent listening-quality qualification and
production integration remain pending.
