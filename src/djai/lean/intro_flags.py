"""Named scenario flags per song for bulk intro runs (pure functions over plain dicts, no audio).

The owner will run many songs and tune the rules from what happened to which song, so every report row carries the
scenarios that applied to it. A flag is EVIDENCE or a PROPOSAL, never a verdict: no flag changes the engine's cue or
the audio. All rules are general (numbers and bar patterns only); facts about one song belong in data files
(``confirmed.json``), never here. Thresholds are engineering policy, not calibrated on a corpus.

Inputs: ``info`` = ``deck.info`` of ``cli.build_deck`` (may be ``{}``), ``rec`` = the song's ``analysis.json`` record
(or None). Keys read: ``rec['bars']['vocal_active']`` / ``['tokens']``, ``rec['first_vocal_bar']``,
``rec['grid']['bars']`` / ``['regular']``, ``rec['source']['duration_s']``, ``info['intro_kind']``,
``info['native_intro']``, ``info['native_intro_skipped']``, ``info['quality']``, ``info['tail_silence_s']``.
"""

from __future__ import annotations

import numpy as np

MISSED_RUN_BARS = 8  # an unbroken run of vocal-active bars without any transcribed word this long is suspicious
MISSED_MIN_GAP_BARS = (
    4  # ... and must start at least this many bars before the engine's first-vocal bar
)
PICKUP_LOUD_DB = 3.0  # a native pickup within this many dB of the singing level may be a real vocal line
FAR_WORD_BARS = 4  # cue and first transcribed word further apart than this: spoken / wordless opening
TAIL_SILENCE_S = 2.0  # silence at the end of the output this long is flagged
SHORT_SONG_S = 120.0  # engineering policy: shorter than this is flagged (the hard refusal is MIN_SONG_SECONDS)
SILENCE_DB = (
    -60.0
)  # sample level (dBFS) under which a frame counts as silent for the tail check

# flag -> (rule, meaning, default severity). The meaning is the generic sentence the batch table shows.
FLAGS: dict[str, dict] = {
    "ok_native": {
        "rule": "DJAI-315",
        "severity": "info",
        "meaning": "the song's own clean opening was used as the 8-bar intro",
    },
    "ok_generated": {
        "rule": "DJAI-011",
        "severity": "info",
        "meaning": "the generated 8-bar intro was used",
    },
    "native_refused": {
        "rule": "DJAI-315",
        "severity": "info",
        "meaning": "the song's own opening did not qualify (reason kind in the details), generated intro used",
    },
    "irregular_grid": {
        "rule": None,
        "severity": "check",
        "meaning": "the bar grid is irregular, so the native intro is not attempted and bar timing is less sure",
    },
    "pickup_loud": {
        "rule": "DJAI-318",
        "severity": "check",
        "meaning": "the kept pickup is nearly as loud as singing and may be a real vocal line",
    },
    "spoken_or_wordless_opening": {
        "rule": None,
        "severity": "check",
        "meaning": "the cue is far from the first transcribed word (spoken or wordless opening)",
    },
    "possible_missed_opening_vocal": {
        "rule": "DJAI-323",
        "severity": "check",
        "meaning": "a long vocal-active run without transcribed words sits before the cue: "
        "a sung opening section may have been missed (proposal only)",
    },
    "tail_silence": {
        "rule": None,
        "severity": "info",
        "meaning": "the output ends with silence",
    },
    "short_song": {
        "rule": "DJAI-321",
        "severity": "info",
        "meaning": "the song is short",
    },
    "refused": {
        "rule": None,
        "severity": "check",
        "meaning": "the song was refused or failed; the other songs ran",
    },
}


def _flag(name: str, why: str, **extra) -> dict:
    spec = FLAGS[name]
    return {
        "flag": name,
        "rule": spec["rule"],
        "why": why,
        "severity": spec["severity"],
        **extra,
    }


def skipped_kind(reason: str | None) -> str:
    """Generic kind of the engine's native-intro refusal text (``info['native_intro_skipped']``)."""
    r = (reason or "").lower()
    table = (
        ("irregular", "irregular_grid"),
        ("native intro error", "error"),
        ("kick pattern unreliable", "kick_pattern_unreliable"),
        ("vocal / asr word", "vocal_in_window"),
        ("clean bars", "too_few_clean_bars"),
        ("fewer than", "too_few_clean_bars"),
        ("near-silent", "too_few_clean_bars"),
        ("drums present in only", "drums_missing"),
        ("no vocal stem", "no_vocal_stem"),
        ("too short", "song_too_short"),
        ("no clean 8-bar", "no_clean_window"),
    )
    for needle, kind in table:
        if needle in r:
            return kind
    return "other" if r else "unknown"


def missed_opening_run(vocal_active, tokens, cue: int | None) -> tuple[int, int] | None:
    """(first bar, last bar + 1) of the earliest unbroken run of >= ``MISSED_RUN_BARS`` vocal-active bars with no
    transcribed word that ends at or before ``cue`` and starts at least ``MISSED_MIN_GAP_BARS`` bars before it, else None.
    """
    if cue is None or vocal_active is None or tokens is None:
        return None
    n = min(len(vocal_active), len(tokens))
    start = None
    for i in range(n + 1):
        wordless = i < n and bool(vocal_active[i]) and not str(tokens[i]).strip()
        if wordless and start is None:
            start = i
        elif not wordless and start is not None:
            if (
                i - start >= MISSED_RUN_BARS
                and i <= cue
                and cue - start >= MISSED_MIN_GAP_BARS
            ):
                return start, i
            start = None
    return None


