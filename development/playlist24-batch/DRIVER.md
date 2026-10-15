# Bounded private playlist acquisition trial

The driver makes at most one new provider submission per guarded child command,
acquires and verifies its returned original and six stems before advancing,
and preserves all private per-track intent/accepted/poll/done records. It has
100 cycles and a two-hour orchestration budget, with a separate unchanged
600-second resource guard for each provider/download child. Each request must
fit the existing per-song0.10USD ceiling before the provider call. No purchase,
account toggle, transcode, audio analysis or musical acceptance is performed.

Only an exact-head, first-attempt manual workflow can start this trial. Pushes
never call the provider POST. A previous manual trial blocks a fresh root unless
complete GitHub metadata positively proves its provider step was skipped. A continuation must first restore and audit the
same private ledger; this source deliberately does not implement a fresh-root
retry or pretend a workflow restart is a resume. The filesystem ledger and
always-retained private artifact protect handled errors and guard refusals, but
cannot guarantee preservation after catastrophic runner/storage loss. Such an
unknown outcome requires account-history reconciliation before any new request.

Provider completion is separate from byte acquisition, decoded sample alignment,
stem purity, cue/donor analysis, rendering and musical acceptance. All media,
private paths and capability URLs stay in private runtime artifacts, outside Git.
