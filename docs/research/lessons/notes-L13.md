# L13 - How to Scratch Vocals Like A Turntable (FL Studio)

- Channel: Justin Omoi. Length 3:50. https://youtu.be/dmq_YZoKQp4 (2016-02-08)
- Sources: auto-subtitles (`L13/transcript.txt`), frames every 1 s (`L13/frames/`), crops `L13/gb.jpg` (Gross Beat), `L13/sheet1.jpg` (overview).
- Material: a rapped vocal ("What it do? It's your boy Moe E", "You know that I am the best, I don't need a PS4"), 140 BPM project (tempo field at top, t00m09s).

## Method 1: Gross Beat "Turntablist" presets, rendered, then chopped (00:00-01:20, 03:10-03:40)
1. Route the vocal channel to its own mixer insert; load **Gross Beat** in a slot (00:01-00:09; t00m09s).
2. Gross Beat presets (right-click) > **Turntablist** bank (00:11; t00m14s menu: Default, Flanging, Momentary, Patterns, Pitch shifter, Repeater, Stutter, **Turntablist**, Randomize, Hybridize).
3. The Turntablist time presets visible (gb.jpg): Scrt Patt 1-11, Backspin, Backspinstart, 1.5 Bt Juggle, 1 Bt Juggle, 2 Bt Scratch, 1 Bt Scratch, 3/4 Scratch, 2/3 Scratch, 1/2 Scratch, 1/3 Scratch, 1/4 Scratch, 1/6 Scratch, 2 Bt Bar Scrt, 1 Bt Bar Scrt, 3/4 Bt Br Scrt ... 1/8 Br Scrt, Deck Off, Deck On, Mute. Footer: time window 4 beats.
4. Shapes on screen:
   - **Scrt Patt 5** (t00m20s): flat (normal play) for most of the first half, a **vertical jump** of the offset (an instant cut back in time, i.e. a jump/cut), then short descending S-curves (strokes) with small flats.
   - **Scrt Patt 8** (t00m24s, t01m15s): an irregular descending staircase: short flats and S-shaped drops of **different sizes** (some tiny, some about half a beat), ending near -1 bar.
   - **Scrt Patt 11** (t03m30s): starts with a down-up-down wiggle (offset decreases then increases again, which means reverse then faster-than-normal forward: a back-and-forth) and continues as an irregular descending staircase.
   - Inference: the hand-made patterns are not periodic; stroke lengths vary within a bar and every turnaround is rounded.
5. "You could just do it on the whole thing and then record and then mute and unmute parts" (00:22): apply over everything, then pick which parts keep the effect.
6. Freeze/render: select the region (snap to bar, 00:45), mixer **Alt+R** / Render to audio wave file, options "512" (sinc interpolation), "leave remainder" (tail), "song selection", Start (00:55-01:08).
7. "Chop some styles into it" (01:18): the rendered audio is then chopped in the playlist (t01m15s shows the rendered clip with gaps).
8. Automate the preset choice: right-click > Create automation clip on Gross Beat's **time slot**, draw **hold** (stepped) points so the slot switches pattern per section: "moving from here to there to 11 to 10" (03:19-03:34; t03m30s shows "Gross Beat ... - Time slot envelope" with stepped values).

## Method 2: Fruity Scratcher (01:20-03:10) - "which I don't really like"
1. Add **Fruity Scratcher** (Plugin database > Generators/Fruity, 01:28-01:40; t01m40s turntable GUI).
2. To scratch a part: Make unique as sample from the clip, drag the file onto the Scratcher (01:45-01:59).
3. Press the transport button so the platter turns, then **click-drag the record** with the mouse; "we'll get some reversing on it as well" (02:13).
4. Record the movement: record button with automation enabled creates an **event automation** of the platter position (02:45-02:58; t02m50s shows the recorded automation block and the audio). Record into the playlist as audio.
5. Teacher's judgment: he prefers the Gross Beat method; with a "song preference [sequence]" it is "easier and better to get a style".

## Good / bad (as said)
- Gross Beat + chopping preferred; Fruity Scratcher by mouse is the worse way.
- Switching between different patterns over time (time-slot automation) gives style; one pattern on everything is only a start.
