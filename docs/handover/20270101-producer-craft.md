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

## The first remix made by hand (store song 66, club), version 7
Score `docs/research/producer/first-remix-66.json` (the song's riff and hook by tune name, none of its notes), numbers, passage
measurements and check lines in `first-remix-66-measured.json`. Made on `claude/producer-join-20270101` at `a05edf97` with the
material branch at `fd87c198` merged in, no paid model. **Nobody has heard it.** Audio is not in Git.

Checks: 31 ok, 3 unsure, 0 fault, 1 not measured. 120 bars. Passages, K-weighted (ungated) dB, mine / human: singer without
beat -10.8 / -9.9; singer on the beat -8.8 / -6.8; drop without singer -9.4 / -7.0; drop with singer -9.1 / -6.5; riff on the
beat -9.7 / -7.2. Integrated -9.7 / -8.0 LUFS (the score asks -9.5), range 3.2 / 4.0.

**Where it still differs from the human remix:** 1.4 to 2.6 dB quieter by passage; 6 dB more at 50 Hz and 4 dB less at 63 Hz in
the drop; narrower from 2 to 8 kHz (side against mid -4.1 / -0.6 dB) and no width below 120 Hz. First version: 22 checks ok and
6 faults; what it showed was missing went to each builder.
