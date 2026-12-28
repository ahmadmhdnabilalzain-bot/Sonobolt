# Audit of the DJ's knowledge, 27 December 2026

Asked for by the owner (DJAI-526). What the DJ agent knows is the pool in `src/djai/lean/knowledge/`; what it is for and how a
decision uses it is in [`DJ-BRAIN.md`](DJ-BRAIN.md). `tests/test_lean_knowledge.py` reads the two tables below, so a rule that
falls out of the pool fails the build.

**Nothing here was judged by ear.** Rules and scores are advice. An entry with basis `owner` is what he said, not proof that
the engine does it.

## Result

| | Before | After |
|---|---|---|
| Entries | 266 | 302 |
| Topics | 11 | 13 |
| On the owner's word | 25 | 59 |
| Measured | 35 | 35 |
| Published standard | 7 | 7 |
| Practice (named practitioners) | 151 | 145 |
| Our own judgement | 48 | 56 |
| Entries about a whole set (stage `set`) | 0 | 49 |

15 entries were removed as duplicates or as advice no one here can act on, 51 were added, and the ones that disagreed with the
owner or with each other were narrowed (below).

All 515 ledger rows up to DJAI-529 were read. (Numbers 321 to 326 and 427 to 434 do not exist in the ledger, though some
code comments cite 427 to 433.)

| Kind of row | Rows |
|---|---|
| Current musical rules of the owner, table 1 | 118 |
| Musical, but replaced later, table 2 | 20 |
| Verdicts on one song or one render, used as cases at most: DJAI-034, DJAI-089, DJAI-236, DJAI-283, DJAI-289, DJAI-410, DJAI-414, DJAI-415, DJAI-416, DJAI-417, DJAI-418, DJAI-485, DJAI-494, DJAI-509 | 14 |
| How the engine measures, or recipes of the intro engine that was replaced: DJAI-017, DJAI-019, DJAI-021, DJAI-028, DJAI-044, DJAI-045, DJAI-062, DJAI-077, DJAI-371, DJAI-374, DJAI-375, DJAI-376, DJAI-379, DJAI-383, DJAI-393, DJAI-395, DJAI-397, DJAI-419, DJAI-420, DJAI-421, DJAI-422, DJAI-440, DJAI-441, DJAI-442, DJAI-444, DJAI-445, DJAI-446, DJAI-448, DJAI-452, DJAI-477, DJAI-490, DJAI-491, DJAI-523, DJAI-529 | 34 |
| Musical, waiting for his word: DJAI-088 | 1 |
| Product, legal, web, stems, work method: not in the pool | 328 |

## Table 1: his current musical rules

State before this audit: 23 in the pool, 6 partly, 73 missing, 16 contradicted by an entry. "Missing" means no
entry gave it as his rule; some had uncited advice in the same direction. All are cited now. Rows marked "later" came after this audit;
the last column is kept up to date, the counts above are those of 27 December, afternoon.

