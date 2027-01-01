"""The keys set (DJAI-695) on made-up recordings: the real packs are only needed to hear it."""
import numpy as np
import pytest
import soundfile as sf

from djai.lean.producer import packs, sounds_keys
from djai.lean.producer.sound_registry import Event

RATE = 44100


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    """Every file the two packs name: a decaying tone with harmonics, richer in the harder layers; clicks for the noises."""
    folder = tmp_path_factory.mktemp("sounds")
    t = np.arange(int(1.2 * RATE)) / RATE
    rng = np.random.default_rng(1)
    for name in ("keys_grand", "keys_tine", "inst_wurli"):
        pack = packs.packs()[name]
        for file in pack.files:
            path = folder / name / file
            path.parent.mkdir(parents=True, exist_ok=True)
            if "_v" in file:
                note, layer = (int(x) for x in file.split("/")[1].split("_")[:1] + [file.split("_v")[1].split("_")[0]])
                hz = 440 * 2 ** ((note - 69) / 12)
                x = sum(np.sin(2 * np.pi * k * hz * t) * (layer / 6) ** (k - 1) / k for k in range(1, 7) if k * hz < 20000)
                x = x * np.exp(-2.0 * t)
            else:
                x = rng.standard_normal(int(0.2 * RATE)) * np.exp(-30 * t[:int(0.2 * RATE)])
            sf.write(path, (0.3 * x).astype(np.float32), RATE)
    patch = pytest.MonkeyPatch()
    patch.setenv(packs.ENV, str(folder))
    yield folder
    patch.undo()


def keys(name: str) -> sounds_keys.Keys:
    return next(k for k in sounds_keys.KEYS if k.name == name)


def play(name: str, events, **values) -> np.ndarray:
    k = keys(name)
    return sounds_keys.render(k, events, RATE, {**sounds_keys.sound(k).values(), **values})


def centroid(x: np.ndarray) -> float:
    spec = np.abs(np.fft.rfft(x.mean(axis=1))) ** 2
    return float(np.sum(np.fft.rfftfreq(len(x), 1 / RATE) * spec) / spec.sum())


DRY = {"room": 0.0, "noise": 0.0, "wear": 0.0, "spread": 0.0, "air": 0.0}


def test_the_same_events_give_the_same_samples_and_the_sounds_are_ready(made):
    events = [Event(0.0, 0.5, 60, 0.7, 0), Event(0.5, 0.5, 64, 0.5, 1), Event(1.0, 0.5, 67, 0.9, 2)]
    for k in sounds_keys.KEYS:
        assert sounds_keys.sound(k).ready()
        a, b = play(k.name, events), play(k.name, events)
        assert np.array_equal(a, b) and a.dtype == np.float32 and a.shape[1] == 2 and 0.05 < np.abs(a).max() <= 0.98


def test_a_harder_hit_is_brighter_and_not_only_louder(made):
    soft, hard = (play("keys.grand", [Event(0.0, 0.8, 60, v, 0)], **DRY) for v in (0.25, 1.0))
    assert centroid(hard) > 1.15 * centroid(soft)


def test_a_repeated_note_is_not_the_same_recording_twice(made):
    first, second = (play("keys.grand", [Event(0.0, 0.5, 60, 0.6, n)] if n == 0 else [Event(0.0, 0.01, 60, 0.001, 9), Event(0.0, 0.5, 60, 0.6, 0)], **DRY)
                     for n in (0, 1))
    n = min(len(first), len(second))
    assert np.abs(first[:n] - second[:n]).max() > 0.02


def test_letting_go_of_a_key_is_heard_only_with_noise_on(made):
    note = [Event(0.0, 0.3, 60, 0.8, 0)]
    quiet, noisy = play("keys.grand", note, **DRY), play("keys.grand", note, **{**DRY, "noise": 1.0})
    n = max(len(quiet), len(noisy))
    quiet, noisy = (np.pad(x, ((0, n - len(x)), (0, 0))) for x in (quiet, noisy))
    at_release = slice(int(0.3 * RATE), int(0.45 * RATE))
    before = slice(int(0.05 * RATE), int(0.25 * RATE))                        # the same note while held
    assert np.abs(noisy[at_release] - quiet[at_release]).max() > 10 * np.abs(noisy[before] - quiet[before]).max()


