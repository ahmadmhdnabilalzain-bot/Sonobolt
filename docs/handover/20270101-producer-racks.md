# Layered racks (1 January 2027)

**State: implemented and measured. Nobody has heard any rack, so "sounds finished" or "sounds like a commercial synthesizer" is not claimed.**

Files: `src/djai/lean/producer/racks.py` (how a rack is put together), `sounds_racks.py` (the 24 racks), `tests/test_lean_producer_racks.py`,
`docs/research/producer/RACKS.md` (each rack beside its main sound; `python -m djai.lean.producer.racks write`).

## What there is
`rack.<name>`, registered like any sound, so score, checks and renderer need nothing new. Leads: festival_lead, wide_pluck, ney_over_pad,
oud_soft, qanun_spark, violin_shine, marimba_glass. Chords: air_piano, deep_chord, brass_stab, warm_keys, supersaw_wall, house_organ,
strings_swell. Textures: dark_pad, choir_air. Basses: log_sub, reese_sub, growl_sub. Drums: kick_festival, kick_club, kick_deep, kick_dembow,
clap_stack. Every rack has `blend` (dB on all layers but the first); the kicks have `tune` (the tail's note: set it to the root).

- 2 or 3 layers each; the desk's devices on layers and on the whole; no preset, name or sample of a commercial product.
- The first layer keeps what is under 150 Hz; the others are high-passed there; the whole is mono under 190 Hz.
- Each layer's strike is moved onto the written start (within 2 ms on the usual note); slow swells are left as they are.
- Credits of the recordings inside: `racks.credits(rack)`. A rack with a missing recording is not ready.
- Levels: trimmed to the yardstick's role levels (`brass_stab` 1.2 dB under, for its peaks). Drum racks end in a soft clipper at 0 dBFS.

## Measured
The yardstick holds every rack (table in `SOUNDS.md`). `festival_lead` and `violin_shine` are read an octave down: a layer doubles the note below,
by design. Four minutes of a usual part takes 4 to 24 s with all cores busy (`supersaw_wall` 24, `marimba_glass` 21): the time is in the synth
sounds inside, not in the rack.

## Limits
- Layers are aligned on the usual note; other notes differ by what their recordings differ. A late layer loses its lead-in on a note at time 0.
- A rack's chain works on the whole part, so a compressor in it (`brass_stab`, `supersaw_wall`, kicks) follows the part, not each note.
- Which layers, how loud, which effects: judgement, not matched to any record. The widths and brightness in `RACKS.md` describe, they do not grade.

## Not done
Listening; racks per style variant; `pyproject.toml` package data for `sound_yardstick.json` (not mine).