| Rule | Topic | Before | Entries now |
|---|---|---|---|
| DJAI-002 | transitions | partly | transitions.regular-first |
| DJAI-003 | structure | contradicted | transitions.leave-in-chorus-two |
| DJAI-004 | vocals | in the pool | listening.every-song-its-own, vocals.stretched-line-moves-the-cut, vocals.never-two-voices, vocals.tail-before-next-voice |
| DJAI-005 | transitions | missing | transitions.meet-in-the-middle |
| DJAI-006 | set order | missing | songs.know-it-before-placing-it |
| DJAI-007 | genre | in the pool | genres.mawwal-opening |
| DJAI-010 | set order | missing | sets.weigh-tempo-energy-key |
| DJAI-011 | intro | contradicted | intros.eight-bars-then-voice |
| DJAI-012 | intro | missing | intros.what-to-build-it-from, phrasing.loop-a-whole-musical-unit |
| DJAI-013 | intro | missing | intros.melody-leaves-room, intros.what-to-build-it-from |
| DJAI-014 | intro | in the pool | groove.keep-the-songs-own-kick |
| DJAI-015 | intro | missing | intros.eight-bars-then-voice, phrasing.carry-the-whole-pickup |
| DJAI-016 | intro | missing | intros.eight-bars-then-voice, intros.what-is-not-verse-one, phrasing.one-stays-with-the-groove, vocals.second-half-onset-is-pickup |
| DJAI-018 | structure | missing | songs.lyrics-name-the-sections |
| DJAI-020 | intro | missing | groove.leave-the-body-alone, phrasing.keep-the-songs-odd-bar |
| DJAI-025 | effects | missing | effects.switch-needs-a-gesture |
| DJAI-046 | set order | missing | songs.know-it-before-placing-it |
| DJAI-047 | structure | missing | songs.lyrics-name-the-sections |
| DJAI-050 | structure | missing | transitions.leave-in-chorus-two |
| DJAI-053 | transitions | missing | sets.ten-bpm-neighbours, transitions.meet-in-the-middle |
| DJAI-054 | structure | in the pool | transitions.leave-in-chorus-two, transitions.intro-under-a-voice, vocals.second-half-onset-is-pickup |
| DJAI-055 | transitions | in the pool | groove.one-bass-swap-on-a-phrase, transitions.regular-first |
| DJAI-056 | set order | missing | sets.rise-with-short-dips |
| DJAI-057 | transitions | missing | transitions.regular-first |
| DJAI-058 | effects | in the pool | effects.end-on-the-one |
| DJAI-059 | set order | contradicted | sets.direction-first, sets.weigh-tempo-energy-key, sets.last-song |
| DJAI-070 | structure | missing | songs.lyrics-name-the-sections |
| DJAI-071 | set order | missing | sets.no-calm-after-a-peak, songs.energy-is-felt |
| DJAI-072 | set order | missing | sets.rise-with-short-dips |
| DJAI-073 | set order | missing | sets.ten-bpm-neighbours, transitions.half-double-time |
| DJAI-075 | set order | missing | sets.two-minutes-a-song |
| DJAI-076 | structure | missing | transitions.half-double-time |
| DJAI-079 | set order | missing | sets.every-song-plays, sets.odd-one-out |
| DJAI-085 | effects | in the pool | effects.audible-but-under |
| DJAI-090 | effects | in the pool | effects.vary-by-join, transitions.leave-in-chorus-two |
| DJAI-113 | transitions | missing | harmony.dip-the-melody |
| DJAI-144 | transitions | missing | effects.audible-but-under, sets.worst-join-decides, transitions.keep-the-level, transitions.big-gap-effect, transitions.intro-under-a-voice |
| DJAI-146 | taste and judging | missing | sets.worst-join-decides |
| DJAI-155 | vocals | contradicted | scratching.off-until-approved, vocals.shouts-and-ad-libs |
| DJAI-230 | set order | missing | sets.direction-first, transitions.leave-in-chorus-two |
| DJAI-234 | set order | missing | sets.direction-first |
| DJAI-250 | scratches | partly | scratching.velocity-is-the-sound |
| DJAI-251 | scratches | missing | scratching.level |
| DJAI-252 | scratches | contradicted | levels.width-must-survive-mono |
| DJAI-253 | scratches | missing | scratching.short-build-into-the-one |
| DJAI-254 | scratches | missing | scratching.level, scratching.where-it-fits |
| DJAI-257 | scratches | in the pool | effects.sound-part-of-the-record, scratching.sound-from-the-next-song |
| DJAI-263 | scratches | missing | scratching.level |
| DJAI-264 | scratches | missing | scratching.rides-on-the-blend |
| DJAI-281 | scratches | missing | scratching.level |
| DJAI-282 | scratches | contradicted | scratching.hit-or-word, scratching.sound-from-the-next-song |
| DJAI-284 | scratches | missing | scratching.rides-on-the-blend |
| DJAI-285 | scratches | missing | scratching.rides-on-the-blend |
| DJAI-286 | scratches | missing | scratching.short-build-into-the-one |
| DJAI-287 | scratches | contradicted | effects.tune-the-pitched, scratching.level, scratching.short-build-into-the-one, scratching.sound-from-the-next-song |
| DJAI-294 | scratches | missing | scratching.sound-from-the-next-song |
| DJAI-295 | levels | missing | transitions.keep-the-level, transitions.big-gap-effect |
| DJAI-304 | transitions | contradicted | sets.every-song-plays, sets.simple-set-first, transitions.big-gap-breath, transitions.big-gap-effect |
| DJAI-343 | set order | missing | sets.two-minutes-a-song, sets.last-song |
| DJAI-348 | set order | missing | songs.know-it-before-placing-it |
| DJAI-349 | set order | missing | sets.every-song-plays |
| DJAI-360 | vocals | in the pool | vocals.never-two-voices |
| DJAI-365 | structure | missing | songs.lyrics-name-the-sections |
| DJAI-377 | effects | missing |  |
| DJAI-378 | effects | missing | effects.end-on-the-one, effects.keep-the-low-end-clean |
| DJAI-390 | intro | partly | phrasing.intro-order |
| DJAI-391 | intro | missing | phrasing.intro-order |
| DJAI-392 | intro | missing | phrasing.intro-order |
| DJAI-394 | effects | missing | phrasing.intro-order |
| DJAI-396 | effects | missing | effects.riser-length, effects.pick-by-song |
| DJAI-398 | scratches | missing | scratching.where-it-fits |
| DJAI-405 | effects | contradicted | effects.mute-only-with-something-in-it, effects.pick-by-song |
| DJAI-406 | intro | missing | intros.every-song-gets-one |
| DJAI-407 | taste and judging | missing | listening.every-song-its-own |
| DJAI-408 | effects | in the pool | effects.switch-needs-a-gesture, effects.pick-by-song |
| DJAI-413 | intro | contradicted | intros.every-song-gets-one |
| DJAI-435 | taste and judging | missing | effects.switch-needs-a-gesture, levels.mud-low-mids |
| DJAI-439 | effects | missing | effects.end-on-the-one, effects.riser-length, effects.pick-by-song |
| DJAI-447 | effects | contradicted | effects.mute-only-with-something-in-it |
| DJAI-449 | intro | partly | phrasing.search-the-whole-song |
| DJAI-450 | intro | missing | intros.every-song-gets-one |
| DJAI-457 | effects | missing | effects.vary-by-join |
| DJAI-467 | effects | in the pool | effects.end-on-the-one, effects.riser-length, effects.pick-by-song |
| DJAI-468 | structure | contradicted | groove.warp-only-what-drifts, groove.leave-the-body-alone |
| DJAI-469 | levels | missing | levels.intro-step-size |
| DJAI-471 | structure | missing | songs.no-voice |
| DJAI-478 | intro | in the pool | intros.eight-bars-then-voice, songs.no-voice |
| DJAI-479 | intro | partly | harmony.align-chord-cycle, intros.own-phrase-line, phrasing.loop-a-whole-musical-unit |
| DJAI-481 | intro | contradicted | genres.drumless-or-ballad, groove.leave-the-body-alone, intros.same-sound-world, intros.eight-bars-then-voice, intros.what-to-build-it-from, vocals.no-leftover-voice-in-intro |
| DJAI-482 | structure | missing | sets.every-song-plays, sets.two-minutes-a-song, transitions.leave-in-chorus-two, transitions.intro-under-a-voice |
| DJAI-483 | structure | missing | songs.lyrics-name-the-sections |
| DJAI-484 | intro | contradicted | intros.same-sound-world, intros.eight-bars-then-voice, intros.what-to-build-it-from, vocals.no-leftover-voice-in-intro |
| DJAI-486 | intro | in the pool | intros.keep-the-music, intros.what-to-build-it-from |
| DJAI-487 | intro | missing | intros.what-is-not-verse-one |
| DJAI-489 | vocals | in the pool | genres.mawwal-opening, intros.own-phrase-line, intros.what-to-build-it-from, intros.what-is-not-verse-one, vocals.no-leftover-voice-in-intro, vocals.shouts-and-ad-libs |
| DJAI-495 | taste and judging | in the pool | levels.level-is-measured, listening.phone-approval-scope |
| DJAI-496 | levels | in the pool | levels.one-published-level |
| DJAI-497 | intro | missing | intros.stray-hit-off-the-sixteenths |
| DJAI-498 | intro | missing | intros.stray-hit-off-the-sixteenths |
| DJAI-499 | levels | in the pool | levels.one-published-level, levels.level-is-measured |
| DJAI-500 | intro | contradicted | genres.drumless-or-ballad, groove.leave-the-body-alone |
| DJAI-501 | transitions | missing | sets.simple-set-first, transitions.regular-first |
| DJAI-504 | vocals | in the pool | vocals.no-leftover-voice-in-intro |
| DJAI-505 | intro | in the pool | harmony.dip-the-melody, intros.same-sound-world, intros.keep-the-music, intros.melody-leaves-room, intros.full-melody-under-a-chorus, levels.thin-the-melody-part-way |
| DJAI-506 | levels | in the pool | levels.thin-the-melody-part-way |
| DJAI-507 | intro | missing | intros.own-phrase-line |
| DJAI-508 | intro | in the pool | intros.own-phrase-line |
| DJAI-510 | taste and judging | missing | listening.every-song-its-own |
| DJAI-511 | intro | in the pool | intros.same-sound-world, intros.drum-break-is-not-a-hole |
| DJAI-512 | taste and judging | missing | listening.every-song-its-own |
| DJAI-513 | taste and judging | missing | sets.write-the-plan |
| DJAI-515 | intro | missing | intros.same-sound-world, intros.drum-break-is-not-a-hole, intros.what-to-build-it-from |
| DJAI-521 | transitions | contradicted | effects.pick-by-song, groove.one-bass-swap-on-a-phrase, groove.leave-the-body-alone, sets.simple-set-first, transitions.regular-first, transitions.intro-under-a-voice |
| DJAI-524 | taste and judging | missing | sets.write-the-plan |
| DJAI-526 | taste and judging | missing | sets.write-the-plan |
| DJAI-527 | taste and judging | partly | listening.maker-is-not-the-judge |
| DJAI-528 | genre | missing | genres.drumless-or-ballad, groove.added-kick-is-heard |
| DJAI-531 | intro | later | intros.melody-leaves-room, intros.full-melody-under-a-chorus, levels.thin-the-melody-part-way |
| DJAI-532 | intro | later | intros.own-phrase-line |
| DJAI-533 | taste and judging | later | intros.full-melody-under-a-chorus, levels.thin-the-melody-part-way, listening.every-song-its-own |
| DJAI-536 | taste and judging | later | levels.level-is-measured, listening.every-song-its-own, scratching.off-until-approved |
| DJAI-539 | set and order | later | sets.every-song-plays, sets.odd-one-out, sets.near-twins |
| DJAI-555 | scratches | later | scratching.off-until-approved, scratching.short-build-into-the-one, scratching.where-it-fits |

