"""The DJ listener and its repair splice (djai.lean.listener).

Synthetic only: the splice keeps every sample outside the repaired window, the listener names a level jump, a
hole and a doubled low end on clips built to have them and stays quiet on a clean blend, the ratings fit
learns a planted relation, the repair loop keeps a better alternative and leaves an unflagged join alone, and
the rating page serves only listed clips and stores only valid ratings.
None of this says the listener agrees with a DJ's ear: it has no owner ratings yet.
"""
import http.client
import importlib.util
import json
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean.audio_io import save_wav
from djai.lean.levels import MASTER_CEILING_DBTP, true_peak
from djai.lean.listener import listen, repair, splice

RATE = 44100
BEAT = 0.5          # 120 BPM
JOIN = {"seam": 0, "name": "a -> b", "a": 20.0, "b": 26.0, "score": 6.0}


def song(seconds: float, seed: int, f0: float, bass: float = 55.0) -> np.ndarray:
    """Kick every beat, hats on the off-beats, a chord and a bass line: enough to have a pulse, a key and a low end."""
    rng = np.random.default_rng(seed)
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    x = 0.12 * sum(np.sin(2 * np.pi * f0 * r * t) for r in (1.0, 1.26, 1.5))
    x += 0.25 * np.sin(2 * np.pi * bass * t)
    ph = (t % BEAT)
    x += 0.6 * np.sin(2 * np.pi * 60 * ph) * np.exp(-ph / 0.06)
    oh = ((t + BEAT / 2) % BEAT)
    x += 0.08 * rng.standard_normal(n) * np.exp(-oh / 0.02)
    return np.stack([x, x * 0.98], axis=1).astype(np.float32) * 0.5


def blend(a: np.ndarray, b: np.ndarray, start: float, length: float) -> np.ndarray:
    """A plays to ``start + length``; B enters at ``start`` and the faders cross over ``length`` seconds."""
    s, n = int(start * RATE), int(length * RATE)
    out = np.zeros((s + len(b), 2), np.float32)
    out[:s + n] += a[:s + n] * np.r_[np.ones(s), np.linspace(1, 0, n)][:, None]
    out[s:] += b * np.r_[np.linspace(0, 1, n), np.ones(len(b) - n)][:, None]
    return out


def score_of(x: np.ndarray, a: float, b: float) -> dict:
    f = listen.features(x, RATE, a, b)
    return {**listen.score(f), "features": f}


def test_clean_blend_is_not_flagged():
    x = blend(song(20, 1, 220), song(20, 2, 220 * 1.5), 6.0, 8.0)        # related keys, 8 s crossfade
    r = score_of(x, 6.0, 14.0)
    assert not r["weak"], r


def test_level_jump_is_named():
    a, b = song(20, 1, 220), song(20, 2, 220 * 1.5) * 2.5                # B 8 dB hotter
    r = score_of(blend(a, b, 6.0, 8.0), 6.0, 14.0)
    assert any("level jumps" in w for w in r["reasons"]), r


def test_hole_is_named():
    x = np.concatenate([song(7, 1, 220), np.zeros((int(1.2 * RATE), 2), np.float32), song(8, 2, 330)])
    r = score_of(x, 7.6, 7.6)
    assert r["features"]["gap_s"] >= 1.0 and any("hole" in w for w in r["reasons"]), r


def test_two_low_ends_are_named():
    a, b = song(20, 1, 220, bass=55.0), song(20, 2, 220 * 1.5, bass=82.0)
    s = int(6 * RATE)
    x = np.concatenate([a[:s], a[s:s + 8 * RATE] + b[:8 * RATE], b[8 * RATE:14 * RATE]])   # both at full for 8 s
    r = score_of(x, 6.0, 14.0)
    assert r["features"]["low_pile_db"] > 2.0 and any("low ends" in w for w in r["reasons"]), r


