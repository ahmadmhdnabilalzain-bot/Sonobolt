"""Synthetic checks of the sound library (djai.lean.sounds).

Generated WAVs in a temp dir stand in for downloaded packs. These establish
software behaviour (format, trimming, levels, classification rules, manifest
integrity, deterministic lookup), not how any sample sounds.
"""
import json

import numpy as np
import pytest
import soundfile as sf

from djai.lean import sounds as S

SR_IN = 48000


def _tone_sweep(sr, dur, f0, f1, tau):
    t = np.arange(int(dur * sr)) / sr
    f = f1 + (f0 - f1) * np.exp(-t / 0.03)
    return np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t / tau)


def _noise(sr, dur, tau, hp=True, seed=0):
    rng = np.random.default_rng(seed)
    n = int(dur * sr)
    x = rng.standard_normal(n)
    if hp:
        x = np.diff(np.concatenate(([0.0], x)))           # crude high-pass: brighter
    return x * np.exp(-np.arange(n) / sr / tau)


def _write(path, x, sr=SR_IN, lead_s=0.2, gain=0.3):
    path.parent.mkdir(parents=True, exist_ok=True)
    x = np.concatenate([np.zeros(int(lead_s * sr)), gain * x / np.abs(x).max()])
    sf.write(str(path), np.stack([x, 0.9 * x], axis=1), sr, subtype="PCM_16")


@pytest.fixture()
def raw(tmp_path):
    r = tmp_path / "raw"
    src = r / "testpack"
    src.mkdir(parents=True)
    (src / "SOURCE.json").write_text(json.dumps({"license": "CC-BY-4.0", "attribution": "Test Pack by A. Person",
                                                 "name": "test pack"}))
    _write(src / "Kicks" / "kick_house_01.wav", _tone_sweep(SR_IN, 0.5, 200, 50, 0.15))
    _write(src / "Hats" / "closed_hat_1.wav", _noise(SR_IN, 0.2, 0.03, seed=1))
    _write(src / "Hats" / "open_hat_1.wav", _noise(SR_IN, 1.0, 0.3, seed=2))
    _write(src / "Perc" / "conga_slap.wav", _tone_sweep(SR_IN, 0.4, 400, 300, 0.08))
    _write(src / "Perc" / "djembe_tone.wav", _tone_sweep(SR_IN, 0.4, 300, 220, 0.1))
    _write(src / "Clap" / "clap_a.wav", _noise(SR_IN, 0.3, 0.05, hp=False, seed=3))
    _write(src / "Cymbals" / "crash_big.wav", _noise(SR_IN, 3.0, 1.0, seed=4))
    _write(src / "misc" / "thing_42.wav", _tone_sweep(SR_IN, 0.3, 900, 800, 0.05))
    bad = r / "nc-pack"
    bad.mkdir()
    (bad / "SOURCE.json").write_text(json.dumps({"license": "CC-BY-NC-4.0"}))
    _write(bad / "kick_nc.wav", _tone_sweep(SR_IN, 0.5, 200, 50, 0.15))
    unknown = r / "no-licence"
    unknown.mkdir()
    _write(unknown / "kick_x.wav", _tone_sweep(SR_IN, 0.5, 200, 50, 0.15))
    return r


def test_build_normalizes_classifies_and_records_licence(raw, tmp_path):
    lib = tmp_path / "lib"
    entries = S.build(raw, lib, log=lambda *_: None)
    by_origin = {e.origin: e for e in entries if not e.derived_from}
    assert by_origin["Kicks/kick_house_01.wav"].category == "kick"
    assert by_origin["Hats/closed_hat_1.wav"].category == "hat_closed"
    assert by_origin["Hats/open_hat_1.wav"].category == "hat_open"
    assert by_origin["Perc/conga_slap.wav"].category == "perc_conga"
    assert by_origin["Perc/djembe_tone.wav"].category == "perc_other"
    assert "afro_house" in by_origin["Perc/djembe_tone.wav"].genres
    assert by_origin["Clap/clap_a.wav"].category == "clap"
    assert by_origin["Cymbals/crash_big.wav"].category == "cymbal_crash"
    # refused: non-commercial licence and a folder without any licence record
    assert {e.source for e in entries} == {"testpack"}
    for e in entries:
        assert e.license == "CC-BY-4.0" and e.attribution == "Test Pack by A. Person"
        info = sf.info(str(lib / e.path))
        assert info.samplerate == S.SAMPLE_RATE and info.subtype == "PCM_24"
        x, _ = sf.read(str(lib / e.path), always_2d=True)
        assert 20 * np.log10(np.abs(x).max()) == pytest.approx(S.PEAK_DBFS, abs=0.02)
        assert e.sha256 == S.sha256_file(lib / e.path)
    x, _ = sf.read(str(lib / by_origin["Kicks/kick_house_01.wav"].path), always_2d=True)
    assert np.argmax(np.abs(x).max(axis=1) > 0.01) < 0.005 * S.SAMPLE_RATE   # 0.2 s lead trimmed
    assert by_origin["Kicks/kick_house_01.wav"].channels == 2
    # unknown name -> feature class, logged as uncertain
    mystery = by_origin["misc/thing_42.wav"]
    assert mystery.uncertain and mystery.method == "features"
    log = [json.loads(line) for line in (lib / S.UNCERTAIN).read_text().splitlines()]
    assert any(u["origin"].endswith("thing_42.wav") for u in log)
    # derived: reversed crash and a sequenced roll keep the parent's licence
    rev = [e for e in entries if e.category == "reverse"]
    assert rev and rev[0].derived_from.startswith("cymbal_crash/") and rev[0].t_centroid > 0.5
    rolls = [e for e in entries if e.category == "roll_fill"]
    assert rolls and all(e.bpm == 124.0 and e.beats == 4.0 for e in rolls)
    assert rolls[0].duration_s == pytest.approx(4 * 60 / 124, abs=0.002)
    # manifest round trip
    lib_idx = S.SoundLibrary(lib)
    assert len(lib_idx) == len(entries) and lib_idx.verify() == []
    assert lib_idx.meta["sources"]["testpack"]["license"] == "CC-BY-4.0"
    assert lib_idx.counts()["kick"] == 1