## Table 2: musical rows that were replaced

No entry may rest on one of these alone.

| Rule | Replaced by |
|---|---|
| DJAI-022 | DJAI-069 and 482 in a mix; for a single song see question 4 |
| DJAI-023 | DJAI-058 |
| DJAI-024 | DJAI-069 and 482 |
| DJAI-026 | DJAI-496 |
| DJAI-052 | DJAI-055, then 521 |
| DJAI-064 | DJAI-343 |
| DJAI-066 | DJAI-496 |
| DJAI-068 | DJAI-496 (its "never two basses" lives on in 055) |
| DJAI-069 | DJAI-482 |
| DJAI-074 | DJAI-343 |
| DJAI-091 | DJAI-304, and 155 for the MC |
| DJAI-092 | DJAI-438 |
| DJAI-235 | DJAI-304 |
| DJAI-237 | DJAI-285, then 304 |
| DJAI-256 | DJAI-294 |
| DJAI-347 | DJAI-496 |
| DJAI-364 | DJAI-496 |
| DJAI-372 | DJAI-478 and 481 |
| DJAI-380 | DJAI-405, 408 and 413 |
| DJAI-438 | DJAI-555: scratching is open to the agent once it is shown that he can do it |
| DJAI-443 | DJAI-468 |

## Conflicts inside the pool, and how each was settled

