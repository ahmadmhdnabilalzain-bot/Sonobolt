"""Synthetic checks of the beat-1 vote (``djai.lean.downbeat``) and the v2
analysis wiring (``djai.lean.upgrade``).

They establish the voting rules on constructed audio (kick/snare/bass/chords/
vocal bursts at known positions), not downbeat accuracy on real recordings.
"""
import json

import numpy as np
import soundfile as sf

from djai.lean import downbeat as D
from djai.lean.grid import Grid, build_grid, refine_grid
from djai.lean.upgrade import bar_offset_vs_v1, qa_checks, remap_bar_v1_to_v2, upgrade_analysis

RATE = 22050


def _burst(rate, f, dur, decay, noise=False, seed=0):
    m = int(dur * rate)
    t = np.arange(m) / rate
    src = np.random.default_rng(seed).normal(0, 1, m) if noise else np.sin(2 * np.pi * f * t)
    return src * np.exp(-t / decay)


def _place(x, t, burst, gain=1.0, rate=RATE):
    i = int(round(t * rate))
    if 0 <= i < len(x):
        n = min(len(burst), len(x) - i)
        x[i:i + n] += gain * burst[:n]


def _stereo(x):
    return np.stack((x, x), axis=1).astype(np.float32)


def _song(beats, phase, *, bpb=4, kick3=0.5, snare=True, bass=True, chords=True, rate=RATE):
    """Drums (kick on 1, weaker kick on 3, noise snare on 2/4), bass note and
    chord changes on every bar's beat 1. Beat 1 = beats[phase::bpb]."""
    beats = np.asarray(beats, float)
    n = int((beats[-1] + 1.0) * rate)
    drums, bas, oth = np.zeros(n), np.zeros(n), np.zeros(n)
    kick = _burst(rate, 55, 0.12, 0.03)
    sn = _burst(rate, 0, 0.1, 0.03, noise=True)
    roots = [55.0, 73.4, 61.7, 82.4]
    chord_sets = [(220, 277, 330), (294, 370, 440), (247, 311, 370), (330, 415, 494)]
    for j, t in enumerate(beats):
        pos = (j - phase) % bpb
        if pos == 0:
            _place(drums, t, kick, 1.0, rate)
        elif pos == 2 and kick3:
            _place(drums, t, kick, kick3, rate)
        elif snare and pos in (1, 3):
            _place(drums, t, sn, 0.4, rate)
        if pos == 0:
            bar = (j - phase) // bpb
            end = beats[j + bpb] if j + bpb < len(beats) else beats[-1] + 0.5
            seg = np.arange(int(t * rate), min(n, int(end * rate)))
            tt = seg / rate - t
            if bass:
                bas[seg] += 0.5 * np.sin(2 * np.pi * roots[bar % 4] * tt) * np.exp(-tt / 1.5)
            if chords:
                oth[seg] += 0.2 * sum(np.sin(2 * np.pi * f * tt) for f in chord_sets[bar % 4])
    return {"drums": _stereo(drums), "bass": _stereo(bas), "other": _stereo(oth)}


def _vocals(beats, starts_beat_idx, rate=RATE, length_beats=3):
    """Sung phrases (tone bursts) starting at the given beat indices, and
    matching ASR words."""
    beats = np.asarray(beats, float)
    n = int((beats[-1] + 1.0) * rate)
    v = np.zeros(n)
    words = []
    per = float(np.median(np.diff(beats)))
    for j in starts_beat_idx:
        t = beats[j]
        dur = length_beats * per
        seg = np.arange(int(t * rate), min(n, int((t + dur) * rate)))
        v[seg] += 0.3 * np.sin(2 * np.pi * 330 * (seg / rate - t))
        words.append({"start": float(t + 0.03), "end": float(t + dur), "word": "la", "p": 0.9})
    return _stereo(v), words


def test_kick_on_one_with_snare_on_two_and_four_finds_the_phase():
    beats = 0.3 + np.arange(128) * 0.5            # 120 BPM, 32 bars
    for phase in (0, 1, 2, 3):
        s = _song(beats, phase, bass=False, chords=False)
        r = D.decide_phase(beats, 4, RATE, drums=s["drums"])
        assert r["phase"] == phase, (phase, r["scores"])
        assert r["margin"] > 0.1 and not r["low_margin"]


