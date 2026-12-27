"""Mix points and voice-over-music pairs (DJAI-576), on made songs."""
import json

import numpy as np

from djai.lean.booth import library, pairs

RATE = 44100
BAR = 2 * RATE


def _chord(notes, seconds):
    t = np.arange(int(seconds * RATE)) / RATE
    return 0.2 * sum(np.sin(2 * np.pi * 440 * 2 ** ((n - 69) / 12) * t) for n in notes) / len(notes)


def _song(root, tmp_path, no, voice_note, chord, bars=24):
    folder = tmp_path / no
    folder.mkdir()
    n = bars * BAR
    voice = np.zeros(n)
    voice[8 * BAR:16 * BAR] = _chord([voice_note], 16)[:8 * BAR]       # sung in bars 9 to 16 only
    parts = {"vocals": voice, "bass": _chord([chord[0] - 12], bars * 2), "other": _chord(chord, bars * 2),
             "drums": np.tile(np.r_[0.3 * np.hanning(2000), np.zeros(RATE // 2 - 2000)], bars * 4)[:n]}
    parts["mix"] = sum(parts.values())
    for name, x in parts.items():
        np.save(folder / f"{name}.npy", (np.repeat(x[:, None], 2, 1) * 20000).astype(np.int16))
    (folder / "song.json").write_text(json.dumps({"no": no, "bpm": 120.0, "beat0": 0, "bars": bars, "scale": 1 / 20000,
                                                  "sections": []}))
    steps = {p: [7] * bars for p in ("drums", "bass", "voice", "melody")}
    sung = ["xxxx" if 8 <= b < 16 else "...." for b in range(bars)]
    (folder / "sheet.json").write_text(json.dumps({"no": no, "bpm": 120.0, "bars": bars, "key": {}, "steps": steps,
                                                   "sung": sung, "chords": ["C"] * bars, "loud_db": [-10.0] * bars}))
    return folder


def test_mix_points_are_phrase_starts_with_drums_and_no_voice():
    record = {"bars": 32}
    sheet = {"steps": {"drums": [0] * 8 + [7] * 24}, "sung": ["...."] * 16 + ["xxxx"] * 8 + ["...."] * 8}
    assert pairs.points(record, sheet) == {"in": [9], "out": [25]}
    assert pairs.points(record, {}) == {"in": [], "out": []}


def test_each_voice_gets_its_best_places_over_the_other_songs_and_they_are_kept(tmp_path):
    """What is listed and how; which pair is the better one is the scorer's (tests/test_lean_mashup.py), not judged here."""
    _song(None, tmp_path, "01", 72, [60, 64, 67])
    _song(None, tmp_path, "02", 74, [60, 64, 67])
    _song(None, tmp_path, "03", 75, [61, 65, 68])
    found = pairs.over(tmp_path)["01"]
    assert sorted(m["over"] for m in found) == ["02", "03"]                  # one place for each other song, not its own
    assert [m["score"] for m in found] == sorted((m["score"] for m in found), reverse=True)
    assert all(9 - 4 <= m["bar"] <= 16 and m["bars"] == 8 and abs(m["key"]) <= 2 for m in found)      # where it sings
    kept = json.loads((tmp_path / "pairs.json").read_text())
    assert pairs.over(tmp_path) == kept["over"]


def test_the_song_list_the_dj_reads_says_both(tmp_path):
    _song(None, tmp_path, "01", 72, [60, 64, 67])
    _song(None, tmp_path, "02", 74, [60, 64, 67])
    said = library.text(library.rows(tmp_path))
    assert "come in at bar 1; go out from bar 17" in said
    assert "VOICE OVER ANOTHER SONG'S MUSIC" in said and "over 02 from bar" in said


NOTE = {"C": 0, "C#": 1, "D": 2, "E": 4, "F": 5, "F#": 6, "G": 7, "A": 9, "B": 11}


def _midi_tone(midi, seconds, partials=(1.0, 0.4, 0.2)):
    t = np.arange(int(seconds * RATE)) / RATE
    hz = 440 * 2 ** ((midi - 69) / 12)
    fade = np.minimum(1, np.minimum(t, seconds - t) / 0.01)
    return sum(a * np.sin(2 * np.pi * hz * (k + 1) * t) for k, a in enumerate(partials)) * fade


def _tune(tmp_path, no, root, minor=False, sings=False, bars=24):
    """A song in a key: its bass and chord walk I IV V I (i iv v i) a bar each; ``sings``: a voice that holds the chord's
    own notes of C major, a beat each."""
    folder = tmp_path / no
    folder.mkdir()
    third = 3 if minor else 4
    degrees = [(0, third), (5, third), (7, third if minor else 4), (0, third)]
    bar_s = 2.0
    n = bars * BAR
    bass, other, voice = np.zeros(n), np.zeros(n), np.zeros(n)
    melody = [(64, 67, 64, 72), (69, 72, 65, 69), (71, 74, 67, 71), (72, 67, 64, 60)]
    for b in range(bars):
        step, th = degrees[b % 4]
        low = 36 + root + step
        a = b * BAR
        bass[a:a + BAR] = 0.25 * _midi_tone(low + 12 if low < 40 else low, bar_s)[:BAR]
        other[a:a + BAR] = 0.08 * sum(_midi_tone(48 + 12 + root + step + i, bar_s, (1.0, 0.2)) for i in (0, th, 7))[:BAR]
        if sings and b >= 4:
            for k, midi in enumerate(melody[b % 4]):
                voice[a + k * BAR // 4:a + (k + 1) * BAR // 4] = 0.2 * _midi_tone(midi, bar_s / 4)[:BAR // 4]
    drums = np.tile(np.r_[0.3 * np.hanning(2000), np.zeros(RATE // 2 - 2000)], bars * 4)[:n]
    parts = {"vocals": voice, "bass": bass, "other": other, "drums": drums}
    parts["mix"] = sum(parts.values())
    for name, x in parts.items():
        np.save(folder / f"{name}.npy", (np.repeat(x[:, None], 2, 1) * 20000).astype(np.int16))
    (folder / "song.json").write_text(json.dumps({"no": no, "bpm": 120.0, "beat0": 0, "bars": bars, "scale": 1 / 20000,
                                                  "sections": []}))


def test_a_semitone_and_a_tritone_rank_last_behind_same_relative_and_fifth(tmp_path):
    _tune(tmp_path, "voice", NOTE["C"], sings=True)
    for no, root, minor in (("same", NOTE["C"], False), ("relative", NOTE["A"], True), ("fifth", NOTE["G"], False),
                            ("semitone", NOTE["C#"], False), ("tritone", NOTE["F#"], False)):
        _tune(tmp_path, no, root, minor)
    found = pairs.over(tmp_path, key_moves=(0,), every=True)["voice"]
    order = [m["over"] for m in found]
    assert set(order[-2:]) == {"semitone", "tritone"} and len(order) == 5
    clash = {m["over"]: m["clash"] for m in found}
    assert clash["same"] < 0.05 and min(clash["semitone"], clash["tritone"]) > pairs.CLASH_MOST
    assert max(clash["same"], clash["relative"], clash["fifth"]) <= pairs.CLASH_MOST
    listed = [m["over"] for m in pairs.over(tmp_path, key_moves=(0,))["voice"]]
    assert "semitone" not in listed and "tritone" not in listed
    moved = {m["over"]: m for m in pairs.over(tmp_path, every=True)["voice"]}        # with key moves allowed
    assert moved["semitone"]["clash"] <= pairs.CLASH_MOST and moved["semitone"]["key"] != 0 and moved["same"]["key"] == 0
