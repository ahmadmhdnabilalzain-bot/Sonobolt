# Fresh cloud reviewer verification

Executed in the exclusively owned `/tmp/djai-auto-review-source-20261014` clone
of `/tmp/djai-peak-source-20261014`, at published commit
`25895a79fe0328fe981e8564ac95d897c324376d`. The existing virtual environment and
unmodified `scripts/run_guarded_check.py` were used. `PYTHONPATH` selected this
clone's actual source. No model inference, API upload, producer/source mutation,
merge or GitHub publication occurred.

## Frozen controls

- **20 passed in 6.01 seconds**, pytest exit 0.
- Original supervisor: complete, returncode 0, source inventory unchanged.
- Supervisor elapsed 6.86 seconds; sampled process-tree peak 119.34 MiB;
  minimum sampled available memory 13,433.82 MiB.
- Reviewer SHA-256
  `ba909f0660575cc703bdccfefab830ca669efac79b5abd9a835ff3d9103f667b`.
- Test SHA-256
  `39f21d30daa470da98abbbbea6b588a49048c0697ee9741367f9cdb84403f9b5`.
- Exact copied independent auditor SHA-256
  `686be7ddfc570891d42346e8282e93fc62ff8eada0c6e4b592d18bd8c63fde69`.

These are physical/control tests. The voice/drum/melody uncertainty assertions
verify that missing qualification cannot be cleared; they do not demonstrate
successful natural vocal-leakage, groove or musical-taste detection.

## Connected accepted Aaliyah V3 audio

Reviewed the original V3 prepared full WAV, intro WAV, matching canonical WAV
and delivered MP3. The request was bound to preparation/separation hashes and
actual source/output hashes. The original declared body gain
`0.6025595860743577` was used. The later mastered delivery was not compared
against this old preparation gain. No human-acceptance override was supplied.

- Independent gained-body equivalence: **passed**.
- Original body PCM identity: **false**, correctly, because gain changed samples.
- Fresh full WAV true peak: **-1.2 dBTP**.
- Fresh delivered MP3 true peak: **-1.3 dBTP**.
- Fresh handoff momentary delta: **-1.6 LU**; short-term delta: **-2.2 LU**.
- Technical classification: **technical_pass**; no hard-failure reasons.
- Overall musical status: **uncertain**, release decision **hold**;
  professional qualification **false**.
- Original supervisor: complete, returncode 0, source inventory unchanged;
  elapsed 10.13 seconds; sampled process-tree peak 98.10 MiB;
  minimum sampled available memory 13,026.44 MiB.
- Accepted audio file hashes were checked before and after, unchanged.
- Review receipt SHA-256:
  `10a390b785d682b08577657a88bff2c5449718ce9835f8914e63d5f0879142f1`.

The hold describes this unqualified autonomous musical reviewer. It does not
revoke the user's earlier acceptance of this specific Aaliyah recording. It
prevents transferring that acceptance to unseen tracks without evidence.

## Retained evidence and remaining work

`cloud-controls/` retains the original supervisor receipt, stdout/stderr and
20-test JUnit. `cloud-natural/` retains request, preparation association, full
review and supervisor receipts. `CLOUD-TRANSFER.json` binds all ten transferred
JSON/XML/log receipts to exact cloud bytes. Receipt download and SHA-256 checks
passed, exit 0. Recordings were not transferred by this task.

The full natural review contains a derived loudness timeline. Keep that detailed
personal media report in ignored private evidence, outside source publication;
the concise technical summary and receipt hash can accompany the source changes.

The new -3dBTP mastered copy has separate mastering evidence owned by root. This
run does not requalify it, combine gain receipts or claim a fresh review of it.
The wrapper currently uses the render's -1.15dBTP ceiling for both submitted
formats; the existing corpus driver's older MP3 export bound is -1.1dBTP. This
specific -1.3dBTP MP3 passes both. Declare the intended format policy explicitly
before broader integration rather than silently treating the bounds as equal.

Exact-head CI, full connected integration, unseen musical transfer and expert
qualification remain separate requirements. No tested control pass or raw PQ
score establishes professional autonomous judgment.
