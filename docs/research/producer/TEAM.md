# The producer and the DJ as a team

A design, **not built**. The owner's order of 1 January 2027 (relayed by the lead): the two agents are eventually to work
together. Nothing in how the DJ works today changes with this page, and no DJ file is edited for it: LIWA 1 runs on him.

Today nothing connects them. The DJ writes one whole mix (which songs, in what order, every transition), the booth plays and
checks it, and he revises (`booth/dj.py`). The producer remixes one song the same way (`producer/agent.py`). An older engine
path (`cli set` / `mix`) orders and joins without the DJ.

## Who decides what
| Question | Decides |
| --- | --- |
| Which songs, in what order, where the set needs a new version | DJ |
| Every transition: where and how | DJ |
| Everything inside one new version: idea, style (unless asked), form, sounds, drums, its own mix | producer |
| Whether the finished version goes into the set | DJ, and the owner above both |
| What the job may cost | owner; the team shares it |

A request may be answered "not possible, because ...". Neither writes in the other's score.

## What each may ask
**DJ to producer**, cheapest first. He already has a drum machine, a sample bank and "make" wishes (`booth/workshop.py`); a
paid remix comes after those.
1. `tool`: a loop, a drum break, a riser, a voice-only or instrumental stretch (a small score, rendered; no model needed).
2. `dj_version`: the same record with clean beat to mix in and out (16 or 32 bars).
3. `bridge`: a stretch that walks from one tempo or key to another.
4. `remix`: another style or energy for one place in the set; a second drop.

**Producer to DJ.** Facts the booth already computes cost nothing; only the verdict asks a model.
- Where it plays and what is beside it: tempo, key, energy, style, the last drum bars (`library.rows`, `library.playing`,
  `heard.bar_steps`).
- Where he wants to mix in and out (`pairs.points`, `pairs.phrase_starts`).
- A verdict on the finished version as a DJ would hear it (paid, optional).

## The hand-over: one request, one answer
```
request  {"kind": "tool|dj_version|bridge|remix", "song": "66", "want": "one sentence",
          "style": "any", "energy": null, "bpm": null, "key": null,
          "before": {"bpm", "camelot", "energy", "style", "drums"} | null, "after": {...} | null,
          "mix_in_bars": 16, "mix_out_bars": 16, "cap_usd": 5}
answer   {"made": true, "folder": "a song folder the booth loads", "bpm", "bars", "key", "sections", "mix_in": [a, b],
          "mix_out": [a, b], "lufs", "faults": 0, "unsure": 6, "heard": false, "usd": 2.7, "needs": []}
```
With no neighbours named it is today's single request, so each agent still works alone.

The version reaches the DJ as an ordinary song folder, **written directly** (as `booth/bank.py` does), not through
`booth.deck.make`: that rounds the tempo to a whole BPM and guesses key and sections again, and the producer knows them
exactly. Two things are needed for it:
- From the renderer: parts **after** the master that add up to the mix (drums, bass, voice, the rest). Today
  `Rendered.tracks` are before buses and master.
- The booth's section names have no "build" or "drop": the folder says the nearest name and keeps the producer's kind beside it.

The booth sets every song to -13 LUFS itself, so a loud remix needs no special gain there.

## One knowledge pool
Today: one folder, two readers. The producer reads the entries of stage `remix`, the DJ the others. Proposed rule: **a fact
has one home**; each agent adds only how it uses it. A style's numbers (tempo, loudness, drums, balance) live in
`producer/styles/*.toml` and entries point there. Craft both need (keys, energy, phrasing, low end) is one entry with both
stages, not two.

Double or contradicting today (found by reading; not tried):

| Fact | Says one | Says another |
| --- | --- | --- |
| Amapiano tempo | `genres.toml` 110-115 | `amapiano.toml` 108-117; `genre_rules.json` 105-120 |
| Afro house tempo | `genres.toml` 120-125 | `remix.toml`, `afro_house.toml` 118-124 |
| House loudness | `production.toml` about -8 LUFS | `house.toml` -9 |
| Mono below | `levels.toml` about 100 Hz | `production.toml` 120 Hz |
| Bass ducking under the kick | `groove.toml` 2-3 dB | `production.toml` start at 4 dB; styles 2 to 10 dB |
| House and amapiano blend | `genre_rules.json` 16-32 bars | `genres.toml` 8 bars at most |
| Break length | `remix.toml` 16 or 32 bars | the same file, 32 to 48 bars at 124 BPM |
| Pitching a voice | `production.toml` a semitone or two | the producer's score allows 5 |

Twice or more with one value: -1 dBTP true peak (seven places), the dembow kick and snare, the 16 or 32 bar DJ intro.
Names differ too (`afro house` in the pool, `afro_house` in the studio); the producer's brief maps them.
The knowledge builders fix these; what the DJ reads does not change until the owner agrees.

## One cap on money
One job, one total. A ledger file in the job's folder, which each side writes **before** a paid call with the call's worst
cost (`song_budget.Ledger` already does this for listening). The producer's run is given what is left of the job, never
more. The DJ has no dollar cap of his own today (he is limited by turns); in a team job a wrapper around his door counts his
calls into the same ledger, with no DJ file changed. Working alone, each stays as now.

## Build order, when the owner says
1. The producer writes a booth song folder (free; needs the renderer's post-master parts).
2. `producer/team.py`: the request, the answer, the ledger, the free facts from the booth.
3. The DJ gets a "make" wish that asks for a version. This edits a DJ file: only after LIWA 1.
4. The DJ's verdict.

The production builder's mix and master workflow is not pushed yet; the producer's loop walks through it when it is.

**Limits.** Written from reading the code on 1 January 2027. Nothing here is built, measured or tried with a model.
