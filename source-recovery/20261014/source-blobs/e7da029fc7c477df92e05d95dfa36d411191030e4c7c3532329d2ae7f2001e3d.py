"""Fixed software equivalence controls; no musical accuracy or speed claim."""
import hashlib
import importlib.util
import json
from pathlib import Path
import types

import numpy as np
import pytest


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent


def _stamp(path):
    s = path.lstat()
    return s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns


@pytest.fixture(scope="module")
def subject():
    pins_path = HERE / "SOURCE-PINS.json"
    pins_raw = pins_path.read_bytes()
    held = [(pins_path, _stamp(pins_path), pins_raw)]
    for row in json.loads(pins_raw)["files"]:
        path = ROOT / row["path"]
        raw = path.read_bytes()
        assert len(raw) == row["bytes"]
        assert hashlib.sha256(raw).hexdigest() == row["sha256"]
        held.append((path, _stamp(path), raw))
    spec = importlib.util.spec_from_file_location("_private_exact_pyin_viterbi", HERE / "exact_viterbi.py")
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
        for name, (size, digest) in module.SOURCE_PINS.items():
            installed = module.pinned_module(name)
            path = Path(installed.__file__).resolve()
            raw = path.read_bytes()
            assert len(raw) == size and hashlib.sha256(raw).hexdigest() == digest
            held.append((path, _stamp(path), raw))
        yield module
    finally:
        for path, stamp, raw in held:
            assert _stamp(path) == stamp
            assert path.read_bytes() == raw


def _same(actual, expected):
    assert type(actual) is type(expected)
    assert actual.shape == expected.shape and actual.dtype == expected.dtype
    assert actual.tobytes(order="C") == expected.tobytes(order="C")


def _parity(subject, prob, trans, initial):
    original = subject.pinned_module("librosa.sequence")._viterbi
    before = [(x.shape, x.strides, x.dtype.str, x.tobytes(order="C")) for x in (prob, trans, initial)]
    expected = original(prob, trans, initial)
    actual = subject.viterbi_exact(prob, trans, initial)
    assert isinstance(actual, tuple) and len(actual) == 2
    _same(actual[0], expected[0])
    _same(actual[1], expected[1])
    assert before == [(x.shape, x.strides, x.dtype.str, x.tobytes(order="C")) for x in (prob, trans, initial)]
    return actual


def test_c1_ordinary_explicit_path_and_score(subject):
    prob = np.array([[0., -4.], [-4., 0.], [-4., 0.]])
    trans = np.array([[0., -1.], [-1., 0.]])
    initial = np.array([0., -2.])
    assert subject.admitted(prob, trans, initial)
    state, score = _parity(subject, prob, trans, initial)
    _same(state, np.array([0, 1, 1], dtype=np.uint16))
    _same(score, np.array([-1.], dtype=np.float64))


def test_c2_fixed_random_exact_parity(subject):
    rng = np.random.default_rng(127997)
    for states in (2, 3, 5, 9):
        for steps in (2, 11):
            prob = -rng.random((steps, states)) * 19
            trans = -rng.random((states, states)) * 7
            initial = -rng.random(states) * 3
            assert subject.admitted(prob, trans, initial)
            _parity(subject, prob, trans, initial)


def test_c3_banded_with_finite_floor(subject):
    rng = np.random.default_rng(290309)
    states = 40
    trans = np.full((states, states), -700.)
    for i in range(states):
        for j in range(max(0, i - 3), min(states, i + 4)):
            trans[i, j] = -float(abs(i - j)) - .125
    prob = -rng.random((29, states)) * 21
    initial = -rng.random(states)
    _parity(subject, prob, trans, initial)


def test_c4_dense_transitions_and_interior_minimum(subject):
    rng = np.random.default_rng(431173)
    prob = -rng.random((19, 13))
    trans = -rng.random((13, 13)) * 5
    trans[7, 3] = -99.
    initial = -rng.random(13)
    _parity(subject, prob, trans, initial)


def test_c5_equal_scores_choose_first_original_index(subject):
    prob = np.zeros((17, 7))
    trans = np.full((7, 7), -2.)
    state, score = _parity(subject, prob, trans, np.zeros(7))
    _same(state, np.zeros(17, dtype=np.uint16))
    _same(score, np.array([-32.]))


def test_c6_floor_transition_can_win(subject):
    prob = np.array([[0., -100., -100.], [-100., -100., 0.]])
    trans = np.array([[-10., -1., -10.], [-1., -10., -1.], [-1., -1., -10.]])
    state, score = _parity(subject, prob, trans, np.zeros(3))
    _same(state, np.array([0, 2], dtype=np.uint16))
    _same(score, np.array([-10.]))


def test_c7_floor_argmax_occurs_after_rounded_addition(subject):
    floor = -float(2 ** 54)
    prob = np.array([[-1., 0.], [0., -float(2 ** 55)]])
    trans = np.array([[floor, -1.], [floor, -1.]])
    # Independently establish the adversarial condition: pre-add max is1,
    # but the actual two rounded floor sums tie and first-index max is0.
    assert np.argmax(prob[0]) == 1
    assert prob[0, 0] + floor == prob[0, 1] + floor
    state, score = _parity(subject, prob, trans, np.zeros(2))
    _same(state, np.array([0, 0], dtype=np.uint16))
    _same(score, np.array([floor]))


