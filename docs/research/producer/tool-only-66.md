# Song 66, first tool-only version (test pilot, train 2)

Score: `tool-only-66.json` (beside this file). Made on a throwaway merge of the builders' branch heads of 2027-01-01, not on
any branch. Every choice below is a tool's or a check's answer; where two tools disagree, the one followed is named.
Measured only: nobody has heard it.

To play it, the agent must expand `"bass_line"` (the bass branch does; see gap A1).

## Choices

| What | Chosen | Whose answer |
| --- | --- | --- |
| Style, tempo | club, 125 BPM (the song's own) | `style club`: 122 to 130, keep the song's tempo |
| Form | "built drops", full, 148 bars | `forms.tool` (the producer cannot call it: gap A2); keeps 71 % of the distinct lines |
| Singer | the form's takes, echo -18 and hall -20 | form; check `vocal_space` |
| Kick, clap | style patterns; kick tuned 58.27 Hz, length 0.42, click 1, level 0 | `style club`; `kick_choice` (its level -6 dropped after the balance check) |
| Hats, percussion | `drum_groove` per section, `adani` layer in the drops | `drum_groove`, `rhythm` |
| Drop lead | the song's recorded hook, song bars 101 to 105, high-pass 170, 2:1, duck 2 dB | `form`, `style club` |
| Chords | the song's own, offbeat stabs in drops 2 and 4, `pad.warm`, attack 10 ms, +6 | `chords`, `style club`, check `pads` |
| Bass | `"bass_line": true`, shape held | `bass_line`; shape after check `pitch_clash` |
| Builds | build 1 `build_up` loop on song bar 91, build 2 `build_up` unlike it; pad bed left out; half a bar of silence; the song's instruments under both | `build_up`, `loops`, checks `style_rules` and `builds` |
| Turns | `section_turns`, seed 3 | `section_turns` |
| Master | -10.5 LUFS | `style club` (the quieter form), `engineer squashed` |

## Result (third render)

Faults: `loudness`, `kick_sound`, `flam`, `pitch_clash`, `builds` (build 1), `chops` (the reverse voice), `motif`.
Gone since the first render: `style_rules`, `low_runs`, `vocal_space`, `gaps`. Each fault left is a gap below.

## Gaps: what stops the producer from doing it alone

Join and agent:
- A1. A plain merge drops wiring: `"bass_line": true` writes no bass (bass vs agent builder), `vocal_plan` is not a tool (voice), `kick_choice` takes no `line` (hits).
- A2. `{"tool": "form"}` answers "there is no tool 'form'", though the club manual says to use it.

Material:
- M1. `words from 1 to 129` answers `[]` (no transcription), and `sung` then returns `[]` without a word. The lines read by sound are there.

Form (style-club):
- F1. A section "plays song" but names no take of the song's instruments.
- F2. Its takes end or begin inside singing (some twenty `studio` lines).
- F3. Build 1 gets the loop twice: once from the form's takes, once from `build_up`.
- F4. Verse and break have no bass; the owner's working order wants bass wherever he sings (`low_runs` -29 and -35 dB).
- F5. Break 1 begins with 1 s of nothing (take at bar 88.57): `gaps` fault in the first render.

Style manual (style-club):
- S1. It names the sounds `pad` and `bass`; neither exists.
- S2. "high-pass 170 Hz" names no device; `highpass` is refused (`eq` has it).

Build and turns (daw-survey):
- D1. `build_up` adds a pad bed that `style_rules` forbids in builds.
- D2. It writes no `silence` for the hole that `style_rules` demands.
- D3. Without the bed, build 1 falls 4.2 to 7.6 dB before the hole.
- D4. Its reverse voice is silent or 18 dB under; its snare roll has 21 % of hits over 25 ms loose.
- D5. `drum_groove` writes levels of -5 and -11 on top of the style's balance: hats 7 to 14 dB under it.

Kick (hits):
- H1. `kick_choice(line=<bass line>)` answers "from 52 to 68 does not lie in bars 1 to 60" for any whole-song line.
- H2. It says no click (-34 dB) with click already 1; check `kick_sound` wants F 55 Hz, it chose Bb 58 Hz. Its level -6 put the clap 6 dB over the kick.

Bass:
- B1. `bass line top` gives `pitch_clash` 40 to 47 %; `held` does not clear it and there is no way to drop the layer.

Checks:
- C1. `loudness` compares integrated loudness (-12.7) with `master.lufs`, which means the loudest 8 bars (-10.53 measured).
- C2. `motif` faults a drop led by the song's recorded hook, the style's first choice.
- C3. `vocal_space` faults a voice with no `sends`, though left out means the style's usual sends.

Other:
- R1. The `adani` layer writes a bus with no compressor (`glue`).
- R2. `flam`: 39 old drum hits in the takes stand 12 to 60 ms beside new ones; no tool takes them out.
- P1. `pad.warm` for stabs is inaudible as it comes (attack 0.6 s).
