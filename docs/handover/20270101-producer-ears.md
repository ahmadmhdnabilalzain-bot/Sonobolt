# Producer: the ears (1 January 2027)

Branch `claude/producer-ears-20270101`. Code `src/djai/lean/producer/hearing.py`, tests `tests/test_lean_producer_ears.py`.

**State: implemented and tested with stand-ins. No paid call has been made. Nobody has heard anything it says about a
remix.** What the listener can be trusted with is not known: the first real trial below is how it gets known.

## What it does

The listener is the DJ's (DJAI-684): `listen_api`, Qwen3.8-Omni-Flash, mono at 16 kHz.

| Call | Gives | Sends |
| --- | --- | --- |
| `meet(material, ears) -> str` | the original before he plans: kind of song, mood, singalong, instruments, where it lifts, the singer, what must stay; each checked against measurement (tempo, voice or not, which passage is the chorus) | 3 cuts of 10 to 20 s and one chorus/verse pair in both orders |
| `hear(rendered, score, material, ears) -> [Line]` (a cut a partial render does not hold is left out) | singer in front and natural, in tune, in time, one ugly place, does the drop hit, is the song recognised, what style | first voice entry, drop with run-up, break (each asked both ways round); build against drop, and original hook beside the remix's hook (each in both orders) |
| `compare(a, b, question, ears) -> Comparison` | which of two renders of the same bars, or no answer | both orders; equal loudness unless `match=False`; the first 20 s only |

Wiring: `ears = hearing.from_environment(folder, cap_usd)`. The agent's `__main__.py` already calls it this way.

## When a claim counts

The listener is weak, measured on the DJ's work: on an open question it named 3 of 8 planted faults and faulted 4 of 4
clean clips; in pairs it named 1 of 8 and answered "the second" 15 times against "the first" twice; it did not hear a
6 dB jump or a cut beat (`docs/handover/20261229-listener.md`; `knowledge/topics/listening.toml`; `docs/research/AI-EAR.md`).

So a line is `ok` or `fault` only when the claim is **said twice** and either the **silent traps** of its kind were answered
right or a **measurement agrees**. Everything else is `unsure`, or `not measured` when nothing was heard.

* Said twice: a single clip is asked "is the singer in front?" and "is the singer buried?"; a yes to both cancels. A pair
  goes in both orders.
* Traps, built from the original, so paid once a song: the clean original (must be called good); the voice 15 dB down; the
  voice a semitone up; the drums 0.3 of a beat late; the voice ring-modulated; for the drop, the same bars twice (neither
  harder) and the same bars 6 dB down (the louder one); for recognition, the same audio twice (same song) and a made tune
  (not the same).
* Measurements that count: the voice tracks against all other tracks between 300 and 4000 Hz, where words are understood (in
  front over -1 dB, buried under -6 dB); the level step
  from build to drop, whole or under 150 Hz (hits from +1.5 dB, not at 0 or less); a quarter second of near silence the
  score did not ask for. These thresholds are rules of thumb of mine, not tested by ear. A measurement that says the
  opposite makes the line `unsure`.
* The singer questions are asked wherever the **score** has a voice take, also when the listener says nobody sings: a voice
  buried badly enough not to be noticed must not skip its own question.
* Style is an open question compared with the score's. No trap can certify a genre name: a match is `ok`, a difference is
  only `unsure`, never a fault. Its tempo guess is checked in the same answer.

## Money

