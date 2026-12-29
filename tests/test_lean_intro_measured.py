"""The made faults through the measured checks only (DJAI-657): free, nothing is asked or sent. Synthetic songs."""
from __future__ import annotations

import json

import numpy as np
import pytest

pytest.importorskip("librosa")
pytest.importorskip("soundfile")

from djai.lean import audio_io, cli, intro_ear, intro_expect, intro_measured, intro_state, intro_trap, listen_api  # noqa: E402
from djai.lean.groove_types import STEMS  # noqa: E402

RATE, BPM = 44100, 120
BEAT = RATE // 2
BAR = 4 * BEAT


def _song(seed: int, bars: int = 24) -> dict:
    """Stems of a plain 120 BPM song: a kick on every beat, a hat between, a bass note, a chord and, from the entry, a
    voice."""
    rng = np.random.default_rng(seed)
    t = np.arange(BEAT) / RATE
    kick = np.sin(2 * np.pi * (50 * t + 2.0 * (1 - np.exp(-t * 40)))) * np.exp(-t * 25) * 0.5
    hat = rng.standard_normal(BEAT // 2) * np.exp(-np.arange(BEAT // 2) / (RATE * 0.02)) * 0.08
    attack = np.minimum(np.arange(BEAT) / (0.005 * RATE), 1.0)          # a hit that starts at once reads as a click
    beat = kick * attack
    beat[BEAT // 2:] += hat * attack[:BEAT // 2]
    n = bars * BAR
    time = np.arange(n) / RATE
    stems = {"drums": np.tile(beat, bars * 4), "bass": 0.12 * np.sin(2 * np.pi * (55 + 7 * seed) * time),
             "other": sum(0.04 * np.sin(2 * np.pi * f * (1 + 0.06 * seed) * time) for f in (262, 330, 392)),
             "vocals": np.zeros(n)}
    sung = time[8 * BAR:]
    stems["vocals"][8 * BAR:] = 0.15 * np.sin(2 * np.pi * 440 * sung + 8 * np.sin(2 * np.pi * 3 * sung))
    stems["vocals"][8 * BAR:8 * BAR + BEAT] *= attack
    return {k: np.repeat(v[:, None], 2, axis=1).astype(np.float32) for k, v in stems.items()}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """Two songs as any build leaves them: stems, a finished file (8 bars of intro, then the song) and ``_qa.json``."""
    tmp = tmp_path_factory.mktemp("measured")
    out = tmp / "out"
    out.mkdir()
    songs = []
    for seed, name in ((1, "01 - A - Name"), (2, "02 - B - Other")):
        stems = _song(seed)
        folder = tmp / "stems" / name
        folder.mkdir(parents=True)
        for stem in STEMS:
            audio_io.save_wav(folder / f"{'melody' if stem == 'other' else stem}.wav", stems[stem], RATE)
        audio = (stems["drums"] + stems["bass"] + stems["other"] + stems["vocals"])[:BAR * 24]
        audio = np.concatenate([np.zeros((441, 2), np.float32), audio])
        audio_io.save_wav(out / f"{name} intro.wav", audio, RATE)
        work = out / f"{name}_work"                              # what a build keeps: its source, not the faults
        song_of = audio[441:]
        source = intro_expect.expected(song_of[:8 * BAR], song_of[8 * BAR:12 * BAR])
        intro_state.put(work, "expected", source, RATE)
        intro_state.put(work, "vocals", stems["vocals"][:9 * BAR].mean(axis=1), RATE)
        intro_state.put(work, "voice", stems["vocals"][8 * BAR:10 * BAR].mean(axis=1), RATE)
        intro_state.put(work, "melody", stems["other"][:4 * BAR].mean(axis=1), RATE)
        intro_state.note(work, {"tonic": seed, "expected_gain_db": 0.0,
                                "edit": {"bpm": float(BPM), "intro_bars": 8}})
        (out / f"{name}_qa.json").write_text(json.dumps(
            {"bpm": BPM, "intro_bars": 8, "beat1_s": 441 / RATE, "entry_s": (441 + 8 * BAR) / RATE,
             "output": {"name": f"{name} intro.wav"}}))
        songs.append(tmp / f"{name}.mp3")
    return songs, out, tmp / "stems"


@pytest.fixture(scope="module")
def table(built):
    songs, out, stems = built
    return intro_measured.run(songs, out)


def test_every_clip_of_both_songs_is_judged_and_nothing_is_asked(table, built):
    names = {*intro_trap.UNTOUCHED, *intro_trap.FAULTS, *intro_measured.HALF}
    assert {(r["song"], r["was"]) for r in table["rows"]} == {(n, w) for n in (1, 2) for w in names}
    assert not (built[1] / "spend.json").exists() and not (built[1] / "questions").exists()
    assert json.loads((built[1] / "trap" / "measured.json").read_text())["rows"]
    got = {(r["was"], r["passed"]) for r in table["rows"]}
    for name in (*intro_trap.UNTOUCHED, *intro_trap.FAULTS, "level_jump_3db"):
        assert (name, True) in got and (name, False) not in got, (name, table["rows"])
    printed = intro_measured.table(table)
    assert not table["passed"] and "at least 5 approved intros" in printed      # two songs are not the mark
    assert "full strength named 10 of 10" in printed, printed
    assert "full strength named" in printed and "Name" not in printed and "Other" not in printed


def test_the_command_needs_no_caps_and_sends_nothing(built, monkeypatch, capsys):
    songs, out, stems = built

    def never(*a, **k):
        raise AssertionError("a request")

    monkeypatch.setattr(intro_ear.Door, "ask", never)
    monkeypatch.setattr(listen_api, "listen", never)
    try:
        cli.main(["intros", "trap", *map(str, songs), "--measured", "--engine", "groove", "--out", str(out),
                  "--stems", str(stems)])
    except SystemExit as stop:
        assert stop.code == cli.NEEDS_ATTENTION                  # not passed; the table below shows it ran
    assert "checks that fire" in capsys.readouterr().out


def test_a_name_counts_only_when_new_fitting_and_at_the_place():
    clean = [{"check": "off_beat", "bar": 2, "what": ""}]
    jump = {"check": "abrupt_switch", "bar": 9, "what": ""}
    assert intro_measured.judge("level_jump", [*clean, jump], clean, 8)[0]
    assert intro_measured.judge("level_jump_3db", [jump], clean, 8)[0]
    assert not intro_measured.judge("level_jump", [{**jump, "bar": 3}], clean, 8)[0]         # elsewhere
    assert not intro_measured.judge("late_beat", [jump], clean, 8)[0]                        # not that fault's check
    assert not intro_measured.judge("late_beat", clean, clean, 8)[0]                         # fired untouched too
    assert not intro_measured.judge("untouched_1", clean, clean, 8)[0]
    assert intro_measured.judge("untouched_1", [], [], 8)[0]
