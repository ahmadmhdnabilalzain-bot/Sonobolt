"""Starting chains by role and style (DJAI-683): ``(kind, settings)`` lists that ``devices.preset`` turns into a ``Chain``.

Compressor thresholds in these are counted from the part's own loud level, saturation and clipping from its own peaks,
so a chain means the same on a quiet part and a hot one; the level of a part in the mix is the renderer's balance, not the chain's.

Sources. The habits are common mixing practice (high-pass what does not need lows, a mono low end under about 120 Hz, a
2:1 bus compressor with a slow attack after the SSL G-series habit, a fast low-ratio compressor and de-esser on a voice).
**The particular numbers are our judgement.** No chain of a drum clips: measured on the hits builder's club beat, the drum
clips and the master's clipper took 4 to 5 dB of kick and clap attack (1 January 2027). The voice's de-esser depth (10 dB) is what the
craft builder found right on one song. Nothing has been listened to.
"""
from __future__ import annotations

from .score import ROLES

STYLES = ("club", "house", "afro_house", "amapiano", "reggaeton", "future_rave")


def _eq(highpass=0.0, slope=12, bands=(), **more):
    return ("eq", {"highpass": highpass, "highpass_slope": slope, "bands": list(bands), **more})


def _shave(db: float):
    """A light soft clip of a part's or a bus's own peaks: ``db`` under its 99.9th percentile."""
    return ("clip", {"relative": True, "ceiling_db": -db, "knee_db": 3.0})


def _wide(db: float):
    """At least this wide (side ``db`` under the middle): only a narrower part is widened, and mono stays as it was."""
    return ("widen", {"side_db": -db, "above_hz": 350.0})


# Kick and bass are cut under this (24 dB an octave, -1 dB at 41 Hz, the lowest note the bass line writes). The production
# builder measured up to a sixth of the power under 45 Hz on the example remixes and none there on the releases.
_LOW_CUT = 35


_BASE = {
    "kick": [_eq(_LOW_CUT, 24), ("transient", {"attack_db": 2.0})],
    "snare": [_eq(110, 12, [[200, 1.5, 1.2], [5000, 2.0, 0.8]]), ("transient", {"attack_db": 2.0}),
              ("saturation", {"drive_db": 3.0})],
    "hats": [_eq(300, 24, high_shelf_hz=9000, high_shelf_db=1.0), ("width", {"width": 1.3})],
    "percussion": [_eq(150, 12), ("transient", {"attack_db": 1.0}), ("width", {"width": 1.3, "mono_below": 200})],
    "bass": [_eq(_LOW_CUT, 24), ("saturation", {"drive_db": 4.0, "bias": 0.1}),
             ("compressor", {"ratio": 3.0, "threshold_db": -6.0, "attack_ms": 15, "release_ms": 100}), _shave(2),
             ("width", {"mono_below": 120})],
    "chords": [_eq(180, 12), ("chorus", {"mix": 0.25}), _wide(4), ("width", {"width": 1.3, "mono_below": 200})],
    "lead": [_eq(200, 12, [[3000, 1.5, 1.0]]), ("saturation", {"drive_db": 2.0}), _wide(5), _shave(4)],
    "texture": [_eq(300, 12, lowpass=12000), _wide(3), ("width", {"width": 1.5, "mono_below": 300})],
    "voice": [_eq(90, 24, [[3500, 2.0, 0.8]], high_shelf_hz=10000, high_shelf_db=1.5),
              ("compressor", {"ratio": 3.0, "threshold_db": -10.0, "attack_ms": 5, "release_ms": 90}),
              ("deesser", {"range_db": 10.0})],
    "song": [_eq(30, 12)],
    "fx": [_eq(150, 12), ("width", {"width": 1.2, "mono_below": 150})],
}

_BY_STYLE = {
    "club": {
        "kick": [_eq(_LOW_CUT, 24, [[60, 1.5, 1.0]]), ("transient", {"attack_db": 3.0})],
        "snare": [_eq(110, 12, [[200, 1.5, 1.2], [5000, 2.0, 0.8]]), ("transient", {"attack_db": 2.0}),
                  ("saturation", {"drive_db": 3.0})],
        "bass": [_eq(_LOW_CUT, 24), ("saturation", {"drive_db": 7.0, "bias": 0.15}),
                 ("compressor", {"ratio": 4.0, "threshold_db": -6.0, "attack_ms": 10, "release_ms": 80}), _shave(2),
                 ("width", {"mono_below": 130})],
    },
    "afro_house": {
        "kick": [_eq(_LOW_CUT, 24), ("transient", {"attack_db": 1.0})],
        "snare": [_eq(110, 12, [[200, 1.5, 1.2], [5000, 2.0, 0.8]]), ("transient", {"attack_db": 2.0}),
                  ("saturation", {"drive_db": 3.0})],
        "percussion": [_eq(120, 12), ("transient", {"attack_db": 1.5}),
                       ("width", {"width": 1.5, "mono_below": 200})],
        "bass": [_eq(_LOW_CUT, 24), ("saturation", {"drive_db": 3.0}),
                 ("compressor", {"ratio": 2.5, "threshold_db": -6.0, "attack_ms": 20, "release_ms": 120}), _shave(2),
                 ("width", {"mono_below": 120})],
    },
    "amapiano": {
        "kick": [_eq(_LOW_CUT, 24), ("transient", {"attack_db": 0.0, "sustain_db": -2.0})],
        # the log drum carries the tune: keep its attack and its growl
        "bass": [_eq(_LOW_CUT, 24), ("transient", {"attack_db": 2.0}), ("saturation", {"drive_db": 6.0, "bias": 0.2}),
                 _shave(2), ("width", {"mono_below": 110})],
    },
    "reggaeton": {
        "kick": [_eq(30, 24), ("transient", {"attack_db": 2.0})],
        # the dembow is what the style is known by: its attack is given up last
        "snare": [_eq(130, 12, [[220, 2.0, 1.2], [4500, 2.5, 0.8]]), ("transient", {"attack_db": 3.0}),
                  ("saturation", {"drive_db": 4.0})],
        "bass": [_eq(_LOW_CUT, 24), ("saturation", {"drive_db": 4.0, "bias": 0.1}),
                 ("compressor", {"ratio": 3.0, "threshold_db": -6.0, "attack_ms": 15, "release_ms": 100}), _shave(2),
                 ("width", {"mono_below": 120})],
    },
    # from its style's builder, not heard: the lead sits under the kick and the low end, so it is cut at 2.6 kHz and up
    "future_rave": {
        "lead": [_eq(200, 24, [[2600, -7.0, 0.7]], high_shelf_hz=6000, high_shelf_db=-3.0), _shave(4)],
    },
}

