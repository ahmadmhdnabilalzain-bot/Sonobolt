"""The MP3 delivery and the rekordbox XML of the groove intro, on synthetic audio."""

import json
import os
import subprocess
import sys
import types
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest

from djai.lean import audio_io, groove_export
from djai.lean.groove_types import Check, Edit

RATE = 44100


@pytest.fixture(autouse=True)
def stub_check(monkeypatch):
    seen = []

    def check(path, **kw):
        seen.append((path, kw))
        return [Check("one_tempo", True, 0.0, 1.0, "fine")]

    stub = types.ModuleType("djai.lean.file_check")
    stub.check = check
    monkeypatch.setitem(sys.modules, "djai.lean.file_check", stub)
    monkeypatch.setattr(sys.modules["djai.lean"], "file_check", stub, raising=False)
    return seen


def _noise(seconds, level):
    rng = np.random.default_rng(1)
    return np.clip(
        rng.standard_normal((int(seconds * RATE), 2)) * level, -1.0, 1.0
    ).astype(np.float32)


def _edit(audio, bpm=124.0):
    return Edit(audio, bpm, beat0=441, entry=RATE, intro_bars=8)


def _source(tmp_path, name="07 raw.mp3", *, cover=True, tags=True):
    wav = tmp_path / "src.wav"
    audio_io.save_wav(wav, _noise(1.0, 0.1))
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(wav)]
    if cover:
        png = tmp_path / "c.png"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "color=red:s=32x32",
                "-frames:v",
                "1",
                str(png),
            ],
            check=True,
        )
        cmd += [
            "-i",
            str(png),
            "-map",
            "0:a",
            "-map",
            "1:v",
            "-c:v",
            "copy",
            "-disposition:v",
            "attached_pic",
        ]
    if tags:
        for kv in (
            "title=Night / Drive?",
            "artist=A: Band",
            "album=LP",
            "date=2019-05-01",
            "comment=secret",
            "genre=x",
        ):
            cmd += ["-metadata", kv]
    target = tmp_path / name
    subprocess.run(
        [*cmd, "-codec:a", "libmp3lame", "-b:a", "128k", str(target)], check=True
    )
    return target


def _probe(path):
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_format",
            "-show_streams",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        check=True,
    ).stdout
    return json.loads(out)


def test_export_copies_tags_and_cover_and_names_the_file(tmp_path, stub_check):
    source = _source(tmp_path)
    before = source.read_bytes()
    rep = groove_export.export(
        _edit(_noise(2.0, 0.1), bpm=124.0), source, tmp_path / "out"
    )
    assert rep["name"] == "07 - A Band - Night Drive.mp3"
    info = _probe(rep["path"])
    tags = {k.lower(): v for k, v in info["format"]["tags"].items()}
    assert (tags["title"], tags["artist"], tags["album"], tags["tbpm"]) == (
        "Night / Drive?",
        "A: Band",
        "LP",
        "124",
    )
    assert tags.get("date", tags.get("tyer")) == "2019"
    assert "comment" not in tags and "genre" not in tags and "encoder" not in tags
    assert any(s["codec_type"] == "video" for s in info["streams"])
    audio = next(s for s in info["streams"] if s["codec_type"] == "audio")
    assert (audio["codec_name"], audio["sample_rate"], audio["channels"]) == (
        "mp3",
        "44100",
        2,
    )
    assert abs(int(audio["bit_rate"]) - 320000) < 1000
    assert source.read_bytes() == before
    assert stub_check[0][0] == rep["path"] and stub_check[0][1]["bpm"] == 124.0
    assert rep["checks"][0].passed and rep["beat1_s"] == pytest.approx(0.01)


def test_export_suffix_is_an_option_and_hot_audio_lands_under_the_ceiling(tmp_path):
    source = _source(tmp_path, cover=False)
    rep = groove_export.export(
        _edit(_noise(3.0, 0.9)),
        source,
        tmp_path / "out",
        suffix=True,
        number=3,
        recheck=False,
    )
    assert rep["name"].startswith("03 - ") and rep["checks"] is None
    assert rep["tags"]["title"] == "Night / Drive? (Intro)"
    assert (
        rep["peak_ok"]
        and audio_io.true_peak_dbtp(rep["path"]) <= groove_export.CEILING_DBTP
    )
    assert rep["trim_db"] < -1.0


