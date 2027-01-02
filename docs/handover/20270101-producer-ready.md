# Producer: the check before a paid run (DJAI-712, 2 January 2027)

Branch `claude/producer-ears-20270101` (train 4 at `70eb862c`). Code `src/djai/lean/producer/ready.py`, tests
`tests/test_lean_producer_ready.py`. **State: implemented and tested; run on a real song folder without a paid key. Not merged.**

    PYTHONPATH=src /opt/djai/bin/python -m djai.lean.producer ready DIR/songs/66 --out OUT [--hear] --rights ... --source ...

The `ready` command and the call in `make` are the agent's hooks in `__main__.py` (its `031df6dd`): `ready.parser(sub)`,
`ready.run(args)`, and `ready.stops(args)` (a list of lines, empty when the run may start) before the first paid call.

One line each, `ok` / `missing` / `not known`; exit 1 on anything missing:

| Line | Missing when |
| --- | --- |
| song folder | a part the booth's song reads (`booth.song` `PARTS`, `FILES`, `mix`) or `song.json` is not there or broken |
| tempo, key and bars | `song.json` lacks one |
| lyric lines | neither `words.json` nor `structure.json` holds any (a folder built with `--no-sections` has none) |
| output folder, room | OUT inside the checkout or not writable; under 5 GB of disk free (4 GB of kept tracks at most; a run's folder was 229 MB on song 95, 8 turns) |
| memory, cores | under 8 GB free (`MEASURED_PEAK`: 7.9 GB, song 66, `99276cd3`; the one place to change it); 8 to 9.5 GB is "not known" (99 held 9.3) |
| ffmpeg, synthesizer | ffmpeg or Surge XT not there (`DJAI_WITHOUT_SURGE=1` lets it through) |
| sound packs | recordings a style plays are not here; named with the command that fetches them |
| weights | the tempo reader's (Beat This), the only weights a run needs |
| thinking model | not named, no key, refused (401, 403), no such model, no answer |
| listening model | only with `--hear`: refused or no answer (asked for its list of models) |
| caps, rights, source | a cap is 0; rights or source not given, so the run would ask |

**Run for real** by the lead on song 66's folder on the machine of the first real run (merged with the agent's hooks): every
line ok, both models answered (thinking through the client door, listening on the international address), nothing written to
OUT.

**The last line says what the check cost:** "Ready. This check was free.", "... cost about US$0.01." (the figure the client
door reports), or that a paid question was asked and no price named. `stops(args).usd` holds it for `make`'s running total.

**Measured** on song 66's folder: 2 s. The thinking model through the api door and the listening service are asked for
their list of models (free); the client door has no list and is asked one word at low effort (about a cent). The tests use
stand-ins; no test touches a network.

**Limits.** A line says a thing is there, not that it is good. A good key can still have no money behind it. The disk and
memory figures come from other runs.

Also: when the long version fails, `make` now says after its delivery line "The long version could not be made: ..." (the
agent's line).
