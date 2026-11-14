# L04 - Mixing Large Jumps In BPM with DJ.Studio

- Channel: DJ.Studio (presenter "Midtown"). Length 11:50. https://youtu.be/omI0te0FUyE (2023-10-12)
- Sources: auto-subtitles (`L04/04-...en.srt`, compacted `L04/transcript.txt`); frames every 5 s `L04/frames/`; `L04/sheet1.jpg`.
- Most relevant lesson for Sonobolt: DJ.Studio is a **timeline (offline) mixer with BPM automation**, like our engine.
- Songs: "Let Me Think About It (Extended Mix)" (Showtek, Ida Corr) **129 BPM** -> "Obsidian (Extended Mix)" (Dixie) **150 BPM**; also "How Far Can We Go (Averro Extended Remix)" (Klaas) 150 BPM, same key as Obsidian.

## Baseline: automix's default (00:04-01:23)
- Automix places a short tempo ramp 129 -> 150 inside the transition (t01m00s: orange BPM line ramping in a few seconds; "bpm 150.0" label). Result: "can feel that tempo picking up very quickly ... not very subtle ... could sound worse".
- With more songs in the playlist, automix would **step up incrementally** (129 -> 130 -> 132 -> 135), "even jumping up in terms of 5 BPM is a lot better than 21" (00:37).

## Method 1: change the length of the BPM ramp (01:23-02:15)
- Dragging the ramp out over a much longer period: "not as sudden anymore but ... a little bit clunky. I think it's going to confuse our audience". Works only if the jump is small.
- Shortening it: "automating that BPM jump **quicker can be better**: as much as it's a little more sudden it's a bit less confusing for the audience" (02:15).

## Method 2: song selection / order - jump where there is no percussion (02:15-06:47)
- Swap in "How Far Can We Go" (also 150) before Obsidian. "**It's the percussion, the timing between the individual claps and kick drums and snares, that really gives away the game**" (03:31-03:41).
- Use the **Echo** transition (effect out = Echo, caption t04m30s shows transition presets: Volume Swap/Manual, Bass **Swap**, Effect out **Echo 1/2**) to remove the percussion at the transition point (03:52).
- BPM automation used: A creeps **129 -> 132 -> 134** before the transition ("the slight climbing in speed adds a bit of anticipation"), then a **massive spike 138 -> 150** at the point where B has no percussion. "We just jumped 21 BPM in less than 10 seconds; in just over a second we jumped 14 BPM" (04:18-05:09) - possible "because of the lack of percussion and other instrumentation that our ears can pick up on to judge that change in timing"; "it's a good few beats until the next instrumentation comes in and even then it's just a single note".
- Then 150 -> Obsidian (same tempo, same key) is trivial (05:41).
- Why Obsidian alone fails: its intro goes straight into a **vocal chop with percussion**: "there's no room, there's no silence to do our sneaky little BPM jump" (06:29).

## Method 3: BPM transition timing inside the outgoing song's breakdown (06:47-11:26)
- Look at A's waveform for a stretch where **transients calm down** (drop -> breakdown; t08m15s) and do the tempo change there.
- Disclaimer: 129 -> 150 (+16 %) "is really going to be pushing the limits of the re-pitch algorithm ... we might start hearing some artifacts" (08:42).
- The automation drawn (t09m10s-t09m45s, orange BPM lane): **129 -> 136 gradual and subtle** ("just to indicate to the listener that we are picking up the pace"), then **a quick 136 -> 142** in the gap just before the vocal enters, then a **slow increase while the vocal plays**, reaching the maximum (146) **before the second vocal phrase** ("set an expectation in the listener's mind of what the new tempo is as we go into this verse"). "I don't want tempo to be increasing so much while she's talking ... a change while there's a rhythmic element, even a vocal, is a bit too obvious" (09:03-09:46).
- Result 2A: "you can definitely hear it but it's not too jarring ... most of the tempo increase is happening while the listener doesn't even hear it at all" (10:13).
- Result 2B: songs written at a lower tempo "once sped up can sound a bit rushed and busy no matter how smooth the transition", so stop at **146 (the sweet spot, +13 %)** and play A out there; the final **146 -> 150 (4 BPM)** jump happens in the transition window with the echo and percussion, "really isn't that noticeable" (10:45-11:26; t11m05s shows "Swap, Echo, Manual, Manual" transition and the BPM lane stepping at the transition).

## Rules (as said)
- Percussion reveals tempo change; move tempo where there is little or no percussion (breakdowns, silence, single notes).
- A short decisive ramp is less confusing than a long audible drift.
- Do not ramp while a vocal phrase is being sung; ramp between phrases; be at the target tempo before the next phrase/verse.
- Do not push a song beyond what sounds natural (~ +13 % here); split the jump: ramp A part-way in its breakdown, then a small jump at the transition.
- Prefer playlists that step up gradually (5 BPM steps) when possible.
