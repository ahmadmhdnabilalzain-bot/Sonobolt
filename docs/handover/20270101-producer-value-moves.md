# Proposal: an instrument's own value moves over bars (rank 9 of the survey; 1 January 2027)

State: the new module is **built** and **measured**; the change to shared files is **proposed, not made**. Nobody has heard a move.

## What the producer writes
```
{"name": "bass", "sound": "bass.reese", "moves": {"values.brightness": [[45, 0.1], [49, 0.9]]}, "play": [...]}
```
A move like the others (`[bar, value, shape]`), named `values.<name>`, in that value's own range. One such move on a track.

## How: no instrument and no registry changes
`make(events, rate, values)` gives the same samples every time, so `producer/value_moves.py` plays the same notes at a few settings along
the move and crossfades them by the curve. The settings are an eighth of the value's whole range apart at most (2 to 9 of them).
Only values that change the tone may move; time and pitch values (glide, detune, speed, drop, attack, release) would blend two different
waves. The list is `value_moves.TONE`, with three exceptions in `NOT`.

## Measured
Stand-in material, the branches of the renderer (`966b0b2`), basses and synths (`f34f49d`) merged in a scratch tree (not pushed).
- Half-and-half of two settings against the sound set halfway, 12 basses and 26 synths, worst of three places: all 90 pairs of sound and
  value that may move differ by under -20 dB, 86 of them under -30. The brightness of `bass.acid` (-4), `bass.slap` and `bass.wobble`
  does not, so it is shut out. Glide, detune, speed, drop: -16 to +6.
- A whole sweep (brightness 0.1 to 0.9 over 8 bars) against the bass's own voice given a filter that really moves:

| Settings played | 2 | 3 | 5 | 8 | 14 |
| --- | --- | --- | --- | --- | --- |
| bass.house, eighths | -20 | -28 | -39 | -48 | -58 |
| bass.reese, eighths | -10 | -15 | -23 | -32 | -42 |
| bass.pluck, eighths | -14 | -19 | -27 | -35 | -45 |
| bass.acid, eighths (excluded) | -6 | -7 | -9 | -12 | -18 |

- Through the renderer: unchanged score, both tracks kept from the cache; another curve, only that track remade; `bars=(9, 13)` equals the
  same bars of the whole; a value that may not move, one out of range and two moves on a track are refused in words.
- With the patch: the renderer's, the score's and this page's tests pass together (113).
- Cost: one render of the track a setting. 8 bars of eighths on `bass.house`: 0.04 s still, 0.46 s moved (8 settings, first time).

## Limits
- The made basses set their loudness by setting, so an opening filter gets brighter and not louder (house: -14.3 to -14.5 dB by bar, reese:
  -15.7 to -16.1). A build also wants a `level` move.
- The errors compare waves, not what an ear notices. Drums, chops and the recorded instruments were not measured.
- Only pitched sounds may move: drum values were not measured. A new sound is allowed to move by the NAME of its value. `tests/test_lean_producer_value_moves.py` re-measures every made bass; the
  synths need the same line when they are joined.
- A hit moved in pitch (`semitones`) is drums and chops only, so the two never meet.
- If nine renders are too dear on a long track, `MOST = 6` about halves it (-23 dB or better on the three basses above).

## The change to shared files (for the lead to apply)
`git apply` takes the block below on a tree that has the lead's branch and the renderer's (`966b0b2`) merged. `producer/value_moves.py` and its test come with this branch.

