"""The screen's data and its JavaScript state (DJAI-560): what is drawn must be what the engine plays."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from djai.lean.booth import engine
from djai.lean.booth import score as booth_score
from djai.lean.booth_screen import export
from djai.lean.booth.song import DeckSong

RATE = 44100
STATE_JS = export.WEB / "state.js"


def _song(no, bpm=120.0, bars=16):
    n = int(round(bars * 4 * 60 / bpm * RATE))
    x = np.full((n, 2), 0.25, np.float32)
    return DeckSong(no, bpm, 0, bars, {k: x for k in ("mix", "drums", "bass", "vocals", "other")})


SONGS = {"a": _song("a"), "b": _song("b")}
SCORE = {
    "bars": 16,
    "tempo": [[1, 120], [9, 120], [13, 124]],
    "plays": [
        {"id": "a1", "song": "a", "from": 1, "at": 1, "bars": 8, "moves": {"level": [[5, 0], [9, -60]]}},
        {"id": "b1", "song": "b", "from": 3, "at": 5, "bars": 8, "loop": 2, "reverse": True,
         "moves": {"drums": [[5, -60], [9, -60], [9, 0]], "hp": [[5, 2000], [9, 20]]}},
        {"id": "a2", "song": "a", "from": 9, "at": 13, "bars": 4, "time": 2},
    ],
    "scratches": [{"at": 4, "song": "b", "part": "voice", "cue_bar": 2, "spec": {"beats": 4}}],
}
RECEIPT = {"refused": None, "version": "v", "scratches": [{"scratch": 1, "at": 4, "refused": None, "did": {
    "beats": 4, "moves": [{"at": 1, "beats": 0.5, "from_ms": 0, "to_ms": 100, "shape": "hand"}], "fader": [[1, 1.25]]}}]}


def _states(data: Path, times: list[float]) -> list[dict]:
    script = (f"import {{stateAt}} from {json.dumps(STATE_JS.as_uri())};"
              "import {readFileSync} from 'node:fs';"
              f"const d = JSON.parse(readFileSync({json.dumps(str(data))}));"
              f"console.log(JSON.stringify({json.dumps(times)}.map((t) => stateAt(d, t))));")
    return json.loads(subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, check=True,
                                     text=True).stdout)


def test_plays_go_to_decks_that_are_free():
    assert export.decks(SCORE["plays"]) == [0, 1, 0]
    five = [{"song": str(i), "at": 1, "bars": 4} for i in range(5)]
    assert export.decks(five) == [0, 1, 2, 3, 4]
    back_to_back = [{"song": "a", "at": 1, "bars": 4}, {"song": "b", "at": 5, "bars": 4}]
    assert export.decks(back_to_back) == [0, 1]


def test_data_holds_the_mix_clock_the_songs_and_the_scratch_in_seconds():
    d = export.data(SCORE, RECEIPT, SONGS)
    assert len(d["beats"]) == 16 * 4 + 1 and d["beats"][4] == 2.0
    assert d["decks"] == 4 and set(d["songs"]) == {"a", "b"}
    assert len(d["songs"]["a"]["peaks"]["voice"]) == 32 * export.PEAKS_PER_S
    s = d["scratches"][0]
    assert (s["start"], s["end"], s["cue"]) == (6.0, 8.0, 2.0)
    assert s["moves"][0] == {"start": 6.0, "length": 0.25, "from": 0.0, "to": 0.1, "shape": "hand"}
    assert s["fader"] == [[6.0, 6.125]]


def test_a_refused_score_has_no_screen():
    with pytest.raises(ValueError, match="refused"):
        export.data(SCORE, {"refused": {"reason": "x"}}, SONGS)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_screen_shows_the_places_the_engine_plays(tmp_path):
    data = tmp_path / "data.json"
    data.write_text(json.dumps(export.data(SCORE, RECEIPT, SONGS)))
    tempo = booth_score.tempo_map(SCORE, RATE)
    bars = [1.0, 4.0, 6.5, 8.0, 10.25, 14.0]
    times = [booth_score.frame(tempo, b) / RATE for b in bars]
    states = _states(data, times)
    for bar, state in zip(bars, states):
        assert state["bar"] == pytest.approx(bar, abs=1e-3)
    at = dict(zip(bars, states))
    song_s = lambda song_bar: (song_bar - 1) * 2.0      # both songs are 120 BPM from frame 0
    assert at[1.0]["decks"][0]["time"] == pytest.approx(song_s(1), abs=0.002)
    assert at[1.0]["decks"][1] is None
    # reversed two-bar loop from song bar 3: each pass starts at its end and runs back
    assert at[6.5]["decks"][1]["time"] == pytest.approx(song_s(3 + 0.5), abs=0.002)
    assert at[8.0]["decks"][1]["time"] == pytest.approx(song_s(3 + 1.0), abs=0.002)
    assert at[14.0]["decks"][0]["time"] == pytest.approx(song_s(9.5), abs=0.002)
    assert at[6.5]["decks"][0]["level"] == pytest.approx(-22.5, abs=0.01)
    assert at[6.5]["decks"][1]["parts"]["drums"] == -60 and at[10.25]["decks"][1]["parts"]["drums"] == 0
    assert at[6.5]["decks"][1]["hp"] == pytest.approx(2000 * (20 / 2000) ** (1.5 / 4), rel=1e-3)
    assert at[4.0]["scratch"]["deck"] == 0 or at[4.0]["scratch"]["deck"] == 1
    assert at[4.0]["scratch"]["open"] and at[6.5]["scratch"] is None
    assert at[1.0]["balance"] == -1


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_roll_loop_reverse_brake_and_spinback_are_where_the_engine_plays_them(tmp_path):
    """The song's samples say where they are in it, so the rendered audio tells the engine's place in the song."""
    n = 32 * 2 * RATE
    ramp = np.repeat((np.arange(n, dtype=np.float32) / n * 0.5)[:, None], 2, axis=1)
    song = DeckSong("r", 120.0, 0, 32, {k: ramp for k in ("mix", "drums", "bass", "vocals", "other")})
    cases = {
        "roll": ({"roll": {"at": 3, "beats": 4, "slice": 1}}, [2.5, 3.1, 3.6, 4.5]),
        "loop": ({"loop": 2}, [2.5, 3.5, 6.25]),
        "reverse": ({"reverse": True}, [2.5, 5.25]),
        "brake": ({"brake": {"at": 5, "beats": 4}}, [4.5, 5.25, 5.5]),
        "spinback": ({"spinback": {"at": 5, "beats": 2}}, [4.5, 5.1, 5.3]),
    }
    for name, (extra, bars) in cases.items():
        score = {"bars": 8, "tempo": [[1, 120]], "plays": [{"id": "p", "song": "r", "from": 9, "at": 1, "bars": 8, **extra}]}
        audio = engine.render(score, {"r": song}, limit=False).audio[:, 0]
        data = tmp_path / f"{name}.json"
        data.write_text(json.dumps(export.data(score, {"version": "v"}, {"r": song})))
        times = [(b - 1) * 2.0 for b in bars]
        for bar, t, state in zip(bars, times, _states(data, times)):
            heard = audio[int(round(t * RATE))] / 10 ** (song.trim_db / 20) * n / 0.5 / RATE
            assert state["decks"][0]["time"] == pytest.approx(heard, abs=0.02), (name, bar)


def test_move_shapes_and_gate_follow_the_score(tmp_path):
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    score = {"bars": 8, "tempo": [[1, 120]], "plays": [{
        "id": "p", "song": "a", "from": 1, "at": 1, "bars": 8, "gate": {"at": 5, "beats": 4, "every": 1, "open": 0.5},
        "moves": {"level": [[1, -20, "slow"], [3, 0, "hold"], [5, -10]], "voice.hp": [[1, 500]]}}]}
    data = tmp_path / "d.json"
    data.write_text(json.dumps(export.data(score, {"version": "v"}, SONGS)))
    deck = [s["decks"][0] for s in _states(data, [2.0, 6.0, 8.1, 8.4])]
    assert deck[0]["level"] == pytest.approx(-15) and deck[1]["level"] == pytest.approx(0)
    assert not deck[2]["silent"] and deck[3]["silent"]
    assert deck[0]["partFx"] == {"voice": ["hp"]}
