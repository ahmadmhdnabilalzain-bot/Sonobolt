# Local execution blocker — 7 October 2026

The full DJAI target is unfinished. Source review and prepared regression work do not substitute for fresh execution. No required feature has been removed from PLAN revision3.

## Observed machine state

Read-only Windows counters at2026-10-07T06:51:35.7251628Z recorded351MiB available,9,922,924,544bytes (about9.24GiB) nonpaged pool and1,149,628,416bytes (about1.07GiB) paged pool on a15.50GiB visible-RAM system. The receipt is `.runtime/verification/windows-memory-diagnostic.json`. The exact driver/allocation cause has not been identified. A process working-set list alone cannot attribute this kernel allocation to a named application.

Microsoft documents nonpaged pool as system memory that remains resident in physical RAM; it cannot be moved to the page file. Therefore a larger page file is not evidence that this particular physical-memory pressure is resolved. See [Microsoft Memory Pools](https://learn.microsoft.com/en-us/windows/win32/memory/memory-pools). The counter snapshot supports a memory-pressure diagnosis; it does not prove a particular driver leak.

## Resource receipts and recovery attempted

| Receipt under .runtime/verification | Outcome |
|---|---|
| guarded-80d594f68b5e469380afb632dea32286 | Bounded1800s wait for1536MiB ended with no check process launched. |
| guarded-e675b9b7fd5f4e70a4bc722671c52fb1 | Different narrow512MiB-admission test also failed prelaunch. |
| guarded-14ea9e72be264c0ca412bf48e1238369 | Actual cheap isolated core test executed:5 intended failures,1 valid pass in0.44s;85.832MiB sampled tree peak,512.859MiB minimum available, observed-owned cleanup verified. |
| guarded-3eb7ae70fd7a4f308d78147eaf748382 | First five fixes passed alongside valid control;3 new targeted failures reproduced:3failed/6passed1.32s;87.824MiB peak,312.648MiB minimum, observed-owned cleanup verified. |
| guarded-00dce63f40764b6cbc369441cbb43750 | Latest11-case gate failed PRELAUNCH after120s;22.180–836.707MiB wait observations, longest qualifying512MiB headroom3.047s versus5s required. No new assertion result. |

Both executed cheap gates preserved copied source/test/helper and production identities. Their frozen-stage receipts are respectively `frozen-stage-18bf4bcc920b4616948c7cd871fc48a5` and `frozen-stage-09acde3de4b243cc8050b788c16e63ec` under `.runtime/verification-stage`. Their overall nonzero outcomes are expected actual defect reproductions, not a successful product gate. No new audio, model or real WAV behavior was exercised by these isolation tests.

Keep the fixed3072MiB tree budget,256MiB available-memory floor and600s pilot execution deadline. The staged guard also requires five continuous seconds of admission headroom and rechecks after hashing. Changing to a cheap test was a measured recovery; lowering the floor, repeatedly retrying unchanged pressure or killing unrelated work is not an acceptable recovery.

## Preserved next actions after external memory recovery

1. Run the11-case isolated core suite against `.runtime/staged-job-integrity/mix_job.py` with the frozen-stage wrapper. The last two new cases (failure-journal error bypassing cleanup and failure callback rewriting success) remain unexecuted and unfixed. Expected first9 fixes need fresh verification too.
2. After meaningful defect reproduction, fix those remaining failure-publication paths and repeat the whole isolation gate; then run the40-case real-preflight job suite and independently review/integrate. Cheap fake audio boundaries cannot close real-preflight acceptance.
3. Execute the22 prepared legacy-worker lifecycle RED cases, implement typed fatal ownership/resource/provenance checks after reproduced failures, and verify the unchanged API/callers. Windows Job Object containment remains a separately audited unimplemented dependency for stronger ownership guarantees.
4. Verify the reviewed staged R6 lifecycle52 cases, R4 techniques49 cases and R5 automatic-evidence tests with exact staged hashes. Integrate only coherent reviewed/tested production code; then run fresh affected/full checks.
5. At adequate measured headroom, serialize actual2/3/20-source requests, saved voice fusion/report replay, hidden native workflow, and actual optional local adapters/fusion. Continue full B00–B16/R0–R7 music/instruction/artistic gates.

No unrelated application or driver was stopped, no system setting changed, and no reboot was initiated. Restarting an unattended machine could discard unrelated unsaved work. A controlled restart after saving work, followed by renewed memory measurements, is a practical environment-recovery option; recurring large pool allocation needs separate driver/allocation diagnosis.

At this checkpoint no verification/render/inference job or automation remains active. A saved recovery checkpoint does not perform background work or establish full-target completion.
