"""One yardstick for every registered sound (DJAI-683): ``producer/yardstick.py`` measures them all the same way.

Two halves. Stand-in sounds with a known fault prove that the yardstick sees it. Then every registered sound that is ready
(the recorded ones need their packs: ``python -m djai.lean.producer.packs fetch``) is measured and held to it; what is
allowed to differ stands in ``ALLOWED``, each with its reason. After a sound is changed or added:
``python -m djai.lean.producer.yardstick write``.
"""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.producer import sound_registry, yardstick
from djai.lean.producer.sound_registry import Sound

RATE = yardstick.RATE


def tone(kind="notes", role="lead", *, delay=0.0, octaves=0, cents=0.0, deaf=False, dc=0.0, wide=False, chopped=False, early=0.0,
         quarters=True):
    """A stand-in: a decaying sine for each event, with whatever is wrong with it."""
    def make(events, rate, values):
        out = np.zeros((int((max(e.start + e.length for e in events) + 1.0) * rate), 2), np.float32)
        for e in events:
            pitch = (e.pitch if quarters else np.round(e.pitch)) if kind == "notes" else 45.0
            f = 440 * 2 ** ((pitch - 69) / 12 + octaves + cents / 1200)
            seconds = (e.length if kind == "notes" else 0.3) + 0.4
            t = np.arange(int(seconds * rate)) / rate
            env = np.exp(-t / 0.25) * np.clip(t / 0.002, 0, 1) * np.clip((seconds - t) / 0.02, 0, 1)
            if chopped:
                env = np.exp(-t / 2.0) * np.clip(t / 0.002, 0, 1)
            y = 0.2 * env * np.sin(2 * np.pi * f * t) * (1.0 if deaf else e.velocity) + dc * env
            at = max(0, int((e.start + delay - early) * rate))
            n = min(len(y), len(out) - at)
            out[at:at + n, 0] += y[:n]
            out[at:at + n, 1] += -y[:n] if wide else y[:n]
        return out[:int((max(e.start for e in events) + 0.6) * rate)] if chopped else out

    return Sound(f"test.{kind}", kind, role if kind == "notes" else "percussion", "a stand-in", make, "own synth", 36, 84)


def faults(sound):
    return yardstick.faults(sound, yardstick.measure(sound))


def test_a_sound_with_nothing_wrong_has_no_faults():
    assert faults(tone()) == {}
    assert faults(tone("drum")) == {}


@pytest.mark.parametrize("wrong, seen", [
    ({"delay": 0.035}, "late"), ({"early": 0.02}, "early"), ({"octaves": 1}, "octave"), ({"octaves": -1}, "octave"), ({"cents": 30.0}, "pitch"),
    ({"quarters": False}, "pitch"), ({"deaf": True}, "velocity"), ({"dc": 0.02}, "dc"), ({"wide": True}, "stereo_low"), ({"chopped": True}, "cut")])
def test_the_yardstick_sees_the_fault(wrong, seen):
    assert seen in faults(tone(**wrong)), wrong


def test_silence_and_a_sound_that_changes_between_renders_are_faults():
    rng = np.random.default_rng()
    noisy = Sound("test.noisy", "drum", "hats", "a stand-in", lambda e, rate, v: rng.normal(0, 0.05, (rate, 2)).astype(np.float32), "own synth")
    silent = Sound("test.silent", "drum", "hats", "a stand-in", lambda e, rate, v: np.zeros((rate, 2), np.float32), "own synth")
    assert "same" in faults(noisy) and "silent" in faults(silent)


def _stand_in(name, role, wave, seconds=1.6, kind="drum"):
    def make(events, rate, values):
        out = np.zeros((int((max(e.start for e in events) + seconds + 0.5) * rate), 2), np.float32)
        for e in events:
            t = np.arange(int(seconds * rate)) / rate
            y = (e.velocity * wave(t, 440 * 2 ** ((e.pitch - 69) / 12)) * np.clip((seconds - t) / 0.03, 0, 1)).astype(np.float32)
            at = int(e.start * rate)
            out[at:at + len(y)] += y[:, None]
        return out

    return Sound(f"test.{name}", kind, role, "a stand-in", make, "own synth", 36, 84)