def test_fit_learns_a_planted_relation_and_says_when_it_does_not():
    rng = np.random.default_rng(0)
    rows = []
    for _ in range(24):
        f = {k: float(rng.normal()) for k in listen.FEATURES}
        rows.append({"features": f, "rating": float(np.clip(3 - 1.2 * f["level_step_db"], 1, 5))})
    m = listen.fit(rows)
    assert m["loo_mae"] < m["mean_guess_mae"]
    noise = [{"features": r["features"], "rating": float(rng.integers(1, 6))} for r in rows]
    m2 = listen.fit(noise)
    assert m2["loo_mae"] >= 0.9 * m2["mean_guess_mae"]
    assert 0 <= listen.predict(m, rows[0]["features"]) <= 10


def _with_join(mix: np.ndarray, t0: float, t1: float, seed: int) -> np.ndarray:
    """The same mix with [t0, t1) replaced by other sound: a different join, same songs around it."""
    out = mix.copy()
    i0, i1 = int(t0 * RATE), int(t1 * RATE)
    out[i0:i1] = 0.3 * np.random.default_rng(seed).standard_normal((i1 - i0, 2)).astype(np.float32)
    return out


def test_splice_keeps_every_sample_outside_the_window():
    rng = np.random.default_rng(3)
    mix = (0.2 * rng.standard_normal((60 * RATE, 2))).astype(np.float32)
    lead, longer = 12345, 777                        # the re-render starts earlier and its join runs 777 samples longer
    alt = 0.7 * np.concatenate([np.zeros((lead, 2), np.float32), mix[:30 * RATE],
                                0.3 * rng.standard_normal((4 * RATE + longer, 2)).astype(np.float32),
                                mix[34 * RATE:]])
    sp = splice.plan_splice(mix, alt, RATE, (29.5, 34.5), guess_in=(lead + 900) / RATE, guess_out=(lead + longer) / RATE)
    assert sp is not None and abs(sp["gain"] - 1 / 0.7) < 0.01 and sp["shift_s"] == pytest.approx(longer / RATE, abs=1e-4)
    i0, i1 = int(sp["in_s"] * RATE), int(sp["out_s"] * RATE)
    assert i0 <= 29.5 * RATE and i1 >= 34.5 * RATE
    out, _ = splice.splice(mix, alt, i0, i1, sp["lag_in"], sp["lag_out"], sp["gain"], RATE)
    assert len(out) == len(mix) + longer
    assert out[:i0].tobytes() == mix[:i0].tobytes()
    assert out[len(out) - (len(mix) - i1):].tobytes() == mix[i1:].tobytes()


def test_splice_holds_the_ceiling_with_a_local_dip():
    rng = np.random.default_rng(8)
    mix = (0.05 * rng.standard_normal((40 * RATE, 2))).astype(np.float32)
    alt = mix.copy()
    alt[int(30.0 * RATE):int(30.1 * RATE)] = 1.0                      # a 0 dBFS burst inside the re-rendered window
    out, dip_db = splice.splice(mix, alt, 25 * RATE, 35 * RATE, 0, 0, 1.0, RATE)
    assert 20 * np.log10(true_peak(out)) <= MASTER_CEILING_DBTP and dip_db < -3.0
    calm = slice(int(29.5 * RATE), int(29.6 * RATE))                   # half a second from the burst: not dipped
    assert np.array_equal(out[calm], alt[calm])
    assert out[:25 * RATE].tobytes() == mix[:25 * RATE].tobytes()
    assert out[35 * RATE:].tobytes() == mix[35 * RATE:].tobytes()


def test_splice_refuses_a_window_over_the_ceiling(monkeypatch):
    """The true peak is measured again after the splice: without the ride the burst is caught there."""
    rng = np.random.default_rng(9)
    mix = (0.05 * rng.standard_normal((40 * RATE, 2))).astype(np.float32)
    alt = mix.copy()
    alt[int(30.0 * RATE):int(30.1 * RATE)] = 1.0
    monkeypatch.setattr(splice, "peak_ride", lambda x, rate: np.ones(len(x)))
    with pytest.raises(splice.OverCeiling):
        splice.splice(mix, alt, 25 * RATE, 35 * RATE, 0, 0, 1.0, RATE)


