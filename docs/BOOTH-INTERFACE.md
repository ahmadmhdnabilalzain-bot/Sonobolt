# The booth's one interface (proposal for three sessions, 27 December 2026)

For the facts on a built intro (`claude/intro-decide-20261227`: `bar_facts`, `song_facts`), the choice of passage
(`claude/intro-choices-20261227`: `list_intros`, `build_song(intro=...)`) and the booth (DJAI-550). **Agreed by the coordinator, 27 December 2026.**

## Names and units (toward the model and in records)

* **Song bar**: counted from 1 at the song's `beat0` everywhere outside the code, 0-based inside, converted in one place.
  (`list_intros` returns 0-based `bars` today, so its output is converted; `bar_facts` already prints 1-based.)
* **Intro bar** 1 to 8; **beat** 1 to 4; time in seconds with 3 decimals; level in dB **relative to the unchanged version**
  unless the name says `_dbfs`, `_lufs` or `_dbtp`; tempo in BPM.
* **Parts**: `drums`, `bass`, `voice`, `melody` (the engine's stem `other` is `melody` outside the code).
* **A reading** is `passed`, `failed` or `not judged`. Not judged never counts as passed. Yes/no facts stay booleans.

## A request (a move)

    {"control": "source" | "part_level" | "level" | "eq" | "beat" | "effect",
     "part": "drums" | "bass" | "voice" | "melody" | "all",
     "intro_bars": [1, 4], "value": -6.0, "unit": "dB", "curve": "step" | "linear"}

For `source` the value is the `choice` of one `list_intros` entry, passed through unread.

## The answer (a receipt), the same for every control

    {"asked": move, "did": move,                    # after snapping to the grid
     "differs": ["why it is not what was asked, and every move added or refused (a record lead, a silent re-cue)"],
     "refused": null | {"reason": "...", "rule": "...", "nearest": move | null},
     "measured": [Check, ...],                      # groove_types.Check: name, passed, value, limit, why, at_s, bar, judged
     "version": "id of the audio", "previous": "id to go back to"}

* `measured` is read from the **finished file** (DJAI-549), never from the plan.
* Facts before a choice (`per_bar`: `bar`, `drums`, `kick_beats`, `bass`, `melody`, `voice`) use these names; `bar_facts`
  keeps its sentences for the model but builds them from the same fields.
* A choice that cannot be built is an error with a reason, never silently another intro (as `first_groove` already does).