def test_c8_one_frame_and_one_state(subject):
    state, score = _parity(subject, np.array([[-2., -1., -1.]]), np.zeros((3, 3)), np.zeros(3))
    _same(state, np.array([1], dtype=np.uint16))
    _same(score, np.array([-1.]))
    state, score = _parity(subject, np.array([[-1.], [-2.], [-3.]]), np.array([[-4.]]), np.array([-5.]))
    _same(state, np.zeros(3, dtype=np.uint16))
    _same(score, np.array([-19.]))


def test_c9_extremes_subnormal_and_signed_zero(subject):
    large = -np.finfo(np.float64).max
    tiny = np.nextafter(np.float64(0), np.float64(-1))
    cases = [
        (np.full((4, 3), large), np.full((3, 3), large), np.full(3, large)),
        (np.array([[tiny, 0.], [tiny, tiny], [0., tiny]]), np.array([[tiny, 0.], [0., tiny]]), np.array([tiny, 0.])),
        (np.array([[-0., -0.], [-0., -0.]]), np.array([[0., -0.], [-0., 0.]]), np.array([-0., -0.])),
        (np.array([[-0., -0.], [-0., -0.]]), np.array([[-0., 0.], [0., -0.]]), np.array([-0., -0.])),
    ]
    with np.errstate(over="ignore", under="ignore"):
        for index, (prob, trans, initial) in enumerate(cases):
            assert subject.admitted(prob, trans, initial) is (index != 0)
            _parity(subject, prob, trans, initial)


def test_c10_noncontiguous_array_views(subject):
    prob = (-np.arange(96, dtype=np.float64)).reshape(12, 8)[::2, ::-2]
    trans = (-np.arange(64, dtype=np.float64)).reshape(8, 8)[::2, ::-2]
    initial = (-np.arange(8, dtype=np.float64))[::-2]
    assert not prob.flags.c_contiguous and subject.admitted(prob, trans, initial)
    _parity(subject, prob, trans, initial)


def test_c11_outside_domain_uses_genuine_original_fallback(subject, monkeypatch):
    def forbidden(*args):
        raise AssertionError("Unsupported input reached optimized recurrence")
    monkeypatch.setattr(subject, "_floor_recurrence", forbidden)
    for dtype, positive in ((np.float32, False), (np.float64, True)):
        prob = np.array([[0., -2.], [-2., 0.]], dtype=dtype)
        if positive:
            prob[0, 0] = .25
        trans = np.array([[0., -1.], [-1., 0.]], dtype=dtype)
        initial = np.zeros(2, dtype=dtype)
        assert not subject.admitted(prob, trans, initial)
        _parity(subject, prob, trans, initial)
    prob = np.zeros((3, 2))
    trans = np.zeros((2, 2))
    initial = np.zeros(3)
    assert not subject.admitted(prob, trans, initial)
    original = subject.pinned_module("librosa.sequence")._viterbi
    with pytest.raises(Exception) as expected:
        original(prob, trans, initial)
    with pytest.raises(type(expected.value)) as actual:
        subject.viterbi_exact(prob, trans, initial)
    assert str(actual.value) == str(expected.value)


def _private_function(function, globals_copy):
    clone = types.FunctionType(function.__code__, globals_copy, function.__name__,
                               function.__defaults__, function.__closure__)
    clone.__kwdefaults__ = dict(function.__kwdefaults__ or {})
    return clone


def test_c12_original_pyin_frontend_isolated_exact_parity(subject):
    pitch = subject.pinned_module("librosa.core.pitch")
    sequence = subject.pinned_module("librosa.sequence")
    original_recurrence = sequence._viterbi
    original_frontend = pitch.pyin
    original_viterbi = sequence.viterbi
    reached = []

    def private_recurrence(*args):
        assert subject.admitted(*args)
        reached.append(args[0].shape)
        return subject.viterbi_exact(*args)

    # Each function gets a new globals dictionary. Neither installed module nor
    # the original function globals is patched, even temporarily.
    private_viterbi = _private_function(original_viterbi,
        dict(original_viterbi.__globals__, _viterbi=private_recurrence))
    proxy = types.SimpleNamespace(viterbi=private_viterbi,
        transition_local=sequence.transition_local, transition_loop=sequence.transition_loop)
    private_pyin = _private_function(original_frontend, dict(original_frontend.__globals__, sequence=proxy))
    rate = 32000
    t = np.arange(rate, dtype=np.float64) / rate
    rng = np.random.default_rng(743053)
    signals = [np.zeros(rate, dtype=np.float32),
        (.2 * np.sin(2 * np.pi * 440 * t)).astype(np.float32),
        (.15 * np.sin(2 * np.pi * (220 * t + 220 * t * t))
         + .001 * rng.standard_normal(rate)).astype(np.float32)]
    arguments = dict(fmin=65, fmax=1800, sr=rate, frame_length=2048,
                     hop_length=320, center=True, fill_na=np.nan)
    for signal in signals:
        before = signal.tobytes()
        expected = original_frontend(signal, **arguments)
        actual = private_pyin(signal, **arguments)
        assert len(actual) == len(expected) == 3
        for got, wanted in zip(actual, expected):
            _same(got, wanted)
        assert signal.tobytes() == before
        assert sequence._viterbi is original_recurrence
        assert sequence.viterbi is original_viterbi and pitch.pyin is original_frontend
        assert original_frontend.__globals__["sequence"] is sequence
        assert original_viterbi.__globals__["_viterbi"] is original_recurrence
    assert len(reached) == len(signals)
