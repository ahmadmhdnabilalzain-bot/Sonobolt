# Staged R2: measured true-peak publication

2026-10-07. Staging only; production `src/djai/scheduled_render.py` and the production test directory were not edited by this task. This clone keeps the existing timeline, preparation, EQ/bass-exchange and source identity behavior.

## Policy

- Scan unscaled DOUBLE output and published FLOAT output with existing `djai.quality.loudness`, which uses FFmpeg `ebur128=peak=true`. No new interpolation implementation.
- Reject unknown, nonfinite or malformed true-peak evidence for nonzero audio. Integrated loudness can remain unavailable while true peak is finite.
- Apply one constant gain: the minimum of unity, the existing sample-peak ceiling gain, and attenuation to a reported raw true-peak target of **−1.15 dBFS**.
- Require the final reported true peak to be **≤−1.1 dBFS**. Reject/delete the owned mix when the audit fails; retain failed status and clean scratch files.
- Literal zero has an explicit unavailable true-peak explanation. A finite scanner floor, if reported for zero, is retained separately rather than represented as the physical zero-signal peak.
- Hash audio before/after both scans; keep source checks after the final scan. Keep exact sample frames, original media checks and one gain count. Include renderer source hash and publication policy parameters in the implementation fingerprint.
- Preserve scanner precision/method/limitations. Its summary is rounded to 0.1 dB; the margin and audit are measured headroom controls, not a perfect continuous-time peak proof, dynamic limiting or musical quality acceptance.

## Verification

- `red.txt`: **18 failed** against the unmodified cloned renderer, inspected exit 1.
- `green.txt`: initial **18 passed in 3.43 s**, exit 0.
- `focused.txt`: **21 passed, 1 skipped in 5.58 s**, exit 0. Tiny WAVs, mocked preparation/header/fingerprint/scans; no FFmpeg or inference process launched.
- Cases cover intersample-overshoot policy (.8 sample peak with +1 dB mocked true peak), one uniform gain, stricter sample-peak gain, no boosting, invalid raw/final evidence, reported boundary, literal zero, scan mutation/failure, source mutation during final scan and cancellation cleanup.
- The skipped opt-in test uses a three-second quarter-rate phase-offset sine whose sampled peak is .8 but oversampled peak exceeds unity, and runs the actual shared FFmpeg scanner. **It has not been executed.** Run it only after a parent-granted memory slot:

```powershell
$env:DJAI_STAGE_TRUE_PEAK_REAL = '1'
.\.venv\Scripts\python.exe -m pytest .runtime/staged-truepeak/test_true_peak_publication.py -q
Remove-Item Env:DJAI_STAGE_TRUE_PEAK_REAL
```

## Integration remains pending

Parent review/application after the production freeze releases; actual shared-scanner test; fresh production renderer regressions and project gate; real mix headroom/publication receipts. No renderer-wide acceptance or R2 completion is claimed from mocked policy checks.