def test_a_quick_attack_that_swells_later_is_not_late():
    def swelling(t, f):
        return 0.2 * (0.6 * np.clip(t / 0.008, 0, 1) + 0.4 * np.clip((t - 0.1) / 0.001, 0, 1)) * np.sin(2 * np.pi * f * t)

    assert "late" not in faults(_stand_in("swell", "lead", swelling, kind="notes"))


def test_a_clap_whose_body_comes_after_a_quiet_burst_is_late():
    noise = np.random.default_rng(1).standard_normal(RATE)

    def clap(t, f):
        env = 0.25 * np.exp(-t / 0.006) + np.where(t > 0.035, np.exp(-(t - 0.035) / 0.05), 0.0)
        return 0.2 * env * noise[:len(t)]

    m = yardstick.measure(_stand_in("clap", "snare", clap, 0.6))
    assert 32 < m["onset_ms"] < 40 and "late" in yardstick.faults(_stand_in("clap", "snare", clap, 0.6), m)


def test_a_clap_with_audible_early_bursts_is_still_late():
    """Early bursts 5 dB down do not hide a body that strikes 35 ms late: a drum is read at its steepest rise."""
    noise = np.random.default_rng(2).standard_normal(RATE)

    def clap(t, f):
        env = 0.65 * np.exp(-t / 0.012) + np.where(t > 0.035, np.exp(-(t - 0.035) / 0.05), 0.0) * np.clip((t - 0.035) / 0.001, 0, 1)
        return 0.2 * env * noise[:len(t)]

    sound = _stand_in("bursts", "snare", clap, 0.6)
    m = yardstick.measure(sound)
    assert 33 < m["onset_ms"] < 40 and "late" in yardstick.faults(sound, m)


def test_a_low_drum_is_not_late_because_a_later_cycle_is_louder():
    def boom(t, f):
        return 0.2 * np.clip(t / 0.004, 0, 1) * np.where(t < 0.045, 0.6, 1.0) * np.exp(-t / 0.4) * np.sin(2 * np.pi * 45 * t)

    assert "late" not in faults(_stand_in("boom", "kick", boom, 0.8))


def test_a_drum_at_full_level_from_the_start_is_not_late_for_a_later_swell():
    """A conga's overtones beat: the level falls and comes back more sharply than it first came."""
    def conga(t, f):
        env = 0.85 * np.clip(t / 0.008, 0, 1) * np.where((t > 0.028) & (t < 0.034), 0.15, 1.0) * np.where(t > 0.034, 1.18, 1.0) * np.exp(-t / 0.3)
        return 0.2 * env * np.sin(2 * np.pi * 900 * t)

    assert "late" not in faults(_stand_in("conga", "percussion", conga, 0.6))


def test_a_soft_swell_before_the_beat_is_not_early():
    """A bowed player begins ahead of the beat so that the note lands on it."""
    def make(events, rate, values):
        out = np.zeros((int((max(e.start for e in events) + 2.5) * rate), 2), np.float32)
        for e in events:
            t = np.arange(int(1.6 * rate)) / rate - 0.08                    # from 80 ms before the written start
            env = np.where(t < 0, 0.15 * (t + 0.08) / 0.08, np.minimum(0.15 + 0.85 * t / 0.006, 1.0)) * np.clip((1.5 - t) / 0.03, 0, 1)
            y = (0.2 * e.velocity * env * np.sin(2 * np.pi * 440 * 2 ** ((e.pitch - 69) / 12) * t)).astype(np.float32)
            at = int(e.start * rate) - int(0.08 * rate)
            y, at = (y[-at:], 0) if at < 0 else (y, at)
            out[at:at + len(y)] += y[:, None]
        return out

    assert "early" not in faults(Sound("test.bow", "notes", "lead", "a stand-in", make, "own synth", 36, 84))


def test_an_ensemble_spread_around_the_note_is_in_tune():
    def choir(t, f):
        voices = ((-45, 1.0), (-15, 0.7), (20, 0.7), (45, 0.7))
        y = sum(a * np.sin(2 * np.pi * k * f * 2 ** (c / 1200) * t) / k for c, a in voices for k in (1, 2, 3, 4))
        return 0.04 * np.clip(t / 0.005, 0, 1) * y

    assert "pitch" not in faults(_stand_in("choir", "texture", choir, kind="notes"))


