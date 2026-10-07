# Staged R4 finite cue-trajectory resampler

2026-10-07. Staging only. The production effects module and production tests were not edited by this task. The existing linear cue primitive remains unchanged in the clone.

## API and declared policy

```python
sample_bandlimited_cue_trajectory(audio, positions, gain_envelope, *, half_width=32)
```

- Explicit source-frame positions, including forward/backward motion and holds; separate gain values in `[0,1]`. Returns float64 stereo audio with exactly one frame per supplied position.
- Maximum speed is **four source frames per output frame**. Each output cutoff considers both incoming and outgoing absolute increments, including context across chunk boundaries. Four source-position ULPs cover subtraction roundoff at the speed limit; meaningful overspeed still rejects.
- Half-width **32 or 64 source frames**, Hann-windowed sinc, source-Nyquist-relative cutoff `min(1,1/local_speed)`, available-source DC normalization. Out-of-range positions reject. Unavailable kernel samples have zero weight; edge kernels are truncated and renormalized rather than extrapolated.
- Eight output frames per chunk, at most 129 taps. Conservative chunk array workspace estimate **136,192 bytes**, separate from input conversion, returned audio and interpreter overhead. Existing frame limit is 4,800,000; maximum returned stereo array is 76.8 MB. Tiny verification inputs were at most 49,152 bytes each.
- Real numeric, finite stereo/input/control validation; complex values, mismatched envelopes, invalid source positions/gains/velocities/kernel widths and nonfinite arithmetic reject. No input normalization, clipping, invented source labels or musical decisions.

## RED/GREEN evidence

- `red.txt`: missing API **36 failures**, exit 1.
- `alias-red.txt`: the staged API initially delegated to the unchanged linear primitive; both speed-4 alias assertions failed. Actual linear RMS was .304827919/.130799687 in the two channels. This establishes an observable signal defect, independently of API existence.
- First full finite implementation exposed fractional-position subtraction roundoff at exact speed4; the bounded ULP allowance fixed that rejection.
- `integer-red.txt`: NumPy unsigned half-width handling failed; coercing validated integer widths to Python int fixed unsigned negation/offset overflow.
- `focused.txt`: **38 passed in 0.42 seconds**, exit 0. Cases include the independent alias comparison, low-frequency analytic sine phase, integer forward/reverse samples, fractional holds, stereo/DC/gain cuts, source-edge normalization, acceleration context, chunk parity, bounds and overflow.
- `signal-receipt.json`: independent warmed-call RMS and tracked-allocation measurements. In one .375-cycles/source-frame tone at speed4, half-width32 reduced RMS by **92.04/95.63 dB**, and half-width64 by **110.10/113.68 dB** against linear sampling. Peak traced allocations during the call were **44,916/78,708 bytes**, including returned audio but excluding pre-existing inputs/process RSS. This is a narrow signal fixture, not broad anti-aliasing certification.
- No FFmpeg, model inference, audio acquisition or production edit occurred.

## Limitations and remaining work

Finite support has a transition band and residual alias. Truncated edge kernels alter frequency response; acceleration changes cutoffs; abrupt position/gain changes can click. These controls are not a learned turntablist style or expert artistic performance. Scratch scheduling, source-cue protection, gesture generation/ranking, transition integration and musical evaluation remain separate requirements.

Parent review/application and fresh production regression checks remain pending. This staged primitive alone does not complete R4 or B14.
