"""Does the render do what the score says? One small score per promise of ``score.py`` and docs/PRODUCER-AGENT.md.

Each test measures the promise in the rendered sound (frames, cents, dB in a band) and holds a second case beside it that
must measure differently, so that the measurement can fail. Made-up material, the studio's own made sounds, nothing from
any song. Times are at 150 BPM: a sixteenth is 4410 frames (0.1 s), a bar 70560. A red test here is a finding about the
render or the score's words; it is not to be softened.
"""
import types

import numpy as np
import pytest

from djai.lean.booth.song import DeckSong
from djai.lean.producer import devices, styles
from djai.lean.producer import score as sc
from djai.lean.producer import sound_registry as reg
from djai.lean.producer.render import Cache, render
from djai.lean.producer.render_loud import measure
from djai.lean.producer.render_mix import loudness

RATE, BPM, BAR, STEP, BEAT = 44100, 150.0, 70560, 4410, 17640


# ---------------------------------------------------------------- the made-up song
def _sine(hz, n, amp=0.2):
    return amp * np.sin(2 * np.pi * hz * np.arange(n) / RATE)


def _stereo(left, right=None):
    return np.stack((left, left if right is None else right), axis=1).astype(np.float32)


class Song:
    """``music``: 80 + 2000 Hz. ``melody``: 440 left, 660 right. ``bass``: a click 500 frames into every song beat.
    ``drums``: every second sixteenth a fifth of a sixteenth late. ``voice`` (chops): beat k of the song is 150 + 25 k Hz."""
    rate, bpm, bars, key, cents = RATE, BPM, 16, "A minor", 0
    parts = ("voice", "music", "melody", "bass", "drums")
    chords, sections, words = [], [], []
    tunes = {"hook": types.SimpleNamespace(bars=1, notes=[[1, 1, 4, "E4", 0.9], [1, 6, 1, "A4", 0.3], [1, 9, 4, "C5", 0.8]])}

    def __init__(self):
        beats = np.concatenate([_sine(150 + 25 * k, BEAT, 0.3) for k in range(self.bars * 4)])
        voice, none = _stereo(beats), np.zeros((len(beats), 2), np.float32)
        audio = {"mix": voice, "instrumental": none, "beat_bass": none, "vocals": voice, "other": none, "bass": none, "drums": none}
        self.song = DeckSong("0", BPM, 0, self.bars, audio)
        self.asked = []

    def facts(self):
        return {"bars": self.bars, "parts": self.parts, "tunes": list(self.tunes)}

    def take(self, part, a, b, bpm, stretch=1, pitch=0):
        self.asked.append((part, a, b, bpm, stretch, pitch))
        n = int(round((b - a) * stretch * 4 * 60 * RATE / bpm))
        if part == "music":
            return _stereo(_sine(80, n) + _sine(2000, n))
        if part == "melody":
            return _stereo(_sine(440, n), _sine(660, n))
        x = np.zeros((n, 2), np.float32)
        if part == "bass":
            for at in range(500, n - 300, int(round(60 * RATE / bpm * stretch))):
                x[at:at + 300] = 0.5 * np.exp(-np.arange(300) / 40)[:, None]
        if part == "drums":
            for k in range(int((b - a) * 16)):
                at = int(round((k + 0.2 * (k % 2)) * 15 * RATE / bpm))
                x[at:at + 200] = 0.5 * np.exp(-np.arange(len(x[at:at + 200])) / 40)[:, None]
        return x


SONG = Song()


# ---------------------------------------------------------------- scores, renders, rulers
def sheet(*tracks, bars=4, **more):
    return {"bpm": BPM, "bars": bars, "key": "A minor", "sections": [{"name": "a", "kind": "drop", "from": 1, "to": bars + 1,
            "energy": 0.9}], "tracks": list(tracks), **more}


def hit(name, sound, pattern, a=1, b=2, **more):
    return {"name": name, "sound": sound, "strip": [], "play": [{"pattern": pattern, "from": a, "to": b}], **more}


def notes(name, sound, rows, a=1, b=2, bars=1, **more):
    return {"name": name, "sound": sound, "strip": [], "play": [{"notes": rows, "bars": bars, "from": a, "to": b}], **more}


def take(name, part, bars=4, at=1, strip=(), **more):
    play = {k: more.pop(k) for k in ("fade", "gain", "stretch", "pitch") if k in more}
    return {"name": name, "part": part, **({} if strip is None else {"strip": list(strip)}),
            "play": [{"take": [1, 1 + bars], "at": at, **play}], **more}


ONE_HIT = "x..............."


@pytest.fixture
def play(monkeypatch):
    """Render afresh. A score has 16 bars or more; here the limit is lowered so that short ones keep the file quick."""
    monkeypatch.setattr(sc, "BARS", (1, 400))
    return lambda score, song=SONG, **how: render(score, song, cache=Cache(), workers=1, **how)


@pytest.fixture
def flat(monkeypatch):
    """The master taken out (it compresses, limits and levels the whole), so that the desk before it can be measured."""
    monkeypatch.setattr(devices, "master", lambda name, **asked: devices.strip("eq"))