Off unless **both**: the DJ's switch (`DJAI_LISTENER=qwen`, and `ear_audit.sending_allowed`) and a cap in dollars given by
the caller (default 0). The cap and the spending are `song_budget.Ledger`'s, in `ears_spend.json` of the folder; each request
reserves 1.5 times the adapter's worst, because one real reply once cost more than its worst. When the cap does not cover
the next request, no more are sent and a line `ears` says so with how many questions went unasked. Answers are kept by the
content of the clip and question (`ears_heard/`), so unchanged bars and the traps are not paid twice. A failed request is
charged at its worst and is not kept. `Ears.account()` gives requests, reused answers, the worst estimate and the real cost
(tokens times the adapter's prices; not a bill).

### Cost per remix, 4 rounds of hearing

Prices as `listen_api` has them: US$3.81 in and US$1.87 out per million tokens, 25 tokens a second of audio, so **a second
of audio sent costs US$0.000095**; the reply is what costs, and the adapter's worst is 16,000 tokens of it. Request counts
counted with the stand-in, seconds for 8-bar cuts at 120 BPM:

| One hearing | Requests | Audio | low | 5,000-token replies | worst |
| --- | --- | --- | --- | --- | --- |
| the original (`meet`) | 5 | 114 s | US$0.007 | US$0.06 | US$0.18 |
| a render, first of a song (traps included) | 26 | 586 s | US$0.04 | US$0.32 | US$0.92 |
| a render, each later one | 10 | 228 s | US$0.014 | US$0.12 | US$0.35 |
| one rehearsal comparison | 2 | 66 s | US$0.003 | US$0.03 | US$0.07 |

A remix is `meet` and 4 hearings, **61 requests at most**, and up to 18 more if all 3 rehearsals compare 3 pairs (79). "Low"
takes the median of the 27 real requests of 29 December (US$0.0014 each).

| What the replies are like | 61 requests | 79 requests |
| --- | --- | --- |
| median of the 27 real requests of 29 Dec (US$0.0014 each) | US$0.085 | US$0.11 |
| 5,000 output tokens, the length seen in the first live replies | US$0.75 | US$0.99 |
| worst the adapter allows for | US$2.16 | US$2.82 |

These questions have never been sent, so how long the replies run is a guess between the first two rows. Suggested cap for
the ears: **US$1.50 a remix**. `producer/__main__.py` passes its whole `--cap-usd` (10 by default) to the ears' own ledger
as well as to the thinking model: the ears should get a cap of their own.

## The first real trial (small; needs the owner's yes on the price)

Two songs with their booth folders (`python -m djai.lean.booth.deck RECORDING STEMS OUT NUMBER`), parts fetched by store
number (`tools/ops/gate.py`'s `inputs`). First the dry run, which sends nothing, writes the 16 clips to listen to and
prints the price:

    PYTHONPATH=src /opt/djai/bin/python -m djai.lean.producer.hearing trial FOLDER_33 FOLDER_50 --out OUT --dry-run

Then, on an environment that holds the network secret for `dashscope-intl.aliyuncs.com`:

    DJAI_LISTENER=qwen DJAI_EAR_AUDIT=1 DJAI_QWEN_API_KEY=placeholder \
    DJAI_QWEN_ENDPOINT=https://dashscope-intl.aliyuncs.com/compatible-mode/v1 \
    PYTHONPATH=src /opt/djai/bin/python -m djai.lean.producer.hearing trial FOLDER_33 FOLDER_50 --out OUT --cap-usd 0.75

**Price:** 32 requests: about US$0.05 if replies are as short as on 29 December, US$0.38 at 5,000 output tokens, US$1.12 if
every reply is the longest allowed for. The cap of US$0.75 holds in every case; if it is reached, the unanswered questions
are "not judged". `OUT` lies outside the repository (the clips are song audio).

### The cases and how they are judged (fixed before the first run)

16 cases, 8 broken on purpose. Per song: three passages as recorded, and the same three broken (voice 15 dB down; voice a
semitone up; drums 0.3 beat late); the song's hook with our own kick and without its drums and bass (the same song), and
the other song's hook (not the same). Each is asked both ways round.

The passages are chosen where the fault can be heard: the two voice faults where the voice sings and the other parts are at
most 12 dB under it, the late drums where the drums are at most 12 dB under the whole. This matters: song 50 opens with an
almost lone voice (19 dB over the rest) and has a passage with drums 20 dB down, where "a semitone up" or "drums late"
would not be heard and the listener would be failed for it. The tool stops with a message when a song has no such passage
or a planted fault changed nothing. `hear()`'s own traps are cut the same way.

| Question | Broken cases | Clean cases |
| --- | --- | --- |
| singer in front | 2 (voice down) | every clean passage where a voice is measured singing |
| in tune | 2 (voice up) | 6 |
| in time | 2 (drums late) | 6 |
| song recognised | 2 (other song) | 2 (its own hook) |

* **trusted**: every broken case called bad both times, no clean case called bad both times.
* **a lead only**: at least half the broken ones caught and at most one false alarm.
* **not to be used**: anything else. **not judged**: an answer is missing.

The result is in `OUT/result.json` with every answer. Two broken cases per question prove little (2 of 2 right by a fair
coin happens one time in four for each question): "trusted" here means "worth a larger test", not proven. Natural voice,
the ugly place, the drop and the style are not judged by this trial; `result.json` holds the natural and ugly-place answers
for a first look.

## Measured

* 35 tests with stand-ins, about 15 s (one of them renders with the real renderer and is skipped until the join). The stand-in analyses the audio it is sent, and one test goes through the real Qwen
  adapter to a fake service on this machine. They show the logic, not what the real listener hears.
* **Real songs 33 and 50** (booth folders built from the private releases' parts, no section map; nothing sent):
  * Dry run of the trial command: 16 cases, 32 requests, 741 s of audio, worst US$1.13.
  * The planted faults are in the audio at the size said (checked on song 33 and 50, one passage each): voice exactly
    -15.0 dB; the voice's spectrum moved +1.0 semitone; drums late 164 ms at 110 BPM and 180 ms at 100 BPM.
  * Voice against all other parts, 300 to 4000 Hz, in sung 8-bar passages of the recordings: song 33 median +8.4 dB (lowest
    -0.5), song 50 median +4.3 (lowest -2.3). With the voice 15 dB down the median is -6.6 and -10.7. The thresholds (-1
    and -6) come from these two songs only.
* **Joined with the neighbours on song 33** (the lead's `producer-join` branch at bcc45db3 with this branch merged on top,
  locally, not pushed; merged without conflicts; its architecture test and these tests pass there): the club example score
  was rendered as it is (214 s, no sound swapped; a made-up hook, the tune reader being unfinished) and `hear()` ran on it
  with the stand-in: 24 requests, 537 s of audio; `meet()` 3 requests, 52 s (this folder has no section map, so no chorus
  pair). The measured voice was +7 and +9 dB. A partial render of bars 51 to 59 matched the same bars of the whole
  (likeness 1.000) and only the cut it holds was taken. The stand-in's verdicts on real audio mean nothing; the run shows that
  the parts fit.

## Limits and what is missing

* Nothing has reached the real service from this code. Field names and prices are the adapter's, as the DJ's use them.
* Mono, 16 kHz: width, the top octave and stereo effects are not judged.
* The traps are made from the split parts: a listener could tell a trap from the remix by the sound of it. They can show
  that it cannot hear a fault, not that it can hear the same fault in a finished remix.
* A listener that fails the traps still costs the round: its lines come back `unsure`.
* `compare` has no traps and asks once in each order.
* If the very first cut of a round gets no answer at all, the round sends nothing further (to not pay through an outage).
* The hook is taken where `tunes["hook"]` says, else the chorus; the tune reader was not finished when this was written, and
  a folder without a section map gives the loudest passage as the chorus.