def test_verify_detects_tampering_and_missing(raw, tmp_path):
    lib = tmp_path / "lib"
    S.build(raw, lib, derive=False, log=lambda *_: None)
    idx = S.SoundLibrary(lib)
    kick = idx.find("kick")
    sf.write(str(idx.path(kick)), np.zeros((100, 2)), S.SAMPLE_RATE, subtype="PCM_24")
    idx.path(idx.find("clap")).unlink()
    probs = idx.verify()
    assert any("sha256 mismatch" in p and kick.path in p for p in probs)
    assert any(p.startswith("missing:") for p in probs)


def _fake_lib(root):
    entries = []
    for i in range(12):
        genres = ["afro_house"] if i < 3 else (["any"] if i < 9 else ["hip_hop"])
        entries.append(S.SoundEntry(path=f"clap/c{i:02d}.wav", category="clap", name=f"c{i:02d}",
                                    source="t", license="CC0-1.0", centroid_hz=500.0 * 1.3 ** i,
                                    genres=genres, tags=["snap"] if i == 5 else []))
    entries.append(S.SoundEntry(path="kick/k.wav", category="kick", name="k", source="t", license="CC0-1.0",
                                centroid_hz=200.0))
    S.write_manifest(root / S.MANIFEST, entries, {"t": {"license": "CC0-1.0"}})
    return S.SoundLibrary(root)


def test_find_is_deterministic_and_respects_genre_tags_brightness(tmp_path):
    lib = _fake_lib(tmp_path)
    a = lib.find("clap", seed=4)
    assert a == lib.find("clap", seed=4)
    assert len({lib.find("clap", seed=s).path for s in range(40)}) > 5
    assert all("afro_house" in lib.find("clap", genre="afro_house", seed=s).genres for s in range(20))
    # no reggaeton claps: genre-neutral ones first
    assert all(lib.find("clap", genre="reggaeton", seed=s).genres == ["any"] for s in range(20))
    with pytest.raises(LookupError):
        lib.find("clap", genre="reggaeton", strict=True)
    assert lib.find("clap", tags=["snap"]).name == "c05"
    cents = sorted(e.centroid_hz for e in lib.entries_for("clap"))
    dark = {lib.find("clap", brightness=0.0, seed=s).centroid_hz for s in range(30)}
    bright = {lib.find("clap", brightness=1.0, seed=s).centroid_hz for s in range(30)}
    assert max(dark) <= cents[3] and min(bright) >= cents[-4]
    hz = {lib.find("clap", brightness=2000.0, seed=s).centroid_hz for s in range(30)}
    assert all(abs(np.log(c / 2000.0)) < np.log(1.3) * 2.6 for c in hz)
    with pytest.raises(KeyError):
        lib.find("cowbell")
    with pytest.raises(LookupError):
        lib.find("riser")


def test_scan_without_manifest_and_load_is_stereo(tmp_path):
    (tmp_path / "kick").mkdir()
    x = _tone_sweep(S.SAMPLE_RATE, 0.4, 200, 50, 0.1)
    sf.write(str(tmp_path / "kick" / "a.wav"), 0.5 * x, 22050)
    lib = S.SoundLibrary(tmp_path)
    e = lib.find("kick")
    assert e.source == "unknown" and e.method == "scan" and e.sha256
    y = lib.load(e)
    assert y.dtype == np.float32 and y.shape[1] == 2
    assert y.shape[0] == pytest.approx(len(x) * 2, abs=2)          # resampled 22.05 -> 44.1 kHz
    out = lib.write_manifest()
    assert S.read_manifest(out)[0][0].path == "kick/a.wav"


