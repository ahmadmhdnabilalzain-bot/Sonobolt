"""The owner's zip: only approved files, each checked again, under the originals' names (made-up tones)."""
from __future__ import annotations

import json
import shutil
import subprocess
import zipfile

import numpy as np
import pytest
import soundfile as sf

from djai.lean import cli, intro_pack
from djai.lean.filehash import sha256_file

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is not installed")
RATE, BPM = 44100, 120


def _drums(lead_s=0.01, seed=0):
    """Sixteen bars: a low drum on every beat from ``lead_s``, a clap on two and four."""
    beat = 60 / BPM
    x = np.zeros(int(64 * beat * RATE) + RATE // 2)
    t = np.arange(int(0.12 * RATE)) / RATE
    kick = 0.7 * np.sin(2 * np.pi * (55 + seed) * t) * np.exp(-t / 0.04)
    clap = 0.25 * np.random.default_rng(seed).standard_normal(len(t)) * np.exp(-t / 0.02)
    for k in range(64):
        i = int((lead_s + k * beat) * RATE)
        x[i:i + len(t)] += kick
        if k % 2:
            x[i:i + len(t)] += clap
    return x


def _mp3(path, x, title="Made up", artist="Nobody", bpm=BPM):
    path.parent.mkdir(parents=True, exist_ok=True)
    wav = path.with_suffix(".wav")
    sf.write(wav, x.astype(np.float32), RATE)
    tags = [a for k, v in (("title", title), ("artist", artist), ("TBPM", bpm)) if v is not None for a in ("-metadata", f"{k}={v}")]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-b:a", "192k", "-id3v2_version", "3", *tags, str(path)], check=True)
    wav.unlink()
    return path


def _build(root, no, name, x=None, grid=BPM, **tags):
    mp3 = _mp3(root / f"{no:02d}" / f"out {no}.mp3", _drums(seed=no) if x is None else x, **tags)
    kept = {k: v for k, v in (("title", tags.get("title", "Made up")), ("artist", tags.get("artist", "Nobody"))) if v}
    (mp3.parent / f"out {no}_qa.json").write_text(json.dumps(
        {"song": name, "bpm": grid, "output": {"name": mp3.name, "path": f"/elsewhere/{mp3.name}", "tags": kept}}))
    return mp3


def _approve(records, mp3, decision="approved", counts=True, key="a", beat_one="settled"):
    records.mkdir(exist_ok=True)
    (records / f"{mp3.stem} {key}.json").write_text(json.dumps(
        {"verdict": {"decision": decision, "counts": counts, "mp3_sha256": sha256_file(mp3), "beat_one": beat_one}}))


def _names(path, *rows):
    path.write_text(json.dumps({"files": [{"order": i, "filename": n, "sha256": s} for i, (n, s) in enumerate(rows, 1)]}))
    return path


def test_only_the_approved_bytes_go_in_and_each_other_song_says_why(tmp_path):
    builds, records = tmp_path / "builds", tmp_path / "records"
    good = _build(builds, 1, "Alpha.mp3")
    _approve(records, good)
    _build(builds, 2, "Beta.mp3")                                               # nobody said anything
    _approve(records, _build(builds, 3, "Gamma.mp3"), "rejected")
    _approve(records, _build(builds, 4, "Delta.mp3"), counts=False)
    changed = _build(builds, 5, "Epsilon.mp3")
    _approve(records, changed)
    changed.write_bytes(changed.read_bytes() + b"\0")                           # touched after the approval
    two_minds = _build(builds, 6, "Zeta.mp3")
    _approve(records, two_minds)
    _approve(records, two_minds, "undecided", key="b")
    names = _names(tmp_path / "names.json", *((n, None) for n in (
        "Alpha.mp3", "Beta.mp3", "Gamma.mp3", "Delta.mp3", "Epsilon.mp3", "Zeta.mp3", "Eta.mp3")))
    got = intro_pack.pack(builds, records, names, tmp_path / "set.zip")
    assert got.packed == [1] and got.missing == [7] and got.total == 7 and got.written
    assert dict(got.held) == {2: "no record of this exact file", 3: "a record says rejected",
                              4: "approved, but the approval does not count", 5: "no record of this exact file",
                              6: "a record says undecided"}
    with zipfile.ZipFile(tmp_path / "set.zip") as z:
        assert z.namelist() == ["Alpha.mp3"] and z.read("Alpha.mp3") == good.read_bytes()


@pytest.mark.parametrize("make, why", [
    (dict(x=_drums(lead_s=0.26)), "beat 1 is not at the start"),
    (dict(bpm=119), "the BPM tag is not the grid's tempo"),
    (dict(bpm=None), "no BPM tag"),
    (dict(title="Other"), "the title tag is not the original's"),
    (dict(artist=None), "the artist tag is not the original's")])
def test_every_file_is_checked_again(tmp_path, make, why):
    builds, records = tmp_path / "builds", tmp_path / "records"
    mp3 = _build(builds, 1, "Alpha.mp3", **make)
    originals = tmp_path / "originals"
    _mp3(originals / "Alpha.mp3", _drums(), bpm=None)                           # "Made up" by "Nobody"
    _approve(records, mp3)
    got = intro_pack.pack(builds, records, _names(tmp_path / "n.json", ("Alpha.mp3", None)), tmp_path / "z.zip", originals)
    assert got.packed == [] and not got.written and not (tmp_path / "z.zip").exists()
    assert got.held[0][1] == why or (why == "beat 1 is not at the start" and "beat 1" in got.held[0][1]), got.held


def test_a_file_that_is_cut_off_or_is_no_audio_is_held(tmp_path):
    builds, records = tmp_path / "builds", tmp_path / "records"
    mp3 = _build(builds, 1, "Alpha.mp3")
    mp3.write_bytes(b"ID3" + bytes(2000))
    _approve(records, mp3)
    got = intro_pack.pack(builds, records, _names(tmp_path / "n.json", ("Alpha.mp3", None)), tmp_path / "z.zip")
    assert got.held == [(1, "does not decode to the end")] or got.held[0][1].startswith("the check failed")


def test_one_file_under_two_names_goes_in_twice_and_a_name_is_used_once(tmp_path):
    builds, records = tmp_path / "builds", tmp_path / "records"
    mp3 = _build(builds, 1, "Song one.m4a")
    _approve(records, mp3)
    _approve(records, _build(builds, 2, "Other.mp3"))
    names = _names(tmp_path / "n.json", ("Song one.m4a", "abc"), ("Copy of song.mp3", "abc"), ("Other.mp3", "def"),
                   ("OTHER.mp3", "def"))
    got = intro_pack.pack(builds, records, names, tmp_path / "z.zip")
    assert got.packed == [1, 2, 3] and got.held == [(4, "its file name is already used")]
    with zipfile.ZipFile(tmp_path / "z.zip") as z:
        assert z.namelist() == ["Song one.mp3", "Copy of song.mp3", "Other.mp3"]


def test_two_files_of_one_recording_share_the_finished_file_when_named(tmp_path, capsys):
    mp3 = _build(tmp_path / "b", 1, "one.mp3")
    _approve(tmp_path / "r", mp3)
    _names(tmp_path / "n.json", ("one.mp3", "a"), ("the same again.mp3", "b"), ("third.mp3", "c"))
    args = [str(tmp_path / "b"), "--approvals", str(tmp_path / "r"), "--names", str(tmp_path / "n.json"), "--out", str(tmp_path / "z.zip")]
    assert intro_pack.main([*args, "--need", "2"]) == 1
    assert intro_pack.main([*args, "--need", "2", "--same", "2=1"]) == 0
    with zipfile.ZipFile(tmp_path / "z.zip") as z:
        assert sorted(z.namelist()) == ["one.mp3", "the same again.mp3"] and z.read("one.mp3") == z.read("the same again.mp3") == mp3.read_bytes()
    for wrong in ("2", "2=9"):
        with pytest.raises(SystemExit):
            intro_pack.main([*args, "--same", wrong])
    assert "again" not in capsys.readouterr().out


def test_below_the_number_needed_there_is_no_zip_and_no_name_is_printed(tmp_path, capsys):
    builds, records = tmp_path / "builds", tmp_path / "records"
    _approve(records, _build(builds, 1, "Secret title.mp3"))
    names = tmp_path / "names.txt"
    names.write_text("Secret title.mp3\nHidden song.mp3\n", encoding="utf-8")
    args = ["intros", "pack", str(builds), "--approvals", str(records), "--names", str(names), "--out", str(tmp_path / "z.zip")]
    with pytest.raises(SystemExit) as stop:
        cli.main([*args, "--need", "2"])
    said = capsys.readouterr()
    assert stop.value.code == 1 and not (tmp_path / "z.zip").exists()
    assert "in 1, held back 0, missing 1" in said.out and "NOT COMPLETE: 1 of the 2" in said.out
    assert not any(word in said.out + said.err for word in ("Secret", "Hidden", str(tmp_path)))
    with pytest.raises(SystemExit) as stop:
        cli.main(args)
    assert stop.value.code == 0 and (tmp_path / "z.zip").exists()
    names.write_bytes(b"\xff\xfe broken")
    with pytest.raises(SystemExit) as stop:
        cli.main(args)
    assert stop.value.code == 2 and str(tmp_path) not in capsys.readouterr().err


@pytest.mark.parametrize("beat_one, judged, passed, goes_in", [
    ("settled", False, False, True), ("not settled", False, False, False), (None, False, False, False),
    ("settled", True, False, False), ("not settled", True, True, True)])
def test_a_start_that_cannot_be_judged_goes_by_the_records_beat_one(tmp_path, monkeypatch, beat_one, judged, passed, goes_in):
    from djai.lean import file_check

    builds, records = tmp_path / "builds", tmp_path / "records"
    _approve(records, _build(builds, 1, "Alpha.mp3"), beat_one=beat_one)
    monkeypatch.setattr(file_check, "check_start", lambda mono, bpm: file_check.Check("beat_one", passed, 0.0, 20.0, "", judged=judged))
    got = intro_pack.pack(builds, records, _names(tmp_path / "n.json", ("Alpha.mp3", None)), tmp_path / "z.zip")
    assert bool(got.packed) is goes_in, got.held