```diff
diff --git a/src/djai/lean/producer/render.py b/src/djai/lean/producer/render.py
index 675647e..049a879 100644
--- a/src/djai/lean/producer/render.py
+++ b/src/djai/lean/producer/render.py
@@ -180,6 +180,7 @@ def _job(track: dict, score: dict, material, clock: Clock, total: int, style: st
         job.sound = _chop_sound(material, track["sound"][5:], chop) if chop else sound_registry.sounds()[track["sound"]]
         job.role = track.get("role") or job.sound.role
         job.values = track.get("values") or {}
+        job.moving = {k.removeprefix("values."): v for k, v in moves.items() if k.startswith("values.") and v}
         job.notes = notes_of(track, job.sound, score, material, clock, tuned=not chop,
                              groove=_groove(material) if track.get("groove") else ())
         if not job.notes:
@@ -206,7 +207,7 @@ def _identity(material) -> str:
 
 def _key(job: Job, score: dict, track: dict, material) -> str:
     """All that the made track depends on: not its level, pan, sends or duck, which the desk does."""
-    told = [job.clock.bpm, job.clock.rate, job.total, job.bars, job.role, job.strip, job.moves, job.fx, job.spans, job.chokes]
+    told = [job.clock.bpm, job.clock.rate, job.total, job.bars, job.role, job.strip, job.moves, job.fx, job.spans, job.chokes, job.moving]
     if job.sound is not None:
         told += [job.sound.name, id(job.sound.make) if not track["sound"].startswith("chop.") else score["chops"][track["sound"][5:]],
                  job.sound.values(job.values), [(n.start, n.length, n.pitch, n.velocity, n.semis) for n in job.notes]]
diff --git a/src/djai/lean/producer/render_track.py b/src/djai/lean/producer/render_track.py
index cdc8330..ba3adaf 100644
--- a/src/djai/lean/producer/render_track.py
+++ b/src/djai/lean/producer/render_track.py
@@ -14,7 +14,7 @@ import numpy as np
 from ..booth import fx_registry
 from ..daw.automation import Lane
 from ..daw.timeline import TempoMap
-from . import devices, sound_registry
+from . import devices, sound_registry, value_moves
 from .render_mix import band_energies, loudness
 from .render_parts import Clock, Note, RenderError, envelope
 
@@ -42,6 +42,7 @@ class Job:
     fx: list = field(default_factory=list)
     spans: tuple = ()                              # frames of silence
     chokes: tuple = ()                             # frames at which its group cuts what rings
+    moving: dict = field(default_factory=dict)     # {value of the sound: its points}, at most one
 
 
 @dataclass
@@ -92,9 +93,15 @@ def _put(buf: np.ndarray, x: np.ndarray, at: int, until: int, edge: int) -> None
     buf[at:at + n] += piece
 
 
-def _make(job: Job, events: list, values: dict) -> np.ndarray:
+def _make(job: Job, events: list, values: dict, at: int = 0) -> np.ndarray:
+    """``at``: the frame of the remix at which ``events`` begin."""
     try:
-        x = np.asarray(job.sound.make(events, job.clock.rate, values), np.float32)
+        if job.moving:
+            ((value, points),) = job.moving.items()
+            x = value_moves.play(job.sound, events, job.clock.rate, values, value, lambda n: envelope(points, at, at + n, job.clock),
+                                 min(p[1] for p in points), max(p[1] for p in points))
+        else:
+            x = np.asarray(job.sound.make(events, job.clock.rate, values), np.float32)
     except Exception as exc:  # noqa: BLE001 - whatever an instrument raises, the track's name goes with it
         raise RenderError(f"track {job.name!r}: {job.sound.name} could not play: {type(exc).__name__} {exc}") from exc
     if x.ndim != 2 or x.shape[1] != 2 or not np.isfinite(x).all():
@@ -115,7 +122,7 @@ def _play_sound(job: Job, buf: np.ndarray) -> None:
             first = plain[0][1].start
             events = [sound_registry.Event((n.start - first) / rate, n.length, n.pitch, n.velocity, 0 if steady else k)
                       for k, n in plain]
-            _put(buf, _make(job, events, values), first, c1, edge)
+            _put(buf, _make(job, events, values, first), first, c1, edge)
         for k, n in here:               # a hit moved in pitch is made alone and played faster or slower
             if n.semis:
                 x = _make(job, [sound_registry.Event(0.0, n.length, n.pitch, n.velocity, 0 if steady else k)], values)
diff --git a/src/djai/lean/producer/score.py b/src/djai/lean/producer/score.py
index b8e1809..4b811ef 100644
--- a/src/djai/lean/producer/score.py
+++ b/src/djai/lean/producer/score.py
@@ -61,6 +61,8 @@ puts them (0: on the grid). ``sends``: dB into "room", "hall" and "echo".
   song bar, 1, 2 (half time) or 0.5. ``pitch``: semitones, -5 to 5. ``gain``: dB. ``fade``: [in, out] in beats.
 
 **moves** go over remix bars, [bar, value, shape], the shape being how the way TO that point goes ("hold": stay, then jump): "level" (dB), "lowpass" and "highpass" (Hz), "pan", "room", "hall", "echo" (dB), "width" (0 to 1.5).
+And one of the sound's own tone values, as "values.brightness" in that value's range: brightness, bright, drive, width, movement, metal,
+resonance, breath, noise or vowel where a pitched sound has it (not the brightness of bass.acid, bass.slap and bass.wobble).
 
 **fx** of the whole remix: "riser" and "snare_roll" (``from``, ``to``), "downlifter" (``from``, ``to``), "impact", "crash" and "reverse" (``at``: where it
 is heard), "silence" (``from``, ``to``: everything but the tracks in ``but``).
@@ -77,7 +79,7 @@ import math
 import re
 
 from ..booth import fx_registry
-from . import sound_registry
+from . import sound_registry, value_moves
 
 KINDS = ("intro", "verse", "pre", "chorus", "build", "drop", "break", "bridge", "outro")
 ROLES = ("kick", "snare", "hats", "percussion", "bass", "chords", "lead", "texture", "voice", "song", "fx")
@@ -236,13 +238,19 @@ def _play(play: dict, track: dict, sound, bars: int, song: dict | None) -> list[
     return out
 
 
-def _moves(moves: dict, bars: int) -> list[str]:
+def _moves(moves: dict, bars: int, sound=None) -> list[str]:
     out = []
+    if sum(what.startswith("values.") for what in moves) > 1:
+        out.append("one value of an instrument moves on a track")
     for what, points in moves.items():
-        if what not in MOVES:
-            out.append(f"moves are {', '.join(MOVES)}; not {what!r}")
+        name = what.removeprefix("values.")
+        if name != what and sound and value_moves.may_move(sound, name):
+            low, high = sound.params[name].low, sound.params[name].high
+        elif what in MOVES:
+            low, high = MOVES[what]
+        else:
+            out.append(f"moves are {', '.join(MOVES)} and values.<a tone value of the sound>; not {what!r}")
             continue
-        low, high = MOVES[what]
         bad = [p for p in points if not (isinstance(p, list) and len(p) in (2, 3) and _number(p[0], 1, bars + 1) and _number(p[1], low, high)
                                          and (len(p) == 2 or p[2] in SHAPES))]
         out += [f"{what} {p}: [bar 1 to {bars + 1}, {low} to {high}, {'/'.join(SHAPES)}]" for p in bad]
@@ -288,7 +296,7 @@ def _track(track: dict, names: list[str], score: dict, bars: int, song: dict | N
         out.append(f"sends {bad}: room, hall and echo, -60 to 6 dB")
     for play in track.get("play") or []:
         out += _play(play, track, sound, bars, song)
-    return out + _moves(track.get("moves") or {}, bars)
+    return out + _moves(track.get("moves") or {}, bars, sound)
 
 
 def _buses(buses: dict, names: list[str]) -> list[str]:
```
