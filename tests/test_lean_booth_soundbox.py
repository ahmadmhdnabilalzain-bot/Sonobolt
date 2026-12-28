"""The DJ's box of drum hits (DJAI-632): pinned files, what is measured beside each, and the way onto a deck."""
import hashlib
import io
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from djai.lean import sounds as library
from djai.lean.booth import song as deck_song, soundbox

RATE = 44100


def hit(hz, lead_s=0.0, seconds=0.5, fall=0.05):
    t = np.arange(int(seconds * RATE)) / RATE
    x = 0.5 * np.sin(2 * np.pi * hz * t) * np.exp(-t / fall)
    return np.concatenate((np.zeros(int(lead_s * RATE)), x)).astype(np.float32)


def wav(x):
    buffer = io.BytesIO()
    sf.write(buffer, x, RATE, format="WAV", subtype="PCM_24")
    return buffer.getvalue()


def test_every_sound_is_pinned_free_and_from_a_checked_source():
    pinned = json.loads(Path(soundbox.__file__).with_name("soundbox_files.json").read_text())
    names = [s[0] for s in soundbox.SOUNDS]
    assert len(set(names)) == len(names) == 20 and set(pinned) == set(names)
    for name, source, path, what in soundbox.SOUNDS:
        assert library.SOURCES[source]["license"] == "CC0-1.0" and source != "sonic-pi"
        assert library.SOURCES[source]["commit"] in soundbox.url_of(source, path) and what.endswith(".")


def test_the_measures_of_a_hit():
    low = soundbox.facts(hit(55, lead_s=0.02, fall=0.3), RATE)
    assert 15 <= low["attack_ms"] <= 25 and low["loudest_ms"] >= low["attack_ms"]
    assert low["under_120_pct"] > 90 and low["phone"] == "a phone barely plays it"
    assert low["body_ms"] < low["tail_ms"] and low["listened"] == "nobody" and low["noise"] == "not measured"
    bell = soundbox.facts(hit(440, fall=0.4, seconds=1.0), RATE)
    assert bell["note"].startswith("A4") and bell["phone"] == "a phone plays it"
    assert soundbox.facts(np.random.default_rng(0).standard_normal(4000) * 0.1, RATE)["note"] == "no pitch"
    loud = soundbox.facts(hit(1000, fall=10.0), RATE)["lufs"]
    assert loud - soundbox.facts(hit(1000, fall=10.0) * 0.5, RATE)["lufs"] == pytest.approx(6.0, abs=0.2)


def test_a_note_stands_only_where_both_strengths_read_it():
    every = {"dum_soft": {"note": "D3 -31 cents"}, "dum_hard": {"note": "D3 -12 cents"}, "tek_soft": {"note": "C#3 +29 cents"},
             "tek_hard": {"note": "no pitch"}, "kick_soft": {"note": "F1 +10 cents"}, "kick_hard": {"note": "G1 +0 cents"}}
    soundbox._agreed_notes(every)
    assert [f["note"] != "no pitch" for f in every.values()] == [True, True, False, False, False, False]


def test_a_fetched_box_lists_its_sounds_and_reaches_a_deck(tmp_path, monkeypatch):
    data = {soundbox.url_of(source, path): wav(hit(60 + 40 * k, lead_s=0.01))
            for k, (_, source, path, _) in enumerate(soundbox.SOUNDS)}
    pins = {name: hashlib.sha256(data[soundbox.url_of(source, path)]).hexdigest() for name, source, path, _ in soundbox.SOUNDS}
    real = Path.read_text
    monkeypatch.setattr(Path, "read_text", lambda self, *a, **k: json.dumps(pins) if self.name == "soundbox_files.json"
                        else real(self, *a, **k))
    every = soundbox.fetch(tmp_path / "box", download=data.__getitem__)
    assert len(every) == 20 and len(soundbox.text(every).splitlines()) == 21
    audio, facts = soundbox.load(tmp_path / "box", "kick_soft")
    assert audio.shape[1] == 2 and facts["licence"] == "CC0-1.0" and facts["attack_ms"] <= 3     # the lead is trimmed
    folder = soundbox.put(tmp_path / "box", tmp_path / "songs", "box1", ["kick_soft", "tek_hard"])
    assert deck_song.load(folder).bars == 2
    with pytest.raises(ValueError, match="cowbell"):
        soundbox.load(tmp_path / "box", "cowbell")
    data[soundbox.url_of(*soundbox.SOUNDS[0][1:3])] += b"x"
    with pytest.raises(ValueError, match="not the one that was recorded"):
        soundbox.fetch(tmp_path / "again", download=data.__getitem__)
