"""Songs at different tunings are put to one, and a clash that no key name shows is refused (DJAI-647). Made-up songs detuned by
known cents: these show the reading and the sums, not how a join sounds."""
from __future__ import annotations

import json

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean.booth import engine, library, rehearse, run, score as sc, tuning  # noqa: E402
from djai.lean.booth.song import load  # noqa: E402
from booth_three import three  # noqa: E402

RATE = 44100
BEAT = RATE // 2
BAR = 4 * BEAT
BARS = 24


def _tune(cents: float) -> np.ndarray:
    """A melody that moves over a major scale, a note a beat, with overtones, ``cents`` from A = 440."""
    notes = (0, 4, 7, 5, 9, 7, 4, 2, 0, 11, 9, 7, 5, 4, 2, 7)
    out = []
    for k in range(BARS * 4 + 2):
        hz = 261.626 * 2 ** ((notes[k % len(notes)] * 100 + cents) / 1200)
        t = np.arange(BEAT) / RATE
        fade = np.clip(np.minimum(t, t[::-1]) / 0.01, 0, 1)
        out.append(fade * sum(0.1 / h * np.sin(2 * np.pi * hz * h * t) for h in (1, 2, 3)))
    return np.concatenate(out)[:BARS * BAR + RATE]


def _folder(root, no, cents):
    root.mkdir(parents=True)
    n = BARS * BAR + RATE
    hit = np.arange(int(0.2 * RATE)) / RATE
    drums = np.zeros(n)
    for k in range(BARS * 4):
        drums[k * BEAT:k * BEAT + len(hit)] += 0.6 * np.sin(2 * np.pi * 55 * hit) * np.exp(-hit / 0.05)
    quiet = np.zeros(n)
    parts = {"drums": drums, "bass": quiet, "vocals": quiet, "other": _tune(cents)}
    parts |= three(parts)
    parts["mix"] = drums + parts["other"]
    for name, x in parts.items():
        np.save(root / f"{name}.npy", np.stack((x, x), 1).astype(np.float32))
    (root / "song.json").write_text(json.dumps({"no": no, "bpm": 120.0, "beat0": 0, "bars": BARS, "key": {"camelot": "8B"}}))


@pytest.fixture(scope="module")
def songs(tmp_path_factory):
    root = tmp_path_factory.mktemp("tuned")
    for no, cents in (("01", 0.0), ("02", 35.0), ("03", -40.0)):
        _folder(root / no, no, cents)
    return root


def _score(second="02", **play):
    return {"bars": 12, "tempo": [[1, 120]], "plays": [
        {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8},
        {"id": "b", "song": second, "from": 1, "at": 5, "bars": 8, **play}]}


def _decks(songs, score):
    return {p["song"]: load(songs / p["song"]) for p in score["plays"]}


@pytest.mark.parametrize("no, cents", [("01", 0), ("02", 35), ("03", -40)])
def test_a_songs_tuning_is_read(songs, no, cents):
    assert tuning.reading(load(songs / no)) == pytest.approx(cents, abs=5)


def test_every_song_is_moved_to_one_tuning_with_all_that_is_taken_of_it(songs):
    score = {**_score(), "shots": [{"song": "02", "part": "music", "from": 1, "beats": 1, "at": [2], "key": 2}],
             "scratches": [{"at": 3, "song": "02", "part": "music", "cue_bar": 1, "spec": {"beats": 2, "pattern": "chirp"}}]}
    done = tuning.apply(score, _decks(songs, score))
    by = done["_tuned"]["moved"]["b"]
    assert by == pytest.approx(-35, abs=5) and "a" not in done["_tuned"]["moved"]
    assert done["plays"][1]["key"] == pytest.approx(by / 100) and done["shots"][0]["key"] == pytest.approx(2 + by / 100)
    assert done["scratches"][0]["_cents"] == by and tuning.apply(done, {}) is done
    assert not sc.check(done, _decks(songs, score))[0] and "key" not in score["plays"][1]
    to_the_song = tuning.apply({**_score(), "tune_to": "02"}, _decks(songs, _score()))
    assert to_the_song["_tuned"]["moved"] == {"a": pytest.approx(35, abs=5)}


def test_it_sounds_at_one_tuning(songs):
    def heard(score):
        x = engine.render(score, _decks(songs, score), only={"b"}, limit=False, measure="other").audio[5 * BAR:11 * BAR, 0]
        from djai.lean.booth import mode
        return mode.of({"other": np.stack((x, x), 1)}, RATE)["tuning_cents"]

    assert heard(_score()) == pytest.approx(0, abs=5)                      # the music of b, as the deck sounds it
    assert heard(_score(tune_off="the singer's own pitch")) == pytest.approx(35, abs=5)


