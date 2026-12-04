"""Offline checks of the text-to-sound layer of ``djai.lean.hear`` (DJAI-311): vocabulary, calibration maths, the numpy CLAP
building blocks, match / rank / ab / find / moments / events / sections, the realness fusion, the parity gate.

No weights and no network: a toy backend stands in for CLAP (words in, words out; its "audio words" come from simple
measurements of the signal), so these tests establish plumbing and arithmetic, not how well real CLAP hears music.
Whether the real model is right is measured by ``calibfit`` and reported in docs/hear/PARITY.md.
"""
import json
import struct
import zlib

import numpy as np
import pytest

from djai.lean.hear import (api, calib, calibfit, clap, cli, compare, describe, events, find, match, models, moments,
                            parity, probes, realclap, realness, semantic, timeline, vocab)
from djai.lean.hear.audio import load_clip

SR = 44100
DIM = 64


def _wv(word: str) -> np.ndarray:
    v = np.random.default_rng(zlib.crc32(word.encode())).standard_normal(DIM)
    return v / np.linalg.norm(v)


class Toy:
    """Words become vectors; a clip becomes the vectors of the words its measurements suggest."""

    name = "toy"
    licence = "apache-2.0"
    logit_scale = 12.0

    def embed_text(self, texts):
        out = []
        for t in texts:
            ws = [w for w in "".join(c if c.isalnum() else " " for c in t.lower()).split() if w]
            v = sum((_wv(w) for w in ws), np.zeros(DIM))
            out.append(v / max(np.linalg.norm(v), 1e-12))
        return np.vstack(out)

    def _words(self, clip):
        x = clip.mono.astype(np.float64)
        p = np.abs(np.fft.rfft(x[:8192] * np.hanning(min(len(x), 8192)))) ** 2 + 1e-18
        flat = float(np.exp(np.mean(np.log(p))) / np.mean(p))
        crest = float(np.abs(x).max() / max(np.sqrt(np.mean(x ** 2)), 1e-9))
        words = []
        if crest > 6:
            words += ["clicks", "click", "ticking", "train", "metronome"]
        elif flat < 0.02:
            words += ["sine", "pure", "tone", "wave", "beep"]
        elif flat > 0.02:
            words += ["noise", "white", "hiss", "static", "broadband"]
        return words

    def embed_audio(self, clips):
        rows = []
        for c in clips:
            v = sum((_wv(w) for w in self._words(c)), np.zeros(DIM)) + 0.02 * _wv("silence-floor")
            rows.append(v / max(np.linalg.norm(v), 1e-12))
        return np.vstack(rows)


def sine(f=440.0, sec=6.0, amp=0.4):
    return (amp * np.sin(2 * np.pi * f * np.arange(int(SR * sec)) / SR)).astype(np.float32)


def noise(sec=6.0, amp=0.2, seed=1):
    return (amp * np.random.default_rng(seed).standard_normal(int(SR * sec))).astype(np.float32)


def clicks(sec=12.0, bpm=120.0):
    x = np.zeros(int(SR * sec), np.float32)
    step = int(round(SR * 60 / bpm))
    burst = (np.hanning(200) * 0.9 * np.sin(2 * np.pi * 1500 * np.arange(200) / SR)).astype(np.float32)
    for i in range(int(0.3 * SR), len(x) - 200, step):
        x[i:i + 200] = burst
    return x


@pytest.fixture
def toy():
    be = Toy()
    desc = np.vstack([_unit(be.embed_text(list(e.phrasings)).mean(axis=0)) for e in vocab.ENTRIES])
    refs = be.embed_audio([load_clip((x, SR)) for x in (sine(300), sine(900), noise(seed=2), clicks(), noise(seed=3))])
    cal = calib.Calibration(desc, (refs @ desc.T).mean(axis=0), refs, {"strong": 2.0, "plausible": 1.5, "weak": 1.0},
                            "", calib.vocab_hash(), kind={"event_at": -0.05, "texture_at": -0.3},
                            evidence={"held_out": {"bands": {"strong": {"precision_in_sample": 0.9, "precision_at_3pct": 0.9}}}},
                            meta={"reference_windows": 5})
    with semantic.use(be, cal):
        yield be, cal


def _unit(v):
    return v / np.linalg.norm(v)


