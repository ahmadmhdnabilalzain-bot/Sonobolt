"""The confirming-agent interface: ``confirm-requests`` (questions out) and ``confirm-apply`` (answers in).
Stubbed analysis records in ``tmp_path``; no network, no ffprobe, no models."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from djai.lean import cli, confirmed, lyrics_ref


def write_analysis(work, *, cue=30, missed=True, dur=200.0, words=True):
    work.mkdir(parents=True, exist_ok=True)
    n = 60
    active = [1 if (missed and 10 <= i < 26) or i >= cue else 0 for i in range(n)]
    tokens = ["" if i < cue else "w" for i in range(n)]
    rec = {
        "grid": {"bars": [2.0 * i for i in range(n + 1)], "regular": True},
        "first_vocal_bar": cue,
        "bars": {"vocal_active": active, "tokens": tokens},
        "source": {"duration_s": dur},
    }
    (work / "analysis.json").write_text(json.dumps(rec), encoding="utf-8")
    if words:
        asr = {
            "words": [
                {"word": f" w{i}", "start": 60.0 + i, "end": 60.5 + i}
                for i in range(20)
            ]
        }
        (work / "asr.json").write_text(json.dumps(asr), encoding="utf-8")


@pytest.fixture(autouse=True)
def tags(monkeypatch):
    monkeypatch.setattr(
        lyrics_ref,
        "ffprobe_tags",
        lambda p: {
            "artist": "An Artist",
            "title": f"Title of {Path(p).stem}",
            "album": "An Album",
            "duration": 200.0,
        },
    )


def test_request_has_tags_cue_words_flags_and_the_proposal(tmp_path):
    write_analysis(tmp_path / "w" / "a")
    [req] = confirmed.confirm_requests([Path("/in/a.mp3")], tmp_path / "w")
    assert (
        req["stem"] == "a"
        and req["title"] == "Title of a"
        and req["artist"] == "An Artist"
        and req["album"] == "An Album"
    )
    assert req["engine_cue_bar"] == 30 and req["engine_first_vocal_s"] == 60.0
    assert len(req["first_words"]) == confirmed.REQUEST_WORDS == 12
    assert req["first_words"][0] == {"word": "w0", "start_s": 60.0}
    assert (
        "possible_missed_opening_vocal" in req["flags"]
        and req["proposed_first_vocal_s"] == 20.0
    )


def test_default_lists_songs_with_analysis_and_no_confirmed_file_and_all_lists_the_rest(
    tmp_path,
):
    w = tmp_path / "w"
    write_analysis(w / "plain", missed=False)
    write_analysis(w / "done")
    (w / "done" / "confirmed.json").write_text(
        json.dumps({"first_vocal_s": 20.0}), encoding="utf-8"
    )
    songs = [Path("/in/plain.mp3"), Path("/in/done.mp3"), Path("/in/noanalysis.mp3")]
    got = confirmed.confirm_requests(songs, w)
    assert [r["stem"] for r in got] == ["plain"] and got[0][
        "proposed_first_vocal_s"
    ] is None
    allr = confirmed.confirm_requests(songs, w, include_all=True)
    assert [r["stem"] for r in allr] == ["plain", "done"] and allr[1][
        "has_confirmed"
    ] is True
    assert (
        "possible_missed_opening_vocal" not in allr[1]["flags"]
    )  # confirmed: no proposal


def test_apply_writes_confirmed_json_and_the_round_trip_loads(tmp_path):
    w = tmp_path / "w"
    write_analysis(w / "a")
    out = tmp_path / "req.json"
    cli.main(["confirm-requests", "/in/a.mp3", "--work", str(w), "--out", str(out)])
    [req] = json.loads(out.read_text())
    answers = tmp_path / "answers.json"
    answers.write_text(
        json.dumps(
            [
                {
                    "stem": req["stem"],
                    "first_vocal_s": req["proposed_first_vocal_s"],
                    "source": "a lyrics page",
                    "genius_url": "https://example.org/x",
                    "genius_order": ["hook", "verse 1"],
                    "opens_with": "hook",
                    "note": "n",
                    "checked_by": "a person",
                    "ignored_key": 1,
                }
            ]
        ),
        encoding="utf-8",
    )
    cli.main(["confirm-apply", str(answers), "--work", str(w)])
    got = confirmed.load_confirmed(w / "a")
    assert (
        got["first_vocal_s"] == 20.0
        and got["opens_with"] == "hook"
        and "ignored_key" not in got
    )
    assert got["genius_order"] == ["hook", "verse 1"]
    assert (
        confirmed.bar_for_time([2.0 * i for i in range(61)], got["first_vocal_s"]) == 10
    )
    assert (
        confirmed.confirm_requests([Path("/in/a.mp3")], w) == []
    )  # now confirmed: no further request


def test_bad_answers_are_error_rows_not_crashes(tmp_path, capsys):
    w = tmp_path / "w"
    write_analysis(w / "a", dur=100.0)
    rows = [
        {"stem": "nope", "first_vocal_s": 5},
        {"stem": "a", "first_vocal_s": -1},
        {"stem": "a", "first_vocal_s": "5"},
        {"stem": "a", "first_vocal_s": 150},
        {"stem": "../a", "first_vocal_s": 5},
        {"first_vocal_s": 5},
        "junk",
        {"stem": "a", "first_vocal_s": 12.5, "checked_by": "x"},
    ]
    answers = tmp_path / "ans.json"
    answers.write_text(json.dumps(rows), encoding="utf-8")
    res = confirmed.confirm_apply(answers, w)
    assert [r["status"] for r in res] == ["error"] * 7 + ["written"]
    assert "unknown stem" in res[0]["reason"] and "inside the song" in res[3]["reason"]
    assert confirmed.load_confirmed(w / "a")["first_vocal_s"] == 12.5
    cli.main(["confirm-apply", str(answers), "--work", str(w)])
    out = capsys.readouterr().out
    assert "error: nope unknown stem" in out and "written: a first_vocal_s=12.5" in out


def test_answers_must_be_a_list(tmp_path):
    f = tmp_path / "a.json"
    f.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError):
        confirmed.confirm_apply(f, tmp_path)


def test_no_transcription_gives_empty_words(tmp_path):
    write_analysis(tmp_path / "w" / "a", words=False)
    [req] = confirmed.confirm_requests([Path("/in/a.mp3")], tmp_path / "w")
    assert req["first_words"] == []