def onsets(x, quiet=200):
    """Frames where sound begins after at least ``quiet`` frames of none."""
    loud = np.flatnonzero(np.abs(x).reshape(len(x), -1).max(axis=1) > 1e-4 * max(float(np.abs(x).max()), 1e-9))
    return [] if not len(loud) else [int(loud[0]), *(int(b) for a, b in zip(loud, loud[1:]) if b - a > quiet)]


def db(x):
    return 10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-20)


def tone(x, hz):
    """Level in dB of the sine at ``hz`` in ``x`` (one channel, Hann window)."""
    w = np.hanning(len(x))
    t = np.arange(len(x)) / RATE
    return 20 * np.log10(2 * abs(np.sum(x * w * np.exp(-2j * np.pi * hz * t))) / w.sum() + 1e-12)


def pitch(x, low=30.0, high=5000.0):
    """The strongest frequency in ``x`` between ``low`` and ``high``, to a fraction of a bin."""
    spec = np.log(np.abs(np.fft.rfft(x * np.hanning(len(x)), 1 << 19)) + 1e-12)
    hz = RATE / (1 << 19)
    k = int(low / hz) + int(np.argmax(spec[int(low / hz):int(high / hz)]))
    a, b, c = spec[k - 1:k + 2]
    return (k + 0.5 * (a - c) / (a - 2 * b + c)) * hz


def cents(got, want):
    return 1200 * np.log2(got / want)


def bar(n):
    return int(round((n - 1) * BAR))


# ---------------------------------------------------------------- the score is taken at all
def test_a_score_with_a_strip_can_be_checked():
    """PRODUCER-AGENT.md: ``devices.problems(chain)`` says what is wrong with a score's "strip"."""
    def check(strip):
        return sc.check(sheet(hit("a", "perc.clave", ONE_HIT, strip=strip), bars=16))

    assert check([]) == []
    assert check([{"kind": "eq", "highpass": 100}]) == []
    assert check([{"kind": "no such device"}])


# ---------------------------------------------------------------- where hits fall
@pytest.mark.parametrize("length,places", [(16, (0, 3, 7, 15)), (12, (0, 3, 5, 11)), (24, (0, 5, 13, 23)), (32, (0, 5, 17, 31))])
def test_a_pattern_of_any_length_puts_its_characters_evenly_in_the_bar(play, length, places):
    pattern = "".join("x" if i in places else "." for i in range(length))
    got = onsets(play(sheet(hit("a", "perc.clave", pattern, 2, 3), bars=3)).tracks["a"])
    want = [bar(2) + round(i * BAR / length) for i in places]
    assert len(got) == len(want) and np.abs(np.subtract(got, want)).max() <= 2
    if length != 16:                                                    # read as sixteenths they would lie elsewhere
        assert np.abs(np.subtract(got, [bar(2) + i * STEP for i in places])).max() > 400


def test_velocity_marks_are_louder_and_softer_and_to_is_not_played(play):
    x = play(sheet(hit("a", "perc.clave", "X...x...o...g...", 1, 2), bars=3)).tracks["a"]
    peaks = [float(np.abs(x[i * BEAT:(i + 1) * BEAT]).max()) for i in range(4)]
    assert peaks == sorted(peaks, reverse=True) and peaks[0] > 2 * peaks[3]
    assert not x[BAR:].any()                                            # from 1 to 2: bar 2 is not in it
    assert play(sheet(hit("a", "perc.clave", ONE_HIT, 1, 3), bars=3)).tracks["a"][BAR:2 * BAR].any()


def test_single_hits_lie_at_their_step_and_repeat_with_the_clip(play):
    track = {"name": "a", "sound": "perc.clave", "strip": [],
             "play": [{"hits": [[1, 4.5, 1.0], [2, 16, 0.8]], "bars": 2, "from": 1, "to": 5}]}
    got = onsets(play(sheet(track)).tracks["a"])
    want = [round(3.5 * STEP), BAR + 15 * STEP, 2 * BAR + round(3.5 * STEP), 3 * BAR + 15 * STEP]
    assert len(got) == 4 and np.abs(np.subtract(got, want)).max() <= 2


def test_semitones_of_a_hit_move_its_pitch_and_nothing_else(play):
    track = {"name": "a", "sound": "perc.woodblock", "strip": [],
             "play": [{"hits": [[1, 1, 0.9], [2, 1, 0.9, 7], [3, 1, 0.9, -12], [4, 1, 0.9, 0.5]], "bars": 4, "from": 1, "to": 5}]}
    x = play(sheet(track)).tracks["a"][:, 0]
    base = pitch(x[:8000], 300)
    got = [cents(pitch(x[bar(n):bar(n) + 8000], 150), base) for n in (2, 3, 4)]
    assert got == pytest.approx([700, -1200, 50], abs=15)
    assert np.abs(np.subtract(onsets(x[:, None]), [bar(n) for n in (1, 2, 3, 4)])).max() <= 3


def test_swing_brings_every_second_sixteenth_late(play):
    for swing in (0.0, 0.4):
        plain = onsets(play(sheet(hit("a", "perc.clave", "x.x.............", swing=swing))).tracks["a"])
        assert np.abs(np.subtract(plain, [0, 2 * STEP])).max() <= 2      # the first of two stays
        x = play(sheet(hit("a", "perc.clave", ".x.x............", swing=swing))).tracks["a"]
        assert np.abs(np.subtract(onsets(x), [STEP + swing * STEP, 3 * STEP + swing * STEP])).max() <= 2


