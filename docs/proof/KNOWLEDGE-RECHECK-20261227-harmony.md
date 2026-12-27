# Knowledge re-check, topic harmony, commit aa7547b

**NOT CLOSED.** 20 entries: 9 pass, 8 to correct, 3 unreadable, 0 unchanged since the last round and still open (see the 26ee913 batches).

Changed entries were read by two readers on this commit; a fault found by either one is listed.

## To correct

| id | verdict | reason | words in the entry | correction | second reader's correction |
|---|---|---|---|---|---|
| harmony.wheel-match-can-still-clash | PARTLY (one reader) | Chord order and a one-chord loop are there; shortening the overlap is not said for this case and own covers only the shift. | Shifting the overlap by 2 or 4 bars. | own: 'Shifting the overlap by 2 or 4 bars, or shortening it.' |  |
| harmony.short-hides-clash | PARTLY | Page says an energy-boost jump suits short transitions; other unfitting pairs and the listening-time reason are not there. | The cut on a phrase line, and the exception. | own: 'The cut on a phrase line, the exception, using this for other unfitting pairs, and the reason.' | own = "The cut on a phrase line, the exception, and applying it to other unmatched pairs." |
| harmony.bass-swap-does-not-cure | PARTLY | Clash surviving a bass swap is on the page; the drums-only exception is not and own covers only the cures. | The two cures. | own: 'The two cures and the drums-only exception.' | own = "The two cures and the drums-only exception." and add limit = "In an intro the melody is lowered, not removed (DJAI-505)." |
| harmony.clash-by-ear | PARTLY (one reader) | Ears decide and drop styles tolerate more are there; that percussive hooks give more room than held singing is not, and own does not cover it. | The list of exposed material and the reason. | own: 'The list of exposed material, the comparison of rap and percussive hooks with held singing, and the reason.' |  |
| harmony.vocals-and-rap | PARTLY (one reader) | Page says rapping or chanting, not spoken, and gives no reason about speech pitch. | A rapped or spoken part lies over the other song's chords. | when: 'A rapped or chanted part lies over the other song's chords.' and add own: 'Treating spoken parts the same, and the reason.' |  |
| harmony.shift-small | PARTLY | Counts are right, but the paper says the mixes are mostly house and trance, among other genres. | played in house and trance mixes | played in mixes that were mostly house and trance; unless: 'A deliberate pitch effect.' | 'played in house and trance mixes' -> 'played in mixes that were mostly house and trance' |
| harmony.shift-limit | PARTLY | Two-note maximum and known voices sounding wrong are there; the listening signs are not and there is no own field. | A thinner or heavier-sounding singer, warbling sustains, soft or doubled drum hits. | add own: 'The listening signs.' and start do with: 'The page allows two semitones; here shift one at most.' | add own = "What to listen for." |
| harmony.maqam-no-wheel | PARTLY (one reader) | Microtonal tuning varying with period and region is there; that a Western chord over it sits between right and wrong is not, and own does not cover the reason. | The advice, and that much modern Arabic pop is equal-tempered. | own: 'The advice, the reason given for it, and that much modern Arabic pop is equal-tempered.' |  |

## Without a readable source

| id | host | hangs | suggested action |
|---|---|---|---|
| harmony.label-is-a-shortlist | mdpi.com (proxy 403) | yes: whether a key label or wheel distance alone decides a pairing | re-source; or delete: 'In a listening study on 20 excerpts an alignment by roughness was rated at least as well as one by key.' and set basis judgement, saying the rest is our own reasoning |
| harmony.fine-tuning | mdpi.com (proxy 403) | yes: whether two songs about 25 cents apart are kept from being neighbours | re-source; or set basis judgement and mark the whole as our own reasoning, deleting: 'the study's consonance search used eighth-semitone steps for this reason' |
| harmony.maqam-join | www.digitalrenaissance.education | yes: how a maqam song is joined to another | re-source; or mark as our own reasoning (basis judgement) |

## Internal problems still open

| id | one reader | other reader |
|---|---|---|
| harmony.drums-have-no-key | unless counts chanting as keyed; the Pioneer page behind harmony.vocals-and-rap treats rapping and chanting alike as having no sure key. | Lists a chanted voice as making key count, while harmony.vocals-and-rap's source says rap or chant need not have a key. |
| harmony.label-is-a-shortlist | The unless is a caveat about the study, not a case where the advice stops holding; read literally it switches the entry off for tests on short electronic excerpts. |  |
| harmony.key-lift | Source still marked (search extract) although the page opens. |  |
| harmony.bass-swap-does-not-cure | Says mute one side's melody or make a drums-only bed, while owner entry harmony.dip-the-melody (DJAI-505) says lower it, never remove it; no limit field says which wins. |  |
| harmony.low-register-roughness | 'let the other contribute highs and drums there' says to put highs into the low range. | 'let the other contribute highs and drums there' reads as highs in the low range. |
| harmony.vocals-and-rap | Chanting has freedom on the page but counts as keyed in harmony.drums-have-no-key. |  |
| harmony.shift-small | unless 'Another genre' reads as permission to shift freely elsewhere; the figures just say nothing there. |  |
| harmony.shift-limit | do says two semitones, limit says one: two different instructions, the limit (SHIFT_MAX_SEMITONES = 1) wins. | do says two semitones, limit says one; the limit is the engine's and wins only if the reader reads it. |
| harmony.fine-tuning | (1) 'put the odd one first or last' still leaves it one neighbour that differs, so it is not said what to do at that border. (2) 'The engine cannot retune a song' sits beside harmony.shift-small / shift-limit, which tell the agent to try a semitone shift; say whether only fine retuning is meant. |  |
| harmony.maqam-no-wheel | Source still marked (search extract) although the page opens. |  |
| harmony.maqam-join | Keeping the other side's pitched parts out sits against the regular transition, where the next intro plays under the chorus (DJAI-521); no limit says which wins. | (1) Allows a drone or bass on the melody's tonic, while genres.arabic-pitch says added layers are to be unpitched or taken from the song itself. (2) No limit saying how this fits the regular overlap that is the only transition now (DJAI-521). |
| harmony.maqam-pitch-processing | do forbids transposing while unless says one-ratio movement keeps the intervals; unclear whether a whole-record transposition is allowed (and harmony.shift-small would offer one semitone). | do says 'do not transpose it' while unless says moving the whole recording by one ratio keeps the intervals: a reader cannot tell whether a whole-song shift is allowed. |

## Passed

`harmony.drums-have-no-key`, `harmony.compatible-moves`, `harmony.align-chord-cycle`, `harmony.key-lift`, `harmony.bass-note-against-chord`, `harmony.low-register-roughness`, `harmony.stretch-moves-key`, `harmony.dip-the-melody`, `harmony.maqam-pitch-processing`