def test_bass_and_chords_settle_an_even_kick_on_one_and_three():
    beats = 0.3 + np.arange(128) * 0.5
    s = _song(beats, 3, kick3=1.0)               # kick 1 == kick 3: drums alone cannot tell
    r_drums = D.decide_phase(beats, 4, RATE, drums=s["drums"])
    assert r_drums["phase"] in (3, 1) and r_drums["half_bar_margin"] < 0.1
    r = D.decide_phase(beats, 4, RATE, drums=s["drums"], bass=s["bass"], other=s["other"])
    assert r["phase"] == 3
    assert r["evidence"]["bass"]["best"] == 3 and r["evidence"]["harmony"]["best"] == 3


def test_shifted_vocals_do_not_override_strong_kick_evidence():
    beats = 0.3 + np.arange(128) * 0.5
    s = _song(beats, 0, bass=False, chords=False)
    # every phrase starts on beat 2 (one beat after the one), every 2 bars
    voc, words = _vocals(beats, range(1, 128 - 8, 8))
    r = D.decide_phase(beats, 4, RATE, drums=s["drums"], vocals=voc, words=words)
    assert r["evidence"]["vocals"]["best"] == 1            # vocals alone point at beat 2
    assert r["phase"] == 0 and r["agree"]["kick"] and not r["agree"]["vocals"]
    assert r["margin"] > 0.05


def test_tracker_downbeats_split_half_bar_and_strong_kick_decides():
    beats = 0.3 + np.arange(128) * 0.5
    s = _song(beats, 2, bass=False, chords=False, kick3=0.3)
    # Beat This toggles: 55 % of its downbeats on beat 3 (index 0 mod 4), 45 % on beat 1
    rng = np.random.default_rng(1)
    downs = [beats[j] for j in range(0, 128, 4) if rng.random() < 0.55] + \
            [beats[j] for j in range(2, 128, 4) if rng.random() < 0.45]
    r = D.decide_phase(beats, 4, RATE, downbeats=np.sort(downs), drums=s["drums"])
    assert r["phase"] == 2


def test_tempo_change_keeps_the_phase_through_the_step():
    # 16 bars at 120 BPM, then 16 bars at 128 BPM (tempo step on a downbeat)
    p1, p2 = 0.5, 60 / 128
    beats = np.concatenate((0.4 + np.arange(64) * p1, 0.4 + 64 * p1 + np.arange(64) * p2))
    det = beats + np.random.default_rng(2).normal(0, 0.006, len(beats))
    downs = beats[1::4]
    g = build_grid(det, downs, duration=float(beats[-1] + 1))
    g, info = refine_grid(g, det, downs, mode="curve")
    s = _song(g.beats, int(np.argmin(np.abs(g.beats - beats[1]))) % 4, bass=False, chords=False)
    r = D.decide_phase(g.beats, 4, RATE, downbeats=downs, drums=s["drums"], section_bars=8)
    j1 = int(np.argmin(np.abs(g.beats - beats[1])))
    assert r["phase"] == j1 % 4
    assert not r["shift_suspects"] and all(sec["phase"] == r["phase"] for sec in r["sections"])
    assert max(g.tempo_bpm) > 126 and min(g.tempo_bpm) < 122


def test_an_inserted_two_beat_bar_shows_as_a_phase_shift_suspect():
    # bars of 4 up to beat 64, one 2-beat bar, then bars of 4 again: beat 1
    # moves from beat index 0 mod 4 to 2 mod 4 in the second half
    beats = 0.3 + np.arange(128) * 0.5
    s1 = _song(beats, 0, bass=False, chords=False)
    s2 = _song(beats, 2, bass=False, chords=False)
    n1 = int((beats[64] - 0.1) * RATE)
    drums = np.concatenate((s1["drums"][:n1], s2["drums"][n1:]))
    r = D.decide_phase(beats, 4, RATE, drums=drums, section_bars=8)
    assert [sec["phase"] for sec in r["sections"]] == [0, 0, 2, 2]
    other = [sec for sec in r["sections"] if sec["phase"] != r["phase"]]
    assert other and r["shift_suspects"] == other


def test_profiles_ignore_bars_without_signal_and_split_ties():
    v = np.zeros(40)
    v[0::4] = 1.0
    v[8:12] = [1.0, 0, 1.0, 0]                    # one bar with a tie between 0 and 2
    p = D.position_profile(v, 4)
    assert p["best"] == 0 and 0.85 < p["k"] <= 1.0
    empty = D.position_profile(np.zeros(40), 4)
    assert empty["k"] == 0.0 and empty["best"] is None


