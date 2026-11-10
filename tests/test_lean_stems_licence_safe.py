"""The licence-safe set (DJAI-212): the index only holds commercial-OK music, research-only sets are refused by every
stems scoring tool, and the loader sums stems the way the calibration expects. Synthetic audio only; no real music is
needed, so this runs in CI."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "qa" / "stembench"))
sys.path.insert(0, str(ROOT / "tools" / "qa"))
import calibrate_judge as CJ  # noqa: E402
import licence_safe as LS  # noqa: E402
import licence_safe_build as LB  # noqa: E402


def test_index_holds_only_commercial_ok_licences_with_sha_and_attribution():
    tracks = LS.load_index()
    assert len(tracks) >= 30
    for t in tracks:
        assert t["licence_id"] in ("CC0-1.0", "CC-BY-3.0", "CC-BY-4.0"), t["id"]
        assert t["licence_url"].startswith("https://creativecommons.org/"), t["id"]
        assert t["attribution"] and t["source_page"].startswith("https://"), t["id"]
        roles = {f["role"] for f in t["files"]}
        assert {"drums", "melody"} <= roles <= set(LS.ROLES), (t["id"], roles)
        assert t["has_vocals"] == ("vocals" in roles)
        assert all(len(f["sha256"]) == 64 for f in t["files"]), t["id"]
        assert t["split"] == LS.split_of(t["id"])


def test_index_names_no_restricted_set_and_the_notice_lists_every_track():
    text = LS.INDEX.read_text(encoding="utf-8").lower()
    for bad in ("musdb", "dsd100", "medleydb", "moisesdb"):
        assert bad not in text
    notice = LB.NOTICE.read_text(encoding="utf-8")
    assert notice == LB.notice_text(), "third_party/licence-safe-music/NOTICE.md is stale: python tools/qa/stembench/licence_safe_build.py notice"
    assert all(f"`{t['id']}`" in notice for t in LS.load_index())


def test_split_is_by_track_and_fixed():
    sp = {t["id"]: t["split"] for t in LS.load_index()}
    assert set(sp.values()) == {"train", "test"}
    assert LS.split_of("albumdb-03-karma") == LS.split_of("albumdb-03-karma") == sp["albumdb-03-karma"]
    assert [t["id"] for t in CJ.tracks(Path("."), "train")] == [i for i, s in sp.items() if s == "train"]
    assert not {t["id"] for t in CJ.tracks(Path("."), "train")} & {t["id"] for t in CJ.tracks(Path("."), "test")}


@pytest.mark.parametrize("path", [r"D:\datasets\musdb18hq\musdb18hq.zip", "x/MUSDB18-HQ", "medleydb", "MoisesDB/", "dsd100.zip",
                                  "Mixing Secrets", "cambridge-mt/lib"])
def test_restricted_sets_are_refused_with_a_clear_message(path):
    with pytest.raises(SystemExit) as e:
        LS.refuse_restricted(path)
    assert "research-only or non-commercial" in str(e.value) and "DJAI-212" in str(e.value)
    with pytest.raises(SystemExit):
        LS.root_dir(path)


def test_every_stems_tool_refuses_a_musdb_path():
    import stems_heldout as H
    with pytest.raises(SystemExit) as e:
        CJ.main(["train", r"D:\datasets\musdb18hq", "out"])
    assert "MUSDB" in str(e.value)
    with pytest.raises(SystemExit):
        CJ.main(["test", "root", r"E:\work\musdb18hq-cal"])
    with pytest.raises(SystemExit) as e:
        H.main([r"D:\datasets\musdb18hq\musdb18hq.zip", "out"])        # the old call: zip first
    assert "MUSDB" in str(e.value)
    with pytest.raises(SystemExit):
        H.main(["out", "--root", r"D:\musdb18hq"])
    with pytest.raises(SystemExit):
        H.main(["clips.zip"])


def test_no_stems_code_path_reads_a_zip_or_names_a_musdb_constant():
    for f in ("tools/qa/stembench/calibrate_judge.py", "tools/qa/stems_heldout.py", "tools/qa/stembench/licence_safe.py", "tools/qa/stembench/licence_safe_build.py"):
        src = (ROOT / f).read_text(encoding="utf-8")
        assert "zipfile" not in src and "USED_BY_PR204" not in src, f
    cal = json.loads((ROOT / "src/djai/lean/ears/stemcheck_calibration.json").read_text(encoding="utf-8"))
    assert "licence-safe" in cal["data"] and "musdb" not in cal["data"].lower().replace("musdb_status", "")


def _wav(path: Path, x: np.ndarray, sr: int):
    sf.write(str(path), x.astype(np.float32), sr, subtype="FLOAT")


def test_read_track_sums_files_pans_mono_resamples_and_pads(tmp_path):
    sr = 48000
    t = np.arange(sr * 2) / sr
    tone = 0.1 * np.sin(2 * np.pi * 440 * t)
    _wav(tmp_path / "l.wav", tone, sr)                                             # mono, hard left
    _wav(tmp_path / "r.wav", tone[: sr], sr)                                       # mono, hard right, shorter
    _wav(tmp_path / "c.wav", np.column_stack((tone, tone)), sr)                    # stereo
    entry = {"files": [{"path": "l.wav", "role": "drums", "pan": "L"}, {"path": "r.wav", "role": "drums", "pan": "R"},
                       {"path": "c.wav", "role": "melody"}]}
    st = LS.read_track(entry, tmp_path)
    assert set(st) == {"drums", "melody"} and all(v.dtype == np.float32 and v.shape[1] == 2 for v in st.values())
    n = 2 * LS.RATE
    assert abs(len(st["melody"]) - n) <= 2 and len(st["drums"]) == len(st["melody"])    # resampled to 44.1 kHz, padded
    d = st["drums"]
    half = LS.RATE // 2
    assert np.abs(d[half:LS.RATE - 100, 0]).max() > 0.05 and np.abs(d[half:LS.RATE - 100, 1]).max() > 0.05    # both pans present
    assert np.abs(d[LS.RATE + 1000:, 0]).max() > 0.05 and np.abs(d[LS.RATE + 1000:, 1]).max() < 1e-3         # right file ended
    mix = sum(st.values())
    assert np.allclose(mix, st["drums"] + st["melody"])                                                       # reference = sum


def test_windows_do_not_overlap_and_need_every_present_stem_to_play():
    sr = LS.RATE
    rng = np.random.default_rng(1)
    n = 100 * sr
    loud = (0.1 * rng.standard_normal((n, 2))).astype(np.float32)
    quiet_start = loud.copy()
    quiet_start[: 20 * sr] = 0                                                      # this stem is silent for the first 20 s
    st = {"drums": loud, "melody": quiet_start}
    w = LS.windows(st, 30, 5, 3)
    assert len(w) == 2 and all(a >= 20 * sr for a in w) and abs(w[0] - w[1]) >= 30 * sr      # 80 s of both stems: two windows
    assert LS.windows({"drums": loud[: 20 * sr]}, 30) == [0]                          # a short track gives its one window


def test_check_verifies_a_files_hash(tmp_path, monkeypatch):
    f = tmp_path / "a.wav"
    _wav(f, np.zeros((100, 2)), LS.RATE)
    idx = [{"id": "x", "licence_id": "CC0-1.0", "files": [{"path": "a.wav", "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}]}]
    monkeypatch.setattr(LS, "load_index", lambda: idx)
    assert LB.check(tmp_path) == 0
    idx[0]["files"][0]["sha256"] = "0" * 64
    assert LB.check(tmp_path) == 1


RULES = {p.id: p.rule for p in LB.PACKS} | {"albumdb": LB.ALBUMDB_RULE}


@pytest.mark.parametrize("pack, name, role", [
    ("albumdb", "drums_kick.wav", "drums"),
    ("albumdb", "perc_claps.wav", "drums"),
    ("albumdb", "bass_synth.wav", "bass"),
    ("albumdb", "vox_back_l.wav", "vocals"),
    ("albumdb", "guitar_acoustic.wav", "melody"),
    ("arteshtorm-baussea", "Grv Kick 20.ogg", "drums"),
    ("arteshtorm-baussea", "808 Tom.ogg", "drums"),
    ("arteshtorm-baussea", "808 Synth Blasted.ogg", "bass"),
    ("arteshtorm-baussea", "SFX Splash Noiz.ogg", "melody"),
    ("arteshtorm-baussea", "Metal Chords 2.ogg", "melody"),
    ("ten-letters-into-the-light", "Ten Letters - Bass Stem.wav", "bass"),
    ("ten-letters-into-the-light", "Ten Letters - Bass Stem-1.wav", None),            # the duplicate take is dropped
    ("ten-letters-into-the-light", "Into The Light feat. ESARA - Draft.mp3", None),   # a master is never a stem
    ("wainwright-sizzle", "mix.mp3", None),
    ("wainwright-sizzle", "stem drum.mp3", "drums"),
    ("pascoe-file-bomb", "08 sub bass - File Bomb (140 BPM) by Richard Pascoe.wav", "bass"),
    ("pascoe-file-bomb", "12 keys - File Bomb (140 BPM) by Richard Pascoe.wav", "melody"),
    ("jcmac-let-me-get-a-drink", "vocals_725774_vocals-BAD-CUT.mp3", None),
])
def test_role_rules_follow_how_each_pack_labels_its_files(pack, name, role):
    assert RULES[pack].role_of(name) == role


def test_second_grid_is_the_shift_max_300_points_and_includes_both_chosen_readings():
    pts = {CJ.key(p) for p in CJ.grid300()}
    assert len(pts) == 68 and all(p.split("|")[1] == "300" for p in pts)
    assert {"q70|300|32|sum|4", "analytic|300|16|sum|4"} <= pts and len(CJ.grid()) == 196