def tail_silence_s(pcm, rate: int, floor_db: float = SILENCE_DB) -> float:
    """Seconds of silence (every sample under ``floor_db`` dBFS) at the end of ``pcm``."""
    x = np.abs(np.asarray(pcm, dtype=np.float32))
    if x.ndim == 2:
        x = x.max(axis=1)
    loud = np.nonzero(x > 10 ** (floor_db / 20))[0]
    last = int(loud[-1]) + 1 if len(loud) else 0
    return round((len(x) - last) / rate, 2)


def refused_flags(reason: str) -> list[dict]:
    """Flags of a refused song from its reason text (``intros.safe_reason``)."""
    out = [_flag("refused", f"refused: {reason}")]
    if reason.startswith("SongTooShort"):
        out.append(
            _flag("short_song", f"shorter than the minimum song length: {reason}")
        )
    return out


def scenario_flags(info: dict, rec: dict | None, *, has_confirmed: bool) -> list[dict]:
    """Scenario flags of one song: ``[{flag, rule, why, severity, ...}]`` (see the module docstring)."""
    info = info or {}
    rec = rec or {}
    flags: list[dict] = []
    bars_rec = rec.get("bars") or {}
    grid = rec.get("grid") or {}
    gbars = grid.get("bars") or []
    cue = rec.get("first_vocal_bar", info.get("cue_bar"))
    cue = None if cue is None else int(cue)

    def bar_s(b):
        return round(float(gbars[b]), 2) if 0 <= b < len(gbars) else None

    kind = info.get("intro_kind")
    if kind == "native":
        n = info.get("native_intro") or {}
        flags.append(
            _flag(
                "ok_native",
                f"native intro of {n.get('passage_bars')} own bars + {n.get('fill_bars')} fill bars",
            )
        )
        rel = (n.get("pickup") or {}).get("rel_db")
        if isinstance(rel, (int, float)) and rel >= -PICKUP_LOUD_DB:
            flags.append(
                _flag(
                    "pickup_loud",
                    f"the pickup is {rel:+.1f} dB re singing level (limit: within {PICKUP_LOUD_DB:g} dB)",
                )
            )
    elif kind == "generated":
        skipped = info.get("native_intro_skipped")
        flags.append(
            _flag(
                "ok_generated",
                "generated 8-bar intro"
                + (f" (native not used: {skipped})" if skipped else ""),
            )
        )
        if skipped:
            k = skipped_kind(skipped)
            f = _flag(
                "native_refused", f"native intro refused ({k}): {skipped}", kind=k
            )
            if k == "error":
                f["severity"] = "check"
            flags.append(f)
    if (
        grid.get("regular") is False
        or (info.get("quality") or {}).get("grid_regular") is False
        or skipped_kind(info.get("native_intro_skipped")) == "irregular_grid"
    ):
        flags.append(_flag("irregular_grid", "the bar grid is not regular"))

    active, tokens = bars_rec.get("vocal_active"), bars_rec.get("tokens")
    if tokens is not None and cue is not None:
        first_word = next((i for i, t in enumerate(tokens) if str(t).strip()), None)
        if first_word is None:
            flags.append(
                _flag(
                    "spoken_or_wordless_opening",
                    f"no transcribed word at all; cue at bar {cue}",
                )
            )
        elif abs(cue - first_word) >= FAR_WORD_BARS:
            flags.append(
                _flag(
                    "spoken_or_wordless_opening",
                    f"cue at bar {cue} ({bar_s(cue)} s), first transcribed word at bar {first_word} "
                    f"({bar_s(first_word)} s): {abs(cue - first_word)} bars apart (limit {FAR_WORD_BARS})",
                )
            )
        if not has_confirmed:
            run = missed_opening_run(active, tokens, cue)
            if run is not None:
                a, b = run
                flags.append(
                    _flag(
                        "possible_missed_opening_vocal",
                        f"bars {a}-{b - 1} ({b - a} bars from {bar_s(a)} s) are vocal-active without any "
                        f"transcribed word, before the cue at bar {cue} ({bar_s(cue)} s); needs confirmation",
                        proposed_first_vocal_s=bar_s(a),
                    )
                )

    tail = info.get("tail_silence_s")
    if isinstance(tail, (int, float)) and tail >= TAIL_SILENCE_S:
        flags.append(
            _flag(
                "tail_silence",
                f"{tail:.1f} s of silence at the end (limit {TAIL_SILENCE_S:g} s)",
            )
        )
    dur = (rec.get("source") or {}).get("duration_s")
    if isinstance(dur, (int, float)) and dur < SHORT_SONG_S:
        flags.append(
            _flag("short_song", f"{dur:.0f} s long (flagged under {SHORT_SONG_S:g} s)")
        )
    return flags
