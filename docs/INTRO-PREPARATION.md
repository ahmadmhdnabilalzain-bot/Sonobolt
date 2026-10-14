# Automatic source-derived intro preparation

`djai prepare-intro` is an explicit local command. It generates an experimental
intro and writes a playable song; it does not certify professional musical taste.
Normal analysis does not call this command or upload recordings.

## Command

```powershell
.venv/Scripts/python.exe -B -m djai prepare-intro "C:/path/song.mp3" --output "C:/path/new-output"
```

Automatic preparation requires the already installed broad stem and rhythm
models. Missing models cause refusal before separation starts. The command does
not download models. Existing evidence can be reused:

```powershell
.venv/Scripts/python.exe -B -m djai prepare-intro "C:/path/song.mp3" --separation "C:/path/separation.json" --grid "C:/path/grid.json" --output "C:/path/new-output"
```

The grid must bind the original SHA-256 and contain estimated beat frames,
downbeat indices, sample rate and meter. BPM alone is insufficient. Separation
must bind four distinct aligned stems and the canonical source. Reused canonical
PCM is independently compared with the actual original decode.

## Connected behavior

1. Supervise existing local stem separation and trained rhythm inference.
2. Choose the first supported vocal-phrase bar independently of the donor.
   Public preparation now uses estimated sustained vocal-stem activity; missing
   activity produces unsupported. The earlier opening policy remains an explicit
   Python compatibility option, not the public default.
3. Search bounded stable four-bar donor windows, requiring drum activity and
   ranking low OTHER-stem energy relative to drums and bass. This is a melody
   proxy; voice absence remains unproved.
4. Repeat the same source phrase twice. Preserve the song's drum samples and
   original hit offsets, restrain OTHER, and add a restrained source-derived
   drum texture roll in the final bar. No isolated-snare identity is claimed.
5. Place the source pickup inside the final intro bar and append the original
   song at its estimated cue without inserting frames. Preserve decoded FLOAT32
   source body samples after that cue; do not add kicks to the body.
6. Verify dependencies and saved outputs before terminal publication. A failed
   worker or parent verification revokes the owned inner success receipt and
   retains audio/logs as failed diagnostic evidence.

Each successful job returns `prepared_experimental`, `professional_qualified:
false` and `voice_absence_established: false`. `prepared-song.wav`, `intro.wav`
and a preview are separate exports. The whole request has an 1,800-second
allowance; component resource/deadline limits remain enforced.

## Current real-song evidence

The 13 October Right Now run first selected an unacceptable 97.32-second cue.
That result is retained as a rejected decision. A regression and separate cue
selection repair produced the corrected 1.66-second estimated cue with a
13.92-second eight-bar intro. A fresh original decode matched canonical PCM;
the saved post-cue body matched the source exactly. Independent saved-WAV review
confirmed output geometry, repeated pre-effect phrase samples and no inserted
gap frames. It did not certify the downbeat label, instrumental purity,
perceptual smoothness or song-specific production choices.

The detailed knowledge gaps remain in [INTRO-KNOWLEDGE-AUDIT.md](INTRO-KNOWLEDGE-AUDIT.md).
RoEx is a separate opt-in technical-review pilot pending account approval. Its
mix-analysis endpoint cannot by itself certify DJ phrasing or musical taste.


## First-vocal handoff revision — 14 October 2026

The user now requires the intro to lead into the first vocal phrase. A word
pickup near a barline must remain at its original position. The selector chooses
the following supported bar when activity is at most70ms before it, preserving
the pickup under the final intro bar. This engineering bound combines a50ms
activity window and20ms grid step; it is not a calibrated probability or error
interval. Future transitions must end outgoing vocals and their effect tails
before the incoming pickup, not simply at bar9.

Mamma Mia was processed with the already installed models and returned locally.
The final13.96s intro joins at the estimated source phrase bar15.32s, retaining
878frames/about19.91ms of estimated vocal pickup. The first candidate had an
extra containing bar at13.74s; it is retained as superseded evidence. Independent
saved-WAV review verifies frame mapping, repeated pre-effect phrase samples,
no inserted gap, and unchanged post-cue original PCM. It does not verify the
word/voice label or professional musical quality.

Vocal detection uses sustained50ms RMS windows in the separated vocal stem,
at least150ms activity and a disclosed relative/absolute threshold. Quiet first
words can be missed; stem leakage can trigger activity. The optional independent
voice-timeline selector input is source-bound, but it is not yet connected as
a second production detector. No all-song first-word guarantee is claimed.

## Melody admission and matched levels — 14 October 2026

