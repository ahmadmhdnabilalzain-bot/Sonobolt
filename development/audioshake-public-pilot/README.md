# Fixed public AudioShake bass and drum-kit pilot

Source-only, standalone experiment on ORION and WEB_CRAWLER, both existing30s
public CC0 controlled mixtures. No canonical engine integration, cue/context
work, new model install, threshold tuning, filtering or provider selection.

## Frozen protocol and cost

One job, sequentially: shared preflight reservation, ORION, WEB_CRAWLER, then
score both. Each case uploads the original mixture and requests `bass`+`drums`;
it then uploads those actual returned drums and requests `drum_kit`. The six kit
outputs are kick, snare, toms, hihat, cymbals and percussions. The kit request is
one target, not six. Every30s stage rounds up to one minute. At the documented
1credit/target/minute rate this reserves3credits per case,6total. No vocals,
other, residual, lyrics or extra request is added.

`preflight` needs a root-confirmed balance of at least6credits plus authenticated
`GET /models` access/rates/input/output checks. All three rates must equal the
frozen1credit rate before any POST; a different distribution is refused even if
its sum is3. The confirmation is explicitly a
human/root account observation, not a balance API response. The API has no
documented request cost-cap field. Completion costs/durations must remain inside
the reservation before proceeding. Assets and Task POST attempts are recorded
exclusively **before networking**. An uncertain response is terminal: no automatic
POST retry, replacement task, cascade replay or new ledger. The case directory
inside the shared ledger refuses a second case attempt. No parallel matrix or
copied per-case reservation is permitted. Root retains the ledger across failure.

## Input authority and explicit format policy

Root downloads the two exact raw13 archives listed in `SOURCE.json` and safely
extracts into fresh absolute directories. The pinned existing coherent-five-group
`admit_raw` checks original ZIP/body/native-header identities, original producer
records and first-observed fixture pins before any upload. It is called directly;
its model `dependencies`, assets and forward functions are never called.

Original input is FLOAT WAV. The pilot explicitly derives **PCM24, gain1.0, no
dither/no normalization** for upload because the official docs recommend16/24bit.
It refuses before POST if any sample is nonfinite or abs(sample)>=1. It records
container/decoded-PCM hashes, peak, maximum quantization error and error energy;
readback error must be at most one24bit LSB. This conversion also applies to the
actual returned drums before the kit stage. It is not a scoring waiver: gold and
original thresholds remain unchanged. No clipping, rescaling or delay fitting.

Every input and downloaded output must be WAV,44100Hz, stereo,1,323,000frames.
Allowed returned encodings are PCM16/24/32 or FLOAT. Actual frame/sample clocks
are checked, never presumed from `formats:["wav"]`. An incompatible provider
output refuses without conversion, padding, alignment or retry. Provider naming
must identify all six expected kit roles; unknown naming refuses transparently.

## Cloud-only commands

Run each operation under the original `scripts/run_guarded_check.py`600s,
3072MiB, CPU2 profile, min1536MiB/floor256MiB. No new profile or timeout increase.
The provider queue has not been measured under this profile. Network reads are
bounded by remaining operation time; the original process-tree guard is the
hard outer supervisor. These instructions do not authorize an actual API call.

```text
runner.py --mode preflight --work-root LEDGER_NEW --confirmed-credits 6
runner.py --mode case --case ORION --extracted-root RAW_ORION --original-zip ORION_ZIP --ledger LEDGER_NEW --work-root BOTH_WORK/ORION
runner.py --mode case --case WEB_CRAWLER --extracted-root RAW_WEB --original-zip WEB_ZIP --ledger LEDGER_NEW --work-root BOTH_WORK/WEB_CRAWLER
runner.py --mode score --case ORION --extracted-root RAW_ORION --original-zip ORION_ZIP --both-case-work BOTH_WORK --work-root SCORES/ORION
runner.py --mode score --case WEB_CRAWLER --extracted-root RAW_WEB --original-zip WEB_ZIP --both-case-work BOTH_WORK --work-root SCORES/WEB_CRAWLER
```

Use `python -B development/audioshake-public-pilot/runner.py` for each command.
Only preflight/case receive environment `AUDIOSHAKE_PILOT_API_KEY`. No key is
persisted, placed in arguments, echoed or forwarded to output storage. Signed
URLs remain transient in memory. Terminal cost/duration/error-code values are
projected to finite numbers or null before publication; invalid completed
cost/duration fields refuse without persisting raw provider strings. Downloads
accept only configured HTTPS
AudioShake/AWS-S3/GCS host forms and refuse redirects; a new unknown storage host
is not silently trusted. No API execution, package imports or audio processing
has occurred locally during authoring.

## Prediction barrier, scoring and return

Each case retains eight original returned WAVs plus two upload conversions and
metadata. `OUTPUTS-SEALED.json` records all returned identities before any gold
numerical load. Both case seals are required before scoring. Teacher-container
hashes may be verified during admission, but teacher audio is never uploaded.

The scorer reuses the original pinned teacher metric code, not a new SNR formula.
It measures bass, kick and the sum of the other five kit heads against the fixed
matching references. Original10dB positive-target SNR criteria remain. When
kick/nonkick references are positive, the original3dB kick-improvement criterion
uses the **current AudioShake broad-drums proxy**, because those actual drums
fed the kit. The saved older SW proxy and FT/SW bass metrics are retained as
comparisons, never selected to improve a gate. Exact-zero-error/undefined-proxy
semantics remain explicit. Output bodies are rechecked after scoring.

Full-window contributor support makes off-support tests vacuous. No individual
hat/attack/vocal-positive ground truth is invented. This is a known two-case
controlled reconstruction test, not original-master equivalence, unseen music
coverage, expert listening, clean isolation or production activation.

`AUDIOSHAKE-PILOT-RESULT.json` reports `applicable_screen_passed`. CLI exit0 means
the operation completed; the workflow must separately fail quality admission if
either case screen is false. `FAILED.json`, POST-attempt ledgers, terminal costs,
source receipts and original guard streams remain on refusal. Never discard the
fixed denominator or label a target error as a musical pass.

Return metadata and the eight unchanged provider outputs only if root elects
public-audio retention. Do not include the API key, capability links, raw API
bodies, input gold or original large raw13 ZIPs in public artifacts. No current
AudioShake terms, account entitlement, credit balance or quality has been proved
by these sources alone. Human account/key setup and root review are prerequisites.

## Prospective software controls

17plain tests cover exact scope, enabled rates and six-credit reservation,
pre-network POST attempts/no uncertain retry, source/target/cost/duration joins,
provider error retention, malicious terminal-string omission, six-role naming,
real controlled WAV geometry/PCM24
loss and clipping refusal, duplicate-case refusal, both-seal GT barrier, and
storage requests without the API key. Controlled HTTP responses are software
tests, not actual provider validation. Root/independent peer owns source review;
all tests run only on Ubicloud after publication.
