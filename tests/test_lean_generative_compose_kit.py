"""Compose kit (verified CC0 one-shots), voice polish and the measured mix balance. Synthetic audio only; no network, no downloads."""
from __future__ import annotations

import json
import shutil

import numpy as np
import pytest
import soundfile as sf

from djai.lean.filehash import sha256_file
from djai.lean.generative.compose import Conditioning, Kit, KitError, compose, render
from djai.lean.generative.compose import balance, kit as kitmod, polish

RATE = 44100
URL = "https://github.com/example/cc0-pack/blob/0123abc/kick.wav"


def _entry(root, rel, y, **over):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(p), y, RATE, subtype="PCM_24")
    e = {"file": rel, "sha256": sha256_file(p), "license": "CC0-1.0", "source": "test", "source_url": URL, "name": p.stem}
    e.update(over)
    return e


def _tone(f, seconds=0.3):
    t = np.arange(int(seconds * RATE)) / RATE
    return 0.8 * np.sin(2 * np.pi * f * t) * np.exp(-t / 0.1)


def _kit(tmp_path, **over):
    roles = {"kick": [_entry(tmp_path, "kick/k.wav", _tone(777.0), **over)]}
    (tmp_path / "kit.json").write_text(json.dumps({"schema": kitmod.SCHEMA, "name": "t", "roles": roles}))
    return tmp_path


def test_a_verified_kit_loads_and_serves_peak_normalised_stereo(tmp_path):
    k = Kit.load(_kit(tmp_path))
    assert k.has("kick") and not k.has("snare") and k.roles() == ["kick"]
    y = k.hit("kick", "house", 0, RATE)
    assert y.shape[1] == 2 and abs(np.abs(y).max() - kitmod.PEAK) < 1e-6
    assert k.hit("snare", "house", 0, RATE) is None
    assert k.sounds()[0]["license"] == "CC0-1.0"


def test_a_style_role_wins_over_the_default(tmp_path):
    roles = {"kick": [_entry(tmp_path, "a.wav", _tone(100.0))], "kick.boom_bap": [_entry(tmp_path, "b.wav", _tone(900.0))]}
    (tmp_path / "kit.json").write_text(json.dumps({"schema": kitmod.SCHEMA, "name": "t", "roles": roles}))
    k = Kit.load(tmp_path)
    f = lambda y: np.fft.rfftfreq(len(y), 1 / RATE)[np.abs(np.fft.rfft(y[:, 0])).argmax()]    # noqa: E731
    assert abs(f(k.hit("kick", "boom_bap", 0, RATE)) - 900) < 10 and abs(f(k.hit("kick", "house", 0, RATE)) - 100) < 10


@pytest.mark.parametrize("over, word", [
    ({"license": "CC-BY-NC-4.0"}, "licence"),
    ({"license": ""}, "licence"),
    ({"source_url": "https://pixabay.com/sound-effects/x"}, "allowed host"),
    ({"source_url": "http://github.com/a/b"}, "allowed host"),
    ({"source_url": ""}, "allowed host"),
    ({"sha256": "0" * 64}, "SHA-256"),
    ({"sha256": "abc"}, "sha256"),
    ({"file": "../outside.wav"}, "inside"),
    ({"file": "/etc/passwd"}, "inside"),
])
def test_the_loader_refuses_an_unverified_file(tmp_path, over, word):
    _kit(tmp_path)
    m = json.loads((tmp_path / "kit.json").read_text())
    m["roles"]["kick"][0].update(over)
    (tmp_path / "kit.json").write_text(json.dumps(m))
    with pytest.raises(KitError, match=word):
        Kit.load(tmp_path)


