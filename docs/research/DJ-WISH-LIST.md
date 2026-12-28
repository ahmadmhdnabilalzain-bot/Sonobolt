# What the DJ misses in the booth

28 December 2026. I played the DJ: only the knowledge pool and what `dj.py` hands him, no internet, no paid call. Booth: `claude/booth-upgrade-20261227` at 9035d1c7 (with `main`).

**How.** 45 made-up songs (15 for each set, synthetic drums, bass, melody and a sung voice with words; mode, rhythm and metre known because I made them). For each set the order of 15 songs, and the full score of the hardest two minutes,
played in the booth, checked, rehearsed, and written again once. **Limits:** nobody listened; synthetic songs show whether the tools answer rightly, not how a mix sounds; one player, one day. What I tried and saw is marked *seen*.

**Count: 27.** 16 needed (6 wrong answers, 3 things that exist but he is not told, 7 missing), 11 nice.

## Needed

### Wrong answers: he acts on them and spoils the mix

| | What, and when I met it | On real gear | What it costs | Pool note |
|---|---|---|---|---|
| 1 | **Voice and melody are swapped in the column heads.** The sheet and the rehearsal say `D B M V`, the numbers come as drums, bass, voice, melody (`sheet.py:93`, `rehearse.py:430`; the order is `song.PARTS`). *Seen:* the voice alone at the start of a mawwal stands under M. | He hears who sings | Every decision about voices is made on the wrong column | `vocals.never-two-voices`, `vocals.one-lead-at-a-time` |
| 2 | **"Best repair" can break a join that fits.** *Seen:* two dabkes in the same mode on the same note were read as 10B and 5A, "6 steps apart", failed, and the repair was to move one a semitone away. Songs in quarter-tone modes get a major or minor key, some without even the `~`. (Synthetic songs; to be repeated on real ones.) | He hums the tonic | Arabic songs are parted or detuned for nothing | `harmony.maqam-no-wheel`, `genres.arabic-pitch` |
| 3 | **The rehearsal keeps silent about scratches and shots.** *Seen:* a score with a refused scratch was rehearsed over that very bar, and the text does not contain the word. The mawwal, thrown in as a shot, is missing from the beat table too. | He hears the scratch in the headphones | The most difficult part is only judged after a whole mix, one of six turns | `scratching.level`, `showcase.clean-under-pressure` |
| 4 | **The rehearsal lists words of a voice that is switched off.** *Seen:* `voice` at -60, column empty, and the words of both songs side by side. | He hears one singer | He takes out a join that is clean | `vocals.never-two-voices` |
| 5 | **A wrong score is accepted without a word.** *Seen:* unknown fields at the top of a score (`crossfader`, `drums`), a scratch pattern that does not exist and a fader point with three numbers all pass the score check. The scratch is then silent, and only the report on the finished mix says so. | A dead button is noticed at once | A turn, and a hole where the scratch should be | `showcase.clean-under-pressure` |
| 6 | **"human" makes clean scratches fail.** *Seen:* the same spec with human 0: 0 of 20 refused; 0.2 or 0.4: 15 of 20. The varied move ends before the fader shuts, so the way back "would be heard". | A hand varies and the fader follows it | He goes back to machine-like scratches, which the owner refused | `scratching.short-build-into-the-one`, `scratching.vary-the-strokes` |

### It exists, and he is not told

| | What, and when | On real gear | What it costs | Pool note |
|---|---|---|---|---|
| 7 | **Drum machine, sample bank, grid repair.** All three are built as commands; the text he gets names none, and his answer has no field to ask for them. Wanted: a darbuka loop under the mawwal and into the dabke, claps, a horn at the finale. | Drum pads and samplers are in reach | No percussion bridge between Arabic songs, no sound of his own | `transitions.gulf-arabic-bridge`, `genres.arabic-rhythm-family` |
| 8 | **The names of the scratches.** His text shows one, `chirp`. There are 15 techniques and 6 phrases; he learns the others only from a refusal. | They are in his hands | He writes everything as single moves, or not at all | `scratching.phrase-lengths`, `scratching.plain-over-clever` |
| 9 | **Repair in a rehearsal.** `rehearse(..., repair=True)` works; `dj.tried` never passes it on. Only after point 2 is mended. | | Rehearsals he need not spend | `transitions.place-before-technique` |

### Missing

| | What, and when | On real gear | What it costs | Pool note |
|---|---|---|---|---|
| 10 | **A juggle can never be signed.** *Seen:* two copies of a break, an eighth apart, with `kicks` and `basses` declared as meant: still `bar_phase` failed. `meant` has no word for it, and he may only hand in when every check passes. | It is the discipline itself | No juggling in the competition mix | `showcase.juggle-strobe`, `showcase.juggle-as-music` |
| 11 | **The notes of a tune, with their time.** For tone play he needs "this chorus is sung A, C, B, on beats 1, 1.5, 2". He gets a chord a bar and single notes to play from. | He knows the tune by heart | Tone play is guessing; I made a tune up | `showcase.tone-play-how`, `transitions.tone-play` |
| 12 | **Where kick and snare fall in a bar**, for each section, as 16 steps. The check reads it (`check_score.pattern`); he does not see it. | He hears the break | No juggle, chop or breakdown can be planned; rhythms cannot be compared | `showcase.juggle-breakdown`, `genres.arabic-rhythm-family` |
| 13 | **Metre and rhythm in the song list.** *Seen:* a six-eight song stands there as 110 BPM like any other; maqsum, saidi, Gulf and dabke look alike. A song in nine or three cannot be put on the grid at all (four beats a bar everywhere). | One bar of listening | A blend across metres; dances out of order | `sets.arabic-dances-stay-together`, `sets.odd-metre-corner`, `floors.turkish-nine` |
| 14 | **His whole set at a glance** after a run: length in minutes, for each stretch which songs sound and how loud, how many songs are really heard. He gets only faults. Bars must be turned into minutes by hand although the task is "ten minutes, 15 songs". | He plays it through once | Nobody sees a flat set, or that one song is inaudible | `listening.straight-through-first`, `sets.rise-with-short-dips` |
| 15 | **Singer, style, energy and year in the song list.** Title, tempo, key, length and loudness are there. | He knows his records | Two songs of one singer side by side; energy guessed from loudness, which the pool forbids | `sets.same-singer-apart`, `songs.energy-is-felt` |
| 16 | **The music makes room for a scratch or a shot.** `duck` listens to a play only (*seen:* refused for both). By hand it takes level points around every phrase. | One hand on the fader | Scratches too loud or buried, both refused by the owner before | `scratching.level` |