def test_splice_refuses_when_the_rerender_never_matches():
    rng = np.random.default_rng(4)
    mix = (0.2 * rng.standard_normal((50 * RATE, 2))).astype(np.float32)
    alt = (0.2 * rng.standard_normal((50 * RATE, 2))).astype(np.float32)
    assert splice.plan_splice(mix, alt, RATE, (20.0, 25.0), 0.0, 0.0) is None


def test_repair_keeps_a_better_shape_and_leaves_the_other_join_alone(tmp_path: Path):
    rng = np.random.default_rng(5)
    mix = (0.2 * rng.standard_normal((80 * RATE, 2))).astype(np.float32)
    joins = [{"seam": 0, "name": "a -> b", "a": 20.0, "b": 26.0, "score": 4.0, "critic": 5.0},
             {"seam": 1, "name": "b -> c", "a": 55.0, "b": 61.0, "score": 8.0, "critic": 7.0}]
    scores = {"baseline": (5.0, 4.0), "long_blend": (6.5, 7.5), "cut_on_phrase": (4.0, 9.0)}

    def render(pair, shape, out_dir):
        out_dir.mkdir(parents=True)
        x = mix if shape.technique == "own" else _with_join(mix, 19.0, 27.0, 9)
        save_wav(out_dir / "mix.wav", x, RATE)
        (out_dir / "name").write_text(shape.technique if shape.technique != "own" else "baseline")

    def judge(out_dir, work, model):
        c, lis = scores[(out_dir / "name").read_text()]
        return {"critic": c, "listener": lis, "combined": 0.5 * (c + lis), "a": 20.0, "b": 26.0}

    shapes = [SimpleNamespace(technique="own", echo=False)] * 2
    alts = {n: SimpleNamespace(technique=n, echo=False) for n in ("long_blend", "cut_on_phrase")}
    r = repair.repair_join([None] * 2, shapes[0], joins[0], mix, RATE, repair.Trial(tmp_path, render=render, judge=judge),
                           alts=alts)
    assert r["kept"] == "long_blend", r["why"]           # cut_on_phrase scores higher but the critic rates it 1 lower
    out = r["audio"]
    i0, i1 = int(r["splice"]["in_s"] * RATE), int(r["splice"]["out_s"] * RATE)
    assert i0 <= 19.0 * RATE and i1 >= 27.0 * RATE
    assert out[:i0].tobytes() == mix[:i0].tobytes() and out[i1:].tobytes() == mix[i1:].tobytes()
    assert out[int(50 * RATE):int(70 * RATE)].tobytes() == mix[int(50 * RATE):int(70 * RATE)].tobytes()   # join 1 untouched


def test_repair_keeps_the_join_when_nothing_beats_it(tmp_path: Path):
    mix = (0.2 * np.random.default_rng(6).standard_normal((60 * RATE, 2))).astype(np.float32)

    def render(pair, shape, out_dir):
        out_dir.mkdir(parents=True)
        save_wav(out_dir / "mix.wav", mix, RATE)

    trial = repair.Trial(tmp_path, render=render,
                         judge=lambda d, w, m: {"critic": 6.0, "listener": 6.0, "combined": 6.0, "a": 20.0, "b": 26.0})
    r = repair.repair_join([None] * 2, SimpleNamespace(technique="own", echo=False), JOIN, mix, RATE, trial,
                           alts={"long_blend": SimpleNamespace(technique="long_blend", echo=False)})
    assert r["kept"] is None and "audio" not in r