Order of authority: his latest word, then measured, standard, practice, judgement.

| # | The one side | The other side | Settled |
|---|---|---|---|
| 1 | `groove.one-bass-swap-on-a-phrase`: "hand it over by the seventh bar" (DJAI-055). `transitions.bass-swap-eight`: "exchange the basses on a bar line, around the middle". `transitions.leave-low-end-first`: "take the outgoing bass out a bar or two before it leaves" | DJAI-521: "the bass will start switching slowly throughout those 8 bars" | 521 for the regular transition; the others are for other blends only |
| 2 | `transitions.vary-the-shape`: "do not give neighbouring joins the same length, effect and structure"; `effects.vary-by-join` (DJAI-090) | DJAI-521: the first mixes use one technique | First mixes: same transition, only the riser's sound changes. Variety of shape waits |
| 3 | `transitions.long-blend-room`: "8 to 16 bars"; `genres.house-techno-long-blend`: "whole 8 or 16 bar phrases" | DJAI-003: within 4 to 8 bars, "never longer" | 8 bars at most, in every style |
| 4 | `phrasing.length-by-tempo-and-style`: "use 4, 8 or 16 bars ... under about 90 BPM 4 can be enough"; `genres.pop-voice-at-the-start`: "16 where the set needs a longer blend" | DJAI-481, 484, 011: exactly 8 | 8, always. The entry now only helps to read edits made elsewhere |
| 5 | `genres.drumless-or-ballad`: "Do not invent a beat" | DJAI-481: "if a song starts with verse one and it doesn't have a drum, we add a drum to it"; DJAI-500 | Rewritten to his rule, basis `owner` |
| 6 | `phrasing.a-cappella-opening` and `genres.pop-voice-at-the-start`: a known bare voice may stand without counted bars | DJAI-413, 450: every song gets an intro | 8 bars for these too |
| 7 | `phrasing.intro-order`: build the 8 bars up from kick alone | DJAI-484, 486: the song's own opening, with its music | Only for an intro built from a loop (his recipe of 4 December) |
| 8 | `genres.mawwal-opening`, `genres.dabke-opening`: "keep the solo whole ... or drop it whole" | DJAI-489: a voice in the opening that is not verse 1 is removed | Left out whole. Question 3 asks him |
| 9 | `vocals.thin-before-the-voice`: "full silence is the strongest form"; `transitions.slam-needs-setup`: "a short silence" | DJAI-405, 447: a bare gap was rejected; no gap over 50 ms | Something must keep sounding |
| 10 | `transitions.echo-out`: "drop the next song while the tail fades"; `vocals.echo-out-exit`: "let about four repeats sound" | DJAI-058: an effect ends exactly on the bar line | Repeats die inside the last bar; the second entry is removed |
| 11 | `transitions.set-arc`: "release then end clearly" after the peak | DJAI-059: "last song highest" | The arc holds only when something else than the straight climb is asked |
| 12 | `vocals.shouts-and-ad-libs`: "add no shout of our own without a reason in the music" | DJAI-155: "ignore MC shouts totally" | Never. (DJAI-295 mentions hype vocals for the bridge, "later"; the bridge was dropped by DJAI-304) |
| 13 | `vocals.never-two-voices`: "unless a planned mashup that the listener approves"; `vocals.two-voices-when`: 4 to 8 bars of two voices | DJAI-004, 360: never | No exception; the second entry is removed |
| 14 | `genres.arabic-tempo-drift`, `groove.warp-only-what-drifts`, `groove.keep-the-players-timing`: follow the player | DJAI-468: the whole song at one exact tempo | Every beat on the grid; the small timing between beats stays the player's |
| 15 | `transitions.big-gap-breath` left room for a carried loop | DJAI-304: no loop and no tempo ride across a gap | Ruled out in the entry; new `transitions.big-gap-effect` |
| 16 | `harmony.shift-limit`: "stop at two semitones" | The mixer allows one (`rules.SHIFT_MAX_SEMITONES`), and measured sets moved one | One |
| 17 | `harmony.fine-tuning`: "correct the difference in cents" | The engine cannot retune | Place songs tuned alike together |
| 18 | `scratching.phrase-lengths`: up to 4 bars | DJAI-287: only the last 1.5 to 2 s | His then; since 28 December 2026 no limit on length: "2 seconds or 20" |
| 19 | `scratching.sample-choice`: "an 'ah'" as a good sample | DJAI-282: no "ahh" or "yeah" samples; DJAI-294: the source is ours to choose | The songs' own voice or hits, no stock samples |
| 20 | `scratching.level`: "no source gives a level" | DJAI-263 (too loud), 281 (inaudible), 287 (best at equal loudness) | About as loud as the music; basis `owner` |
| 21 | `levels.width-must-survive-mono`: check every widening in mono | DJAI-252: "no one use mono" for the scratch | Not for a widened scratch. The bass check in mono stays |
| 22 | `levels.mud-low-mids` as a fault to fix | DJAI-435: he never complained about mud; the last bar is the issue | Advice only in an intro; the last bar wins |

