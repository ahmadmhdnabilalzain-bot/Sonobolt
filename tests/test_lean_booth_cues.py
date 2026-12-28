"""A cue written as a rule, a row of strokes of the writer's own, and the four scratches (old and two new), on made-up songs."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean.booth import closelook, cues, score as sc, turntable  # noqa: E402
from djai.lean.booth.song import DeckSong  # noqa: E402
from booth_three import three  # noqa: E402

RATE = 44100
BAR = int(4 * 60 / 128 * RATE)
BARS = 130
SCORES = sorted((Path(__file__).parent / "booth_scores").glob("scratch_*.json"))
NEW = [p for p in SCORES if not p.stem.endswith("old")]


def _song(no: str) -> DeckSong:
    """A kick on every beat, a held chord, and one long word on the second beat of every bar."""
    n = BARS * BAR + RATE
    t = np.arange(n) / RATE
    hit = np.arange(int(0.2 * RATE)) / RATE
    drums = np.zeros(n)
    for k in range(BARS * 4):
        drums[k * BAR // 4:k * BAR // 4 + len(hit)] += 0.4 * np.sin(2 * np.pi * 55 * hit) * np.exp(-hit / 0.05)
    u = np.arange(int(0.8 * RATE)) / RATE
    word = sum(0.15 / h * np.sin(2 * np.pi * 330 * h * u) for h in (1, 2, 3, 4, 5)) * np.clip(u / 0.003, 0, 1) * np.clip(
        u[::-1] / 0.02, 0, 1)
    voice = np.zeros(n)
    for bar in range(BARS):
        voice[bar * BAR + BAR // 4:bar * BAR + BAR // 4 + len(word)] = word
    parts = {"drums": drums, "bass": np.zeros(n), "vocals": voice,
             "other": 0.03 * sum(np.sin(2 * np.pi * hz * t) for hz in (220.0, 277.2, 329.6))}
    parts = {k: np.repeat(v[:, None], 2, 1).astype(np.float32) for k, v in parts.items()}
    song = DeckSong(no, 128.0, 0, BARS, {**parts, **three(parts), "mix": sum(parts.values())}, fixed_trim=0.0)
    song.__dict__["mode"] = {"kind": "major or minor", "tuning_cents": 0.0, "stands": 1.0, "notes": [0, 400, 700]}
    return song


@pytest.fixture(scope="module")
def songs():
    return {no: _song(no) for no in ("09", "42", "46")}


def test_the_cue_rule_finds_the_next_words_start(songs):
    assert cues.first_onset(songs["46"], "voice", 4.4628) == pytest.approx(5.25, abs=0.005)
    with pytest.raises(ValueError, match="onset"):
        cues.apply({"scratches": [{"song": "46", "part": "voice", "cue_bar": BARS + 2, "cue": "onset"}]}, songs)


def test_a_chain_refuses_what_is_no_stroke():
    audio = np.zeros((RATE, 2))
    _, receipt = turntable.perform({"pattern": "chain", "chain": [["wobble", 1]], "beats": 1, "cue_s": 0.1}, audio, RATE, 128)
    assert receipt["refused"]["rule"] == "format"


@pytest.mark.parametrize("path", NEW, ids=lambda p: p.stem)
def test_the_four_scratches_play_on_the_beat_from_a_clean_onset(songs, path):
    score = json.loads(path.read_text())
    refused, _ = sc.check(cues.apply(score, songs)[0], songs, RATE)
    assert not refused, refused
    for k, item in enumerate(score["scratches"]):
        assert (item["at"] + item["spec"]["beats"] / 4) % 1 == 0, "ends on a 1"
        found = {c["name"]: c for c in closelook.look(score, songs, k)}
        for name in ("scratch_sample", "scratch_start", "scratch_end"):
            if name in found and found[name]["judged"]:
                assert found[name]["passed"], f"scratch {k + 1} {name}: {found[name]['why']}"


def test_each_scratch_is_a_score_of_its_own(songs):
    assert len(SCORES) == 12 and len(NEW) == 8
    for path in SCORES:
        score = json.loads(path.read_text())
        assert score["plays"] == [] and len(score["scratches"]) == 1      # DJAI-659: nothing mixed
        refused, _ = sc.check(cues.apply(score, songs)[0], songs, RATE)
        assert not refused, f"{path.stem}: {refused}"


def test_a_chain_varies_like_a_hand_and_repeats_with_its_seed():
    audio = np.zeros((8 * RATE, 2))
    audio[RATE:2 * RATE] = 0.3 * np.sin(2 * np.pi * 330 * np.arange(RATE) / RATE)[:, None]
    spec = {"pattern": "chain", "chain": [["baby", 4], ["release", 1]], "beats": 3, "cue_s": 1.0}

    def played(**more):
        return turntable.perform({**spec, **more}, audio, RATE, 128)

    (a, said), (b, _), (c, _), (d, plain) = played(seed=3), played(seed=3), played(seed=4), played(human=0)
    assert np.array_equal(a, b) and not np.array_equal(a, c) and not np.array_equal(a, d)
    assert any("variation (seed 3)" in x for x in said["differs"]) and any("no variation" in x for x in plain["differs"])
