"""The producer's recorded sounds: the packs (fetch, pins, licences) and the one-shot drums. No network, no real audio."""
import dataclasses
import functools
import hashlib
import io
import json
import re
import types
import zipfile

import numpy as np
import pytest
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

from djai.lean.producer import packs, score
from djai.lean.producer import sound_registry as R
from djai.lean.producer import sounds_hits as H
from djai.lean.producer.sound_registry import Event

DATA = b"one recorded hit"


def manifest(tmp_path, **over):
    d = {"pack": "t", "title": "Test", "page": "https://example.org/t", "base": "https://example.org/t/abc/", "license": "CC0-1.0",
         "license_url": "https://example.org/t/LICENSE", "evidence": "CC0.", "credit": "",
         "files": {"kick/a b.wav": {"from": "Bass Drum/a b.wav", "sha256": hashlib.sha256(DATA).hexdigest(), "bytes": len(DATA)}}}
    d.update(over)
    (tmp_path / "pack_t.json").write_text(json.dumps(d))
    return tmp_path / "pack_t.json"


@pytest.fixture
def only(tmp_path, monkeypatch):
    manifest(tmp_path)
    monkeypatch.setattr(packs, "MANIFESTS", tmp_path)
    monkeypatch.setenv(packs.ENV, str(tmp_path / "sounds"))
    packs.packs.cache_clear()
    yield tmp_path
    packs.packs.cache_clear()


def test_fetch_takes_the_recorded_bytes_once_and_writes_the_credits(only):
    asked = []
    got = lambda url: asked.append(url) or DATA
    assert packs.fetch(download=got) == 1 and packs.fetch(download=got) == 0
    assert asked == ["https://example.org/t/abc/Bass%20Drum/a%20b.wav"]
    assert packs.packs()["t"].here("kick/a b.wav") and packs.verify() == []
    assert "CC0-1.0" in (only / "sounds" / "t" / "CREDITS.txt").read_text()


def test_other_bytes_are_refused_and_nothing_is_left(only):
    with pytest.raises(ValueError, match="not the one that was recorded"):
        packs.fetch(download=lambda url: b"something else")
    assert not packs.packs()["t"].here("kick/a b.wav")
    assert packs.verify() == ["t: kick/a b.wav is missing"]


def test_verify_sees_a_changed_file(only):
    packs.fetch(download=lambda url: DATA)
    packs.packs()["t"].path("kick/a b.wav").write_bytes(DATA[::-1])
    assert packs.verify() == ["t: kick/a b.wav is not the recorded file"]


@pytest.mark.parametrize("over,words", [
    (dict(license="CC-BY-NC-4.0"), "is not one of"),
    (dict(license="CC-BY-SA-4.0"), "is not one of"),
    (dict(evidence=""), "own words"),
    (dict(license="CC-BY-4.0"), "credit line"),
    (dict(files={"../x.wav": {"from": "x", "sha256": "0" * 64, "bytes": 1}}), "does not stay inside"),
    (dict(files={"x.wav": {"from": "x"}}), "not pinned"),
])
def test_a_manifest_we_may_not_use_is_refused(tmp_path, over, words):
    with pytest.raises(ValueError, match=words):
        packs.read_pack(manifest(tmp_path, **over))


def test_pin_fills_hash_and_size(tmp_path):
    path = manifest(tmp_path, files={"x.wav": {"from": "x.wav"}})
    assert packs.pin(path, download=lambda url: DATA, folder=tmp_path / "s") == 1
    assert packs.read_pack(path).files["x.wav"].sha256 == hashlib.sha256(DATA).hexdigest()
    assert (tmp_path / "s" / "t" / "x.wav").read_bytes() == DATA