### Removed entries

| Removed | Why, and where its content is |
|---|---|
| `transitions.two-voices` | same rule as `vocals.never-two-voices` |
| `transitions.effect-ends-on-one` | same as `effects.end-on-the-one` |
| `transitions.vary-effects` | same as `effects.vary-by-join` |
| `listening.level-by-meter` | same as `levels.level-is-measured` |
| `levels.low-end-gives-way-first`, `groove.incoming-may-arrive-without-bass` | five entries spoke of one bass exchange: `groove.one-bass-swap-on-a-phrase`, `transitions.bass-swap-eight` and `transitions.leave-low-end-first` stay |
| `phrasing.return-of-low-end-is-the-payoff` | same study as `effects.riser-must-pay-off` and `groove.build-then-bass-returns` |
| `transitions.loop-roll-build`, `transitions.spinback-brake` | `effects.roll-short-then-release`, `effects.spinback`, `effects.brake-and-tape-stop` |
| `vocals.echo-out-exit` | `transitions.echo-out`, `effects.echo-out-on-a-phrase-end` |
| `vocals.word-link` | `transitions.wordplay` |
| `transitions.acapella-over` | `vocals.voice-over-instrumental-fit` |
| `vocals.two-voices-when`, `vocals.same-language-masks-more`, `vocals.call-and-answer` | advice for two voices together, which never happens here |
| later, DJAI-537 and 544: `sets.room-between-big-moments` | `sets.waves-in-a-long-set` |
| later: `scratching.chop-juggle`, `scratching.delay-juggle` | `showcase.juggle-loop`, `juggle-strobe`, `juggle-breakdown`, `juggle-as-music` |
| later: `genres.amapiano-light-hand`, `levels.car-is-second-opinion`, `listening.next-room`, `short-sessions`, `again-next-day-away`, `same-passage-over-and-over`, `quiet-level` | weak, or advice for a person in a room; not replaced |
| after the second reader's check: `genres.eighties-gated-snare`, `genres.moombahton-tempo`, `groove.adani-count-by-ear`, `harmony.relative-mode`, `phrasing.surprises-are-rare`, `phrasing.length-by-tempo-and-style`, `showcase.scratch-solo-shape`, `scratching.jog-or-vinyl`, `scratching.jump-keeps-the-count`, `sets.hear-the-joins-in-a-row`, `vocals.free-voice-has-no-grid`, `effects.filter-resonance` | our own opinion without a source, or the page says otherwise; no decision needs them |
| after the full reading of 27 December: `levels.streaming-targets-differ`, `showcase.judged-3style`, `showcase.wordplay-kinds`, `showcase.three-genres-with-a-reason` | no readable page says it and no decision hangs on it; a shared word is covered by `transitions.wordplay` |

