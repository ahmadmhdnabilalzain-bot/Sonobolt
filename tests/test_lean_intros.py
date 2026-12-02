"""``djai.lean.intros`` / ``cli intros``: per-song intro + original song, one uniform gain, MP3, report.
``cli.build_deck`` is stubbed and the encoder is replaced (no ffmpeg, no models, no real songs)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from djai.lean import cli, intros
from djai.lean.mix import Deck

RATE = 44100


def deck_of(name, *, kind="generated", peak=0.5, **info):
    n = 20 * RATE // 10
    mix = np.zeros((n, 2), np.float32)
    mix[5000, 0] = peak          # past the 6 ms start fade
    bars = [i * RATE // 4 for i in range(12)]
    base = {"intro_kind": kind, "cue_bar": 8, "first_vocal_s": 31.5,
            "quality": {"intro_join_db": 1.234, "beat_ok": True, "irregular_beats": 0, "downbeat_at_cue_ms": 3.2,
                        "vocal_after_intro_s": 0.1, "bed_vocal_bleed_db": -30.0, "grid_regular": True, "pickup_s": 0.0}}
    base.update(info)
    return Deck(name=name, mix=mix, vocals=mix.copy(), bar_frames=bars, bpm=120.0, beats_per_bar=4, info=base)


@pytest.fixture
def stubbed(monkeypatch):
    calls = {"build": [], "encoded": []}

    def build(path, work, **kw):
        calls["build"].append((Path(path).stem, Path(work), kw))
        if "bad" in Path(path).stem:
            raise ValueError("no chorus detected")
        if "nat" in Path(path).stem:
            return deck_of(Path(path).stem, kind="native", native_intro={
                "start_bar": 4, "end_bar": 11, "start_s": 8.0, "end_s": 20.0, "passage_bars": 7, "fill_bars": 1,
                "loop_bars": 1, "loop_source": "kick", "kick_bars_found": [0, 1], "kick_bars_added": [2],
                "kick_reference_bar": 20, "kick_loop_bars": 1, "dropped_s": 8.0,
                "seam": {"mode": "direct", "seam_bar": 1, "seam_jump_excess_db": -0.3, "seam_click_db": -1.0,
                         "loop_copy_similarity": 0.98, "audible": False},
                "pickup": {"ms": 958.6}, "cue": {"effective_cue": 11, "analysis_cue": 0}}), {}
        return deck_of(Path(path).stem, native_intro_skipped="engine cue bar 12: only 0 clean bars"), {}

    def tp(wav):                                       # sample peak stands in for the true peak (no ffmpeg)
        x, _ = sf.read(str(wav), dtype="float32")
        return float(20 * np.log10(np.abs(x).max()))

    def enc(wav, mp3, bitrate="320k"):
        calls["encoded"].append((Path(wav).name, Path(mp3).name))
        Path(mp3).write_bytes(b"mp3")
    monkeypatch.setattr(cli, "build_deck", build)
    monkeypatch.setattr(intros, "true_peak_dbtp", tp)
    monkeypatch.setattr(intros, "encode_mp3", enc)
    return calls


def songs(*names):
    return [Path(f"/in/{n}.mp3") for n in names]


def test_ok_songs_get_an_mp3_a_report_row_and_the_markdown(tmp_path, stubbed):
    rows = intros.run_intros(songs("plain", "nat"), tmp_path / "w", tmp_path / "out")
    assert [r["status"] for r in rows] == ["ok", "ok"]
    assert sorted(p.name for p in (tmp_path / "out").glob("*.mp3")) == ["nat_with_intro.mp3", "plain_with_intro.mp3"]
    gen, nat = rows
    assert gen["intro_kind"] == "generated" and gen["native_intro_skipped"].startswith("engine cue bar 12")
    assert gen["bpm"] == 120.0 and gen["vocal_enters_at_s"] == 2.0 and gen["total_s"] == 2.0 and gen["first_vocal_source_s"] == 31.5
    assert gen["quality"]["intro_join_db"] == 1.23 and gen["quality"]["bed_vocal_bleed_db"] == -30.0
    assert nat["intro_kind"] == "native" and nat["native"]["passage_bars"] == 7 and nat["native"]["fill_bars"] == 1
    assert nat["native"]["pickup_ms"] == 958.6 and nat["native"]["seam"]["audible"] is False
    assert nat["native"]["kick_bars_added"] == [2] and nat["native"]["effective_cue"] == 11
    saved = json.loads((tmp_path / "out" / "intros_report.json").read_text())
    assert [r["song"] for r in saved if "song" in r] == ["plain.mp3", "nat.mp3"] and "summary" in saved[-1]
    md = (tmp_path / "out" / "intros_report.md").read_text()
    assert "not a listening test" in md and "## Legend" in md and "first vocal in source (s)" in md and "vocal enters in file at (s)" in md and "| nat.mp3 | ok | native |" in md
    assert "engine cue bar 12" in md


def test_a_refusing_song_is_reported_and_the_others_still_run(tmp_path, stubbed):
    rows = intros.run_intros(songs("bad", "plain"), tmp_path / "w", tmp_path / "out")
    assert rows[0]["status"] == "refused" and rows[0]["reason"] == "ValueError: no chorus detected"
    assert rows[1]["status"] == "ok" and (tmp_path / "out" / "plain_with_intro.mp3").exists()
    assert not (tmp_path / "out" / "bad_with_intro.mp3").exists()
    assert "| bad.mp3 | REFUSED |" in (tmp_path / "out" / "intros_report.md").read_text()


def test_flags_reach_build_deck_and_the_defaults_are_native_on_riser_off(tmp_path, stubbed):
    intros.run_intros(songs("plain"), tmp_path / "w", tmp_path / "o1")
    intros.run_intros(songs("plain"), tmp_path / "w", tmp_path / "o2", native=False, riser=True)
    (_, work, kw1), (_, _, kw2) = stubbed["build"]
    assert work == tmp_path / "w" / "plain"
    assert kw1 == {"last": True, "outro": False, "style": "chorus", "native_intro": True, "intro_riser": False}
    assert kw2["native_intro"] is False and kw2["intro_riser"] is True


def test_master_gain_brings_the_peak_to_the_ceiling_and_the_wav_is_removed_unless_kept(tmp_path, stubbed):
    rows = intros.run_intros(songs("plain"), tmp_path / "w", tmp_path / "a", keep_wav=True, ceiling=-3.0)
    wav = tmp_path / "a" / "plain_with_intro.wav"
    x, _ = sf.read(str(wav), dtype="float32")
    assert float(20 * np.log10(np.abs(x).max())) == pytest.approx(-3.0, abs=0.01)
    assert rows[0]["master_gain_db"] == pytest.approx(-3.0 - 20 * np.log10(0.5), abs=0.01)
    intros.run_intros(songs("plain"), tmp_path / "w", tmp_path / "b")
    assert not list((tmp_path / "b").glob("*.wav")) and (tmp_path / "b" / "plain_with_intro.mp3").exists()


def test_cli_subcommand_wires_the_flags(tmp_path, stubbed):
    cli.main(["intros", "/in/plain.mp3", "/in/bad.mp3", "--work", str(tmp_path / "w"), "--out", str(tmp_path / "o"),
              "--no-native", "--riser", "--keep-wav"])
    assert [c[2]["native_intro"] for c in stubbed["build"]] == [False, False]
    assert [c[2]["intro_riser"] for c in stubbed["build"]] == [True, True]
    assert (tmp_path / "o" / "plain_with_intro.wav").exists() and (tmp_path / "o" / "intros_report.json").exists()
    assert cli.MVSEP_ROOT is None
    cli.main(["intros", "/in/plain.mp3", "--work", str(tmp_path / "w"), "--out", str(tmp_path / "o2"),
              "--mvsep-root", str(tmp_path / "stems")])
    assert cli.MVSEP_ROOT == tmp_path / "stems" and stubbed["build"][-1][2]["native_intro"] is True
    cli.MVSEP_ROOT = None


def test_pure_helpers_need_no_audio():
    info = {"intro_kind": "generated", "native_intro_skipped": "irregular bar grid", "cue_bar": 3, "first_vocal_s": 7.0,
            "intro_riser": {"kind": "up_x", "riser_peak_rel_db": -4.0, "peak_rel_db": -4.0, "song_peak_db": 1.0,
                            "end_frame": 9},
            "native_intro_cue": {"effective_cue": 9, "analysis_cue": 0},
            "quality": {"intro_join_db": -2.0, "beat_ok": False}}
    row = intros.intro_row("s.mp3", info, bpm=99.123, intro_s=None, total_s=10.0, gain_db=-1.0, warnings=["w"])
    assert row["riser"]["riser_peak_rel_db"] == -4.0 and row["native_intro_skipped"] == "irregular bar grid"
    assert row["native_intro_cue"]["effective_cue"] == 9 and row["warnings"] == ["w"] and row["bpm"] == 99.12
    md = intros.render_markdown([row, intros.refused_row("t.mp3", RuntimeError("boom"))], native=True, riser=True)
    assert "riser on" in md and "NO" in md and "RuntimeError: boom" in md and "riser | up_x" in md


def test_a_failing_encode_leaves_no_partial_mp3_and_no_wav_and_leaks_no_command_line(tmp_path, stubbed, monkeypatch):
    import subprocess

    def boom(wav, mp3, bitrate="320k"):
        Path(mp3).write_bytes(b"partial")
        raise subprocess.CalledProcessError(1, ["ffmpeg", "-i", "/home/owner/private/in.wav", str(mp3)])
    monkeypatch.setattr(intros, "encode_mp3", boom)
    rows = intros.run_intros(songs("plain"), tmp_path / "w", tmp_path / "out")
    assert rows[0]["status"] == "refused" and rows[0]["reason"] == "CalledProcessError: ffmpeg failed (exit 1)"
    assert list((tmp_path / "out").glob("*.mp3")) == [] and list((tmp_path / "out").glob("*.wav")) == []
    assert "private" not in (tmp_path / "out" / "intros_report.json").read_text()


def test_reasons_never_carry_absolute_paths():
    exc = FileNotFoundError("[Errno 2] No such file or directory: '/home/owner/music/Song.mp3' and C:\\Users\\me\\x.wav")
    reason = intros.refused_row("s.mp3", exc)["reason"]
    assert reason.startswith("FileNotFoundError:") and "/home/owner" not in reason and "Users" not in reason
    assert "Song.mp3" in reason and "x.wav" in reason


def test_two_songs_with_the_same_stem_do_not_overwrite_each_other(tmp_path, stubbed):
    rows = intros.run_intros([Path("/a/plain.mp3"), Path("/b/plain.wav"), Path("/b/nat.mp3")],
                             tmp_path / "w", tmp_path / "out")
    assert [r["status"] for r in rows] == ["ok", "refused", "ok"]
    assert "duplicate file stem 'plain'" in rows[1]["reason"] and "plain.mp3" in rows[1]["reason"]
    assert [c[0] for c in stubbed["build"]] == ["plain", "nat"]                 # the duplicate was never built


def test_markdown_cells_cannot_break_the_table():
    row = intros.intro_row("a|b\nc.mp3", {"intro_kind": "generated", "native_intro_skipped": "x | y\nz"}, bpm=100.0,
                           intro_s=2.0, total_s=3.0, gain_db=-1.0, warnings=["w|1"])
    md = intros.render_markdown([row, intros.refused_row("p|q.mp3", "why | not\nreally")], native=True, riser=False)
    table = [ln for ln in md.split("## Scenarios")[0].splitlines() if ln.startswith("| ")]
    pipes = [ln.replace("\\|", "").count("|") for ln in table]
    assert len(set(pipes)) == 1
    assert "a\\|b c.mp3" in md and "why \\| not really" in md


def test_the_exported_file_starts_from_silence_and_the_deck_is_not_touched():
    rate = 1000
    x = np.full((200, 2), -0.4, np.float32)          # a file that would start with a step of -0.4
    y = intros.fade_in(x, rate, ms=10.0)              # 10 frames
    assert y.shape == x.shape and y.dtype == np.float32
    assert y[0, 0] == 0.0 and y[0, 1] == 0.0          # starts from silence
    assert np.all(np.diff(np.abs(y[:10, 0])) >= 0)    # rises monotonically
    assert np.array_equal(y[10:], x[10:])             # nothing after the fade changes
    assert np.all(x == -0.4)                          # the input array is untouched
    assert intros.fade_in(np.zeros((3, 2), np.float32), rate, ms=500.0).shape == (3, 2)          # shorter than the fade
