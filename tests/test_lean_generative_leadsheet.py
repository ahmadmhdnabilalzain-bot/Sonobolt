"""Lead sheet: typed chords, MIDI both ways, partial conditions, and a chain through the engine's own chord and melody finders.
Synthetic tones only. This says the sheet is what the code says it is; whether a real song's sheet is right is not tested here."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.generative import leadsheet as ls
from djai.lean.music import chords as ch
from djai.lean.music import melody as mel


def sheet() -> ls.LeadSheet:
    s = ls.from_text_chords("Am F C,G | N Em7 Bbmaj7 Csus4", bpm=120)
    s.melody = [(0, 69, 4), (4, 72, 2), (8, 71, 8), (20, 64, 4)]
    s.drums = [(0, "kick"), (2, "hat"), (4, "snare"), (8, "kick")]
    return s


def test_text_chords_become_bars_and_halves():
    s = ls.from_text_chords("Am F C,G")
    assert s.n_steps == 48 and s.steps_per_bar == 16
    assert s.chords == [(0, 16, "Am"), (16, 16, "F"), (32, 8, "C"), (40, 8, "G")]
    assert ls.from_text_chords("C C C").chords == [(0, 48, "C")]                     # the same chord twice is one chord
    assert ls.from_text_chords("A#m | N").chords == [(0, 16, "Bbm")]                 # spelling is the engine's
    assert ls.chord_pitch_classes("Am7") == (9, 0, 4, 7) and ls.chord_pitch_classes("N") == ()
    for bad in ("Am H7", "Am,F,C", "", "C13"):
        with pytest.raises(ValueError):
            ls.from_text_chords(bad)


def test_chroma_roll_and_contour_views():
    s = sheet()
    chroma = s.chord_chroma()
    assert chroma.shape == (s.n_steps, 12)
    assert set(np.flatnonzero(chroma[0])) == {9, 0, 4} and chroma[64:80].sum() == 4 * 16
    assert chroma[48:64].sum() == 0                                                 # the "N" bar
    roll = s.melody_roll()
    assert roll.shape == (s.n_steps, 128, 2) and roll[0, 69, 0] == 1 and roll[1:4, 69, 1].all() and roll[4, 69, 0] == 0
    assert s.melody_roll(pitch_class=True).shape == (s.n_steps, 12, 2)
    contour = s.melody_contour()
    assert contour[0] == 69 and contour[8] == 71 and np.isnan(contour[6])
    assert s.drum_grid()[4].tolist() == [0, 1, 0]


def test_midi_round_trip_keeps_every_note():
    s = sheet()
    r = ls.LeadSheet.from_midi(s.to_midi())
    assert (r.melody, r.chords, r.drums, r.n_steps, r.bpm, r.beats_per_bar) == (s.melody, s.chords, sorted(s.drums), s.n_steps, 120.0, 4)


def test_midi_round_trip_of_partial_sheets_keeps_the_parts_apart():
    s = sheet()
    chords_only = ls.LeadSheet.from_midi(s.only("chords").to_midi())
    assert chords_only.melody == [] and chords_only.drums == [] and chords_only.chords == s.chords
    drums_only = ls.LeadSheet.from_midi(s.only("drums").to_midi())
    assert drums_only.melody == [] and drums_only.chords == [] and drums_only.drums == sorted(s.drums)
    with pytest.raises(ValueError):
        s.only("bass")


def test_a_midi_file_without_our_track_names_is_read_by_channel():
    s = sheet()
    data = s.to_midi().replace(b"melody", b"track1").replace(b"chords", b"track2").replace(b"drums", b"track")
    r = ls.LeadSheet.from_midi(data)
    assert r.melody == s.melody and r.chords == s.chords and r.drums == sorted(s.drums)


def test_hostile_midi_bytes_raise_value_error_and_never_hang():
    good = sheet().to_midi()
    cases = [b"", b"MThd", b"RIFF" + bytes(40), good[:20], good[:-3], good[:14] + b"MTrk" + (10 ** 9).to_bytes(4, "big"),
             good[:8] + (2).to_bytes(2, "big") + (1).to_bytes(2, "big") + bytes([0x80, 0x00]) + good[14:],
             b"MThd" + (6).to_bytes(4, "big") + bytes([0, 1, 0, 1, 0x80, 0x78]) + b"MTrk" + (4).to_bytes(4, "big") + bytes(4)]
    for data in cases:
        with pytest.raises(ValueError):
            ls.LeadSheet.from_midi(data)
    with pytest.raises(ValueError, match="too large"):
        ls.LeadSheet.from_midi(bytes(ls.MAX_MIDI_BYTES + 1))


def test_json_round_trip_and_checks():
    s = sheet()
    assert ls.LeadSheet.from_dict(s.to_dict()) == s
    d = s.to_dict()
    d["melody"].append([s.n_steps - 1, 60, 5])                                      # runs past the end
    with pytest.raises(ValueError):
        ls.LeadSheet.from_dict(d)
    with pytest.raises(ValueError):
        ls.LeadSheet.from_dict({**s.to_dict(), "version": 2})
    assert "lyrics" not in s.dumps()


def test_transpose_and_crop():
    s = sheet()
    t = s.transposed(2)
    assert t.chords[0] == (0, 16, "Bm") and t.melody[0] == (0, 71, 4)
    assert t.transposed(-2) == s
    c = s.cropped(1, 2)
    assert c.n_steps == 16 and c.chords == [(0, 16, "F")] and c.melody == [(4, 64, 4)] and c.drums == []
    cut = s.cropped(0, 1)
    assert cut.melody[-1][0] + cut.melody[-1][2] <= 16
    with pytest.raises(ValueError):
        s.cropped(5, 5)


def test_audition_render_is_quiet_stereo_of_the_right_length():
    s = sheet()
    y = s.render(44100, bpm=120)
    assert y.dtype == np.float32 and y.shape[1] == 2
    assert abs(len(y) / 44100 - (s.n_steps * 0.125 + 0.5)) < 0.01
    assert 0.4 < float(np.abs(y).max()) <= 0.5 and np.all(np.isfinite(y))
    assert ls.LeadSheet(16).render().max() == 0.0


@pytest.mark.slow
def test_the_engines_own_finders_feed_a_sheet():
    """Chords and melody come out of ``music.chords`` and ``music.melody`` on synthetic audio and land on the right steps."""
    sr, bpm, bars = 22050, 120, 8
    beat = 60 / bpm
    beats = np.arange(bars * 4) * beat
    end = bars * 4 * beat
    t = np.arange(int(end * sr)) / sr
    prog = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]
    harm, bass, lead = np.zeros_like(t), np.zeros_like(t), np.zeros_like(t)
    for b in range(bars):
        a, z = int(b * 4 * beat * sr), int((b + 1) * 4 * beat * sr)
        for m in prog[b % 4]:
            for h in (1, 2, 3):
                harm[a:z] += np.sin(2 * np.pi * 440 * 2 ** ((m - 69) / 12) * h * t[a:z]) / h
        bass[a:z] += np.sin(2 * np.pi * 440 * 2 ** ((prog[b % 4][0] - 81) / 12) * t[a:z])
    for i, m in enumerate([69, 72, 76, 72] * bars):
        a, z = int(i * beat * sr), int((i + 1) * beat * sr)
        lead[a:z] = np.sin(2 * np.pi * 440 * 2 ** ((m - 69) / 12) * t[a:z])
    chroma = ch.beat_chroma(harm * 0.2, bass * 0.3, beats, end)
    dec = ch.decode_chords(chroma, np.tile(np.arange(4), bars), 4)
    segs = ch.chord_segments(dec["states"], dec["margin"], beats, end, np.repeat(np.arange(bars), 4))
    steps = mel.vocal_steps(lead.astype(np.float32), sr, beats, end)
    music = {"beats_per_bar": 4, "chords": {"segments": segs},
             "melody": {"vocal_midi_per_step": [None if not np.isfinite(x) else float(x) for x in steps]}}
    s = ls.from_music_analysis(music, bpm=bpm)
    assert [c[2] for c in s.chords] == ["Am", "F", "C", "G"] * 2
    assert [c[0] for c in s.chords] == [16 * i for i in range(8)]
    assert [m[1] for m in s.melody[:4]] == [69, 72, 76, 72] and [m[0] for m in s.melody[:4]] == [0, 4, 8, 12]
    again = ls.LeadSheet.from_midi(s.to_midi())
    assert again.chords == s.chords and again.melody == s.melody


def test_melody_from_contour_splits_on_pitch_and_gaps():
    c = np.array([60, 60, 60.3, np.nan, np.nan, 62, 62, 64, None, 65], dtype=object)
    assert ls.melody_from_contour(c) == [(0, 60, 3), (5, 62, 2), (7, 64, 1), (9, 65, 1)]
    assert ls.melody_from_contour(c, min_len=2) == [(0, 60, 3), (5, 62, 2)]


def test_drum_stem_hits_are_found_on_the_right_steps_and_named():
    rate, bpm, bars = 44100, 120, 8
    beat = 60 / bpm
    beats = np.arange(bars * 4) * beat
    d = np.zeros(int(bars * 4 * beat * rate))
    rng = np.random.default_rng(0)
    want = set()
    for step in range(bars * 16):
        s = step % 16
        kind = "kick" if s % 4 == 0 and s % 8 != 4 else "snare" if s % 8 == 4 else "hat" if s % 2 == 0 else None
        if kind is None or step == 0:               # the detector cannot see a hit at sample 0
            continue
        want.add((step, kind))
        a, n = int(step * beat / 4 * rate), int(0.08 * rate)
        k = np.arange(n) / rate
        fade = np.minimum(1, (n - np.arange(n)) / (0.02 * rate))
        if kind == "kick":
            d[a:a + n] += np.sin(2 * np.pi * (50 + 80 * np.exp(-k * 40)) * k) * np.exp(-k * 25) * fade
        elif kind == "snare":
            d[a:a + n] += (0.6 * np.convolve(rng.standard_normal(n), np.ones(4) / 4, "same") * np.exp(-k * 30)
                           + 0.4 * np.sin(2 * np.pi * 200 * k) * np.exp(-k * 40)) * fade
        else:
            d[a:a + n] += 0.3 * np.diff(rng.standard_normal(n + 1)) * np.exp(-k * 90) * fade
    got = set(ls.drums_from_stem(d.astype(np.float32), rate, beats))
    recall, precision = len(got & want) / len(want), len(got & want) / len(got)
    assert recall >= 0.9 and precision >= 0.85, (recall, precision)
    assert ls.drums_from_stem(np.zeros(1000), rate, beats) == [] and ls.drums_from_stem(d, rate, beats[:1]) == []
