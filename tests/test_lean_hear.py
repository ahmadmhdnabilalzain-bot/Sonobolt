"""Synthetic checks of ``djai.lean.hear``: sine, noise, click track, silence and a small built song.

No weights and no real audio: a stand-in tagger plays the part of Cnn14. These establish that each measurement reads
what the signal was built to contain and that missing models are named, not hidden. They say nothing about accuracy
on real songs.
"""
import json

import numpy as np
import pytest

from djai.lean.hear import api, classes, cli, compare, describe, find, measure, realness, rhythm, timeline
from djai.lean.hear.audio import HearError, load_clip

SR = 44100


def sine(freq=440.0, sec=5.0, amp=0.5):
    return (amp * np.sin(2 * np.pi * freq * np.arange(int(SR * sec)) / SR)).astype(np.float32)


def noise(sec=5.0, amp=0.2, seed=1):
    return (amp * np.random.default_rng(seed).standard_normal(int(SR * sec))).astype(np.float32)


def clicks(bpm=120.0, sec=20.0):
    x = np.zeros(int(SR * sec), np.float32)
    step = int(round(SR * 60 / bpm))
    burst = (np.hanning(200) * 0.9 * np.sin(2 * np.pi * 1500 * np.arange(200) / SR)).astype(np.float32)
    for i in range(0, len(x) - 200, step):
        x[i:i + 200] = burst
    return x


def song(bars=24, bpm=120.0, seed=3):
    """Kick + bass + hats; a break (no kick, no bass) in bars 9-12, then the groove returns."""
    rng = np.random.default_rng(seed)
    beat = int(round(SR * 60 / bpm))
    x = np.zeros(bars * 4 * beat, np.float32)
    t = np.arange(beat) / SR
    kick = np.sin(2 * np.pi * (50 + 80 * np.exp(-t * 30)) * t) * np.exp(-t * 9)
    bass = 0.35 * np.sin(2 * np.pi * 55 * t) * np.exp(-t * 2.5)
    hat = rng.standard_normal(int(0.05 * SR)) * np.exp(-np.arange(int(0.05 * SR)) / (0.01 * SR)) * 0.12
    pad = 0.05 * np.sin(2 * np.pi * 440 * np.arange(len(x)) / SR) + 0.05 * np.sin(2 * np.pi * 659 * np.arange(len(x)) / SR)
    x += pad.astype(np.float32)
    for b in range(bars * 4):
        bar = b // 4
        a = b * beat
        if not 8 <= bar < 12:
            x[a:a + beat] += (0.8 * kick + bass).astype(np.float32)
        h = a + beat // 2
        x[h:h + len(hat)] += hat.astype(np.float32)
    return x


