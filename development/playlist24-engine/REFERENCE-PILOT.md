# Fixed-effect reference handoff pilot

This isolated one-song pilot measures an experimental construction contract for
the existing El Haraka source and its saved MVSEP components. It does not activate
a production policy, claim professional listening, or declare musical acceptance.

## Run on the existing Ubicloud runner

Use the exact checked-out repository, its installed audio dependencies, the existing
four-input `DJAI_MVSEP_OUTRO_INPUTS` secret, and a fresh work directory:

```powershell
python development/playlist24-engine/pilot.py --work-root /tmp/reference-pilot
```

The script reuses the checked existing outro dependency admission, saved-input
download restrictions, native decoding, terminal-fade analysis and selection,
accepted four-plus-four-bar intro construction, and source-clock outro assembler.
Before acquiring audio it writes `analysis/DEPENDENCY-CONTRACT.json` and requires
all fixed source APIs to be callable. Missing source APIs refuse before downloads,
DSP or mastering.
It fetches only the already approved CC0 rope whoosh using the existing download
checks. The outro effect uses the existing intro `fit_whoosh` duration fit, whose
sine-squared envelope has a fixed linear peak cap of **0.025**. It never
tries a louder effect or selects a candidate to satisfy a measurement.

The reference review runs on the actual pre-master component arrays. It must admit
the exact existing producer output, including saved-vocal preservation through
original EOF, observed source-clock geometry, unchanged prefix and full-prebar dry
energy. Its dry reference is a conservative project heuristic: quiet source music
can make the minimum reference weak. It cannot establish perceived smoothness,
stem purity, lyrical accuracy, or universal handling of other recordings.

## Mastering and saved-file checks

Only an admitted reference candidate reaches one call of the existing
`master_peak_copy` pipeline. That pipeline uses a single uniform gain for the full
recording, including positive gain when appropriate, with the existing codec peak
guard. It performs no compression or LUFS normalization. Internal bounded codec
gain attempts belong to that unchanged one-call pipeline; this pilot does not
render multiple creative candidates.

The pilot additionally requires the saved WAV to match complete uniform-gain PCM,
preserve the original intro/prefix and original body with that same gain, and keep
every native frame. Fresh complete-file meter observations for both WAV and MP3
must have finite true peaks at or below **-3 dBTP**, native 44.1 kHz stereo geometry,
the expected frame count, and the master's output byte identities. MP3 remains a
lossy derivative. Input and unmastered file identities are checked again before
publication; the existing dependency admission is rerun.

The old absolute momentary/short-term 3-LU meter runs separately on the raw and
saved full WAVs. Its compact statuses and values are retained unchanged as
**advisory observations**. A failure stays a failure in that report. An unavailable
meter observation records its exception class only. Neither observation changes
the new reference decision. This experimental pilot therefore does not claim the
old gate passed and does not change its implementation or thresholds.

## Artifacts and failure behavior

Diagnostic JSONs are written exclusively under `analysis/` as their phases finish:

- `DEPENDENCY-CONTRACT.json` before acquisition;
- `TAIL-MEASUREMENTS.json` and `SELECTION.json`;
- `REFERENCE-REVIEW.json`, including the reference acceptance and limitations;
- `LEGACY-RAW-ADVISORY.json` and `LEGACY-SAVED-ADVISORY.json`;
- `MASTER-MEASUREMENTS.json` and `SAVED-PCM-AUDIT.json`;
- `SAVED-FULL-WAV-MEASUREMENTS.json` and `SAVED-FULL-MP3-MEASUREMENTS.json`.

Success creates `export/full.wav`, `export/full.mp3` and `export/RESULT.json` only
after every required reference, mastering, saved-file and preservation check.
The result status is `rendered_reference_engineering_candidate`; the result
explicitly retains `musical_acceptance: false`, `professional_qualified: false`,
and `production_policy_activated: false`. A pending verified-export directory is
renamed into place only once all copies have matching identities.

On failure, the process exits 2 and writes `PILOT-FAILED.json` containing only a
fixed status and exception class. Earlier numeric diagnostics remain available.
The workflow must upload diagnostics and an existing completed `export/` only.
It must exclude inputs, raw/decoded/master audio and `verified-export-pending/`,
especially after failure. Never upload or print input URLs or environment values.

## Verification boundary

Preparation validates syntax, identities and documentation whitespace only. The
13 independent reference controls, two callable-contract controls, and this connected one-song run must execute
on Ubicloud. A passing run is a source-bound engineering candidate for listening;
it is not a professional audio reviewer, a production policy activation, or proof
that any track on the planet is supported.

## Prior actual failure and bounded correction

Actual run `38775895730` passed 43 source controls but failed with `AttributeError`
after selection and before the reference report. That checked-out ancestry did
not contain the alternate branch's `rising_whoosh_fill` helper. This correction
uses only the already reused `fit_whoosh` implementation; it does not transplant
another outro runner, introduce a new model, move the cue, raise the effect cap,
or change the producer/reference/mastering thresholds. The callable-contract
controls specifically check refusal before acquisition when an API is missing.
