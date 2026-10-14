# Instrumental preparation and vocal exclusivity

Required user policy, 10 October 2026. This document specifies behavior; it does
not claim that the public customer flow implements or verifies it.

## Performance rule

Every uploaded track must have a prepared, source-bound instrumental entry.
When the existing opening is suitable, verify and reuse it. Otherwise select a
rhythmic passage of the same recording, derive eight complete supported bars
of accompaniment and retain it separately from the unchanged original. Keep
drums, bass and other musical material; excluding vocals must not remove the
rhythm or turn the entry into silence. Retain source/window, processing,
timing and quality evidence so a later occurrence can reuse the asset safely.

Each transition lasts four through eight complete musical bars. Prefer phrase
appropriate counts such as four or eight; a different integer count in the
range requires supported boundaries. An eight-bar prepared intro can supply a
shorter admitted blend. Bar length comes from the music's meter and timing,
not a fixed seconds value or a renamed four-pulse constant. For example, in
4/4 at 90 BPM, four bars take about 10.67 seconds and eight about 21.33 seconds.
At another tempo or meter those durations change.

During every transition, at most one track may contribute vocals. Incoming
accompaniment can play under the outgoing vocal; incoming vocals enter after
outgoing vocals and their audible effects have ended. The reverse ownership
can be used when musically suitable, with the same exclusion rule. Singing,
speech, backing voices, humming, chants, vocal samples and vocal effect tails
all count. Prevent new conflicting effect tails rather than abruptly cutting
a protected ending. All techniques must respect the maximum transition span.

Incoming bass begins reduced and rises while outgoing bass falls. Outgoing
full-deck gain reaches zero by handoff. Nearby tempos share one instantaneous
beat clock during the overlap, followed by gradual incoming native-tempo
return. Preserve protected phrases and exact requested final playback length;
do not omit tracks, lengthen transitions or invent vocal absence to fit it.

## Reference recordings

The user supplied an Aaliyah Intro Clean edit and then its original recording.
The user explicitly approved copying these two files to the existing cloud
development machine for one bounded comparison. This does not authorize
publication of recordings in Git, new services or paid APIs.

| Role | Local basename | Bytes | SHA-256 |
|---|---|---:|---|
| Edited example | Aaliyah - One In A Million (Intro Clean).mp3 | 12,100,490 | `530aaeb19eab6d18d9f2b980fb4f745fe70b7649082db8f66e23576fcc0eaad6` |
| Original supplied by user | ytmp3free.cc_one-in-a-million-youtubemp3free.org.mp3 | 4,369,581 | `53c648f797a75004e3ed932a22690ede1c4f02c2245fba5ae866ec6bd10b6e47` |

Comparison must report independently measured durations, unchanged-body
alignment, opening/splice candidates and the limits of rhythm and voice
estimates. A filename does not establish intro cleanliness. Neither the
reference edit nor a comparison is a generated engine result. Do not assume
the two encodes have equal gain, padding, speed or identical arrangement.

## Observable acceptance and present gaps

1. A genuine files-plus-duration request prepares an entry for every input,
   including the first, and uses qualified instrumental entries for incoming
   tracks. Suitable existing intros are reused without a doubled prefix.
2. Independent musical landmarks verify the actual 4–8-bar transition windows
   after tempo mapping; pulse-only estimates and partial bars cannot pass.
3. Independent component markers in the final waveform establish both decks'
   musical contribution, bass exchange and at most one vocal source, including
   wet tails. Later original material from every required track remains audible.
4. Natural recordings separately establish useful bar-selection accuracy,
   instrumental quality and residual-vocal performance. Unknown separation
   quality or missing words is not evidence of voice absence.
5. Unsupported mandatory timing or vocal evidence produces a truthful failed
   or unsupported result. Refusal alone does not satisfy the positive gate.

Current source review found that the public planner uses four estimated
pulses and the public renderer blends full stereo recordings. Those mechanisms
do not enforce this policy. The private component renderer provides a reuse
candidate for drums/bass/other intros, but its natural eligibility, residual
vocals and complete public routing remain unfinished. Existing controlled
eight-bar passes retain their original scope.
