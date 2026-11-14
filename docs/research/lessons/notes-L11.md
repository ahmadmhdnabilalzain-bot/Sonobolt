# L11 - How to Make Scratch Effect in FL Studio

- Channel: Tom Ward - Audio Instructor. Length 1:13. https://youtu.be/CC_suFdhFBo (uploaded 2024-04-29)
- Sources: YouTube auto-subtitles (`L11/11-...en.srt`, compacted in `L11/transcript.txt`); frames every 1 s in `L11/frames/tMMmSSs.jpg`; crops `L11/crop_t00m32s_grossbeat.jpg`, `L11/crop_t00m50s_autoclip.jpg`, `L11/v.jpg`.
- No voice-over: a text-to-speech narration. Screen shows FL Studio 21.2.3.

## Technique: Gross Beat "Bar Scratch" on a cut-and-stretched vocal, automated by Mix level

Steps (transcript 00:02-00:56, frames as noted):
1. Put the sample on the playlist. Sample: `my-name-is-gustavo-breaking-bad-vocal_95bpm_D_minor` (95 BPM vocal, about one bar long). (t00m02s)
2. Blade (slice) tool: cut the clip where the scratch should end, at about 60 % of the clip (t00m10s shows the cut marker).
3. Drag the end part away, then stretch it ("stretch it to the original length") and butt the two clips together again (t00m16s, t00m19s: two clips joined, the second is time-stretched and longer than before).
4. Mixer: insert **Gross Beat** (on the Master in the video, "Mixer - Master", t00m26s).
5. In Gross Beat: preset bank **Momentary**; in the **time** (hold) column choose **Bar Scratch** (t00m32s; window footer shows "Time: Bar Scratch").
6. Right-click the Gross Beat **Mix** knob in the mixer -> Create automation clip (t00m38s context menu).
7. Shape the "Gross Beat - Mix level" clip: on screen the clip is at maximum from the start up to the cut point, drops vertically to minimum at the cut, then ramps linearly back to maximum by the end of the second clip (t00m50s, crop_t00m50s_autoclip.jpg). The narration: "drag the automation dot down to the point where you made the audio cut".
8. Result played: "my name is Gustavo" x3 (00:56).

### What the Bar Scratch time curve looks like (crop_t00m32s_grossbeat.jpg)
- Gross Beat time envelope over one bar, y labels 0, -1, -2, -3, -4 (beats of offset, my reading).
- A **staircase of about 9-10 identical steps per bar**: each step is a short flat part (offset constant = plays forward at normal speed) followed by a smooth S-shaped drop of about 0.4 beat. The curve ends at -4, i.e. after one bar the playhead is back where it started: net position stays put while it moves back and forth.
- Inference (not stated in the video): flat = forward at 1x, the S-drop = smooth slow-down through zero into reverse and back, so each step is one forward/back "baby/chirp-like" stroke with eased (not linear) turnarounds, about 2.4 strokes per beat (~ 16th-note-triplet-ish rate at 95 BPM).

## What makes it good or bad (as said)
- Nothing evaluative beyond "adjust the automation clip to your liking". The cut point decides where the scratch ends.

## Takeaways for Sonobolt (inference)
- A scratch is a **time-position curve** applied to a buffer, with eased S-shaped turnarounds, not a linear saw; a stroke rate locked to the tempo grid (preset is defined per bar).
- Wet/dry (Mix) automation is used to fade the effect in/out around a cut point rather than hard switching.
