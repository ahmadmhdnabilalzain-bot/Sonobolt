"""The old hits taken out of a take: only the hit's third octaves, only around the hit, only as deep as needed."""
import importlib
from types import SimpleNamespace

import numpy as np

from djai.lean.producer import checks, devices, hits_out, render_mix
from djai.lean.producer import score as sc

render = importlib.import_module("djai.lean.producer.render")

RATE = 44100


def tone(hz: float, seconds: float = 2.0) -> np.ndarray:
    return (0.2 * np.sin(2 * np.pi * hz * np.arange(int(seconds * RATE)) / RATE)).astype(np.float32)


def level(x: np.ndarray, hz: float, a: float, b: float) -> float:
    """dB of the part of ``x`` at ``hz`` between seconds ``a`` and ``b``."""
    seg = x[int(a * RATE):int(b * RATE)]
    wave = np.exp(-2j * np.pi * hz * np.arange(len(seg)) / RATE)
    return 20 * np.log10(abs(np.vdot(wave.conj(), seg)) * 2 / len(seg) + 1e-12)


def test_the_cut_takes_only_the_hit_s_bands_down_and_only_around_the_hit():
    x = np.stack([tone(200) + tone(3150)] * 2, 1)
    y = hits_out.apply(x, RATE, [{"s": 1.0, "db": 6.0, "hz": [3175.0]}])
    assert y.shape == x.shape and y.dtype == np.float32
    assert abs(level(y[:, 0], 3150, 1.0, 1.035) - level(x[:, 0], 3150, 1.0, 1.035) + 6) < 0.5     # the named band, by what was asked
    assert abs(level(y[:, 0], 200, 1.0, 1.035) - level(x[:, 0], 200, 1.0, 1.035)) < 0.3           # the rest of the take stays
    assert np.array_equal(y[:int(0.975 * RATE)], x[:int(0.975 * RATE)]) and np.array_equal(y[int(1.07 * RATE):], x[int(1.07 * RATE):])
    assert np.abs(np.diff(y[:, 0])).max() <= np.abs(np.diff(x[:, 0])).max() * 1.05                  # no click at the edges
    assert np.array_equal(hits_out.apply(x, RATE, [{"s": 9.0, "db": 6.0, "hz": [3175.0]}]), x)      # a place outside it


def test_a_cut_is_as_deep_as_needed_and_a_hit_that_needs_more_than_nine_dB_stays():
    hits = [{"s": 0.5, "db": -4.0, "hz": [100.0]}, {"s": 1.0, "db": 2.0, "hz": [100.0]}, {"s": 1.5, "db": -12.0, "hz": [100.0]},
            {"s": 2.0, "db": -0.5, "hz": [100.0]}]
    assert hits_out.depths(hits) == [{"s": 0.5, "db": 5.0, "hz": [100.0]}, {"s": 2.0, "db": 8.5, "hz": [100.0]}]


def drums(seconds: float = 8.0) -> np.ndarray:
    """A hit every half second: a thud at 180 Hz and a click at 2.4 kHz, 60 ms long."""
    x = np.zeros(int(seconds * RATE), np.float32)
    t = np.arange(int(0.06 * RATE)) / RATE
    hit = (np.exp(-t / 0.015) * (np.sin(2 * np.pi * 180 * t) + 0.5 * np.sin(2 * np.pi * 2400 * t))).astype(np.float32)
    for k in range(1, int(seconds * 2) - 1):
        x[int(k * 0.5 * RATE):int(k * 0.5 * RATE) + len(hit)] += 0.5 * hit
    return x


def bled(bleed: float):
    """A song whose melody part (a tone and a little air) carries its drums."""
    d = drums()
    air = np.random.default_rng(1).standard_normal(len(d)).astype(np.float32)
    parts = {"melody": tone(700, 8.0) * 0.5 + 0.08 * air + bleed * d, "drums": d}
    return SimpleNamespace(rate=RATE, bpm=120.0, take=lambda part, a, b, bpm, stretch=1, pitch=0: np.stack(
        [parts[part][int((a - 1) * 2 * RATE):int((b - 1) * 2 * RATE)]] * 2, 1))


