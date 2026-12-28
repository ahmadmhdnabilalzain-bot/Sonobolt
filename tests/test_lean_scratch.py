"""Scratch renderer: the hands against ``docs/SCRATCH-KNOWLEDGE.md`` section 4. Synthetic sources: these show the curves and the
chain do what the study says, not that it sounds like a turntablist. The expected values are written out here, from the study,
and not read back from the data."""
import numpy as np
import pytest

from djai.lean import scratch as S

SR = S.SR
BPM = 120.0
STEP = 60.0 / BPM / 4


def tone(hz=1000.0, seconds=8.0, level=0.5):
    t = np.arange(int(seconds * SR)) / SR
    y = level * np.sin(2 * np.pi * hz * t)
    return np.stack((y, y), axis=1)


def song_sample(x, cue_s=4.0, kind="song"):
    return S.Sample(x, int(cue_s * SR), kind, cue_s, "test")


def hit(seconds=0.4):
    """A strong attack and a decaying noisy body, nothing around it: a stand-in for a chosen word or hit."""
    rng = np.random.default_rng(1)
    n = int(seconds * SR)
    y = rng.standard_normal(n) * np.exp(-np.arange(n) / (0.1 * SR)) * 0.5
    return S.Sample(np.stack((y, y), axis=1), 0, "word", 10.0, "test")


def one(name, repeats=1):
    return (S.Part(name, repeats),)


def state_at(c, t_s):
    return c.gain[c.pre + int(round(t_s * SR))]


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x * x)) + 1e-12)


# --------------------------------------------------------------------------- record hand
@pytest.mark.parametrize("name", [n for n, t in S.TECHNIQUES.items() if n not in ("release", "slow_down", "spin_back")])
def test_every_cycle_returns_the_needle_to_where_it_started(name):
    c = S.curves(one(name, 3), BPM)
    cycle = int(round(S.TECHNIQUES[name].steps * STEP * SR))
    starts = c.position[c.pre: c.pre + 3 * cycle: cycle]
    assert np.ptp(starts) < 2e-4


@pytest.mark.parametrize("name,span_ms,expect", [
    # time to cover: the mean speed times the stroke's time. Numbers from Knowledge 2 and 9, at 120 bpm
    ("baby", 0.94 * 125, 2),      # 2 equal strokes of a 16th at the measured mean
    ("drag", 0.5 * 250, 2),       # half speed over an 8th
    ("stab", 2.1 * 125, 2),       # the fast one
])
def test_stroke_spans_follow_speed_and_grid(name, span_ms, expect):
    c = S.curves(one(name), BPM)
    span = 1000 * np.ptp(c.position)
    assert span == pytest.approx(span_ms, rel=0.03)
    assert len(c.turns) == expect - 1


def test_chirp_uses_about_the_measured_share_of_the_sample():
    c = S.curves(one("chirp", 2), BPM)
    degrees = np.ptp(c.position) * S.NOMINAL_DEG_S
    assert 15 <= degrees <= 30      # Hansen: about 20 degrees of 144; 27 in one trace


def test_stroke_shape_is_a_reach_not_a_sine():
    c = S.curves(one("baby"), BPM)
    forward = c.speed[c.pre: c.pre + int(STEP * SR)]
    assert forward.max() / forward.mean() == pytest.approx(1.875, abs=0.02)
    assert forward[0] < 0.01 and forward[-1] < 0.02        # a hand starts and arrives at rest


@pytest.mark.parametrize("name,flips_at_steps", [
    ("baby", [1]),                 # an audible turn sits on the grid
    ("drag", [2]),
    ("flare_1", [2]),
    ("orbit", [3]),
    ("crab", [3]),
    ("tear", [2]),                 # the stop is not a turn
])
def test_audible_turns_sit_on_the_grid(name, flips_at_steps):
    c = S.curves(one(name), BPM)
    got = (c.turns - c.pre) / SR / STEP
    assert got == pytest.approx(flips_at_steps, abs=0.02)


def test_silent_turn_shows_the_slower_forward_and_the_record_lead():
    c = S.curves(one("backward"), BPM)
    forward, back = c.speed[c.speed > 0], c.speed[c.speed < 0]
    assert len(forward) / len(back) == pytest.approx(1.11, abs=0.01)
    assert abs(back.min()) / forward.max() == pytest.approx(1.11, abs=0.01)
    assert (c.turns[0] - c.pre) / SR == pytest.approx(4 * STEP * 1.11 / 2.11 - S.LEAD_S, abs=2 / SR)


