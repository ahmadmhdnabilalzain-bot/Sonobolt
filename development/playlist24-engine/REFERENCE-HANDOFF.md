# Reference-based outro engineering review

Policy `source_bound_observed_grid_handoff_v1_candidate` is separate from the
historical absolute3LU gate. Actual controls showed that gate rejecting a
sample-identical periodic bed and accepted intro repeat. Their observations and
historical failures remain evidence; this proposal neither increases that
threshold nor interprets an unchanged track's dynamics as a newly added defect.

`review_outro(source,vocals,bed,actual_outro,effect,rate,*,entry_frame,
previous_bar_frame,observed_downbeats_frames,bed_bar_offsets_frames,
end_fade_frames=4410)` accepts pre-master FLOAT32 stereo arrays. It calls no
meter, model, API, file tool or random generator and mutates no input. It does
not choose a cue, donor, effect level or gain. The caller must bind the supplied
estimated grid and source/bed identities to their actual provenance.

## Component and timeline facts

The complete actual output must match an independently reconstructed reference:
unchanged original prefix; source-minus-saved-vocals and the same end-aligned
periodic bed through the preceding observed bar using the declared cosine-
squared/sine-squared crossfade; coefficient1 saved vocals; the declared effect;
then bed plus the remaining saved vocal component through original EOF. A
separate ending fade can begin only after EOF. Exact output length, the same
eight measured donor-bar offsets, consecutive observed transition anchors and
the existing3% bar-width stability/compatibility policy are required.

Every sample is checked, including the first two complete reused donor bars.
No gap, shortened vocal tail, changed phase, extra quiet gain, click or added
effect can be accepted merely because a scalar energy or peak looks plausible.
Input and reference PCM hashes, region mismatch counts and nearby boundary
samples are retained. Added boundary increments are compared to the same
component reference, so a legitimate original drum transient is preserved.

The sample tolerance is numerical: sixteen FLOAT32 epsilons times the greater
of1 and the sum of participating absolute component magnitudes. Adjacent-sample
increment bounds combine both corresponding sample bounds. This is not a
psychoacoustic click threshold or permission to alter quiet samples deliberately.

“Saved vocal preserved” means equivalence to this declared linear reference
with coefficient1 through its original EOF. It does not identify pure vocals,
prove separation quality or independently recover a hidden component from a
mixed signal. A poor musical reference can still match its construction.

## Physical energy protection

The complete preceding observed bar is measured in original pre-master units.
Its actual dry music is actual output minus the known saved-vocal and declared
effect contributions. Its reference is the smaller RMS of the original
source-minus-saved-vocals bar and the unchanged same-phase bed bar. A prospective
project heuristic rejects dry RMS more than3dB below that reference. Effects and
vocals cannot buy a pass by inflating the actual dry numerator.

All component energies, per-channel sum squares, wet/dry values, ratio and
threshold are reported. Cancellation remains possible and is an engineering
diagnostic, not an asserted production rule. A zero reference is explicitly
inapplicable and does not yield an automatic pass. The first two generated bed
bars retain their donor-estimated clock; they are not relabeled as newly
observed source bars beyond recorded EOF.

## Results and boundaries

Results use fixed passed/failed/unsupported reference-engineering statuses,
`accepted`, reason codes and policy version1. Invalid geometry returns
unsupported. M/S loudness has an advisory placeholder only; the caller should
attach the original meter observations and old status without searching for a
favorable tick or allowing an OR path around the new contract.

This pure review concerns the pre-global-gain construction. The caller still
must verify the saved prefix/body under exactly one final common gain, saved
WAV/MP3 identities and the-3dB peak ceiling. It cannot claim mastering acceptance
from this module. `professional_qualified` and `musical_acceptance` remain false
even on a reference-engineering pass. The modest fixed whoosh choice belongs
to the caller; there is no effect calibration or escalation here.

Fresh Ubicloud positive and deliberately broken controls, plus an actual new
saved render, are required before activation. No target imports, tests or DSP
run locally during source preparation.