def test_the_hits_the_check_names_against_the_mix_are_named_no_more_after_the_cut():
    material = bled(0.08)
    x = material.take("melody", 1, 5, 120)
    raw, d = x.mean(1), material.take("drums", 1, 5, 120).mean(1)
    other = np.stack([0.1 * np.random.default_rng(2).standard_normal(len(x)).astype(np.float32)] * 2, 1)    # what else the mix plays

    def read(y):
        return checks.old_heard(raw, d, y, y + other, y + other, rate=RATE, bar_s=2.0)["hits"]

    named = lambda hits: [h for h in hits if h["db"] >= checks.HEARD_REFUSE_DB]
    assert len(named(read(x))) >= 8
    cuts = hits_out.solve(read, x, RATE)
    y = hits_out.apply(x, RATE, cuts)
    assert not named(read(y)) and all(c["db"] <= hits_out.MOST_DB for c in cuts)
    quiet = np.ones(len(x), bool)
    for k in range(1, 15):
        quiet[int((k * 0.5 - 0.03) * RATE):int((k * 0.5 + 0.07) * RATE)] = False
    assert np.array_equal(y[quiet], x[quiet])                              # between the hits the take is untouched


def test_a_cut_that_changes_nothing_the_check_reads_is_not_made():
    hits = [{"s": 0.5, "db": -3.0, "hz": [200.0]}]
    assert hits_out.solve(lambda y: hits, np.zeros((RATE, 2), np.float32), RATE) == []


def test_true_cuts_the_hits_the_take_alone_is_named_at():
    material = bled(0.05)
    x = material.take("melody", 1, 5, 120)
    y = hits_out.for_take(material, "melody", 1, 5, x, True, 120.0)
    changed = np.flatnonzero(np.abs(y - x).max(axis=1) > 0) / RATE
    assert len(changed) and all(min(abs(t % 0.5), 0.5 - abs(t % 0.5)) < 0.07 for t in changed)
    assert np.array_equal(hits_out.for_take(material, "melody", 1, 5, x, [], 120.0), x)


def test_the_score_takes_hits_out_true_or_as_places_and_nothing_else():
    assert hits_out.faults(True) is None and hits_out.faults([{"bar": 5.5, "db": 4, "hz": [200]}]) is None
    for wrong in ("yes", [{"bar": 5, "db": 12, "hz": [200]}], [{"bar": 5, "db": 3}], [{"bar": 5, "db": 3, "hz": []}]):
        assert "hits_out is true" in hits_out.faults(wrong)
    play = {"take": [1, 5], "at": 1, "hits_out": True}
    score = {"bpm": 120, "bars": 16, "style": "house", "sections": [{"name": "a", "kind": "intro", "from": 1, "to": 17, "energy": 0.5}],
             "tracks": [{"name": "song", "part": "music", "play": [play]}]}
    facts = {"bars": 8, "parts": ["music"], "tunes": []}
    assert not [x for x in sc.check(score, facts) if "hits_out" in x]
    play["hits_out"] = "yes"
    assert [x for x in sc.check(score, facts) if "hits_out is true" in x]


def test_a_place_written_in_bars_is_cut_where_that_bar_plays():
    places = hits_out.to_bars([{"s": 3.0, "db": 5.0, "hz": [180.0]}], 45, 120.0)
    assert places == [{"bar": 46.5, "db": 5.0, "hz": [180.0]}]
    assert hits_out.to_seconds(places, 45, 120.0, 1, 0.25) == [{"s": 3.25, "db": 5.0, "hz": [180.0]}]
    assert hits_out.to_seconds(places, 45, 120.0, 2)[0]["s"] == 6.0


class NoMaster:
    tail_s, report = 0.0, {}

    def process(self, x, a=0):
        return np.asarray(x, np.float32)