# ------------------------------------------------------------------------------------------- vocabulary
def test_the_vocabulary_is_well_formed_and_written_for_music():
    vocab.check()
    assert len(vocab.ENTRIES) >= 120
    cats = {e.category for e in vocab.ENTRIES}
    assert {"drums", "vocals", "dj_technique", "genre", "fault", "structure"} <= cats
    keys = set(vocab.KEYS)
    for k in ("scratching", "echo_out", "filter_sweep", "riser", "impact", "backspin", "crossfade", "loop_stutter",
              "clipping", "muddy_low_mids", "thin_no_bass", "harsh_highs", "pumping", "watery_artefacts", "phasey_comb"):
        assert k in keys
    assert all(len(e.phrasings) >= 4 for e in vocab.ENTRIES)
    assert vocab.VALIDATED_KEYS <= keys and not vocab.validated("hip_hop") and vocab.validated("kick")


def test_every_probe_has_a_vocabulary_key_and_keeps_the_length():
    sr = 48000
    x = (0.1 * np.random.default_rng(0).standard_normal(sr * 4)).astype(np.float64)
    for name, (fn, key) in {**probes.FAULTS, **probes.TECHNIQUES}.items():
        y = fn(x, sr)
        assert key in vocab.BY_KEY and y.shape == x.shape and np.isfinite(y).all(), name
        assert not np.array_equal(y, x)
    assert probes.crossfade(x, x[::-1], sr, 1.0).shape == x.shape


# ------------------------------------------------------------------------------------------- numpy CLAP parts
def test_the_front_end_has_the_shape_the_network_expects():
    x = np.random.default_rng(0).standard_normal(48000 * 3)
    padded = clap.repeat_pad(x)
    assert len(padded) == 480000 and np.array_equal(padded[:len(x)], x) and np.array_equal(padded[len(x):2 * len(x)], x)
    assert clap.log_mel(padded).shape == (1001, 64)
    mel = np.random.default_rng(1).standard_normal((1001, 64))
    assert clap._cubic_time(mel, 1024).shape == (1024, 64)
    ramp = np.linspace(0, 10, 11)[:, None] * np.ones((1, 3))
    up = clap._cubic_time(ramp, 21)
    assert np.allclose(up[3:-3, 0], np.linspace(0, 10, 21)[3:-3], atol=1e-9)    # cubic convolution reproduces a line inside; edges clamp
    assert np.allclose(clap._cubic_time(ramp, 11), ramp)


def test_window_partition_and_shift_mask_follow_the_swin_scheme():
    x = np.arange(2 * 16 * 16 * 3, dtype=np.float64).reshape(2, 16, 16, 3)
    w = clap._partition(x, 8)
    assert w.shape == (8, 8, 8, 3) and np.array_equal(clap._reverse(w, 8, 16, 16), x)
    idx = clap._rel_index(8)
    assert idx.shape == (64, 64) and idx.min() == 0 and idx.max() == 224 and np.all(np.diag(idx) == 112)
    m = clap._shift_mask(16, 16, 8, 4)
    assert m.shape == (4, 64, 64) and set(np.unique(m)) == {0.0, -100.0}
    assert np.all(np.diagonal(m, axis1=1, axis2=2) == 0) and np.array_equal(m, m.transpose(0, 2, 1))


def test_tokenizer_applies_byte_level_bpe_merges(tmp_path):
    bm = clap._byte_map()
    chars = sorted(set(bm.values()))
    vocab_json = {"<s>": 0, "<pad>": 1, "</s>": 2, "<unk>": 3}
    for c in chars:
        vocab_json[c] = len(vocab_json)
    g = bm[ord(" ")]                                           # the byte-level symbol for a space
    for tok in ("he", "hel", "hell", "hello", g + "w", g + "wo", g + "wor", g + "worl", g + "world"):
        vocab_json[tok] = len(vocab_json)
    merges = ["#version: 0.2", "h e", "he l", "hel l", "hell o", f"{g} w", f"{g}w o", f"{g}wo r", f"{g}wor l", f"{g}worl d"]
    (tmp_path / "vocab.json").write_text(json.dumps(vocab_json))
    (tmp_path / "merges.txt").write_text("\n".join(merges) + "\n")
    tok = clap.Tokenizer(tmp_path)
    ids = tok.encode("hello world")
    assert ids == [0, vocab_json["hello"], vocab_json[g + "world"], 2]
    assert tok.encode("x" * 500)[-1] == 2 and len(tok.encode("x" * 500)) == clap.MAX_TOKENS