def test_the_room_widens_without_emptying_the_middle(made):
    events = [Event(0.0, 0.6, p, 0.7, i) for i, p in enumerate((57, 60, 64))]
    dry, wet = play("keys.tine", events, **DRY), play("keys.tine", events, **{**DRY, "room": 0.4})

    def sides(x):
        return float(np.mean(((x[:, 0] - x[:, 1]) / 2) ** 2) / np.mean(x.mean(axis=1) ** 2))
    assert sides(wet) > sides(dry) + 0.005 and sides(wet) < 0.5


def test_wear_bends_the_pitch_and_closes_the_top(made):
    long = [Event(0.0, 1.0, 69, 0.8, 0)]
    clean, worn = play("keys.tine", long, **DRY), play("keys.tine", long, **{**DRY, "wear": 1.0})

    def wander(x):
        mono = x.mean(axis=1)[int(0.1 * RATE):int(0.9 * RATE)]
        low = np.convolve(mono, np.ones(12) / 12, mode="same")
        up = np.flatnonzero((low[:-1] < 0) & (low[1:] >= 0))
        cross = up + low[up] / (low[up] - low[up + 1])
        periods = np.diff(cross[::20])
        return float(periods.std() / periods.mean())
    assert wander(worn) > 2 * wander(clean)
    assert centroid(worn) < 1.05 * centroid(clean)


def test_silence_and_missing_recordings(tmp_path, monkeypatch):
    monkeypatch.setenv(packs.ENV, str(tmp_path))
    assert not any(sounds_keys.sound(k).ready() for k in sounds_keys.KEYS)


def test_the_judges_beat_is_a_score_the_studio_takes(made):
    from djai.lean.producer import keys_judge, score, sound_registry
    chords = keys_judge.chords_from([[1.0, "Am"], [3.0, "F"], [4.5, "G7"]], 1, 8)
    assert chords == ["Am", "Am", "F", "F", "G7", "G7", "G7", "G7"]
    assert keys_judge.voicing("G7") == [59, 62, 65]                       # the root is the bass's
    s = keys_judge.score("keys.tine", chords, None)
    wrong = [w for w in score.check(s, None) if "there is no sound" not in w and "recordings" not in w]
    assert wrong == [] and "keys.tine" in sound_registry.sounds()
    assert set(keys_judge.OURS) == {k.name for k in (*sounds_keys.KEYS, *sounds_keys.MADE)}


def test_made_width_is_silent_in_mono(made):
    events = [Event(0.0, 0.6, p, 0.7, i) for i, p in enumerate((57, 60, 64))]
    narrow, wide = play("keys.tine", events, **DRY), play("keys.tine", events, **{**DRY, "spread": 1.0})
    n = min(len(narrow), len(wide))
    a, b = (x[:n].mean(axis=1) for x in (narrow, wide))
    assert np.abs(a / np.abs(a).max() - b / np.abs(b).max()).max() < 0.01                       # the middle is the same
    assert np.mean(((wide[:, 0] - wide[:, 1]) / 2) ** 2) > 4 * np.mean(((narrow[:, 0] - narrow[:, 1]) / 2) ** 2)


def made_play(name: str, events, **values) -> np.ndarray:
    m = next(m for m in sounds_keys.MADE if m.name == name)
    return sounds_keys.render_made(m, events, RATE, {**sounds_keys.sound_made(m).values(), **values})


def pitch_of(x: np.ndarray) -> float:
    mono = x.mean(axis=1)[int(0.05 * RATE):int(0.45 * RATE)]
    spec = np.abs(np.fft.rfft(mono * np.hanning(len(mono)), 1 << 18))
    return float(np.argmax(spec) * RATE / (1 << 18))


@pytest.mark.parametrize("name", ["keys.clav", "keys.drawbar", "keys.organ_stab"])
def test_the_made_keys_play_in_tune_and_the_same_every_time(name):
    events = [Event(0.0, 0.5, 69, 0.8, 0)]
    still = {"rotary": 0.0, "room": 0.0} if name != "keys.clav" else {"room": 0.0}
    a, b = made_play(name, events, **still), made_play(name, events, **still)
    assert np.array_equal(a, b) and a.shape[1] == 2 and 0.1 < np.abs(a).max() <= 0.98
    hz = pitch_of(a)
    partial = round(hz / 440 * 2) / 2                       # an organ's loudest drawbar may be the octave below or above
    assert partial >= 0.5 and abs(1200 * np.log2(hz / (440 * partial))) < 8, hz


def test_the_clavinet_stops_when_the_key_is_let_go():
    x = made_play("keys.clav", [Event(0.0, 0.2, 60, 0.8, 0)], room=0.0)
    assert np.abs(x[int(0.32 * RATE):]).max(initial=0.0) < 0.05 * np.abs(x).max()
