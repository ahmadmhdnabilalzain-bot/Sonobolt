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


def test_a_take_that_holds_the_drums_is_refused_and_one_that_does_not_is_not():
    dirty = take_clean.measure(tone(4) + 0.5 * drums(4), drums(4), RATE, BPM)
    assert dirty["state"] == "fault" and dirty["share"] > 0.02 and 3 <= dirty["hits_per_bar"] <= 4
    clean = take_clean.measure(tone(4), drums(4), RATE, BPM)
    assert clean["state"] == "ok" and clean["hits_per_bar"] == 0


def test_the_drums_left_where_the_take_is_silent_are_found():
    gaps = tone(4)
    gaps[BAR:3 * BAR] = 0.0
    got = take_clean.measure(gaps + 0.15 * drums(4), drums(4), RATE, BPM)
    assert got["quiet_share"] > 0.35 and got["state"] == "fault"


def test_the_grades_are_those_of_the_checks_two_rows():
    from types import SimpleNamespace as Stub

    from djai.lean.producer import checks

    for quiet, row in ((False, checks._old_drums), (True, checks._old_drums_quiet)):
        for share in (0.0, 0.009, 0.015, 0.03, 0.2, 0.4):
            for under in (-50.0, -35.0, -31.0, -25.0, -10.0):
                one = Stub(_takes={("left", quiet): [(share, under, 1, {"name": "t"}, {}, 0.0, [])]}, takes=[], score={},
                           tracks=lambda wanted: [], material=None)
                assert take_clean.grade(share, under, quiet) == row(one).state, (quiet, share, under)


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


def test_a_take_too_short_for_the_checks_reading_is_laid_end_to_end_until_it_reads():
    sparse = drums(4)
    for k in range(16):
        if k % 4:                                            # one hit a bar, as where only a snare lies above the kick
            sparse[k * BAR // 4:(k + 1) * BAR // 4] = 0.0
    material = song(set())
    material.take = lambda part, a, b, bpm, stretch=1, pitch=0: np.stack(
        [x := (sparse if part == "drums" else tone(4) + 0.5 * sparse)[int((a - 1) * BAR):int((b - 1) * BAR)], x], 1)
    assert take_clean.take_drums(material, "voice", 2, 3)["state"] == "fault"


def test_a_take_is_judged_as_it_will_be_played_with_its_high_pass():
    kick = np.zeros(4 * BAR, np.float32)
    t = np.arange(3000) / RATE
    for k in range(16):                                      # a low thump on every beat: what a high-pass takes away
        kick[k * BAR // 4 + 700:k * BAR // 4 + 3700] = (0.5 * np.sin(2 * np.pi * 170 * t) * np.exp(-t * 40)).astype(np.float32)
    material = song(set())
    material.take = lambda part, a, b, bpm, stretch=1, pitch=0: np.stack(
        [x := (kick if part == "drums" else tone(4, 1500) + kick)[int((a - 1) * BAR):int((b - 1) * BAR)], x], 1)
    assert take_clean.take_drums(material, "voice", 1, 5)["state"] == "fault"
    assert take_clean.take_drums(material, "voice", 1, 5, highpass=800)["state"] == "ok"
    assert take_clean.clean_take(material, "voice", 1, 5) is None and take_clean.clean_take(material, "voice", 1, 5, highpass=800) == (1, 5)


def test_unless_told_the_high_pass_a_take_is_read_raw_and_as_the_hook_is_played_and_the_worse_counts(monkeypatch):
    # the check's reading is all or nothing at 60 % of the hits, so a take can read 0 % raw and 5 % through the hook's high-pass
    material = song(set())
    raw = np.tile(material.take("voice", 1, 5, BPM).mean(axis=1), 1)
    reads = lambda take, *a: {"state": "ok" if np.allclose(take, raw) else "fault", "share": 0.0, "quiet_share": None}
    monkeypatch.setattr(take_clean, "measure", reads)
    assert take_clean.take_drums(material, "voice", 1, 5)["state"] == "fault"
    assert take_clean.take_drums(material, "voice", 1, 5, highpass=0)["state"] == "fault"      # no filter: the same two readings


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
    assert take_clean.judge(song(set()), "voice", 1, 5, played=[x + 0.030 / 2 for x in old]) | {"share": 0, "under_db": 0,
                            "quiet_share": 0} == {"state": "ok", "share": 0, "quiet_share": 0, "under_db": 0, "hits_per_bar": 0, "flams": 0}
