"""Bulk intro runs: scenario flags in every row, the batch summary, the scenarios table, ``--resume``.
Same stubbing conventions as ``test_lean_intros.py`` (``cli.build_deck`` stubbed, no encoder, no real songs).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from djai.lean import cli, intros
from djai.lean.mix import Deck

RATE = 44100


def deck_of(name, **info):
    mix = np.zeros((2 * RATE, 2), np.float32)
    mix[5000, 0] = 0.5
    base = {
        "intro_kind": "generated",
        "cue_bar": 8,
        "first_vocal_s": 31.5,
        "quality": {"beat_ok": True},
    }
    base.update(info)
    return Deck(
        name=name,
        mix=mix,
        vocals=mix.copy(),
        bar_frames=[i * RATE // 4 for i in range(12)],
        bpm=120.0,
        beats_per_bar=4,
        info=base,
    )


def rec_with_missed_run():
    n = 60
    active = [1 if 10 <= i < 26 or i >= 30 else 0 for i in range(n)]
    tokens = ["" if i < 30 else "w" for i in range(n)]
    return {
        "grid": {"bars": [2.0 * i for i in range(n + 1)], "regular": True},
        "first_vocal_bar": 30,
        "bars": {"vocal_active": active, "tokens": tokens},
        "source": {"duration_s": 200.0},
    }


@pytest.fixture
def stubbed(monkeypatch):
    calls = []

    def build(path, work, **kw):
        stem = Path(path).stem
        calls.append(stem)
        if "bad" in stem:
            raise ValueError("no chorus detected")
        if "miss" in stem:
            return deck_of(stem), rec_with_missed_run()
        if "nat" in stem:
            return (
                deck_of(
                    stem,
                    intro_kind="native",
                    native_intro={"passage_bars": 8, "fill_bars": 0},
                ),
                {},
            )
        return (
            deck_of(
                stem,
                native_intro_skipped="engine cue bar 12: kick pattern unreliable: none",
            ),
            {},
        )

    def tp(wav):
        x, _ = sf.read(str(wav), dtype="float32")
        return float(20 * np.log10(np.abs(x).max()))

    def enc(wav, mp3, bitrate="320k"):
        Path(mp3).write_bytes(b"mp3")

    monkeypatch.setattr(cli, "build_deck", build)
    monkeypatch.setattr(intros, "true_peak_dbtp", tp)
    monkeypatch.setattr(intros, "encode_mp3", enc)
    return calls


def songs(*names):
    return [Path(f"/in/{n}.mp3") for n in names]


def report(out):
    data = json.loads((out / "intros_report.json").read_text())
    return [r for r in data if "song" in r], data[-1]["summary"]


def test_rows_carry_flags_and_the_proposal(tmp_path, stubbed):
    rows = intros.run_intros(
        songs("plain", "nat", "miss"), tmp_path / "w", tmp_path / "o"
    )
    plain, nat, miss = rows
    assert (
        plain["flags"] == ["ok_generated", "native_refused"]
        and "ok_native" in nat["flags"]
    )
    assert (
        "possible_missed_opening_vocal" in miss["flags"]
        and miss["proposed_first_vocal_s"] == 20.0
    )
    assert "proposed_first_vocal_s" not in plain
    detail = next(d for d in plain["flag_details"] if d["flag"] == "native_refused")
    assert detail["kind"] == "kick_pattern_unreliable"


def test_a_confirmed_song_is_not_proposed_again(tmp_path, stubbed):
    work = tmp_path / "w" / "miss"
    work.mkdir(parents=True)
    (work / "confirmed.json").write_text(
        json.dumps({"first_vocal_s": 20.0}), encoding="utf-8"
    )
    rows = intros.run_intros(songs("miss"), tmp_path / "w", tmp_path / "o")
    assert (
        "possible_missed_opening_vocal" not in rows[0]["flags"]
        and "proposed_first_vocal_s" not in rows[0]
    )


def test_the_summary_is_at_the_end_of_the_json_and_counts_every_song(
    tmp_path, stubbed, capsys
):
    intros.run_intros(
        songs("plain", "bad", "miss", "nat"), tmp_path / "w", tmp_path / "o"
    )
    rows, summary = report(tmp_path / "o")
    assert [r["song"] for r in rows] == ["plain.mp3", "bad.mp3", "miss.mp3", "nat.mp3"]
    assert summary["songs"] == 4 and summary["ok"] == 3 and summary["refused"] == 1
    assert summary["by_flag"]["refused"] == [
        "bad.mp3"
    ]  # a refused song is in the summary
    assert summary["by_flag"]["ok_generated"] == ["plain.mp3", "miss.mp3"]
    assert summary["by_flag"]["possible_missed_opening_vocal"] == ["miss.mp3"]
    out = intros.console_summary(summary)          # the CLI prints this; the library only logs it
    assert "4 songs, 3 ok, 1 refused" in out and "ok_generated: 2" in out


def test_the_markdown_has_the_scenarios_table_and_the_people_list(tmp_path, stubbed):
    intros.run_intros(songs("plain", "bad", "miss"), tmp_path / "w", tmp_path / "o")
    md = (tmp_path / "o" / "intros_report.md").read_text()
    assert "not a listening test" in md and "## Scenarios in this batch" in md
    assert (
        "| flag | count | songs | meaning | rule |" in md
        and "| ok_generated | 2 | plain.mp3, miss.mp3 |" in md
    )
    needs = md.split("## Needs a person or the confirming agent")[1].split("## Legend")[
        0
    ]
    assert (
        "miss.mp3: possible_missed_opening_vocal; proposed first vocal 20.0 s" in needs
    )
    assert "bad.mp3: refused" in needs and "plain.mp3" not in needs


def test_resume_skips_finished_songs_and_merges_their_rows(tmp_path, stubbed):
    out = tmp_path / "o"
    intros.run_intros(songs("plain", "nat"), tmp_path / "w", out)
    assert stubbed == ["plain", "nat"]
    stubbed.clear()
    rows = intros.run_intros(
        songs("plain", "nat", "miss"), tmp_path / "w", out, resume=True
    )
    assert stubbed == ["miss"]  # only the new song was built
    assert [r["song"] for r in rows] == ["plain.mp3", "nat.mp3", "miss.mp3"]
    saved, summary = report(out)
    assert [r["song"] for r in saved] == [
        "plain.mp3",
        "nat.mp3",
        "miss.mp3",
    ] and summary["songs"] == 3
    assert summary["by_flag"]["ok_generated"] == ["plain.mp3", "miss.mp3"]


def test_resume_needs_both_the_mp3_and_an_ok_row(tmp_path, stubbed):
    out = tmp_path / "o"
    intros.run_intros(songs("plain", "bad"), tmp_path / "w", out)
    stubbed.clear()
    (out / "plain_with_intro.mp3").unlink()  # row without MP3: rebuilt
    intros.run_intros(songs("plain", "bad"), tmp_path / "w", out, resume=True)
    assert stubbed == ["plain", "bad"]  # a refused row is retried too
    stubbed.clear()
    intros.run_intros(
        songs("plain"), tmp_path / "w", out
    )  # no --resume: everything is rebuilt
    assert stubbed == ["plain"]


def test_cli_wires_resume(tmp_path, stubbed):
    argv = [
        "intros",
        "/in/plain.mp3",
        "--work",
        str(tmp_path / "w"),
        "--out",
        str(tmp_path / "o"),
    ]
    cli.main(argv)
    stubbed.clear()
    cli.main([*argv, "--resume"])
    assert stubbed == []


def test_summary_and_markdown_helpers_are_pure():
    rows = [
        intros.refused_row("a.mp3", "ValueError: x"),
        intros.with_flags(
            {"song": "b.mp3", "status": "ok"},
            [{"flag": "ok_native", "rule": "DJAI-315", "why": "w", "severity": "info"}],
        ),
    ]
    s = intros.summarize(rows)
    assert s == {
        "songs": 2,
        "ok": 1,
        "refused": 1,
        "by_flag": {"refused": ["a.mp3"], "ok_native": ["b.mp3"]},
    }
    old = {
        "song": "c.mp3",
        "status": "ok",
        "flags": ["irregular_grid"],
    }  # a row from an older report
    assert "c.mp3: irregular_grid" in "\n".join(intros.scenarios_markdown([old]))