## Where the code disagrees with his rules

Found while reading; not changed here, because this session owns only the knowledge.

| Place | It does | He said |
|---|---|---|
| `mix/deck.py` `REGULAR` on this branch | the bass changes hands late, in part of the overlap | slowly across all 8 bars (521). Built as `bass_gradual` on `claude/dj-mind-20261227`, not merged here |
| `dj_mind.py` `candidates` | starts from the rulebook's choice and may play a short blend, filter fade or cut where a regular join is possible | first mixes: the regular transition only (521). It needs a "regular only" switch |
| `reason/rules.py` `bed_out_on_a_clash`, `Shape.bed_harmony_out`, `mix/keyclash.py` `KEY_HARD_DISTANCE` | on a strong clash the incoming melody leaves the overlap | lower it, "we don't want to remove it totally" (505, for the intro; 113 asks for EQ in the overlap) |
| `file_check.py` `HOLE_MS` = 150 | silence under 150 ms in the intro passes | 50 ms (447). The value may be needed for drum-only bars; then he or the ledger should say so |
| `file_check.py` `AFTER_RANGE_DB` = 3 either way | an intro up to 3 dB louder than the song passes | 0 to 3 dB under (469) |
| `standard_level.py` `RARE_LIMIT_DB` = 5 | a few hits may lose 5 dB | the ledger row of 496 says 3 dB at most |
| `cli.py` `run_set --minutes` | takes songs from the start of a rising order until the time is full, so the strongest ones are the ones left out | the strongest song is last (059). The app's `planning.plan_set` picks evenly and is right |
| `docs/DJ-REMAKE-ENERGY-POLICY.md` | an intro without any of the song's music, a separate snare roll, untouched song | 486, 468. The file is from October and out of date |

