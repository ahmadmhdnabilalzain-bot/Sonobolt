# Fresh Tamil preparation boundary

Root owns launch after publishing and hashing the scoped source candidate. No duplicate Tamil run is launched by this packet.

Use a new exclusive clone of the published candidate and a new empty output root. Set `PYTHONPATH` to that clone's `src`. Reuse only the installed model directory, with `models` pointing to `/workspaces/djai-engine/models`; existing installed-model validators must succeed without acquisition, repair or a download. Check free storage, original source identity and memory before launch. Schedule sequentially after other inference jobs.

Example argv, retaining the original resource guard and its 600-second and 3,072-MiB limits:

```text
/workspaces/djai-engine/.venv/bin/python -B <published-clone>/scripts/run_guarded_check.py --minimum-launch-mib 1536 -- /workspaces/djai-engine/.venv/bin/python -B -m djai prepare-intro /tmp/djai-intro-corpus-results-development-20261014-v3/cases/archive-uyirinvali/source.mp3 --cue-policy first_vocal --headroom-policy uniform_output_gain --vocal-pickup-policy preserve_half_beat_pickup --output /tmp/djai-vocal-cue-recovery-v2-20261014/tamil-fresh-output-<unique>
```

The immutable source SHA256 is `6caee30b2761c604982f08deb677b4986950161622e9afecea03b0a87575e2c5`. The run uses no language override, held-out timestamp, prompt, or per-title tuning. It omits all three evidence-reuse options, regenerating separation, current supervised rhythm and source-view words/voice through the public path. Keep resource failures as retained failures; do not extend the original guard under this proof.

Rhythm reuse explicitly verifies current required implementation closure. Vocal reuse validates the recorded implementation inventory and request/status/result agreement, but the inspected section does not compare that recorded inventory to current implementation bytes. Therefore compatible original vocal evidence can support a truthful unchanged-data policy replay; that replay does not replace the fresh inference required here.

The scoped cue correction may still fail donor, pickup, level, saved audio or musical-review checks. Any generated audio remains experimental until those connected checks succeed. Existing accepted audio remains unchanged. New peak-mastering copies are separate derived outputs and require their own receipt and full-file peak checks.