def test_a_weak_fundamental_beside_noise_is_still_in_tune():
    """A muted string: the note is in its upper partials, and a thud stands next to the fundamental."""
    def muted(t, f):
        partials = sum(np.sin(2 * np.pi * k * f * t) for k in (2, 3, 4, 5)) + 0.08 * np.sin(2 * np.pi * f * t)
        return 0.05 * np.clip(t / 0.002, 0, 1) * np.exp(-t / 0.3) * (partials + 0.2 * np.sin(2 * np.pi * f * 0.962 * t))

    assert "pitch" not in faults(_stand_in("muted", "chords", muted, kind="notes"))


# ---- every registered sound -------------------------------------------------------------------------------------------

# What may differ, and why. Read on 1 January 2027 and reported to the sound's builder; take a line out when it is fixed.
# A late strike does no harm once the renderer shifts the sound by the table's ``onset_ms``.
REPORTED = {
    # drums (sounds_drums)
    ("late", "claps built from several bursts: the loud one comes 27 to 39 ms after the first"): "clap.afro clap.big clap.club clap.house",
    ("cut", "still rings 36 dB under its peak where the audio ends"): "hat.open",
    # recorded one-shots (sounds_hits); their builder keeps these on purpose: trimming would cut audible bursts and strokes
    ("late", "claps and shakers whose main burst or stroke follows an audible first one"):
        "hit.clap_bright hit.clap_group hit.clap_house hit.clap_tight hit.clap_wide hit.darbuka2_5 hit.maracas hit.shaker_down "
        "hit.shaker_slow hit.shaker_soft hit.shaker_up hit.stomp",
    ("cut", "ends 29 dB under its peak"): "hit.frame_hand",
    # recorded instruments (sounds_instruments)
    ("late", "bowed and blown recordings that reach half their peak 16 to 40 ms after the written start, lead-in and all"):
        "brass.stabs fiddle.erhu_short organ.accordion reed.chanter strings.section strings.stabs strings.violin "
        "strings.violin_short wind.flute_short",
    ("peak", "levelled by loudness, a very short strike passes 0 dBFS by 3 to 13 dB"): "brass.stabs guitar.muted guitar.steel mallet.balafon mallet.balafon_muted piano.house strings.pizz",
    ("pitch", "its top note sustains 25 cents flat"): "strings.violin",
    ("pitch", "a struck bar's upper partials are no harmonics and pull this reading; the fundamental is within 1 c (phrase test)"):
        "mallet.balafon mallet.balafon_muted",
    ("octave", "a damped stroke has no steady pitch to read; it takes the ringing take's tuning"): "mallet.balafon_muted",
    # racks (sounds_racks)
    ("octave", "by design: a layer doubles the note an octave below"): "rack.festival_lead rack.violin_shine",
    # synthesised melody sounds (sounds_synth)
    ("late", "a blown attack that reaches half its height after 32 to 58 ms"): "lead.flute lead.ney",
}
ALLOWED: dict[str, dict[str, str]] = {}
for (_check, _why), _names in REPORTED.items():
    for _name in _names.split():
        ALLOWED.setdefault(_name, {})[_check] = _why


@pytest.fixture(scope="module")
def measured():
    return yardstick.measure_all(yardstick.registered())


def test_every_registered_sound_passes(measured):
    wrong = []
    for name, m in measured.items():
        found = yardstick.faults(sound_registry.sounds()[name], m)
        wrong += [f"{name}: {check}: {text}" for check, text in found.items() if check not in ALLOWED.get(name, {})]
    assert not wrong, f"{len(wrong)} faults in {len(measured)} sounds:\n" + "\n".join(wrong)


def test_the_table_covers_every_sound_and_brings_each_role_to_one_level(measured):
    table = yardstick.table()
    missing = [n for n in measured if n not in table["sounds"]]
    assert not missing, f"not in the table, run `python -m djai.lean.producer.yardstick write`: {missing}"
    off = {n: round(m["level"] + table["sounds"][n]["level_db"] - table["roles"][m["role"]], 1) for n, m in measured.items()
           if m["level"] is not None}
    off = {n: v for n, v in off.items() if abs(v) > 2.0}
    assert not off, f"level moved since the table was written (dB), run `python -m djai.lean.producer.yardstick write`: {off}"