def test_safetensors_are_read_without_torch(tmp_path):
    a = np.arange(6, dtype=np.float32).reshape(2, 3)
    b = np.array([1, 2, 3], dtype=np.int64)
    header = {"a": {"dtype": "F32", "shape": [2, 3], "data_offsets": [0, 24]},
              "b": {"dtype": "I64", "shape": [3], "data_offsets": [24, 48]}, "__metadata__": {"format": "pt"}}
    raw = json.dumps(header).encode()
    (tmp_path / "t.safetensors").write_bytes(struct.pack("<Q", len(raw)) + raw + a.tobytes() + b.tobytes())
    got = clap.read_safetensors(tmp_path / "t.safetensors")
    assert np.array_equal(got["a"], a) and np.array_equal(got["b"], b)


def test_a_missing_or_unlisted_model_folder_is_unavailable_not_loaded(tmp_path, monkeypatch):
    monkeypatch.setenv("DJAI_CLAP_DIR", str(tmp_path / "none"))
    clap.reset()
    ok, why = clap.available()
    assert not ok and "not installed" in why
    ok, why = semantic.available()
    assert not ok
    (tmp_path / "none").mkdir()
    (tmp_path / "none" / "manifest.json").write_text(json.dumps({"licence": "cc-by-nc-4.0", "commercial_use": False, "assets": {}}))
    clap.reset()
    ok, why = clap.available()
    assert not ok and "manifest" in why
    with pytest.raises(models.BackendUnavailable):
        models.backend("clap")
    clap.reset()


def test_without_the_model_every_new_field_is_named_unavailable(monkeypatch, tmp_path):
    monkeypatch.setenv("DJAI_CLAP_DIR", str(tmp_path / "none"))
    clap.reset()
    d = describe.describe((sine(sec=4), SR), tags=False, events=False, energy=False)
    assert "sounds_like" not in d and any(u["field"] == "sounds_like" for u in d["unavailable"])
    m = match.match((sine(sec=4), SR), "a sine wave")
    assert m["available"] is False and m["unavailable"] and "not available" in m["summary"].lower()
    mo = moments.find_moments((sine(sec=4), SR), "a click")
    assert mo["available"] is False and mo["segments"] == []
    f = find.find("a tone", [(sine(sec=4), SR)])
    assert f["available"] is False
    r = realness.realness((sine(sec=6), SR))
    assert r["verdict"] == "reads as code-made" and r["unavailable"]
    clap.reset()


# ------------------------------------------------------------------------------------------- calibration maths
def test_z_scores_have_zero_mean_and_unit_spread_over_the_vocabulary(toy):
    be, cal = toy
    a = be.embed_audio([load_clip((sine(), SR)), load_clip((noise(), SR))])
    z = calib.raw_scores(a, cal)["z"]
    assert np.allclose(z.mean(axis=1), 0, atol=1e-9) and np.allclose(z.std(axis=1), 1, atol=1e-6)
    s = calib.raw_scores(a, cal)["s"]
    assert np.allclose(s, a @ cal.desc.T - cal.bias)


def test_calibration_round_trips_through_json(toy):
    _, cal = toy
    back = calib.Calibration.from_json(json.loads(json.dumps(cal.to_json())))
    assert np.allclose(back.desc, cal.desc, atol=2e-3) and np.allclose(back.bias, cal.bias, atol=1e-4)
    assert back.thresholds == cal.thresholds and back.vocab_sha == cal.vocab_sha


def test_a_calibration_for_another_vocabulary_or_model_is_refused(tmp_path, toy):
    _, cal = toy
    d = cal.to_json()
    d["vocab_hash"] = "0" * 16
    (tmp_path / "c.json").write_text(json.dumps(d))
    assert calib.load(str(tmp_path / "c.json")) is None
    assert calib.usable("abc", cal)[0] is False and calib.usable(None, cal)[0] is True


def test_verdict_bands_and_precision_tables():
    th = {"strong": 3.0, "plausible": 2.5, "weak": 2.0}
    assert [calib.verdict(z, calib.Calibration(np.zeros((1, 1)), np.zeros(1), np.zeros((1, 1)), th, "", ""))
            for z in (3.4, 2.6, 2.1, 1.0)] == ["strong", "plausible", "weak", "no match"]
    rng = np.random.default_rng(0)
    z = np.concatenate([rng.normal(4, 0.5, 60), rng.normal(0, 1, 2000)])
    truth = np.concatenate([np.ones(60, bool), np.zeros(2000, bool)])
    t = calib.lr_table(z, truth, th)
    assert t["strong"]["precision_at_3pct"] > 0.95 and t["strong"]["recall_at_or_above"] > 0.9
    ch = calib.choose_thresholds(z, truth)
    assert ch["strong"] >= ch["plausible"] >= ch["weak"] >= 1.0


