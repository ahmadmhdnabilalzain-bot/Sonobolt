# What the draft decides, in order, and what it throws away

Read from `draft.py` on train 4 (`59e54124`). Read, not timed: the seconds come from song 99's timed run.

| # | Decides | Tool | Renders audio |
| --- | --- | --- | --- |
| 1 | variant, tempo, drum set | style tool, drum sets | no |
| 2 | form | `form_for`: lays forms on the song until one fits | no |
| 3 | the form's takes, laid on bar 1 in drops and on the song's grid | form, draft | no |
| 4 | takes as tracks, chords under them | draft | no |
| 5 | kick | `kick_choice`, with the bass line written from the song | reads audio |
| 6 | drum patterns, hand-drum layer, tones, chord rhythm | style, `drum_groove`, `rhythm_choice`, `tone_sets` | reads audio |
| 7 | builds | `buildups_fit`: tries kinds one by one, each rendered and checked | **yes, once a try** |
| 8 | borders, hook doubling, the drop's fallback | `section_turns`, draft, `hook_part` | no |
| 9 | chords again, pad under the singer, beds on the song's chords | draft | no |
| 10 | refused tracks out, balance levels, alike tracks joined | `style_rules` (asked 5 to 10 times) | reads the bass |
| 11 | first mix: lead level, chord part | `lead_level`, `chord_body` on one full render | **yes, the whole song** |

## Where earlier work is thrown away

| Made at | Thrown or remade at | What |
| --- | --- | --- |
| 5 | 11, engineer, play | The bass line is written from the song for the kick, then discarded; every later render writes it again. |
| 7 | 7 | Every build kind that fails its check: rendered, checked, dropped. The more kinds fail, the longer the draft. |
| 4 | 9 | Chords are read from the form's takes, then read again after the fallback added takes. |
| 7 | 9, 10 | A build is judged with its own bed and one beat copy per drum row; its bed's chords are then replaced and the copies joined, so what was judged is not byte for byte what is written. |
| 8 | 10 | A hook doubling or pad the rules refuse: built, then taken out. |
| 10 | 10 | `style_rules` reads the bass and the whole score again on each of its calls. |
| 11 | engineer | The full render's mix is discarded; only the made tracks are kept (cache). |

## First things to cut (to be confirmed by the timing)

1. Build tries: one render of the song's part under a build can serve every kind (same takes, same beat); only the build's own
   tracks need making each time. Ask the build tool's owner.
2. One written bass line, kept for the run, instead of one per use.
3. One `style_rules` call for step 10, its lines shared by the refusals, the levels and the joining.
