"""Songs with no vocals (instrumentals) are accepted: synthetic audio, no models (beats cached, ASR stubbed)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("librosa")
soundfile = pytest.importorskip("soundfile")

from djai.lean import analyze as A  # noqa: E402
from djai.lean.web.engine import LeanEngine  # noqa: E402

RATE = 44100
BEAT = 0.5                                    # 120 BPM


def _song(bars: int, form: str, vocal: str) -> dict[str, np.ndarray]:
    """Four stems. ``form``: "loop" (every bar identical) or "parts" (a louder 8-bar part twice).
    ``vocal``: "none" (digital silence), "bleed" (faint leakage) or "shout" (two short shouts)."""
    rng = np.random.default_rng(0)
    bar = int(4 * BEAT * RATE)
    n = bars * bar
    t = np.arange(bar) / RATE
    kick = np.zeros(bar)
    hat = np.zeros(bar)
    for b in range(4):
        i = int(b * BEAT * RATE)
        u = np.arange(6000) / RATE
        kick[i:i + 6000] += 0.6 * np.sin(2 * np.pi * 60 * u) * np.exp(-u * 30) * (1.3 if b == 0 else 1.0)
        j = i + int(BEAT * RATE / 2)
        hat[j:j + 1500] += 0.1 * rng.standard_normal(1500) * np.exp(-np.arange(1500) / 300)
    drums = np.tile(kick + hat, bars)
    bass = np.tile(0.2 * np.sin(2 * np.pi * 55 * t), bars)
    other = np.tile(0.1 * (np.sin(2 * np.pi * 220 * t) + np.sin(2 * np.pi * 330 * t)), bars)
    if form == "parts":
        lead = 0.2 * (np.sin(2 * np.pi * 493.9 * t) + np.sin(2 * np.pi * 587.3 * t))
        for start in (16, 32):
            other[start * bar:(start + 8) * bar] += np.tile(lead, 8)
    voc = np.zeros(n)
    if vocal == "bleed":
        voc = 0.002 * rng.standard_normal(n)
    if vocal == "shout":
        for k in (5, 29):
            voc[k * bar:k * bar + RATE // 3] = 0.3 * np.sin(2 * np.pi * 400 * np.arange(RATE // 3) / RATE)
    return {k: np.repeat(v[:, None], 2, axis=1).astype(np.float32)
            for k, v in {"drums": drums, "bass": bass, "other": other, "vocals": voc}.items()}


def _prepare(root: Path, stems: dict[str, np.ndarray]) -> tuple[Path, Path, dict[str, Path]]:
    """Mix file, work dir (beats cached) and stem files, as the pipeline would hold them."""
    work = root / "tracks" / "01"
    work.mkdir(parents=True)
    paths = {}
    for k, v in stems.items():
        paths[k] = root / f"{k}.wav"
        soundfile.write(paths[k], v, RATE, subtype="FLOAT")
    mix = root / "01.wav"
    soundfile.write(mix, sum(stems.values()), RATE, subtype="FLOAT")
    dur = len(stems["drums"]) / RATE
    beats = np.arange(0, dur - 0.01, BEAT)
    (work / "beats.json").write_text(json.dumps({"beats": beats.tolist(), "downbeats": beats[::4].tolist()}))
    return mix, work, paths


def _no_words(*a, **kw) -> dict:
    return {"model": "stub", "language": "en", "language_probability": 1.0, "words": []}


@pytest.mark.parametrize("form,vocal", [("loop", "none"), ("parts", "bleed"), ("loop", "shout")])
def test_instrumental_is_analysed_and_can_be_mixed(tmp_path, monkeypatch, form, vocal):
    monkeypatch.setattr(A, "transcribe", _no_words)
    mix, work, stems = _prepare(tmp_path, _song(40, form, vocal))
    rec = A.analyze(mix, work, given_stems=stems)
    occ = rec["chorus"]["occurrences"]
    assert occ and all(0 <= o["start_bar"] < o["end_bar"] <= 40 for o in occ)
    st = LeanEngine().structure(work)                 # raises when the DJ edit cannot be planned
    assert st.get("choruses") and st.get("mix_chorus") and st["verse1"] is None


@pytest.mark.parametrize("style", ["chorus", "outro"])
def test_an_instrumental_can_be_mixed_in_the_other_styles(tmp_path, monkeypatch, style):
    """These styles read the vocal onset of ``vocal_entry``, which an instrumental does not have."""
    from djai.lean import cli
    monkeypatch.setattr(A, "transcribe", _no_words)
    monkeypatch.setattr(cli, "beat_check", lambda *a, **k: {})           # the beat model is not installed here
    mix, work, stems = _prepare(tmp_path, _song(40, "parts", "none"))
    A.analyze(mix, work, given_stems=stems)
    deck, _ = cli.build_deck(mix, work, last=False, style=style)
    assert "vocal_after_intro_s" not in deck.info["quality"]


def test_the_upgrade_keeps_the_mix_points_and_the_planner_can_read_the_song(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "transcribe", _no_words)
    mix, work, stems = _prepare(tmp_path, _song(32, "loop", "none"))
    A.analyze(mix, work, given_stems=stems)
    from djai.lean.upgrade import promote_v2, upgrade_analysis
    promote_v2(work, upgrade_analysis(work, mix_path=mix, precision="fast", waveform=False))
    v2 = json.loads((work / "analysis.json").read_text())
    assert v2["chorus"]["occurrences"], "the upgrade must not lose the mix points"
    eng = LeanEngine()
    assert eng.structure(work).get("choruses")
    assert eng.profile("01", work.parent.parent).get("bpm")
    assert eng.played_minutes(v2, work_dir=work) > 0


def test_a_short_file_goes_through_analysis_and_upgrade_without_a_chorus(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "transcribe", _no_words)
    mix, work, stems = _prepare(tmp_path, _song(16, "loop", "none"))
    rec = A.analyze(mix, work, given_stems=stems)
    assert rec["chorus"]["occurrences"] == [] and "too short" in rec["chorus"]["reason"]
    from djai.lean.upgrade import promote_v2, upgrade_analysis
    promote_v2(work, upgrade_analysis(work, mix_path=mix, precision="fast", waveform=False))
    v2 = json.loads((work / "analysis.json").read_text())
    assert v2["chorus"]["occurrences"] == []
    assert LeanEngine().profile("01", work.parent.parent).get("bpm")


def test_loudest_part_is_the_mix_point():
    from djai.lean.sections import loudest_phrases
    db = np.full(64, -20.0)
    db[24:32] = db[48:56] = -10.0
    out = loudest_phrases({"mix_db": db, "nbars": 64}, 0)
    assert [(o["start_bar"], o["end_bar"]) for o in out["occurrences"]] == [(24, 32), (48, 56)]


def test_the_loudest_opening_is_left_as_lead_in():
    from djai.lean.sections import loudest_phrases
    db = np.full(48, -20.0)
    db[0:8] = -5.0
    db[24:32] = db[32:40] = -10.0
    out = loudest_phrases({"mix_db": db, "nbars": 48}, 0)
    assert [o["start_bar"] for o in out["occurrences"]] == [24, 32]


def test_a_sung_entry_with_too_few_words_falls_back_to_level(monkeypatch):
    """Under 30 words there are no lyrics to search by: no repeated section, or only ones before the entry, is not a
    refusal."""
    from djai.lean import sections as S
    n = 48
    feat = {"chroma": np.ones((n, 48)) / np.sqrt(48), "mix_db": np.zeros(n), "vocal_active": np.ones(n, bool), "nbars": n}
    few = [["la"]] * 29 + [[] for _ in range(n - 29)]
    assert S.mix_points(feat, few, cue=0)["evidence"] == "energy_only"
    early = {"occurrences": [{"start_bar": 0, "end_bar": 8}], "evidence": "chroma_energy", "window_bars": 8}
    monkeypatch.setattr(S, "find_choruses", lambda *a, **k: early)           # only before the entry: trimmed away
    out = S.mix_points(feat, few, cue=16)
    assert out["evidence"] == "energy_only" and out["occurrences"][0]["start_bar"] == 24


def test_a_sung_song_keeps_its_old_search_and_old_refusal(monkeypatch):
    """With a vocal entry and words, a failed chorus search still fails: nothing is invented for it."""
    from djai.lean import sections as S
    n = 48
    feat = {"chroma": np.ones((n, 48)) / np.sqrt(48), "mix_db": np.zeros(n), "vocal_active": np.ones(n, bool), "nbars": n}
    tokens = [[f"w{k}a", f"w{k}b"] for k in range(n)]
    with pytest.raises(ValueError, match="No repeated vocal section"):
        S.mix_points(feat, tokens, cue=0)


@pytest.mark.parametrize("n,cue", [(4, None), (16, None), (22, 0)])
def test_a_song_too_short_to_search_has_no_chorus_and_says_why(n, cue):
    from djai.lean import sections as S
    feat = {"chroma": np.ones((n, 48)), "mix_db": np.zeros(n), "vocal_active": np.zeros(n, bool), "nbars": n}
    tokens = [[] for _ in range(n)]
    for out in (S.find_choruses(feat, tokens), S.mix_points(feat, tokens, cue=cue)):
        assert out["occurrences"] == [] and out["evidence"] is None
        assert out["reason"] == f"Track too short for chorus search: {n} bars, at least 23 needed"


def test_a_corrupt_file_still_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "transcribe", _no_words)
    bad = tmp_path / "01.wav"
    bad.write_bytes(b"not audio at all")
    with pytest.raises(ValueError, match="not a readable audio file"):
        LeanEngine().probe(bad)
    with pytest.raises(soundfile.LibsndfileError, match="Format not recognised"):
        A.analyze(bad, tmp_path / "w", given_stems={})


@pytest.mark.parametrize("error,reason", [
    (ValueError("Track too short for chorus search"), "too short to find a place to mix out of it"),
    (ValueError("Too few beats for a bar grid"), "no steady beat found, so it cannot be mixed"),
    (KeyError("/secret/path"), "analysis failed (KeyError)")])
def test_the_web_job_says_why_a_song_was_left_out(tmp_path, error, reason):
    from djai.lean.web.pipeline import JobError, JobRun

    class Manager:
        engine = settings = None

        def job_dir(self, _):
            return tmp_path

        def _stage(self, *a, **kw):
            pass

        def _log(self, *a):
            pass

        def _step(self, job, name, fn, *args, song=None):
            raise error

    class Engine:
        analyze = None

    song = {"id": "01", "title": "one", "status": "queued", "ext": ".wav"}
    manager = Manager()
    manager.engine, manager.settings = Engine(), type("S", (), {"min_files": 2})()
    run = JobRun(manager, {"id": "j", "songs": [song], "request": {}})
    with pytest.raises(JobError):
        run.analyse()
    assert song["error"] == reason


@pytest.mark.parametrize("chorus,left_out", [
    ({"occurrences": [], "reason": "Track too short for chorus search: 20 bars, at least 23 needed"}, True),
    ({"occurrences": [{"start_bar": 8, "end_bar": 16}]}, False)])
def test_the_web_job_leaves_out_a_song_the_record_calls_too_short(tmp_path, chorus, left_out):
    from djai.lean.web.pipeline import JobError, JobRun

    refined = []

    class Manager:
        engine = settings = None

        def job_dir(self, _):
            return tmp_path

        def _stage(self, *a, **kw):
            pass

        def _log(self, *a):
            pass

        def _step(self, job, name, fn, *args, song=None):
            return fn(*args)

    class Engine:
        def analyze(self, source, track_dir, mvsep_dir):
            return {"chorus": chorus, "grid": {"bpm": 120.0}}

        def upgrade(self, source, track_dir):
            refined.append(track_dir)

    song = {"id": "01", "title": "one", "status": "queued", "ext": ".wav"}
    manager = Manager()
    manager.engine, manager.settings = Engine(), type("S", (), {"min_files": 1})()
    run = JobRun(manager, {"id": "j", "songs": [song], "request": {}})
    if left_out:
        with pytest.raises(JobError):
            run.analyse()
        assert song["status"] == "refused" and song["error"] == "too short to find a place to mix out of it"
        assert not refined and "analysed" not in song
    else:
        run.analyse()
        assert song["status"] == "analysed" and refined
