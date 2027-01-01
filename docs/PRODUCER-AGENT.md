# The producer: an agent that remixes a whole song

Started 1 January 2027 on the owner's order (DJAI-683 to DJAI-688). He is the second expert beside the DJ (DJAI-475): the DJ mixes
records, the producer makes a new one out of an old one. This page is the plan and the contract between the parts. It says what is
built and what is not; nothing here has been accepted by ear yet.

## What the owner asked for
- **A total remix with higher energy than the original.** The song must still be recognised at once.
- **Stays:** the singer's voice and whatever of the words suits the remix. The tune may stay whole or in part, on any instrument.
- **Always new:** the drums (other kicks, snares, hats, everything). Bass, chords, arrangement and effects are his to decide, and so is the style.
- **Four to five styles from the start.** First five: the club style of the owner's example (`club`), `house`, `afro_house`, `amapiano`, `reggaeton`.
- **Sounds and synths: free sources first**, and he must have everything he needs. Our own version of what producers use in FL Studio, Ableton Live and Logic Pro.
- **He thinks with the model the owner named for him** (pinned in private configuration) **and hears through the same listening model as the DJ.**
- Learn from real remixers: case studies of how known producers turned an original into their remix.

## Three ways it could be built
1. **A music generator makes the new backing.** Fast and rich, but hard to steer, paid per song, and the owner decided in November against shipping outside generators (DJAI-302, 303).
2. **Fixed rules: a template per style, filled in by the engine.** Cheap and always in time, but every remix comes out alike. That is what `generative/compose` does today.
3. **An agent in a studio of our own.** He writes the remix as a score, our instruments play it, checks measure it, a listening model hears it, he revises. Chosen: it is how the
   owner described it, every note can be changed, and it costs only the thinking and the listening. The composer of way 2 stays useful as raw material.

## How a remix is made
```
recording ─> our splitter ─> song folder (one exact tempo, parts, words, sections, key and maqam, chords, TUNES)
                                   │
        knowledge + styles + sounds + devices ─> THE PRODUCER writes the remix score
                                   │                     ▲
                       renderer: parts ─> strips ─> buses ─> master      │  what was measured, what was heard, where
                                   │                     │
                         checks (measured) + ears (listening model) ─────┘   again until he signs it
```
He may also **try** a few bars in up to four ways before he decides, as the DJ does in his rehearsals.

## The contract between the parts
All of it is in `src/djai/lean/producer/`. `score.py` and `sound_registry.py` are the shared ground: they change only through the lead.

| Part | File | What others may rely on |
| --- | --- | --- |
| Score | `score.py` | `check(score, song) -> [what is wrong]`, `manual()`, `midi(pitch)`, `hits(pattern)` |
| Instruments | `sound_registry.py` | `register(Sound(...))`, `sounds()`, `Event`; a module `sounds_<family>.py` plugs itself in |
| Made basses | `sounds_bass.py` | sub, 808, reese, pluck, slap and FM basses, log drum |
| Made melody sounds | `sounds_synth.py` | leads, plucks, pads, keys, stabs, arps, with pitches between the semitones |
| Made drums | `sounds_drums.py` | kicks, snares, claps, hats, percussion of every style |
| Recorded drums | `sounds_hits.py`, `packs.py` | free-licence one-shots and hand percussion; `packs` fetches by command, pinned by hash, never in Git |
| Recorded instruments | `sounds_instruments.py` | free-licence played instruments (piano, strings, guitar, brass, flute, oud and its family), through `packs` |
| Transitions | `risers.py` | `make(kind, seconds, bpm, rate, key=None, seed=0) -> (frames, 2)` for every `fx` kind of the score; `peak_at(kind, seconds)`: where its moment lies |
| Devices | `devices.py` | `strip(kind, **settings) -> daw Device`: what a channel strip, a bus and the master are built of; `problems(chain) -> [what is wrong]` of a score's `strip`; `preset(role, style)`, `bus`, `master`; also `grooves()` (swing and timing templates) |
| Song material | `material.py`, `tunes.py` | `load(folder) -> Material`, below |
| The song's own sound | `voice.py` | `take(song, part, a, b, bpm, stretch=1, pitch=0)`, `chop(song, chop) -> Sound`, `clean(...)`: what `Material.take` calls |
| Renderer | `render.py` | `render(score, material, bars=None) -> Rendered(rate, mix, tracks, at, report)`; `bars=(a, b)` renders only those |
| Styles | `styles.py` (with `club`), `styles/<name>.toml` one each | `style(name) -> Style` (tempo range, patterns, bass and chord habits, arrangements, balance per role, loudness), `manual(name)`, `fits(material) -> [(name, how well, why)]` |
| Checks | `checks.py` | `check(rendered, score, material) -> [Line(name, state, bar, text)]`, state `ok`, `unsure`, `fault` or `not measured` |
| Ears | `hearing.py` | `hear(rendered, score, material, ask) -> [Line]`; off unless switched on, with a cap in dollars |
| The agent | `agent.py`, `brief.py` | `make(task, folder, out, ask, hear=None) -> {"done", "turns"}`; `python -m djai.lean.producer ...` |
| Knowledge | `knowledge/topics/remix.toml`, `knowledge/examples/remix.toml`; `knowledge/topics/production.toml` | entries of the pool, stage `remix`: the remixer's decisions; the studio craft (sound, layers, tension, mix, master) |

`Material`: `rate` (44100), `bpm`, `bars`, `parts` (names a score may use), `tunes` (`{"hook": Tune, ...}`), `chords` (`[[song bar, name], ...]`), `key`, `cents`, `sections`, `words`, and
`take(part, a, b, bpm, stretch=1, pitch=0) -> (frames, 2)`: song bars a to b at the remix's tempo, exactly `(b - a) * stretch * 4 * 60 / bpm` seconds long. `facts()` gives `score.check` its `song`; `text()` is what the
producer reads. It stands on the booth's song folder (`booth.deck`, `booth.song`), which already holds one exact tempo.
`Tune`: `bars`, `notes` (as a score's: bar, step, length, pitch, velocity; pitch with cents, because much of this music is not in semitones), `from` (the song bar it was read at), `where` (all its returns), `sure` (how sure the reading is).

## Rules for everybody who builds here
- No title, artist, lyric, link, key or audio in this public repository. Songs by store number only. The owner's examples are called example set 1, 2 and 3 (store 66, 99, 100; DJAI-691).
- Free and clean: our own code. From other programs we learn what a tool does and why, out of public manuals; no code, preset, sample or wavetable of theirs is taken. Recorded sounds only under CC0, public
  domain or CC-BY with its credit kept (`docs/SOUND-LIBRARY.md`).
- CPU only, deterministic, 44.1 kHz stereo float32. Reuse `daw/`, the booth's effects (`booth/fx_registry`), `music/`, `stretch`, `limiter`, `loudness` before writing anything new; no new dependency without the lead.
- Nothing spends money. Listening calls are tested with a stand-in.
- Every number says how it was measured and what it cannot tell. "Implemented", "measured" and "accepted by ear" are three different things.

- A part is **done** only when it is tested, proven by measurement on real songs, merged to main, and main is green (DJAI-689). Before that it is "built" or "measured".

## State
| Part | State |
| --- | --- |
| Score and registry | implemented, unit-tested |
| everything else | being built, one helper a part |
