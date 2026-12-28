# Lyrics and sections: the pass mark (written 27 Dec 2026, before any measurement; DJAI-569)

A mark is changed only by a dated line here saying why. Another session holds the proof set; this is what the
development work is held to.

## Development set

JamendoLyrics (79 songs, word times, English, French, German, Spanish; per-song Creative Commons licences; audio and
text never enter Git). Split by rule, not by list: within each language the songs are ordered by SHA-1 of the file
name; even places are **tune**, odd places are **held**. Nothing is chosen, fitted or thresholded on held.
Arrangements (cut, repeated part, added gap, speed and key change) are made from the same songs and keep their side.
It holds no Arabic, Hindi or Turkish: nothing measured on it says anything about those three.

## Marks, all on held

| What | Mark |
|---|---|
| Word start, known text, recording as published | median error <= 0.10 s; >= 90 % of words within 0.3 s |
| Line start, same | >= 95 % of lines within 0.5 s |
| Line start, rearranged recordings | >= 90 % of the lines really sung found within 0.5 s |
| Lines not in the recording (cut) | <= 5 % reported as sung |
| "sure" on a line | >= 98 % of sure lines start within 0.5 s of the truth, on published and rearranged alike |
| "sure" is useful | >= 60 % of lines of published recordings are sure |
| Wrong text (another song of the set) | 0 songs accepted |

A repeated line is scored against the nearest true occurrence only if every true occurrence has its own reported one.
"Implemented", "measured on the development set" and "heard by the owner" stay apart.