@pytest.mark.parametrize("name", ["forward", "chirp", "stab", "transformer", "backward"])
def test_record_starts_before_the_note_and_the_cue_passes_on_the_grid(name):
    c = S.curves(one(name, 2), 90.0)
    moving = np.flatnonzero(np.abs(c.speed) > 1e-6)[0]
    assert (c.pre - moving) / SR == pytest.approx(S.LEAD_S, abs=2e-4)
    assert c.position[moving] < -0.002                            # the needle starts behind the cue
    cycle = S.TECHNIQUES[name].steps * 60 / 90 / 4
    assert c.position[c.pre + int(round(cycle * SR))] == pytest.approx(0.0, abs=2e-4)     # and is on it again a cycle later


def test_short_strokes_lead_less_so_the_fader_still_opens_before_the_peak():
    c = S.curves(one("chirp"), 180.0)
    lead = c.pre / SR
    assert lead < S.LEAD_S
    assert lead == pytest.approx(0.4 * (2 * 60 / 180 / 4) * 1.11 / 2.11, abs=2 / SR)


def test_release_settles_at_motor_speed_and_is_still_moving_at_the_end():
    c = S.curves(one("release"), BPM)
    assert c.speed[c.pre + int(0.1 * SR)] == pytest.approx(1.0)
    assert c.speed[-1] == pytest.approx(1.0)


def test_slow_down_and_spin_back_fall_to_rest_on_the_last_frame():
    for name, first, travel in (("slow_down", 1.0, 0.5 * 4 * STEP), ("spin_back", -4.0, -0.5 * 4.0 * 8 * STEP)):
        c = S.curves(one(name), BPM)
        assert c.speed[0] == pytest.approx(first, rel=1e-3)
        assert abs(c.speed[-1]) < 1e-3
        assert np.all(np.diff(np.abs(c.speed)) <= 0)         # a straight line, no bounce
        assert c.position[-1] == pytest.approx(travel, rel=1e-3)


@pytest.mark.parametrize("bpm", [70, 90, 120, 150, 180])
@pytest.mark.parametrize("name", list(S.TECHNIQUES))
def test_needle_stays_in_contact_at_every_tempo(name, bpm):
    assert np.abs(S.curves(one(name), bpm).speed).max() <= S.MAX_SPEED


# --------------------------------------------------------------------------- fader hand
EXPECT = {
    # name: (fader state mid forward stroke, mid back stroke), Knowledge 4
    "baby": (True, True), "drag": (True, True),
    "forward": (True, False), "backward": (False, True),
    "stab": (None, False),
}


