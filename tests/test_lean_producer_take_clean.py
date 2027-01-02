"""What of the song's old drums is left in a take, and where a clean repeat of it stands. Made audio only."""
from types import SimpleNamespace

import numpy as np

from djai.lean.producer import take_clean

RATE, BPM = 44100, 120                      # a bar is 2 s
BAR = 2 * RATE


def drums(bars: int) -> np.ndarray:
    """A noise hit on every beat."""
    out = np.zeros(bars * BAR, np.float32)
    rng = np.random.default_rng(1)
    for k in range(bars * 4):
        at = k * BAR // 4 + 700
        out[at:at + 900] += (rng.standard_normal(900) * np.exp(-np.arange(900) / 150) * 0.4).astype(np.float32)
    return out


def tone(bars: int, hz: float = 330) -> np.ndarray:
    t = np.arange(bars * BAR) / RATE
    return (0.2 * np.sin(2 * np.pi * hz * t + 3 * np.sin(2 * np.pi * 5 * t))).astype(np.float32)


def made(take: np.ndarray, hits: np.ndarray):
    """A material whose voice part is ``take`` and whose drum part is ``hits``."""
    material = song(set())
    material.take = lambda part, a, b, bpm, stretch=1, pitch=0: np.stack(
        [x := (hits if part == "drums" else take)[int((a - 1) * BAR):int((b - 1) * BAR)], x], 1)
    return material


def test_a_take_that_holds_the_drums_is_refused_and_one_that_does_not_is_not():
    dirty = take_clean.judge(made(tone(4) + 0.5 * drums(4), drums(4)), "voice", 1, 5)
    assert dirty["state"] == "fault" and dirty["share"] > 0.02 and dirty["worst_db"] > -6 and 3 <= dirty["hits_per_bar"] <= 4
    clean = take_clean.judge(made(tone(4), drums(4)), "voice", 1, 5)
    assert clean["state"] == "ok" and clean["hits_per_bar"] == 0


def test_the_drums_left_where_the_take_is_silent_are_found():
    gaps = tone(4)
    gaps[BAR:3 * BAR] = 0.0
    got = take_clean.judge(made(gaps + 0.15 * drums(4), drums(4)), "voice", 1, 5)
    assert got["quiet_share"] > 0.35 and got["state"] == "fault"


def song(dirty_bars: set[int], bars: int = 16, other_notes: set[int] = frozenset(), **seen):
    """A made material: the voice part holds the drums in ``dirty_bars`` (from 1) and another note in ``other_notes``."""
    voice = tone(bars)
    for k in other_notes:
        voice[(k - 1) * BAR:k * BAR] = tone(1, 466)
    hit = drums(bars)
    for k in dirty_bars:
        voice[(k - 1) * BAR:k * BAR] += 0.5 * hit[(k - 1) * BAR:k * BAR]
    parts = {"voice": voice, "drums": hit}

    def take(part, a, b, bpm, stretch=1, pitch=0):
        x = parts[part][int((a - 1) * BAR):int((b - 1) * BAR)]
        return np.stack([x, x], 1)

    said = {"lyrics": {"lines": []}, "bar_groups": [], "figure": None, **seen}
    return SimpleNamespace(parts=["voice", "drums"], bars=bars, bpm=BPM, rate=RATE, take=take, **said)


def test_a_dirty_take_is_swapped_for_a_clean_repeat_of_the_same_line():
    lines = {"lines": [{"places": [[1, 3], [5, 7], [9, 11]]}]}
    material = song({1, 2, 3, 4}, lyrics=lines)
    assert take_clean.take_drums(material, "voice", 1, 3)["state"] == "fault"        # 2 bars: read with what is around them
    assert take_clean.clean_take(material, "voice", 1, 3) in {(5, 7), (9, 11)}
    assert take_clean.clean_take(material, "voice", 9.5, 10.5) == (9.5, 10.5)        # a clean take stays where it is