def test_the_loader_refuses_a_missing_file_a_tampered_file_an_unknown_role_and_a_bad_schema(tmp_path):
    _kit(tmp_path)
    (tmp_path / "kick" / "k.wav").write_bytes((tmp_path / "kick" / "k.wav").read_bytes() + b"\0")
    with pytest.raises(KitError, match="SHA-256"):
        Kit.load(tmp_path)
    (tmp_path / "kick" / "k.wav").unlink()
    with pytest.raises(KitError, match="missing"):
        Kit.load(tmp_path)
    m = {"schema": kitmod.SCHEMA, "name": "t", "roles": {"theremin": [_entry(tmp_path, "t.wav", _tone(300.0))]}}
    (tmp_path / "kit.json").write_text(json.dumps(m))
    with pytest.raises(KitError, match="unknown role"):
        Kit.load(tmp_path)
    (tmp_path / "kit.json").write_text(json.dumps({"schema": "other/9", "roles": {}}))
    with pytest.raises(KitError, match="schema"):
        Kit.load(tmp_path)
    shutil.rmtree(tmp_path)
    with pytest.raises(KitError, match="no kit.json"):
        Kit.load(tmp_path)


def test_one_bad_file_refuses_the_whole_kit(tmp_path):
    roles = {"kick": [_entry(tmp_path, "a.wav", _tone(100.0))], "snare": [_entry(tmp_path, "b.wav", _tone(200.0), license="CC-BY-SA-4.0")]}
    (tmp_path / "kit.json").write_text(json.dumps({"schema": kitmod.SCHEMA, "name": "t", "roles": roles}))
    with pytest.raises(KitError, match="snare"):
        Kit.load(tmp_path)


@pytest.mark.slow
def test_the_renderer_uses_the_kit_for_roles_it_has_and_the_synth_for_the_rest(tmp_path):
    k = Kit.load(_kit(tmp_path))
    arr = compose(Conditioning(style="house", bars=4, energy=[0.7], seed=3, tracks=("drums",)))
    with_kit = render(arr, RATE, kit=k)
    plain = render(arr, RATE)
    kick = np.array([n.step for n in arr.track("drums") if n.voice == "kick"])
    assert len(kick) >= 8
    first = int(kick[0] * 60.0 / arr.bpm / 4 * RATE)
    seg = with_kit.stems["drums"][first:first + 8192].mean(axis=1)
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    f = np.fft.rfftfreq(len(seg), 1 / RATE)
    assert abs(f[spec.argmax()] - 777.0) < 40                                   # the recorded 777 Hz kick, not the synth's 50 Hz thump
    assert with_kit.meta["kit"]["sounds"][0]["sha256"] == k.sounds()[0]["sha256"]
    assert plain.meta["kit"] is None
    assert np.abs(with_kit.mix).max() > 0 and not np.allclose(with_kit.mix, plain.mix)
    assert np.array_equal(render(arr, RATE, kit=k).mix, with_kit.mix)           # deterministic


def test_build_writes_a_kit_the_loader_accepts_from_a_fake_library(tmp_path, monkeypatch):
    from djai.lean import sounds as S
    lib, out = tmp_path / "lib", tmp_path / "kit"
    (lib / "kick").mkdir(parents=True)
    sf.write(str(lib / "kick" / "sonic-pi__bd_haus.wav"), np.stack([_tone(60.0, 1.2)] * 2, axis=1), RATE, subtype="PCM_24")
    entries = [{"path": "kick/sonic-pi__bd_haus.wav", "source": "sonic-pi", "license": "CC0-1.0", "origin": "etc/samples/bd_haus.flac",
                "sha256": "f" * 64},
               {"path": "kick/vcsl__x.wav", "source": "vcsl", "license": "CC-BY-NC-4.0", "origin": "x.wav"}]
    (lib / "manifest.json").write_text(json.dumps({"entries": entries}))
    monkeypatch.setitem(kitmod.PICKS, "kick", ["sonic-pi__bd_haus", "vcsl__x"])
    monkeypatch.setattr(kitmod, "PICKS", {"kick": kitmod.PICKS["kick"]})
    kitmod.build(lib, out, log=lambda *_: None)
    k = Kit.load(out)
    assert k.roles() == ["kick"] and len(k.sounds()) == 1                       # the NC file was refused at build time
    assert k.sounds()[0]["source_url"].startswith("https://github.com/sonic-pi-net/sonic-pi/blob/" + S.SOURCES["sonic-pi"]["commit"])
    assert len(k.hit("kick", "house", 0, RATE)) <= int(kitmod.MAX_SECONDS["kick"] * RATE) + 1