@pytest.mark.parametrize("name,state", EXPECT.items())
def test_fader_state_on_each_stroke(name, state):
    c = S.curves(one(name), BPM)
    forward, back = np.flatnonzero(c.speed > 0.05), np.flatnonzero(c.speed < -0.05)
    for want, frames in zip(state, (forward, back)):
        if want is None:
            continue
        frames = frames[len(frames) // 3: 2 * len(frames) // 3]       # the middle of the stroke
        assert bool(c.gain[frames].mean() > 0.9) is want


@pytest.mark.parametrize("name", ["forward", "backward", "chirp", "stab", "transformer"])
@pytest.mark.parametrize("bpm", [70, 90, 120, 150, 180])
def test_silent_turns_are_silent_at_every_tempo(name, bpm):
    c = S.curves(one(name, 2), bpm)
    guard = int(0.005 * SR)
    for t in c.turns:
        assert c.gain[t - guard: t + guard].max() == 0.0


@pytest.mark.parametrize("name,closes", [("flare_1", 2), ("orbit", 4), ("crab", 8), ("twiddle", 4), ("baby", 0)])
def test_open_home_clicks_and_the_arithmetic_of_sounds(name, closes):
    c = S.curves(one(name), BPM)
    shut = np.diff((c.gain[c.pre:] > 0.5).astype(int)) == -1
    # the last close is the phrase ending, not a click
    assert shut.sum() - 1 == closes
    assert closes + len(c.turns) + 1 == S.TECHNIQUES[name].sounds         # sounds = clicks + turns, with the cycle's own start


def test_flare_click_reopens_on_the_grid_and_leaves_the_turn_open():
    c = S.curves(one("flare_1"), BPM)
    assert c.notes * 1 / STEP == pytest.approx([0, 1, 3], abs=0.01)
    assert c.gain[c.turns[0]] == 1.0


@pytest.mark.parametrize("name,opens,at", [
    ("forward", 1, [0]),
    ("backward", 1, [2]),
    ("chirp", 2, [0, 1]),
    ("stab", 1, [0]),
    ("transformer", 4, [0, 1, 2, 3]),
])
def test_closed_home_notes_land_on_the_grid(name, opens, at):
    c = S.curves(one(name), BPM)
    assert len(c.notes) == opens == S.TECHNIQUES[name].sounds
    assert c.notes / STEP == pytest.approx(at, abs=0.03)


def test_fader_ramp_is_sharp_and_shaped():
    c = S.curves(one("forward"), BPM)
    i = c.pre
    assert c.gain[i - 1] == 0.0
    assert c.gain[i + int(S.FADER_RAMP_S * SR) + 1] == 1.0
    q = c.gain[i + int(0.25 * S.FADER_RAMP_S * SR)]
    assert 0.3 < q < 0.5        # most of the rise early, as in the one fader reading


# --------------------------------------------------------------------------- chain
def steady(s, x, bpm=BPM, seconds=1.0):
    """A straight read at constant speed through the real chain, fader open."""
    n = int(seconds * SR)
    v = np.full(n, float(s))
    p = np.concatenate(([0.0], np.cumsum(v)[:-1])) / SR
    c = S.Curves(v, p, np.ones(n), 0, np.array([], int), np.array([]), SR)
    return S.render_curves(c, x)[int(0.2 * SR):, 0]


def peak_hz(y):
    P = np.abs(np.fft.rfft(y * np.hanning(len(y))))
    return np.fft.rfftfreq(len(y), 1 / SR)[P.argmax()]


@pytest.mark.parametrize("s,hz", [(1.0, 1000), (0.5, 500), (2.0, 2000), (-1.0, 1000), (-1.5, 1500)])
def test_pitch_follows_speed_either_way(s, hz):
    assert peak_hz(steady(s, song_sample(tone()))) == pytest.approx(hz, abs=3)


def test_steady_1x_is_the_source():
    x = tone(1000.0)
    assert rms_db(steady(1.0, song_sample(x))) == pytest.approx(rms_db(x[:, 0]), abs=0.05)


def test_backward_reverses_the_audio():
    """A rising sweep read backward falls."""
    n = 8 * SR
    t = np.arange(n) / SR
    f = 300 + 300 * t
    y = 0.5 * np.sin(2 * np.pi * np.cumsum(f) / SR)
    back = steady(-1.0, song_sample(np.stack((y, y), axis=1), 6.0), seconds=2.0)
    a, b = peak_hz(back[:len(back) // 3]), peak_hz(back[-len(back) // 3:])
    assert b < a - 200


@pytest.mark.parametrize("s,measured", [(0.3, -6.0), (2.5, 3.5)])
def test_level_with_speed_against_the_one_real_vinyl_measurement(s, measured):
    """Mixxx's comment: -6 dB at 0.3x, +3.5 dB at 2.5x on real vinyl. Test signal unknown, so 1.5 dB, and this is the only check."""
    x = tone(1000.0)
    got = rms_db(steady(s, song_sample(x))) - rms_db(x[:, 0])
    assert got == pytest.approx(measured, abs=1.5)


def test_silence_at_standstill_without_a_special_case():
    assert rms_db(steady(0.0, song_sample(tone()))) < -100


def test_fast_read_does_not_fold_back():
    """15 kHz at 4x would land at 60 kHz: nothing belongs in the band. A straight interpolator folds it back."""
    x = song_sample(tone(15000.0, seconds=8.0))
    got = rms_db(steady(4.0, x, seconds=1.0))
    assert got < rms_db(x.audio[:, 0]) - 60
    y = x.audio[:, 0]
    at = 0.5 * SR + np.arange(SR) * 4.0
    i = at.astype(int)
    assert rms_db(y[i] + (at - i) * (y[i + 1] - y[i])) > got + 40


def test_slow_read_keeps_tone_out_of_images():
    """A 5 kHz tone at 0.2x: its images are the risk here, not folding."""
    y = steady(0.2, song_sample(tone(5000.0, seconds=8.0)), seconds=1.5)
    w = np.hanning(len(y))
    P = np.abs(np.fft.rfft(y * w)) ** 2
    f = np.fft.rfftfreq(len(y), 1 / SR)
    main = P[np.abs(f - 1000) < 30].sum()
    rest = P[np.abs(f - 1000) >= 200].sum()
    assert 10 * np.log10(rest / main) < -60


# --------------------------------------------------------------------------- whole phrases
@pytest.mark.parametrize("name", list(S.PHRASES))
@pytest.mark.parametrize("bpm", [90.0, 126.0])
def test_phrase_is_exact_and_ends_shut_on_the_one(name, bpm):
    parts = S.PHRASES[name]
    y = S.render(parts, hit(), bpm)
    steps = sum(S.TECHNIQUES[p.technique].steps * p.scale * p.repeats for p in parts)
    assert len(y) == int(round(steps * 60 / bpm / 4 * SR))
    assert steps % 4 == pytest.approx(0)            # whole beats
    assert np.abs(y[-1]).max() == 0.0               # shut by the last frame before the one (DJAI-058)


@pytest.mark.parametrize("bpm", [90.0, 126.0, 130.0, 97.3])
def test_fader_is_shut_on_the_last_frame_even_if_the_grid_ends_between_frames(bpm):
    c = S.curves(S.PHRASES["combo"], bpm)
    assert c.gain[-1] == 0.0
    ramp = int(S.FADER_RAMP_S * SR) + 2
    assert c.gain[-ramp - 2] == 1.0                 # and it was open until the ramp


@pytest.mark.parametrize("name", [n for n in S.DEMO if n not in ("slow_down", "spin_back")])
def test_every_phrase_ends_with_a_release_on_the_last_beat(name):
    parts = S.phrase(name)
    assert parts[-1].technique == "release"
    c = S.curves(parts, BPM)
    last_beat = c.pre + int(round(12 * STEP * SR))
    assert c.position[last_beat] == pytest.approx(0.0, abs=2e-3)    # the cue passes the needle on beat 4
    assert c.gain[last_beat + int(S.FADER_RAMP_S * SR) + 1] == 1.0  # the fader is open for it
    assert c.speed[-1] == pytest.approx(1.0)                        # still running when the fader shuts on the one
    assert c.gain[-1] == 0.0


def test_a_part_that_does_not_fill_the_grid_is_refused():
    with pytest.raises(ValueError):
        S.phrase("orbit", beats=2)


def test_triplets_are_six_even_sounds_to_a_beat():
    c = S.curves((S.Part("orbit", 1, 2 / 3),), BPM)
    sounds = np.sort(np.concatenate((c.notes, (c.turns - c.pre) / SR)))     # fader reopens, and the audible turn
    assert sounds == pytest.approx(np.arange(6) * 60 / BPM / 6, abs=0.001)


def test_deterministic():
    a = S.render(S.PHRASES["combo"], hit(), BPM)
    b = S.render(S.PHRASES["combo"], hit(), BPM)
    assert np.array_equal(a, b)


def _jumps(y, g):
    """Largest sample-to-sample step off the fader's edges, and on them."""
    d = np.abs(np.diff(y[:, 0]))
    edge = np.abs(np.diff(g)) > 0
    edge = np.convolve(edge, np.ones(5), mode="same") > 0
    return d[~edge].max(), d[edge].max() if edge.any() else 0.0


@pytest.mark.parametrize("name", [n for n in S.TECHNIQUES if n not in ("slow_down", "spin_back")])
def test_no_clicks_but_the_faders_own(name):
    """A 300 Hz tone at the top speed moves at most 2 pi f s / rate per sample. Anything far past that off a fader edge is a click."""
    c = S.curves(one(name, 2) if name != "release" else one(name), BPM)
    y = S.render_curves(c, song_sample(tone(300.0, seconds=8.0)))
    off_edge, on_edge = _jumps(y, c.gain[c.pre:])
    top = np.abs(c.speed).max()
    # cartridge level at top speed is under 2x and the fundamental moves this much at most
    limit = 2 * np.pi * 300 * top / SR * 0.5 * 3
    assert off_edge < limit
    # a fader's step is its slope times the level: the ramp keeps it well under a hard cut's full swing
    assert on_edge < 0.15


def test_scratch_module_does_not_shout():
    """DJAI-155: nothing in here but the song's stems. No MC, no fetched audio."""
    src = open(S.__file__, encoding="utf-8").read().lower()
    assert "sound_lib" not in src and "soundlibrary" not in src and "djai-synth" not in src


# --------------------------------------------------------------------------- choosing a sample
def clean_numbers():
    return {"leak": {"drums_in_vocals": {"re_stem_db": -45.0}, "melody_in_vocals": {"re_stem_db": -45.0},
                     "vocals_in_drums": {"re_stem_db": -45.0}, "melody_in_drums": {"re_stem_db": -45.0}},
            "vocal_floor": {"floor_db": -60.0}, "gating": {"vocals": {"steps_per_min": 0.0}},
            "musical_noise": {"vocals": {"spottiness_db": 6.0}},
            "drums_tonal": {"sustained_db": -60.0}, "chopped": {"share": 0.0}}


def stem(onsets, seconds=30.0, body=0.35, hz=1200.0, second_at=None):
    """A vocal-like stem: words at ``onsets``, each with a strong start and a sung body, near-silence between."""
    n = int(seconds * SR)
    t = np.arange(n) / SR
    y = 1e-4 * np.random.default_rng(3).standard_normal(n)
    tone_ = np.sin(2 * np.pi * hz * t) + 0.5 * np.sin(2 * np.pi * 2.3 * hz * t)
    for a in onsets:
        i, m = int(a * SR), int(body * SR)
        y[i:i + m] = 0.5 * tone_[i:i + m] * np.exp(-np.arange(m) / (0.5 * m))
        if second_at:
            j = i + int(second_at * SR)
            y[j:j + m] += 0.8 * tone_[j:j + m] * np.exp(-np.arange(m) / (0.5 * m))
    return y


def test_refuses_without_stem_numbers():
    c = S.choose_sample(stem([5, 10]), "word", None)
    assert not c.ok and "numbers" in c.reason


@pytest.mark.parametrize("path,value,word", [
    (("leak", "drums_in_vocals", "re_stem_db"), -20.0, "drums_in_vocals"),
    (("leak", "melody_in_vocals", "re_stem_db"), -22.0, "melody_in_vocals"),
    (("vocal_floor", "floor_db"), -25.0, "vocal_floor"),
    (("musical_noise", "vocals", "spottiness_db"), 9.0, "musical_noise"),
])
def test_refuses_a_stem_stemcheck_calls_dirty_and_says_which_number(path, value, word):
    N = clean_numbers()
    d = N
    for k in path[:-1]:
        d = d[k]
    d[path[-1]] = value
    c = S.choose_sample(stem([5, 10]), "word", N)
    assert not c.ok and word in c.reason


def test_refuses_drums_with_a_vocal_ghost():
    N = clean_numbers()
    N["leak"]["vocals_in_drums"]["re_stem_db"] = -25.0
    c = S.choose_sample(stem([5, 10]), "hit", N)
    assert not c.ok and "vocals_in_drums" in c.reason


def test_chooses_a_word_with_its_reason_and_no_text():
    words = [{"start": 5.0, "end": 5.3, "word": "SECRET"}, {"start": 10.0, "end": 10.3, "word": "SECRET"}]
    c = S.choose_sample(stem([5, 10]), "word", clean_numbers(), words=words)
    assert c.ok
    assert c.sample.start_s == pytest.approx(5.0, abs=0.02) or c.sample.start_s == pytest.approx(10.0, abs=0.02)
    assert "attack" in c.reason and "SECRET" not in c.reason and "SECRET" not in str(c.numbers)
    assert c.sample.attack > 0              # the cut-out starts just before the attack, on its own short lift
    assert np.abs(c.sample.audio[0]).max() == 0.0 and np.abs(c.sample.audio[-1]).max() == 0.0


def test_ignores_onsets_that_are_not_words():
    words = [{"start": 10.0, "end": 10.3}]
    c = S.choose_sample(stem([5, 10]), "word", clean_numbers(), words=words)
    assert c.sample.start_s == pytest.approx(10.0, abs=0.02)


def test_second_onset_ends_the_sample():
    c = S.choose_sample(stem([5], second_at=0.2), "word", clean_numbers())
    assert c.ok and c.numbers["length_s"] == pytest.approx(0.2, abs=0.05)
    c = S.choose_sample(stem([5]), "word", clean_numbers())
    assert c.numbers["length_s"] > 0.3


def test_the_time_base_holds_deep_into_a_song():
    c = S.choose_sample(stem([200], seconds=210), "word", clean_numbers())
    assert c.ok and c.sample.start_s == pytest.approx(200.0, abs=0.01)
    assert c.numbers["attack_db"] > 40
    c = S.choose_sample(stem([5], second_at=0.2), "word", clean_numbers())
    assert c.ok and c.numbers["length_s"] < 0.25


def test_refuses_a_low_thud():
    y = 1e-4 * np.random.default_rng(3).standard_normal(30 * SR)
    m = int(0.35 * SR)
    for a in (5, 10):                  # starts at full swing, as a kick does: its attack passes, its centre doesn't
        y[a * SR:a * SR + m] = 0.5 * np.cos(2 * np.pi * 60 * np.arange(m) / SR) * np.exp(-np.arange(m) / (0.5 * m))
    c = S.choose_sample(y, "hit", clean_numbers())
    assert not c.ok and c.numbers["stopped"]["too_low"] >= 1


def test_refuses_a_hat_that_top_speed_would_lift_out_of_the_cartridge():
    c = S.choose_sample(stem([5, 10], hz=6000.0), "hit", clean_numbers())
    assert not c.ok and c.numbers["stopped"]["too_high"] == 2


def test_a_word_on_a_drum_hit_ranks_behind_one_that_is_not():
    c = S.choose_sample(stem([5, 10]), "word", clean_numbers(), drum_hits_s=np.array([5.0]))
    assert c.sample.start_s == pytest.approx(10.0, abs=0.02) and c.numbers["clear_of_drums"]


def test_refusal_reason_counts_what_stopped_it():
    c = S.choose_sample(1e-4 * np.random.default_rng(0).standard_normal(5 * SR), "word", clean_numbers())
    assert not c.ok and c.reason.startswith("refused") and sum(c.numbers["stopped"].values()) > 0


# --------------------------------------------------------------------------- the rule
def good():
    return S.Choice(hit(), "a word onset", {})


def rule(**k):
    args = dict(shape="rise", a_sings=False, b_sings=False, vocals_cuttable=False, seconds_since_last=None,
                joins_since_last=None, last_technique=None, sample_a=good(), sample_b=good())
    return S.scratch_decision(**{**args, **k})


def test_rule_says_yes_with_everything_a_renderer_needs():
    d = rule()
    assert d["use"] and d["sample_from"] == "incoming" and d["technique"] in S.TECHNIQUES and d["beats"] == 4
    assert {"because", "under", "cut", "limit", "ends", "source"} <= set(d)


@pytest.mark.parametrize("k,word", [
    ({"shape": "drop"}, "falls"),
    ({"seconds_since_last": 60.0}, "too soon"),
    ({"joins_since_last": 1}, "every transition"),
    ({"a_sings": True}, "sings"),
    ({"b_sings": True}, "sings"),
    ({"sample_a": None, "sample_b": None}, "foreign"),
])
def test_rule_refuses_and_says_why(k, word):
    d = rule(**k)
    assert not d["use"] and word in d["because"]


def test_rule_takes_a_vocal_out_when_the_stems_can():
    d = rule(a_sings=True, vocals_cuttable=True)
    assert d["use"] and d["cut"] == ("vocals",) and "nobody sings" not in d["because"]


def test_rule_falls_back_to_the_outgoing_song_never_a_foreign_sound():
    d = rule(sample_b=S.Choice(None, "refused", {}))
    assert d["use"] and d["sample_from"] == "outgoing"


def test_rule_never_repeats_a_technique_and_gives_hits_the_short_ones():
    first = rule()["technique"]
    assert rule(last_technique=first)["technique"] != first
    h = S.Choice(S.Sample(hit().audio, 0, "hit", 1.0, "r"), "a hit", {})
    assert rule(sample_a=h, sample_b=h)["technique"] in ("stab", "chirp", "forward")


@pytest.mark.parametrize("phrase,beats", [(2, 2), (16, 16), (33, 33), (500, S.PHRASE_MAX_BEATS)])
def test_rule_takes_its_length_from_the_phrase_and_only_memory_ends_it(phrase, beats):
    assert rule(phrase_beats=phrase)["beats"] == beats        # DJAI-639: no scratch is cut for its length


def test_rule_and_turntable_share_one_guard_for_memory():
    from djai.lean.booth import turntable
    assert S.PHRASE_MAX_BEATS == turntable.MAX_BEATS
