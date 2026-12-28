"""Three tasks that show the shape the others follow."""
from __future__ import annotations

from .core import Task, base, play, with_play


def _bass_swap(h):
    before, after = h.part("01", "bass", 16, 17), h.part("01", "bass", 17, 21)
    new_before, new_after = h.part("02", "bass", 17 - 0.5, 17), h.part("02", "bass", 17, 21)
    return [("old bass there before bar 17", before > -30, f"{before:.0f} dB"),
            ("old bass gone from bar 17", after < before - 20, f"{after:.0f} dB"),
            ("new bass from bar 17", new_after > -30 and new_before < new_after - 15, f"{new_before:.0f} then {new_after:.0f} dB"),
            ("old voice still there", h.part("01", "voice", 17, 21) > -35, "")]


_SWAP = with_play("a", moves={"low": [[17, 0], [17, -60]]})
_B_LATE = with_play("b", _SWAP, moves={"low": [[17, 0]]})

TASKS = [
    Task(id="bass-swap", control="moves.low",
         text="Both songs are running together from mix bar 17. On the 1 of bar 17 take the bass out of the old song "
              "(a) and leave the new song's (b) bass in. The old song's voice must still be heard.",
         solution=_B_LATE, wrong=with_play("a", moves={"low": [[19, 0], [19, -60]]}),
         used=lambda s: bool({"low", "hp"} & set(play(s, "a").get("moves", {}))), check=_bass_swap),
    Task(id="echo-out", control="moves.echo",
         text="The old song (a) stops at the end of mix bar 16. Make its last word repeat and die away over the next two "
              "bars, a repeat every three quarters of a beat.",
         start=base(plays=[{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 16}]),
         solution=base(plays=[{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 16, "echo_beats": 0.75,
                               "echo_feedback": 0.65, "moves": {"echo": [[16, -60], [16, -3], [17, -3]]}}]),
         wrong=base(plays=[{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 16}]),
         used=lambda s: bool({"echo", "voice.echo"} & set(play(s, "a").get("moves", {}))) or any(      # the voice's own send counts
             f.get("kind", "").startswith("delay.") for f in play(s, "a").get("fx", [])),
         check=lambda h: [
             ("repeats after the song has stopped", h.amp(1000, 17, 17.75) > -40, f"{h.amp(1000, 17, 17.75):.0f} dB"),
             ("they die away", h.amp(1000, 18.25, 19) < h.amp(1000, 17, 17.75) - 6, f"{h.amp(1000, 18.25, 19):.0f} dB"),
             ("the song itself has stopped", h.part("01", "bass", 17.5, 18.5) < -40, "")]),
    Task(id="reverse", control="reverse",
         text="Play mix bar 8 of the old song (a) backwards, and only that bar; before and after it the song goes on as written.",
         solution=base(plays=[{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 7},
                              {"id": "r", "song": "01", "from": 8, "at": 8, "bars": 1, "reverse": True},
                              {"id": "a2", "song": "01", "from": 9, "at": 9, "bars": 16}]),
         wrong=base(),
         start=base(plays=[{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 24}]),
         used=lambda s: any(p.get("reverse") for p in s["plays"]),
         check=lambda h: [
             ("the word ends bar 8 instead of starting it",
              h.amp(1000, 8.7, 9) > h.amp(1000, 8, 8.3) + 10, f"{h.amp(1000, 8, 8.3):.0f} / {h.amp(1000, 8.7, 9):.0f} dB"),
             ("bar 7 is forwards", h.amp(1000, 7, 7.3) > h.amp(1000, 7.7, 8) + 10, ""),
             ("bar 9 is forwards", h.amp(1000, 9, 9.3) > h.amp(1000, 9.7, 10) + 10, "")]),
]
