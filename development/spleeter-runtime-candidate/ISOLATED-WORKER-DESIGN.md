# Source-complete isolated worker — RED contract, no enabled runtime

Scope: new `isolated_worker.py`, `test_isolated_worker.py` and exact publisher
configuration fixture. Two operational functions were explicit
`NotImplementedError` stubs for the actual RED gate. Existing39runtime tests/source are
unchanged. The new test file proposes **26cases**, only pytest+stdlib: real tiny
PCM/float WAV sources and FLOAT WAV derivatives, explicitly simulated model and
resampler boundaries. No TensorFlow/NumPy/SciPy/Spleeter import or process launch.

## Verified pinned publisher source inspection

Parent explicitly authorized one <=1MiB read-only PyPI wheel acquisition for
source/API inspection, outsideGit in `.runtime/inspection/spleeter-2.4.2/`.
The [primary PyPI2.4.2 record](https://pypi.org/project/spleeter/2.4.2/)
and exact publisher JSON asset metadata identify
`spleeter-2.4.2-py3-none-any.whl`, **48673bytes**, SHA-256
`11b6aad050f89752e3752e08d8f69c69b699929157424e47c00e3e4db21073f9`.
Acquired only that exact asset; hash/size verified **before** ZIP inspection.
Original wheel, publisher metadata and member identities are retained. Selected
members were read as data with a64KiB each cap, no extractall/install/import.

| Actual2.4.2 member | Bytes | SHA-256 |
|---|---:|---|
| `spleeter/separator.py` | 11628 | `a84e7ba8c84fce31ead80c53c17e48aa05978027c98db1b95b8a49480128bf9b` |
| `spleeter/model/provider/__init__.py` | 2746 | `199d4b988d6dc8c8f242838a869778a2fe2f46dbf0f8bb329e44b8fcb435c89e` |
| `spleeter/resources/4stems.json` | 800 | `4d8d79ae8eb14524c4b05b348ce07971149286d702c00a83257ed40cfd55a663` |
| `spleeter-2.4.2.dist-info/LICENSE` | 1075 | `b15e40c921ec6fe997e0d88ddab9c26fb915bebbbb9496530d3f98f317d4325a` |
| `spleeter-2.4.2.dist-info/METADATA` | 11172 | `f5e907c7ce447d03ce38ae806db1ff0e174c671a9ef1f02ef11bfd6751231dd2` |

The configuration fixture is an exact800byte copy, not a reconstructed JSON
claim. Its publisher MIT terms/attribution are retained in the original wheel
inspection and the sibling acquisition provenance `LICENSE.MIT`/`NOTICE.md`.

Actual constructor: `Separator(params_descriptor,MWF=False,multiprocess=True)`.
Use the exact installed configuration path, `MWF=False,multiprocess=False`.
`Separator.separate(waveform,audio_descriptor='')` consumes stereo N×2 data;
do not invoke `separate_to_file`, which can silently default to600seconds and
delegate export. Both estimator construction and direct-session restore call
`ModelProvider.default()`: the runtime adapter replaces that factory with the
verified installed-only provider for the scoped run and restores it in `finally`.
No provider constructor argument exists. Never import `model.meta` or call the
publisher Github provider/download. Graph construction follows the reviewed
installed library; all its code/native assets belong to the environment closure.

METADATA confirms Python>=3.8,<3.12; NumPy<2; TensorFlow2.12.1;
tensorflow-io-gcs-filesystem0.32.0. Fixed Python3.11/NumPy1.24.3 environment is
coordinated separately. The first resampler additionally needs a pinned compatible
SciPy package; package/version/native inventories must include it. No evaluation
extra is selected. Repeated unavailable Git tag routes are not used as source
authority; the checksum-verified publisher wheel closes that source inspection.

## Independent full-source authority

Initial experiment is mono/stereo **RIFF WAV**, PCM16/24/32 or IEEEfloat32 only.
Parse original file/header/data bytes directly, with positive native frame count,
sample rate, channel count, block alignment and exact body length. Reject truncated
body, oversized/unsupported geometry and nonfinite samples. Preserve original
sample scaling. Do not ask the separator or its derivative files how long the
source was. Unsupported compressed formats remain explicit pending an independent
whole-original decode authority; this finite pilot is not all-format completion.

Canonical expected frames:

`ceil(original_frames * 44100 / original_rate)`

Use integer arithmetic. For original531692frames/48000Hz PJS100, this is
**488493 canonical frames**, derived independently of all five output files.
If the real decoder/resampler has another boundary convention, investigate and
record it before accepting the experiment; never round a float duration or
truncate/zero-fill outputs merely to force this authority.

At44100Hz, preserve native stereo values exactly; mono duplication has no gain
change. Otherwise duplicate mono and use rational polyphase resampling with
reduced integer up/down, axis0, padtype`line`. The proposed isolated numerical
adapter delegates to `scipy.signal.resample_poly`; no primary linear interpolation
or home-grown anti-aliasing substitute is introduced. Fake DC resampler tests
verify API/input/frame authority, not filter quality. A future real guarded DC,
stereo-polarity and impulse/bandlimited-signal case must check actual sample
scaling, timing and reconstruction under the fixed runtime inventory.

Require canonical and every stem to match that independent expected frame count.
The explicit RED case shortens the canonical recording and all four predictions
together; agreement among derivatives must still fail before complete publication.
This closes the concrete weakness of checking derivatives only against a
worker-supplied `canonical_frames` value.

## External backend seam and identities

`work(job,backend_loader=...)` receives the existing frozen source/hash,
destination, installed selection and exact runtime configuration. Loader returns
an **internal isolated numerical backend**, not a customer callback. Its adapter
provides CPU2threads/GPU-disabled configuration before model construction, scoped
installed-provider substitution, package/API/device handshake, numerical
resampling, the exact publisher constructor/separate call and exclusive FLOAT
WAV writing. Pure tests simulate that boundary and import no actual package.

The verified environment's standalone worker must supply a fixed real loader;
the eventual CLI cannot accept arbitrary import/module names or callbacks. A
handshake is an observation, not a signature: parent-selected interpreter/code
files and complete runtime inventory must match it. External base stdlib/native
libraries outside a `venv --copies` prefix are separately inventoried; the existing
runtime registry does not yet bind those, so no whole-environment claim follows
from its97case contract GREEN. Coordinate the next selector closure RED with the
environment owner rather than adding another registry/supervisor.

Result uses existing separation keys/model identity, plus `source_geometry`
containing original hash/native frames/rate/channels/independent canonical count.
Do not serialize the actual source sample arrays in JSON. Retain exact runtime,
configuration and implementation identities. Four named stereo44100Hz FLOAT
stems have individual SHA/frame/peak/origin/normalization metadata. Independently
read actual emitted bytes and compare finite geometry and amplitudes to predictions
after every writer; a writer that normalizes outputs must fail even if it returns
success. Source/runtime/request/output hashes are checked after all executable
callbacks and after actual JSON publication, before success returns.

Record audio-sum residual relative to canonical input, with literal unavailable
on zero reference energy. Do not threshold it post hoc or assign remainder to
`other`. The officialF1024/frame4096/zeros configuration has approximately11kHz
model bandwidth; upper-band source content remains **unknown**, not absent.
No independently normalized stems, full-band conservation assertion or exact
instrument label is inferred. One PJS vocal-only source lacks reference stems.

Failure retracts only files created by this owned attempt, preserves unrelated
existing paths/source/logs and primary exceptions, and restores provider factory.
Existing worker journal/cleanup supervisor remains authoritative; no new process
lifecycle implementation, fresh600second allowance or inferred all-descendant
containment is added.

## Scope of evidence

Combined earlier acquisition/runtime GREEN is97cases/97pass/zero fail/error/skip,
1.510s, guard`88e860ca6baf4ef48d88d3cc9d1c0029`, local receipt
`.runtime/cloud-reports/spleeter-acquisition-runtime-green.xml`.
It proves those candidate contracts on synthetic boundaries, not actual inference.

New26worker cases were frozen before implementation. Actual cloud RED inspected
by the parent found all26 failing with the intended stub, zero collection errors.
The combined65-case gate had64fail/1pass/zero error/skip in1.130s,
guard`3fd37bd2389d4bdaad6975129095b721`. The unchanged worker test SHA-256 is
`79d1b20c943361194bf8ba801f9449239b17db54d8aceae5d63e1ea313f392f5`.
They check original WAV authority, faithful identity gain, rational resampler
call, full-source truncation rejection, finite four named outputs, actual writer
bytes, late original/runtime/stem changes, fixed CPU/provider/config/API checks,
and failure cleanup preserving preexisting paths. The future real licensed PJS
run still requires the installed isolated runtime, genuine model execution,
source/full-canonical authority, independent sums, closure and <=3072MiB/600s
receipt under the existing memory floor/launch guard. No quality/Arabic/universal
separation or professional DJ acceptance follows from this stage.

## Candidate implementation after actual RED

The standard-library worker now independently reads the complete original WAV,
requires rational full-source frame geometry, verifies actual FLOAT derivative
samples against the backend predictions, and publishes only after original,
request, configuration, model/runtime, worker/helper code and derivative checks.
Provider restoration precedes the final authority pass. Exact float32
representation rounding is permitted; no per-stem gain normalization is applied.
Created files are retracted on failure with file-identity checks and secondary
cleanup errors attached to the primary exception.

There is still no actual TensorFlow backend implementation or enabled command
entry point. Model/resampler/writer boundaries in these tests are explicit
synthetic substitutes. Full-source arrays use Python storage in this candidate;
the existing outer memory supervisor remains necessary, and a successful tiny
fixture does not prove long-track memory scalability. External interpreter/base
assets are a separate runtime-contract extension requiring its own actual RED.
No local tests, numerical imports, installation or inference were run here.
