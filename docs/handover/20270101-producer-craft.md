# Producer, part "craft": the remixer's knowledge (1 January 2027)

## What is there
- `knowledge/topics/remix.toml`: 109 entries, stage `remix`. 3 are the owner's word (DJAI-683, 685), the rest craft: 14 `measured`
  (the lead's figures from four finished remixes, mostly ids `remix.measured-*`), 64 `practice`, 21 `vendor`, 7 `judgement`.
- `knowledge/examples/remix.toml`: 14 worked examples. Facts they ask for: `bpm` (the song's), `target` (a style asked for, or
  `open`), `feel` (`six-eight`, `three-three-two`, ...), `styles`, `quarter_tones`, `free_time_opening`, `voice_clean`,
  `hook_sure`, `chords_sure`.
- `knowledge/__init__.py`: `remix` added to `STAGES` and to `STEPS` (commit 70aa45e). The lead has since given this file to the
  production builder; if the two differ, take theirs and keep `remix` in both tuples. Without it in `STEPS` the examples cannot
  be read.
- `tests/test_lean_knowledge.py`: two lines, so that the example test knows the remix facts (without them the new step fails it).
- `docs/research/REMIX-CASES.md`: the cases, field by field, and what no source tells.

## How the producer can read it
- `kn.catalogue("remix")` then `kn.entries(ids)`: every entry is within reach.
- `kn.look_up("remix", symptoms, styles=...)`: entries for Arabic or Gulf songs come only when the style is named
  (`arabic` also brings what holds for `khaleeji` and the other narrower ones).
- `kn.all_examples("remix")`, or `kn.examples("remix", facts)`.

## How it was checked
- `pytest tests/test_lean_knowledge*.py`: 570 passed. This checks the form (fields, ids, sources present, no house wording in craft,
  no booth control that does not exist). It does not check that a source says what an entry says.
- Nothing was heard, and no entry is accepted by ear. The `measured` entries rest on the lead's figures, which I did not
  re-measure; they count what four remixes did, not that it sounds better.
- Where those figures disagreed with web craft, the figures won: bass may stay in the DJ intro, sung parts may keep odd lengths,
  the drop may be a riff without the singer, and the singer is kept whole: chopping entries carry a `limit` that says so.

## Limits
- **No web page could be opened** (network settings), so every web source is a search extract: a search engine's summary. Numbers
  and attributions can be off. Four research helpers gathered them with the built-in web search and page fetch only (their logs show no paid connector);
  their notes were not kept in the repository.
- The two things the owner asked for by name are thin: Guetta's filmed build could not be watched, and Tiësto's method is not told
  beyond the aim of one remix.
- Arabic and Gulf cases, which matter most, give almost no technique. The harmony advice for quarter tones rests on one book read
  as an extract and on our own reading of the scales.
- Among public cases no source gives section order in bars (one partly), nor a measured limit for stretching or pitching a voice.

## For the lead
1. **The DJ now reads the remix pool too.** `booth/dj.py: whole_pool()` takes every entry and the examples of every step. The remix
   part is about 81,000 characters, which makes that text about 23% longer on every DJ call. Suggested: leave out entries whose
   only stage is `remix`, and the `remix` step, there; `test_what_is_expected_is_read_first...` then needs the same filter. Not my
   file, so not changed. The lead has since given this filter to the production builder.
2. The case page and the source links name public songs and artists, as the case studies need. Check that none is one of the
   owner's own or of the example pair before merging; I did not look at his songs.
3. The entries use the score as of `1282929d` (triplet and 32nd patterns, single hits, groove). Still wished for: a stretch and
   pitch that keep the formants (check `voice.py`).
4. To raise trust, open these hosts and read the pages: soundonsound.com, attackmagazine.com, musictech.com, djmag.com,
   musicradar.com, billboard.com, thefader.com, en.wikipedia.org, youtube.com.

## The first remix made by hand (store song 66, club)
Score `docs/research/producer/first-remix-66.json`, numbers and check lines in `first-remix-66-measured.json` beside it. Made on
`claude/producer-join-20270101` at `ffe4d01d`, no paid model. **Nobody has heard it.** Audio is not in Git.

| | Human remix (the lead's figures) | This one (measured here, by another method) |
| --- | --- | --- |
| Length | 120 bars | 120 bars, 225.0 s |
| Loudness | -8.0 LUFS | -10.1 LUFS (the master stops there) |
| Loudness range | 4.0 | 3.8 |
| Low end in the drops | steady | -12.5 and -12.6 dB under 120 Hz |
| Low end under the first singing | none | none (-58.6 dB) |

Checks: 28 ok, 4 unsure, 0 fault, 3 not measured. The score asks -9.5 LUFS, not -8, because the studio cannot reach -8.
The song's riff was read by hand (pitch tracking) and its notes are left out of the stored score, so that the stored score plays
those two tracks silent. The drop tune is new.

**What was missing or wrong, sent to each builder:** no tunes read from the song; claps loud 20 to 37 ms late; the master capped
near -10; a false fault on the outro's kicks; a fault between two drop sections and on a build after an odd-length sung part;
every run renders all tracks again (about 4.5 minutes a round with the checks); no command to play a hand-written score.