_BUSES = {
    "drums": [("glue", {"ratio": 2.0, "threshold_db": -4.0, "attack_ms": 30, "release_ms": 120}),
              ("saturation", {"drive_db": 2.0, "mix": 0.5})],
    "drums.parallel": [("parallel", {"level_db": -10.0, "steps": [
        ("compressor", {"ratio": 8.0, "threshold_db": -18.0, "attack_ms": 3, "release_ms": 60, "makeup_db": 6.0})]})],
    "music": [("glue", {"ratio": 1.5, "threshold_db": -6.0, "attack_ms": 40, "release_ms": 200}), _shave(3)],
    "voice": [("glue", {"ratio": 2.0, "threshold_db": -5.0, "attack_ms": 15, "release_ms": 120})],
}

# The loudness is the score's (``master.lufs``); these are the rest of the master chain.
# ``clip_db`` here (or a score's) is a request: the master grants at most 2 dB of it, and only as much as keeps the hits
# (``least_attack_db``, ``least_crest_db`` of ``devices_master``), and reports what it took.
# A style whose kick is soft under a loud low line (amapiano): the kick's own track is soft-clipped this far under its own
# peak before it meets the others. One kick of 18 dB of peak over average made half the drops' highest peaks on song 99 and
# held the finished file at -12.5 LUFS; with this it reached -10.9 at the same asked loudness (the style builder's figures).
SOFT_KICK_CLIP = {"kind": "clip", "relative": True, "ceiling_db": -4.0, "knee_db": 3.0}      # a strip's step, as a score writes it

_MASTERS = {
    "club": {"glue_ratio": 1.6, "clip_db": 3.0, "mono_below": 120.0, "tilt_db": 0.5},
    "house": {"glue_ratio": 1.5, "clip_db": 2.0, "mono_below": 110.0},
    "afro_house": {"glue_ratio": 1.3, "clip_db": 2.5, "mono_below": 110.0},
    "amapiano": {"glue_ratio": 1.3, "clip_db": 2.0, "mono_below": 100.0},
    "reggaeton": {"glue_ratio": 1.6, "clip_db": 3.0, "mono_below": 110.0},
    # asked by its style's builder: the loudness gives way to the hits (the style asks -11 LUFS), no chains of its own
    "future_rave": {"glue_ratio": 1.4, "clip_db": 1.5, "mono_below": 120.0, "tilt_db": 0.0},
}

# Keeping one part clear of another: the settings of a ``dynamic_eq`` on the part that gives way; the key is the other one.
_CLEAR = {
    "voice_over_lead": {"shape": "bell", "hz": 2500, "q": 0.8, "range_db": 4.0, "ratio": 3.0, "threshold_db": -18.0,
                        "attack_ms": 10, "release_ms": 180},
    "voice_over_chords": {"shape": "bell", "hz": 1500, "q": 0.7, "range_db": 3.0, "ratio": 2.5, "threshold_db": -18.0,
                          "attack_ms": 15, "release_ms": 220},
    # the singer makes room in the music only while singing: 1 to 4 kHz down by up to 2.5 dB
    "voice_over_music": {"shape": "band", "hz": 1000, "top_hz": 4000, "range_db": 2.5, "ratio": 6.0, "threshold_db": -18.0,
                         "attack_ms": 10, "release_ms": 180},
    "kick_over_bass": {"shape": "low", "hz": 110, "range_db": 7.0, "ratio": 6.0, "threshold_db": -15.0,
                       "attack_ms": 1, "release_ms": 90},
}


def chain_for(role: str, style: str) -> list:
    if role not in ROLES:
        raise ValueError(f"role is one of {', '.join(ROLES)}")
    return _BY_STYLE.get(style, {}).get(role, _BASE[role])


def bus_for(name: str) -> list:
    if name not in _BUSES:
        raise ValueError(f"a bus preset is one of {', '.join(_BUSES)}")
    return _BUSES[name]


def master_for(style: str) -> dict:
    return dict(_MASTERS.get(style, _MASTERS["house"]))


def clear_for(name: str) -> dict:
    if name not in _CLEAR:
        raise ValueError(f"this is one of {', '.join(_CLEAR)}")
    return dict(_CLEAR[name])
