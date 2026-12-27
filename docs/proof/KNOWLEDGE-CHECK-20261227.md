# Second reader check of the knowledge pool, 27 December 2026

Checked: the 351 entries and 41 worked examples at commit `a993e1d`. The second reader judged and edited nothing in the pool. Scope: DJAI-545, DJAI-549.

## Result

**The pool is not proven.** 177 of the 255 linked entries could not be read, and a NOT READABLE never counts as a pass (DJAI-549). Only 15 entries were confirmed in full on their source.

| Verdict | Entries |
|---|---|
| SUPPORTED | 15 |
| PARTLY | 57 |
| NOT SUPPORTED | 4 |
| WRONG | 2 |
| NOT READABLE | 177 |
| NO LINK | 96 |
| total | 351 |

The 96 NO LINK entries against their ledger rows or documents: matches 50, partly 38, differs 4, not found 4.
Worked examples: OK 4, FAULT 10, DOUBT 27.

## Method and limits

- Seven Sonnet readers, one per group of topic files and one for the examples. Each linked page was opened where the network allowed it.
- NOT READABLE means the session's network settings or the site refused the page. Nothing was fetched from a copy, mirror or archive. Some reasons note what a web search extract said; that is a hint and changes no verdict. A few blocked hosts were asked for more than one of their pages in one batch.
- Verdicts are a reader's judgement of the text, not a measurement. Measured numbers were compared with the named documents, not measured again.
- Internal problems and basis remarks are the readers' findings; only those in the spot check and the fault list were checked a second time.

## Spot check of the readers

35 verdicts (10 %, random within each group, seed 20261227) were checked again against the page, document or ledger. **2 disagreements (5.7 %)**: `songs.no-voice` PARTLY changed to WRONG, `sets.when-to-peak` SUPPORTED changed to PARTLY. 14 of the 35 were NOT READABLE, where there is little to disagree about; on the other 21 the rate is 2 in 21 (about 10 %). Both changes are in the table. 35 is a small sample: expect further errors of about this order in the verdicts not rechecked. Every WRONG and NOT SUPPORTED entry and four NO LINK "differs" entries were also checked a second time.

## Faults

| id | verdict | reason | link |
|---|---|---|---|
| scratching.off-until-approved | NO LINK (differs) | The ban matches DJAI-438/501, but the condition that lifts it does not: DJAI-501 says until its own tests pass and DJAI-352 forbids any step waiting on the owner's ear; DJAI-155 says nothing about switching off. | DJAI-438, DJAI-155 and DJAI-501 |
| showcase.three-genres-with-a-reason | NOT SUPPORTED | The page is about genre-fluid sets (energy, mood, elements tags); it gives no rule that each crossing needs an audible reason, no link to originality scoring, and not the list of reasons. | <https://www.digitaldjtips.com/how-to-be-a-genre-fluid-dj/> |
| showcase.juggle-as-music | NO LINK (not found) | The scratch doc has nothing on juggle structure, 16-32 bars, block sizes or break choice; it only says juggling is not built. Entry calls lengths its own. | docs/SCRATCH-KNOWLEDGE.md |
| sets.odd-metre-corner | NO LINK (not found) | PRODUCER-KNOWLEDGE section 5 is about groove and grid and says nothing about metre; the entry is own arithmetic. | docs/PRODUCER-KNOWLEDGE.md (section 5) |
| songs.no-voice | WRONG (partly) | The cited page shows instrumentals side by side (a couple, a vocal, a couple more), against 'not beside another instrumental'; the ledger rows do not carry that order rule either (DJAI-144 judged one generated bridge). Changed from PARTLY by the second reader's check. | <https://www.digitaldjtips.com/how-to-choose-tracks-ferry-corsten/> |
| transitions.loop-to-make-room | NOT SUPPORTED | The cited page says nothing at all about looping; loop lengths and exit on a phrase line have no support there | <https://www.digitaldjtips.com/the-only-five-dj-transitions-youll-ever-need/> |
| intros.drum-break-is-not-a-hole | NO LINK (not found) | DJAI-511 only says one song was not fine and the cause was being sought; it holds no rule about leaving drum bars bare | DJAI-511 |
| vocals.stretched-line-moves-the-cut | NO LINK (not found) | The named study holds nothing on melisma, held words past the bar line, or Gulf/Arabic timing; only a general phrase-end cut suggestion. | docs/TRANSITION-STUDY.md |
| vocals.shouts-and-ad-libs | NO LINK (differs) | DJAI-489 removes any voice in the opening that is not verse 1; the entry keeps a signature shout in intro bars. DJAI-155 says ignore MC shouts totally. | DJAI-155 and DJAI-489 |
| effects.end-on-the-one | NO LINK (differs) | DJAI-058 says any transition effect takes the last half bar or one bar and never passes the boundary; entry allows two bars and adds an impact/downlifter ring-over exception the row does not have; the 2 to 4 bar DJ-tail remark has no source. | DJAI-058 |
| effects.tune-the-pitched | NO LINK (differs) | DJAI-287 says tune to the tonic or fifth, and to the bass note when the key is unsure; the entry's unless says to drop to an unpitched effect when unsure. No third and small glide are not in the row (marked as own reasoning). | DJAI-287 |
| groove.no-drums-do-not-beatmatch | NOT SUPPORTED | Page is about tracks with short intros/outros: loop, quick cut, drumless melodic blend, effects. It does not address free time or forcing a grid, and its blend case overlaps two drumless parts. | <https://djtechtools.com/2017/09/11/mixing-songs-dont-dj-intro-4-common-techniques/> |
| harmony.align-chord-cycle | NOT SUPPORTED | Page says nothing about timing a loop's chord cycle to the switch or using whole cycles; it suggests a one-count loop on a single chord. | <https://djtechtools.com/2013/12/20/advanced-key-mixing-techniques-for-djs/> |
| harmony.shift-limit | WRONG | Page allows shifting up to two semitones and warns that some well-known vocals then sound off; the one-semitone stop is the engine constant (reason/rules.py), not the page. Backing-over-voice and the artefacts are not there either. | <https://www.digitaldjtips.com/the-ultimate-guide-to-keymixing-for-djs/> |

## Conflicts that would change a decision

1. Shouts in intro bars: `vocals.shouts-and-ad-libs` and `phrasing.donor-without-voice` keep a signature shout; `vocals.no-leftover-voice-in-intro`, `intros.what-is-not-verse-one` and DJAI-489 remove it.
2. Bare silence: `showcase.silence-is-a-tool` reaches customer mixes (its limit does not start with "Closed") against DJAI-405; `phrasing.gap-before-the-entry` has no such limit either.
3. Craft that reaches customer mixes although DJAI-521 allows only the regular transition: `showcase.three-genres-with-a-reason`, `transitions.cut-on-the-one`, `transitions.drop-on-the-four`, `genres.drop-on-the-one`, `genres.hiphop-rnb-short-overlap`, `genres.disco-song-form`, `groove.six-eight-and-waltz-do-not-blend`, `groove.kick-out-before-the-drop`.
4. The song's own opening dropped against DJAI-481: `genres.dabke-opening`, `genres.mawwal-opening`, `intros.same-sound-world`.
5. Tempo limits: `transitions.big-gap-breath` (over 8 %) and `transitions.meet-in-the-middle` (up to 10 BPM) give opposite advice near 90 BPM; `sets.anchor-tempos` allows jumps over 10 BPM with no limit.
6. `transitions.long-blend-room` and `genres.house-techno-long-blend` say 16 bars or more although their limits say 8.
7. `effects.brake-and-tape-stop` bars tape stop in intros; DJAI-378 and DJAI-396 list it there.
8. Riser length: `effects.end-on-the-one`, `effects.riser-length` and DJAI-396 give 2, 3 and 4 bars as the longest.
9. `scratching.off-until-approved` waits for the owner's ear, which DJAI-352 forbids.
10. `levels.tone-step` would undo the intro melody thinning of DJAI-505 and DJAI-506.

## Worked examples

