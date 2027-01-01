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

## The first remix made by hand (store song 66, club), version 10
Score `docs/research/producer/first-remix-66.json` (the song's riff and hook by tune name, none of its notes), numbers and check
lines in `first-remix-66-measured.json`, the owner's fifty steps in `first-remix-66-steps.md`. Made on the join at `2f8c324b`,
no paid model. **Nobody has heard it.** Audio is not in Git.

Checks: 35 ok, 5 unsure, 0 fault. Passages, K-weighted (ungated) dB, mine / human: singer without beat -10.1 / -9.9; singer on
the beat -8.3 / -6.8; drop without singer -8.6 / -7.0; drop with singer -8.6 / -6.5; riff on the beat -8.9 / -7.2. Integrated
-9.0 / -8.0 LUFS, range 2.8 / 4.0.

**Still different:** drops 1.6 to 2.1 dB quieter; 4 to 7 dB short from 126 to 200 Hz and about 10 dB at 31 to 40 Hz; no width
below 120 Hz. **Open gaps met here:** the drum machine's kits have no licence entry and stop a render (the run script skipped
that lookup); the clicks check faults a clap's snap and an oud's pick; no export of radio or instrumental versions.

## Version 11 (DJAI-701 to 705): three drop variants
`docs/research/producer/first-remix-66-v11A.json`, `-v11B.json`, `-v11C.json`, check lines and lyric share in
`-v11-checks.json`. Only the drop's lead differs. The drop and the intro and outro play the song's own recording; the builds cut the
singer's line at song bar 112 to halves, quarters and eighths, then a silent beat; takes from song bar 74 on start 19 ms later; the
new hats and bass follow the song's drummer (`groove` 1). By the lyric map (told apart by sound) 29 of 41 lines are kept (70.7 %).
Each: 30 checks ok, 2 fault. Both faults are known: `voice_time` reads the asked 19 ms correction as late, `hook` does not count the
recorded figure. `voice_masked` does not run on this join (`Room.__init__` TypeError). Nobody has heard any of them.

## Version 12: 128 bars in the song's order (the lead's full-length trial)
`docs/research/producer/first-remix-66-v12A.json`, `B`, `C` and `-v12-checks.json`. The singer is cut only at breaths, the song's own
melody lies under the voice, new chords only in the chorus drop, the recorded hook has a high-pass, 2:1 and 2 dB of duck only. The
bass is root, fifth, root and a step, on the root of each half bar of the song's bass (a chord chart, not its line), resting in the
second half of song bar 45. 29 of 41 lyric lines. Checks 35 ok and 2 fault in each (`voice_time` for the asked 19 ms, `hook`).
Drops 2.7 to 2.9 dB over the verse without a beat, level with the verse on the beat. Nobody has heard them.

Later the same day: the synthetic oud is out (recorded qanun), the hook is teased on the qanun at bar 5, the 19 ms shift is out of
the takes (drift belongs in the placing), and `score.check` now refuses a take that loses the song's place in the bar. All three:
0 fault, 0 not measured. Version 12 is a form study only; the next version is made from the builders' tools (DJAI-711 to 713).