# ---- polish ---------------------------------------------------------------------------------------------------------------

def test_widen_keeps_the_low_end_mono_and_adds_side_energy_above(tmp_path):
    rng = np.random.default_rng(0)
    x = rng.standard_normal((RATE, 2))
    y = polish.widen(x, RATE, 0.8)
    side = lambda a: (a[:, 0] - a[:, 1]) / 2                                     # noqa: E731
    spec = lambda a: np.abs(np.fft.rfft(a)) ** 2                                 # noqa: E731
    f = np.fft.rfftfreq(RATE, 1 / RATE)
    assert spec(side(y))[(f > 20) & (f < 70)].sum() < 0.03 * spec(side(x))[(f > 20) & (f < 70)].sum()
    assert spec(side(y))[(f > 500) & (f < 5000)].sum() > 2.5 * spec(side(x))[(f > 500) & (f < 5000)].sum()
    mid = lambda a: (a[:, 0] + a[:, 1]) / 2                                      # noqa: E731
    assert np.allclose(mid(y), mid(x))


def test_decorrelate_makes_a_mono_hit_stereo_without_moving_the_lows():
    rng = np.random.default_rng(1)
    x = rng.standard_normal(4000) * np.exp(-np.arange(4000) / 800)
    y = polish.decorrelate(x, RATE)
    assert y.shape[1] == 2 and not np.allclose(y[:, 0], y[:, 1])
    assert np.corrcoef(y[:, 0], y[:, 1])[0, 1] < 0.9


def test_reverb_adds_a_decaying_tail_and_is_seeded():
    send = np.zeros((RATE, 2))
    send[100, :] = 1.0
    ir = polish.room_ir(RATE, 0.4, 5)
    wet = polish.reverb(send, ir, RATE, 0.5)
    assert np.array_equal(ir, polish.room_ir(RATE, 0.4, 5)) and not np.array_equal(ir, polish.room_ir(RATE, 0.4, 6))
    e = lambda a, b: float((wet[a:b] ** 2).sum())                                # noqa: E731
    assert e(0, 8000) > e(8000, 16000) > e(16000, 24000) > 0
    assert e(30000, RATE) < 0.01 * e(0, 8000)


def test_transient_raises_the_attack_more_than_the_tail():
    t = np.arange(int(0.3 * RATE)) / RATE
    x = np.sin(2 * np.pi * 200 * t) * np.exp(-t / 0.08)
    y = polish.transient(x, RATE, 0.8)
    assert np.abs(y[:300]).max() > 1.15 * np.abs(x[:300]).max()
    assert abs(np.abs(y[8000:9000]).max() / np.abs(x[8000:9000]).max() - 1.0) < 0.05


def test_lowpass_follow_is_darker_where_the_cutoff_is_low():
    rng = np.random.default_rng(2)
    x = rng.standard_normal((2 * RATE, 2))
    cut = np.where(np.arange(2 * RATE) < RATE, 600.0, 12000.0)
    y = polish.lowpass_follow(x, RATE, cut)
    hi = lambda a: float(np.abs(polish.highpass(a, 4000, RATE)).mean())          # noqa: E731
    assert hi(y[2000:RATE - 2000]) < 0.1 * hi(y[RATE + 4000:-2000])


# ---- measured balance -----------------------------------------------------------------------------------------------------

def test_stem_gains_hit_the_style_targets_relative_to_the_drums():
    rng = np.random.default_rng(3)
    stems = {k: rng.standard_normal((4 * RATE, 2)) * a for k, a in
             {"drums": 0.1, "bass": 0.05, "chords": 0.01, "lead": 0.2, "arp": 0.003}.items()}
    g, lv = balance.stem_gains_db(stems, "house", RATE)
    adj = {k: v * 10 ** (g[k] / 20) for k, v in stems.items()}
    ref = balance.gated_rms_db(adj["drums"], RATE)
    for k, rel in balance.STEM_REL_DB["house"].items():
        if k in adj:
            assert abs(balance.gated_rms_db(adj[k], RATE) - ref - rel) < 0.3
    assert g["drums"] == 0.0


