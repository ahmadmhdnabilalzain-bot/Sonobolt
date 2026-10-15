# One fixed harmonic-mask diagnostic on official FT bass

This inactive auxiliary experiment compares unchanged official HTDemucs-FT bass
with one predeclared HPSS postfilter on **V01, V03, V04 and V06**. These are known
controlled fixtures. It is neither unseen validation nor a production provider.
The raw source provider is the byte-pinned `development/ft-bass-only/runner.py`
from `49ff75317c32c7d0fa45c6c48db73b9ea57805d2`; application and permanent tests
are not modified. One official bass checkpoint runs once per case. BSR, SCNet,
MDX, vocals and other FT target models do not run.

## Fixed method and its risk

Librosa 0.11.0 uses native 44,100 Hz stereo FLOAT32 raw bass. Each original channel
gets a 2,048-sample Hann STFT, hop 512, centered with constant padding. The shared
magnitude is `sqrt(mean(abs(channel_STFT)**2, axis=channel))`, evaluated in
FLOAT64 after the original complex64 STFT. `librosa.decompose.hpss` receives
`kernel_size=(31,31), power=2.0, margin=(1.0,1.0), mask=True`. Its harmonic mask
multiplies each original channel's complex spectrum. Both channels use exactly
the same real mask. Complex128 multiplication and FLOAT64 ISTFT use the original
frame length; the saved candidate has one FLOAT32 rounding. Source and installed
Librosa file identities and dependency versions are checked before inference
and owned across publication.

There is no gain, normalization, HP/LP filter, EQ, delay fit, addback, parameter
search or case-specific setting. The same mask preserves per-bin channel phase
relationships where nonzero; it does **not** establish preservation of the time
domain transient, waveform or tone. The rejected component is not identified as
kick or nonbass truth. Median filtering separates time/frequency morphology.
Fitzgerald explicitly reports bass attacks entering the percussive component.
His paper's example FFT/hop/kernel are not the requested Librosa defaults.

Primary references:

- [Fitzgerald, DAFx 2010](https://www.dafx.de/paper-archive/2010/DAFx10/DerryFitzGerald_DAFx10_P15.pdf)
- [Librosa 0.11 HPSS API](https://librosa.org/doc/0.11.0/generated/librosa.decompose.hpss.html)
- [Exact Librosa 0.11 source](https://github.com/librosa/librosa/blob/0.11.0/librosa/decompose.py)

## Prediction and scoring order

The fixed fixtures and their already-known reference identities are frozen in
`SOURCE.json`. This is not a claim that reference metadata was never read.
The raw inference API accepts original input/asset ownership, never gold,
support, case settings or scoring data. Its existing raw native prediction is
sealed first. The fixed candidate then runs without gold or support arguments,
is saved and sealed in `HPSS-CANDIDATE-SEALED.json`. Only after **both seals** do
the unchanged teacher metrics score raw and candidate. Input, gold, support,
raw/candidate memory and physical file owners are rechecked before and after
owned result publication; a post-write failure revokes only that completion.

Raw full fixture/source/native/input/gold/support identities, normalized input
PCM, raw bass PCM and every unfitted metric/event field must match the four
retained actual baselines exactly. A measured mismatch is retained truthfully,
then refuses comparison admission. No tolerance or fallback is used.

Both outputs use the original criteria: positive bass SNR at least 10 dB and
outside-support energy at most 1% of reference; zero-reference bass allocation
at most 1% of actual saved mixture energy. Existing failures remain failures:
V01 allocated 17.0393% of mixture to absent bass; V04 bass SNR was 8.8963 dB.
V03 and V06 passed their bass-only screens. Candidate energy reduction alone is
not success: fullband reconstruction error, attack/envelope diagnostics and
all original applicable criteria remain visible. No five-group, listening,
commercial-rights or professional-quality acceptance follows from this screen.

## Execution and prospective controls

Run only on the existing Ubicloud resource with original whole-tree 600 seconds,
3,072 MiB RSS, floor 256 MiB, minimum launch 1,536 MiB and CPU threads 2. The
outer guard and original code are unchanged. Acquisition uses the exact original
CLI `python development/ft-bass-only/runner.py --mode assets --work-root NEW`.
The new measurement CLI takes `--work-root NEW --case Vxx --asset-work ADMITTED
--acquisition-path ORIGINAL`. It writes `HPSS-BASS-RESULT.json`, with separate
raw/candidate metrics, assessments, replay checks, seal hashes and limitations.
No user delivery audio or default activation is part of this diagnostic.

Fourteen new plain controls plus 51 unchanged prior controls give **65** expected
software cases. They exercise actual HPSS silence/antiphase/shared-mask/native
geometry behavior, refusal of invalid/mutated data, dependency drift, all-four
replay fields, connected raw/candidate seals before both scoring calls, original
zero-target failure, changed raw/gold/candidate memory and owned-result revocation.
The connected software fixture reuses the exact pinned prior test helper and
real original publisher/ownership logic with a transparently synthetic learned
forward. It provides no learned-separation or real fixture-quality evidence.
All controls are prospective at source freeze. No local DSP, model, target
imports or tests were executed. Root owns independent review, publication and
one bounded actual run; failures must be retained without tuning or retries.
