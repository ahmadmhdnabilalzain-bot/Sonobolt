# Knowledge re-check, topic intros, commit aa7547b

**NOT CLOSED.** 11 entries: 7 pass, 4 to correct, 0 unreadable, 0 unchanged since the last round and still open (see the 26ee913 batches).

Changed entries were read by two readers on this commit; a fault found by either one is listed.

## To correct

| id | verdict | reason | words in the entry | correction | second reader's correction |
|---|---|---|---|---|---|
| intros.same-sound-world | NO LINK (partly) (one reader) | Rows carry the verdicts; one case detail (borrowed riff, four orchestral bars) is in no row or doc, and the overlay remark rests on rows not cited | orchestral opening for four bars, then percussion with a riff borrowed from much later, then voice over percussion alone | Replace with 'orchestra, then bare drums, then a dead stop' (docs/handover/2026-12-22.md); add DJAI-505 to source for the sentence on laying the intro over another record. |  |
| intros.own-phrase-line | NO LINK (partly) (one reader) | Ledger says 37b/38b were preferred ('better'), not accepted; the 5-and-9 count check is in no row and not marked as ours | Accepted with the bar kept. / the change in the drums or chords must fall on 5 and on 9. | 'Preferred with the bar kept.'; listen_for: 'Count from bar 1: a change in the drums or chords, where there is one, falls on bar 1, 5 or 9, never one bar off.'; add own = 'The count check, and why cutting the bar is wrong.'; add DJAI-489 to source. |  |
| intros.keep-the-music | NO LINK (partly) (one reader) | Row 486 supports keeping the music; lowering a full one is from another rule not cited, and the any-song reason is unmarked | lowered where it is too full / A bare beat could belong to any song. | Add DJAI-505 to source; append to own: 'and the reason that a bare beat could belong to any song'. |  |
| intros.full-melody-under-a-chorus | NO LINK (partly) | Core matches 531/533; the two exceptions are in neither the rows nor any own field, yet basis is owner. | (no own field) | add own = "The exceptions: a melody people know the song by, and a bare outgoing song." | delete: ', or the song going out is bare there'; add own = 'The exception for a melody people know the song by, and that a chorus is usually the fullest part.' |

## Internal problems still open

| id | one reader | other reader |
|---|---|---|
| intros.same-sound-world | do sends the agent to a passage outside the last 8 bars, while DJAI-481 says the opening is never thrown away and is the intro's material; intros.what-to-build-it-from has no sound-world branch. The case details 'four bars' and 'riff borrowed from much later' are not in the ledger rows (the handover records only orchestra, bare drums, dead stop). 'instruments of the verse' can mean drums only, which clashes with the accepted case (drums and melody). | Order in what-to-build-it-from (last 8 bars first, 'unless' empty) does not mention this other-sound-world override. |
| intros.drum-break-is-not-a-hole | 'Do not fill them with music from another part' against the accepted case in intros.same-sound-world (a passage from elsewhere with melody, for a song whose rejected version had the voice over percussion alone): a reader cannot tell which wins. what-to-build-it-from's 'drums plus a restrained melody' adds to it. | 'when' says the verse is 'sung over drums' (may include music) while 'do' is about drums alone; DJAI-515 (checklist) says an opening with no bar of drums plus melody gives way to one that has both, and same-sound-world says take a passage with the verse's instruments. |
| intros.own-phrase-line | The case 'Accepted with the bar kept': 508 says 37b/38b are better (preferred); acceptance of this fix is in DJAI-509 (songs 12, 15), which the source does not name. | 'on 5 and on 9' reads as requiring a change there even in a steady groove. 'any other voice goes' comes from DJAI-489, not cited. |
| intros.melody-leaves-room | 'the usual strength' is not defined here (DJAI-506: 60 percent of the excess, 5.4 dB at most). Same trigger as intros.full-melody-under-a-chorus with different exceptions. |  |
| intros.full-melody-under-a-chorus | 'unless ... the song going out is bare there' against DJAI-531 (must mix with a chorus of any song). Same trigger as intros.melody-leaves-room, which gives another exception (intro already thin). | 'unless the song going out is bare there' makes a property of the file depend on a neighbour that the request for the intro does not fix. |
| intros.what-to-build-it-from | 'else 8 real bars' is never reached when the song has any opening, and there is no branch for an opening from another sound world (see intros.same-sound-world). DJAI-486 also raises the nearly silent opening by at most 6 dB, which is left out. | 'unless' is empty although same-sound-world overrides the first option when the opening's last 8 bars are another sound world; drum-only bars: DJAI-515 rule (give way to drums plus melody) is not stated beside the first option. |
| intros.what-is-not-verse-one | 'unless ... in the song's lyrics as its first line' would keep called-out words or a tag that a lyric sheet prints, though row 489 moved the start past called-out words. |  |

## Passed

`intros.drum-break-is-not-a-hole`, `intros.melody-leaves-room`, `intros.eight-bars-then-voice`, `intros.every-song-gets-one`, `intros.what-to-build-it-from`, `intros.what-is-not-verse-one`, `intros.stray-hit-off-the-sixteenths`
