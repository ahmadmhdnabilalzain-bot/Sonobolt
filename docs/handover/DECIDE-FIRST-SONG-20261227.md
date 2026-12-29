# Deciding step on the first real song (song 51), 27 December 2026

**Result: the with/without comparison shows nothing about the knowledge.** Neither run with the knowledge refused the
intro, so the pool was never read. All four runs delivered the same audio. DJAI-524 is not confirmed for intros.

## Method
`build_song(..., number=51, decide=True, listen=False, debug=True)`, the build behind `intros build --engine groove
--decide` without the final audit of the MP3 (its listens would have broken the 30-request limit). Same file name, so same
seed; A2, B1 and B2 reused A1's section map. The four first edits are sample-identical. Run B is a scratch script, no
product switch: empty catalogue, no entry found or opened, and the model was still asked to rank. The model's question
vocabulary (problem kinds) and the action descriptions stayed in B. No prompt held anything the owner said of the song.
79 BPM, 8-bar intro. Requests were counted at the connection: **8 in all**, all answered, none retried.

**Pool used:** the one on this branch at the run (`eea5cfc`), unchanged from `a02f4c2`: 141 intro entries, none written after DJAI-528.
The final pool (`b812744`) was not merged here; it holds an entry from DJAI-528, so a later run with it would carry a hint from
the owner about this song. A fair exam on song 51 uses the pool as of `a02f4c2`.

## Per run

| Run | Knowledge | First listen | Worst problem | Then | Requests | Minutes |
|---|---|---|---|---|---|---|
| A1 | yes | would play | no drums, 3/5 | kept | 1 | 5.9 |
| B1 | withheld | **refused** | no drums, 4/5 | ranked, built two, kept the first | 5 | 6.9 |
| A2 | yes | would play | no drums, 3/5 | kept | 1 | 3.4 |
| B2 | withheld | would play | no drums, 3/5 | kept | 1 | 3.1 |

Minutes are the whole build on this machine's CPU; A1 includes first-time loading of models.

Heard in all four: no drums or pulse in bars 1 to 8, and bars 5 to 8 repeat bars 1 to 4 (2 to 3 of 5). Two runs also
named the voice entering unprepared at bar 9 (2 of 5). The first listen's question contains no pool text, so A and B hear
alike by construction: B1's refusal is call-to-call variation (same audio, 1 refusal in 4).

**Knowledge ids.** A1, A2: nothing offered, named or opened (no refusal). B2: the same. B1: offered 0, named none,
invented none, opened only the placeholder of the withheld pool.

**B1's ranking** (offered: `try_next_window`, `retime`, `clean_vocal`; no entry ids):
1. `try_next_window`: the loop is empty and drumless; another passage may have drums and more progression.
2. `retime`: also takes another passage, which may hold real drums.

**B1's versions.** `try_next_window` failed more file checks and was not sent. `retime` was compared in both orders: "same"
both times. Outcome `undecided`, the first version stays.

**Final state, all four:** status `ok_with_issues`, **`deliver: hold`**, one reason: `song_drift` "not judged: only 0 of 5
stretches could be timed (no regular drum attack)".