def test_a_clash_no_key_name_shows_is_refused_and_the_tuned_join_passes(songs, tmp_path):
    def tuned(score):
        r = rehearse.rehearse(score, songs, 4, 10, cache=tmp_path)
        return next(f for f in r["findings"] if f["name"] == "tuning"), r["text"]

    found, text = tuned(_score())
    assert found["passed"] and "tuned +35 cents, moved -35 to the mix's +0 (A = 440)" in text, text
    found, text = tuned(_score(tune_off="left on purpose"))
    assert not found["passed"] and found["judged"] and "cents apart as played" in found["why"], found
    assert "left as it is on purpose" in text and "tuning" in text.splitlines()[-1]
    one_after = _score(tune_off="x", at=9.5, bars=3)                       # following within two bars counts too
    one_after["plays"][0]["bars"] = 8
    assert not tuned(one_after)[0]["passed"]


def test_a_tuning_that_cannot_be_read_is_said_and_not_passed(songs, monkeypatch, tmp_path):
    real = tuning.reading
    monkeypatch.setattr(tuning, "reading", lambda song: None if song.no == "02" else real(song))
    r = rehearse.rehearse(_score(), songs, 4, 10, cache=tmp_path)
    found = next(f for f in r["findings"] if f["name"] == "tuning")
    assert not found["judged"] and "song 02 is not sure" in found["why"] and "tuning not sure" in r["text"]


def test_the_list_of_songs_and_a_run_show_each_songs_tuning(songs, tmp_path):
    text = library.text(library.rows(songs))
    assert "tuned +35 cents" in text and "tuned -40 cents" in text
    assert run.run(_score("03"), songs, tmp_path) in (0, 2)
    seen = json.loads((tmp_path / "receipt.json").read_text())
    assert any("moved +40" in x for x in seen["differs"]), seen["differs"]
    assert next(c for c in seen["measured"] if c["name"] == "tuning")["passed"]


def test_a_word_put_on_another_beat_than_its_own_is_warned_of(songs, tmp_path):
    for no in ("01", "02"):                                       # a word on song bar 3 beat 2.25: 4 s in, and a quarter beat
        (songs / no / "words.json").write_text(json.dumps([{"start": 4.625, "end": 5.0, "word": "yalla", "p": 1}]))
    try:
        shot = {"song": "02", "part": "voice", "from": 3.3125, "beats": 1, "at": [6.0625]}            # lands on beat 1.25
        r = rehearse.rehearse({**_score(), "shots": [shot]}, songs, 4, 10, cache=tmp_path)
        assert 'the word "yalla" is sung on beat 2.25 of its bar and lands on beat 1.25' in r["text"], r["text"]
        r = rehearse.rehearse({**_score(), "shots": [{**shot, "at": [6.3125]}]}, songs, 4, 10, cache=tmp_path)
        assert "warning:" not in r["text"]
        late = _score(at=5.25)
        late["plays"][1]["bars"] = 7
        r = rehearse.rehearse(late, songs, 4, 10, cache=tmp_path)
        assert "play b: its words land +1 beats off their place" in r["text"]
    finally:
        for no in ("01", "02"):
            (songs / no / "words.json").unlink()


def test_a_beat_taken_away_and_slammed_back_holds_when_it_is_said_to_be_meant(songs):
    def failed(*meant, bars=(5, 8)):
        score = {"bars": 12, "tempo": [[1, 120]], "meant": list(meant), "plays": [
            {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 12,
             "moves": {"beat": [[1, 0], [bars[0], 0], [bars[0], -60], [bars[1], -60], [bars[1], 0]]}}]}
        r = rehearse.rehearse(score, songs, 3, 11)
        assert "refused" not in r, r["text"]
        return {f["name"] for f in r["findings"] if f["judged"] and not f["passed"] and not f["advisory"]}, r["text"]

    plain, _ = failed()
    assert {"hole", "level_jump"} & plain
    away = {"what": "beat_away", "from": 5, "to": 8, "why": "the voice alone, then the floor"}
    found, text = failed(away)
    assert not {"hole", "level_jump"} & found, text
    assert {"hole", "level_jump"} & failed({**away, "from": 9, "to": 10})[0]           # said of other bars: no excuse
    def stepped(*meant):
        r = rehearse.rehearse({"bars": 12, "tempo": [[1, 120]], "meant": list(meant), "plays": [
            {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 12,
             "moves": {"level": [[1, 0], [5, 0], [5, -12], [8, -12], [8, 0]]}}]}, songs, 3, 11)
        return next(f["passed"] for f in r["findings"] if f["name"] == "level_jump")

    drop, slam = ({"what": "level_jump", "from": b, "to": b + 0.5, "why": w} for b, w in ((5, "drop"), (8, "slam")))
    assert not stepped() and not stepped(slam) and stepped(drop, slam)
    assert "up to 4 bars" in sc.check({"bars": 12, "tempo": [[1, 120]], "plays": [],
                                       "meant": [{**away, "to": 10}]}, {})[0][0]
