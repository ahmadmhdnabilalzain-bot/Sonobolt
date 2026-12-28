# Voice over another song's music: what the check can tell

`lean/booth/pairs.py`. The DJ's song list shows a pair only as **"key will not fight"** (it passes) with the facts he weighs
himself: tempo change, key move, share of notes clashing, level and sung share of both phrases, energy mark and language
where noted. Pairs are ordered by the smallest change to the songs. No score is shown.

## What was measured

28 December 2026, on 25 real songs' separated parts (drums, bass, voice, the rest), grid from the beat tracker, no hand-set
sections (phrases every 8 bars from bar 1). The songs stay private and were removed from the workspace afterwards.

| Question | Method | Result |
|---|---|---|
| Does the rating tell a right key from a wrong one? | 246 phrases: each song's voice over its own music at its own bar, as written against the same voice moved +1 and -1 semitone | As written rates higher in **98 %** of comparisons (medians 0.60 and 0.08) |
| Does a known-good phrase pass? | the same 246 phrases, as written | **28 %** exceed the clash limit (20 % of held time): they would be left out |
| Does it tell partners apart? | 10 voices that could be rated; partners within 6 % of their tempo | Median of each voice's best partner **0.84**, best of 5 random partners **0.68**, random partner at a random bar with no key move **0.32** |

## What follows

- It rejects wrong keys reliably, and a random bar with no key move rates far lower.
- It tells partners apart only weakly: with every place and five key moves to choose from, most partners look workable.
  Differences between listed pairs are not shown to mean anything.
- It also leaves out more than a quarter of pairs that are good by construction, because reading notes from separated parts is
  noisy.
- Nobody's ears have checked any pair.

Limits of the figures: the partner comparison rests on 10 voices; the as-written test uses a song against itself, which
is easier than two songs.