@pytest.mark.parametrize("source,rel,cat", [
    ("vcsl", "Membranophones/Struck Membranophones/Conga/Conga_HitN_v1_rr1.wav", "perc_conga"),
    ("vcsl", "Membranophones/Struck Membranophones/Snare Drum, Modern 1/Snare2_rollSN_v1.wav", "roll_fill"),
    ("vcsl", "Membranophones/Struck Membranophones/Snare Drum, Modern 1/Snare2_HitNS_v2_rr1_mid.wav", "tom"),
    ("vcsl", "Idiophones/Struck Idiophones/Suspended Cymbal 1/susCymb1_cresc_4s.wav", "riser"),
    ("vcsl", "Idiophones/Struck Idiophones/Suspended Cymbal 1/susCymb1_bow_7.wav", None),
    ("sonic-pi", "etc/samples/bd_haus.flac", "kick"),
    ("sonic-pi", "etc/samples/vinyl_scratch.flac", "vinyl_scratch"),
    ("sonic-pi", "etc/samples/hat_snap.flac", "hat?"),
    ("karoryfer-swirly-drums", "Samples/djembe/djembe_vl10_rr1.wav", "perc_other"),
    ("karoryfer-swirly-drums", "Samples/hbongo/hbongo_vl1_rr1.wav", "perc_bongo"),
    ("karoryfer-swirly-drums", "Samples/mech_noises/x.wav", None),
    ("karoryfer-gogodze-phu-vol-ii", "Samples/oh_mic/ks_vl3_rr1.wav", "kick"),
    ("karoryfer-big-rusty-drums", "Samples/hihat_14/ho/oh/ht_ho_vl1_rr1.flac", "hat_open"),
    ("djai-synth", "downlifter/down_white_bp_124bpm_4b.wav", "downlifter"),
    ("other", "Shakers/Shaker 3.wav", "shaker"),
    ("other", "zzz.wav", "?"),
])
def test_classify_path_rules(source, rel, cat):
    assert S.classify_path(source, rel)[0] == cat


def test_select_subset_keeps_loud_and_two_softer_layers():
    paths = [f"Samples/snare/sn_vl{v}_rr{r}.wav" for v in range(1, 11) for r in range(1, 5)]
    paths += ["Samples/wet/snare/sn_vl1_rr1.wav", "GUI/knob.png"]
    sel = S.select_subset(paths, r"^Samples/[^/]+/[^/]+$", r"_rr4")
    assert "Samples/snare/sn_vl10_rr1.wav" in sel and "Samples/snare/sn_vl10_rr2.wav" in sel
    assert len(sel) == 4 and all("wet" not in p and p.endswith(".wav") for p in sel)


def test_trim_and_cut_at_peak():
    sr = S.SAMPLE_RATE
    hit = np.concatenate([np.zeros(sr // 2), _noise(sr, 0.5, 0.05), np.zeros(sr)])
    y = S.trim_silence(np.stack([hit, hit], 1), sr)
    assert len(y) < 0.6 * sr and abs(y[-1]).max() < 1e-9
    t = np.arange(2 * sr) / sr
    swell = np.concatenate([t[: sr] ** 2, np.exp(-(t[: sr]) * 3)]) * np.sin(2 * np.pi * 3000 * t)
    c = S.cut_at_peak(swell, sr)
    assert 0.95 * sr < len(c) < 1.2 * sr
    assert S.analyze(c, sr)["t_centroid"] > 0.6


def test_synthesize_writes_exact_tempo_synced_fx_and_build_keeps_length(tmp_path):
    raw = tmp_path / "raw"
    files = S.synthesize(raw / "djai-synth", seed=1, categories=("kick", "perc_other", "downlifter"))
    cats = {p.parent.name for p in files}
    assert cats == {"kick", "perc_other", "downlifter"}
    assert any("log_drum_amapiano" in p.name for p in files)
    lib = tmp_path / "lib"
    entries = S.build(raw, lib, derive=False, log=lambda *_: None)
    downs = [e for e in entries if e.category == "downlifter"]
    assert downs and all(e.bpm in (124.0, 100.0) for e in downs)
    for e in downs:
        frames = sf.info(str(lib / e.path)).frames
        assert frames == int(round(e.beats * 60.0 / e.bpm * S.SAMPLE_RATE))
    logs = [e for e in entries if "log_drum" in e.name]
    assert logs and all("amapiano" in e.genres for e in logs)
    assert all(e.license == "CC0-1.0" for e in entries)
    again = S.synthesize(tmp_path / "again", seed=1, categories=("kick",))
    a = sf.read(str(again[0]))[0]
    b = sf.read(str(raw / "djai-synth" / "kick" / again[0].name))[0]
    assert np.array_equal(a, b)                                  # deterministic per seed


@pytest.mark.parametrize("style", S.SCRATCH_STYLES)
def test_scratch_emulation_length_and_finite(style):
    x = _tone_sweep(S.SAMPLE_RATE, 0.5, 400, 300, 0.3)
    y = S.scratch(x, S.SAMPLE_RATE, style, beat_s=0.5)
    assert y.shape == (S.SAMPLE_RATE, 2) and np.isfinite(y).all() and np.abs(y).max() > 0