The new Mamma Mia revision retains the same 13.96-second eight-bar intro and
estimated source vocal phrase at 15.32 seconds. The broad OTHER accompaniment
stem enters gradually over 1.305 seconds; the final 0.435 seconds retain the
original source preroll, including the bounded vocal pickup. A restrained
bandpass lift uses this song's drum stem in the final bar, alongside the
source-drum texture roll. Instrument identity and effect suitability remain
unqualified; this is not a certified isolated snare or cymbal.

Real FFmpeg EBU measurements set a single intro gain of +3.3 dB: the original
intro phrase measured -21.8 LUFS, the source reference -18.5 LUFS, and the
matched phrase -18.5 LUFS. No body compression or normalization was applied.
Continuous saved-output measurements show a +0.2 LU momentary and -0.2 LU
short-term handoff difference. The project gate refuses differences above
3 LU or absent observations within 120 ms of the specified meter timestamps.
Those limits are engineering policies, not universal artistic standards.

The final local output is
`demo-output/mamma-mia-smooth-levels-final-20261014/` with a 320 kbps MP3,
FLOAT WAV, waveform/level page and evidence. Both delivery files measured
-16.9 LUFS integrated and -4.7 dBTP. Independent saved-WAV auditing confirms
the repeated pre-effect phrase, continuous frame mapping, finite samples and
exact original post-cue PCM. Detailed evidence/action/verification/exception
rules are in [PRODUCTION-KNOWLEDGE.md](PRODUCTION-KNOWLEDGE.md).

Fresh scoped integration: 245 passed, exit 0. Whole-repository CI, semantic
first-vocal correctness, stem purity, professional taste and the requested
three-song second-chorus mix are not qualified by this result. The HTML was
checked as a saved file with local asset links; browser rendering was not
verified. No commit, push or merge occurred.

## El Haraka de and bounded handoff review — 14 October 2026

The new recording exposed two genuine admission issues. The original rhythm
model supplied 85 downbeats, with occasional extra mid-bar observations.
The new fallback retains only observed anchors on the dominant beat-index
phase when at least 80% of all observations support it, at least 80% of the
retained spacings support the inferred meter, and five consecutive observed
anchors form four complete bars. No missing downbeat is generated. The
existing supported-grid branch and strict donor timing limits are unchanged.
For this recording, 70 observations were retained, 15 rejected, and 34 donor
windows met the existing 0.03 variation/residual limits. Drum-only inference
was also tried and refused; its contradictory result remains evidence.

The full-bar donor fade then produced a measured 6.9 LU momentary and 3.5 LU
short-term jump into the song. The engine now reviews up to nine bounded
rendered handoffs: the existing full-bar/one-beat/half-beat fades, followed by
one-beat/half-beat/quarter-beat fades with either +1.5 or +3 dB smooth gain
confined to the final donor beat. Earlier PCM, source hit positions, effect
timing and the original body are preserved. A passing original handoff is
returned immediately without modifying its PCM. Every candidate is measured
with real M/S and true-peak scans; the 3 LU and -1.1 dBTP limits remain intact.

El Haraka de selected the +3 dB final-beat lift with a 6,725-frame / 0.1525 s
ending fade. Its eight-bar intro is 862,596 frames / 19.56 s, followed by the
estimated source vocal bar at 9.82 s. Estimated voice activity is 0.98 s into
that source bar; the word timing is not shifted onto its downbeat. The broad
OTHER accompaniment admits over 1.83 s and retains the final 0.61 s source
preroll. Intro/reference passage levels are both -18.1 LUFS. Complete saved
WAV handoff differences are +3.0 LU M and +2.0 LU S; whole-output loudness is
-14.3 LUFS, true peak -1.6 dBTP. The delivered MP3 true peak is -1.5 dBTP.

The local output is `demo-output/el-haraka-intro-20261014/`, with independent
construction auditing, encoded-delivery measurements and an actual waveform
page. Exact post-cue body PCM and repeated pre-effect phrase checks pass.
The accepted Mamma intro remains sample-identical under the new review path.
Bar/voice semantics, stem purity and professional taste remain unqualified.

## Corroborated vocal-entry correction (14 October 2026)

The automatic first_vocal route now requires installed independent singing detection plus original-script word timing from the unchanged recording. Reusing stems and grid does not bypass this requirement. --vocal-evidence reuses bound evidence, and --language optionally chooses a supported transcription language. The first120seconds receive word timing; an unsupported entry is refused instead of publishing a cue inferred only from stem loudness. Temporal agreement is an estimate, not a qualified lead-vocal or listening judgment.

New intros use restrained_midband_v2 and record adaptive accompaniment processing. The legacy_broad_gain_v1 policy supports explicit old-artifact replay. Fixed broad accompaniment suppression is no longer the new-intro default.