## Against the owner's verdict (DJAI-528, read only after the runs)
He found it fine by ear and would rather hear a kick.
- **Noticed:** yes. Every run named the missing drums. That came from hearing, not from the knowledge.
- **Verdict:** 3 of 4 first listens said "would play", which agrees with "fine". B1 refused.
- **The wanted fix was not reachable.** `add_beat` is one of the 7 actions but was not offered: the loop stage had already
  put a made kick under the song (`needs_beat_bars` set, so `_laid_by_loop` is true). That kick is masked by the sub bass
  (DJAI-528's measurement). No action makes the laid kick louder or swaps its sound.

## What this shows, and what it does not
- Shown: on a real song the step runs end to end, keeps within its requests, and records what it did.
- Not shown: any effect of the knowledge, any benefit, or that the knowledge path works against the real model on a real
  song. It is tested with fakes and was answered on synthetic cases only. One song proves a mechanism at most, not a benefit.

## Found on the way (not changed)
1. The pool is read only after a refusal. A version the ear accepts gets no knowledge, so here the DJ never consulted it.
2. The facts sent do not say that the original has no drums or that a made kick is already under the intro. B1 ranked
   passage changes in the hope of finding drums, which this song does not have.
3. A song without drums gets `hold` from the safe ending, because drift cannot be judged, although the owner finds this one
   fine by ear. Acceptance by ear does not prove the grid (DJAI-528), so the check was not loosened.
4. `try_next_window` and `retime` are the same step in the engine; offering both wastes a ranking place and a comparison.
5. DJAI-476: the one alternative version compared in B1 was sent to the listener before the owner heard it.

## Possible next step (not done, needs a go-ahead)
Replay B1's refusal as the first listen with the knowledge on, and again withheld, twice each. That compares the ranking on
one identical refusal. About 2 requests a run plus comparisons, within 30 in all.

The versions, reports and every prompt are in the session's scratch folder, outside Git.

## Later the same day: read-first design, replay and listening points

The step now reads and plans before the first listen (DJAI-526), sends measured drum facts and has `clear_kick`. No real
song was sent to the listener again.

**Replay of B1's refusal** (its recorded words as the first listen; words only, no audio; 13 requests; current pool, which
holds an entry written from DJAI-528, so the runs with knowledge carry the owner's hint). Offered: `try_next_window`,
`retime`, `clean_vocal`.

| Run | Knowledge | Named / opened | Plan | Ranking |
|---|---|---|---|---|
| A1 | yes | 12 / 23 | 5 points | named no action the engine can do; fixed table |
| A2 | yes | 12 / 23 | 5 points | the same |
| A3 | yes | 12 / 23 | 5 points | `try_next_window` |
| B1 | withheld | 0 / none | none | `try_next_window`, `retime` |
| B2 | withheld | 0 / none | none | `try_next_window` |

The knowledge changes what is read, planned and asked (the plan asked for a kick you can point at), **not which action is
taken**: none of the three offered actions can give this song an audible kick. A1 and A2 did not keep the raw answer, so
whether they named nothing or something else is unknown; it is recorded now (`ranking.answered`).

**Do listening points raise refusals?** Two synthetic clips, one request each way: without points both refused; with
points one played and one refused. No rise seen, but four requests cannot show a rate. Both clips being refused without
points says they are poor stand-ins for a good intro.

**`clear_kick` is not calibrated.** On this branch's build of song 51 the measure reads 5.1 dB (on the detected kicks,
against half a beat later), 3.4 dB over all four beats. The reported 0.7 dB was not reproduced, and with the 4.4 dB
threshold the action is **not offered for song 51**. It needs the script that measured 0.7 and 6.8. The action changes the
intro only; the made kick under verse 1 stays as it is.

## The kick measure, corrected (27 December, evening)

The 0.7 and 6.8 dB above and in the first DJAI-528 row were measured wrongly; both are dropped. One method now: 60 ms windows
after the hit against the same window half a beat later, on beats that carry a kick. Song 51 by it (finished file, beats 1
and 3), with a floor 40 dB under the programme so that a faint onset against silence does not count: intro attack 6.4 dB,
low 4.9; verse attack 0.6, low 5.3.

| Reference (local, nothing sent) | Attack 1.5 to 5 kHz | Low 40 to 110 Hz |
|---|---|---|
| Song 41, own kick, full mix | 3.4 (1.3 to 10.7 by sixth) | 2.7 |
| Song 11, own kick, full mix | -1.6 | 5.7 |
| Synthetic kick, no click, over a sub | 0.1 | 1.9 to 7.8 |
| Synthetic kick with a click, no hats | 10 to 28 | |

Limits taken from the references: offered under 3.0 dB attack or 2.5 dB low; raised to 12 and 4.4. **These references do not
call song 51's intro weak** (6.4, above both real songs' mixes), though the owner missed its kick and the trial read 17.5.
Its verse (0.6) is weak, so the action is offered and mends the verse only: locally 0.6 to 10.4 dB (target 12 not quite
met), low end unchanged, no file check failing. Not heard. One owner verdict cannot set the limit; more of
his ears on kicks can.

## Proposal: shorter than 170 to 320 s per song (not built)

The time is three word requests to the same slow model. In order of expected gain for effort:

1. **A smaller model names the entries.** Naming from one line each is a lookup; keep the large model for plan, ear and ranking.
2. **Preselect from facts, keep the full list as an index.** Code sends the full lines only for entries whose stage, style and
   symptoms fit the facts, and ids plus topic for the rest, so none is out of reach (DJAI-524) and the text shrinks.
3. **One request for naming and planning**, sending the full text of the preselected entries at once.
4. **Cache the catalogue prefix**, if the endpoint bills and reuses it (not checked for this endpoint). It mainly saves cost.
5. **Cache the plan by facts**: songs with the same style, drum state and intro source share one reading of the pool.

Measure first: time each request with its size on five synthetic cases; then 1 and 2, comparing the ids named against today's.