| id | result | reason | link |
|---|---|---|---|
| intro.other-world | FAULT | basis owner but both named entries are judgement; DJAI-515 is one song's acceptance, not a rule; levels.tone-step's EQ cure is not among the options. | DJAI-515 |
| intro.only-dull | FAULT | Named source (PRODUCER-KNOWLEDGE section 6, instrumental density) does not hold the pick to keep a plain intro. | docs/PRODUCER-KNOWLEDGE.md (section 6) |
| mix.still-singing | FAULT | basis owner with no owner entry (practice, judgement, measured); DJAI-004 bans overlapping vocals and says nothing on moving the hand-over for a cut word. | DJAI-004 |
| mix.nobody-sings | FAULT | Picks short_blend against DJAI-521/transitions.regular-first (regular only at first); entry says move the hand-over first, short join second; DJAI-144's random join was a bridge, and 'four bars are enough' is not the owner's. | DJAI-144 |
| mix.keys-rub | FAULT | changes_if sends long sung notes a semitone apart to short_blend, but harmony.short-hides-clash says a short overlap still exposes exactly that; also against DJAI-521. | DJAI-113 |
| mix.dirty-loop | FAULT | fits bed_coupling [0.3, 1] misses negative coupling, which the code counts by absolute value (intro.py cites -0.40 as the rejected case); changes_if fade-over also against DJAI-521. | DJAI-144 |
| mix.half-time | FAULT | fits has no gap_bpm limit, so a half/double pair still more than 10 BPM apart is told to play the regular blend (breaks the 10 BPM limit); wide-gap examples do not exclude it. | DJAI-076 |
| set.few-songs | FAULT | Named source docs/DJ-BRAIN.md says nothing about 2-4 songs or a straight climb; pick only follows from the two entries. | docs/DJ-BRAIN.md |
| set.several-dances | FAULT | Named source docs/DJ-BRAIN.md says nothing about dances or runs; fits also omits salsa, bachata, merengue, reggaeton tags that 'latin' is meant to cover. | docs/DJ-BRAIN.md |
| showcase.which-juggle | FAULT | Named source docs/SCRATCH-KNOWLEDGE.md does not hold the theme/loop/doubles/breakdown/return order or the changes_if. | docs/SCRATCH-KNOWLEDGE.md |
| intro.no-drums-no-kick | DOUBT | Situation blames the bass for the hidden kick, but DJAI-528 measured the low end equal and only the attack weaker; pick itself follows the entry. | DJAI-528 |
| intro.phrase-cut | DOUBT | basis owner is above supporting entries harmony.align-chord-cycle and phrasing.loop-a-whole-musical-unit (judgement); DJAI-507 and the pick hold. | DJAI-507 |
| intro.short-opening-doubled | DOUBT | basis owner above judgement/practice entries; fits also takes 3- and 7-bar openings where DJAI-507 keeps the phrase bar (intros.own-phrase-line not named). | DJAI-532 |
| intro.voice-left-over | DOUBT | basis owner is above supporting entry vocals.pickup-and-breath-stay (judgement); pick matches the engine's clean_vocal and DJAI-489. | DJAI-489 |
| intro.too-full | DOUBT | Pick 'thin the melody more' is not an engine action (decide.DOES has none), so the agent cannot carry it out; entries and DJAI-531/533 hold. | DJAI-531 and DJAI-533 |
| intro.too-empty-with-drums | DOUBT | Source page not readable (www.djsinreno.com; search extract silent); basis practice above intros.drum-break-is-not-a-hole (judgement). | https://www.djsinreno.com/blog/how-to-make-8-bar-dj-intro-edits |
| mix.plain-pair | DOUBT | basis owner is above supporting entry transitions.doing-nothing (practice); DJAI-521 and the pick hold. | DJAI-521 |
| mix.wide-gap-no-line | DOUBT | changes_if is unreadable and names no other pick; basis owner above transitions.echo-out (practice); DJAI-304 holds. | DJAI-304 |
| mix.quiet-arrival | DOUBT | effects.riser-must-pay-off says no build into a quieter section, yet the example keeps a riser; PRODUCER-KNOWLEDGE section 12 gives level steps, not this pick. | docs/PRODUCER-KNOWLEDGE.md (section 12) |
| mix.other-metre | DOUBT | Source not readable (djcoursesonline.com; search extract has a one-beat loop, silent on cut on the 1); changes_if short overlap is refused by rule different_meters. | https://djcoursesonline.com/dj-blog/2022/9/16/djing-odd-time-signatures |
| mix.grid-unsure | DOUBT | basis measured is above both named entries (judgement, practice), though PRODUCER-KNOWLEDGE section 11 holds the measured figure; 'checked beat 1' is assumed on an untrusted grid. | docs/PRODUCER-KNOWLEDGE.md (section 11) |
| set.calm-after-peak | DOUBT | Options omit the entries' other cure (one or two middle songs between); basis owner above measured/practice supporting entries; DJAI-071 holds the fault, not the move. | DJAI-071 |
| set.same-singer | DOUBT | Source not readable (radioinsight.com; search extract: minutes of artist separation on radio, silent on two songs); follows sets.same-singer-apart. | https://radioinsight.com/blogs/243230/about-artist-separation-again/ (search extract) |
| set.two-tempo-groups | DOUBT | Named sets.hide-the-tempo-journey says in 'unless' it does not hold for groups no small step connects; basis measured above it; pick follows sets.tempo-islands. | docs/TRANSITION-STUDY.md (section 5) |
| set.peaks-in-a-row | DOUBT | fits takes 8-9 songs although sets.waves-in-a-long-set excludes under about ten; the source page speaks of 15-30 minute lulls for drinks, not one song between three. | https://djtechtools.com/2010/07/25/the-time-line-of-a-dance-floor/ (search extract) |
| set.clash-against-climb | DOUBT | basis owner is above supporting entry harmony.fine-tuning (measured); pick follows sets.worst-join-decides. | DJAI-059 |
| set.beatless-start | DOUBT | Source not readable (www.redbullmusicacademy.com; search extract silent on the warm-up passage). | https://www.redbullmusicacademy.com/lectures/laurent-garnier-lecture/ (search extract) |
| set.weak-end | DOUBT | basis owner is above supporting entry sets.known-songs-hold-the-weak-places (measured); DJAI-059 holds the pick. | DJAI-059 |
| set.everything-mixed | DOUBT | 'Plain starts on the 1' has no limit for gaps over 10 BPM, where DJAI-304/sets.every-song-plays want an effect; the source page holds order-first, not energy/element (that is the bridge entry's page). | https://www.digitaldjtips.com/mix-multi-genre-party-set/ |
| set.one-fits-nowhere | DOUBT | basis owner above judgement entries odd-one-out and extremes-first, on which 'opening first' rests; the owner entry says first, last or beside the gap. | DJAI-079 and DJAI-349 |
| set.a-correct-order-without-a-moment | DOUBT | Named source (Angelo/JFB page) holds surprising ideas in a routine, not placing an unexpected song after the surest one; that rests on sets.one-surprise-on-safe-ground. | https://www.digitaldjtips.com/5-tips-for-building-a-winning-dj-routine-from-dmc-champs-dj-angelo-jfb/ |
| showcase.shared-word | DOUBT | Source not readable (musicbydjnelson.wordpress.com; search extract silent on it); basis practice above transitions.wordplay (judgement). | https://musicbydjnelson.wordpress.com/2018/08/01/wordplay-transitions/ (search extract) |
| showcase.melody-from-notes | DOUBT | Named entries clash on length (showcase.tone-play-how 2-4 bars, transitions.tone-play 2 bars or less); the source page gives no bar count. | https://djtechtools.com/2015/02/19/four-color-zack-interview-red-bull-thre3style-world-champion-judge/ (search extract) |
| showcase.hard-or-safe | DOUBT | The eight-of-ten threshold is in no entry, and fits includes exactly 0.8 although the situation says fewer; source not readable (djlifemag.com; search extract silent). | https://djlifemag.com/2024/10/dj-knockers-my-dmc-journey-interview/ (search extract) |
| showcase.three-genres | DOUBT | basis practice above showcase.three-genres-with-a-reason (judgement); point shares unverified: redbull.com page is an empty script shell, search extract silent. | https://www.redbull.com/mea-en/events/red-bull-3style-lebanon-finals/red-bull-3style-lebanon---international-champions (search extract) |
| showcase.mashup-reveal | DOUBT | Page holds the pick, but fits has no tempo condition although vocals.voice-over-instrumental-fit needs about 5 BPM. | https://virtualdj.com/articles/how-to-create-live-mashups-that-hit-hard |
| showcase.peak-too-early | DOUBT | Page describes waves and avoiding an early peak, not this remedy; 'one or two' songs can break the one-song rest limit of sets.waves-in-a-long-set. | https://www.digitaldjtips.com/why-djing-is-like-sex-or-when-to-play-your-best-tunes/ |
| mix.wide-gap-with-a-line | OK | Numbers match TRANSITION-STUDY section 5 (13 and 11 of 14, gaps over 8 percent); entries and fits agree. | docs/TRANSITION-STUDY.md (section 5) |
| set.goes-nowhere | OK | DJAI-072 allows a tempo step down to keep energy rising; both entries are owner and agree. | DJAI-072 |
| set.all-the-same-pace | OK | Follows sets.all-alike; page holds density as energy. Note: sets.anchor-tempos is excluded by its own 'unless' here. | https://www.digitaldjtips.com/energy-vs-tempo/ |
| showcase.fifteen-minutes-flat-out | OK | Page read: recharge the listener at about minute 10 of 15; entries agree. | https://djtechtools.com/2015/02/19/four-color-zack-interview-red-bull-thre3style-world-champion-judge/ (search extract) |

The strict rule that an example's basis is no higher than its weakest entry causes several of the DOUBT results where the pick itself holds. `mix.half-time`: the rule engine still refuses a blend over 10 BPM apart; the fault is in the example's conditions.

## One source carrying too much

digitaldjtips.com is named by 51 of 351 entries (15%; 20% of the linked ones). Next: soundonsound.com 37, djtechtools.com 15. These entries of that site decide something (a number, a ban, a must) on one source, so a second independent source is missing:

`effects.roll-short-then-release`, `effects.one-gesture-or-none`, `genres.drop-on-the-one`, `genres.live-drummer-drift`, `groove.acapella-takes-the-songs-grid`, `harmony.drums-have-no-key`, `harmony.compatible-moves`, `harmony.shift-limit`, `phrasing.fill-from-the-song`, `scratching.cue-drumming`, `sets.styles-in-short-runs`, `sets.mixed-list-order-first`, `sets.bridge-by-energy-and-element`, `sets.anchor-tempos`, `sets.all-alike`, `sets.sure-and-new`, `sets.warm-up`, `sets.when-to-peak`, `showcase.one-world`, `showcase.silence-is-a-tool`, `showcase.three-genres-with-a-reason`, `showcase.quick-mix`, `transitions.bass-swap-eight`, `transitions.echo-out`, `transitions.loop-to-make-room`, `transitions.tempo-step`, `transitions.drop-on-the-four`, `transitions.acapella-bridge` (28 entries).

## Basis stated higher than the source deserves

| id | basis | remark |
|---|---|---|
| scratching.leave-it-out | practice | vendor blog carries 'teachers and working DJs agree'; not verifiable here |
| scratching.baby-rub | measured | 'measured' too high: shape is a modelling choice from a figure reading; the doc's table marks it chosen |
| scratching.crab | practice | an encyclopedia page is weak ground for 'practice' |
| scratching.forward-drop | measured | 'measured' rests on one DJ's 12 bars |
| scratching.drag-scribble | measured | 'measured' covers only the single scribble trace; the drag recipe is chosen |
| scratching.velocity-is-the-sound | measured | 'measured' rests on one external record of unstated method plus own derivation not listened to |
| scratching.sample-choice | measured | 'measured' too high: most of the do is called own reasoning |
| scratching.hit-or-word | practice | move split is derived, not practice |
| scratching.into-the-transition | practice | vendor blog |
| showcase.wordplay-kinds | practice | a personal blog and an app vendor's blog |
| showcase.quick-mix | practice | a glossary of unmeasured conventions for the numbers |
| showcase.live-remix | practice | one source is a software vendor's article |
| sets.rise-with-short-dips | owner | The one-versus-two-song threshold is presented as owner rule; it is not in the rows. |
| sets.every-song-plays | owner | Where to put the hard song is not in any cited row. |
| sets.simple-set-first | owner | Part of "do" is not the owner word in the cited rows. |
| sets.tempo-islands | measured | "measured" covers the figures, not the instruction; the study also found drums pulled out at 13 of 14, which the entry omits. |
| sets.next-verse-holds-the-floor | measured | "measured" does not cover the instruction. |
| sets.hold-something-back | practice | Numbers carry basis practice but are our own. |
| sets.opening-song | practice | The readable source is about warming up for a headliner, not opening one set. |
| sets.known-songs-hold-the-weak-places | measured | "measured" covers the finding only; where to place such songs is own conclusion (said in the entry). |
| sets.same-singer-apart | practice | A radio programming column is not DJ practice for "two songs between". |
| sets.write-the-plan | owner | The written format is own design, not the owner word. |
| sets.one-level-at-a-time | measured | "measured" does not cover energy or the threshold. |
| sets.key-is-not-the-order | measured | "measured" does not cover energy; the key null result rests on one automatic key estimate. |
| floors.turkish-blocks | practice | One musician blog read only as a search extract. |
| floors.turkish-nine | practice | A genre catalogue page is not working-professional practice. |
| floors.latin-in-blocks | practice | Vendor and directory pages are weak for practice. |
| floors.egyptian-party | practice | A vendor offer page is weak for practice (the entry says offers, not studies). |
| songs.no-voice | owner | The ordering rule is stated as owner word; DJAI-144/471/478 do not say it. |
| transitions.filter-move | practice | practice rests on a vendor page |
| transitions.loop-to-make-room | judgement | judgement is honest in because, but the source link suggests support it does not give |
| transitions.slam-needs-setup | practice | practice rests on a vendor blog |
| transitions.set-arc | practice | practice rests on a vendor blog |
| transitions.wedding-moments | practice | practice rests on a wedding marketplace article read only as a search extract |
| transitions.gulf-arabic-bridge | practice | one training-school magazine piece |
| transitions.intro-under-a-voice | owner | owner is higher than earned: a general must built from a remark about one bridge (DJAI-055 does describe an instrumental intro against a vocal song, but is not cited) |
| transitions.place-before-technique | measured | measured holds for the numbers; one preprint on its own system |
| intros.drum-break-is-not-a-hole | judgement | judgement is fine, the cited id does not hold it |
| vocals.second-half-onset-is-pickup | owner | 'owner' is too high: the second-half threshold is the fix the engine team recorded under DJAI-054, not words of the owner (his words: song starts directly with vocals; 016: keep the pickup). |
| vocals.indian-late-start | measured | 'measured' covers the observation only; the do (no quantising, where to cut) is our inference. |
| vocals.singing-up-to-the-seam-is-normal | measured | 'measured' covers the shares; the do (keep singing to the seam) is an inference from signal rules nobody listened to. |
| vocals.thin-or-watery-stem | practice | Vendor blog as only source for 'practice' is weak. |
| vocals.throw-the-line-end | practice | Plug-in/training vendor blog as only source. |
| vocals.one-lead-at-a-time | practice | Software vendor article as only source for 'practice'. |
| phrasing.one-stays-with-the-groove | practice | A forum thread is weak support for 'practice'. |
| phrasing.do-not-over-vary | measured | 'measured' is too high for the do: the study tested added repetition in art music, not where to vary an intro loop, and was read via a blog. |
| phrasing.fill-from-the-song | practice | 'practice' is high for one how-to on prompting a chatbot, one sentence on the point. |
| phrasing.a-cappella-opening | practice | The do is a house rule presented as 'practice' with a page that does not say it. |
| effects.sound-part-of-the-record | owner | Basis owner covers the complaint only; the main instruction (build from the song) is judgement. |
| effects.tune-the-pitched | owner | The unsure-key instruction is presented under basis owner but says otherwise than the row. |
| effects.riser-must-pay-off | measured | Basis measured, but the instruction (accelerating level and brightness, peak at landing) is not what the study measured; the entry itself says risers were not isolated. |
| effects.match-the-era | practice | The ban on modern effects has no support visible in the extract. |
| effects.one-gesture-or-none | practice | 'Keep one' is the writer's judgement under basis practice. |
| effects.pick-by-song | owner | Owner basis over a mapping partly taken from a superseded row. |
| levels.streaming-targets-differ | standard | Basis standard: a streaming service's help page is not a published standard, the AES figures were read second-hand, and the entry itself says no standard covers DJ play. |
| levels.old-next-to-modern-tone | measured | Basis measured, but what to do with added parts is not a measurement; the numbers behind 'because' could not be checked. |
| listening.level-match-before-compare | standard | The recommendation governs lab tests of small impairments; 'turn the louder one down' for edits is application, not the standard. |
| listening.switch-fast-for-small-differences | standard | Standard for lab tests applied to everyday edit checks. |
| listening.test-the-hardest-place | standard | Basis standard, but joins, pre-switch bar and run-up are the writer's own application. |
| listening.in-a-transition | practice | A single small DJ-learning site under basis practice; weak. |
| listening.when-to-stop | practice | One opinion column under basis practice. |
| listening.maker-is-not-the-judge | measured | Basis measured rests on an unchecked figure from one study; DJAI-527 itself says the reviewer is still to be proven. |
| listening.the-usual-faults | practice | Basis practice from unread blog extracts; judgement fits. |
| listening.clean-is-not-enough | practice | The do (name the talked-about moment) is the writer's judgement under basis practice. |
| groove.one-stray-hit-is-heard | measured | Stated measured on a second-hand citation of another study. |
| groove.added-beat-takes-the-swing | practice | The matching advice is inference. |
| groove.borrow-the-songs-groove | standard | A software manual is not a published standard. |
| groove.warp-only-what-drifts | standard | A software manual is not a published standard. |
| groove.usual-tempo-move | measured | The 5 and 10 percent action lines are the doc's own rule of thumb; only the habit is measured. |
| groove.kick-out-before-the-drop | measured | Only frequency was measured; that the absence makes the return land is interpretation. |
| groove.fill-marks-the-section | practice | Vendor blog stated as practice. |
| groove.no-drums-do-not-beatmatch | practice | Practice claimed for a point the page does not make. |
| groove.six-eight-and-waltz-do-not-blend | practice | One DJ school blog. |
| groove.added-kick-is-heard | owner | The 150 Hz figure and the bass dip are not the owner's word. |
| groove.no-hole-in-the-bottom | measured | The 'one bar or less' rule is not measured. |
| genres.half-time-count | practice | Vendor blog stated as practice. |
| genres.trap-added-drums | practice | Vendor blog stated as practice. |
| genres.hiphop-rnb-short-overlap | practice | Vendor blog stated as practice. |
| genres.pop-voice-at-the-start | practice | Record pool's own blog (vendor). |
| genres.arabic-tempo-drift | practice | One DJ school blog. |
| genres.arabic-pitch | practice | One DJ school blog. |
| genres.arabic-rhythm-family | practice | Hobby/shop music site stated as practice. |
| genres.khaleeji-three-three-two | practice | Hobby/shop music site stated as practice. |
| genres.amapiano-timekeeper | practice | Two vendor/shop pages, one only a search extract. |
| genres.dancehall-rewind | practice | Vendor blog stated as practice. |
| genres.disco-song-form | practice | Vendor blog stated as practice. |
| genres.house-techno-long-blend | practice | Vendor blog stated as practice. |
| genres.edm-payoff | practice | Vendor blog stated as practice. |
| genres.drumless-or-ballad | owner | Owner basis covers an exception he did not give. |
| genres.afro-house-percussion | practice | Two teaching/vendor pages read only as extracts. |
| genres.house-to-amapiano | practice | Shop blogs read only as extracts. |
| harmony.align-chord-cycle | judgement | Honestly judgement, but the cited page does not support it. |
| harmony.key-lift | practice | Vendor blog stated as practice. |
| harmony.bass-note-against-chord | judgement | Honestly judgement; the named doc does not hold the rule. |
| harmony.low-register-roughness | measured | Stated measured, but the advice is inference; the doc says the study supports mechanism only. |
| harmony.clash-by-ear | practice | Vendor blog stated as practice. |
| harmony.vocals-and-rap | practice | Vendor blog stated as practice. |
| harmony.shift-small | measured | Stated measured, but the advice is inference from a habit count. |
| harmony.shift-limit | practice | Practice claimed for a house/engine limit. |
| harmony.fine-tuning | measured | Stated measured; the 25 cent line is own and unheard. |
| harmony.maqam-no-wheel | practice | An encyclopedia page is not DJ practice. |
| harmony.maqam-join | practice | One DJ school blog. |

## Internal problems, by entry

| id | problem |
|---|---|
| scratching.baby-rub | 'back to the same place' every cycle pulls against vary-the-strokes and the doc's finding that real strokes rarely return; doc section 9 also finds open-fader baby at 16ths busier than any measured routine (13 vs 3.8-10.9 strokes/s by detector). |
| scratching.chirp | hit-or-word gives chirp to drum hits while this entry's unless excludes a hit with no body. |
| scratching.transform | 'tap ... at each 16th (a 32nd is our choice)' is ambiguous: a reader cannot tell whether 32nd is the tap length or an alternative tap rate. |
| scratching.stab | 'open only while the record moves at steady speed' does not fit the reach-shaped stroke of baby-rub; 2x speed is an unmarked chosen value. |
| scratching.phrase-lengths | Offers 2 and 4 bar passages at a join against the owner's 1.5-2 s (limit explains); ends 'on the one' where short-build ends just before the 1. |
| scratching.sample-choice | Allows a sound from the outgoing song while the owner entry sound-from-the-next-song says the coming one; 'avoid low material' clashes with the owner's kick (DJAI-282) and that entry's kick; neither is explained by the limit. |
| scratching.hit-or-word | Gives chirp to hits while the chirp entry excludes a hit with no body. |
| scratching.level | 'never above the beat' leaves out that DJAI-254 (owner notes) asked 1-2 dB above the outgoing song; DJAI-287's later choice of equal level supports the entry but the clash is not stated. |
| scratching.into-the-transition | 'one or two beats' differs from the owner's 1.5-2 s, and 'or the outgoing last word' from sound-from-the-next-song; limit does not explain either. |
| scratching.fader-curve | Symptom 'clicks' elsewhere means a file glitch; here 'clicks disappear' means fader articulations. |
| scratching.off-until-approved | 'approved by ear' and 'offered to him' contradict DJAI-352. |
| scratching.short-build-into-the-one | DJAI-397 (later, planned, then off via 438) describes a full-bar pattern, longer than 2 s below 120 BPM; no pointer to 438/off-until-approved. |
| scratching.sound-from-the-next-song | The synthetic-vowel white-noise case comes from DJAI-257, which is not cited; 'none found then no scratch' is not in the cited rows (v7 used a synthesized clean kick instead). Clashes with sample-choice (see there). |
| scratching.where-it-fits | A house entry that answers 'Yes' with no limit is served to customer-mix decisions beside off-until-approved (never); nothing here says which wins, and a Clean/Purist mix is not excluded. |
| scratching.cue-drumming | With the deck playing, pads do not gate, so 'sound only while held' fails in the case the entry does not exclude. |
| scratching.jog-or-vinyl | Cites the 0.7 s start from rest next to the release of a record; a released record on a slipmat is near speed quickly (doc), so an agent may ramp far too long. |
| showcase.silence-is-a-tool | Orders an empty beat or bar in stage 'mix'; its limit does not begin with 'Closed', so customer-mix lookups serve it, against DJAI-405 and effects.toml's ban on bare silence. |
| showcase.three-genres-with-a-reason | No limit: served to customer-mix decisions with voice-over-beat, half/double time and sample crossings although DJAI-521 allows only the regular transition. |
| showcase.tone-play-how | Source pages say 'search extract' although both open. |
| showcase.juggle-strobe | The unless (no sung lines) contradicts the cited Attack page. |
| sets.rise-with-short-dips | Threshold "one song fine, two or more not" is not in DJAI-072/056; the code weights decline runs rather than banning two. |
| sets.ten-bpm-neighbours | "unless" names only half/double time, while only listen_for allows a wider gap when no order avoids it; the two read differently. |
| sets.every-song-plays | "cross to it with an effect" sits against sets.simple-set-first (same regular transition at every join); DJAI-304 allows an effect only as the way across a large tempo gap. |
| sets.two-minutes-a-song | "reported, not trimmed" does not say whether the song plays over 2 minutes or is left out; sets.every-song-plays says it stays out. The owner question on this is still listed as open in the 27 Dec handover. |
| sets.simple-set-first | Contradicts without a limit: sets.mixed-list-order-first, sets.odd-one-out, floors.salsa-is-cut-not-blended, floors.turkish-nine (other join types), sets.every-song-plays (effect). |
| sets.extremes-first | Putting the difficult songs at the edges conflicts with sets.opening-song (not odd-metre, not the biggest) and the owner rule that the strongest is last (DJAI-059); no precedence stated. |
| sets.next-verse-holds-the-floor | "prefer a verse with full drums and bass" pulls against finding 3 of the cited section (incoming bass down at many joins). |
| sets.three-three-two-bridge | Says the low drum falls in the same three places, yet common dembow styles have a straight kick with the 3+3+2 elsewhere, so the "straight four" unless could rule out the very pairs named. |
| sets.odd-metre-corner | The named source document does not hold the rule. |
| sets.waves-in-a-long-set | The count of 2 to 4 is moved from long lulls to single-song rests (the limit). "when" includes three loud songs in a row while "unless" excludes sets under ten songs. |
| sets.story-in-three-parts | 1.9 is on a 1 to 10 scale and against picking by acoustic fit alone; the entry gives neither. |
| sets.key-is-not-the-order | "now and then change it on purpose" leans against the related-key preference in sets.weigh-tempo-energy-key (owner). |
| sets.mixed-list-order-first | Plain cuts and quick fades conflict with sets.simple-set-first and the 8-bar regular transition (DJAI-521); no limit says so. |
| sets.anchor-tempos | Moves between these anchors exceed the 10 BPM owner limit (DJAI-053) and no limit field says how (a tempo cut or effect). |
| sets.odd-one-out | Offers the opening or end to an odd song, against sets.opening-song (no odd-metre opener) and strongest-last (DJAI-059); "clean start instead of a blend" against sets.simple-set-first. |
| sets.sure-and-new | "peaks and troughs" has no limit pointing to the one-song dip rule. |
| sets.warm-up | The whole-night unless clause is not from this page. |
| floors.turkish-nine | "Count it 2+2+2+3" ignores the 3+2+2+2 variant; check the song. Clean start conflicts with sets.simple-set-first without a limit. |
| floors.salsa-is-cut-not-blended | "Do not lay a drum loop over the clave" and cut or echo joins collide with the required 8-bar intro over the outgoing song (DJAI-521, 413); no limit says which wins. The BPM ranges give no counting convention against the engine tempo. |
| songs.lyrics-name-the-sections | DJAI-483: the lookup service gives timed words without section names, so names come from repeats and music; "take the section from there" suggests otherwise. |
| songs.section-names-are-guesses | Those 50 are the exit chorus (46 of them the second); two of 52 had none. |
| songs.no-voice | Order ban on neighbouring instrumentals is derived from DJAI-144, which judged one generated bridge, not the sequence; the cited teacher places instrumentals together. A list with several instrumentals cannot obey it. |
| transitions.long-blend-room | do tells the agent to blend 16 bars and more, which DJAI-003 and the entry's own limit forbid; 'shorten to 8' treats the house maximum as a reduction |
| transitions.cut-on-the-one | No limit although DJAI-521 allows only the regular transition in the first mixes |
| transitions.echo-out | listen_for calls a wash on the new beat 1 a fault; that follows DJAI-058, not the cited page |
| transitions.drop-swap | Omits that the stem-based drop-swap label was never tested against known truth (section 2) |
| transitions.half-double-time | when says 'close to' half or double but because says no stretch is needed; DJAI-073 10 BPM limit in the fast frame and same-metre condition are missing |
| transitions.big-gap-breath | Threshold 8 percent clashes with house 10 BPM (meet-in-the-middle, DJAI-053): at about 90 BPM an 8 to 10 BPM gap gets 'let the beat go' here and 'blend at the middle tempo' there; also has no transition effect, which DJAI-304 and big-gap-effect ask for |
| transitions.regular-first | The case quote comes from DJAI-052, not in the source list; the engine's low-pass on the last 2 bars (DJAI-501, mix.deck.REGULAR) is not mentioned |
| transitions.leave-in-chorus-two | unless requires a verse and a chorus, while djedit.chorus_two leaves in the last chorus found without that condition |
| transitions.big-gap-effect | 'Rejected twice' omits that DJAI-295 accepted bridge v1 in between (later superseded by 304) |
| transitions.intro-under-a-voice | 'move the hand-over to where the chorus still sings' conflicts with leave-in-chorus-two (overlap is that chorus's last bars and both end together) |
| transitions.tone-play | source still says (search extract) although the page opens |
| transitions.drop-on-the-four | No limit although DJAI-521 allows only the regular transition in the first mixes |
| intros.same-sound-world | Prefers a verse groove over an orchestral or film opening, against DJAI-481/484 (own opening never thrown away, last 8 kept) and what-to-build-it-from; only DJAI-487 narrows this, and only for a voiced scene |
| intros.own-phrase-line | Keeps a sung bar inside the 8 without saying what happens to the voice; what-to-build-it-from says no singing in the 8 bars |
| intros.melody-leaves-room | Omits from DJAI-505 that the melody is back at full level by the verse |
| intros.what-to-build-it-from | Tiers omit an instrumental passage from elsewhere in the song, the very fix accepted in DJAI-515 and advised by same-sound-world |
| intros.what-is-not-verse-one | 'cut nothing that is sung' can put singing in the 8 bars, which what-to-build-it-from forbids, with no precedence stated |
| vocals.stretched-line-moves-the-cut | Source field points to a document that does not support the entry; the 'because' itself says it is reasoning. |
| vocals.never-two-voices | Counts shouts as voices while DJAI-155 says to ignore MC shouts totally; unexplained whether that means never add them or never count them. |
| vocals.singing-up-to-the-seam-is-normal | The 'unless' is a study caveat, not a condition where the entry stops holding, so a reader gets no exception. |
| vocals.no-leftover-voice-in-intro | 'If a trace stays, use other bars' is in neither row and can clash with DJAI-481/484 (the intro is the song's own opening). |
| vocals.tail-before-next-voice | The unless lets an approved two-voice blend through, while vocals.never-two-voices has no exception and DJAI-004 says never; no statement of who approves. |
| vocals.shouts-and-ad-libs | Contradicts vocals.no-leftover-voice-in-intro (take out all singing that is not verse 1) and intros.what-is-not-verse-one (called-out words leave the 8 bars). A deciding agent gets keep and remove for the same bar. |
| phrasing.first-sound-is-not-bar-one | 'take the first real kick' has no guard for an off-beat first kick. |
| phrasing.donor-without-voice | The unless allows a signature chant in intro donor bars, against DJAI-489 and vocals.no-leftover-voice-in-intro; no limit states the house rule. |
| phrasing.search-the-whole-song | Sends the agent to borrow bars from anywhere in the song; later DJAI-481/484 say the 8 bars are built from the song's own opening with a beat added (borrowing drums only). No limit says so. |
| phrasing.loop-a-whole-musical-unit | Omits 012's first choice (a real stable 8 bars); the chord-cycle point rests on DJAI-479, which is not named. |
| phrasing.one-change-on-the-repeat | Says to change at each repeat for the whole pass; phrasing.do-not-over-vary says keep the core exact and vary only at phrase ends. Neither explains the other. |
| phrasing.do-not-over-vary | Pulls against phrasing.one-change-on-the-repeat. |
| phrasing.intro-order | Bars 1-4 content differs from DJAI-390/395 with no note; genre variants of DJAI-391 (bass from bar 1) are not reflected. |
| phrasing.gap-before-the-entry | No house limit: taking out kick or percussion for up to half a bar can leave bare silence in drum-only bars, which DJAI-405 and effects.mute-only-with-something-in-it forbid. |
| phrasing.a-cappella-opening | The unless reads as: for a little-known or free-time voice the do (put 8 bars in front) does not apply, which breaks the every-song-gets-8-bars rule (DJAI-481/484) that the do cites without naming. |
| phrasing.length-by-tempo-and-style | The do calls 4 bars 'common' below 90 BPM though the because says it is one pool's habit. |
| effects.end-on-the-one | Caps the lead-in at two bars while effects.riser-length (DJAI-467) allows a start at bar 6 (three bars) and DJAI-396 names a four-bar riser. The ring-over exception clashes with the limit of effects.impact-on-the-one. DJAI-378 lets a high-passed echo tail pass the downbeat; not mentioned. |
| effects.sound-part-of-the-record | Reads 'avoid noise beds' with no scope, while DJAI-377/396 specify a noise riser and effects.noise-sweep-not-stock shapes noise sweeps. |
| effects.tune-the-pitched | do offers the bass note, unless forbids guessing when the key is unsure: two answers for the same case. |
| effects.riser-length | effects.end-on-the-one caps the lead at two bars; a start at bar 6 is three. DJAI-396 (four-bar riser for fast, big-lift songs) is not reconciled. |
| effects.pumped-riser-and-pads | Ducks the riser from the kick; effects.keep-the-low-end-clean ducks the drum loop under the riser. No word on whether both apply. |
| effects.noise-sweep-not-stock | Auto-pan conflicts with effects.survive-the-phone (no panning for the gesture, mono phone). |
| effects.echo-out-on-a-phrase-end | This is an exit other than the regular transition, but the limit does not say it waits under DJAI-521, unlike brake and spinback. |
| effects.impact-on-the-one | Limit says no tail past the boundary; effects.end-on-the-one says an impact may ring after it. |
| effects.brake-and-tape-stop | Unless bars it from intros, but owner rows DJAI-378 and 396 list a 1 to 2 beat tape stop as an intro effect. 'Ends on or just before the next one' is narrower than the extract. |
| effects.spinback | DJAI-254 (owner's backspin notes: cut on beat 4, stop a 16th early, transition move 1 to 2 dB louder) differs from 'beat 1 or 3' and 'not louder'; not mentioned (entry is closed). |
| effects.match-the-era | 'Leave out synthetic risers' clashes with the riser on every join (DJAI-521) and the default sweep/riser (DJAI-408) for old or organic songs; no limit says which wins. |
| effects.one-gesture-or-none | 'Keep one that does it' conflicts with riser plus echo on every join (DJAI-521) and riser plus snare roll (DJAI-396); the limit mentions intros only. |
| effects.pick-by-song | 'One leading effect only' beside 'riser with a snare roll' and DJAI-521 riser plus echo; riser length here (four bars in 396) against effects.riser-length. |
| effects.keep-the-low-end-clean | 'Gone before the first hit' without the echo-tail exception; the impact exemption from the 120 Hz filter is unsourced. |
| levels.one-published-level | 'Gentle limiting' has a fixed owner-row number (limiter takes at most 3 dB, DJAI-496) that the entry does not state. |
| levels.level-is-measured | Unless says tone or masking can be put as a listening question without saying to whom; DJAI-536 forbids asking the owner. |
| levels.intro-step-size | Unless lets the intro sit further under the song when a lift is 'prepared', the very fault the owner rejected; no number bounds it. |
| levels.step-below-notice | 'Do not rework a render for less' could stop a sub-1 dB fix of a failed hard limit (true peak, the 3 dB intro window); no exception for limits. |
| levels.tone-step | 'Undo processing on the intro that the song does not have' would undo the owner's intro melody thinning (DJAI-505/506, up to 5.4 dB); no exception or limit. |
| levels.masking-pick-a-leader | do says do not boost the leader; because says a small cut plus a lift in the other can stand in for a deep cut. |
| levels.thin-the-melody-part-way | 'Choose the lighter of two strengths' as a general rule clashes with DJAI-531 (still too full) and 533 and with listening.every-song-its-own. |
| levels.width-must-survive-mono | DJAI-252 quotes the owner dismissing mono altogether; only the scratch case is limited here. |
| levels.dj-headroom | Unless covers any file whose delivery level is fixed, which is every delivered file here; unclear when the entry applies. |
| levels.limit-only-what-is-needed | Does not state the owner's 3 dB limiter maximum (DJAI-496); 'where the limiting is heard' could allow more. |
| levels.limiter-timing | do blames crackle on too short an attack or release; because calls short attack the cleaner setting. |
| listening.faults-then-taste | Unless allows loose timing as genre taste, while listening.every-song-its-own makes grid a limit no ear overrules. |
| listening.headphone-glitch-pass | The unless line is not a condition for skipping the check. |
| listening.mono-fold | No limit for DJAI-252 (owner: no mono check of widening, mono dismissed), which levels.width-must-survive-mono does carry. |
| listening.every-song-its-own | Citations pull both ways on whether one verdict becomes a rule; the reader is not told 533 wins. levels.thin-the-melody-part-way does make one comparison a general rule. |
| listening.clean-is-not-enough | 'Climb to the end' is one shape; the second page advises peaks and troughs. |
| groove.flam-window | Says nudge above 10 ms and calls 40 ms two hits, while the house timing tolerance is 50 ms (DJAI-445); a file the engine passes can be a double hit by this entry, and neither is explained. |
| groove.keep-the-songs-own-kick | The unless lets any intro take a library kick, which voids the do (no random kick). |
| groove.one-bass-swap-on-a-phrase | The 'any other blend' branch comes from DJAI-055, but DJAI-521 allows only the regular transition for now; the entry does not say the second branch is not in use. |
| groove.kick-out-before-the-drop | Conflicts with groove.no-hole-in-the-bottom (low end may drop for one bar at most) against kick-out-before-the-drop (1-3 bars) and build-then-bass-returns (no length); no limit says which wins. Also no limit although DJAI-521 allows only the regular transition. |
| groove.build-then-bass-returns | Conflicts with groove.no-hole-in-the-bottom (low end may drop for one bar at most) against kick-out-before-the-drop (1-3 bars) and build-then-bass-returns (no length); no limit says which wins. |
| groove.six-eight-and-waltz-do-not-blend | Tells the agent to use something other than the 8-bar regular transition while DJAI-521 allows only that; no limit field, so look_up serves it. |
| groove.leave-the-body-alone | 'Nothing else' ignores that the regular transition moves the bass and adds riser and echo over the body (DJAI-521). |
| groove.no-hole-in-the-bottom | Conflicts with groove.no-hole-in-the-bottom (low end may drop for one bar at most) against kick-out-before-the-drop (1-3 bars) and build-then-bass-returns (no length); no limit says which wins. |
| genres.hiphop-rnb-short-overlap | Tells the agent to use something other than the 8-bar regular transition while DJAI-521 allows only that; no limit field, so look_up serves it. |
| genres.drop-on-the-one | The unless excludes the pickup case that the do then handles. Tells the agent to use something other than the 8-bar regular transition while DJAI-521 allows only that; no limit field, so look_up serves it. |
| genres.arabic-pitch | Bans any key shift; harmony.maqam-pitch-processing allows a whole-recording shift if unavoidable. |
| genres.mawwal-opening | 'Leave it whole or leave it out' is two actions, and whole contradicts the limit for the intro; leaving it out sits against DJAI-481 (the song's opening is the intro material). |
| genres.dabke-opening | 'Drop the free solo whole' contradicts DJAI-481 (the song's own opening is never thrown away) and intros.toml's order starting from the song's own opening; no limit explains it. |
| genres.afrobeats-groove | 'Swing about 8 to 20 percent' uses a different scale from groove.added-beat-takes-the-swing, where 50 is straight; an agent cannot set it. |
| genres.disco-song-form | Tells the agent to use something other than the 8-bar regular transition while DJAI-521 allows only that; no limit field, so look_up serves it. |
| genres.house-techno-long-blend | The do says 16 bars or more and the limit says 8: two numbers for one action; the do should not be obeyed as written. |
| genres.drumless-or-ballad | That unless lets a drumless ballad go without a beat, against DJAI-481 and groove.added-kick-is-heard. |
| genres.house-to-amapiano | '8 to 10 BPM apart' does not follow from the stated ranges (4 to 18), and the unless (within 10 BPM) would cover the normal case. |
| harmony.shift-limit | Engine limit presented as craft; no limit field says so. |
| harmony.maqam-pitch-processing | Allows a whole-recording shift where genres.arabic-pitch forbids any. |

## Hosts to open

Proxy refusals, by NOT READABLE entries naming the host. These ten cover 91 of the 177: soundonsound.com 37, musicradar.com 9, en.wikipedia.org 8, dj.studio 6, speech.kth.se 6, mixgraph.io 6, native-instruments.com 6, izotope.com 6, blog.pioneerdj.com 6, lcme.uwl.ac.uk 4. The other hosts are named in the table.

## All entries

| id | verdict | reason | link |
|---|---|---|---|
| effects.end-on-the-one | NO LINK (differs) | DJAI-058 says any transition effect takes the last half bar or one bar and never passes the boundary; entry allows two bars and adds an impact/downlifter ring-over exception the row does not have; the 2 to 4 bar DJ-tail remark has no source. | DJAI-058 |
| effects.switch-needs-a-gesture | NO LINK (matches) | DJAI-408, 435 and 025 say this: audible effect at the switch, last bar wins over mud/loudness readings, effect cannot hide a failing dry join. | DJAI-408, DJAI-435 and DJAI-025 |
| effects.audible-but-under | NO LINK (partly) | DJAI-085 says under the music overall yet poking through in its band, phone included; the advice to change the sound before raising the level is not in the row (its status notes the engine raises it). | DJAI-085 |
| effects.vary-by-join | NO LINK (matches) | DJAI-090, 457 and the 521 riser-and-echo restriction agree with the entry. | DJAI-090 and DJAI-457 |
| effects.sound-part-of-the-record | NO LINK (matches) | DJAI-257 records the complaint (scratch too loud, noisy, popping, pasted on); building effects from the song is marked as the writer's own reasoning. | DJAI-257 |
| effects.tune-the-pitched | NO LINK (differs) | DJAI-287 says tune to the tonic or fifth, and to the bass note when the key is unsure; the entry's unless says to drop to an unpitched effect when unsure. No third and small glide are not in the row (marked as own reasoning). | DJAI-287 |
| effects.riser-length | NO LINK (partly) | DJAI-467 and 439 support bars 7 to 8, from bar 6 on some songs, ending at the switch; the unless clause (4 to 8 bar club builds, one or two beat quick risers) is in neither row. | DJAI-467 and DJAI-439 |
| effects.riser-must-pay-off | NOT READABLE | Host eprints.whiterose.ac.uk: Host blocked. Search extract agrees: 24 listeners, four dance excerpts with a break routine, stronger skin conductance at the drop; silent on the accelerating curve and on other tracks' devices. | <https://eprints.whiterose.ac.uk/145911/1/Solberg%26Dibben2019.pdf> |
| effects.pumped-riser-and-pads | NOT READABLE | Host www.mtosmt.org: Host blocked. Search extract shows the article treats sidechain pumping and perceived timing; silent on release tuning and the late-shift claim. | <https://www.mtosmt.org/issues/mto.20.26.2/mto.20.26.2.brovighanssen.html> |
| effects.noise-sweep-not-stock | NOT READABLE | Host musicradar.com: Host blocked. Search extract agrees: stock low-pass noise sweep, then pumping, auto-pan and long reverb. | <https://musicradar.com/tuition/tech/how-to-perfect-your-white-noise-sweeps-641615> |
| effects.filter-sweep-and-return | NOT READABLE | Host www.izotope.com: Host blocked. Search extract finds the article but is silent on high-pass moves and the return. | <https://www.izotope.com/en/learn/how-to-create-better-transitions-in-your-mix> |
| effects.filter-resonance | NOT READABLE | Host community.enginedj.com: Host blocked. Search extract partly agrees: thread on a high-pass coming in too strong, bass lift near the start, lower resonance advised; whistle claim not from this thread. | <https://community.enginedj.com/t/hpf-beginning-too-strong/24932> |
| effects.echo-time-by-tempo | NOT READABLE | Host www.prosoundweb.com: Host blocked. Search extract silent on the delay arithmetic and the 100 ms claim (the formula itself is correct arithmetic). | <https://www.prosoundweb.com/in-the-studio-timing-your-effects-to-the-song/> |
| effects.echo-out-on-a-phrase-end | NOT READABLE | Host www.mixgraph.io: Host blocked. Search extract agrees on a tempo-synced delay on the last beat and closing the channel; it brings the next record up over the decaying repeats; silent on phrase ends and when to use it. | <https://www.mixgraph.io/glossary/echo-out> |
| effects.keep-tails-darker-and-out-of-the-way | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract agrees on filtering the repeats (darker, less low end); silent on ending before the next phrase. | <https://www.soundonsound.com/techniques/six-practical-uses-delay> |
| effects.reverse-into-the-one | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract gives only the article's introduction; other guides describe the same reverse method. | <https://www.soundonsound.com/techniques/creating-reverse-reverb> |
| effects.impact-on-the-one | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract agrees on low, mid and top layering; silent on peak alignment and tail length. | <https://www.soundonsound.com/techniques/cubase-creating-risers-impacts> |
| effects.mute-only-with-something-in-it | NO LINK (matches) | DJAI-405 and 447 agree: no bare mute, mute only under a fill, 50 ms gap limit in our bars; the case matches the 0.4 s complaint. | DJAI-405 and DJAI-447 |
| effects.brake-and-tape-stop | NOT READABLE | Host www.bonedo.de: Host unreachable. Search extract (same article) agrees on the last bar of a phrase; it lets the brake stop on beat 4 or half to one beat later; silent on the stutter/power-cut lengths. | <http://www.bonedo.de/artikel/spinbacks-und-brake-effekte-im-dj-mix-richtig-einsetzen/> |
| effects.spinback | NOT READABLE | Host www.mixgraph.io, www.bonedo.de: Both hosts blocked. Search extracts agree: ends a track, last bar, beat 1 or 3, lows down; silent on the half-to-one-bar length. | <https://www.mixgraph.io/glossary/backspin> <https://www.bonedo.de/artikel/spinbacks-und-brake-effekte-im-dj-mix-richtig-einsetzen> |
| effects.roll-short-then-release | PARTLY | Page has halving the loop, releasing back onto the beat, practising it and not using it on an already exciting break; 'genre does not build this way' and a clashing tone as a fault are not on it. | <https://www.digitaldjtips.com/?p=9118> |
| effects.gate-the-sustained | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract agrees sustained sounds gate into even pulses and long release spoils it; silent on 16th patterns and clicking edges. | <https://www.soundonsound.com/techniques/creating-rhythmic-gate-effects> |
| effects.match-the-era | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract agrees on period algorithmic and gated reverbs and delays; silent on leaving out risers and filters; another source says digital delay had replaced tape by then. | <https://www.soundonsound.com/sound-advice/q-what-techniques-will-give-me-authentic-80s-sound> |
| effects.one-gesture-or-none | PARTLY | Page says less is more, effects for their own sake sound poor, drop one that does not improve; 'keep one', naming the purpose and the club-drop exception are not on it. | <https://www.digitaldjtips.com/rock-the-dancefloor/adding-eq-filters-and-effects/> |
| effects.survive-the-phone | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract agrees phones favour mids, lose sub and are near mono; silent on the 500 Hz to 4 kHz band. | <https://www.soundonsound.com/techniques/mixing-mobile> |
| effects.pick-by-song | NO LINK (partly) | DJAI-396 gives riser plus roll (124 BPM up, big lift) and a sweep for smaller lifts; a pickup there takes a beat mute, and slow songs with long bass take a bass drop-out or mute/tape stop; the reverse swell for slow/melodic is from DJAI-377, which 396 replaced. | DJAI-396 and DJAI-377 |
| effects.keep-the-low-end-clean | NO LINK (partly) | DJAI-378 gives 120 Hz high-pass, 1.5 to 2.5 dB duck and cut before the first beat; it exempts a high-passed echo tail (entry omits it) and has no impact exception (entry adds one). | DJAI-378 |
| floors.turkish-blocks | NOT READABLE | Host istanbul-davulzurna.com: Page blocked; search extract silent on the order and the mid-line warning. | <https://istanbul-davulzurna.com/blog/yorelere-gore-oyun-havalari> |
| floors.turkish-nine | NOT READABLE | Host www.melodigging.com: Page blocked; search extract agrees on 2+2+2+3 for karsilama (also lists 3+2+2+2), silent on roman havasi and blending. | <https://www.melodigging.com/genre/oyun-havasi> |
| floors.latin-in-blocks | NOT READABLE | Host groovysoundproductions.com, weddingdjfinder.com: Both pages blocked; search extracts silent on the 15 to 20 minute block advice. | <https://groovysoundproductions.com/latin-wedding-songs/> <https://weddingdjfinder.com/blog/latin-wedding-music-guide> |
| floors.salsa-is-cut-not-blended | NOT READABLE | Host djalevibes.com: Page blocked; search extract silent on long mixes and clave; retail tempo listings differ from 160 to 220 BPM (likely counting convention). | <https://djalevibes.com/en/differences-cles-salsa-bachata-reggaeton-mix-dj/> |
| floors.egyptian-party | NOT READABLE | Host djvirginia.com: Page blocked; search extract silent on zaffa-first and the order of styles. | <https://djvirginia.com/egyptian-wedding-dj-northern-virginia/> |
| genres.half-time-count | NOT READABLE | Host www.native-instruments.com: Search extract agrees 130-200 BPM and about 140; silent on snare on beat 3. | <https://www.native-instruments.com/blogs/blog/how-to-make-a-trap-beat> |
| genres.trap-added-drums | NOT READABLE | Host www.native-instruments.com: Search extract silent on straight grid, clap on 3, roll placement and 808. | <https://www.native-instruments.com/blogs/blog/how-to-make-a-trap-beat> |
| genres.hiphop-rnb-short-overlap | NOT READABLE | Host blog.pioneerdj.com: Search extract silent on the hip hop and R&B section. | <https://blog.pioneerdj.com/?p=6295> |
| genres.drop-on-the-one | SUPPORTED | Page gives the cut at phrase end onto bar one, across tempos, and entry from beat 4 with a slower fader when a pickup precedes. | <https://www.digitaldjtips.com/2020/04/dropmix-like-a-pro-hip-hop-dj/> |
| genres.pop-voice-at-the-start | NOT READABLE | Host digitaldjpool.com: Search extract agrees record pools make 8, 16 or 32 bar intro edits before the vocal; silent on a well-known bare vocal. | <https://digitaldjpool.com/blog/dj-edits-explained/> |
| genres.arabic-tempo-drift | NOT READABLE | Host www.digitalrenaissance.education: Search extract silent on tempo drift. | <https://www.digitalrenaissance.education/magazine/mixing-techniques-every-dj-in-the-uae-should-master> |
| genres.arabic-pitch | NOT READABLE | Host www.digitalrenaissance.education: Search extract silent on maqam and key shifting. | <https://www.digitalrenaissance.education/magazine/mixing-techniques-every-dj-in-the-uae-should-master> |
| genres.mawwal-opening | NOT READABLE (partly) | Host en.wikipedia.org: Search extract agrees slow, lengthened vowels, non-metric, sung before the song; DJAI-489 (non-verse voice out of the 8 bars) consistent, DJAI-007 only notes improvisational exceptions. | <https://en.wikipedia.org/wiki/Mawwal> |
| genres.arabic-rhythm-family | NOT READABLE | Host www.babayagamusic.com: Search extract silent on the accent positions; other sources it lists write malfuf as two beats, maqsum as four. | <https://www.babayagamusic.com/Music/oriental-dance-rhythm-diagrams-and-descriptions.htm> |
| genres.khaleeji-three-three-two | NOT READABLE | Host www.babayagamusic.com: Search extract agrees sources write it differently; silent on the clap advice. | <https://www.babayagamusic.com/Music/oriental-dance-rhythm-diagrams-and-descriptions.htm> |
| genres.mahraganat-own-noise | NOT READABLE | Host norient.com: Search extract agrees percussion and samples, autotune, loud rough parties; silent on the intro advice. | <https://norient.com/stories/electro-shaabi> |
| genres.dabke-opening | NOT READABLE | Host en.wikipedia.org: Search extract agrees a reed solo with singers opens the dance; silent on dropping it. | <https://en.wikipedia.org/wiki/Dabke> |
| genres.iraqi-choubi-rattle | NOT READABLE | Host hardwax.com: Search extract agrees fast small-drum rattles mark choubi; silent on the do-not-quantise advice. | <https://hardwax.com/01032/various-artists/choubi-choubi-folk-and-pop-sounds-from-iraq/> |
| genres.maghreb-six-eight | NOT READABLE | Host www.melodigging.com: Search extract differs in part: pages give 6/8 and 2/4 for chaabi and rai; silent on the loop advice. | <https://www.melodigging.com/genre/maghrebi-music> |
| genres.afrobeats-groove | NOT READABLE | Host bpmlab.io: Search did not return the page; other guides agree 100-115 BPM and light swing, one giving 8-20 percent. | <https://bpmlab.io/guides/how-to-make-afrobeats> |
| genres.amapiano-timekeeper | NOT READABLE | Host greenhitz.com, www.native-instruments.com: Search extract agrees about 110 BPM, add or remove every 4 or 8 bars, log drum carries bass; silent on the timekeeper and clash points. | <https://www.native-instruments.com/blogs/blog/amapiano-music> <https://greenhitz.com/blog/mix-amapiano-into-house-set> |
| genres.dembow-added-drums | NOT READABLE | Host www.musicradar.com: Search extract agrees short tight kick and 8-bar sections; silent on dembow snare placement. | <https://www.musicradar.com/news/reggaeton-tips-bad-bunny> |
| genres.reggaeton-intro-states-the-hook | NOT READABLE | Host www.musicradar.com: Search extract silent on sparse verses and the riff in the intro. | <https://www.musicradar.com/news/reggaeton-tips-bad-bunny> |
| genres.dancehall-rewind | NOT READABLE | Host www.dub-stuy.com: Search extract agrees the rewind answers crowd reaction and spread to later UK styles. | <https://www.dub-stuy.com/wheel-it-up-history-of-the-rewind/> |
| genres.moombahton-tempo | NOT READABLE | Host en.wikipedia.org: Search extract agrees 100-110 BPM and slowed house with reggaeton; silent on bridging and fills. | <https://en.wikipedia.org/wiki/Moombahton> |
| genres.live-drummer-drift | SUPPORTED | Page says drummers speed up into choruses and ease in quiet parts, and elastic grids hold the whole song at one BPM. | <https://www.digitaldjtips.com/2022/12/how-to-beatgrid-disco-funk-soul-rock-music/> |
| genres.disco-song-form | NOT READABLE | Host blog.pioneerdj.com: Search extract silent on the disco section. | <https://blog.pioneerdj.com/?p=6295> |
| genres.seventies-drum-sound | NOT READABLE | Host www.soundonsound.com: Search extract silent on dry, fat snare, compression; confirms only a vintage-sound goal and a snare delay. | <https://www.soundonsound.com/techniques/mix-rescue-woodleys> |
| genres.eighties-gated-snare | NOT READABLE | Host en.wikipedia.org: Search extract agrees gated reverb is a defining, cut-off 1980s drum sound. | <https://en.wikipedia.org/wiki/Gated_reverb> |
| genres.house-techno-long-blend | NOT READABLE (matches) | Host blog.pioneerdj.com: Search extract silent on the house/techno section; DJAI-003 does cap at 8 bars. | <https://blog.pioneerdj.com/?p=6295> |
| genres.edm-payoff | NOT READABLE | Host blog.pioneerdj.com: Search extract silent on the EDM section. | <https://blog.pioneerdj.com/?p=6295> |
| genres.punjabi-chaal | NOT READABLE | Host elizabethcollege.fireflycloud.net: Search extract agrees the chaal is central, each beat in three; silent on Bollywood and the advice. | <https://elizabethcollege.fireflycloud.net/music/gcse-music/topic-pages/aos3-rhythms-of-the-world/indian-musical-traditions/bhangra> |
| genres.drumless-or-ballad | NO LINK (partly) | 481, 500, 528 and the case agree; the unless (another instrument carries the count, so no beat) is in none of them. | DJAI-481, DJAI-500 and DJAI-528 |
| genres.afro-house-percussion | NOT READABLE | Host www.clubreadydjschool.com, www.mixgraph.io: Search extract silent on the kick-and-shaker entry order; BPM agrees, blend lengths vary (some say 32). | <https://www.mixgraph.io/mixing-guide/afro-house> <https://www.clubreadydjschool.com/tribe-talk/mix-tips/how-to-mix-afro-house> |
| genres.house-to-amapiano | NOT READABLE | Host greenhitz.com, taxonomydj.com: Search did not return either page; other extracts put amapiano 110-115 and house-family tempos higher. | <https://greenhitz.com/blog/mix-amapiano-into-house-set> <https://taxonomydj.com/en/blog/what-is-afro-house/> |
| groove.flam-window | NO LINK (matches) | Bands 10/25/40 ms and the 'own estimate' caveat match the doc. | docs/PRODUCER-KNOWLEDGE.md |
| groove.drift-adds-up | NO LINK (matches) | 0.5 BPM about 11 beats and 0.1 BPM about 55 beats to 20 ms at 128 BPM match the doc and the arithmetic. | docs/PRODUCER-KNOWLEDGE.md |
| groove.keep-the-players-timing | NOT READABLE | Host pmc.ncbi.nlm.nih.gov: Search extract agrees that quantised and original timing rated alike and exaggeration rated lower; it gives 160 participants (79+81), entry says 159 (not verified). | <https://pmc.ncbi.nlm.nih.gov/articles/PMC5050221> |
| groove.one-stray-hit-is-heard | NOT READABLE | Host pmc.ncbi.nlm.nih.gov: Search extract silent on the 25 ms, two hits per bar, 120 BPM detail. | <https://pmc.ncbi.nlm.nih.gov/articles/PMC5050221> |
| groove.soft-attack-has-a-wide-beat | NOT READABLE | Host jyx.jyu.fi: Search extract agrees slow attack and long sounds give a later, wider beat; silent on the set-it-early advice. | <https://jyx.jyu.fi/bitstream/handle/123456789/63979/where%20is%20the%20beataccepted.pdf?sequence=1> |
| groove.added-beat-takes-the-swing | PARTLY | Page gives 50 straight, 66 triplet, about 54 loosening straight 16ths; it does not say to measure the song's swing and match the added layer, nor the clash of two off-beats. | <https://www.attackmagazine.com/features/interview/roger-linn-swing-groove-magic-mpc-timing/> |
| groove.borrow-the-songs-groove | NOT READABLE | Host www.ableton.com: Search extract agrees grooves can be taken from an audio clip's timing and accents and applied to another; silent on the part-strength advice. | <https://www.ableton.com/en/manual/using-grooves/> |
| groove.swung-over-straight | NO LINK (matches) | Doc calls this an inference only, and the entry says so. | docs/PRODUCER-KNOWLEDGE.md |
| groove.warp-only-what-drifts | NOT READABLE (matches) | Host www.ableton.com: Search extract silent on live-recording anchoring; DJAI-468 (one exact tempo) is consistent with the entry. | <https://www.ableton.com/en/manual/audio-clips-tempo-and-warping> |
| groove.slowing-is-harder | NOT READABLE | Host www.soundonsound.com: Search extract agrees stretching slower makes the algorithm invent audio; silent on preferring speed-up for full mixes. | <https://www.soundonsound.com/techniques/stretch-drum-loops-smoothly> |
| groove.stretch-by-material | NOT READABLE | Host mdpi.com: Search extract agrees transients degrade in time-stretching; separate percussive treatment shown only for a related paper, not confirmed for this one. | <https://mdpi.com/2076-3417/6/2/57> |
| groove.usual-tempo-move | NO LINK (matches) | 86 percent under 5 percent, house and trance, habit not quality: matches the doc. | docs/PRODUCER-KNOWLEDGE.md |
| groove.layer-attacks-and-polarity | NOT READABLE | Host www.soundonsound.com: Search extract silent on the article's polarity and alignment steps. | <https://www.soundonsound.com/techniques/how-replace-reinforce-recorded-drums> |
| groove.layer-only-what-is-missing | PARTLY | Page says layer only for a clear purpose and cut unneeded ranges of each layer; the low/attack/top rule and the hard-to-pick-out-but-missed test are not stated. | <https://www.attackmagazine.com/technique/tutorials/secrets-dance-music-production-layering-drums/> |
| groove.layer-level-and-genre | NOT READABLE | Host www.soundonsound.com: Search extract silent on level by genre, room matching and varying repeats. | <https://www.soundonsound.com/techniques/how-replace-reinforce-recorded-drums> |
| groove.keep-the-songs-own-kick | NO LINK (partly) | DJAI-014 says this; the added exception citing DJAI-470 (library kick layer) is not a stated lifting of DJAI-014. | DJAI-014 |
| groove.kick-bass-one-owns-the-bottom | NOT READABLE | Host www.soundonsound.com: Search extract silent on the 70 Hz, 100-200 Hz and 2-3 dB figures. | <https://www.soundonsound.com/techniques/mixing-bass> |
| groove.bass-on-small-speakers | NOT READABLE | Host www.soundonsound.com: Search extract agrees harmonics carry bass on small speakers; silent on the 100 Hz high-pass test. | <https://www.soundonsound.com/sound-advice/q-what-will-give-my-electronic-tracks-real-low-end-impact> |
| groove.one-bass-swap-on-a-phrase | NO LINK (matches) | DJAI-521, 055 and 068 hold it (068's ceiling later superseded, not the one-bass rule). | DJAI-521, DJAI-055 and DJAI-068 |
| groove.kick-out-before-the-drop | NO LINK (partly) | 17-31 percent and 1-3 bars match; the reference groups are five sets (three competition routines' seams among them), not three DJ sets, and the next section near full weight is the separate, rarer drop-swap row (3-11 percent). | docs/TRANSITION-STUDY.md |
| groove.build-then-bass-returns | NOT READABLE | Host eprints.whiterose.ac.uk: Search extract agrees 24 listeners and higher skin response at the drop; silent on the rest. | <https://eprints.whiterose.ac.uk/145911/1/Solberg%26Dibben2019.pdf> |
| groove.fill-marks-the-section | NOT READABLE | Host www.native-instruments.com: Search extract agrees fills sit at section ends; silent on keeping the groove, swing and kit. | <https://www.native-instruments.com/blogs/blog/drum-fills> |
| groove.no-drums-do-not-beatmatch | NOT SUPPORTED | Page is about tracks with short intros/outros: loop, quick cut, drumless melodic blend, effects. It does not address free time or forcing a grid, and its blend case overlaps two drumless parts. | <https://djtechtools.com/2017/09/11/mixing-songs-dont-dj-intro-4-common-techniques/> |
| groove.acapella-takes-the-songs-grid | SUPPORTED | Page says acapellas have no beat for software, and to copy tempo and grid from the full track. | <https://www.digitaldjtips.com/how-to-dj-with-acapellas/> |
| groove.maqsum-family-is-not-four-kicks | NOT READABLE | Host sites.ualberta.ca: Search extract silent on maqsum and baladi stroke positions (chart exists). | <https://sites.ualberta.ca/~michaelf/Theory/Durub%20chart%20rev%202009.pdf> |
| groove.saidi-and-the-false-one | NOT READABLE | Host sites.ualberta.ca: Search extract silent on saidi strokes. | <https://sites.ualberta.ca/~michaelf/Theory/Durub%20chart%20rev%202009.pdf> |
| groove.ayyub-and-gulf-groupings | NOT READABLE | Host sites.ualberta.ca: Search extract agrees ayyub and khaliji are on the chart; silent on stroke positions. | <https://sites.ualberta.ca/~michaelf/Theory/Durub%20chart%20rev%202009.pdf> |
| groove.adani-count-by-ear | NOT READABLE | Host www.learnscoolsounds.org: Search extract agrees adani is given as low, low, high; silent on metre. | <https://www.learnscoolsounds.org/arab-america> |
| groove.six-eight-and-waltz-do-not-blend | NOT READABLE | Host djcoursesonline.com: Search extract agrees one-beat loop and grouping by time signature; silent on the drumless/cut advice. | <https://djcoursesonline.com/dj-blog/2022/9/16/djing-odd-time-signatures> |
| groove.leave-the-body-alone | NO LINK (partly) | 481 and 500 give the drumless-verse beat; DJAI-020 leaves extra kicks or bass case by case, the entry makes it never and says only tempo and level change. | DJAI-020, DJAI-468, DJAI-481 and DJAI-500 |
| groove.added-kick-is-heard | NO LINK (partly) | DJAI-528 holds the preference, the measured method and the case; the 150 Hz phone figure is in no row read, and the cure is marked as own reasoning. | DJAI-528 |
| groove.no-hole-in-the-bottom | NOT READABLE | Host news.mcmaster.ca: Search extract agrees 11.8 percent more movement with very low bass speakers on, unheard, at a live concert; it says nothing on DJ joins. | <https://news.mcmaster.ca/want-to-fire-up-the-dance-floor-play-low-frequency-bass/> |
| harmony.drums-have-no-key | PARTLY | Page says drums are atonal and key does not matter without musical content on both sides; it states no exception for tuned drums or chanted voice and no 'choose by rhythm' advice. | <https://www.digitaldjtips.com/the-ultimate-guide-to-keymixing-for-djs/> |
| harmony.label-is-a-shortlist | NOT READABLE | Host mdpi.com: Search extract silent on the 6 of 20 figure; agrees a related listening test preferred the roughness method to a commercial system. | <https://mdpi.com/2076-3417/6/5/123> |
| harmony.compatible-moves | PARTLY | Page gives the same, letter swap and neighbour moves, but then says diagonals also work and any track can be shifted to fit; it does not say other distances need a short or drum join. | <https://www.digitaldjtips.com/the-ultimate-guide-to-keymixing-for-djs/> |
| harmony.wheel-match-can-still-clash | PARTLY | Page says matching codes can clash through chord order and offers a short loop on one harmonious chord; shifting by 2 or 4 bars and a different start chord are not on it. | <https://djtechtools.com/2013/12/20/advanced-key-mixing-techniques-for-djs/> |
| harmony.align-chord-cycle | NOT SUPPORTED | Page says nothing about timing a loop's chord cycle to the switch or using whole cycles; it suggests a one-count loop on a single chord. | <https://djtechtools.com/2013/12/20/advanced-key-mixing-techniques-for-djs/> |
| harmony.short-hides-clash | PARTLY | Page says only that a +1/+2 semitone boost clashes more in long mixes and should be short; cutting on a phrase, the two-voices exception and the reason are not on it. | <https://djtechtools.com/2013/12/20/advanced-key-mixing-techniques-for-djs/> |
| harmony.key-lift | NOT READABLE | Host www.native-instruments.com: Search extract agrees wheel jumps can build to a peak; silent on one or two semitones. | <https://www.native-instruments.com/blogs/blog/harmonic-mixing-rules-and-how-to-break-them> |
| harmony.bass-swap-does-not-cure | PARTLY | Page says a bass swap may still clash because of harmonics; the remedy (remove one side's harmony or shorten) is not stated. | <https://djtechtools.com/2012/03/11/eq-critical-dj-techniques-theory/> |
| harmony.bass-note-against-chord | NO LINK (partly) | The doc holds only that intervals are rougher low (mechanism); the semitone-from-chord-tone and root/fifth rule is not in it. | docs/PRODUCER-KNOWLEDGE.md |
| harmony.low-register-roughness | NO LINK (partly) | Doc holds the critical-band roughness point from simple tones; one-pitched-part-low and the octave/quieter exception are not in it. | docs/PRODUCER-KNOWLEDGE.md |
| harmony.clash-by-ear | NOT READABLE | Host blog.pioneerdj.com: Search extract agrees drop-led styles care less and DJs go by feel; silent on the semitone examples. | <https://blog.pioneerdj.com/?p=711> |
| harmony.vocals-and-rap | NOT READABLE | Host blog.pioneerdj.com: Search extract silent on rap. | <https://blog.pioneerdj.com/?p=711> |
| harmony.shift-small | PARTLY | 24,202, 2.5 and 94.3 percent are on the page (mostly house and trance); 'leave pitch alone, try one semitone first' and little sound damage are not its findings, and the missed-shifts caveat was not found as a statement. | <https://arxiv.org/pdf/2008.10267> |
| harmony.shift-limit | WRONG | Page allows shifting up to two semitones and warns that some well-known vocals then sound off; the one-semitone stop is the engine constant (reason/rules.py), not the page. Backing-over-voice and the artefacts are not there either. | <https://www.digitaldjtips.com/the-ultimate-guide-to-keymixing-for-djs/> |
| harmony.stretch-moves-key | NO LINK (matches) | About 6 percent per semitone and recheck after speed change match the doc. | docs/PRODUCER-KNOWLEDGE.md |
| harmony.fine-tuning | NOT READABLE | Host mdpi.com: Search extract agrees an eighth-semitone search step; silent on tuning offsets between songs. | <https://mdpi.com/2076-3417/6/5/123> |
| harmony.maqam-no-wheel | NOT READABLE | Host en.wikipedia.org: Search extract agrees in-between notes are not equal tempered and vary by region and period; silent on wheel keys. | <https://en.wikipedia.org/wiki/Arabic_maqam> |
| harmony.maqam-join | NOT READABLE | Host www.digitalrenaissance.education: Search extract silent on maqam joins. | <https://www.digitalrenaissance.education/magazine/mixing-techniques-every-dj-in-the-uae-should-master> |
| harmony.dip-the-melody | NO LINK (matches) | DJAI-113 and 505 say this. | DJAI-113 and DJAI-505 |
| harmony.relative-mode | PARTLY | Page says relative major/minor share notes and can be mixed; landing on the home chord, modes and rechecking borrowed notes are not on it. | <https://djtechtools.com/2013/12/20/advanced-key-mixing-techniques-for-djs/> |
| harmony.maqam-pitch-processing | NOT READABLE | Host en.wikipedia.org: Search extract agrees intonation is not equal tempered; silent on correction and transposing. | <https://en.wikipedia.org/wiki/Arabic_maqam> |
| intros.same-sound-world | NO LINK (partly) | 511 and 515 record one rejection and one accepted passage of the same song, not this general rule; honestly marked judgement; the case's arrangement detail is only partly in the handover notes | DJAI-511 and DJAI-515 |
| intros.drum-break-is-not-a-hole | NO LINK (not found) | DJAI-511 only says one song was not fine and the cause was being sought; it holds no rule about leaving drum bars bare | DJAI-511 |
| intros.own-phrase-line | NO LINK (matches) | Kept bar, count from the phrase line and all three cases agree with 507, 508, 479, 532 | DJAI-508, DJAI-507, DJAI-479 and DJAI-532 |
| intros.keep-the-music | NO LINK (partly) | 486 decides it for nearly silent openings on two test songs; the general rule, the recognition reason and both exclusions are not in the row | DJAI-486 |
| intros.melody-leaves-room | NO LINK (partly) | Band-by-band lowering, further if still full, never removed agree with 505/531; the 'already thin' exclusion is in no listed row | DJAI-505, DJAI-531 and DJAI-013 |
| intros.eight-bars-then-voice | NO LINK (matches) | 8 bars, last 8 kept, no gap, pickup, verse 1 never skipped agree with the listed rows | DJAI-481, DJAI-484, DJAI-478, DJAI-011, DJAI-015 and DJAI-016 |
| intros.every-song-gets-one | NO LINK (matches) | Always build, only unreadable or silent audio excepted, note the weakness: agrees | DJAI-406, DJAI-413 and DJAI-450 |
| intros.what-to-build-it-from | NO LINK (matches) | Each tier matches 484, 481, 486, 012, 013; the case matches 486 | DJAI-484, DJAI-481, DJAI-486, DJAI-012 and DJAI-013 |
| intros.what-is-not-verse-one | NO LINK (matches) | Rule, fallback when words cannot be matched and both cases agree with 487, 489, 016 | DJAI-487, DJAI-489 and DJAI-016 |
| intros.stray-hit-off-the-sixteenths | NO LINK (matches) | 16th-note test, removal with the music-stem copy and keeping uncleanable hats agree with 498 and 497 | DJAI-498 and DJAI-497 |
| levels.one-published-level | NO LINK (matches) | DJAI-496 and 499 say this. | DJAI-496 and DJAI-499 |
| levels.level-is-measured | NO LINK (partly) | DJAI-499 supports measuring level and not asking him; the unless allowing a listening question is not in it and is overtaken by DJAI-536 (nobody asks him to listen). | DJAI-499 |
| levels.intro-step-size | NO LINK (partly) | DJAI-469 gives 0 to 3 dB under; docs/PRODUCER-KNOWLEDGE.md holds the 2 to 3 dB, about 5 dB and 4 dB figures (flagged there as reconstructed or second-hand). The arrangement-lift exception is not in the owner row. | DJAI-469 and docs/PRODUCER-KNOWLEDGE.md |
| levels.step-below-notice | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract agrees: skilled listener about 1 dB, balance judged differently; silent on 2 to 3 dB for most people and 0.25 dB. | <https://www.soundonsound.com/sound-advice/q-whats-smallest-audible-change-level> |
| levels.tone-step | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract silent on spectrum matching and the 3 to 4 dB cap. | <https://www.soundonsound.com/techniques/mix-mistakes> |
| levels.masking-pick-a-leader | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract agrees on arrangement and cutting the competing part; silent on the small-cut-plus-lift remark. | <https://www.soundonsound.com/techniques/how-achieve-better-separation-your-mixes> |
| levels.mud-low-mids | NOT READABLE | Host www.soundonsound.com: Host blocked; search extract silent on what this publisher says. The DJAI-435 part (mud advisory, never costs the last bar) agrees with the ledger. | <https://www.soundonsound.com/techniques/mix-mistakes> |
| levels.harsh-upper-mids | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract silent on this page (other sites name a 2 to 5 kHz range). | <https://www.soundonsound.com/techniques/mix-mistakes> |
| levels.boxy-or-honky | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract agrees cuts narrow and boosts wide; silent on the two ranges (other sites put boxiness lower, 300 to 500 Hz). | <https://www.soundonsound.com/techniques/using-eq> |
| levels.thin-the-melody-part-way | NO LINK (partly) | DJAI-505/506 support partial thinning of the melody only (60 % of the excess, 5.4 dB at most); entry omits full level back by the verse; DJAI-531/533 later make the strength a per-song agent choice. | DJAI-506 and DJAI-505 |
| levels.mono-the-bottom | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract agrees phase differences in bass cancel in mono; 100 Hz mono bass seen on other sites; silent on filtering the side signal. | <https://www.soundonsound.com/techniques/mixing-bass> |
| levels.width-must-survive-mono | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract agrees: side-only size vanishes in mono, pick reverbs that hold up. The DJAI-252 limit matches the ledger. | <https://www.soundonsound.com/sound-advice/q-why-dont-my-mixes-sound-big-mono> |
| levels.phone-hears-the-mids | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract agrees phones favour mids, lack sub and stereo; silent on the 500 Hz to 4 kHz band. | <https://www.soundonsound.com/techniques/mixing-mobile?amp> |
| levels.streaming-targets-differ | NOT READABLE | Host support.spotify.com: Host blocked. Search extract agrees on -14 default, -11 and -19 settings, -1 and -2 dBTP; silent on AES TD1008, which the entry read second-hand. DJAI-496 records the -14 / -1 reading. | <https://support.spotify.com/us/artists/article/loudness-normalization/> |
| levels.dj-headroom | PARTLY | Readable page covers no red, no extra gain into limiters, cut instead of boost; summed overlaps of two records and the overlap test are not on it. Second link (manual.mixxx.org) blocked. | <https://www.digitaldjtips.com/a-practical-guide-to-volume-settings-for-djs/> <https://manual.mixxx.org/2.5/en/chapters/djing_with_mixxx.html> |
| levels.limit-only-what-is-needed | NOT READABLE | Host www.colorado.edu: Host blocked. Search extract gives only that a related limiting study exists; silent on the findings quoted. | <https://www.colorado.edu/slhs/media/230> |
| levels.limiter-timing | NOT READABLE | Host www.fabfilter.com: Host blocked. Search extract agrees: short attack with long release cleaner but may pump, the reverse louder but may distort; silent on near-zero look-ahead. | <https://www.fabfilter.com/help/pro-l/using/advancedsettings> |
| levels.measure-after-encoding | NOT READABLE | Host www.fabfilter.com: Host blocked. Search extract agrees MP3 conversion exposes inter-sample peaks; silent on decode, re-measure and encode once. | <https://www.fabfilter.com/help/pro-l/using/truepeaklimiting> |
| levels.mp3-damage | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract agrees on roll-off above 16 kHz and harsher cymbals at 128 kbps; silent on attacks and image. | <https://www.soundonsound.com/techniques/what-data-compression-does-your-music> |
| levels.old-next-to-modern-tone | NOT READABLE | Host joshreiss.github.io: Host blocked. Search extract gives the abstract (spectra of hits 1950 to 2010, a common target curve); silent on the per-decade low end and slope claims. | <https://joshreiss.github.io/documents/2013/Pestana%20Ma%20Reiss%20-%20AES135.pdf> |
| levels.old-keeps-its-dynamics | NOT READABLE | Host www.izotope.com: Host blocked. Search extract silent on keeping an old record's dynamics (only hiss and EQ points from mixed sources). | <https://www.izotope.com/en/learn/remastering> |
| listening.straight-through-first | NOT READABLE | Host www.izotope.com: Host blocked. Search extract agrees finished means nothing pulls you out; silent on one unbroken first play. | <https://www.izotope.com/en/learn/how-to-know-mix-is-done> |
| listening.faults-then-taste | NOT READABLE | Host www.izotope.com: Host blocked (same page). Search extract agrees on 'what bothers you'; silent on two passes. | <https://www.izotope.com/en/learn/how-to-know-mix-is-done> |
| listening.headphone-glitch-pass | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract covers headphone checking alongside speakers; silent on clicks and edits. | <https://www.soundonsound.com/sound-advice/10-essential-mix-checks> |
| listening.mono-fold | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract agrees on mono checking balance against a reference. | <https://www.soundonsound.com/sound-advice/10-essential-mix-checks> |
| listening.small-speaker | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract silent on this article; related pieces agree bass needs harmonics on small speakers. | <https://www.soundonsound.com/techniques/tips-help-your-mix-translate> |
| listening.level-match-before-compare | NOT READABLE | Host www.itu.int: Host blocked. Search extract shows only the recommendation's title and scope; silent on loudness matching. | <https://www.itu.int/dms_pubrec/itu-r/rec/bs/R-REC-BS.1116-3-201502-I!!PDF-E.pdf> |
| listening.switch-fast-for-small-differences | NOT READABLE | Host www.itu.int: Host blocked. Search extract silent on 10 to 25 s excerpts and switching. | <https://www.itu.int/dms_pubrec/itu-r/rec/bs/R-REC-BS.1116-3-201502-I!!PDF-E.pdf> |
| listening.test-the-hardest-place | NOT READABLE | Host www.itu.int: Host blocked. Search extract silent on choice of critical material. | <https://www.itu.int/dms_pubrec/itu-r/rec/bs/R-REC-BS.1116-3-201502-I!!PDF-E.pdf> |
| listening.same-passage-against-reference | NOT READABLE | Host www.izotope.com: Host blocked. Search extract agrees: level match, short same sections, switch at once. | <https://www.izotope.com/en/learn/13-tips-for-using-references-while-mixing> |
| listening.reference-gap-is-not-a-fault | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract agrees tonality is hard to match when tracks differ; silent on key moving the low end. | <https://www.soundonsound.com/sound-advice/10-essential-mix-checks> |
| listening.compare-with-the-untouched | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract silent on comparing with the untouched source or dropping purposeless processing. | <https://www.soundonsound.com/sound-advice/10-essential-mix-checks> |
| listening.in-a-transition | NOT READABLE | Host djlearn.de: Host blocked. Search extract has nothing from this site. | <https://djlearn.de/en/making-dj-edits> |
| listening.bounce-then-list | NOT READABLE | Host www.soundonsound.com: Host blocked. Search extract agrees: bounce, listen without touching, list, check on the next pass. | <https://www.soundonsound.com/sound-advice/q-why-would-want-bounce-out-mixes-referencing> |
| listening.when-to-stop | NOT READABLE | Host tapeop.com: Host blocked. Search extract: a column saying stop when useful ideas run out or second-guessing starts; silent on reverting to an earlier render and blind compare. | <https://tapeop.com/columns/end-rant/158> |
| listening.maker-is-not-the-judge | NOT READABLE | Host joshreiss.github.io: Host blocked. Search extract shows the paper studies own-mix preference; silent on 13 of 16. DJAI-527 agrees on a separate reviewer hearing without the maker's reasons; hiding which version is new is not in it. | <https://joshreiss.github.io/documents/2015/DeMan%20Reiss%20-%20AES138.pdf> |
| listening.phone-approval-scope | NO LINK (matches) | DJAI-495 says this. | DJAI-495 |
| listening.every-song-its-own | NO LINK (partly) | DJAI-512, 533 and 536 agree; the cited DJAI-407 and 510 say every correction becomes a general rule (narrowed later by 533); 'two voices' as a hard limit is in none of the cited rows. | DJAI-512, DJAI-533, DJAI-536, DJAI-510 and DJAI-407 |
| listening.the-usual-faults | NOT READABLE | Host www.djtoptips.com, thedjplanet.com: Both hosts blocked and never opened by the writer either (search extract). My search found neither page; other DJ sites name early big songs, redlining, bass and vocal clashes. | <https://www.djtoptips.com/dj-mistakes/> <https://thedjplanet.com/25-dj-mistakes-to-avoid/> |
| listening.clean-is-not-enough | PARTLY | Pages carry the selection quote and the 600-reply survey without technique at the top; 'a line that answers another', 'climb to the end' and the one-sentence test are not on them. | <https://www.attackmagazine.com/features/long-read/what-makes-a-great-dj/> <https://www.digitaldjtips.com/what-separates-good-from-great-djs/> |
| phrasing.one-stays-with-the-groove | NOT READABLE | Host forum.djtechtools.com: Page blocked. search extract did not find this thread; silent. | <https://forum.djtechtools.com/t/question-about-the-one/56248> |
| phrasing.carry-the-whole-pickup | NOT READABLE (matches) | Host www.bonedo.de: Page blocked. search extract agrees on a cue one full bar before the downbeat for a pickup; silent on keeping effects off it. DJAI-015 (protect real pickups) matches. | <https://www.bonedo.de/?p=562242> |
| phrasing.first-sound-is-not-bar-one | NOT READABLE | Host www.bonedo.de: Page blocked. search extract agrees first sound can mislead; differs on a detail: it warns that a kick itself can sit half a beat off. | <https://www.bonedo.de/?p=562242> |
| phrasing.irregular-bars-are-local | NOT READABLE | Host www.cambridge.org: Page blocked. search extract the link is a paper on one harmonic schema: agrees sections are often 8 or 16 and sometimes not; silent on re-anchoring or donor choice. | <https://www.cambridge.org/core/product/22D74F53CFF118FFF2545ACE5172A212/core-reader> |
| phrasing.keep-the-songs-odd-bar | NOT READABLE | Host community.algoriddim.com: Page blocked. search extract found nothing about this thread. | <https://community.algoriddim.com/t/fix-when-phrases-go-out-of-usual-numbering/35345> |
| phrasing.donor-without-voice | NOT READABLE | Host djnajade.com: Page blocked. search extract silent on this site. | <https://djnajade.com/how-to-make-a-dj-edit/> |
| phrasing.search-the-whole-song | NOT READABLE (partly) | Host www.djsinreno.com: Page blocked. search extract silent on this site. DJAI-449 only shows the owner accepting clean drum loops later in two songs. | <https://www.djsinreno.com/blog/how-to-make-8-bar-dj-intro-edits> |
| phrasing.no-one-off-inside-the-loop | NOT READABLE | Host en.audiofanzine.com: Page blocked. search extract silent on one-off events giving the loop away. | <https://en.audiofanzine.com/getting-started/editorial/articles/working-with-drum-loops-part-2.html> |
| phrasing.loop-a-whole-musical-unit | NO LINK (partly) | 012 and T3 hold repeating 4 bars twice; neither speaks of the chord/riff cycle, 1-bar loops or the drum-only exception, and 012 prefers a stable real 8 bars first. | DJAI-012 and docs/PRODUCTION-KNOWLEDGE.md |
| phrasing.one-change-on-the-repeat | NOT READABLE | Host flypaper.soundfly.com: Page blocked. search extract agrees on adding or removing an element every four to eight bars. | <https://flypaper.soundfly.com/produce/the-importance-of-theme-and-variation-in-hip-hop-beat-making/> |
| phrasing.do-not-over-vary | NOT READABLE | Host blog.oup.com: Page blocked. search extract agrees exact repetition drew more tapping and singing in a study of contemporary art music. | <https://blog.oup.com/2014/01/music-repetition-neuroscience/> |
| phrasing.surprises-are-rare | NOT READABLE | Host makingmusic.ableton.com: Page blocked. search extract (third-party mirror) agrees one-offs fit near boundaries; silent on a limit of one per 8 bars, which the entry admits is ours. | <https://makingmusic.ableton.com/unique-events> |
| phrasing.intro-order | NOT READABLE (partly) | Host www.j-hug.co.uk: Page blocked and search extract silent. Against the ledger: 390/395 say bars 1-4 drums only (391 pop: drums plus bass), entry says drums with a hint of music; 395 gives 50 % bass in 5-8, entry just says add bass. | <https://www.j-hug.co.uk/post/how-to-prepare-dj-friendly-intros-that-work> |
| phrasing.mark-the-phrase-line | NOT READABLE | Host www.musicradar.com: Page blocked. search extract agrees one-beat fills mark 4-bar ends and longer ones 8 or 16; silent on swells. | <https://www.musicradar.com/tuition/tech/how-to-program-realistic-drum-parts-fills-607758> |
| phrasing.fill-from-the-song | PARTLY | Page only says a pause or pre-downbeat fill, taken from the track, may be needed (for an outro). Not on it: bar 8 of an intro, trim to 1-2 beats, the kit/swing reason, the unless. | <https://www.digitaldjtips.com/dj-edits-with-chatgpt/> |
| phrasing.gap-before-the-entry | NOT READABLE | Host musicradar.com: Page blocked. search extract agrees on fourth-beat or end-bar cuts and drops; silent on leaving the pickup. | <https://musicradar.com/tuition/tech/how-to-breathe-life-into-loops-with-end-bar-cuts-and-drops-555173> |
| phrasing.cut-before-the-hit | NOT READABLE | Host www.soundonsound.com: Page blocked. search extract silent on this page; other guides agree on 3-5 ms fades. | <https://www.soundonsound.com/sound-advice/q-how-can-fix-timing-issues> |
| phrasing.join-under-held-sound | NOT READABLE | Host www.soundonsound.com: Page blocked. search extract agrees equal-power for unmatched waves and that equal-gain dips there; silent on held sounds. | <https://www.soundonsound.com/techniques/reaper-best-ways-hiding-edit> |
| phrasing.opening-is-not-mixable | NOT READABLE | Host www.j-hug.co.uk: Page blocked. search extract silent on this site. | <https://www.j-hug.co.uk/post/how-to-prepare-dj-friendly-intros-that-work> |
| phrasing.a-cappella-opening | PARTLY | Page only says a familiar a cappella placed first builds tension and can be sung. Not on it: 8 counted bars in front of it, steady-time condition, 'nobody can mix into it'; it offers the a cappella itself as the intro. | <https://djtechtools.com/2014/06/01/making-your-first-dj-intro-edit-in-ableton-live/> |
| phrasing.outro-mirrors-the-intro | NOT READABLE | Host djlearn.de: Page blocked. search extract silent on this site. | <https://djlearn.de/en/making-dj-edits> |
| phrasing.length-by-tempo-and-style | NOT READABLE | Host blog.bpmmusic.io: Page blocked. search extract silent on the pool's tempo split. | <https://blog.bpmmusic.io/?p=31462> |
| scratching.leave-it-out | NOT READABLE | Host dj.studio, www.musicradar.com: Both linked pages blocked. Search extract: silent on overuse and on where to scratch; the repo's scratch doc reports the same points from the first page but is not the source. | <https://dj.studio/blog/dj-scratching-for-beginners> |
| scratching.plain-over-clever | NOT READABLE | Host www.musicradar.com: Page blocked. Search extract: silent on technique density; only agrees loosely on not playing all over the record. | <https://www.musicradar.com/news/jazzy-jeffs-6-top-tips-for-djs> |
| scratching.baby-rub | NO LINK (partly) | Scratch doc holds the minimum-jerk shape, 1.875 peak, 0.94 speed and 16th unit; it does not show a better fit than a straight line, and calls the shape a chosen one read from one DJ, one cycle. The linked 'rub' advice is blocked (search silent). | docs/SCRATCH-KNOWLEDGE.md |
| scratching.chirp | NOT READABLE | Host www.speech.kth.se: Paper host blocked. Search extract: silent on the figures. Repo doc agrees on hidden turns and about 20 degrees/100 ms, but says the fader closes just after the sound starts or near stroke end, not specifically half way. | <https://www.speech.kth.se/~hansen/files/thesis/HansenEtAl09_AAA.pdf> |
| scratching.transform | NOT READABLE | Host lcme.uwl.ac.uk: PDF host blocked. Search extract: silent on transform details. Repo doc agrees: closed home, taps, slow record, off at the turn. | <https://lcme.uwl.ac.uk/media/tmpfvcmu/ttm-guide-may-2021.pdf> |
| scratching.flare | NOT READABLE | Host lcme.uwl.ac.uk: PDF host blocked. Search extract: silent. Repo doc gives the same click and sound counts but attributes them to a ttm-dj page and others, not this PDF. | <https://lcme.uwl.ac.uk/media/tmpfvcmu/ttm-guide-may-2021.pdf> |
| scratching.crab | NOT READABLE | Host en.wikipedia.org: Wikipedia blocked. Search extract agrees on thumb spring, little finger first, 3 or 4 fingers; silent on a slow baby underneath. | <https://en.wikipedia.org/wiki/Crab_(scratch> |
| scratching.tear | NOT READABLE | Host lcme.uwl.ac.uk: PDF host blocked. Search extract: silent on tear. Doc half of the source matches: stop, three sounds, roughly 40 ms plateau in one trace. | <https://lcme.uwl.ac.uk/media/tmpfvcmu/ttm-guide-may-2021.pdf> |
| scratching.stab | NOT READABLE | Host lcme.uwl.ac.uk, www.djrobswift.com: Both linked pages blocked; searches silent on stab. Repo doc agrees on the fader moves; the 2x push speed is marked there as chosen with no source, the entry states it as fact. | <https://lcme.uwl.ac.uk/media/tmpfvcmu/ttm-guide-may-2021.pdf> |
| scratching.forward-drop | NOT READABLE | Host www.speech.kth.se: Paper blocked. Search extract confirms a 12-bar single-DJ analysis, silent on the 7 of 9 count. Repo doc agrees on 7 of 9 on beat 4; the 'long released forward ends a phrase' finding is from another paper. | <https://www.speech.kth.se/~hansen/files/thesis/HansenBresin03_GW.pdf> |
| scratching.drag-scribble | NO LINK (partly) | Scratch doc holds half-speed drag (chosen) and one scribble trace of 20 degrees at about 20 turns/s; it has no 'over a beat' and no 'tense forearm', and says sources disagree on the drag fader. | docs/SCRATCH-KNOWLEDGE.md |
| scratching.record-before-fader | NOT READABLE | Host www.speech.kth.se: Paper blocked. Search extract: silent on the 51 ms. Repo doc agrees on about 51 ms, 3 DJs, spread 34-37 ms, tone-onset condition; 'less on very short strokes' is not in the doc. | <https://www.speech.kth.se/~hansen/files/thesis/HansenEtAl09_AAA.pdf> |
| scratching.hide-turns | NOT READABLE | Host www.speech.kth.se: Paper blocked. Search extract: silent on the share. Repo doc agrees: 70-90 % of turns silent, one DJ, 30 s. | <https://www.speech.kth.se/~hansen/files/thesis/HansenBresin03_GW.pdf> |
| scratching.velocity-is-the-sound | NO LINK (matches) | DJAI-250 gives position-curve pitch and fader gate; doc s8 gives velocity output, replay curve, Mixxx -6/+3.5 dB, 1-3 ms ramp and band limit. The doc's own model says +4.3 dB at 2.5x, a little above the stated 3.5-4. | DJAI-250 and docs/SCRATCH-KNOWLEDGE.md |
| scratching.vary-the-strokes | PARTLY | Readable news page says do not repeat the same scratches and follow the beat; doc gives the one-in-four return figure. Paradiddle order and the advice to use rests or change length/speed are not on the readable page; search silent on paradiddle. | <https://news.djcity.com/dj-rob-swift-explains-how-to-articulate-scratches/> <https://www.djrobswift.com/dj-rob-swift-cardinal-scratch-rules-i> |
| scratching.follow-the-beat-and-voice | PARTLY | Page says follow the beat's rhythm and sounds and the vocal's pattern. Putting notes in the gaps and the pasted-on reasoning are not on it. | <https://news.djcity.com/dj-rob-swift-explains-how-to-articulate-scratches/> |
| scratching.phrase-lengths | NO LINK (partly) | 0.4-2.7 s and median 1.2 s match TRANSITION-STUDY section 6. The doc holds no plan for 1, 2 or 4 bars; only the 2 and 4 bar plans are labelled own reasoning, the 1-bar recipe is not. | docs/SCRATCH-KNOWLEDGE.md |
| scratching.leave-gaps | PARTLY | Page lists 'less is more' as one of three rules. Rest-before-accent and keeping the cleaner technique are not on it. | <https://djtechtools.com/2017/04/14/5-powerful-lessons-rob-swifts-turntablism-classes/> |
| scratching.sample-choice | NOT READABLE | Host www.speech.kth.se: Both papers blocked; search silent on the test. Repo doc reports single-onset samples preferred and moved gestures rated worse, which is worded differently from this entry's 'not just any single-onset sound'; 0.1-0.8 s in the doc comes from stroke spans and tone lengths. | <https://www.speech.kth.se/~hansen/files/thesis/KjetilFalkenbergHansen_2010_phdthesis.pdf> <https://www.speech.kth.se/~hansen/files/thesis/HansenEtAl09_AAA.pdf> |
| scratching.hit-or-word | NOT READABLE | Host www.speech.kth.se: Paper blocked; search silent on snare and low sounds. Repo doc agrees on snare and low sounds; the split of moves between hits and words is the doc's own inference, not the paper's. | <https://www.speech.kth.se/~hansen/files/thesis/HansenBresin06_NIME.pdf> |
| scratching.word-cue-points | PARTLY | Page teaches cue points on words, hooks and start points of acapellas and jamming with them; 'beat 1' cue, finishing on a whole word, placing over a build or break are not on it. Scratching is labelled own step. | <https://www.digitaldjtips.com/how-to-dj-with-acapellas/> |
| scratching.level | NO LINK (matches) | Quotes, about 20 LU, equal-loudness best and the 150-200 Hz high-pass match DJAI-263, 281, 287, 251. | DJAI-263, DJAI-281, DJAI-287 and DJAI-251 |
| scratching.into-the-transition | NOT READABLE | Host dj.studio: Page blocked; search silent on length and placement. Repo doc agrees one or two beats can be enough and before the next track or in a drum break. | <https://dj.studio/blog/dj-scratching-for-beginners> |
| scratching.fader-curve | NO LINK (matches) | Doc holds switch behaviour, about 1 mm travel, 1-3 ms ramp and the need for a sharp curve. | docs/SCRATCH-KNOWLEDGE.md |
| scratching.off-until-approved | NO LINK (differs) | The ban matches DJAI-438/501, but the condition that lifts it does not: DJAI-501 says until its own tests pass and DJAI-352 forbids any step waiting on the owner's ear; DJAI-155 says nothing about switching off. | DJAI-438, DJAI-155 and DJAI-501 |
| scratching.short-build-into-the-one | NO LINK (matches) | 1.5-2 s, rising speed, varied strokes, incoming beat, echo out and end before the 1 match DJAI-286, 287, 253; case matches. | DJAI-286, DJAI-287 and DJAI-253 |
| scratching.sound-from-the-next-song | NO LINK (matches) | Incoming song's kick or hit, in key, no stock vocals match DJAI-294, 282, 287. | DJAI-294, DJAI-282 and DJAI-287 |
| scratching.rides-on-the-blend | NO LINK (matches) | Scratch on top of the blend with filter and echo kept matches DJAI-285, 284, 264. | DJAI-285, DJAI-284 and DJAI-264 |
| scratching.where-it-fits | NO LINK (partly) | Tempo, styles and red lights match DJAI-398 and the busy/energy rules DJAI-254; the entry drops 398's crest-factor test and the never-in-Clean/Purist-mode condition. | DJAI-398 and DJAI-254 |
| scratching.cue-drumming | PARTLY | Page describes gated cues and their use for finger drumming, but says gating differs only while the track is paused; that condition is missing, and the strike-rate and rest advice is not on the page. | <https://www.digitaldjtips.com/gated-vs-normal-hot-cues/> |
| scratching.jump-keeps-the-count | NOT READABLE | Host manual.mixxx.org: Manual host blocked. Search extract agrees slip keeps the track running under loops and scratches; silent on jumping by whole bars. | <https://manual.mixxx.org/2.5/en/chapters/user_interface> |
| scratching.jog-or-vinyl | NO LINK (partly) | Doc holds 0.7 s motor start, spin-back half to one bar and stop within about a beat; it says nothing about jog wheels. Labelled own reasoning. | docs/SCRATCH-KNOWLEDGE.md |
| sets.direction-first | NO LINK (matches) | Ledger rows say the same: rising default, client may ask high to low, tempo is never the customer choice. | DJAI-059, DJAI-230 and DJAI-234 |
| sets.rise-with-short-dips | NO LINK (partly) | Rows say short dips and plateaus are fine and long declines are not; no row sets the line at one song versus two. | DJAI-072 and DJAI-056 |
| sets.no-calm-after-a-peak | NO LINK (matches) | DJAI-071 records the calm-after-very-energetic complaint; the repair steps are a fair application. | DJAI-071 |
| sets.ten-bpm-neighbours | NO LINK (matches) | 10 BPM limit and half/double time are in the rows; the three-in-four within 3 percent matches the study (106 of 141). | DJAI-053, DJAI-073 and docs/TRANSITION-STUDY.md (section 4) |
| sets.weigh-tempo-energy-key | NO LINK (matches) | DJAI-059 gives tempo first, then energy and key; 18 of 35 clear-key joins were close, as stated. | DJAI-059, DJAI-010 and docs/TRANSITION-STUDY.md (section 4) |
| sets.every-song-plays | NO LINK (matches) | Rows support that all songs play and none is refused for theme; the placement advice is added craft. | DJAI-079, DJAI-304, DJAI-349 and DJAI-539 |
| sets.two-minutes-a-song | NO LINK (partly) | Limit and keep-own-order match; DJAI-482 says a longer song is left out of a web mix, the entry only says it is reported. | DJAI-343, DJAI-075 and DJAI-482 |
| sets.simple-set-first | NO LINK (partly) | Same regular transition first is in DJAI-521/501; varying the riser and varying by neighbours are not in those rows. | DJAI-521 and DJAI-501 |
| sets.worst-join-decides | NO LINK (matches) | Rows record the harsh judgement of one join in a highly scored mix and ask that the mix be limited by its worst join. | DJAI-146 and DJAI-144 |
| sets.extremes-first | NO LINK (matches) | DJ-BRAIN says to place difficult songs first and fill with easy ones, marked as own reasoning. | docs/DJ-BRAIN.md |
| sets.tempo-islands | NO LINK (partly) | Study figures match (14 of 141 gaps, short, 11 of 14 land on voice); playing each group through and the energy condition are not measured. | docs/TRANSITION-STUDY.md (section 5) |
| sets.next-verse-holds-the-floor | NO LINK (partly) | The about-2-dB peak figure matches; the study does not test choosing a full verse, and the same section finds incoming songs often arrive with low end held back. | docs/TRANSITION-STUDY.md (section 4) |
| sets.hold-something-back | PARTLY | Page supports not spending the biggest songs early in a warm-up; last-third placement, two or three songs, stronger-verse-second and the single-DJ extension are not on it. | <https://www.redbull.com/gb-en/warm-up-dj-sets> |
| sets.opening-song | NOT READABLE | Host www.redbullmusicacademy.com: One of two sources is blocked; search extract silent on the Garnier point. The readable page supports low tempo, hooks and groove, and saving the biggest songs. | <https://www.redbullmusicacademy.com/lectures/laurent-garnier-lecture/> <https://www.redbull.com/gb-en/warm-up-dj-sets> |
| sets.last-song | NOT READABLE (matches) | Host wepresent.wetransfer.com: Source page blocked; search extract silent on both quoted DJs. The strongest-last rule matches DJAI-059. | <https://wepresent.wetransfer.com/stories/how-a-dj-chooses-the-last-song-of-the-night> |
| sets.known-songs-hold-the-weak-places | NOT READABLE | Host pmc.ncbi.nlm.nih.gov: Page blocked; search extract agrees that nostalgia beat familiarity and only nostalgia predicted wish to dance (young adults online), silent on 20 plus 20 songs. | <https://pmc.ncbi.nlm.nih.gov/articles/PMC12083803/> |
| sets.same-singer-apart | NOT READABLE | Host radioinsight.com: Page blocked; search extract agrees the piece is about radio artist separation, silent on the 15 to 60 minute figure. | <https://radioinsight.com/blogs/243230/about-artist-separation-again/> |
| sets.styles-in-short-runs | PARTLY | Page supports groups of three to five songs that work together; the bridge song, shared language, no switch at every join and the unless clause are not on it. | <https://www.digitaldjtips.com/miniset-method-music-free-lesson/> |
| sets.arabic-dances-stay-together | NOT READABLE | Host istanbul-davulzurna.com: Page blocked; search extract silent on the claim about changing dance mid-line. | <https://istanbul-davulzurna.com/blog/yorelere-gore-oyun-havalari> |
| sets.three-three-two-bridge | NO LINK (partly) | The handover names 3+3+2 only for Khaleeji and dembow (code adds Afrobeats), not moombahton or dancehall, and says low or mid band. | docs/handover/2026-12-22.md |
| sets.languages-take-turns | NOT READABLE | Host djmag.com: Site refused (bot wall); search extract silent on scattering the music through the set. | <https://djmag.com/features/recognise-nooriyah-middle-of-nowhere-interview> |
| sets.odd-metre-corner | NO LINK (not found) | PRODUCER-KNOWLEDGE section 5 is about groove and grid and says nothing about metre; the entry is own arithmetic. | docs/PRODUCER-KNOWLEDGE.md (section 5) |
| sets.shared-word | NO LINK (matches) | Study section 6 matches: several joins in competition sets (6 of 21), 1 of 16 in long play. | docs/TRANSITION-STUDY.md (section 6) |
| sets.write-the-plan | NO LINK (partly) | Rows ask that the agent consult the knowledge for judgements and order; they do not ask for a written job and reason per pair. | DJAI-513, DJAI-524 and DJAI-526 |
| sets.hear-the-joins-in-a-row | NO LINK (matches) | DJ-BRAIN says to hear it straight through and all joins in a row; the bar windows are added detail. | docs/DJ-BRAIN.md |
| sets.choice-before-technique | SUPPORTED | Both pages say to choose the song or story first and solve the join afterwards, including the beginner-mistake point. | <https://www.digitaldjtips.com/how-to-choose-tracks-ferry-corsten/> <https://www.digitaldjtips.com/the-only-five-dj-transitions-youll-ever-need/> |
| sets.look-three-ahead | NOT READABLE | Host www.researchgate.net: Page blocked; search extract shows an interview study of 11 DJs but is silent on early signs and smooth turning. | <https://www.researchgate.net/publication/221441338_DJs'_perspectives_on_interaction_and_awareness_in_nightclubs> |
| sets.waves-in-a-long-set | PARTLY | Both figures are on the pages, but the 2 to 4 drops there are 15 to 30 minute lulls, not one-song rests; same tempo, the hour threshold and the under-ten rule are not there; "French" is only "living in Paris". | <https://djtechtools.com/2010/07/25/the-time-line-of-a-dance-floor/> <https://www.digitaldjtips.com/why-djing-is-like-sex-or-when-to-play-your-best-tunes/> |
| sets.one-level-at-a-time | PARTLY | Paper supports smaller steps than shuffled and even steps over most-similar, on timbre ordering of 2-minute excerpts; energy, the one-level threshold and the once-a-set surprise are not in it. | <https://archives.ismir.net/ismir2013/paper/000210.pdf> |
| sets.hide-the-tempo-journey | NOT READABLE | Host www.steezminimag.com, musictech.com: Both pages unreachable; search extracts silent on the 60 to 130 BPM remark (a different page mentions beginning, middle and end). | <http://www.steezminimag.com/2015/06/30/dj-jazzy-jeff-full-interview/> <https://musictech.com/features/jazzy-jeff-interview/> |
| sets.one-surprise-on-safe-ground | NOT READABLE | Host www.vibe.com: Page blocked; search extract silent on the quoted wording (related remarks that a curveball needs setup). | <https://www.vibe.com/music/music-news/anatomy-of-dj-red-bull-interviews-635649/> |
| sets.story-in-three-parts | SUPPORTED | Preprint has the 99 listeners, the 1.9 point story-coherence gain and no detectable gap from a human DJ. | <https://arxiv.org/html/2610.33434v1> |
| sets.key-is-not-the-order | PARTLY | Closer in sound, tempo and loudness but not key, 2.5 percent transposed and the key-change tip are there; energy as an ordering quality is measured in neither paper. | <https://archives.ismir.net/ismir2013/paper/000210.pdf> <https://archives.ismir.net/ismir2020/paper/000352.pdf> <https://www.digitaldjtips.com/know-what-to-play-next/> |
| sets.mixed-list-order-first | SUPPORTED | The teacher says order decides, counting to the 1 is the most mixing needed, old song out at once or by quick fade. | <https://www.digitaldjtips.com/mix-multi-genre-party-set/> |
| sets.bridge-by-energy-and-element | PARTLY | Energy rating 1 to 5, mood and element tags and the cross-genre point are there; the unless rule about unequal energy is not. | <https://www.digitaldjtips.com/how-to-be-a-genre-fluid-dj/> |
| sets.anchor-tempos | SUPPORTED | Page gives 110, 128 and 150 as anchors and the 150 example as the most mellow, with density as the cause. | <https://www.digitaldjtips.com/energy-vs-tempo/> |
| sets.odd-one-out | NO LINK (partly) | DJ-BRAIN only says to place difficult and odd songs first; the four places and the clean start are not in it. | docs/DJ-BRAIN.md |
| sets.all-alike | PARTLY | Page supports only that energy differs from tempo (by density); the other levers are own reasoning, as the entry says. | <https://www.digitaldjtips.com/energy-vs-tempo/> |
| sets.near-twins | NOT READABLE | Host radioinsight.com: Page blocked; search extract silent on any figure; the pairing idea is own reasoning, as marked. | <https://radioinsight.com/blogs/243230/about-artist-separation-again/> |
| sets.sure-and-new | SUPPORTED | Page has known-versus-unknown, getting attention first, remixes of known songs and peaks and troughs. | <https://www.digitaldjtips.com/what-separates-good-from-great-djs/> |
| sets.read-the-floor | PARTLY | Watching patterns, edges and the 600-DJ answer are there; "people come closer" and the two-or-three-misses recovery rule are not. | <https://www.digitaldjtips.com/what-separates-good-from-great-djs/> <https://www.digitaldjtips.com/2013/06/5-essential-tips-for-playing-a-great-warm-up-set/> |
| sets.warm-up | SUPPORTED | Page says familiar, lower energy and tempo, no peak or next DJ hits, watch the first keen group, floor need not be full. | <https://www.digitaldjtips.com/2013/06/5-essential-tips-for-playing-a-great-warm-up-set/> |
| sets.when-to-peak | PARTLY | Timing, waves and the closing 15 minutes are on the page; it puts one calmer track between waves, not 'one or two'. Changed from SUPPORTED by the second reader's check. | <https://www.digitaldjtips.com/why-djing-is-like-sex-or-when-to-play-your-best-tunes/> |
| sets.whole-night | PARTLY | Twice the music, parts of the night, waves and changing people are there; using long tracks to rest and look at the floor is not. | <https://www.digitaldjtips.com/3-tips-for-playing-long-dj-sets-like-a-pro-from-john-00-fleming/> <https://www.digitaldjtips.com/what-separates-good-from-great-djs/> |
| showcase.judged-3style | NOT READABLE | Host www.redbull.com: Event page returns a script shell with no text. Search extract: silent on length, genres and weights. The same weights appear in the repo scratch doc from a different page. | <https://www.redbull.com/mea-en/events/red-bull-3style-lebanon-finals/red-bull-3style-lebanon---international-champions> |
| showcase.judged-dmc | PARTLY | Rules page lists the four judged areas. Six minutes, showing both scratching and juggling as one piece, and point differences or a national final calling criteria a loose guide are not on it. | <https://www.dmcdjchamps.com/rules> |
| showcase.judged-ida | PARTLY | Six-minute show category, any equipment, musicality and originality, 90 s scratch round are on the page. Jury-picked beat, no tempo change and a technical category are not; page says scratching/juggling are important but not the main aspect, softer than 'must still carry it'. | <https://idaworldofficial.com/rules/> |
| showcase.sections-with-energy | SUPPORTED | Interview gives section drawing with energy, no flat-out set, recharge near minute 10 of 15 before the finale; champion 2012 and judge. | <https://djtechtools.com/2015/02/19/four-color-zack-interview-red-bull-thre3style-world-champion-judge/> |
| showcase.idea-before-skill | SUPPORTED | Team champions rank surprising ideas above skill; the second page names not going beyond battle breaks and anthems as the biggest mistake seen. | <https://www.digitaldjtips.com/5-tips-for-building-a-winning-dj-routine-from-dmc-champs-dj-angelo-jfb/> <https://www.digitaldjtips.com/how-to-win-dj-competitions-contests/> |
| showcase.one-world | PARTLY | Cohesion through dug-out material that belongs together is on the page; the list theme/words/instrument/key/era and removing a good outsider are additions not marked as ours. | <https://www.digitaldjtips.com/5-tips-for-building-a-winning-dj-routine-from-dmc-champs-dj-angelo-jfb/> |
| showcase.simple-enough-to-follow | PARTLY | Zack prefers simple understandable routines (said of tone play) and champs balance DJs and non-DJs; hearing original then change then result, one change at a time, is on neither page. | <https://djtechtools.com/2015/02/19/four-color-zack-interview-red-bull-thre3style-world-champion-judge/> <https://www.digitaldjtips.com/5-tips-for-building-a-winning-dj-routine-from-dmc-champs-dj-angelo-jfb/> |
| showcase.no-trick-twice | NOT READABLE | Host www.dmcworld.net: Page blocked; search found nothing on not repeating a technique. | <https://www.dmcworld.net/features/mr-switch/> |
| showcase.cut-and-polish | PARTLY | Dropping unexciting sections and optimising everything are on the two readable pages. The 2018 winner and Hedspin claims are unreadable (search: Hedspin kept changing bits, silent on removing; Damianito silent); levels/cues/rehearse not on readable pages. | <https://www.digitaldjtips.com/5-tips-for-building-a-winning-dj-routine-from-dmc-champs-dj-angelo-jfb/> <https://djtechtools.com/2015/02/19/four-color-zack-interview-red-bull-thre3style-world-champion-judge/> <https://mightymastermind.com/favourites/dj-damianito-2018-red-bull-3style-world-champion> <https://dailyhive.com/vancouver/interview-red-bull-thre3style-world-champ-hedspin> |
| showcase.clean-under-pressure | NOT READABLE | Host djlifemag.com: Page blocked; search extract silent on one mistake costing the win. | <https://djlifemag.com/2024/10/dj-knockers-my-dmc-journey-interview/> |
| showcase.silence-is-a-tool | PARTLY | Silence learned from Miles Davis and DJs not knowing when to stop are on the page; leaving a beat or bar empty is not. | <https://www.digitaldjtips.com/mix-master-mike-interview-you-got-to-grab-the-mic-rough-them-up/> |
| showcase.own-voice | PARTLY | Being true to own style, ignoring trends/judges and shaping identity are on the pages; 'study winners' structure and standards' is not. | <https://www.digitaldjtips.com/5-tips-for-building-a-winning-dj-routine-from-dmc-champs-dj-angelo-jfb/> <https://www.digitaldjtips.com/mix-master-mike-interview-you-got-to-grab-the-mic-rough-them-up/> |
| showcase.three-genres-with-a-reason | NOT SUPPORTED | The page is about genre-fluid sets (energy, mood, elements tags); it gives no rule that each crossing needs an audible reason, no link to originality scoring, and not the list of reasons. | <https://www.digitaldjtips.com/how-to-be-a-genre-fluid-dj/> |
| showcase.wordplay-kinds | NOT READABLE | Host musicbydjnelson.wordpress.com, blog.pulsedj.com: Both pages blocked. Search extract of the second mentions wordplay over a prominent hook at any tempo gap; silent on the four kinds, their order and cutting. | <https://musicbydjnelson.wordpress.com/2018/08/01/wordplay-transitions/> <https://blog.pulsedj.com/open-format-djing> |
| showcase.tone-play-how | PARTLY | Real notes only, out of key is worst, one-note pitched pads and A-Trak are on the pages. Interval/rhythm/2-4 bar/arrive-on-1 steps are not; Zack says he rejects altering notes, which the entry offers as an equal route. | <https://djtechtools.com/2016/06/19/new-turntablism-trick-midi-mapped-tone-play-cue-points/> <https://djtechtools.com/2015/02/19/four-color-zack-interview-red-bull-thre3style-world-champion-judge/> |
| showcase.juggle-loop | NOT READABLE | Host www.djvibe.com, greenhitz.com: Both pages blocked; searches silent on the tempo range and these sites (general sources agree two copies and halving the loop). | <https://www.djvibe.com/learn/advanced/beat-juggling> <https://greenhitz.com/blog/beat-juggle-two-copies-track-cdjs> |
| showcase.juggle-strobe | PARTLY | Eighth offset, alternate cutting and holding in a chase are on the pages; 'walk on through the bar' and ending in time are not, and the second page says the trick works on vocals, against the unless. | <https://www.ttm-dj.com/ttm-chp-2-backspin/> <https://www.attackmagazine.com/technique/tutorials/six-bounce-to-new-track-tricks-to-try-in-live-12-2/> |
| showcase.juggle-breakdown | PARTLY | Steve Dee credit, different hits from each record and holding a record are on the ttm page; pausing/pushing/chasing, half-speed and return on the 1 are on the blocked forum or nowhere readable. | <https://forum.djtechtools.com/showthread.php?t=72972> <https://www.ttm-dj.com/ttm-chp-2-backspin/> |
| showcase.juggle-as-music | NO LINK (not found) | The scratch doc has nothing on juggle structure, 16-32 bars, block sizes or break choice; it only says juggling is not built. Entry calls lengths its own. | docs/SCRATCH-KNOWLEDGE.md |
| showcase.scratch-solo-shape | NO LINK (partly) | Doc supports eighth-based strokes and a long released forward ending a phrase (not a 'word'); phrase order is labelled own; figure mixing, pitch change and rests are not in the doc. | docs/SCRATCH-KNOWLEDGE.md |
| showcase.quick-mix | NOT READABLE | Host www.mixgraph.io: The page carrying 30-90 s and two cues is blocked (search extract agrees on those and on cuts, as working convention; silent on the rest). The readable page only covers dropping on the one or four. | <https://www.mixgraph.io/glossary/quick-mix> <https://www.digitaldjtips.com/2020/04/dropmix-like-a-pro-hip-hop-dj/> |
| showcase.live-remix | SUPPORTED | One element per song, tease and reveal on phrase lines, stems with new drums under old or ballad songs, testing vocals over beds and fading surprise are on the two pages. | <https://virtualdj.com/articles/how-to-create-live-mashups-that-hit-hard> <https://www.digitaldjtips.com/stems-live-redrums/> |
| showcase.presence | PARTLY | Engaging the crowd, letting a record play and stage presence are on the pages; look up/show hands/laptop and 'judged in every format' are not (IDA show block names no presence). | <https://www.digitaldjtips.com/mix-master-mike-interview-you-got-to-grab-the-mic-rough-them-up/> <https://www.digitaldjtips.com/how-to-win-dj-competitions-contests/> |
| showcase.clean-against-winning | PARTLY | Most questions come from the two pages; 'each move used once' and 'finalists can all beatmatch' are on neither. | <https://www.digitaldjtips.com/5-tips-for-building-a-winning-dj-routine-from-dmc-champs-dj-angelo-jfb/> <https://djtechtools.com/2015/02/19/four-color-zack-interview-red-bull-thre3style-world-champion-judge/> |
| songs.know-it-before-placing-it | NO LINK (matches) | Rows require full analysis before editing and that missing or unsure data stay explicit. | DJAI-046, DJAI-006 and DJAI-348 |
| songs.lyrics-name-the-sections | NO LINK (matches) | Rows say lyrics are core to section naming, match words in the uploaded file, never copy other-release times. | DJAI-047, DJAI-365, DJAI-483, DJAI-070 and DJAI-018 |
| songs.energy-is-felt | NO LINK (matches) | DJAI-071 and section 3 support reading energy from several cues and not from tempo; the two-reference-songs check is added. | DJAI-071 and docs/PRODUCER-KNOWLEDGE.md (section 3) |
| songs.section-names-are-guesses | NO LINK (matches) | Handover figures match: high 15, medium 17, low 18. | docs/handover/2026-12-22.md |
| songs.no-voice | WRONG (partly) | The cited page shows instrumentals side by side (a couple, a vocal, a couple more), against 'not beside another instrumental'; the ledger rows do not carry that order rule either (DJAI-144 judged one generated bridge). Changed from PARTLY by the second reader's check. | <https://www.digitaldjtips.com/how-to-choose-tracks-ferry-corsten/> |
| transitions.bass-swap-eight | PARTLY | Swap at bar 4 of 8 and two basses sounding worse are there; the claim that incoming mids and highs need little change after the swap is not, and the page's same-genre, same-tempo condition is left out | <https://www.digitaldjtips.com/the-only-five-dj-transitions-youll-ever-need/> |
| transitions.long-blend-room | PARTLY | Page only says these genres often lack long open passages (the entry admits this); 16+ bars, one side in front, shortening to 8 or 4 are not on it | <https://www.digitaldjtips.com/the-only-five-dj-transitions-youll-ever-need/> |
| transitions.keep-the-level | NO LINK (matches) | 181 seams, 5 sets, median 0 to -0.9 LU, p10 -1.7 to -5.1 agree; DJAI-295 agrees; the mid-crossfade sag explanation is not measured | docs/TRANSITION-STUDY.md, DJAI-144 and DJAI-295 |
| transitions.leave-low-end-first | NO LINK (matches) | Outgoing bass far down with voice and melody up, and incoming bass often late, both agree with section 4 medians (nobody listened) | docs/TRANSITION-STUDY.md (section 4) |
| transitions.vary-the-shape | NO LINK (matches) | Zone spread 8 to 12 bars and top family share 57 percent agree; 'not the same for neighbouring joins' is advice beyond the measure | docs/TRANSITION-STUDY.md (section 4) |
| transitions.doing-nothing | PARTLY | Page is about leaving a track alone between transitions and FX being easy to overdo; choosing the plain join and the 'pair already fits' case are not on it | <https://www.digitaldjtips.com/doing-nothing-between-transitions/> |
| transitions.cut-on-the-one | PARTLY | Stop/start on phrase timing with a recognisable or dramatic opening is there; 'end of a sung line', two busy arrangements and the mid-word / much-lower-level exclusions are not | <https://www.digitaldjtips.com/the-only-five-dj-transitions-youll-ever-need/> |
| transitions.end-to-end | PARTLY | Let it end or fade yourself onto a phrase start is there; the exclusion of long fades and quiet codas is not (the page's own demo starts after a fade-out) | <https://www.digitaldjtips.com/the-only-five-dj-transitions-youll-ever-need/> |
| transitions.echo-out | PARTLY | Echo timed to the incoming tempo is there; the page brings the next track in while the long tail still repeats on its beats, not after it dies; dense-mix, key and 'used recently' exclusions are not on it | <https://www.digitaldjtips.com/echo-out-any-bpm/> |
| transitions.filter-move | NOT READABLE | Host www.native-instruments.com: Proxy refused; search extract agrees on high-passing the incoming track and opening it, silent on the exclusions and the phrase-line finish | <https://www.native-instruments.com/blogs/blog/dj-transitions> |
| transitions.loop-to-make-room | NOT SUPPORTED | The cited page says nothing at all about looping; loop lengths and exit on a phrase line have no support there | <https://www.digitaldjtips.com/the-only-five-dj-transitions-youll-ever-need/> |
| transitions.slam-needs-setup | NOT READABLE | Host dj.studio: Proxy refused; search extract mentions slams as an abrupt switch, silent on needing a build or a heavy first beat | <https://dj.studio/blog/basic-transition-techniques> |
| transitions.drop-swap | NO LINK (matches) | 1 to 3 bar kick gap and 3 to 11 percent agree | docs/TRANSITION-STUDY.md (sections 3 and 4) |
| transitions.half-double-time | PARTLY | Half/double pairs and two-bars-to-one counting are there, DJAI-073/076 agree; 'grooves do not agree' exclusion and no stretch needed are not on the page | <https://www.digitaldjtips.com/how-to-mix-using-half-time-and-double-time-bpms/> |
| transitions.tempo-step | PARTLY | Gradual shared steps and songs with tempo changes are there; the voice claim is not, and the page even allows a fast keylocked ride under a final chorus, against the unless/because | <https://www.digitaldjtips.com/how-to-change-tempo-dj-sets/> |
| transitions.big-gap-breath | NO LINK (matches) | 14 joins, 13 drums pulled, median 4.5 bars, 11 on the incoming voice agree; DJAI-304 supports the no-ramp, no-loop limit | docs/TRANSITION-STUDY.md (section 5) and DJAI-304 |
| transitions.wordplay | NO LINK (matches) | About 6 to 8 of 62 routine seams, long play 1 of 16, under 0.25 s agree; honestly marked judgement | docs/TRANSITION-STUDY.md (section 6) |
| transitions.set-arc | NOT READABLE | Host dj.studio: Proxy refused; search extract agrees on planned rises and releases, silent on keeping bold joins for the peak; DJAI-059 matches the limit | <https://dj.studio/blog/anatomy-great-dj-mix-structure-energy-flow-transition-logic> |
| transitions.small-steps-by-song | PARTLY | Energy over genre labels, remixes, drum patterns and acapellas are there; staying a few songs and the stop-and-restart for marked moments are not | <https://www.digitaldjtips.com/how-to-be-a-genre-fluid-dj/> |
| transitions.wedding-moments | NOT READABLE | Host www.weddingwire.com: Proxy refused; search extract silent on 15-minute turns, one to three slow songs and couple-chosen ceremony songs | <https://www.weddingwire.com/wedding-ideas/wedding-music-rules> |
| transitions.gulf-arabic-bridge | NOT READABLE | Host www.digitalrenaissance.education: Proxy refused; search extract agrees on percussion break, instrumental loop and filtering melody, silent on drift of old recordings | <https://www.digitalrenaissance.education/magazine/mixing-techniques-every-dj-in-the-uae-should-master> |
| transitions.regular-first | NO LINK (matches) | Intro under chorus 2, gradual bass over 8 bars, riser and echo, 10 BPM and metre limits agree with 521/057/055/053/073 | DJAI-521, DJAI-501, DJAI-057, DJAI-055 and DJAI-002 |
| transitions.leave-in-chorus-two | NO LINK (partly) | Order, 8-bar (or 4) overlap, never into the next verse, no moved section agree; the no-second-chorus fallback is in none of the listed ids | DJAI-482, DJAI-003, DJAI-050, DJAI-054, DJAI-090 and DJAI-230 |
| transitions.meet-in-the-middle | NO LINK (matches) | Middle tempo, 10 BPM ceiling, there by chorus 2, slow return and the 130/140 example agree | DJAI-053 and DJAI-005 |
| transitions.big-gap-effect | NO LINK (matches) | No bridge beat, effect, land on the 1 at own tempo agree with 304; 144 has the 'random' wording; the 10 BPM threshold comes from DJAI-053, not listed | DJAI-304 and DJAI-144 |
| transitions.intro-under-a-voice | NO LINK (partly) | DJAI-144 rejected a generated tempo-ride bridge as instrumental on instrumental, and 054 only says an instrumental intro never doubles a voice; neither orders a sung part under every intro nor the move or short-join fallback | DJAI-144 and DJAI-054 |
| transitions.place-before-technique | PARTLY | 103 listeners, 12 pairs, 4.8 to 5.6, human 6.7 agree; the 2-to-5 rescue is only two seeds rated by DJ listeners, the better cue points were not chosen by voice alone, and place-first ordering is inference | <https://arxiv.org/html/2610.33434v1> |
| transitions.phrases-measured | SUPPORTED | 1,557 mixes, 20,765 transitions, 127 BPM, peaks every 32 beats; second paper puts switch points at the start of a 4-bar period with novelty, from DJ interviews | <https://archives.ismir.net/ismir2020/paper/000352.pdf> <https://arxiv.org/pdf/2007.08411> |
| transitions.no-single-right-place | PARTLY | 40/74/86 percent within 1/8/16 bars agree; 'seldom the exact bar' overstates (about 24 percent are identical) and 'same end of a section' is not in the paper | <https://archives.ismir.net/ismir2020/paper/000352.pdf> |
| transitions.double-drop | NOT READABLE | Host dj.studio: Proxy refused; search extract agrees a double drop aligns heavy parts, silent on one track keeping the bass | <https://dj.studio/blog/mix-drum-and-bass> |
| transitions.tone-play | PARTLY | Page (now readable) explains pitched cue points playing the coming melody; 'two bars or less', the exclusions and the recognition argument are not on it | <https://djtechtools.com/2016/06/19/new-turntablism-trick-midi-mapped-tone-play-cue-points/> |
| transitions.drop-on-the-four | SUPPORTED | One beat early on the four, snare, overlap during the beat, timing room, early vocals, drop on the one otherwise: all on the page | <https://www.digitaldjtips.com/2020/04/dropmix-like-a-pro-hip-hop-dj/> |
| transitions.acapella-bridge | PARTLY | Bridge method and copying tempo and beatgrid are there; page says software can analyse an acapella's key, so copying key is not supported; phrase line and 'covers another voice' are not on it | <https://www.digitaldjtips.com/how-to-dj-with-acapellas/> |
| vocals.thin-before-the-voice | NOT READABLE | Host www.soundonsound.com, www.izotope.com: Both pages blocked. search extract silent on dropping parts just before a vocal line returns; the one technique it shows for the second page is all instruments out with the voice alone, which the house limit forbids. | <https://www.soundonsound.com/techniques/mix-rescue-strong-arrangements> <https://www.izotope.com/en/learn/vocal-production-tips-6-ways-to-create-magic-vocal-moments> |
| vocals.fill-into-the-voice | NOT READABLE | Host www.musicradar.com: Page blocked. search extract silent on a fill before the voice and clearing it before the pickup. | <https://www.musicradar.com/how-to/6-essential-build-up-edit-and-fill-tricks> |
| vocals.reverse-reverb-lead-in | NOT READABLE | Host musicradar.com, www.soundonsound.com: Both pages blocked. search extract agrees on medium room near 1.5 s and needing a gap; silent on poor stems, once per set, and filtering. | <https://musicradar.com/how-to/reverse-reverb> <https://www.soundonsound.com/techniques/creating-reverse-reverb> |
| vocals.pickup-and-breath-stay | NO LINK (partly) | Doc (T4) holds keeping the pickup and protecting it from effect tails; it has no rule to cut before the breath or turn a loud breath down. | docs/PRODUCTION-KNOWLEDGE.md |
| vocals.early-is-normal | NOT READABLE | Host reference-global.com: Page blocked. search extract agrees on 88,357 tracks, early onsets on beats 1 and 3, rap later; silent on duple-meter/mostly Western scope. | <https://reference-global.com/article/10.5334/tismir.278> |
| vocals.second-half-onset-is-pickup | NO LINK (partly) | Ledger row 054 holds second-half onset = pickup, but only as an implementation fix in the status column; the check of lyric/drums exception is not in either row. | DJAI-054 and DJAI-016 |
| vocals.indian-late-start | PARTLY | Late start and compression to fit the cycle, smaller deviation near sam/khali, two-performance comparison are there; 'stretched' and the cut/handover advice are not. | <https://arxiv.org/html/2503.21142v1> |
| vocals.lead-phrase-lands-on-one | NOT READABLE | Host digitabla.com, www.swarganga.org: Both pages blocked. search extract agrees (first site) that the phrase builds up to sam and definitions vary; the second calls it the opening line, which the unless covers. | <https://digitabla.com/reference/compositional-forms/mukhra-mohra/> <https://www.swarganga.org/glossary/46/Mukhda> |
| vocals.free-voice-has-no-grid | NOT READABLE | Host en.wikipedia.org: Page blocked. search extract agrees layali is unmetered maqam improvisation leading into a mawwal; silent on looping or intro advice. | <https://en.wikipedia.org/wiki/Layali> |
| vocals.stretched-line-moves-the-cut | NO LINK (not found) | The named study holds nothing on melisma, held words past the bar line, or Gulf/Arabic timing; only a general phrase-end cut suggestion. | docs/TRANSITION-STUDY.md |
| vocals.cut-in-the-gaps | NOT READABLE | Host www.soundonsound.com: Page blocked. search extract agrees on a few ms fades, 30-100 ms inside a breath, noise hides edits; silent on the ranked order of places. | <https://www.soundonsound.com/techniques/vocal-comping-editing> |
| vocals.cut-in-a-held-note | NOT READABLE | Host www.soundonsound.com: Page blocked. search extract silent on sustained vowels and one-or-two-cycle fades for voice. | <https://www.soundonsound.com/techniques/vocal-comping-editing> |
| vocals.join-under-a-hit | NOT READABLE | Host www.soundonsound.com: Page blocked. search extract (sister article on the same site) agrees a drum hit masks a join; silent on this page. | <https://www.soundonsound.com/techniques/vocal-comping-editing> |
| vocals.never-two-voices | NO LINK (partly) | One voice at a time matches 004 and 360 (move, duck, shorten); counting ad-libs, shouts and tails is in neither row. | DJAI-004 and DJAI-360 |
| vocals.let-the-line-finish | NOT READABLE | Host www.mixgraph.io: Page blocked. search extract silent on taking turns by phrase. | <https://www.mixgraph.io/learn/vocal-mixing-guide> |
| vocals.singing-up-to-the-seam-is-normal | NO LINK (matches) | 72-97 % at exit, 88-94 % at entry and the failed overlap detector all match the study. | docs/TRANSITION-STUDY.md |
| vocals.voice-over-instrumental-fit | PARTLY | Readable page gives compatible key, about 5 BPM, grid from the full song, obvious start point. Not on it: only one melody, drum-only and rap exceptions (second page blocked). search extract on the second page agrees loosely on not stacking conflicting melodies. | <https://www.digitaldjtips.com/how-to-dj-with-acapellas/> <https://www.musicradar.com/tuition/tech/22-mash-up-tips-33726> |
| vocals.make-room-under-the-voice | NOT READABLE | Host www.mixgraph.io, www.musicradar.com: Both pages blocked. search extract silent on the two cited pages; other sites agree on cutting instrumental mids. | <https://www.mixgraph.io/learn/vocal-mixing-guide> <https://www.musicradar.com/tuition/tech/22-essential-arranging-tips-133898> |
| vocals.judge-stems-in-the-mix | NOT READABLE | Host www.soundonsound.com: Both pages blocked. search extract silent on judging in the finished mix and on warble growing with level change. | <https://www.soundonsound.com/techniques/case-study-evolving-world-stem-separation> <https://www.soundonsound.com/reviews/acon-digital-remix> |
| vocals.thin-or-watery-stem | NOT READABLE | Host dj.studio: Page blocked. search extract silent on adding the untouched mix underneath. | <https://dj.studio/blog/live-stem-separation-latency-artifacts-failsafes> |
| vocals.no-leftover-voice-in-intro | NO LINK (matches) | 489 (voice that is not verse 1 removed, verse 1 never loses voice) and 504 (accepted after faint voice removed) match. | DJAI-489 and DJAI-504 |
| vocals.throw-the-line-end | NOT READABLE | Host www.puremix.com: Page blocked. search extract agrees on a throw on a line-end word at lower level; silent on two beats of space and eighth-to-half note values. | <https://www.puremix.com/blog/chris-lord-alge-delay-throw-vocals> |
| vocals.keep-repeats-behind | NOT READABLE | Host www.soundonsound.com: Page blocked. search extract agrees on low-pass in the feedback loop and high-pass; silent on the send-level advice. | <https://www.soundonsound.com/techniques/six-practical-uses-delay> |
| vocals.tail-before-next-voice | NO LINK (matches) | Doc F3 says to end, duck or omit voice tails before the incoming pickup and allows a requested remix. | docs/PRODUCTION-KNOWLEDGE.md |
| vocals.shouts-and-ad-libs | NO LINK (differs) | DJAI-489 removes any voice in the opening that is not verse 1; the entry keeps a signature shout in intro bars. DJAI-155 says ignore MC shouts totally. | DJAI-155 and DJAI-489 |
| vocals.one-lead-at-a-time | SUPPORTED | Page gives one main element per song, contrast, phrasing before tempo, and that a vocal one bar early sounds wrong. | <https://virtualdj.com/articles/how-to-create-live-mashups-that-hit-hard> |