@pytest.mark.parametrize("groove", [0.0, 0.5, 1.0])
def test_groove_moves_hits_to_where_the_drummer_of_the_song_puts_them(play, groove):
    late = 0.2 * STEP * groove                                          # the made-up drummer: every second one 20 ms behind
    on = onsets(play(sheet(hit("a", "perc.clave", "x...x...........", groove=groove))).tracks["a"])
    assert on == pytest.approx([0, 4 * STEP], abs=70)                    # the drummer is read in steps of 1 ms
    off = onsets(play(sheet(hit("a", "perc.clave", ".x...x..........", groove=groove))).tracks["a"])
    assert off == pytest.approx([STEP + late, 5 * STEP + late], abs=70)


def test_choke_cuts_what_still_rings_of_its_group(play):
    def open_hat(**choke):
        got = play(sheet(hit("open", "hat.open", ONE_HIT, **choke), hit("shut", "hat.tight", "....x...........", **choke)))
        return got.tracks["open"] * 10 ** (-got.report["tracks"]["open"]["balance_db"] / 20)    # the balance taken off

    at = 4 * STEP
    free, cut = open_hat(), open_hat(choke="hats")
    assert db(free[at + 200:at + STEP]) > -50 and not cut[at + 1:].any()
    assert np.allclose(cut[: at - 200], free[: at - 200], rtol=0.01, atol=1e-5)


def test_choke_cuts_the_hit_before_it_on_the_same_track(play):
    track = {"name": "a", "sound": "perc.woodblock", "strip": [],
             "play": [{"hits": [[1, 1, 1.0], [1, 2, 1.0, -12]], "bars": 1, "from": 1, "to": 2}]}
    free = play(sheet(track)).tracks["a"][:, 0]
    cut = play(sheet({**track, "choke": "h"})).tracks["a"][:, 0]
    first, after = pitch(free[:4000], 300), slice(STEP + 100, STEP + 3000)
    assert tone(cut[after], first) - tone(cut[after], first / 2) < tone(free[after], first) - tone(free[after], first / 2) - 20


# ---------------------------------------------------------------- pitch
def test_quarter_tones_and_the_score_tuning(play):
    rows = [[1, 1, 16, "E2", 0.9], [2, 1, 16, "E2-50", 0.9], [3, 1, 16, "E2+50", 0.9]]
    for tuning in (0, -12):
        x = play(sheet(notes("a", "bass.sub", rows, 1, 4, 3), cents=tuning)).tracks["a"][:, 0]
        got = [cents(pitch(x[bar(n) + 8000:bar(n) + 60000], 60, 110), 82.4069) for n in (1, 2, 3)]
        assert got == pytest.approx([tuning, tuning - 50, tuning + 50], abs=4)


def test_everything_new_with_a_note_follows_the_score_cents_a_drum_too(play):
    """"Everything new that has a note follows it, a drum with a note too": by the drum's own tuning, not by playing the
    hit slower, which would also stretch it."""
    def wood(tuning):
        x = play(sheet(hit("a", "perc.woodblock", ONE_HIT), cents=tuning)).tracks["a"][:20000, 0]
        return pitch(x[:8000], 300), int(np.flatnonzero(np.abs(x) > 1e-3 * np.abs(x).max())[-1])

    (low, low_end), (plain, plain_end) = wood(-40), wood(0)
    assert cents(low, plain) == pytest.approx(-40, abs=8)
    assert abs(low_end - plain_end) < 0.01 * plain_end                   # resampled by 40 cents it would last 2.3 % longer


def test_a_tune_comes_in_the_new_key_octave_and_tempo(play):
    def hook(key="A minor", **how):
        track = {"name": "a", "sound": "lead.flute", "strip": [], "values": {"breath": 0},
                 "play": [{"tune": "hook", "from": 1, "to": 2, **how}]}
        return play(sheet(track, key=key)).tracks["a"][:, 0]

    def at(x, step, steps):
        return pitch(x[step * STEP + 1500:(step + steps) * STEP - 200], 200)

    for x, up in ((hook(), 0), (hook("C minor"), 300), (hook(octave=1), 1200)):
        got = [cents(at(x, 0, 4), 329.628), cents(at(x, 5, 1), 440.0), cents(at(x, 8, 4), 523.251)]
        assert got == pytest.approx([up, up, up], abs=15)
    assert db(hook()[5 * STEP + 1000:6 * STEP]) > db(hook(simple=True)[5 * STEP + 1000:6 * STEP]) + 20


def test_a_parameter_of_a_sound_is_heard(play):
    def wood(**values):
        return pitch(play(sheet(hit("a", "perc.woodblock", ONE_HIT, values=values))).tracks["a"][:8000, 0], 200)

    assert cents(wood(tune=5), wood()) == pytest.approx(500, abs=15)