def test_typicality_flags_an_outlier_and_needs_three_references():
    rng = np.random.default_rng(1)
    centre = rng.standard_normal(32)
    refs = centre + 0.3 * rng.standard_normal((30, 32))
    refs /= np.linalg.norm(refs, axis=1, keepdims=True)
    inside = _unit(centre + 0.3 * rng.standard_normal(32))
    outside = _unit(rng.standard_normal(32))
    assert calib.typicality(inside, refs)["z"] > -2 > calib.typicality(outside, refs)["z"]
    assert calib.typicality(outside, refs)["reading"].startswith("an outlier")
    assert calib.typicality(inside, refs[:2])["available"] is False


def test_top1_and_pairs_use_the_clips_own_domain(toy):
    be, cal = toy
    rows = [{"domain": "basic", "truth": "sine_tone"}, {"domain": "basic", "truth": "white_noise"},
            {"domain": "basic", "truth": "clicks"}]
    A = be.embed_audio([load_clip((sine(), SR)), load_clip((noise(), SR)), load_clip((clicks(), SR))])
    t = calib.top1(rows, A, cal, calib.DOMAINS)
    assert t["basic"]["strict"] == 1.0
    p = calib.pairs(rows, A, cal, calib.DOMAINS)
    assert len(p["z"]) == 3 * len(calib.DOMAINS["basic"]) and p["strict"].sum() == 3


# ------------------------------------------------------------------------------------------- semantic ops
def test_describe_reads_plain_signals_in_words(toy):
    d = describe.describe((sine(sec=6), SR), tags=False, events=False, energy=False)
    sl = d["sounds_like"]
    assert sl["top"][0]["key"] == "sine_tone" and sl["top"][0]["verdict"] != "no match"
    assert "Reads as" in d["summary"] and "pure sine wave tone" in d["summary"]
    d2 = describe.describe((noise(), SR), tags=False, events=False, energy=False)
    assert d2["sounds_like"]["top"][0]["key"] == "white_noise"
    short = describe.describe((sine(sec=1.0), SR), tags=False, events=False, energy=False)
    assert short["shape"]["pitch_hz"] == pytest.approx(440.0, abs=8.0) and "short" in short["summary"].lower()


def test_describe_guards_near_silence(toy):
    d = describe.describe((np.zeros(SR * 3, np.float32) + 1e-6, SR), tags=False, events=False, energy=False)
    assert "sounds_like" not in d and any("near-silent" in u["why"] for u in d["unavailable"])


def test_match_gives_z_verdict_rank_and_a_forced_choice(toy):
    m = match.match((sine(sec=6), SR), ["a pure sine tone", "white noise hiss"], alts=None)
    first = m["results"][0]
    assert first["query"] == "a pure sine tone" and first["z"] > m["results"][1]["z"]
    assert first["rank_in_vocab"] <= 5 and first["p_vs_alts"] > 0.5 and abs(sum(x["p_vs_alts"] for x in m["results"]) - 1) < 0.01
    forced = match.match((sine(sec=6), SR), "a pure sine tone", alts=["white noise hiss", "a train of clicks"])
    assert forced["results"][0]["p_vs_alts"] > 0.5 and len(forced["results"][0]["alts"]) == 2
    assert "Forced choice against your alternatives" in forced["summary"] and "reads most like" in forced["summary"]
    with pytest.raises(ValueError):
        match.match((sine(), SR), "")
    with pytest.raises(ValueError):
        match.match((sine(), SR), "x" * 400)


def test_rank_sorts_clips_flags_silence_and_skips_unreadable(toy):
    clips = [(noise(), SR), (sine(), SR), (np.zeros(SR * 3, np.float32), SR), "no-such-file.wav"]
    res = match.rank(clips, "a pure sine tone")
    assert res["results"][0]["index"] == 1 and res["results"][0]["z"] > res["results"][1]["z"]
    assert res["results"][-1]["near_silent"] is True and res["skipped"][0]["index"] == 3
    assert "Skipped 1 unreadable" in res["summary"]