class FakeTagger:
    """Stands in for Cnn14: 'Singing' scores with the waveform's RMS, 'Bass drum' with its low-frequency share."""

    names = ["Music", "Singing", "Speech", "Bass drum", "Drum kit", "Piano", "Synthesizer", "Crowd"]

    def __init__(self):
        self.labels = [{"index": str(i), "display_name": n} for i, n in enumerate(self.names)]
        self.calls = 0

    def _scores(self, w):
        w = np.asarray(w, np.float64)
        rms = float(np.sqrt(np.mean(w ** 2)))
        spec = np.abs(np.fft.rfft(w)) ** 2
        low = float(spec[:len(spec) // 100].sum() / max(spec.sum(), 1e-12))
        out = np.full(len(self.names), 0.01)
        out[0] = 0.9
        out[1] = min(0.95, rms * 4)
        out[3] = low
        return out

    def __call__(self, w):
        self.calls += 1
        return self._scores(w)

    def embed(self, w):
        s = self._scores(w)
        return np.concatenate([s, s[::-1]]), s


# ------------------------------------------------------------------------------------------- audio in
def test_array_input_is_stereo_44k_and_nothing_else_leaks():
    c = load_clip(sine(sec=2), SR)
    assert c.stereo.shape == (2 * SR, 2) and c.name == "clip"
    d = load_clip((noise(sec=1)[::2][:22050], 22050))          # (array, rate) pair, resampled
    assert d.stereo.shape[1] == 2 and abs(d.duration - 1.0) < 0.01


@pytest.mark.parametrize("bad", [np.array([]), np.array([np.nan] * 10000), np.zeros((4, 3, 2))])
def test_unusable_arrays_are_refused(bad):
    with pytest.raises(HearError):
        load_clip(bad, SR)


def test_missing_file_and_missing_rate_and_length_limit(tmp_path):
    with pytest.raises(HearError, match="No such audio file"):
        load_clip(tmp_path / "nope.wav")
    with pytest.raises(HearError, match="sample rate"):
        load_clip(sine(sec=1))
    with pytest.raises(HearError, match="Longer than"):
        load_clip(sine(sec=3), SR, max_seconds=2.0)


# ------------------------------------------------------------------------------------------- measure
def test_loudness_matches_the_reference_meter_and_scales_6_db_per_doubling():
    import pyloudnorm
    x = np.stack([noise(sec=8), noise(sec=8, seed=2)], axis=1)
    c = load_clip(x, SR)
    ours = measure.levels(c)["loudness"]["integrated_lufs"]
    ref = pyloudnorm.Meter(SR).integrated_loudness(c.stereo.astype(np.float64))
    assert abs(ours - ref) < 0.3
    louder = measure.levels(load_clip(x * 2, SR))["loudness"]["integrated_lufs"]
    assert louder - ours == pytest.approx(6.02, abs=0.1)


def test_a_sine_leaves_the_other_bands_empty_and_noise_fills_them():
    b = measure.balance(load_clip(sine(440), SR))
    assert {"sub", "bass", "presence", "brilliance", "air"} <= set(b["empty_bands"])
    assert b["bandwidth_hz"] < 1500
    n = measure.balance(load_clip(noise(), SR))
    assert n["empty_bands"] == [] and n["bandwidth_hz"] > 15000


def test_stereo_and_noise_floor_readings():
    mono = measure.stereo(load_clip(sine(), SR))
    assert mono["mono"] is True
    wide = measure.stereo(load_clip(np.stack([noise(), noise(seed=9)], axis=1), SR))
    assert wide["mono"] is False and abs(wide["lr_correlation"]) < 0.1
    nf = measure.noise_floor(load_clip(clicks(sec=6), SR))
    assert nf["digital_silence_frame_share"] > 0.5 and nf["informative"]


def test_dynamics_of_a_click_track_has_a_big_crest():
    d = measure.levels(load_clip(clicks(), SR))["dynamics"]
    assert d["crest_db"] > 20


# ------------------------------------------------------------------------------------------- rhythm
@pytest.mark.slow
def test_click_track_tempo_bars_and_silence():
    rh = rhythm.analyse(load_clip(clicks(120.0), SR))
    assert rh["bpm"] == pytest.approx(120.0, abs=1.5)
    assert len(rh["beats"]) >= 30 and len(rh["bars"]) >= 8
    assert rh["regularity_ms"] < 5
    quiet = rhythm.analyse(load_clip(np.zeros(SR * 6, np.float32) + 1e-9, SR))
    assert quiet["bpm"] is None and quiet["note"]


@pytest.mark.slow
def test_fast_and_slow_tempi_fold_into_the_dj_range():
    for bpm, want in ((90.0, 90.0), (140.0, 140.0)):
        got = rhythm.analyse(load_clip(clicks(bpm), SR))["bpm"]
        assert got == pytest.approx(want, abs=2.0) or got == pytest.approx(want / 2, abs=2.0) or \
            got == pytest.approx(want * 2, abs=2.0)
        assert rhythm.BPM_LO <= got < rhythm.BPM_HI


# ------------------------------------------------------------------------------------------- realness
def test_pure_tone_and_click_track_read_as_code_made():
    for x in (sine(), clicks()):
        r = realness.realness(x, rate=SR)
        assert r["verdict"] == "reads as code-made", r["summary"]
        assert 0.0 <= r["synthetic_likeness"] <= 1.0


def test_realness_is_labelled_a_heuristic_never_a_probability():
    r = realness.realness(noise(), rate=SR)
    assert "HEURISTIC" in r["label"] and "not a probability" in r["summary"]
    assert "probability" not in r and "p_real" not in r
    assert r["not_measured"] and all("how" in i and "note" in i for i in r["indicators"])


def test_realness_silence_has_nothing_to_judge():
    r = realness.realness(np.zeros(SR * 3, np.float32), rate=SR)
    assert r["verdict"] == "silent" and r["synthetic_likeness"] is None


def test_an_exact_copy_loop_is_flagged_by_repetition():
    bar = noise(sec=2.0, seed=5)
    r = realness.realness(np.tile(bar, 5), rate=SR)
    rep = next(i for i in r["indicators"] if i["name"] == "exact_repetition")
    assert rep["value"] > 0.99 and rep["toward"] == "code-made"
    rec = next(i for i in realness.realness(noise(sec=10), rate=SR)["indicators"] if i["name"] == "exact_repetition")
    assert rec["value"] < 0.2


# ------------------------------------------------------------------------------------------- timeline
def test_timeline_finds_the_break_and_the_drop_in_a_built_song():
    t = timeline.timeline(song(), per="bar", tags=False, rate=SR)
    assert t["per"] == "bar" and len(t["windows"]) >= 20
    kinds = {e["kind"] for e in t["events"]}
    assert "break" in kinds and "drop" in kinds, t["events"]
    brk = next(e for e in t["events"] if e["kind"] == "break")
    drop = next(e for e in t["events"] if e["kind"] == "drop")
    assert 14.0 <= brk["t"] <= 20.0          # bars 9-12 at 120 BPM span 16 s to 24 s
    assert 22.0 <= drop["t"] <= 28.0
    assert any(u["field"].startswith("playing") for u in t["unavailable"])
    assert all("playing" not in w for w in t["windows"])


def test_timeline_in_seconds_marks_a_silent_gap():
    x = np.concatenate([noise(sec=4), np.zeros(SR * 3, np.float32), noise(sec=4)])
    t = timeline.timeline(x, per="seconds", window_s=1.0, tags=False, rate=SR)
    assert t["per"] == "seconds" and len(t["windows"]) == 11
    sil = [e for e in t["events"] if e["kind"] == "silence"]
    assert sil and 3.5 <= sil[0]["t"] <= 4.5
    assert [w["silent"] for w in t["windows"]][4:7] == [True, True, True]


def test_timeline_bar_mode_falls_back_when_there_is_no_pulse():
    t = timeline.timeline(sine(sec=8), per="bar", tags=False, rate=SR)
    assert t["per"] == "seconds" and "Fell back" in t["note"]


def test_timeline_with_a_tagger_names_what_plays_and_vocal_changes():
    class Voiced(FakeTagger):
        def _scores(self, w):
            out = super()._scores(w)
            out[1] = 0.9 if len(w) and np.abs(w).mean() > 0.06 else 0.02      # loud = 'sung'
            return out

    x = np.concatenate([noise(sec=6, amp=0.02), noise(sec=6, amp=0.4), noise(sec=6, amp=0.02)])
    t = timeline.timeline(x, per="seconds", window_s=2.0, tagger_model=Voiced(), rate=SR)
    kinds = [e["kind"] for e in t["events"]]
    assert "vocal_in" in kinds and "vocal_out" in kinds
    assert "vocals" in t["windows"][0] and "playing" in t["windows"][0]
    assert t["unavailable"] == []


def test_timeline_rejects_bad_options():
    with pytest.raises(ValueError):
        timeline.timeline(sine(), per="beat", rate=SR)
    with pytest.raises(ValueError):
        timeline.timeline(sine(), per="seconds", window_s=0.1, rate=SR)


# ------------------------------------------------------------------------------------------- describe
def test_describe_without_a_tagger_names_what_is_missing(monkeypatch):
    monkeypatch.setattr(classes, "available", lambda: (False, "torch is not installed"))
    d = describe.describe(song(bars=12), energy=False, events=False, rate=SR)
    assert d["kind"] == "describe" and "sound_classes" not in d and "vocals" not in d
    fields = {u["field"]: u["why"] for u in d["unavailable"]}
    assert "torch is not installed" in fields["sound_classes, vocals"]
    assert d["tempo"]["bpm"] == pytest.approx(120.0, abs=2.5) or d["tempo"]["bpm"] == pytest.approx(60.0, abs=2.0)
    assert d["loudness"]["integrated_lufs"] is not None
    assert "Not available" in d["summary"] and "torch is not installed" in d["summary"]
    for key in ("loudness.integrated_lufs", "tempo.bpm", "balance.bands", "sound_classes"):
        assert d["methods"][key]["method"] and d["methods"][key]["limits"]


def test_describe_with_a_tagger_adds_classes_and_vocals():
    d = describe.describe(noise(sec=12, amp=0.3), tagger_model=FakeTagger(), energy=False, events=False, rate=SR)
    assert d["sound_classes"]["families"]["vocals"]["present"] is True
    assert d["vocals"]["present"] is True and d["vocals"]["windows_with_vocals"] == "3 of 3"
    assert "Vocals: yes" in d["summary"]
    assert d["sound_classes"]["top_labels"][0]["label"] in {"Music", "Singing"}


def test_describe_a_sine_names_the_empty_bands_in_words(monkeypatch):
    monkeypatch.setattr(classes, "available", lambda: (False, "no model"))
    d = describe.describe(sine(), energy=False, events=False, rate=SR)
    assert "air" in d["balance"]["empty_bands"] and "empty:" in d["summary"]
    assert d["stereo"]["mono"] is True and "mono" in d["summary"]


def test_describe_output_is_strict_json(monkeypatch):
    monkeypatch.setattr(classes, "available", lambda: (False, "no model"))
    out = api.handle("describe", {"audio": {"array": sine(sec=3).tolist(), "rate": SR}, "energy": False,
                                  "events": False})
    json.dumps(out, allow_nan=False)
    assert out["kind"] == "describe"


# ------------------------------------------------------------------------------------------- compare
def test_compare_says_how_many_octaves_lower_and_how_much_quieter():
    refs = [sine(1000.0, sec=5, amp=0.5), sine(1050.0, sec=5, amp=0.45), sine(960.0, sec=5, amp=0.5)]
    ours = sine(88.0, sec=5, amp=0.05)
    c = compare.compare((ours, SR), [(x, SR) for x in refs], tags=False)
    words = " ".join(d["words"] for d in c["differences"])
    assert "3.5 octaves lower in spectral centre" in words
    assert "quieter" in words
    first = c["differences"][0]
    assert first["stat"] in {"spectral_centre_octaves", "lufs", "bandwidth_octaves"} or first["stat"].startswith("band_")
    assert c["typicality"]["percentile_among_references"] >= 50
    assert any(u["field"] == "embedding_cosine" for u in c["unavailable"])
    assert c["per_reference"][0]["embedding_cosine"] is None


def test_compare_with_an_embedding_model_reports_cosine():
    ref = noise(sec=12, amp=0.3)
    c = compare.compare((noise(sec=12, amp=0.3, seed=4), SR), [(ref, SR)], tags=True, tagger_model=FakeTagger(),
                        embed_model=FakeTagger())
    assert 0.9 < c["per_reference"][0]["embedding_cosine"] <= 1.0
    assert "Embedding cosine" in c["summary"]


def test_compare_same_material_has_no_difference_worth_reporting():
    c = compare.compare((sine(440.0, 6), SR), [(sine(441.0, 6), SR)], tags=False)
    assert c["differences"] == []
    assert "No statistic differs" in c["summary"]


def test_compare_needs_references():
    with pytest.raises(HearError):
        compare.compare((sine(), SR), [])


# ------------------------------------------------------------------------------------------- find
def test_find_without_any_backend_or_tagger_says_so(monkeypatch):
    monkeypatch.setattr(classes, "available", lambda: (False, "torch is not installed"))
    r = find.find("a kick drum", [(sine(), SR)])
    assert r["available"] is False and "torch" in r["reason"] and r["results"] == []
    assert "register_backend" in r["how_to_enable"]


def test_find_by_audioset_vocabulary_ranks_the_clip_that_scores_higher():
    quiet, loud = noise(sec=4, amp=0.02), noise(sec=4, amp=0.4)
    r = find.find("kick drum and some dubstep wobble", [(quiet, SR), (loud, SR)], tagger_model=FakeTagger())
    assert r["route"] == "audioset-vocabulary" and "Bass drum" in r["matched_classes"]
    assert "wobble" in r["unmatched_words"]
    assert [x["rank"] for x in r["results"]] == [1, 2]
    assert r["results"][0]["best_class"] == "Bass drum"


def test_find_rejects_empty_and_overlong_queries():
    with pytest.raises(ValueError):
        find.find("  ", [(sine(), SR)])
    with pytest.raises(ValueError):
        find.find("x" * 301, [(sine(), SR)])


def test_match_labels_uses_synonyms_and_whole_names():
    labels = ["Singing", "Bass drum", "Hi-hat", "Speech", "Crowd"]
    idx, unmatched = find.match_labels("vocals over a kick and hi-hat", labels)
    assert {labels[i] for i in idx} == {"Singing", "Bass drum", "Hi-hat"} and unmatched == []


# ------------------------------------------------------------------------------------------- api and cli
def test_api_errors_are_stable_codes_not_exceptions():
    assert api.handle("sing", {})["error"]["code"] == "unknown_op"
    assert api.handle("describe", {"audio": "x.wav", "colour": 1})["error"]["code"] == "unknown_parameter"
    assert api.handle("describe", {})["error"]["code"] == "bad_audio"
    assert api.handle("describe", {"audio": "/nowhere/missing.wav"})["error"]["code"] == "bad_audio"
    assert api.handle("timeline", {"audio": {"array": [0.0] * 100, "rate": 44100}, "per": "beat"})["error"]["code"] \
        in ("bad_request", "bad_audio")
    assert api.handle("describe", {"audio": {"array": [0.0], "extra": 1}})["error"]["code"] == "bad_audio"


def test_api_error_text_never_contains_the_path():
    err = api.handle("describe", {"audio": "/private/customer/secret song.wav"})["error"]["message"]
    assert "customer" not in err and "private" not in err


def test_api_realness_on_an_array_and_compare_on_arrays():
    r = api.handle("realness", {"audio": {"array": sine(sec=2).tolist(), "rate": SR}})
    assert r["kind"] == "realness"
    c = api.handle("compare", {"audio": {"array": sine(200, 3).tolist(), "rate": SR},
                               "refs": [{"array": sine(2000, 3).tolist(), "rate": SR}], "tags": False})
    assert c["kind"] == "compare" and c["differences"]


def test_cli_writes_json_and_reports_errors_with_exit_1(tmp_path, capsys):
    import soundfile as sf
    wav = tmp_path / "t.wav"
    sf.write(str(wav), clicks(sec=8), SR)
    assert cli.main(["realness", str(wav), "--compact"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["kind"] == "realness" and out["source"]["name"] == "clip" and "t.wav" not in json.dumps(out)
    assert cli.main(["realness", str(wav), "--compact", "--names"]) == 0
    assert json.loads(capsys.readouterr().out)["source"]["name"] == "t.wav"
    assert cli.main(["realness", str(tmp_path / "missing.wav"), "--compact"]) == 1
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "bad_audio"
    assert cli.main(["realness", str(wav), "--text"]) == 0
    assert "Heuristic reading" in capsys.readouterr().out
    saved = tmp_path / "o.json"
    assert cli.main(["timeline", str(wav), "--per", "seconds", "--no-tags", "--out", str(saved)]) == 0
    capsys.readouterr()
    assert json.loads(saved.read_text())["kind"] == "timeline"


def test_file_names_never_reach_the_output_unless_asked(tmp_path):
    import soundfile as sf
    names = ["Secret Song Title.wav", "Another Title.wav", "Third Title.wav"]
    for n in names:
        sf.write(str(tmp_path / n), sine(300, 3), SR)
    paths = [str(tmp_path / n) for n in names]
    blob = json.dumps(api.handle("compare", {"audio": paths[0], "refs": paths[1:], "tags": False}))
    blob += json.dumps(api.handle("describe", {"audio": paths[0], "energy": False, "events": False, "tags": False}))
    blob += json.dumps(api.handle("find", {"text": "x", "clips": paths}))
    blob += json.dumps(api.handle("describe", {"audio": str(tmp_path / "Missing Title.wav")}))
    assert "Title" not in blob and "tmp" not in blob
    shown = api.handle("compare", {"audio": paths[0], "refs": paths[1:], "tags": False, "names": True})
    assert shown["references"]["names"] == names[1:]
    assert api.handle("compare", {"audio": paths[0], "refs": paths[1:], "tags": False})["references"]["names"] == \
        ["ref1", "ref2"]


def test_several_band_differences_in_one_direction_become_one_sentence():
    c = compare.compare((sine(80.0, 6), SR), [(noise(sec=6), SR)], tags=False)
    band = next(d for d in c["differences"] if d["stat"] == "bands")
    assert band["parts"] and "less in" in band["words"] and "nothing at all" in band["words"]


def test_cli_compare_accepts_a_directory(tmp_path, capsys):
    import soundfile as sf
    refs = tmp_path / "refs"
    refs.mkdir()
    sf.write(str(refs / "a.wav"), sine(1000, 3), SR)
    sf.write(str(refs / "b.wav"), sine(1100, 3), SR)
    sf.write(str(tmp_path / "c.wav"), sine(90, 3, 0.05), SR)
    assert cli.main(["compare", str(tmp_path / "c.wav"), "--refs", str(refs), "--no-tags", "--compact"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["references"]["count"] == 2 and out["differences"]