def test_overlapping_notes_both_sound(play):
    def organ(*rows):
        x = play(sheet(notes("a", "keys.organ", [list(r) for r in rows]))).tracks["a"][:, 0]
        return x[5 * STEP:7 * STEP]                                      # where the two overlap

    low, high = (1, 1, 8, "A3", 0.8), (1, 5, 8, "E4", 0.8)
    both = organ(low, high)
    assert tone(both, 220) > tone(organ(low), 220) - 6 and tone(both, 329.63) > tone(organ(high), 329.63) - 6
    assert tone(organ(high), 220) < tone(both, 220) - 40                 # and it would show if one were missing


def test_a_note_that_begins_before_the_last_ended_slides_if_the_sound_says_so(play):
    def first_cycle(length):
        rows = [[1, 1, length, "A1", 0.9], [1, 5, 8, "E2", 0.9]]
        x = play(sheet(notes("a", "bass.sub", rows, values={"glide": 0.3, "drive": 0}, role="lead"))).tracks["a"][4 * STEP:, 0]
        up = np.flatnonzero((x[:-1] <= 0) & (x[1:] > 0)) + 1
        up = up[up > 100]
        return RATE / float(up[1] - up[0])

    assert first_cycle(8) < 70 and first_cycle(4) == pytest.approx(82.4, abs=3)     # sliding up from 55 Hz; not sliding


# ---------------------------------------------------------------- level, duck, balance
def _gain(ducked, plain, at, width=441):
    return db(ducked[at:at + width]) - db(plain[at:at + width])


def _under(play, curve="pump", pattern="x...............", below=None, by=None):
    duck = {"by": "k", "depth_db": 12, "beats": 1, "curve": curve, **({"below": below} if below else {})}
    kick = by or hit("k", "kick.punch", pattern, 2, 3)
    return (play(sheet(kick, take("m", "music", 3, duck=duck))).tracks["m"][:, 0],
            play(sheet(kick, take("m", "music", 3))).tracks["m"][:, 0])


def test_duck_goes_down_by_its_depth_and_is_back_after_its_beats(play):
    ducked, plain = _under(play)
    assert min(_gain(ducked, plain, BAR + i) for i in range(0, BEAT, 441)) == pytest.approx(-12, abs=0.8)
    assert _gain(ducked, plain, BAR + BEAT + 441) == pytest.approx(0, abs=0.5)
    assert _gain(ducked, plain, BAR - 2000) == pytest.approx(0, abs=0.5)


def test_duck_curves_pump_soft_and_gate_have_their_shapes(play):
    got = {}
    for curve in ("pump", "soft", "gate"):
        ducked, plain = _under(play, curve)
        got[curve] = [_gain(ducked, plain, BAR + int(t * BEAT)) for t in (-0.06, 0.02, 0.5, 0.8)]
    before, at_once, half, late = zip(got["pump"], got["soft"], got["gate"])
    assert at_once == pytest.approx((-12, -12, -12), abs=1)
    assert before[0] > -0.5 and before[1] < -2.5 and before[2] > -0.5     # only "soft" leans down before the hit
    assert -11 < half[0] < -2 and late[0] > half[0] + 3                   # "pump": back in a swell
    assert half[2] < -11 and late[2] < -11                                 # "gate": stays down, then back at once


def test_duck_below_takes_only_what_lies_under_the_frequency(play):
    window = slice(BAR + 400, BAR + 4810)
    for below, high in ((200, 0.0), (None, -12.0)):
        ducked, plain = _under(play, "gate", below=below)
        assert tone(ducked[window], 80) - tone(plain[window], 80) < -8
        assert tone(ducked[window], 2000) - tone(plain[window], 2000) == pytest.approx(high, abs=1.5)


@pytest.mark.parametrize("velocity,ducks", [(0.3, False), (0.39, False), (0.4, True), (0.55, True)])
def test_duck_answers_every_hit_that_is_not_a_ghost(play, velocity, ducks):
    """"under every hit of another that is not a ghost (velocity 0.4 and up)"."""
    kick = {"name": "k", "sound": "kick.punch", "strip": [], "play": [{"hits": [[1, 1, velocity]], "bars": 1, "from": 2, "to": 3}]}
    ducked, plain = _under(play, by=kick)
    deepest = min(_gain(ducked, plain, BAR + i) for i in range(0, BEAT, 441))
    assert deepest == pytest.approx(-12 if ducks else 0, abs=1)


def test_duck_follows_the_hits_of_a_part_of_the_song(play):
    clicks = take("k", "bass", 3)
    ducked, plain = _under(play, "gate", by=clicks)
    for beat in (0, 1, 2, 3):
        assert _gain(ducked, plain, BAR + beat * BEAT + 1500) < -10, beat


def test_level_is_decibels_on_top_of_the_balance(play):
    plain, down = (play(sheet(take("m", "music", level=level))).tracks["m"] for level in (0, -9))
    assert db(down) - db(plain) == pytest.approx(-9, abs=0.05)


def test_level_zero_puts_each_role_where_the_style_wants_it(play):
    table = styles.style("house").balance
    got = play(sheet(hit("k", "kick.house", "x...x...x...x...", 1, 5), notes("l", "keys.organ", [[1, 1, 16, "A3", 0.8]], 1, 5,
               role="lead"), style="house"))
    diff = loudness(got.tracks["l"], RATE) - loudness(got.tracks["k"], RATE)
    assert diff == pytest.approx(table["lead"] - table["kick"], abs=0.8)
    assert abs(table["lead"] - table["kick"]) > 2                        # so the measurement could tell "no balance"