def test_a_dirty_take_with_no_clean_repeat_is_not_offered():
    material = song(set(range(1, 17)), lyrics={"lines": [{"places": [[1, 3], [5, 7]]}]})
    assert take_clean.clean_take(material, "voice", 1, 3) is None
    assert take_clean.clean_take(song({1, 2, 3, 4}), "voice", 1, 3) is None          # nothing known to repeat it


def test_a_place_with_other_notes_is_no_repeat_however_clean():
    lines = {"lines": [{"places": [[1, 3], [5, 7], [9, 11]]}]}
    assert take_clean.clean_take(song({1, 2}, other_notes={5, 6}, lyrics=lines), "voice", 1, 3) == (9, 11)
    assert take_clean.clean_take(song({1, 2}, other_notes={5, 6, 9, 10}, lyrics=lines), "voice", 1, 3) is None


def test_a_take_with_too_few_hits_for_the_checks_reading_is_judged_by_its_share(monkeypatch):
    from djai.lean.producer import checks

    seen = []
    monkeypatch.setattr(checks, "old_heard", lambda x, d, mix, **k: seen.append(len(x)))
    dirty = song({2}, bars=16)                                   # only bar 2 holds the drums: 4 hits, too few to be told
    got = take_clean.judge(dirty, "voice", 2, 3)
    assert got["state"] == "fault" and got["hits_per_bar"] >= 3 and got["worst_db"] is None
    assert take_clean.judge(dirty, "voice", 3, 4)["state"] == "ok"
    assert seen == []                                            # no copies of the take and no neighbours are read for it


def test_the_check_is_given_the_take_as_its_track_plays_it(monkeypatch):
    from djai.lean.producer import checks

    seen = []
    monkeypatch.setattr(checks, "old_heard", lambda x, d, mix, **k: seen.append(float(np.abs(x).max())) or
                        {"state": "ok", "read": 16, "over": 0, "worst_db": -99.0, "first_s": None, "at": []})
    material = made(drums(4), drums(4))                                      # noise hits alone: a high cut takes nearly all
    take_clean.take_drums(material, "voice", 1, 5)
    take_clean.take_drums(material, "voice", 1, 5, highpass=2000)
    assert seen[1] < seen[0]


def test_the_share_is_read_raw_and_as_the_hook_is_played_and_the_more_counts(monkeypatch):
    # the leftover reading is all or nothing at 60 % of the hits, so a take can read 0 % raw and 5 % through the hook's high-pass
    material = song(set())
    raw = np.tile(material.take("voice", 1, 5, BPM).mean(axis=1), 1)
    monkeypatch.setattr(take_clean, "measure", lambda take, *a: {"share": 0.0 if np.allclose(take, raw) else 0.05,
                                                                 "quiet_share": None, "under_db": None})
    assert take_clean.take_drums(material, "voice", 1, 5)["share"] == 0.05


def test_a_repeat_lies_whole_bars_away_so_the_take_keeps_its_place_in_the_bar():
    lines = {"lines": [{"places": [[1, 3], [4.98, 6.98], [9.04, 11.04]]}]}    # lines are sung a little early or late
    material = song({1, 2}, lyrics=lines)
    assert take_clean.repeats(material, 1, 3) == [(5, 7), (9, 11)]
    assert take_clean.repeats(material, 1.25, 2.25) == [(5.25, 6.25), (9.25, 10.25)]


def test_the_takes_own_filters_are_applied_and_what_only_changes_its_level_is_not():
    material = song(set())
    low = drums(4)
    material.take = lambda part, a, b, bpm, stretch=1, pitch=0: np.stack(
        [x := (low if part == "drums" else tone(4, 5000) + 0.5 * low)[int((a - 1) * BAR):int((b - 1) * BAR)], x], 1)
    assert take_clean.judge(material, "voice", 1, 5)["state"] == "fault"
    cut = [{"kind": "eq", "highpass": 2000, "highpass_slope": 24, "lowpass": 2500}, {"kind": "compressor", "ratio": 4}]
    assert take_clean.judge(material, "voice", 1, 5, filters=cut)["share"] != take_clean.judge(material, "voice", 1, 5)["share"]
    assert (take_clean.judge(material, "voice", 1, 5, filters=[{"kind": "compressor", "ratio": 4}])
            == take_clean.judge(material, "voice", 1, 5))