def test_a_peak_ffmpeg_rounds_down_to_the_ceiling_is_still_turned_down(tmp_path, monkeypatch):
    readings = iter([-0.98, -1.2])
    monkeypatch.setattr(audio_io, "true_peak_dbtp", lambda path: -1.0)
    monkeypatch.setattr(groove_export, "true_peak_dbtp", lambda x: (next(readings), 0))
    rep = groove_export.export(_edit(_noise(3.0, 0.1)), _source(tmp_path), tmp_path / "out")
    assert rep["peak_ok"] and rep["true_peak_dbtp"] == -1.0
    assert rep["trim_db"] == pytest.approx(-(0.02 + groove_export.TRIM_MARGIN_DB), abs=0.01)


def test_untagged_source_keeps_its_name_and_is_never_overwritten(tmp_path):
    source = _source(tmp_path, name="my song.mp3", cover=False, tags=False)
    before = source.read_bytes()
    rep = groove_export.export(_edit(_noise(1.5, 0.1)), source, tmp_path, recheck=False)
    assert rep["name"] == "my song (Intro).mp3" and source.read_bytes() == before


def test_file_name():
    assert groove_export.file_name({}, "12_thing") == "12 - thing.mp3"
    assert groove_export.file_name({"artist": "Ä", "title": "Ü<>"}, "x") == "Ä - Ü.mp3"
    assert len(groove_export.file_name({"artist": "a" * 300, "title": "b"}, "x")) <= 184


def test_rekordbox_xml_grid_and_cues(tmp_path):
    entry = {
        "path": str(tmp_path / "01 - A & B.mp3"),
        "bpm": 124,
        "beat1_s": 0.01,
        "entry_s": 15.494,
        "duration_s": 200.4,
        "tags": {"title": 'T "1" & <2>', "artist": "A"},
    }
    out = groove_export.rekordbox_xml([entry], tmp_path / "rb.xml", root="C:\\Intros")
    doc = ET.parse(out).getroot()
    track = doc.find("COLLECTION/TRACK")
    assert doc.tag == "DJ_PLAYLISTS" and doc.find("COLLECTION").get("Entries") == "1"
    assert track.get("Name") == 'T "1" & <2>' and track.get("AverageBpm") == "124.00"
    assert (
        track.get("Location") == "file://localhost/C:/Intros/01%20-%20A%20%26%20B.mp3"
    )
    offset = groove_export.REKORDBOX_MP3_OFFSET_S
    tempo = track.find("TEMPO").attrib
    assert tempo == {
        "Inizio": f"{0.01 + offset:.3f}",
        "Bpm": "124.00",
        "Metro": "4/4",
        "Battito": "1",
    }
    marks = [
        (m.get("Name"), m.get("Start"), m.get("Num"))
        for m in track.findall("POSITION_MARK")
    ]
    intro, song = f"{0.01 + offset:.3f}", f"{15.494 + offset:.3f}"
    assert marks == [
        ("Intro", intro, "-1"),
        ("Intro", intro, "0"),
        ("Song", song, "-1"),
        ("Song", song, "1"),
    ]
    assert doc.find("PLAYLISTS/NODE/NODE/TRACK").get("Key") == track.get("TrackID")


def test_a_second_path_to_the_source_is_not_overwritten(tmp_path):
    source = _source(tmp_path, name="orig.mp3", cover=False)
    os.link(source, tmp_path / "07 - A Band - Night Drive.mp3")  # as a case-insensitive disk would see it
    before = source.read_bytes()
    rep = groove_export.export(_edit(_noise(1.0, 0.1)), source, tmp_path, number=7, recheck=False)
    assert source.read_bytes() == before and rep["name"].endswith("(Intro).mp3")


