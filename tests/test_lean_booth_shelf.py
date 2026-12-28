"""Notes on a song, crates, history, search, track list and broken folders, on made songs."""
import json

import numpy as np
import pytest
import soundfile as sf

from djai.lean.booth import library, notes, shelf

RATE = 44100


def _folder(tmp_path, no, bpm=120.0, bars=8):
    folder = tmp_path / no
    folder.mkdir()
    x = np.zeros((bars * 2 * RATE, 2), np.int16)
    x[::4410] = 8000
    for name in shelf.PARTS:
        np.save(folder / f"{name}.npy", x)
    (folder / "song.json").write_text(json.dumps({"no": no, "bpm": bpm, "beat0": 0, "bars": bars, "scale": 1 / 20000,
                                                  "sections": [], "key": {"key": "A minor", "camelot": "8A", "confidence": 0.5}}))
    return folder


def test_marks_cues_and_loops_are_kept_and_shown(tmp_path):
    folder = _folder(tmp_path, "01")
    notes.set_fields(folder, rating="4", energy=7, labels="wedding, arabic", comment="opener", title="River")
    notes.add_cue(folder, 5, "drop", "after the fill")
    notes.add_loop(folder, 1, 4, "horns")
    said = library.text(library.rows(tmp_path))
    for part in ("01 River", "rating 4", "energy 7", "labels arabic, wedding", "note: opener",
                 'his cue bar 5 "drop": after the fill', 'his loop bar 1, 4 bars "horns"'):
        assert part in said
    notes.forget(folder, "horns")
    assert notes.read(folder)["loops"] == []
    for wrong in (lambda: notes.set_fields(folder, rating=6), lambda: notes.set_fields(folder, mood="x"),
                  lambda: notes.add_cue(folder, 9.5, "late"), lambda: notes.add_loop(folder, 8, 2, "over")):
        with pytest.raises(ValueError):
            wrong()


def test_tags_come_from_the_recording_and_do_not_replace_what_was_set(tmp_path):
    folder = _folder(tmp_path, "01")
    recording = tmp_path / "rec.flac"
    with sf.SoundFile(recording, "w", RATE, 1) as f:
        f.title, f.artist, f.genre = "File title", "File artist", "Pop"
        f.write(np.zeros(RATE))
    notes.set_fields(folder, title="Mine")
    got = notes.tags_from(folder, recording)
    assert (got["title"], got["artist"], got["genre"]) == ("Mine", "File artist", "Pop")


def test_search_filters_and_crates(tmp_path):
    for no, bpm in (("01", 90.0), ("02", 100.0), ("03", 128.0)):
        _folder(tmp_path, no, bpm)
    notes.set_fields(tmp_path / "02", artist="Nile Band", genre="shaabi", rating=5)
    listed = library.rows(tmp_path)
    nos = lambda **k: [r["no"] for r in shelf.find(listed, **k)]  # noqa: E731
    assert nos(text="nile") == ["02"] and nos(bpm=(85, 101)) == ["01", "02"] and nos(min_rating=1) == ["02"]
    assert nos(genre="sha") == ["02"] and nos(camelot="9A") == ["01", "02", "03"] and nos(camelot="2B") == []
    assert nos(sort="rating")[0] == "02"
    assert shelf.crate(tmp_path, "set1", add=("03", "01", "03")) == ["03", "01"]
    assert nos(among=shelf.crates(tmp_path)["set1"]) == ["01", "03"]
    assert shelf.crate(tmp_path, "set1", remove=("03", "01")) == [] and shelf.crates(tmp_path) == {}
    with pytest.raises(ValueError):
        shelf.crate(tmp_path, "set1", add=("99",))


def test_history_counts_a_mix_once_and_the_track_list_has_times(tmp_path):
    _folder(tmp_path, "01")
    _folder(tmp_path, "02")
    notes.set_fields(tmp_path / "02", title='Say "yes"', artist="A, B")
    score = {"tempo": [[1, 120]], "bars": 12, "plays": [{"song": "01", "at": 1, "bars": 4}, {"song": "01", "at": 5, "bars": 4},
                                            {"song": "02", "at": 9, "bars": 4}]}
    shelf.note_played(tmp_path, score, "run1", on="2026-01-02")
    shelf.note_played(tmp_path, score, "run1", on="2026-01-03")
    shelf.note_played(tmp_path, {"plays": score["plays"][:1]}, "run2", on="2026-01-01")
    assert shelf.played(tmp_path) == {"01": {"mixes": 2, "last": "2026-01-03"}, "02": {"mixes": 1, "last": "2026-01-03"}}
    listed = library.rows(tmp_path)
    assert "in 2 mixes, last 2026-01-03" in library.text(listed)
    assert shelf.tracklist(score, listed) == '0:00  song 01\n0:16  A, B - Say "yes"\n'
    assert '0:16,02,"Say ""yes""","A, B"' in shelf.tracklist(score, listed, "csv")
    assert "INDEX 01 00:16:00" in shelf.tracklist(score, listed, "cue")
    assert "#EXTINF:16,A, B - Say" in shelf.tracklist(score, listed, "m3u8")


def test_a_broken_folder_is_named_and_does_not_stop_the_list(tmp_path, capsys):
    _folder(tmp_path, "01")
    (_folder(tmp_path, "02") / "bass.npy").unlink()
    (_folder(tmp_path, "03") / "song.json").write_text("{")
    assert shelf.broken(tmp_path) == {"02": "missing bass.npy", "03": "song.json cannot be read"}
    assert [r["no"] for r in library.rows(tmp_path)] == ["01"]
    library.main([str(tmp_path)])
    assert "BROKEN, not listed: 02: missing bass.npy" in capsys.readouterr().out
    shelf.main([str(tmp_path), "find", "--bpm", "100-130"])
    assert "01" in capsys.readouterr().out
