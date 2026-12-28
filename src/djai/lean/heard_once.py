"""A measurement of audio made once for each piece of audio (DJAI-538).

One song is remade several times (``bar_mend``), and each remake measures the same source stems again. ``heard_once`` keeps
the result of a slow reading by the CONTENT of its audio (a digest of every sample) and its other arguments, so the same
samples give the very same numbers and anything changed is measured anew. Only small results are meant for it: arrays of
times and strengths, not audio.
"""
from __future__ import annotations

import functools
import hashlib
import threading
from collections import OrderedDict

import numpy as np

KEPT = 48                   # readings; a remake asks for about 20


def heard_once(read):
    """``read(audio, *more)`` with its last ``KEPT`` answers kept. The caller gets copies: it may change them."""
    kept: OrderedDict = OrderedDict()
    lock = threading.Lock()

    def copied(found):
        return type(found)(np.array(x) for x in found) if isinstance(found, (tuple, list)) else np.array(found)

    @functools.wraps(read)
    def ask(x: np.ndarray, *more):
        whole = np.ascontiguousarray(x)
        key = (hashlib.sha256(whole.data.cast("B") if whole.size else b"").digest(),
               whole.shape, whole.dtype.str, more)
        with lock:
            if key in kept:
                kept.move_to_end(key)
                return copied(kept[key])
        found = read(x, *more)
        with lock:
            kept[key] = copied(found)
            while len(kept) > KEPT:
                kept.popitem(last=False)
        return found

    return ask