def test_long_non_latin_tags_still_make_a_file(tmp_path):
    source = _source(tmp_path, cover=False, tags=False)
    tagged = tmp_path / "ar.mp3"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(source), "-metadata", "title=" + "\u0623" * 120,
         "-metadata", "artist=" + "\u0628" * 60, str(tagged)], check=True)  # fmt: skip
    rep = groove_export.export(_edit(_noise(1.0, 0.1)), tagged, tmp_path / "out", suffix=True, recheck=False)
    assert Path(rep["path"]).is_file() and len(rep["name"].encode()) <= 255


@pytest.mark.parametrize("name", ["-x.mp3", "Re: x.mp3"])
def test_names_ffmpeg_would_read_as_options_or_protocols(tmp_path, monkeypatch, name):
    source = _source(tmp_path, cover=False, tags=False)
    source.rename(tmp_path / name)
    monkeypatch.chdir(tmp_path)
    rep = groove_export.export(_edit(_noise(1.0, 0.1)), name, ".", recheck=False)
    assert Path(rep["path"]).is_file()


def test_artist_starting_with_a_dash_in_the_current_folder(tmp_path, monkeypatch):
    source = _source(tmp_path, name="s.mp3", cover=False, tags=False)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(source), "-metadata", "title=T", "-metadata", "artist=-M-",
         str(tmp_path / "m.mp3")], check=True)  # fmt: skip
    monkeypatch.chdir(tmp_path)
    rep = groove_export.export(_edit(_noise(1.0, 0.1)), "m.mp3", ".", recheck=False)
    assert rep["name"] == "-M- - T.mp3" and Path(rep["path"]).is_file()


def test_a_failed_export_leaves_no_file(tmp_path, monkeypatch):
    source = _source(tmp_path, cover=False)

    def boom(path):
        raise RuntimeError("boom")

    monkeypatch.setattr(audio_io, "true_peak_dbtp", boom)
    with pytest.raises(RuntimeError, match="boom"):
        groove_export.export(_edit(_noise(1.0, 0.1)), source, tmp_path / "out", recheck=False)
    assert list((tmp_path / "out").iterdir()) == []


@pytest.mark.parametrize("bad", ["nan", "silent", "empty"])
def test_broken_audio_is_refused_by_name(tmp_path, bad):
    audio = _noise(1.0, 0.1)
    if bad == "nan":
        audio[500] = np.nan
    audio = audio * 0 if bad == "silent" else audio[:0] if bad == "empty" else audio
    with pytest.raises(ValueError, match="edit audio"):
        groove_export.export(_edit(audio), _source(tmp_path, cover=False), tmp_path / "out", recheck=False)
    assert not list((tmp_path / "out").glob("*"))


def test_control_characters_in_tags_do_not_break_the_xml(tmp_path):
    source = _source(tmp_path, cover=False, tags=False)
    meta = tmp_path / "meta.txt"
    meta.write_text(";FFMETADATA1\ntitle=bad\x01name\nartist=A\n")
    tagged = tmp_path / "ctl.mp3"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(source), "-i", str(meta), "-map_metadata", "1", "-c", "copy",
         str(tagged)], check=True)  # fmt: skip
    rep = groove_export.export(_edit(_noise(1.0, 0.1)), tagged, tmp_path / "out", recheck=False)
    doc = ET.parse(groove_export.rekordbox_xml([rep], tmp_path / "rb.xml"))
    assert doc.find("COLLECTION/TRACK").get("Name") == "bad name"


def test_beat_one_is_where_the_report_says_in_the_decoded_mp3(tmp_path):
    for rate in (44100, 48000):
        audio = np.zeros((rate * 2, 2), np.float32)
        audio[rate // 100 : rate // 100 + 400] = _noise(1.0, 0.3)[:400]
        edit = Edit(audio, 124.0, beat0=rate // 100, entry=rate, intro_bars=8, rate=rate)
        rep = groove_export.export(edit, _source(tmp_path, cover=False), tmp_path / str(rate), recheck=False)
        onset = int(np.argmax(np.abs(audio_io.load(rep["path"])[:, 0]) > 0.05))
        assert abs(onset / RATE - rep["beat1_s"]) < 0.001
