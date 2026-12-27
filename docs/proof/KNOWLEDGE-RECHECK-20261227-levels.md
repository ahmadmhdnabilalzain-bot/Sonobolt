# Knowledge re-check, topic levels, commit aa7547b

**NOT CLOSED.** 21 entries: 5 pass, 9 to correct, 4 unreadable, 3 unchanged since the last round and still open (see the 26ee913 batches).

Changed entries were read by two readers on this commit; a fault found by either one is listed.

## To correct

| id | verdict | reason | words in the entry | correction | second reader's correction |
|---|---|---|---|---|---|
| levels.one-published-level | NO LINK (partly) (one reader) | Level, peak, one gain and the 3 dB rule match DJAI-496/499; the listening check is in neither row and there is no `own`. | Play it after another finished file at one volume setting: no reach for the volume knob. | listen_for: "Integrated loudness and true peak of the finished file meet the numbers." |  |
| levels.level-is-measured | NO LINK (partly) | Measuring instead of asking matches DJAI-499/536; the phone statements come from DJAI-495, which the source omits, and 499 says only that he cannot judge loudness by ear. | The owner listens on a phone and has said that loudness cannot be judged that way. / DJAI-499 and DJAI-536 | The owner has said that he cannot judge loudness by ear (DJAI-499), and an approval on his phone speaker is musical approval only (DJAI-495). / DJAI-495, DJAI-499 and DJAI-536 | source = "DJAI-495, DJAI-499 and DJAI-536"; listen_for: "Momentary and short-term loudness on both sides of the switch are within the window."; own = "The measurement check." |
| levels.intro-step-size | NO LINK (partly) (one reader) | DJAI-469 gives 0 to 3 dB under, bass included, but nothing about a lifting arrangement; broadcast figures match our producer note. | , also when the arrangement lifts there / is already noticed | delete: , also when the arrangement lifts there; replace 'a step of 2 to 3 dB is already noticed' with 'a step up of 2 to 3 dB already leaves the comfort zone' |  |
| levels.step-below-notice | PARTLY | Audibility figures are on the page; not reworking for less, the hard-limit exception and the reason are ours and there is no own. | Do not rework a render for less. | Do not rework a render for less than about 1 dB. / add own: "Not reworking a render, the hard-limit exception, the reason and the blind switch." | add own = "Not reworking a render for less, the reason, the hard-limit exception and the blind switch." |
| levels.tone-step | PARTLY | Page gives spectrum comparison and the 3 to 4 dB few-bands warning (for a master EQ); that a tone change reads as a change of record is not on it or in own. | The limit of 3 to 4 dB and the order of steps. | Using this at the switch from intro to song, the order of steps and the reason. The page gives the 3 to 4 dB, for a master EQ. | own = "All of the advice for a switch inside one file; the article only says that a whole-mix tonal fix needing more than 3 to 4 dB a band points to faults on single channels." |
| levels.masking-pick-a-leader | PARTLY | Ranking, masking and cut-or-split EQ are on the page; not lowering the whole part, the headroom gain, use between two records and the drums exception are not, and there is no own. | A cut in the loser keeps headroom. | delete: A cut in the loser keeps headroom. / add own: "Using it between two records, not lowering the whole part, and the drums exception." | delete: A cut in the loser keeps headroom.; add own = "The drums-only exception, use on two records and the listening check." |
| levels.harsh-upper-mids | PARTLY (one reader) | Cut competitors in 2-5 kHz, ear sensitivity and transient tools are on the page; the listening check (loud comfort, consonants) is not and there is no `own`. | listen_for without own | add own = "The listening check." |  |
| levels.thin-the-melody-part-way | NO LINK (partly) (one reader) | Matches DJAI-505/506/531/533 (60 percent, per song, never removed); the telephone check is in none of them and there is no `own`. | and the intro does not sound like a call on a telephone | add own = "The listening check." |  |
| levels.measure-after-encoding | PARTLY | Page says inter-sample peaks arise in MP3 conversion; headroom beforehand, measuring the decoded file and encoding once are not on it and there is no own. | no own field; basis practice | add own: "Headroom before encoding, measuring the decoded MP3 and encoding once from the lossless master." / basis: vendor / delete: (search extract) | because: "Inter-sample peaks cause clipping in MP3 conversion too."; own = "Headroom before encoding, measuring the decoded MP3 again, loudness and encoding once from the master."; basis = "vendor"; delete: (search extract) |

