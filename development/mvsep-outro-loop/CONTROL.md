# Observe the outro boundary before changing its policy

`control.py` is a bounded diagnostic for the existing El Haraka case. It creates
no accepted edit, changes no production source, and performs no mastering. Run
only on Ubicloud through the existing supervisor:

```
PYTHONPATH=src python -B development/mvsep-outro-loop/control.py \
  --work-root PRIVATE_NEW_CONTROL_DIRECTORY
```

The caller supplies the existing `DJAI_MVSEP_OUTRO_INPUTS` secret. The script
reuses the sibling runner's source verifier, approved four saved inputs, native
decoder and fixed source-bound donor/cue selection. It also reuses the existing
public CC0 rope whoosh and existing download function. There is no new provider
job, API client, model, upload, purchase or alternate download destination.

## Controls

The matched instrumental bed is rebuilt by the exact production intro path,
including the same whoosh and level-reference call. Its two four-bar halves
must be sample-identical. The bed is the pre-master production reconstruction;
it is not a claim that its PCM equals the final mastered listening file.

Three private scratch WAVs provide these observations:

1. The exact existing outro assembly with the largest already tested effect
   peak, **0.40**, at the unchanged qualified cue. No higher peak is tried.
2. The accepted instrumental bed repeated continuously with its wrap placed at
   **the same absolute output sample** as that outro entry. No preceding silence,
   level adjustment or favorable meter-phase search is introduced.
3. The accepted intro followed by the complete unedited source body. This gives
   the existing intro's bar-four to bar-five repeat and four observed ending
   downbeats, including the proposed outro cue, on the actual output clock.

The already decoded original supplies one additional observation at the same
source event on its original clock. The report explicitly records the
source-to-output frame offset. This distinguishes translating the same musical
event by the intro's existing offset from moving the proposed musical cue.

All observations use the unchanged `audit_intro_handoff` function, with its
existing **3 LU** policy. Its complete meter frames are kept only in memory.
The compact result contains M/S deltas, selected before/after times and values,
and each observation's offset from the cue. In particular, a preceding meter
tick that ends before a late kick stays visible as an offset. No tick is moved,
no threshold is raised and no alternate successful window is selected.

## Evidence and boundaries

`CONTROL-MEASUREMENTS.json` binds all four input file and PCM identities, the CC0
asset identity, donor and eight-bar native offsets, matched-bed PCM identity,
fixed cue/transition/output clocks, effect metadata and scratch-file identities.
Scratch files remain FLOAT32 stereo at 44100 Hz. Disk admission reserves their
full expected sizes plus 256 MiB. The existing outer guard must enforce the
process-tree memory, deadline and available-memory limits.

The report distinguishes the existing meter status from any new decision.
`diagnostic_only_no_new_acceptance`, `musical_acceptance: false` and zero
mastering calls are explicit. A natural percussive repeat may or may not pass
the current numerical policy. Its measurement is evidence for reviewing that
policy later, never permission to change or bypass it now.

Each compact observation is saved exclusively as `CONTROL-OBSERVATION-XX.json`
before starting the next meter call, so an eventual failure retains earlier
measurements. Only those compact JSONs, the final result and sanitized
`CONTROL-FAILED.json` belong in artifacts.
Exclude `inputs/`, decoded recordings and every `control-*.wav`. Private audio
must not enter Git, reports or stdout. The script's stdout contains status and
control count only; failures expose only the exception type. This diagnostic
does not establish clean stems, vocal absence, musical taste, an accepted outro,
thirty-track success or merge readiness.

The three small contract controls cover periodic sample phase/source identity,
compact numeric projection and refusal to mark incomplete/nonfinite observations
as complete. Target tests and all audio execution belong on Ubicloud.
