"""Free sounds for the DJ (DJAI-632): weeding, measures, the list and the way onto a deck, on synthetic sounds."""
import json

import numpy as np
import pytest
import soundfile as sf

from djai.lean.booth import freesounds as shelf, song as deck_song

RATE = 44100


def tone(hz, seconds, fall=0.05, level=0.8):
    t = np.arange(int(seconds * RATE)) / RATE
    return (level * np.sin(2 * np.pi * hz * t) * np.exp(-t / fall)).astype(np.float32)


def noise(seconds, fall=0.03, seed=0):
    t = np.arange(int(seconds * RATE)) / RATE
    return (0.3 * np.random.default_rng(seed).standard_normal(len(t)) * np.exp(-t / fall)).astype(np.float32)


@pytest.fixture
def lib(tmp_path):
    flat = np.clip(tone(200, 0.3, fall=1.0) * 3, -0.8, 0.8)
    files = {"clap__one": ("clap", "vcsl", "CC0-1.0", noise(0.2)),
             "clap__one_again": ("clap", "vcsl", "CC0-1.0", 0.9 * noise(0.2)),
             "clap__flat": ("clap", "vcsl", "CC0-1.0", flat),
             "clap__borrowed": ("clap", "sonic-pi", "CC0-1.0", noise(0.4, seed=3)),
             "clap__credit": ("clap", "vcsl", "CC-BY-4.0", noise(0.5, seed=4)),
             "kick__low": ("kick", "djai-synth", "CC0-1.0", tone(55, 0.4)),
             "kick__drone": ("kick", "djai-synth", "CC0-1.0", tone(300, 2.0, fall=100.0)),
             "perc_other__bell": ("perc_other", "vcsl", "CC0-1.0", tone(440, 1.0, fall=0.4))}
    entries = []
    for name, (kind, source, licence, x) in files.items():
        (tmp_path / kind).mkdir(exist_ok=True)
        sf.write(tmp_path / kind / f"{name}.wav", x, RATE, subtype="PCM_24")
        entries.append({"category": kind, "path": f"{kind}/{name}.wav", "name": f"{source}__{name.split('__')[1]}",
                        "source": source, "license": licence, "centroid_hz": 100.0 + 10 * len(entries), "loudness_db": -9.0,
                        "attack_s": 0.005, "tags": []})
    (tmp_path / "manifest.json").write_text(json.dumps({"entries": entries}))
    return tmp_path


def test_only_checked_free_sound_files_reach_the_shelf(lib):
    got = shelf.build(lib)
    assert [s["what"] for s in got["sounds"]] == ["one", "low", "bell"]
    assert got["dropped"] == {"licence or source not checked": 2, "clipped": 1, "never dies away": 1, "silent": 0,
                              "near-copy": 1}
    assert [s["id"] for s in got["sounds"]] == ["clap-1", "kick-1", "perc_other-1"]


def test_a_note_is_named_only_where_one_is_held(lib):
    by = {s["what"]: s["note"] for s in shelf.build(lib)["sounds"]}
    assert by["bell"] == "A4" and by["one"] is None


def test_the_list_is_short_without_a_question_and_narrows_with_one(lib):
    shelf.build(lib, pitch=False)
    sounds = shelf.read(lib)
    summary = shelf.text(sounds)
    assert "3 free sounds" in summary and "clap 1, kick 1, perc_other 1" in summary and len(summary) < 300
    found = shelf.text(sounds, kind="kick")
    assert found.startswith("1 sounds\nkick-1 | low | 0.4 s") and "CC0-1.0" in found
    assert [s["id"] for s in shelf.search(sounds, max_s=0.5, order="bright")] == ["kick-1", "clap-1"]
    assert [s["id"] for s in shelf.search(sounds, words="bell perc")] == ["perc_other-1"]
    many = [{**sounds[0], "id": f"clap-{k}"} for k in range(50)]
    assert len(shelf.text(many, limit=5, kind="clap").splitlines()) == 6


def test_picked_sounds_become_a_bank_on_bar_lines(lib, tmp_path):
    shelf.build(lib, pitch=False)
    folder = shelf.put(lib, tmp_path / "songs", "shelf1", ["kick-1", "clap-1"])
    song = deck_song.load(folder)
    assert song.bars == 2 and np.abs(song.read("vocals", int(song.at(2)), int(song.at(2)) + 2000)).max() > 0.01
    said = json.loads((folder / "structure.json").read_text())["sections"]
    assert [s["lines"][0]["text"] for s in said] == ["kick-1", "clap-1"]
    with pytest.raises(ValueError, match="kick-9"):
        shelf.put(lib, tmp_path / "songs", "shelf2", ["kick-9"])
