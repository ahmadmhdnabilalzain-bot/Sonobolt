"""``splitter.mega``, the one splitter the command line and the web app run, with a fake model in place of Mega53: no
weights, no network, synthetic audio."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from djai.lean import ModelError, analyze, splitter
from djai.lean import stems_local as L
from djai.lean.ears.stemcheck import lag_of
from djai.lean.splitter_service import client
from djai.lean.splitter_service import model as M
from djai.lean.web import stems as web_stems
from test_lean_stems_local import song      # tests/ is on sys.path (rootdir conftest)

RATE = 44100
GAINS = {"drums": 0.3, "percussion": 0.1, "bass": 0.2, "vocal": 0.4, "piano": 0.5}
QUIET = dict(log=lambda m: None, progress=lambda f: None)


def fake_loader(name, settings, heads):
    """Each head a fixed fraction of the input."""
    def run(chunks):
        return np.stack([GAINS.get(h, 0.0) * chunks for h in heads], 1).astype(np.float32)
    return run


@pytest.fixture
def fake(monkeypatch):
    """The real ``Separator``, ``pipeline`` and ``splitter`` around a fake network; returns the loads made."""
    loads, real = [], M.Separator
    for name in (client.URL_ENV, client.KEY_ENV):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(M, "Separator", lambda: loads.append(1) or real(loader=fake_loader))
    return loads


@pytest.fixture
def mix_path(tmp_path):
    p = tmp_path / "mix.wav"
    sf.write(str(p), song(), RATE, subtype="FLOAT")
    return p


def read(path):
    return sf.read(str(path), dtype="float32", always_2d=True)[0]


def test_the_command_line_and_the_web_app_both_run_it_and_nothing_switches(fake, mix_path, tmp_path, monkeypatch):
    for name in ("DJAI_STEMS_BACKEND", "MVSEP_ENABLED", "MVSEP_API_KEY", "DJAI_AIODE_API_KEY"):
        monkeypatch.setenv(name, "1")                # old settings left on a server are not read
    found = analyze.separate(mix_path, tmp_path / "cli")
    assert {p.parent for p in found.values()} == {tmp_path / "cli/stems/htdemucs/mega"}
    assert web_stems.separate(mix_path, tmp_path / "web", 8.0, **QUIET) == {"stems": "mega"}
    assert (tmp_path / "web/stems/htdemucs/mega/vocals.wav").is_file() and len(fake) == 2


def test_the_four_stems_add_up_to_the_song_with_no_lag(fake, mix_path, tmp_path):
    splitter.mega(mix_path, tmp_path / "s")
    folder, mix = tmp_path / "s/htdemucs/mega", read(mix_path)
    parts = {k: read(folder / f"{k}.wav") for k in splitter.STEMS}
    assert all(p.shape == mix.shape for p in parts.values())
    assert np.abs(sum(parts.values()) - mix).max() < 1e-5
    for k, v in parts.items():
        assert lag_of(mix.mean(1), v.mean(1), RATE)[0] == 0, k
    assert not list(folder.glob(".*"))


def test_safe_to_call_twice_and_progress_ticks_so_a_long_song_never_looks_stalled(fake, tmp_path):
    src = tmp_path / "long.wav"
    sf.write(str(src), song(25.0), RATE, subtype="FLOAT")
    seen = []
    splitter.mega(src, tmp_path / "s", progress=seen.append)
    assert len(seen) > 3 and seen == sorted(seen) and 0 < seen[-1] <= 1
    splitter.mega(src, tmp_path / "s", progress=seen.append)
    assert len(fake) == 1


@pytest.mark.parametrize("why", ["no download", "wrong bytes", "no torch"])
def test_weights_missing_or_unloadable_say_so_and_nothing_else_runs(mix_path, tmp_path, monkeypatch, why):
    monkeypatch.setenv("DJAI_STEM_WEIGHTS", str(tmp_path / "weights"))
    if why == "no download":
        monkeypatch.setattr(L.urllib.request, "urlopen", lambda url, timeout: (_ for _ in ()).throw(TimeoutError("x")))
    elif why == "wrong bytes":
        (tmp_path / "weights").mkdir()
        for k in ("ckpt", "yaml"):
            (tmp_path / "weights" / L.file_name("mega", L.MODELS["mega"][k][0])).write_bytes(b"not the weights")
    else:
        monkeypatch.setattr(L, "load_model", lambda *a, **k: (_ for _ in ()).throw(ImportError("No module named torch")))
    with pytest.raises(ModelError, match="weights are missing or cannot be loaded"):
        web_stems.separate(mix_path, tmp_path / "web", 8.0, **QUIET)
    with pytest.raises(ModelError, match="weights are missing or cannot be loaded"):
        analyze.separate(mix_path, tmp_path / "cli")
    assert not list(tmp_path.rglob("htdemucs"))


def test_a_failure_after_the_song_is_read_is_ours_and_a_bad_file_stays_the_files(mix_path, tmp_path, monkeypatch):
    def broken(name, settings, heads):
        def run(chunks):
            raise RuntimeError("CUDA error: device lost")
        return run
    real = M.Separator
    monkeypatch.setattr(M, "Separator", lambda: real(loader=broken))
    with pytest.raises(ModelError, match=r"split failed \(RuntimeError\)"):
        splitter.mega(mix_path, tmp_path / "s")
    bad = tmp_path / "bad.wav"
    bad.write_bytes(b"not audio")
    with pytest.raises(Exception) as caught:
        splitter.mega(bad, tmp_path / "s2")
    assert not isinstance(caught.value, ModelError)


def test_separation_past_its_limit_stops_with_a_plain_error(mix_path, tmp_path, monkeypatch):
    runs = []

    def counting(name, settings, heads):
        def run(chunks):
            runs.append(len(chunks))
            return fake_loader(name, settings, heads)(chunks)
        return run
    real = M.Separator
    monkeypatch.setattr(M, "Separator", lambda: real(loader=counting))
    monkeypatch.setattr(L, "inference_limit_s", lambda *a: -1.0)
    with pytest.raises(ModelError, match="passed its limit"):
        splitter.mega(mix_path, tmp_path / "s")
    assert len(runs) == 1                                        # stopped at the first check


def test_a_torn_stem_is_never_trusted_by_the_retry(fake, mix_path, tmp_path, monkeypatch):
    real = client.save_wav

    def dies_half_way(path, data, *a, **k):
        if Path(path).name == ".other.tmp.wav":
            real(path, data[:100])
            raise OSError("killed")
        real(path, data, *a, **k)
    monkeypatch.setattr(client, "save_wav", dies_half_way)
    folder = tmp_path / "s/htdemucs/mega"
    with pytest.raises(ModelError, match=r"split failed \(OSError\)"):
        splitter.mega(mix_path, tmp_path / "s")
    assert not (folder / "other.wav").exists()
    monkeypatch.setattr(client, "save_wav", real)
    splitter.mega(mix_path, tmp_path / "s")
    assert sf.info(str(folder / "other.wav")).frames == len(read(mix_path)) and not (folder / ".other.tmp.wav").exists()


@pytest.mark.parametrize("folder", ["mega", "local", "aiode", "07"])
def test_songs_prepared_earlier_are_read_from_their_folders_and_not_split_again(mix_path, tmp_path, monkeypatch, folder):
    old = tmp_path / "w/stems/htdemucs" / folder
    old.mkdir(parents=True)
    for k in splitter.STEMS:
        (old / f"{k}.wav").write_bytes(mix_path.read_bytes())
    monkeypatch.setattr(splitter, "mega", lambda *a, **k: pytest.fail("split again"))
    assert analyze.separate(mix_path, tmp_path / "w") == {k: old / f"{k}.wav" for k in splitter.STEMS}


def test_analysis_names_what_made_the_stems():
    assert "Mega53" in analyze.stem_model_name({"drums": Path("t/stems/htdemucs/mega/drums.wav")})
    assert analyze.stem_model_name({"drums": Path("t/stems/htdemucs/07/drums.wav")}).startswith("prepared earlier")


def _stems(fake, mix_path, out):
    splitter.mega(mix_path, out)
    return {k: str(out / "htdemucs/mega" / f"{k}.wav") for k in splitter.STEMS}


def test_old_analysis_record_gets_its_stem_check_once(fake, mix_path, tmp_path, monkeypatch):
    work = tmp_path / "t"
    paths = _stems(fake, mix_path, work / "s")
    (work / "asr.json").write_text('{"words": []}', encoding="utf-8")
    record = {"stems": {"model": "x", "paths": paths}}
    (work / "analysis.json").write_text(json.dumps(record), encoding="utf-8")
    out = analyze.ensure_stem_check(record, mix_path, work)
    assert out["stems"]["check"]["verdict"] in ("pass", "revise", "reject")
    assert {"score", "findings"} <= set(out["stems"]["check"])         # what reason/song.py reads
    assert json.loads((work / "analysis.json").read_text(encoding="utf-8"))["stems"]["check"] == out["stems"]["check"]
    monkeypatch.setattr(analyze, "stem_check_record", lambda *a, **k: pytest.fail("checked twice"))
    assert analyze.ensure_stem_check(out, mix_path, work) is out


def test_stem_paths_relative_to_another_folder_still_resolve(fake, mix_path, tmp_path):
    work = tmp_path / "t"
    _stems(fake, mix_path, work / "stems")
    (work / "analysis.json").write_text("{}", encoding="utf-8")
    record = {"stems": {"paths": {k: f"tracks/01/stems/htdemucs/mega/{k}.wav" for k in splitter.STEMS}}}
    assert "check" in analyze.ensure_stem_check(record, mix_path, work)["stems"]


def test_record_with_missing_stem_files_is_left_alone(mix_path, tmp_path):
    record = {"stems": {"paths": {"drums": str(tmp_path / "gone.wav")}}}
    assert "check" not in analyze.ensure_stem_check(record, mix_path, tmp_path)["stems"]