## Nice

| | What | On real gear | Pool note |
|---|---|---|---|
| 17 | A crossfader between two plays. Four bars of juggle took 124 level points | One hand | `showcase.juggle-loop` |
| 18 | The fader half open in a scratch (points with a level) | Normal | `scratching.fader-curve` |
| 19 | Kick, snare and hats apart. `kick` out alone is refused; `drums.hp` is the way round it | Stems of drums, or a filter | `groove.kick-out-before-the-drop` |
| 20 | One play at its own tempo, longer than a shot's 16 beats: a free voice over a drone, a slow voice over a fast beat | Sync off | `genres.mawwal-opening`, `showcase.live-remix` |
| 21 | Hold a note or a chord as a pad under a free voice | Freeze, or a looped slice | `genres.mawwal-opening` |
| 22 | The manual should say that `key` takes fractions. *Seen:* 0.5 gave 0.49 of a semitone. So songs tuned apart can be brought together; the key shown afterwards ignores the fraction | Fine pitch | `harmony.fine-tuning` |
| 23 | One bar count. *Seen:* "FAILED level_jump, bar 34: the level jumps from bar 6 to bar 7" | | |
| 24 | A click is named with the play that makes it. I needed three rehearsals to find mine | He mutes one channel | `listening.headphone-glitch-pass` |
| 25 | "Two basses" read finer than a beat, or it marks every fast flip between two decks | | `showcase.juggle-strobe` |
| 26 | "Not judged" in a rehearsal of a few bars should not read as "do not sign" (too few kicks in four bars is the normal case) | | |
| 27 | The time of each word on the sheet, not only of each line; it comes only with a rehearsal | He knows the line | `transitions.wordplay` |

## Knowledge I had and could not use

- **Juggling** (all four entries): points 10, 12, 17.
- **Tone play** beyond a made-up tune: point 11.
- **Arabic rhythms and modes:** the pool says to go by the rhythm heard and not to trust a key; the list gives no rhythm and a firm key: points 2, 13.
- **Percussion as a bridge**, `groove.borrow-the-songs-groove`: the drum machine exists but he does not know it: point 7.
- **Odd metres:** the pool says one clean cut on the 1. I did that; nothing told me that song was in six-eight.
- **Order of a set:** same singer apart, energy, known songs at the weak places: no facts for any of them: point 15.
- **`harmony.fine-tuning` is out of date:** it says the engine cannot retune a song. It can (point 22). I leave the entry as it is, because the pool is closed.
- **Anything that needs an ear:** "does it lift", "is the tune named", "does a hand do this". Known; it waits for the listener (DJAI-564).

## What worked well

Loops, part moves, tempo glides and jumps, shots at their own speed (the mawwal), filters and echoes did what I wrote. Kicks sat within 4 ms at every join. The refusals of the turntable say what to change. The lists of sounds and cue points can be used directly. Comparing ways of writing one join is the right tool.

## The three sets

| Set (15 songs) | Order by song idea | Hardest two minutes | Result after one revision |
|---|---|---|---|
| Arabic wedding | zaffa 92, tarab 72, reggaeton 96, maqsum 98, maqsum 100, saidi 102, mahraganat 105, Gulf 104, Gulf 108, six-eight 110, free mawwal, dabke 112, 118, 128, pop 126, anthem 130 | Gulf 104 to 108, clean cut into six-eight, free mawwal over a held bass note, dabke 112, 118, 128. 132 s, 7 songs | not signable: one click, from my own bass loop |
| Open-format club | rap 90, 94, reggaeton 96, R and B 98, dancehall 100, funk 102, Afrobeats 104, amapiano 112, pop 118, house 122, 124, 126, 128, trap 140, drum and bass 174 | R and B 98, Afrobeats 104, amapiano 112, house 122, a pop voice over house, echo out and drop at 174. 122 s, 6 songs | not signable: a rub in the amapiano join, two level steps; a further revision should mend them |
| Showcase | break 90, rap 92, 94, 96, soul 98, funk 100, dancehall 102, Afro 104, electro 112, disco 118, house 122, techno 128, trap 140, drum and bass 174, closing hit 126 | chorus with two scratch phrases, delay juggle, tone play over the break, the theme drops at 100, two quick songs, build, closing hit at 126. 108 s, 6 songs | with the juggle never signable (point 10); without it every check of the mix passes, one scratch is still refused (point 6) |

The mawwal is part of the tarab song, so the wedding has 15 songs. Scores and song generator were scratch work and are not in Git.
