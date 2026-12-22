"""The words a song leaves and enters on, for a transition that loops a word (DJAI-501, DJAI-065).

``leaving``: the last word of meaning that starts early enough before the hand-over to be caught in a loop of one beat.
``entering``: the first word of meaning of the line the song comes in on. The same word on both sides is a word match.

Limits: the words are Whisper's, which mishears sung words and times them to about 0.1 to 0.3 s. The loop's start is
therefore moved to the quietest point of the voice beside the heard start. No one has judged these choices by ear.

Lyrics stay in memory: what is returned holds times and a hash, never a word.
"""
from __future__ import annotations

import numpy as np

LOOP_FROM_BEATS = 8.0     # the loop starts within the song's last two bars ...
LOOP_ROOM_BEATS = 3.0     # ... and leaves room for the word and at least two repeats of it
ENTER_BEATS = 8.0         # the incoming word is in the first two bars of its line ...
PICKUP_BEATS = 1.0        # ... or in the pickup before them
MIN_WORD_S, MAX_WORD_S = 0.12, 3.0   # shorter is a transcription artefact, longer is a word with a silence in it
SEARCH_BACK_S, SEARCH_ON_S = 0.15, 0.05   # where the quietest point before the word is looked for
QUIET_S = 0.01            # window of that search


def _content(words: list[dict]) -> list[tuple[float, float, str]]:
    """``(start_s, end_s, hash)`` of the words of meaning, in time order."""
    from .reason.words import _bare, _is_content, _word_id      # deferred: the reason package pulls librosa
    from .structure.tokens import clean_words
    return [(float(w["start"]), float(w["end"]), _word_id(w["tok"]))
            for w in clean_words([{**w, "word": _bare(w["word"])} for w in words])
            if _is_content(w["tok"], None) and MIN_WORD_S <= w["end"] - w["start"] <= MAX_WORD_S]


def _quietest(voice: np.ndarray, at: int, rate: int) -> int:
    """The frame near ``at`` where the voice is quietest: a cut there takes the word with its whole attack."""
    win = max(1, int(QUIET_S * rate))
    a, b = max(0, at - int(SEARCH_BACK_S * rate)), min(len(voice), at + int(SEARCH_ON_S * rate))
    blocks = (b - a) // win
    if blocks < 2:
        return at
    power = (np.asarray(voice[a:a + blocks * win], np.float32).reshape(blocks, -1) ** 2).mean(axis=1)
    return a + int(np.argmin(power)) * win


def leaving(words: list[dict], voice: np.ndarray, out: int, beat: float, rate: int) -> dict | None:
    """``{"at": song frame, "id"}`` of the word to loop into the hand-over at song frame ``out``; None without one."""
    lo, hi = (out - LOOP_FROM_BEATS * beat) / rate, (out - LOOP_ROOM_BEATS * beat) / rate
    usable = [w for w in _content(words) if lo <= w[0] <= hi]
    if not usable:
        return None
    start, _, word_id = usable[-1]
    return {"at": _quietest(voice, int(start * rate), rate), "id": word_id}


def entering(words: list[dict], cue: int, beat: float, rate: int) -> dict | None:
    """The same for the first word of meaning of the line at song frame ``cue``."""
    lo, hi = (cue - PICKUP_BEATS * beat) / rate, (cue + ENTER_BEATS * beat) / rate
    first = next((w for w in _content(words) if lo <= w[0] < hi), None)
    return {"at": int(first[0] * rate), "id": first[2]} if first else None