# ---------------------------------------------------------------- the strip
def test_a_strip_written_replaces_the_usual_one_and_an_empty_one_is_none(play):
    raw = reg.sounds()["bass.sub"].make([reg.Event(0.0, 16 * STEP / RATE, 33.0, 0.9, 0)], RATE, reg.sounds()["bass.sub"].values())

    def bass(**strip):
        track = notes("a", "bass.sub", [[1, 1, 16, "A1", 0.9]])
        track.pop("strip")
        return play(sheet({**track, **strip})).tracks["a"]

    def against_raw(x):
        a, b = x[1000:60000, 0], raw[1000:60000, 0]
        return db(a - b * (a @ b) / (b @ b)) - db(a)

    assert against_raw(bass(strip=[])) < -60                              # none: the instrument and a gain
    assert against_raw(bass()) > -40                                      # left out: the usual chain of a bass works on it
    low = [play(sheet(take("m", "music", 2, strip=st))).tracks["m"][5000:60000, 0]
           for st in ([], [{"kind": "eq", "highpass": 400}])]
    assert (tone(low[1], 80) - tone(low[1], 2000)) - (tone(low[0], 80) - tone(low[0], 2000)) < -25


# ---------------------------------------------------------------- moves
def _moved(play, **moves):
    return play(sheet(take("m", "music", 4, moves=moves))).tracks["m"][:, 0]


@pytest.mark.parametrize("shape,half,quarter", [("linear", -12, -18), ("scurve", -12, -20.25), ("slow", -18, -22.5),
                                                ("fast", -6, -13.5), ("hold", -24, -24)])
def test_a_level_move_goes_to_its_point_in_its_shape(play, shape, half, quarter):
    plain = _moved(play)
    x = _moved(play, level=[[1, -24], [3, 0, shape]])
    got = [_gain(x, plain, int(t * BAR) - 441, 882) for t in (1.0, 0.5, 2.5, 3.5)]
    assert got == pytest.approx([half, quarter, 0, 0], abs=0.5)


def test_filter_moves_sweep_evenly_in_pitch(play):
    plain = _moved(play)
    low = _moved(play, lowpass=[[1, 18000], [3, 222.2]])                 # half way, in pitch: 2000 Hz
    high = _moved(play, highpass=[[1, 20], [3, 2000]])                   # half way: 200 Hz
    mid, end = slice(BAR - 2000, BAR + 2000), slice(3 * BAR, 3 * BAR + 20000)
    assert tone(low[mid], 2000) - tone(plain[mid], 2000) == pytest.approx(-3, abs=2)
    assert tone(low[end], 2000) - tone(plain[end], 2000) < -40 and tone(low[end], 80) - tone(plain[end], 80) > -1
    assert tone(high[mid], 80) - tone(plain[mid], 80) < -20 and tone(high[mid], 2000) - tone(plain[mid], 2000) > -1


def test_pan_of_a_track_and_as_a_move(play):
    left = play(sheet(take("m", "melody", pan=-1))).tracks["m"]
    assert db(left[:, 1]) < -100 and db(left[:, 0]) > -50
    x = play(sheet(take("m", "melody", moves={"pan": [[1, -1], [3, -1], [3, 1, "hold"]]}))).tracks["m"]
    assert db(x[:BAR, 1]) < -100 and db(x[3 * BAR:, 0]) < -100 and db(x[3 * BAR:, 1]) > -50


def test_width_as_a_move(play):
    def width(w):
        return play(sheet(take("m", "melody", moves={"width": [[1, w]]}))).tracks["m"][BAR:2 * BAR]

    narrow, usual, wide = width(0), width(1), width(1.5)
    assert np.abs(narrow[:, 0] - narrow[:, 1]).max() < 1e-6
    side = [tone(x[:, 0] - x[:, 1], 440) - tone(x[:, 0] + x[:, 1], 440) for x in (usual, wide)]
    assert side[1] - side[0] == pytest.approx(20 * np.log10(1.5), abs=0.3)


# ---------------------------------------------------------------- sends and buses
def _tail(play, bars=(2, 3), track=None, **more):
    """The level of the mix (dB) after a take of one bar has ended."""
    mix = play(sheet(track or take("m", "melody", 1, **more))).mix[:, 0]
    return db(mix[bar(bars[0]) + 4000:bar(bars[1])])


@pytest.mark.parametrize("room", ["room", "hall", "echo"])
def test_a_send_rings_on_and_follows_its_decibels(play, flat, room):
    loud, soft, none = _tail(play, sends={room: -6}), _tail(play, sends={room: -18}), _tail(play)
    assert none < -90 and loud > -60
    assert loud - soft == pytest.approx(12, abs=0.5)


def test_the_echo_repeats_every_three_quarters_of_a_beat(play, flat):
    x = play(sheet(hit("a", "perc.clave", ONE_HIT, sends={"echo": 0}))).mix
    got = onsets(x, quiet=2000)
    assert got[1:3] == pytest.approx([got[0] + 0.75 * BEAT, got[0] + 1.5 * BEAT], abs=150)


