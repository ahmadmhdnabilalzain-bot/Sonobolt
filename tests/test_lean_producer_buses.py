"""Buses (DJAI-683): a score's bus may move like a track, and a style's own bus table reaches the studio's bus."""
import dataclasses

import numpy as np
import pytest
from scipy.signal import butter, sosfiltfilt

from djai.lean.producer import score as sc
from djai.lean.producer import styles
from djai.lean.producer.render import _bus_moved, render
from djai.lean.producer.render_parts import Clock
from test_lean_producer_render import BPM, RATE, SONG, cache, quick, rms, sections, stand_in_sounds  # noqa: F401  (fixtures)

BAR = 240 * RATE / BPM
SWEEP = [[9, 20], [13, 3000, "slow"], [13, 20, "hold"]]


def remix(bus=None, **pad):
    """A bass and a pad all through, in a bus of their own when ``bus`` names what it holds."""
    tracks = [{"name": "bass", "sound": "standin.bass", "strip": [], "duck": {},
               "play": [{"notes": [[1, 1, 16, "A1", 0.9]], "bars": 1, "from": 1, "to": 17}]},
              {"name": "pad", "sound": "standin.pad", "strip": [], "duck": {}, **pad,
               "play": [{"notes": [[1, 1, 16, "A3", 0.8]], "bars": 1, "from": 1, "to": 17}]}]
    score = {"bpm": BPM, "bars": 16, "key": "A minor", "sections": sections(("drop", 1, 17)), "tracks": tracks}
    if bus is not None:
        score["buses"] = {"music": {"tracks": ["bass", "pad"], **bus}}
    return score


def bars(x, a, b):
    return x[int((a - 1) * BAR) + 2000:int((b - 1) * BAR) - 2000]


def lows_under_the_rest(x):
    low = sosfiltfilt(butter(4, 150, "lowpass", fs=RATE, output="sos"), x.mean(axis=1))
    high = sosfiltfilt(butter(4, 500, "highpass", fs=RATE, output="sos"), x.mean(axis=1))
    return 20 * np.log10(rms(low) / rms(high))


def test_a_bus_moves_level_filter_and_width_and_says_what_it_cannot():
    for moves in ({"highpass": SWEEP}, {"lowpass": [[1, 500]]}, {"width": [[1, 0]]}, {"level": [[1, -6]]}):
        assert sc.check(remix({"moves": moves}), SONG.facts()) == [], moves
    for moves, said in (({"hall": [[1, -6]]}, "a track's to move"), ({"pan": [[1, 1]]}, "a track's to move"),
                        ({"highpass": [[1, 5]]}, "highpass"), ({"level": [[9, 0], [2, 0]]}, "back in time"), ([1], "moves are")):
        wrong = sc.check(remix({"moves": moves}), SONG.facts())
        assert any(w.startswith("bus 'music':") and said in w for w in wrong), (moves, wrong)


def test_a_bus_with_no_move_and_moves_that_do_nothing_give_the_same_mix(quick, cache):
    still = {"highpass": [[1, 10]], "lowpass": [[1, 20000]], "width": [[1, 1]], "level": [[1, 0]]}
    plain, idle = render(remix({}), SONG, cache=cache), render(remix({"moves": still}), SONG, cache=cache)
    assert np.array_equal(plain.mix, idle.mix)


def test_a_sweep_closes_the_bus_through_the_build_and_opens_it_again(quick, cache):
    plain, swept = render(remix({}), SONG, cache=cache), render(remix({"moves": {"highpass": SWEEP}}), SONG, cache=cache)
    gone = [lows_under_the_rest(bars(swept.into, a, a + 1)) - lows_under_the_rest(bars(plain.into, a, a + 1)) for a in (4, 11, 12, 14)]
    # open before it, closing as the frequency climbs (about 200 Hz in bar 11, 1500 in bar 12), open again after it
    assert abs(gone[0]) < 0.5 and gone[1] < -10 and gone[2] < gone[1] - 10 and abs(gone[3]) < 0.5
    usual = np.abs(np.diff(bars(plain.into, 9, 15)[:, 0])).max()
    assert np.abs(np.diff(bars(swept.into, 9, 15)[:, 0])).max() < 1.5 * usual           # the sweep itself: 1.35 at most
    back = int(12 * BAR)
    assert np.abs(np.diff(swept.into[back - 2000:back + 2000, 0])).max() < 1.05 * usual  # no click where it jumps back


