from pathlib import Path
import json
folder=Path('.runtime/el-haraka-correction-20261014')
body='''DJAI can prepare an eight-bar instrumental intro using source-derived drums, bass and accompaniment, preserve the original song body, and keep the source beat positions through the handoff. Automatic vocal-entry preparation now cross-checks an independent singing detector with original-script word timestamps from the recording; stem RMS alone cannot approve a vocal cue.

The intro processor preserves low/high accompaniment texture and applies bounded adaptive midband reduction. It records the actual change, repeats the same four-bar groove twice, and checks saved WAV/encoded audio loudness and true peak. Explicit legacy processing supports replay of the previously accepted Mamma Mia artifact.

Validation and acceptance:
- Focused cloud software checks for commit42c5b51 exited0. Updated evidence-reuse controls and exact-head CI are still in progress.
- The previously delivered El Haraka intro was rejected by the user. Numeric checks did not establish musical acceptance; corrected natural audio is being tested.
- Professional listening judgment, lead-vocal identification and language-wide accuracy remain unqualified. No merge clearance is granted.
- Audio, model weights, credentials and generated outputs are excluded. Unrelated unfinished local candidate packets are not part of this publication.
'''
(folder/'PR-BODY.md').write_text(body,encoding='utf-8')
