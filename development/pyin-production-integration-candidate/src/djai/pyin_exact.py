"""Private exact recurrence candidate; never patches librosa or the engine.

Reference: librosa 0.11.0 sequence._viterbi (librosa development team,
BSD-3-Clause). The implementation below is new; the installed original remains
the independent fallback/reference. No estimator parameters are changed.
"""
from functools import lru_cache
import hashlib
import importlib
from pathlib import Path
import sysconfig
import importlib.metadata

import numpy as np
from numba import njit


RUNTIME_PINS = {"librosa": "0.11.0", "numpy": "2.2.6", "scipy": "1.15.3",
                "numba": "0.68.0", "llvmlite": "0.50.0"}


SOURCE_PINS = {
    "librosa.sequence": (69164, "1253a1427630506928873c82d00ae0fdf1a6a35ba7653252d3bad8f2d37052e6"),
    "librosa.core.pitch": (34438, "f45cc429f9daa2276d750fa4f100641eae45991daf6e70050073088b86516b87"),
}


@lru_cache(maxsize=2)
def pinned_module(name):
    """Load only the exact observed installed source; no alternative download."""
    size, digest = SOURCE_PINS[name]
    for package, expected in RUNTIME_PINS.items():
        if importlib.metadata.version(package) != expected:
            raise ValueError("Runtime version differs from the fixed exact release")
    path = Path(sysconfig.get_path("purelib")) / (name.replace(".", "/") + ".py")
    if path.is_symlink() or path.resolve(strict=True) != path:
        raise ValueError("Pinned installed source is not a direct regular path")
    with path.open("rb") as stream:
        raw = stream.read(size + 1)
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Installed librosa source differs from the fixed reference")
    module = importlib.import_module(name)
    if Path(module.__file__).resolve() != path.resolve():
        raise ValueError("Imported librosa module differs from the pinned source")
    with path.open("rb") as stream:
        if stream.read(size + 1) != raw:
            raise ValueError("Installed reference changed during import")
    return module


def admitted(log_prob, log_trans, log_p_init):
    """Finite nonpositive float64 domain; no casts or repairs on dispatch."""
    arrays = (log_prob, log_trans, log_p_init)
    if any(type(x) is not np.ndarray or x.dtype != np.dtype("float64") for x in arrays):
        return False
    if log_prob.ndim != 2 or log_trans.ndim != 2 or log_p_init.ndim != 1:
        return False
    steps, states = log_prob.shape
    if steps < 1 or not 1 <= states <= 65536:
        return False
    if log_trans.shape != (states, states) or log_p_init.shape != (states,):
        return False
    if not all(np.isfinite(x).all() and not np.any(x > 0) for x in arrays):
        return False
    # A path contains at most 2*steps addends. Leave a factor-of-two margin
    # below float64 overflow, also covering each predecessor+floor comparison.
    # Large finite inputs outside this conservative bound use the original.
    safe_magnitude = np.finfo(np.float64).max / (4 * (steps + 1))
    return all(np.min(x) >= -safe_magnitude for x in arrays)


@njit(cache=False, fastmath=False)
def _floor_recurrence(log_prob, log_trans, log_p_init):
    steps, states = log_prob.shape
    floor = log_trans[0, 0]
    for i in range(states):
        for j in range(states):
            if log_trans[i, j] < floor:
                floor = log_trans[i, j]

    # Column lists keep original predecessor order. Signed zero is an explicit
    # entry when its bits differ from the floor, even though numeric == holds.
    offsets = np.zeros(states + 1, dtype=np.int64)
    for j in range(states):
        for i in range(states):
            x = log_trans[i, j]
            if x != floor or np.signbit(x) != np.signbit(floor):
                offsets[j + 1] += 1
    for j in range(states):
        offsets[j + 1] += offsets[j]
    predecessors = np.empty(offsets[-1], dtype=np.int64)
    transitions = np.empty(offsets[-1], dtype=np.float64)
    for j in range(states):
        cursor = offsets[j]
        for i in range(states):
            x = log_trans[i, j]
            if x != floor or np.signbit(x) != np.signbit(floor):
                predecessors[cursor] = i
                transitions[cursor] = x
                cursor += 1

    state = np.zeros(steps, dtype=np.uint16)
    value = np.zeros((steps, states), dtype=np.float64)
    ptr = np.zeros((steps, states), dtype=np.uint16)
    value[0] = log_prob[0] + log_p_init
    for t in range(1, steps):
        # Compute after-addition scores: argmax(value) alone loses rounding ties.
        floor_index = 0
        floor_score = value[t - 1, 0] + floor
        for i in range(1, states):
            score = value[t - 1, i] + floor
            if score > floor_score:
                floor_score = score
                floor_index = i
        for j in range(states):
            best = floor_score
            best_index = floor_index
            for at in range(offsets[j], offsets[j + 1]):
                i = predecessors[at]
                score = value[t - 1, i] + transitions[at]
                # <= also restores the actual transition's score bits if this
                # index was represented by an equal virtual floor candidate.
                if score > best or (score == best and i <= best_index):
                    best = score
                    best_index = i
            ptr[t, j] = best_index
            value[t, j] = log_prob[t, j] + best
    state[-1] = np.argmax(value[-1])
    for t in range(steps - 2, -1, -1):
        state[t] = ptr[t + 1, state[t + 1]]
    logp = value[-1:, state[-1]]
    return state, logp


def viterbi_exact(log_prob, log_trans, log_p_init):
    """Exact private candidate or the pinned original for unsupported inputs."""
    original = pinned_module("librosa.sequence")._viterbi
    if not admitted(log_prob, log_trans, log_p_init):
        return original(log_prob, log_trans, log_p_init)
    return _floor_recurrence(log_prob, log_trans, log_p_init)