@pytest.mark.parametrize("phase", [0.0, 0.25, 0.5, 0.75])            # where in the note's cycle the beat falls
def test_the_lows_come_back_on_the_beat_without_a_thump(phase):
    clock, n = Clock(128, RATE), Clock(128, RATE).frame(15)
    beat = clock.frame(13)
    note = 0.3 * np.sin(2 * np.pi * (55 * (np.arange(n) - beat) / RATE + phase))        # a held bass note
    x = np.repeat(note[:, None], 2, axis=1).astype(np.float32)
    y = _bus_moved({"highpass": [[9, 20], [13, 800, "slow"], [13, 20, "hold"]]}, x.copy(), np.arange(n), clock)
    ms = lambda a, b: slice(beat + int(a * RATE / 1000), beat + int(b * RATE / 1000))    # noqa: E731
    assert np.abs(y[ms(-200, -40)]).max() < 0.001                                       # gone until just before
    assert np.array_equal(y[ms(5, 500)], x[ms(5, 500)])                                 # the untouched note, 5 ms after the beat
    assert np.abs(y[ms(0, 5)] - x[ms(0, 5)]).max() < 0.05 * 0.3                         # and all but there on it
    assert np.abs(np.diff(y[ms(-40, 60), 0])).max() < 1.05 * np.abs(np.diff(x[ms(-40, 60), 0])).max()
    low = sosfiltfilt(butter(4, 35, "lowpass", fs=RATE, output="sos"), y[:, 0])
    assert np.abs(low[ms(-50, 80)]).max() < 0.15 * 0.3              # a clean 25 ms fade-in of this note gives 0.10; a snap, 0.4


def test_a_level_move_takes_the_sends_with_it_and_is_heard_as_written(quick, cache):
    got = render(remix({"moves": {"level": [[9, 0], [9, -60, "hold"]]}}, sends={"hall": -6}), SONG, cache=cache)
    assert rms(bars(got.mix, 14, 17)) < 0.002 * rms(bars(got.mix, 4, 8))                # the hall with it, once it has rung out


def test_width_brings_the_bus_to_the_middle(quick, cache):
    score = remix({"moves": {"width": [[9, 1], [9, 0, "hold"]]}}, pan=0.6, sends={})
    got = render(score, SONG, cache=cache)
    side = lambda x: rms(x[:, 0] - x[:, 1])                                             # noqa: E731
    assert side(bars(got.into, 10, 16)) < 0.01 * side(bars(got.into, 2, 8))


def drums():
    play = lambda p: [{"pattern": p, "from": 1, "to": 17}]                              # noqa: E731
    return {"bpm": BPM, "bars": 16, "key": "A minor", "style": "club", "sections": sections(("drop", 1, 17)),
            "tracks": [{"name": "kick", "sound": "standin.kick", "play": play("X...X...X...X...")},
                       {"name": "hats", "sound": "standin.hat", "play": play("..x...x...x...x.")}]}


def test_a_styles_own_bus_table_takes_the_desks_place(quick, cache, monkeypatch):
    usual = styles.style
    asked = render(drums(), SONG, cache=cache)
    monkeypatch.setattr(styles, "style", lambda name, variant=None: dataclasses.replace(usual(name, variant), buses={}))
    assert np.array_equal(render(drums(), SONG, cache=cache).mix, asked.mix)            # no table: as it was
    table = [{"kind": "eq", "highpass": 2000, "highpass_slope": 24}]
    monkeypatch.setattr(styles, "style", lambda name, variant=None: dataclasses.replace(usual(name, variant), buses={"drums": table}))
    got = render(drums(), SONG, cache=cache)
    assert lows_under_the_rest(got.into) < lows_under_the_rest(asked.into) - 20


def test_a_style_file_may_hold_bus_tables_and_wrong_ones_are_named():
    text = (styles.FOLDER / "amapiano.toml").read_text(encoding="utf-8")
    if "[drum_bus]" in text:                                        # the amapiano style writes its own once it is joined
        text = text[:text.index("[drum_bus]")] + text[text.index("[rules]"):]
    table = '\n[drum_bus]\nstrip = [{kind = "clip", relative = true, ceiling_db = -2, knee_db = 2}, {kind = "compressor", ratio = 3.0}]\n'
    assert styles.problems(text + table) == []
    for wrong, said in (('\n[drum_bus]\nstrip = [{kind = "squash"}]\n', "drum_bus:"), ('\n[music_bus]\nstrip = []\n', "music_bus:"),
                        ('\n[bass_bus]\nstrip = [{kind = "eq"}]\nlevel = 2\n', "bass_bus:"),
                        ('\n[fx_bus]\nstrip = [{kind = "eq"}]\n', "fx_bus: nothing reads it")):
        assert any(said in w for w in styles.problems(text + wrong)), wrong