def test_a_member_of_an_archive_is_taken_and_the_archive_asked_once(tmp_path, monkeypatch):
    box = io.BytesIO()
    with zipfile.ZipFile(box, "w") as z:
        z.writestr("Kicks/a.wav", DATA)
        z.writestr("Kicks/b c.wav", DATA[::-1])
    path = manifest(tmp_path, files={"a.wav": {"from": "v/p.zip!Kicks/a.wav"}, "b.wav": {"from": "v/p.zip!Kicks/b c.wav"}})
    asked = []
    got = lambda url: asked.append(url) or box.getvalue()
    assert packs.pin(path, download=got, folder=tmp_path / "pinned") == 2 and len(asked) == 1
    monkeypatch.setattr(packs, "MANIFESTS", tmp_path)
    packs.packs.cache_clear()
    assert packs.fetch(folder=tmp_path / "s", download=got) == 2 and asked[1:] == ["https://example.org/t/abc/v/p.zip"]
    assert (tmp_path / "s" / "t" / "b.wav").read_bytes() == DATA[::-1]
    packs.packs.cache_clear()


def test_every_manifest_in_the_repository_reads():
    packs.packs.cache_clear()
    assert all(p.files for p in packs.packs().values())
    packs.packs.cache_clear()


# ---- the drums ---------------------------------------------------------------------------------------------------------------

RATE = 44100


def hit(freq=55.0, seconds=0.3, level=0.5):
    t = np.arange(int(seconds * RATE)) / RATE
    return level * np.sin(2 * np.pi * freq * t) * np.exp(-t / 0.08)


