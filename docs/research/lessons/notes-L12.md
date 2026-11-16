# L12 - How to Make Realistic Scratches in FL Studio (No Hardware Needed)

- Channel: Mix Elite | FL Studio Tips (tutor "Max"). Length 2:16. https://youtu.be/uTs2KTa2WCI (2019-06-21)
- Sources: auto-subtitles (`L12/transcript.txt`), frames every 1 s (`L12/frames/`), crops `L12/env.jpg`, `L12/env2.jpg`, `L12/sheet1.jpg`.
- The description lists the recipe: 1 load sample, 2 volume envelope with only hold, 3 pitch envelope with only decay, decreased a little, 4 link Amount to a controller, 5 play the note while turning the knob.

## Technique: one-shot scratch samples in the FL Sampler, pitch envelope "dive", Amount knob ridden live

1. Start from a **scratch sample** (a recorded vinyl scratch, not a music loop) loaded into a Sampler channel (00:02-00:12; t00m15s shows the sample waveform: loud attack and decay over ~ 60 % of the clip).
2. Sampler > Envelope/instrument tab > **Volume**: enable Envelope, set delay/attack/decay/sustain/release to 0 and keep **only HOLD**, then "extend it a little" (00:12-00:22). On screen (t00m22s, env.jpg top-left) the envelope is a rectangle: instant on, flat hold, instant off. Effect: each key press plays a hard-gated slice of the sample (a cut, like a crossfader).
3. **Pitch** tab: enable Envelope, keep **only DECAY**, "shorten it to about one quarter" and **decrease the tension** (00:23-00:35; t00m30s/t00m36s: DEC knob around 8 o'clock, only DEC lit).
4. Right-click the pitch-envelope **AMT** knob > Link to controller, turn a hardware knob to bind it (00:35-00:47; Remote control settings dialog at t00m40s: Channel 1, Auto detect, mapping formula "Input" default 1:1).
5. Play notes while turning the knob. With AMT up (t00m44s, env2.jpg top-left) the pitch envelope **starts high and falls fast with a concave (negative-tension) curve to the root pitch** in a short decay. Turning AMT while playing changes the depth of the drop each hit.
6. "Play with the decay and tension knob to get the sound you like" (00:55).
7. Load more scratch samples, apply the same settings to each (01:05; four Sampler windows at t01m10s).
8. Each sample gets its own key: right-click > receive notes from keyboard, then restrict each to a single key so C..F each trigger a different sample (01:19-01:45; t01m40s: "Root note: F5 / zone: F5 to F5").

## Settings visible on screen
- Volume env: HOLD only (rectangle), ATT/DEC/SUS/REL 0.
- Pitch env: DEC only, about 1/4 of the knob, tension decreased (curve concave). AMT = ridden live (from 0 to positive, t00m44s).
- Pitch range field shows "2" in the channel header (pitch-bend range, not part of the recipe).

## What makes it sound good or bad (as said)
- "Now we can hear we're getting really closer to the real scratch effect" after adding the pitch decay and tension (00:55). Realism comes from the fast pitch fall at each hit and from varying it live, not from a static setting.
- One sample at a time vs all at once: having all samples on all keys plays them together ("We don't want this", 01:30).

## Takeaways (inference)
- Each "stroke" = gated slice (rectangular volume) + fast exponential-ish pitch drop at its start. The drop's depth varies per hit (human hand).
- Source material matters: the teacher starts from real recorded scratch samples, so the timbre already contains the record noise.