def test_a_send_can_move(play, flat):
    moves = {"hall": [[1, -60], [2.5, -6, "hold"]]}                       # shut while the first take plays, then open
    assert _tail(play, track=take("m", "melody", 1, moves=moves)) < -90
    late = take("m", "melody", 1, at=3, moves=moves)
    mix = play(sheet(late)).mix[:, 0]
    assert db(mix[3 * BAR + 4000:4 * BAR]) - db(mix[2 * BAR:3 * BAR]) > -40


def _bus(play, level=0, strip=None):
    bus = {"tracks": ["two"], "level": level, **({"strip": strip} if strip is not None else {})}
    mix = play(sheet(take("one", "music"), take("two", "melody"), buses={"b": bus})).mix[BAR:3 * BAR, 0]
    return tone(mix, 440) - tone(mix, 2000)


def test_a_bus_gives_its_tracks_one_level_and_one_strip(play, flat):
    assert _bus(play, -12) - _bus(play) == pytest.approx(-12, abs=1.0)
    cut = _bus(play, 0, [{"kind": "eq", "highpass": 1200}]) - _bus(play, 0, [])
    assert cut == pytest.approx(-40 * np.log10(1200 / 440), abs=1.5)      # 12 dB an octave, on the bus's track alone


def test_the_level_of_a_bus_takes_the_echo_and_room_of_its_tracks_with_it(play, flat):
    """"tracks that go through one strip together and take one level": a bus turned down 40 dB is turned down."""
    def tail(level):
        buses = {"b": {"tracks": ["two"], "level": level}}
        mix = play(sheet(take("one", "music"), take("two", "melody", 1, sends={"hall": -6}), buses=buses)).mix[:, 0]
        return tone(mix[BAR + 4000:2 * BAR], 440)                          # only the hall of "two" has 440 Hz there

    assert tail(-40) - tail(0) < -25


# ---------------------------------------------------------------- the whole-remix effects
def _fx(play, *items, bars=6, tracks=(), **more):
    return play(sheet(*(tracks or (hit("a", "perc.clave", ONE_HIT, level=-30),)), bars=bars, fx=list(items), **more))


def _sounding(mix):
    """First and last frame after the opening click that are above -60 dB of the loudest."""
    x = np.abs(mix[STEP * 4:]).max(axis=1)
    loud = np.flatnonzero(x > 1e-3 * x.max())
    return int(loud[0]) + STEP * 4, int(loud[-1]) + STEP * 4


@pytest.mark.parametrize("kind", ["riser", "snare_roll", "downlifter"])
def test_an_fx_with_a_span_sounds_from_its_from_to_its_to(play, kind):
    first, last = _sounding(_fx(play, {"kind": kind, "from": 3, "to": 5}).mix)
    assert first == pytest.approx(bar(3), abs=600) and last == pytest.approx(bar(5), abs=0.1 * BAR)
    assert last <= bar(5) + 600