def test_phrase_evidence_prefers_eight_bar_periodic_changes():
    peaks = np.zeros(256)
    peaks[2::32] = 5.0                           # a section change every 8 bars on beat index 2 mod 4
    peaks[[13, 101, 177]] = 4.0                  # isolated changes elsewhere
    p = D.phrase_profile(peaks, 4)
    assert p["best"] == 2 and p["k"] > 0.5 and p["phrase_bar_offset"] == 0


def _g(beats, phase, bpb=4):
    beats = np.asarray(beats, float)
    return Grid(beats=beats, bar_beat_index=phase, beats_per_bar=bpb, bpm=60 / np.median(np.diff(beats)),
                regular=True, drift_s=0.0, duration=float(beats[-1] + 1))


def test_bar_offset_and_remap_vs_v1():
    beats = 1.0 + np.arange(200) * 0.5
    v1, same = _g(beats, 3), _g(beats, 3)
    assert bar_offset_vs_v1(v1, same)["beats"] == 0 and bar_offset_vs_v1(v1, same)["bars"] == 0
    v2 = _g(beats, 1)                             # beat 1 two beats earlier than v1
    off = bar_offset_vs_v1(v1, v2)
    assert abs(off["beats"]) == 2
    # v2 bar k starts `beats` beats after v1 bar k + `bars`
    k = 5
    t_v1 = v1.bars[k + off["bars"]] if k + off["bars"] >= 0 else None
    assert t_v1 is not None and abs(v2.bars[k] - (t_v1 + off["beats"] * 0.5)) < 1e-6
    v3 = _g(beats, 0)                             # one beat later than ... v1 phase 3 -> v2 phase 0
    off3 = bar_offset_vs_v1(v1, v3)
    assert off3["beats"] == 1 and abs(v3.bars[4] - (v1.bars[4 + off3["bars"]] + 0.5)) < 1e-6
    # v1 bar 10's downbeat falls inside v2 bar remap(10)
    b2 = remap_bar_v1_to_v2(v1, v2, 10)
    assert v2.bars[b2] <= v1.bars[10] < v2.bars[b2 + 1]


def test_qa_flags_half_time_and_odd_phrases():
    beats = 0.3 + np.arange(96) * (60 / 70)        # 70 BPM grid
    n = int((beats[-1] + 1) * RATE)
    d = np.zeros(n)
    k = _burst(RATE, 55, 0.12, 0.03)
    for t in beats:
        _place(d, t, k, 1.0)
    for t in (beats[:-1] + beats[1:]) / 2:          # equally strong hits on every "and"
        _place(d, t, k, 1.0)
    g = _g(beats, 0)
    g.bar_confidence = [0.9] * len(g.bars)
    vote = {"phase": 0, "margin": 0.05, "low_margin": True, "sections": [], "shift_suspects": []}
    phrases = [{"label": "Intro", "start_bar": 0, "end_bar": 4}, {"label": "Verse", "start_bar": 4, "end_bar": 11},
               {"label": "Chorus", "start_bar": 11, "end_bar": 19}, {"label": "Outro", "start_bar": 19, "end_bar": 24}]
    qa = qa_checks(g, raw_beats=beats, strong_onsets=beats, drums=_stereo(d), rate=RATE, vote=vote,
                   phrases=phrases)
    codes = {f["code"] for f in qa["flags"]}
    assert {"half_time_suspect", "odd_phrase_lengths", "beat1_low_margin"} <= codes
    assert "drum_drift" not in codes and qa["status"] == "warn"