def test_the_gate_ignores_silence_and_tails():
    x = np.zeros((6 * RATE, 2))
    x[:2 * RATE] = 0.1 * np.random.default_rng(4).standard_normal((2 * RATE, 2))        # 2 s = five whole 0.4 s blocks
    x[2 * RATE:4 * RATE] = 0.0005 * np.random.default_rng(5).standard_normal((2 * RATE, 2))
    assert abs(balance.gated_rms_db(x, RATE) - balance.gated_rms_db(x[:2 * RATE], RATE)) < 0.5


def test_tonal_eq_moves_band_shares_towards_the_target_within_its_limits():
    rng = np.random.default_rng(6)
    white = rng.standard_normal(6 * RATE)
    dark = polish.lowpass(white, 300, RATE) * 3 + white * 0.05
    stems = {"drums": np.stack([dark, dark], axis=1) * 0.1, "lead": np.stack([white, white], axis=1) * 0.01}
    before = balance.band_shares_db(sum(stems.values()), RATE)
    out, rep = balance.tonal_eq(stems, RATE, "house")
    after = balance.band_shares_db(sum(out.values()), RATE)
    tgt = balance.BAND_TARGET_DB["house"]
    err = lambda s: sum(abs(s[b] - tgt[b]) for b in tgt)                         # noqa: E731
    assert err(after) < err(before)
    assert all(-balance.MAX_CUT_DB - 0.1 <= v <= balance.MAX_BOOST_DB + 0.1 for v in rep["eq_db"].values())
    assert set(out) == set(stems) and out["lead"].shape == stems["lead"].shape


def test_the_equaliser_is_causal_and_linear_so_stems_sum_to_the_mix_and_nothing_rings_before_a_hit():
    x = np.zeros((3 * RATE, 2))
    x[RATE, :] = 1.0
    a, b = {"drums": x}, {"drums": x * 0.5, "bass": x * 0.5}
    oa, _ = balance.tonal_eq(a, RATE, "house")
    ob, _ = balance.tonal_eq(b, RATE, "house")
    assert np.abs(oa["drums"][:RATE - 5]).max() < 1e-6                              # minimum phase: no pre-ringing
    assert np.allclose(sum(ob.values()), oa["drums"], atol=1e-9)


def test_a_balanced_render_reports_its_measurements_and_sums_to_the_mix():
    arr = compose(Conditioning(style="boom_bap", bars=4, energy=[0.8], seed=4))
    r = render(arr, RATE)
    bal = r.meta["balance"]
    assert set(bal["stem_gain_db"]) == set(r.stems) and set(bal["bands"]["after"]) == set(balance.BAND_TARGET_DB["boom_bap"])
    assert np.abs(sum(r.stems.values()) - r.mix).max() < 1e-5
    assert abs(r.meta["lufs"] - (-14.0)) < 0.3
    raw = render(arr, RATE, mix_balance=False)
    assert "stem_gain_db" not in raw.meta["balance"] and np.abs(raw.mix).max() > 0


@pytest.mark.slow
def test_the_pitched_stems_are_stereo_with_a_mono_low_end_and_humanised_but_seeded():
    arr = compose(Conditioning(style="house", bars=4, energy=[0.8], seed=9, tracks=("chords", "lead")))
    a, b = render(arr, RATE), render(arr, RATE)
    assert np.array_equal(a.mix, b.mix)
    ch = a.stems["chords"].astype(float)
    side = (ch[:, 0] - ch[:, 1]) / 2
    assert np.abs(side).max() > 1e-4                                            # some width
    spec = np.abs(np.fft.rfft(side)) ** 2
    f = np.fft.rfftfreq(len(side), 1 / RATE)
    assert spec[(f > 20) & (f < 90)].sum() < 0.02 * spec[(f > 200) & (f < 8000)].sum()
