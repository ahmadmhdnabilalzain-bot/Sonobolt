"""Kick and snare in sixteenths, metre, rhythm names, the sung notes and the facts of the song list, on made songs."""
import json

import numpy as np

from djai.lean.booth import heard, library, notes, sections
from djai.lean.booth import song as deck_song
from booth_three import three  # noqa: E402

RATE = 44100
BEAT = RATE // 2


def _kick():
    t = np.arange(int(0.12 * RATE)) / RATE
    return 0.8 * np.sin(2 * np.pi * 55 * t) * np.exp(-30 * t)


def _snare():
    t = np.arange(int(0.08 * RATE)) / RATE
    return 0.6 * np.random.default_rng(1).standard_normal(len(t)) * np.exp(-60 * t)


def _folder(tmp_path, kicks=(0, 8), snares=(2, 6, 12), bars=8, voice=(), drums=None, name="01"):
    """``kicks``, ``snares``: sixteenths of every bar; ``voice``: (midi, beats) sung from bar 1 on."""
    folder = tmp_path / name
    folder.mkdir()
    n = bars * 4 * BEAT
    if drums is None:
        drums = np.zeros(n)
        for places, hit in ((kicks, _kick()), (snares, _snare())):
            for bar in range(bars):
                for k in places:
                    at = bar * 4 * BEAT + k * BEAT // 4
                    drums[at:at + len(hit)] += hit[:n - at]
    sung = np.zeros(n)
    at = 0
    for midi, beats in voice:
        t = np.arange(int(beats * BEAT)) / RATE
        hz = 440 * 2 ** ((midi - 69) / 12)
        fade = np.minimum(1, np.minimum(t, len(t) / RATE - t) / 0.02)
        sung[at:at + len(t)] = 0.3 * sum(np.sin(2 * np.pi * hz * k * t) / k for k in (1, 2, 3)) * fade
        at += len(t)
    parts = {"drums": drums, "vocals": sung, "bass": np.zeros(n), "other": np.zeros(n)}
    parts["mix"] = sum(parts.values())
    parts |= three(parts)
    for part, x in parts.items():
        np.save(folder / f"{part}.npy", (np.repeat(x[:, None], 2, 1) * 20000).astype(np.int16))
    (folder / "song.json").write_text(json.dumps({"no": name, "bpm": 120.0, "beat0": 0, "bars": bars, "scale": 1 / 20000,
                                                  "sections": [{"label": "verse", "start_bar": 0, "end_bar": bars}]}))
    return folder


def test_kick_and_snare_of_each_section_and_the_rhythm_by_name(tmp_path):
    said = heard.text(_folder(tmp_path))
    assert "metre 4/4 | rhythm maqsum (100% of the drum bars)" in said
    assert "verse 1-8: kick x.......x.......  snare ..x...x.....x..." in said
    assert "four on the floor" in heard.text(_folder(tmp_path, kicks=(0, 4, 8, 12), snares=(), name="02"))
    assert "rhythm not known" in heard.text(_folder(tmp_path, kicks=(0, 5), snares=(9,), name="03"))


def test_triplets_and_no_drums(tmp_path):
    n = 8 * 4 * BEAT
    drums = np.zeros(n)
    for beat in range(32):
        for third in range(3):
            at = beat * BEAT + third * BEAT // 3
            drums[at:at + len(_snare())] += _snare()[:n - at]
    assert heard.heard(_folder(tmp_path, drums=drums))["metre"] == "6/8 or triplets"
    silent = heard.heard(_folder(tmp_path, drums=np.zeros(n), name="02"))
    assert silent["metre"] is None and silent["rhythm"] is None and "no drum hits found" in heard.text(tmp_path / "02")


def test_the_sung_notes_with_their_beats(tmp_path):
    folder = _folder(tmp_path, voice=[(69, 1), (72, 0.5), (71, 0.5), (69, 2)] + [(64, 4)] * 7)
    found = heard.tune(deck_song.load(folder), 1, 1)
    assert [n["note"] for n in found] == ["A4", "C5", "B4", "A4"]
    assert [(n["bar"], round(n["beat"] * 2) / 2) for n in found] == [(1, 1.0), (1, 2.0), (1, 2.5), (1, 3.0)]
    assert all(n["sure"] in ("sure", "fair", "unsure") for n in found)
    assert "the tune as sung" in heard.text(folder) and " A4 (" in heard.text(folder)


def test_the_list_says_tagged_noted_measured_or_unknown(tmp_path):
    folder = _folder(tmp_path)
    said = library.text(library.rows(tmp_path))
    for part in ("singer unknown", "year unknown", "style unknown", "(measured)", "rhythm maqsum (measured)"):
        assert part in said
    assert "energy 0." in said or "energy 1." in said or "energy unknown" in said
    notes.set_fields(folder, artist="Singer", year="1999", genre="shaabi", energy=8)
    said = library.text(library.rows(tmp_path))
    for part in ("singer Singer (tagged)", "year 1999 (tagged)", "style shaabi (tagged)", "energy 8/10 (noted)"):
        assert part in said
    assert (folder / heard.NAME).is_file()


def test_the_sheet_gives_the_time_of_each_word(tmp_path):
    folder = _folder(tmp_path)
    line = {"text": "one two", "start_s": 2.0, "end_s": 3.0, "words": [{"w": "one", "start_s": 2.0, "end_s": 2.3},
                                                                      {"w": "two", "start_s": 2.625, "end_s": 3.0}]}
    (folder / sections.NAME).write_text(json.dumps({"version": 2, "audio_s": 16, "song": {}, "warnings": [], "sections": [
        {"label": "verse", "start_s": 0, "end_s": 16, "certainty": "sure", "lines": [line]}]}))
    assert "words at bar.beat.sixteenth: 2.1.1 one 2.2.2 two" in sections.text(folder)


def test_a_key_move_by_a_fraction_is_accepted_and_not_taken_for_a_whole_key():
    rows = [{"no": "01", "camelot": "8A", "bpm": 120}]
    score = {"tempo": [[1, 120]], "plays": [{"song": "01", "at": 1, "bars": 4, "key": 0.5}]}
    assert library.playing(score, rows)[1] is None
    score["plays"][0]["key"] = 0.9
    assert library.playing(score, rows)[1] == "3A"