## Research, and what could not be done

This session's network refuses every site outside its short list, so **no page could be opened**. Web search gave extracts only,
and a source that was not opened is not cited (`KNOWLEDGE-POOL.md`). So the 49 entries for a set rest on the owner's rows, on
the measured studies already in this repository, on links that were opened in earlier sessions, and otherwise on our own
reasoning, marked `judgement`.

Pages worth opening once the network allows it, with what the extracts suggest:

| Page | Would support |
|---|---|
| `archives.ismir.net/ismir2013/paper/000210.pdf` (Kell and Tzanetakis) | order in real sets differs from chance, and timbre matters: a measured basis for neighbours that sound alike |
| `pmc.ncbi.nlm.nih.gov/articles/PMC12083803` | familiar and nostalgic songs raise the wish to dance: `sets.known-songs-hold-the-weak-places` |
| `www.digitaldjtips.com/miniset-method-music-free-lesson/` | groups of three to five songs: `sets.styles-in-short-runs` |
| `wepresent.wetransfer.com/stories/how-a-dj-chooses-the-last-song-of-the-night` | what DJs want of a last song: `sets.last-song` |
| `www.digitaldjtips.com/how-to-dj-warm-up-sets/` | `sets.opening-song` |

No study or named-practitioner source on the order of Gulf or Arabic sets was found, only booking pages.

## Questions for the owner

1. Your last word on 3 December was "no options for the mixes", but the app still lets the customer choose between low to high and high to low: keep that one choice, or always low to high?
2. On 22 December you said to keep the 2-minute limit; since then we measured that 31 of the 52 songs need longer to reach chorus 2 and would be left out: still keep it?
3. When an Arabic song opens with a free mawwal, should we leave it out and go straight to verse 1 after our 8 bars, or keep it?
4. Should a single finished song also get an 8-bar outro, as you asked in October, or only the intro?
5. One test song really changes speed in the middle: play only its first part, or leave such songs out of mixes?