def test_find_uses_the_calibrated_route_when_the_model_is_there(toy):
    res = find.find("a pure sine tone", [(noise(), SR), (sine(), SR)])
    assert res["route"] == "clap-calibrated" and res["kind"] == "find" and res["results"][0]["index"] == 1


def test_ab_says_which_is_closer_and_how_b_differs(toy):
    refs = [(sine(300), SR), (sine(350), SR), (sine(400), SR)]
    res = match.ab((sine(sec=5, amp=0.4), SR), (noise(sec=5), SR), query="a pure sine tone", refs=refs)
    assert res["query"]["closer"] == "A" and res["refs"]["closer"] == "A" and "cosine" in " ".join(res["summary"].split())
    quiet = match.ab((sine(sec=5, amp=0.5), SR), (sine(sec=5, amp=0.05), SR))
    assert any("quieter" in d["words"] and d["words"].startswith("B") for d in quiet["differences"])
    assert quiet["summary"].startswith("A = A, B = B.")


def test_compare_adds_clap_similarity_typicality_and_readings(toy):
    refs = [(sine(f, sec=5), SR) for f in (300, 330, 360, 400, 440)]
    inside = compare.compare((sine(380, sec=5), SR), refs, tags=False)
    outside = compare.compare((noise(sec=5), SR), refs, tags=False)
    assert inside["clap"]["typicality"]["z"] > outside["clap"]["typicality"]["z"]
    assert outside["clap"]["typicality"]["reading"].startswith("an outlier")
    assert all("clap_cosine" in x for x in inside["per_reference"])
    assert outside["clap"]["ours_reads_as"][0]["description"] != outside["clap"]["references_read_as"][0]["description"]
    assert "CLAP typicality" in outside["summary"]
    trimmed = compare.compare((noise(sec=8), SR), refs, tags=False, words=False, start=1.0, end=4.0)
    assert trimmed["clip"]["duration_s"] == pytest.approx(3.0, abs=0.05)


# ------------------------------------------------------------------------------------------- moments
def _three_hits():
    sr = 48000
    t = np.arange(int(sr * 0.5)) / sr
    x = np.zeros(sr * 6)
    for s in (0.5, 2.0, 4.0):
        x[int(s * sr):int(s * sr) + len(t)] += np.sin(2 * np.pi * 200 * t) * np.exp(-t / 0.05) * 0.8
    return x.astype(np.float32), sr


def test_strokes_snapping_and_cut_flags_sit_on_the_sound():
    x, sr = _three_hits()
    env = events.env_db(x.astype(np.float64), sr, moments.FRAME)
    floor = float(np.percentile(env, 10))
    strokes = [c for c in moments.stroke_candidates(np.array([0.5, 2.0, 4.0]), env, floor, 6.0) if c[2] == "stroke"]
    assert len(strokes) == 3 and all(abs(s[0] - o) < 0.02 for s, o in zip(strokes, (0.5, 2.0, 4.0)))
    assert all(s[1] - s[0] < 0.5 for s in strokes)
    a, b = moments.snap_window(env, floor, 1.2, 3.0, 0.0, 6.0)
    assert 1.9 <= a <= 2.02 and 2.1 <= b <= 2.8                       # the window shrinks onto the hit at 2.0 s
    assert moments._head_db(env, 2.05, 2.4) > moments.CUT_DB          # a trim starting inside the hit is flagged
    assert moments._tail_db(env, 1.9, 2.05) > moments.CUT_DB
    assert moments.multi_sound(env, floor, 0.4, 4.6) and not moments.multi_sound(env, floor, 1.9, 2.5)


def test_find_moments_returns_non_overlapping_trims(toy):
    x, sr = _three_hits()
    res = moments.find_moments((x, sr), "a short click hit", top=3)
    assert res["available"] and res["segments"]
    segs = sorted(res["segments"], key=lambda s: s["start"])
    assert all(a["end"] <= b["start"] + 1e-6 for a, b in zip(segs, segs[1:]))
    assert all(0 <= s["start"] < s["end"] <= 6.01 for s in segs) and "Best moments" in res["summary"]
    assert res["query_kind"] in ("event", "texture", "either")
    with pytest.raises(ValueError):
        moments.find_moments((x, sr), "  ")
    again = moments.find_moments((x, sr), "a short click hit", top=3)
    assert [s["start"] for s in again["segments"]] == [s["start"] for s in res["segments"]]