def test_old_hits_just_beside_the_new_ones_are_counted_as_flams():
    material = song({1, 2, 3, 4})
    old = [1 + (k * 0.5 + 700 / RATE) / 2 for k in range(16)]          # where the old hits stand, in song bars
    beside = take_clean.judge(material, "voice", 1, 5, played=[x + 0.030 / 2 for x in old])
    assert beside["flams"] >= 8 and beside["state"] == "fault"
    assert take_clean.judge(material, "voice", 1, 5, played=old)["flams"] == 0                  # on top of them: no flam
    assert take_clean.judge(material, "voice", 1, 5, played=[x + 0.2 for x in old])["flams"] == 0
    clean = take_clean.judge(song(set()), "voice", 1, 5, played=[x + 0.030 / 2 for x in old])
    assert (clean["state"], clean["flams"], clean["hits_per_bar"]) == ("ok", 0, 0)


def test_a_take_is_refused_by_what_the_check_can_hear_not_by_its_share(monkeypatch):
    from djai.lean.producer import checks

    said = {"state": "fault", "read": 16, "over": 8, "worst_db": -2.0, "first_s": 0.0, "at": [0.1 * k for k in range(8)]}
    monkeypatch.setattr(checks, "old_heard", lambda *a, **k: dict(said), raising=False)
    got = take_clean.judge(song(set()), "voice", 1, 5)                      # no leftover the wave reading can find
    assert got["state"] == "fault" and got["worst_db"] == -2.0 and got["hits_per_bar"] == 2
    said.update(state="ok", over=0, worst_db=-40.0, at=[])
    assert take_clean.judge(song({1, 2, 3, 4}), "voice", 1, 5)["state"] == "ok"


def test_of_two_clean_places_the_one_where_the_drums_are_furthest_under_is_taken(monkeypatch):
    lines = {"lines": [{"places": [[1, 3], [5, 7], [9, 11]]}]}
    worst = {1: -2.0, 5: -25.0, 9: -50.0}
    monkeypatch.setattr(take_clean, "take_drums", lambda m, part, a, b, highpass=None:
                        {"state": "fault" if a < 5 else "ok", "share": 0.0, "worst_db": worst[int(a)]})
    assert take_clean.clean_take(song(set(), lyrics=lines), "voice", 1, 3) == (9, 11)


def refused(fault_unless):
    """A reading that refuses a take unless ``fault_unless(a, highpass)``."""
    return lambda m, part, a, b, highpass=None: {"state": "ok" if fault_unless(a, highpass or 0) else "fault", "worst_db": -30.0}


def test_a_voice_take_that_fails_is_cleaned_then_another_return_is_taken_then_it_is_left_out(monkeypatch):
    material = song(set(), lyrics={"lines": [{"places": [[1, 3], [5, 7]]}]})
    said = lambda: take_clean.voice_take(material, 1, 3)
    monkeypatch.setattr(take_clean, "take_drums", refused(lambda a, hz: True))
    assert (said()["take"], said()["highpass"]) == ((1, 3), None)
    monkeypatch.setattr(take_clean, "take_drums", refused(lambda a, hz: hz >= 180))          # clean once its lows are off
    assert (said()["take"], said()["highpass"]) == ((1, 3), 180)
    monkeypatch.setattr(take_clean, "take_drums", refused(lambda a, hz: a == 5))             # the same line, sung again
    assert (said()["take"], said()["highpass"]) == ((5, 7), None) and "bars 5-7" in said()["why"]
    monkeypatch.setattr(take_clean, "take_drums", refused(lambda a, hz: False))
    assert said()["take"] is None and "leave the line out" in said()["why"]


def test_a_voice_take_that_only_draws_a_remark_is_kept(monkeypatch):
    monkeypatch.setattr(take_clean, "take_drums", lambda *a, **k: {"state": "unsure", "worst_db": -12.0})
    assert take_clean.voice_take(song(set()), 1, 3)["take"] == (1, 3)