def test_upgrade_analysis_writes_v2_next_to_an_untouched_v1(tmp_path):
    rate = 44100
    beats = 0.5 + np.arange(96) * 0.5               # 24 bars, beat 1 on beats[1::4]
    s = _song(beats, 1, rate=rate)
    voc, words = _vocals(beats, range(9, 90, 8), rate=rate)
    n = min(len(x) for x in (*s.values(), voc))
    stems = {k: v[:n] for k, v in {**s, "vocals": voc}.items()}
    mix = sum(stems.values())
    work = tmp_path / "tracks" / "01"
    (work / "stems" / "mvsep").mkdir(parents=True)
    sf.write(tmp_path / "01.wav", mix, rate, subtype="FLOAT")
    for k, v in stems.items():
        sf.write(work / "stems" / "mvsep" / f"{k}.wav", v, rate, subtype="FLOAT")
    dur = n / rate
    v1_grid = Grid(beats=beats, bar_beat_index=3, beats_per_bar=4, bpm=120.0, regular=True, drift_s=0.0,
                   duration=dur)                    # v1 has beat 1 two beats late
    v1 = {"source": {"path": str(tmp_path / "01.wav"), "duration_s": dur, "sha256": "x"},
          "stems": {"provider": "MVSEP", "paths": {k: f"stems/mvsep/{k}.wav" for k in stems}},
          "grid": v1_grid.to_json(), "chorus": {"occurrences": []}, "limits": []}
    (work / "analysis.json").write_text(json.dumps(v1))
    (work / "beats.json").write_text(json.dumps({"beats": beats.tolist(), "downbeats": beats[1::4].tolist()}))
    (work / "asr_mvsep.json").write_text(json.dumps({"words": words, "model": "t", "language": "en",
                                                     "language_probability": 1.0}))
    before = (work / "analysis.json").read_text()
    r = upgrade_analysis(work)
    assert (work / "analysis.json").read_text() == before
    saved = json.loads((work / "analysis_v2.json").read_text())
    for key in ("source", "stems", "grid", "bars", "chorus", "first_vocal_bar", "grid_v2", "phrases",
                "hot_cues", "waveform", "qa", "bar_offset_vs_v1", "bar_map_v1_to_v2", "key"):
        assert key in saved, key
    g2 = Grid.from_json(saved["grid"])
    assert g2.bar_beat_index % 4 == 1 and r["grid_v2"]["phase_vote"]["phase"] == 1
    assert abs(saved["bar_offset_vs_v1"]["beats"]) == 2 and saved["qa"]["phase_changed_vs_v1"]
    assert (work / saved["waveform"]["path"]).exists()
    assert saved["phrases"][0]["start_bar"] == 0 and saved["hot_cues"]["hot"][0]["slot"] == "A"


def test_lyric_lines_one_beat_early_are_reported_but_do_not_move_beat_one():
    beats = 0.3 + np.arange(128) * 0.5
    s = _song(beats, 0, bass=False, chords=False)
    lines = beats[3::8]                               # every line starts on beat 4 (a pickup)
    r = D.decide_phase(beats, 4, RATE, drums=s["drums"], lyric_lines=lines)
    assert r["phase"] == 0 and r["evidence"]["lyric_lines"]["best"] == 3
    g = _g(beats, 0)
    g.bar_confidence = [0.9] * len(g.bars)
    qa = qa_checks(g, raw_beats=beats, strong_onsets=beats[0::2], drums=s["drums"], rate=RATE, vote=r,
                   phrases=[], lyric_first_words=list(lines[::2]), v1_phase=0)
    lc = qa["metrics"]["lyric_cues"]
    assert lc["violations"] == lc["first_words"] and lc["fewest_at_beats_later"] == 3
    assert "lyric_cues_prefer_other_phase" in {f["code"] for f in qa["flags"]}


def test_certainty_and_verdict_follow_margin_and_tracker_agreement():
    agree = {"downbeats": True, "second_tracker": True}
    assert D.certainty_of(0.5, agree) == (1.0, "certain")
    assert D.certainty_of(0.1, agree)[1] == "uncertain"
    assert D.certainty_of(0.5, {"downbeats": True, "second_tracker": False}) == (D.TRACKER_DISAGREE, "uncertain")
    assert D.certainty_of(0.3, {"downbeats": None, "kick": False}) == (0.75, "certain")
    assert D.certainty_of(-0.1, agree) == (0.0, "uncertain")


def test_vote_reports_runner_up_and_says_uncertain_when_cues_tie():
    beats = np.arange(64) * 0.5
    split = D.vote_phase({"downbeats": np.tile([1.0, 0, 0, 0], 16),
                          "second_tracker": np.tile([0, 0, 1.0, 0], 16)}, 4)
    assert split["verdict"] == "uncertain" and {split["phase"], split["runner_up"]} == {0, 2}
    clear = D.vote_phase({"downbeats": np.tile([1.0, 0, 0, 0], 16),
                          "second_tracker": np.tile([1.0, 0, 0, 0], 16)}, 4)
    assert clear["verdict"] == "certain" and clear["phase"] == 0 and clear["certainty"] == 1.0
    assert D.decide_phase(beats, 4, 22050)["verdict"] == "uncertain"