def test_window_candidates_cover_the_range_with_a_cap():
    w = moments.window_candidates(60.0)
    assert w[0][0] == 0.0 and w[-1][1] == pytest.approx(60.0) and len(w) <= moments.MAX_WINDOWS + 1
    assert moments.window_candidates(0.8) == [(0.0, 0.8)]


# ------------------------------------------------------------------------------------------- events, sections, cuts
def test_onsets_are_refined_to_the_attack_without_drift():
    x = clicks(sec=20.0)
    truth = np.array([0.3 + 0.5 * k for k in range(int((20 - 0.3) / 0.5))])
    got = events.detect_onsets(load_clip((x, SR)))
    err = [(got[np.argmin(np.abs(got - t))] - t) * 1000 for t in truth if np.abs(got - t).min() < 0.05]
    assert len(err) >= len(truth) - 1 and np.median(np.abs(err)) < 8.0 and max(np.abs(err)) < 15.0


def test_event_description_has_rise_band_and_level():
    res = events.describe_events(load_clip((clicks(sec=8.0), SR)), tags=False)
    ev = res["events"]
    assert len(ev) >= 12 and all(e["rise_db"] > 15 for e in ev) and "event tags" in res["unavailable"][0]["field"]
    bands = [e["band"] for e in ev]
    assert max(set(bands), key=bands.count) == "mid"


def test_events_are_tagged_with_the_event_vocabulary(toy):
    res = events.describe_events(load_clip((clicks(sec=8.0), SR)), tags=True)
    tagged = [e for e in res["events"] if e.get("tag")]
    assert tagged and all(e["tag"]["key"] in events.EVENT_KEYS for e in tagged) and res["unavailable"] == []


def test_sections_find_the_change_of_sound():
    rng = np.random.default_rng(0)
    noisy = (0.2 * rng.standard_normal(SR * 30)).astype(np.float32)
    tonal = (sine(330.0, 30.0, 0.3) + sine(660.0, 30.0, 0.15)).astype(np.float32)
    res = events.sections(load_clip((np.concatenate([noisy, tonal, noisy]), SR)), use_clap=False)
    assert any(abs(b["t"] - 30.0) < 6.0 for b in res["boundaries"]) and any(abs(b["t"] - 60.0) < 6.0 for b in res["boundaries"])
    assert len(res["sections"]) >= 3 and abs(sum(s["length_s"] for s in res["sections"]) - 90.0) < 0.5
    short = events.sections(load_clip((noise(sec=10), SR)))
    assert short["sections"] == [] and short["unavailable"]


def test_cut_alignment_reports_early_and_late_milliseconds():
    res = events.cut_alignment(np.array([1.02, 2.47, 5.0]), [1.0, 2.5, 3.5])
    assert res["cues"][0]["offset_ms"] == pytest.approx(20.0) and res["cues"][1]["offset_ms"] == pytest.approx(-30.0, abs=1e-6)
    assert res["cues"][2]["offset_ms"] is None and res["within_one_frame"] == 2 and res["median_offset_ms"] == pytest.approx(-5.0)


def test_timeline_detail_adds_events_sections_loudness_and_cues(toy):
    x = np.concatenate([clicks(sec=30.0), noise(sec=30.0, amp=0.1), clicks(sec=30.0)])
    t = timeline.timeline((x, SR), per="seconds", window_s=4.0, tags=False, detail=True, cuts=[0.3, 0.8, 45.0])
    assert t["sound_events"] and t["sections"] and len(t["loudness_curve"]["short_term_lufs"]) >= 80
    assert t["cut_alignment"]["within_one_frame"] >= 2 and "sound events found" in t["summary"]
    assert any(k.startswith("detail.") for k in t["methods"])
    plain = timeline.timeline((x[:SR * 20], SR), per="seconds", window_s=4.0, tags=False)
    assert "sound_events" not in plain


