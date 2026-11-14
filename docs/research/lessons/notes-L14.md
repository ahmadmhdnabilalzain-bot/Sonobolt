# L14 - HOW TO CREATE SCRATCH EFFECT IN FL STUDIO (Scratch Effect Plugin Trick)

- Channel: CoinxDaProducer. Length 1:23. https://youtu.be/zwG9iJQV0r0 (2023-05-14)
- Sources: auto-subtitles (`L14/transcript.txt`), frames every 1 s (`L14/frames/`), `L14/sheet1.jpg`.
- Use case stated: a scratch effect for a **producer tag** (a short spoken vocal, "CoinX").

## Technique (same recipe as L12, on a vocal instead of a scratch sample)
1. Load the vocal into the **Sampler** (00:12-00:20; t00m10s waveform: one short word with a loud transient).
2. Envelope/instrument tab > **Volume**: turn every knob down except **HOLD**, raise HOLD (00:23-00:30; t00m30s shows the env being edited).
3. **Pitch**: turn every knob down except **DECAY**; reduce decay "to this level" (00:33-00:42; t00m42s: only DEC lit, arc up to roughly 12 o'clock).
4. Right-click the pitch **AMT** knob > Link to controller > move the MIDI keyboard's mod knob (00:45-01:00; t01m00s: Remote control settings, "Modulation amount", Channel 1, Auto detect).
5. Play the sample on the keyboard while moving the mod knob; result heard as "X to X call X" chopped/pitched repeats (01:05).

## Good / bad (as said)
- Only "experiment with it". No numeric settings beyond the knob positions on screen.

## Takeaway (inference)
- Confirms L12: in FL Studio tutorials, a "scratch" of a vocal = gated slices with a fast pitch-drop envelope whose depth is ridden live.