@pytest.fixture
def drum(tmp_path, monkeypatch):
    """A pack of synthetic files and an entry of two strengths, the soft one with two takes."""
    names = {"soft1.wav": hit(100), "soft2.wav": hit(110), "hard.wav": hit(200)}
    files = {}
    for name, x in names.items():
        sf.write(tmp_path / name, np.concatenate((np.zeros(2000), x)), RATE, subtype="PCM_24")
        data = (tmp_path / name).read_bytes()
        files[name] = {"from": name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    manifest(tmp_path, files=files)
    monkeypatch.setattr(packs, "MANIFESTS", tmp_path)
    packs.packs.cache_clear()
    packs.fetch(folder=tmp_path / "s", download=lambda url: (tmp_path / url.rsplit("/", 1)[1]).read_bytes())
    entry = {"role": "percussion", "layers": [[["t", "soft1.wav"], ["t", "soft2.wav"]], [["t", "hard.wav"]]]}
    yield functools.partial(H.make, entry=entry, folder=tmp_path / "s")
    packs.packs.cache_clear()


def note(x):
    return np.argmax(np.abs(np.fft.rfft(x[:, 0], 1 << 16))) * RATE / (1 << 16)


def test_velocity_picks_the_layer_takes_go_round_and_the_silence_is_cut(drum):
    soft = [drum([Event(0, 0.1, 0, 0.3, n)], RATE, {}) for n in (0, 1, 2)]
    assert [round(note(x), -1) for x in soft] == [100, 110, 100]
    loud = drum([Event(0, 0.1, 0, 1.0, 0)], RATE, {})
    assert round(note(loud), -1) == 200 and loud.dtype == np.float32 and loud.shape[1] == 2
    assert np.argmax(np.abs(loud[:, 0]) > 0.05) < RATE // 200            # 45 ms of silence in the file are gone
    assert np.abs(loud).max() > 3 * np.abs(soft[0]).max()


def test_hits_land_where_they_are_asked_and_the_same_events_give_the_same_samples(drum):
    events = [Event(0.5, 0.1, 0, 0.8, 0), Event(1.0, 0.1, 0, 0.8, 1)]
    out = drum(events, RATE, {})
    assert not out[: RATE // 2].any() and out[RATE // 2: RATE // 2 + 500].any() and out[RATE: RATE + 500].any()
    assert np.array_equal(out, drum(events, RATE, {}))
    one, two = (drum([Event(0, 0.1, 0, 1.0, n)], RATE, {}) for n in (0, 1))
    assert not np.array_equal(one, two)                                  # a single take still differs a little


def test_tune_moves_the_note_and_decay_cuts_the_ring(drum):
    plain = drum([Event(0, 0.1, 0, 1.0)], RATE, {})
    up = drum([Event(0, 0.1, 0, 1.0)], RATE, {"tune": 12})
    assert note(up) == pytest.approx(2 * note(plain), rel=0.04)
    assert len(drum([Event(0, 0.1, 0, 1.0)], RATE, {"decay": 0.25})) < len(plain) / 2


def test_measure_and_the_words_made_of_it():
    facts = H.measure(np.stack([hit(55), hit(55)], axis=1), RATE)
    assert facts["note"] == pytest.approx(55, abs=3) and facts["low"] > 0.9 and not facts["clipped"]
    assert 100 < facts["body"] < 250
    words = H.describe("club kick", facts, "synthesised", swell=False)
    assert words == f"short bassy club kick, {facts['note']} Hz, rings {facts['body'] / 1000:.2f} s, sharp attack (synthesised)"
    assert H.measure(np.clip(hit(level=3.0), -1, 1), RATE)["clipped"]


def test_every_sound_of_the_table_is_whole_and_registered():
    packs.packs.cache_clear()
    every, table, known = packs.packs(), H.table(), R.sounds()
    assert len(table) > 80
    for name, e in table.items():
        s = known[name]
        assert name.startswith("hit.") and s.kind == "drum" and s.role in score.ROLES and s.licence and e["words"] == s.words
        assert e["how"] in s.words and set(s.params) == {"tune", "decay"}
        assert all(file in every[pack].files for pack, file in H.files_of(e)), name


def test_no_recording_is_so_quiet_that_its_bit_steps_show():
    """Every hit is levelled up to the same peak, so a take recorded 30 dB over its last bit plays with that noise 30 dB
    under the hit. Judged on the files that are fetched here."""
    here = [(name, packs.packs()[pack], file) for name, e in H.table().items() for layer in e["layers"] for pack, file in layer
            if packs.packs()[pack].here(file)]
    if not here:
        pytest.skip("no sample packs on this machine")
    bit = {"PCM_U8": 2.0 ** -7, "PCM_16": 2.0 ** -15, "PCM_24": 2.0 ** -23}
    poor = []
    for name, pack, file in here:
        path = pack.path(file)
        over = 20 * np.log10(np.abs(sf.read(path)[0]).max() / bit.get(sf.info(path).subtype, 2.0 ** -23))
        if over < 45:
            poor.append(f"{name}: {file} {over:.0f} dB")
    assert not poor, poor


def test_a_sound_without_its_files_is_not_ready(tmp_path, monkeypatch):
    monkeypatch.setenv(packs.ENV, str(tmp_path))
    packs.packs.cache_clear()
    assert not R.sounds()["hit.kick_tech"].ready()


def test_the_grouped_manual_names_every_ready_sound_at_a_third_of_the_size(monkeypatch):
    monkeypatch.setattr(H, "_here", lambda entry: True)
    for name in H.table():
        monkeypatch.setitem(R.sounds(), name, dataclasses.replace(R.sounds()[name], ready=lambda: True))
    full = R.manual()
    long_ = sum(len(x) + 1 for x in full.splitlines() if x.startswith("- hit."))
    short = H.grouped()
    assert len(short) < 0.4 * long_ and set(H.KEY) <= set(H.table())
    assert all(re.search(re.escape(name) + r"[*:]? ", short) for name in H.table())
    assert all(H.table()[name]["words"] in short for name in H.KEY)
    assert "- hit." in full and H.compact(full).endswith(short) and "- hit." not in H.compact(full)[: -len(short)]
    assert H.line("hit.conga*") == H.line("hit.conga") and H.table()["hit.conga"]["words"] in H.line("hit.conga")
    with pytest.raises(ValueError):
        H.line("hit.nothing")


def test_without_files_nothing_is_listed(tmp_path, monkeypatch):
    monkeypatch.setenv(packs.ENV, str(tmp_path))
    packs.packs.cache_clear()
    assert H.grouped() == "" and H.compact("THE SOUNDS\n- lead.x (notes, lead): a") == "THE SOUNDS\n- lead.x (notes, lead): a"


def test_a_file_is_made_fit_for_the_grid_and_the_mix(tmp_path):
    """A quiet 60 ms lead-in before the hit, a constant offset and a bass that differs left and right."""
    t = np.arange(int(0.4 * RATE)) / RATE
    lead = int(0.06 * RATE)
    noise = 0.02 * np.random.default_rng(0).standard_normal(lead)
    body = 0.5 * np.sin(2 * np.pi * 900 * t) * np.exp(-t / 0.05)
    wide = 0.3 * np.sin(2 * np.pi * 70 * t) * np.exp(-t / 0.1)
    x = np.stack((np.concatenate((noise, body + wide)), np.concatenate((noise, body - wide))), axis=1) + 0.05
    sf.write(tmp_path / "x.wav", x, RATE, subtype="PCM_24")
    out = H._load(str(tmp_path / "x.wav"), RATE, 0, False)
    assert H._steepest(out.mean(axis=1), RATE) <= int(0.015 * RATE) and out[0, 0] == pytest.approx(0, abs=1e-3)
    low = butter(6, 100, "low", fs=RATE, output="sos")
    side, mid = (sosfiltfilt(low, (out[:, 0] + s * out[:, 1]) / 2) for s in (-1, 1))
    assert np.sum(side ** 2) < 0.01 * np.sum(sosfiltfilt(low, (x[:, 0] - x[:, 1]) / 2) ** 2)
    long_ = np.concatenate((out[:, 0], np.zeros(RATE)))
    spec = np.abs(np.fft.rfft(long_)) ** 2
    assert spec[: int(10 * len(long_) / RATE)].sum() < 10 ** -2.5 * spec.sum() and np.abs(out).max() == pytest.approx(H.PEAK, rel=1e-3)


def test_a_loud_start_is_the_sound_and_stays(tmp_path):
    """A clap-like hit: a first burst nearly as loud as the main one 35 ms later. Nothing of it may be cut."""
    rng = np.random.default_rng(1)
    burst = rng.standard_normal(int(0.2 * RATE)) * np.exp(-np.arange(int(0.2 * RATE)) / (0.05 * RATE))
    first = rng.standard_normal(int(0.035 * RATE))
    sf.write(tmp_path / "c.wav", np.concatenate((0.2 * first, 0.4 * burst)), RATE, subtype="PCM_24")
    out = H._load(str(tmp_path / "c.wav"), RATE, 0, False)
    assert len(out) >= int(0.23 * RATE)                                  # cut at the second burst it would be 0.21 s


def test_a_take_that_opens_in_mid_air_starts_from_nothing(tmp_path):
    """Two of the group-clap takes begin with a jump from silence to a fifth of full scale, which is a click."""
    x = 0.6 * np.cos(2 * np.pi * 900 * np.arange(int(0.2 * RATE)) / RATE) * np.exp(-np.arange(int(0.2 * RATE)) / (0.05 * RATE))
    sf.write(tmp_path / "j.wav", x, RATE, subtype="PCM_24")
    out = H._load(str(tmp_path / "j.wav"), RATE, 0, False)
    assert abs(out[0, 0]) < 0.02 and np.abs(out[: int(0.002 * RATE)]).max() > 0.7 * H.PEAK


def test_a_hi_hat_stroke_ends_the_one_before_it_and_other_hits_ring_on(monkeypatch):
    """One pair of cymbals: ringing strokes of an open hat summed over full scale once both microphones were folded in."""
    pack = types.SimpleNamespace(path=lambda file, folder=None: file)
    monkeypatch.setattr(H.packs, "packs", lambda: {"p": pack})
    monkeypatch.setattr(H, "_load", lambda *a, **k: np.full((RATE, 2), 0.5, np.float32))
    two = [R.Event(0.0, 0.1, 0, 1.0, 0), R.Event(0.25, 0.1, 0, 1.0, 1)]
    for role, ringing in (("hats", 1), ("percussion", 2)):
        x = H.make(two, RATE, {}, entry={"role": role, "layers": [[["p", "f"]]]})
        assert round(float(x[int(0.5 * RATE), 0]) / 0.5) == ringing, role