# ------------------------------------------------------------------------------------------- realness fusion
@pytest.mark.slow
def test_the_clap_head_is_fused_with_the_measurement_head(toy, monkeypatch):
    be, _ = toy
    rng = np.random.default_rng(0)
    w = {"model_sha256": "", "mean": [0.0] * DIM, "coef": rng.standard_normal(DIM).tolist(), "intercept": 0.0,
         "fusion": {"w_clap": 0.7, "w_measure": 0.3, "intercept": -0.2}, "report": {"heldout_fused": {"auc_windows": 0.9}}}
    monkeypatch.setattr(realclap, "load", lambda: w)
    res = realness.realness((noise(sec=8), SR))
    assert "clap" in res and res["measurement_only"] and res["clap"]["heldout"]["auc_windows"] == 0.9
    z = 0.7 * res["clap"]["clap_z"] + 0.3 * res["score"] - 0.2
    assert res["clap"]["fused_z"] == pytest.approx(z, abs=0.05) and "fused index" in res["summary"]
    plain = realness.realness((noise(sec=8), SR), words=False)
    assert "clap" not in plain


def test_the_realness_head_is_fitted_leave_one_group_out(tmp_path):
    rng = np.random.default_rng(0)
    d = 24
    good = rng.standard_normal((40, d)) * 0.5 + 1.0
    bad = rng.standard_normal((40, d)) * 0.5 - 1.0
    rows, A = [], {}
    for i in range(80):
        lab = "good" if i < 40 else "bad"
        rid = f"{lab}{i}"
        rows.append({"id": rid, "recipe": "file", "label": lab, "group": f"g{i // 4}", "path": f"/x/{i // 4}", "span": [0, 10]})
        A[rid] = (good if i < 40 else bad)[i % 40]
    rep = realclap.fit(rows, A, tmp_path, None, "sha")
    assert rep["heldout_clap_head"]["auc_windows"] > 0.95 and rep["groups"] == 20
    saved = json.loads((tmp_path / "realness_clap.json").read_text())
    assert len(saved["coef"]) == d and saved["model_sha256"] == "sha"
    z = realclap.head_z(np.vstack([good[:3], bad[:3]]), saved)
    assert z[:3].max() < z[3:].min()


# ------------------------------------------------------------------------------------------- calibfit corpus
def test_the_held_out_split_is_fixed_before_fitting():
    assert calibfit.HELD_SONGS == {f"song{n:02d}" for n in (3, 6, 9, 12, 15, 18, 21, 24, 27, 30)}
    assert calibfit._split("song06") == "held" and calibfit._split("song07") == "cal"
    assert set(calibfit.KIT_KEYS.values()) <= set(vocab.KEYS)
    assert set(calib.DOMAINS["probe"]) <= set(vocab.KEYS) and all(k in vocab.VALIDATED_KEYS for k in calib.DOMAINS["kit"])


# ------------------------------------------------------------------------------------------- api, cli, parity
def test_the_new_ops_go_through_the_single_entry_point(toy):
    arr = {"array": sine(sec=5).tolist(), "rate": SR}
    r = api.handle("match", {"audio": arr, "query": "a pure sine tone"})
    assert next(iter(r)) == "summary" and r["results"][0]["verdict"] != "no match"
    r = api.handle("rank", {"clips": [arr, {"array": noise(sec=5).tolist(), "rate": SR}], "query": "a pure sine tone"})
    assert r["results"][0]["index"] == 0
    r = api.handle("ab", {"a": arr, "b": {"array": noise(sec=5).tolist(), "rate": SR}, "query": "a pure sine tone"})
    assert r["query"]["closer"] == "A"
    x, sr = _three_hits()
    r = api.handle("find", {"text": "a click", "audio": {"array": x.tolist(), "rate": sr}, "top": 2})
    assert r["route"] == "clap-moments" and r["segments"]
    r = api.handle("find", {"text": "a pure sine tone", "clips": [arr]})
    assert r["route"] == "clap-calibrated"
    assert api.handle("match", {"audio": arr, "query": "a", "bogus": 1})["error"]["code"] == "unknown_parameter"
    assert api.handle("ab", {"a": arr})["error"]["code"] == "bad_audio"