## Without a readable source

| id | host | hangs | suggested action |
|---|---|---|---|
| levels.streaming-targets-differ | support.spotify.com, productionadvice.co.uk | no | remove, or keep only the -14 and -1 dBTP figures sourced to DJAI-496 and drop the other numbers |
| levels.limit-only-what-is-needed | www.colorado.edu | no | remove, or re-source to DJAI-496 (limiter at most 3 dB, basis owner) and drop the study claim |
| levels.limiter-timing | www.fabfilter.com | no | remove, or mark as our own reasoning |
| levels.old-keeps-its-dynamics | www.izotope.com | no | remove the link and mark as our own reasoning under DJAI-496, or remove the entry |

## Unchanged, still open

`levels.boxy-or-honky` (PARTLY), `levels.mono-the-bottom` (PARTLY), `levels.phone-hears-the-mids` (PARTLY)

## Internal problems still open

| id | one reader | other reader |
|---|---|---|
| levels.one-published-level | A listening check on a level matter sits against level-is-measured (do not judge level by ear). |  |
| levels.level-is-measured | listen_for is not a listening cue (loudness agreeing with the measured verdict is circular). 'Listening model' is named where DJAI-536 names the DJ agent with reviewer and checks. | `unless` sends tone and masking to a listening model; `listen_for` is a measurement phrased circularly ('agree with the measured verdict'). |
| levels.intro-step-size | 'also when the arrangement lifts there' is in no row; it follows only from DJAI-469 having no exception. | The note says 2 to 3 dB is enough to leave the comfort zone, not merely to be noticed (step-below-notice puts notice at about 1 dB). |
| levels.step-below-notice | 'Do not rework a render for less' does not say less than what (1 dB or 2 to 3 dB). |  |
| levels.tone-step | own calls the 3 to 4 dB limit ours although the page states it. |  |
| levels.masking-pick-a-leader | Allows a small lift of the leader while levels.dj-headroom says cut a band instead of boosting another. |  |
| levels.thin-the-melody-part-way | 'only part of the way down to the known intros' reads as a ceiling, while intros.full-melody-under-a-chorus allows as much as needed. The 5.4 dB maximum of DJAI-506 is left as 'a few dB'. | The 5.4 dB ceiling of DJAI-506 appears only as 'a few dB'. |
| levels.streaming-targets-differ | do gives no action ('know the references'); the when (-14 questioned) and the unless (standard delivery fixed at -14) overlap; listen_for is garbled; a source URL sits inside do. | 'Know the references' orders nothing: it does not say whether a client's own level may replace -14, which DJAI-496 fixes for every song. |
| levels.dj-headroom | 'The overlap is no louder than the louder record alone' cannot be met by two full records summed without lowering them; the entry does not say what to lower. |  |
| levels.limit-only-what-is-needed | 'Stop where the limiting is heard' lets the agent stop short of -14 although DJAI-496 allows up to 3 dB and every song is levelled; hearing also decides against level-is-measured. |  |
| levels.mp3-damage | The unless line is a remark, not a condition. |  |
| levels.old-next-to-modern-tone | Moving two records toward each other with EQ is not squared with groove.leave-the-body-alone (only tempo, level and the join change). | '(search extract)' is out of date, the paper opens. |

## Passed

`levels.mud-low-mids`, `levels.width-must-survive-mono`, `levels.dj-headroom`, `levels.mp3-damage`, `levels.old-next-to-modern-tone`
