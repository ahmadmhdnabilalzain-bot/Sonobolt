# Playlist24 preparation status

Last verified technical checkpoint: **749ddfe0**, 16 October 2026.
Source CI run38858855273 passed on Linux and Windows. Case05 run38858849757
passed all98 controls and produced reproducible audio. Its outro level advisory
still fails. The preparation stage is unfinished, and merging remains blocked.

## The fixed 30-track test cohort

| Evidence scope | Count | Meaning |
| --- | ---: | --- |
| Historical full-song engineering exports |16| Orders 02,05,06,07,08,09,10,12,14,15,18,19,20,21,23,24. Historical run38826009227 failed its final all-30 gate; individual files exist. |
| Additional later cut-construction candidates |3| Orders 17,25,26. Their original-file identities match the current cohort authority; they are distinct from the16 above. |
| Unique orders with a recorded engineering audio export |19| File generation is not preparation acceptance. Case05's fresh replay does not add another order. |
| Orders without a recorded export in those verified groups |11| Orders 01,03,04,11,13,16,22,27,28,29,30. The new case01 attempt remains pending. |

Only orders02/07/09/19 passed both historical M/S advisories in the16-file cohort.
M/S means momentary and short-term loudness measured around the edit boundary.
Case17 retains an outro advisory failure. Cases25/26 passed their recorded
M/S checks. These results have different source epochs and do not constitute
a fresh all30 acceptance run or professional listening approval.

## Current concrete files and limits

- [Fresh case05 audio run](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/38858849757): artifact `playlist24-existing-pickup-audio-05-38858849757-1`, WAV and MP3. Eight-bar intro17.78s, pickup0.60s, both-3.2dBTP. Intro advisory passes; outro advisory fails. Full-song EOF mode, separate from after-third-chorus editing.
- [Case26 audio run](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/38855413620): artifact `playlist24-outro-physical-audio-26-38855413620-1`. Explicit measured vocal release and body-edit ranges; no independent section-end or taste certification.
- Lyrics method: credible published section labels followed by actual-recording word crossmatching. Edition timing, repeated occurrence, musical bar placement and protected pickups remain distinct evidence.
- Next recovery: case01 tries its existing final0 report as the ending clock. No new model or inferred cue is injected. Its actual result is not counted yet.

## Evidence

See `evidence/playlist24/20261016/retained-fullsong-cohort-inventory.json`
for all30 historical rows and `pickup-replay-38858849757-actual-review.json`
for the fresh case05 replay. Separate actual reviews for17,25 and26 retain
their source/guard/export bindings and failed advisories. Recordings remain
outside Git; Actions audio artifacts are temporary, with 14-day retention.

The target remains reliable eight-bar preparation with source-derived rhythm,
supported vocal entry, smooth joins, the required ending policy, preserved song
dynamics and a -3dB true-peak ceiling. The engine has not demonstrated this for
all30 tracks or arbitrary music. Generated-file counts must not be reported as
accepted-track counts or a universal 100% success rate.