def test_the_cli_exposes_the_new_ops(toy, tmp_path, capsys):
    import soundfile as sf
    sf.write(str(tmp_path / "s.wav"), sine(sec=5), SR)
    sf.write(str(tmp_path / "n.wav"), noise(sec=5), SR)
    assert cli.main(["match", str(tmp_path / "s.wav"), "a pure sine tone", "--text"]) == 0
    assert "sine" in capsys.readouterr().out
    assert cli.main(["rank", "a pure sine tone", str(tmp_path / "n.wav"), str(tmp_path / "s.wav"), "--compact"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["results"][0]["name"] == "clip2" and "s.wav" not in json.dumps(out)
    assert cli.main(["ab", str(tmp_path / "s.wav"), str(tmp_path / "n.wav"), "--both"]) == 0
    printed = capsys.readouterr().out
    assert printed.startswith("A = A, B = B.") and '"kind": "ab"' in printed
    assert cli.main(["find", "a click", "--in", str(tmp_path / "s.wav"), "--compact"]) == 0
    assert json.loads(capsys.readouterr().out)["route"] == "clap-moments"


@pytest.mark.slow
def test_every_parity_row_points_at_code_that_exists_and_its_checks_pass():
    res = parity.run()
    assert res["address_errors"] == [], res["address_errors"]
    assert res["check_failures"] == [], {k: v for k, v in res["checks"].items() if not v.get("ok")}
    assert res["passed"] is True
    ids = [x["id"] for x in res["rows"]]
    assert len(ids) == len(set(ids)) and len(ids) >= 80
    cb, ca = res["counts_before"], res["counts_after"]
    assert sum(cb.values()) == sum(ca.values()) == len(ids)
    assert ca["equal"] > cb["equal"] and ca["missing"] < cb["missing"]
    assert all(x["after"] in ("equal", "weaker", "missing", "out of scope") for x in res["rows"])
    assert res["summary"].startswith("Parity gate:") and "Still weaker or missing" in res["summary"]
    assert res["checks"]["loudness"]["ok"] and res["checks"]["onsets"]["median_abs_error_ms"] < 8.0
    assert api.handle("parity", {})["passed"] is True


def test_doctor_names_what_is_usable_here(monkeypatch, tmp_path):
    monkeypatch.setenv("DJAI_CLAP_DIR", str(tmp_path / "none"))
    clap.reset()
    d = parity.doctor()
    assert d["components"]["clap_weights"]["ok"] is False and "clap_weights" not in d["usable"]
    assert d["summary"].startswith("Usable here:")
    clap.reset()


def test_corpus_ids_are_unique_even_when_renders_share_a_group_and_spans(tmp_path):
    items = [{"path": f"/x/{n}.wav", "label": "bad", "group": "scratch-pair1", "kind": "scratch", "duration": 30.0,
              "windows": "hop10", "verdict": ""} for n in ("a", "b")]
    items.append({"path": "/x/song03.mp3", "label": "good", "group": "song03", "kind": "song", "duration": 60.0,
                  "windows": "even6", "verdict": ""})
    (tmp_path / "m.json").write_text(json.dumps({"items": items}))
    kit = {"roles": {"kick": [{"name": "bd_fat", "file": "kick/bd_fat.wav"}],
                     "kick.boom_bap": [{"name": "bd_fat", "file": "kick/bd_fat.wav"}]}}
    (tmp_path / "kit.json").write_text(json.dumps(kit))
    corpus = calibfit.build_corpus(tmp_path / "m.json", tmp_path / "kit.json")
    ids = [c["id"] for c in corpus]
    assert len(ids) == len(set(ids))
    assert {c["split"] for c in corpus if c["group"] == "song03" and c["recipe"] == "file"} == {"held"}
    assert {c["split"] for c in corpus if c["kind"] == "scratch"} == {"render"}
    probes_held = [c for c in corpus if c["recipe"] == "probe"]
    assert probes_held and {c["split"] for c in probes_held} == {"held"} and any(c["probe"] == "plain" for c in probes_held)


def test_one_shot_descriptions_are_hints_on_long_clips_and_readings_on_short_ones(toy):
    _, cal = toy
    kick = cal.desc[vocab.KEYS.index("kick")]
    short = semantic.tags(kick, 5, one_shot=True)
    long = semantic.tags(kick, 5, one_shot=False)
    assert short["top"][0]["key"] == "kick"
    assert all(t["key"] != "kick" for t in long["top"]) and any(t["key"] == "kick" for t in long["hints"])
    assert "kick" in vocab.ONE_SHOT_KEYS and "scratching" not in vocab.ONE_SHOT_KEYS


def test_a_fitted_validated_list_overrides_the_static_one(toy):
    _, cal = toy
    assert semantic.validated("kick", cal) and not semantic.validated("hip_hop", cal)
    cal.meta["validated_keys"] = ["sine_tone"]
    assert not semantic.validated("kick", cal) and semantic.validated("sine_tone", cal)
    row = semantic.tags(cal.desc[vocab.KEYS.index("kick")], 3)["closest_any"][0]
    assert row["tested"] is True and row["validated"] is False