def remix(monkeypatch):
    """A four-bar song (its melody part carries its drums, its music part is air) and a score that takes both."""
    monkeypatch.setattr(devices, "master", lambda *a, **k: NoMaster())
    monkeypatch.setattr(render_mix, "BUS_STRIPS", {})
    monkeypatch.setattr(render, "chain_for", lambda role, style: [])
    material = bled(0.08)
    d = material.take("drums", 1, 5, 120)[:, 0]
    air = 0.1 * np.random.default_rng(2).standard_normal(len(d)).astype(np.float32)
    parts = {"melody": material.take("melody", 1, 5, 120)[:, 0], "drums": d, "music": air}
    material.take = lambda part, a, b, bpm, stretch=1, pitch=0: np.stack([parts[part][int((a - 1) * 2 * RATE):int((b - 1) * 2 * RATE)]] * 2, 1)
    material.bars, material.parts, material.key, material.cents = 4, ("melody", "music", "drums"), "A minor", 0
    material.tunes, material.chords, material.sections, material.words = {}, [], [], []
    material.facts = lambda: {"bars": 4, "parts": material.parts, "tunes": []}
    score = {"bpm": 120, "bars": 16, "style": "house", "key": "A minor",
             "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 17, "energy": 0.9}],
             "tracks": [{"name": "song", "part": "melody", "play": [{"take": [1, 5], "at": 1}]},
                        {"name": "air", "part": "music", "play": [{"take": [1, 5], "at": 1}]}]}
    return material, score


def test_the_renderer_cuts_the_places_written_in_a_take(monkeypatch):
    material, score = remix(monkeypatch)
    plain = render.render(score, material, cache=render.Cache()).tracks["song"]
    score["tracks"][0]["play"][0]["hits_out"] = [{"bar": 1.25, "db": 6, "hz": [200.0]}]          # the hit half a second in
    cut = render.render(score, material, cache=render.Cache()).tracks["song"]
    far = slice(3 * RATE, 4 * RATE)                                   # the track's level is balanced again: that gain taken out
    gain = float(np.sum(cut[far] * plain[far]) / np.sum(plain[far] ** 2))
    assert abs(20 * np.log10(gain)) < 0.2
    changed = np.flatnonzero(np.abs(cut - gain * plain).max(axis=1) > 1e-4) / RATE
    assert len(changed) and 0.47 < changed.min() and changed.max() < 0.58


def test_cures_writes_the_cuts_that_bring_a_refused_take_through_the_check(monkeypatch):
    material, score = remix(monkeypatch)
    line = lambda s: checks.check(render.render(s, material, cache=render.Cache()), s, material, only=("old_drums",))[0]
    before = line(score)
    assert before.state == "fault", before
    got = hits_out.cures(score, material, [{"name": "old_drums", "state": before.state}])
    assert len(got) == 1 and "old hits taken out" in got[0]["what"]
    assert got[0]["score"]["tracks"][0]["play"][0]["hits_out"] and "hits_out" not in score["tracks"][0]["play"][0]
    assert line(got[0]["score"]).state != "fault"
    assert hits_out.cures(score, material, [{"name": "old_drums", "state": "ok"}]) == []


def test_the_hits_a_cut_leaves_are_said_as_places_in_the_remix(monkeypatch):
    material, score = remix(monkeypatch)
    for t in score["tracks"]:
        t["play"][0]["at"] = 5                                                  # the takes come in at remix bar 5
    got = render.render(score, material, cache=render.Cache())
    left = hits_out.left(score, material, got)
    assert left and all(x["track"] == "song" and 5 <= x["bar"] < 9 and x["db"] >= checks.HEARD_REFUSE_DB and x["hz"] for x in left)
    assert [x["bar"] for x in left] == sorted(x["bar"] for x in left) and abs(left[0]["bar"] - 5.25) < 0.05    # half a second in
    cut = hits_out.cures(score, material, [{"name": "old_drums", "state": "fault"}], rendered=got)[0]["score"]
    assert len(hits_out.left(cut, material, render.render(cut, material, cache=render.Cache()))) < len(left) / 3
