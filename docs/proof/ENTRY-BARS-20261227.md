# Entry bars: pass mark (written 27 Dec 2026, before the first run on a real song)

Change: `groove_loop.entry_bars` lists the engine's entry first, then every bar a whole number of four-bar phrases
from where drums and bass come in (the first of four bars with both), in the first third of the song and no later than
the first chorus of the section map after that. `groove_build.entry_facts` builds the engine's intro in front of each
and runs the checks of any build; a failed check is its reason. No check or threshold is changed. No drop is detected.

**Pass, both of:**

1. At least two usable bars on at least 4 of the songs 05, 16, 19, 23, 30. Usable: no judged check failed. A check
   not judged is listed beside the bar and is not a pass of that check.
2. No approved intro changed: the default build of the nine songs 19 21 23 25 27 29 31 32 17 is identical to the
   build at `cc822bea` in decoded audio, checks, status and deliver.

Run: `build_song(..., intro_list=4)` per song; `rep["intros"][0]["entries"]` holds the bars.

## Result

Not run yet.