def test_a_riser_climbs_and_a_downlifter_falls(play):
    for kind, way in (("riser", 1), ("downlifter", -1)):
        x = _fx(play, {"kind": kind, "from": 3, "to": 5}).mix[bar(3):bar(5), 0]
        assert way * (db(x[-BAR // 2:]) - db(x[:BAR // 2])) > 6


@pytest.mark.parametrize("kind", ["impact", "crash"])
def test_an_fx_at_a_bar_is_heard_there(play, kind):
    first, last = _sounding(_fx(play, {"kind": kind, "at": 3}).mix)
    assert first == pytest.approx(bar(3), abs=200) and last > bar(3) + BEAT


def test_a_reverse_ends_where_it_says(play):
    first, last = _sounding(_fx(play, {"kind": "reverse", "at": 4}).mix)
    assert last == pytest.approx(bar(4), abs=600) and first < bar(4) - BEAT


def test_the_level_of_an_fx(play, flat):
    def ratio(level):
        mix = _fx(play, {"kind": "impact", "at": 3, "level": level}, tracks=(take("m", "melody", 1),)).mix
        return db(mix[bar(3):bar(3) + BEAT]) - db(mix[:BAR])

    assert ratio(-9) - ratio(0) == pytest.approx(-9, abs=1.0)


def _gapped(play, *spans, organ_through=False):
    items = [{"kind": "silence", "from": a, "to": b, **({"but": ["o"]} if but else {})} for a, b, but in spans]
    return _fx(play, *items, bars=6, tracks=(hit("h", "hat.tight", "x.x.x.x.x.x.x.x.", 1, 7, sends={"hall": -6}),
                                             notes("o", "keys.organ", [[1, 1, 16, "A3", 0.8]], 1, 7)))


def test_silence_stops_everything_but_the_tracks_it_names(play):
    got = _gapped(play, (3, 4, False))
    assert not got.mix[bar(3):bar(4)].any() and db(got.mix[bar(2):bar(3)]) > -40 and db(got.mix[bar(4):bar(5)]) > -40
    got = _gapped(play, (3, 4, True))
    assert not got.tracks["h"][bar(3):bar(4)].any() and db(got.tracks["o"][bar(3):bar(4)]) > -40
    assert tone(got.mix[bar(3) + 2000:bar(4) - 2000, 0], 220) > -50


def test_a_silence_stays_whole_when_another_one_lets_a_track_through(play):
    got = _gapped(play, (3, 4, False), (5, 6, True))
    assert db(got.mix[bar(3) + 10:bar(4) - 10]) < -90


def test_a_gap_between_two_clips_is_silent(play):
    track = {"name": "a", "sound": "perc.clave", "strip": [],
             "play": [{"pattern": "x...x...x...x...", "from": 1, "to": 2}, {"pattern": "x...x...x...x...", "from": 3, "to": 4}]}
    x = play(sheet(track)).tracks["a"]
    assert not x[BAR:2 * BAR].any() and x[:BAR].any() and x[2 * BAR:3 * BAR].any()


def test_an_effect_of_the_booth_works_from_its_bar_for_its_beats(play):
    fx = [{"kind": "slice.gate", "at": 2, "beats": 4, "every": 0.5, "open": 0.3}]
    plain = play(sheet(take("m", "music", 4))).tracks["m"]
    x = play(sheet(take("m", "music", 4, fx=fx))).tracks["m"]
    assert np.abs(x[:BAR - 500] - plain[:BAR - 500]).max() < 1e-4
    assert np.abs(x[2 * BAR + 500:] - plain[2 * BAR + 500:]).max() < 1e-4
    gaps = [db(x[BAR + k * BEAT // 2 + BEAT // 4:BAR + (k + 1) * BEAT // 2 - 300]) for k in range(8)]
    assert max(gaps) < db(plain[BAR:2 * BAR]) - 20


# ---------------------------------------------------------------- takes
def test_a_take_lies_at_its_bar_to_the_frame(play):
    for at in (2, 2.5, 3.25):
        x = play(sheet(take("m", "bass", 1, at=at), bars=5)).tracks["m"]
        clicks = onsets(x, quiet=2000)
        assert clicks == [bar(at) + 500 + k * BEAT for k in range(4)]


def test_a_take_has_its_fades_in_beats(play):
    plain = play(sheet(take("m", "music", 2))).tracks["m"][:, 0]
    faded = play(sheet(take("m", "music", 2, fade=[2, 1]))).tracks["m"][:, 0]
    middle = _gain(faded, plain, 3 * BEAT, 882)                           # untouched: only the automatic balance shows
    assert _gain(faded, plain, BEAT - 441, 882) - middle == pytest.approx(-6, abs=0.6)          # half way, raised cosine
    assert _gain(faded, plain, 2 * BAR - BEAT // 2 - 441, 882) - middle == pytest.approx(-6, abs=0.6)
    assert _gain(faded, plain, 2 * BEAT + 441, 882) - middle == pytest.approx(0, abs=0.1)


def test_the_gain_of_one_take_beside_another(play):
    two = {"name": "m", "part": "music", "strip": [], "play": [{"take": [1, 2], "at": 1}, {"take": [1, 2], "at": 2, "gain": -9}]}
    x = play(sheet(two)).tracks["m"][:, 0]
    assert db(x[BAR + 500:2 * BAR - 500]) - db(x[500:BAR - 500]) == pytest.approx(-9, abs=0.1)


def test_the_gain_of_a_tracks_only_take_is_heard(play):
    """"gain: dB". A track with one take, turned down 9 dB, is 9 dB quieter."""
    plain, down = (play(sheet(take("m", "music", 2, gain=g))).tracks["m"] for g in (0, -9))
    assert db(down) - db(plain) == pytest.approx(-9, abs=0.5)


def test_a_take_is_asked_for_and_laid_at_its_stretch_and_pitch(play):
    song = Song()
    x = play(sheet(take("m", "bass", 1, stretch=2, pitch=3)), song).tracks["m"]
    assert ("bass", 1.0, 2.0, BPM, 2.0, 3.0) in song.asked
    assert onsets(x, quiet=2000) == [500 + k * 2 * BEAT for k in range(4)]


# ---------------------------------------------------------------- chops
def _chop(play, track, root="A3"):
    return play(sheet(track, chops={"ah": {"part": "voice", "from": 3.25, "beats": 1, "root": root}})).tracks["c"][:, 0]


def test_a_chop_is_the_cut_of_the_song_and_a_note_moves_it_from_its_root(play):
    sung = 150 + 25 * 9                                                  # bar 3.25 is the song's tenth beat
    x = _chop(play, hit("c", "chop.ah", ONE_HIT))
    assert pitch(x[1000:BEAT - 1000], 100) == pytest.approx(sung, abs=2)
    rows = [[1, 1, 4, "A3", 0.9], [2, 1, 4, "E4", 0.9], [3, 1, 4, "A3+50", 0.9]]
    x = _chop(play, notes("c", "chop.ah", rows, 1, 4, 3))
    got = [cents(pitch(x[bar(n) + 1500:bar(n) + 15000], 100), sung) for n in (1, 2, 3)]
    assert got == pytest.approx([0, 700, 50], abs=15)


def test_a_chop_plays_hits_with_semitones_and_chokes_the_one_before(play):
    track = {"name": "c", "sound": "chop.ah", "strip": [],
             "play": [{"hits": [[1, 1, 0.9], [1, 3, 0.9, 7]], "bars": 1, "from": 1, "to": 2}]}
    low, high = 375.0, 375.0 * 2 ** (7 / 12)
    window = slice(2 * STEP + 500, 4 * STEP - 500)
    free, cut = _chop(play, track), _chop(play, {**track, "choke": "v"})
    assert tone(free[window], low) > -40 and tone(cut[window], high) > -40
    assert tone(cut[window], low) < tone(free[window], low) - 25


# ---------------------------------------------------------------- the master
def _song_of(style=None, **more):
    tracks = (hit("k", "kick.house", "x...x...x...x...", 1, 5), notes("o", "keys.organ", [[1, 1, 16, "A3", 0.8]], 1, 5),
              hit("h", "hat.closed", "..x...x...x...x.", 1, 5))
    return sheet(*tracks, **({"style": style} if style else {}), **more)


def _loud_as_promised(got, asked):
    """The mix (its loudest 8 bars) is within 1 dB of the loudness asked, or the report names what held it back and by how
    much; either way kick and clap lost at most 1 dB of attack. Returns whether it was reached."""
    loud, m = measure(got.mix, RATE, BPM)[0], got.report["master"]
    reached = abs(loud - asked) <= 1.0
    if not reached:
        assert loud < asked
        assert m["held_back"]["by"] and m["held_back"]["db"] == pytest.approx(asked - loud, abs=0.2)
        assert any(w.startswith("master:") and m["held_back"]["by"] in w for w in got.report["warnings"])
    assert m["attack_lost_db"] <= 1.05                     # 0.05: the step the master measures in
    return reached


@pytest.mark.parametrize("style", ["house", "amapiano"])
def test_the_master_reaches_the_loudness_asked_or_says_what_held_it_back(play, style):
    """The promise as the lead set it on 1 January 2027: loudness gives way, not the hits."""
    own = styles.style(style).lufs
    _loud_as_promised(play(_song_of(style)), own)
    assert _loud_as_promised(play(_song_of(style, master={"lufs": -13.5})), -13.5)          # within reach: reached
    assert not _loud_as_promised(play(_song_of(style, master={"lufs": -6})), -6)            # out of reach: said why
    assert abs(own + 13.5) > 2


def test_the_variant_of_a_style_is_played(play):
    """The score takes "variant"; amapiano's "soulful" and "club" ask for their own loudness and balance."""
    got = {v: play(_song_of("amapiano", variant=v)) for v in ("soulful", "club")}
    for variant, r in got.items():
        assert r.report["master"]["asked_lufs"] == styles.style("amapiano", variant).lufs, variant
    assert not np.array_equal(got["soulful"].mix, got["club"].mix)


def test_an_unknown_style_or_variant_is_refused_and_the_real_ones_are_named():
    def said(style=None, **more):
        return " ".join(sc.check(_song_of(style, bars=16, **more)))

    assert said("amapiano", variant="soulful") == "" and said("club") == "" and said() == ""
    assert "soulful" in said("amapiano", variant="no such variant")
    assert "it has none" in said("club", variant="soulful")              # a style without variants refuses any
    assert "amapiano" in said("no such style")
    assert said(variant="soulful")                                       # a variant of no style


# ---------------------------------------------------------------- sections and parts of the whole
def test_sections_have_no_gap_and_no_overlap_and_only_their_kind_sets_a_level(play):
    one = sheet(hit("a", "perc.clave", "x...x...x...x...", 1, 5))
    two = {**one, "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 3, "energy": 0.1},
                               {"name": "b", "kind": "drop", "from": 3, "to": 5, "energy": 1.0}]}
    assert np.array_equal(play(one).mix, play(two).mix)
    lower = {**two, "sections": [{**two["sections"][0], "kind": "intro"}, two["sections"][1]]}      # an intro stands under its drop
    assert db(play(lower).mix[:bar(3)]) - db(play(lower).mix[bar(3):]) < db(play(one).mix[:bar(3)]) - db(play(one).mix[bar(3):]) - 2
    for bad in ([("intro", 1, 3), ("drop", 4, 5)], [("intro", 1, 4), ("drop", 3, 5)]):
        sections = [{"name": k, "kind": k, "from": a, "to": b, "energy": 0.5} for k, a, b in bad]
        assert sc.check({**one, "sections": sections})


def test_bars_of_a_render_are_the_same_samples_as_in_the_whole(play):
    score = sheet(hit("k", "kick.house", "x...x...x...x...", 1, 5), take("m", "music", 4, duck={"by": "k", "depth_db": 9, "beats": 0.5}),
                  hit("open", "hat.open", "..x.......x.....", 1, 5, choke="h", sends={"hall": -9}),
                  hit("shut", "hat.tight", "....x.......x...", 1, 5, choke="h"),
                  fx=[{"kind": "riser", "from": 2, "to": 3}, {"kind": "impact", "at": 3}, {"kind": "silence", "from": 3.75, "to": 4}])
    whole, part = play(score), play(score, bars=(2.5, 4.25))
    a, b = bar(2.5), bar(4.25)
    assert len(part.mix) == b - a and np.array_equal(part.mix, whole.mix[a:b]) and part.at(3) == bar(3) - a
    for name in whole.tracks:
        assert np.array_equal(part.tracks[name], whole.tracks[name][a:b]), name
    assert not np.array_equal(part.mix, whole.mix[a + 1:b + 1])