def test_repair_judges_a_fallback_sound_once(tmp_path: Path):
    """``mix.plan`` plays the tempo cut for any shape when the tempos can't meet: two shapes, one sound, one judgement."""
    mix = (0.2 * np.random.default_rng(7).standard_normal((60 * RATE, 2))).astype(np.float32)
    judged = []

    def render(pair, shape, out_dir):
        out_dir.mkdir(parents=True)
        save_wav(out_dir / "mix.wav", mix, RATE)
        return "big_gap" if shape.technique == "big_gap" else "tempo_cut"

    def judge(d, w, m):
        judged.append(d.name)
        return {"critic": 6.0, "listener": 6.0, "combined": 6.0, "a": 20.0, "b": 26.0}
    alts = {n: SimpleNamespace(technique=n, echo=False) for n in ("long_blend", "bass_swap_bar")}
    r = repair.repair_join([None] * 2, SimpleNamespace(technique="big_gap", echo=False), JOIN, mix, RATE,
                           repair.Trial(tmp_path, render=render, judge=judge), alts=alts)
    assert judged == ["join00_baseline", "join00_long_blend"]
    assert r["tried"]["bass_swap_bar"] == {"played": "tempo_cut", "same_as": "long_blend"}


def _rate_module():
    path = Path(__file__).resolve().parents[1] / "tools" / "listener" / "rate.py"
    spec = importlib.util.spec_from_file_location("listener_rate", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_rating_page_serves_listed_clips_and_saves_valid_ratings(tmp_path: Path):
    rate = _rate_module()
    clips = tmp_path / "clips"
    clips.mkdir()
    (clips / "m_j00.mp3").write_bytes(b"ID3 fake")
    (tmp_path / "secret.txt").write_text("not a clip")
    order = [{"id": "m_j00", "file": "m_j00.mp3"}]
    ratings = tmp_path / "ratings.json"
    srv = ThreadingHTTPServer(("127.0.0.1", 0), rate.make_handler(clips, ratings, order, "tok"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    here = f"127.0.0.1:{port}"

    def call(method, path, body=b"", **headers):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.putrequest(method, path, skip_host=True)
        for k, v in {"Host": here, **headers}.items():
            c.putheader(k.replace("_", "-"), v)
        c.putheader("Content-Length", str(len(body)))
        c.endheaders(body)
        r = c.getresponse()
        return r.status, r.read()

    def rate_with(rating, **override):
        h = {"Origin": f"http://{here}", "Content_Type": "application/json", "X_Rating_Token": "tok", **override}
        return call("POST", "/rate", json.dumps(rating).encode(), **h)[0]
    good = {"clip": "m_j00", "rating": 2, "words": "two basses"}
    try:
        status, page = call("GET", "/?muted=1")
        assert status == 200 and b"tok" in page
        assert json.loads(call("GET", "/clips")[1]) == order
        assert call("GET", "/clip/m_j00.mp3") == (200, b"ID3 fake")
        assert call("GET", "/clip/..%2Fsecret.txt")[0] == 404
        assert call("GET", "/clips", Host="evil.example:80")[0] == 403          # DNS rebinding
        assert rate_with(good, Origin="https://evil.example") == 403          # another site's page
        assert rate_with(good, X_Rating_Token="nope") == 403
        assert rate_with(good, Content_Type="text/plain") == 403
        assert rate_with({**good, "words": "x" * 5000}) == 413
        assert rate_with({**good, "rating": 7}) == 400
        assert rate_with({**good, "rating": True}) == 400
        assert rate_with({**good, "clip": "other"}) == 400
        assert rate_with(good) == 200
        rush = [threading.Thread(target=rate_with, args=({**good, "rating": 4},)) for _ in range(12)]
        for t in rush:
            t.start()
        for t in rush:
            t.join()
    finally:
        srv.shutdown()
    saved = json.loads(ratings.read_text())["ratings"]
    assert [(r["clip"], r["rating"], r["words"]) for r in saved[:1]] == [("m_j00", 2, "two basses")]
    assert len(saved) == 13                         # twelve at once: none lost to a read-modify-write race


def test_ratings_must_stay_out_of_git(tmp_path: Path):
    rate = _rate_module()
    assert rate.in_git(Path(__file__))              # this repository
    outside = tmp_path / "new" / "ratings.json"
    assert not rate.in_git(outside) and not outside.parent.exists()   # checking creates nothing
