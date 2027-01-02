"""The kits, one a style, as data (DJAI-683): what ``sounds_kits`` builds. A recording is named as a ``hit.*`` sound of
``hits.json`` or as ``(pack, file)``. Every number is our own choice, made to be changed by what is measured in a beat and,
at last, by the owner's ear; none of it has been heard.
"""
from __future__ import annotations

_PI = "hits-sonic-pi"
DEEP = (_PI, "etc/samples/drum_heavy_kick.flac")       # recorded bass drums
HARD = (_PI, "etc/samples/drum_bass_hard.flac")
SOFT = (_PI, "etc/samples/drum_bass_soft.flac")

# style: (what it is, the values of the made part, the recording laid in)
KICKS = {
    "club": ("club kick: tuned sub, punch, click and a recorded bass drum",
             {"tune": 50, "length": 0.43, "punch": 0.45, "click": 0.35, "drive": 0.55, "harmonics": 0.7}, DEEP),
    "house": ("round house kick with a recorded bass drum in it",
              {"tune": 50, "length": 0.45, "punch": 0.35, "click": 0.35, "drive": 0.15, "harmonics": 0.65}, HARD),
    "afro": ("deep soft-edged Afro house kick",
             {"tune": 47, "length": 0.50, "punch": 0.40, "click": 0.20, "drive": 0.25, "harmonics": 0.8}, SOFT),
    "amapiano": ("soft short amapiano kick that stays under the log drum",
                 {"tune": 45, "length": 0.34, "punch": 0.25, "click": 0.10, "drive": 0.15, "harmonics": 0.3}, SOFT),
    "reggaeton": ("short hard reggaeton kick with a knock",
                  {"tune": 57, "length": 0.32, "punch": 0.55, "click": 0.35, "drive": 0.55, "harmonics": 0.6}, DEEP),
    "khaleeji": ("dry punchy kick for Gulf pop in a club",
                 {"tune": 55, "length": 0.36, "punch": 0.5, "click": 0.35, "drive": 0.35, "harmonics": 0.6}, HARD),
}

_CLAP = {"tune": 0.0, "length": 1.0, "snap": 0.5, "width": 0.5, "room": 0.3, "drive": 0.35, "body": 0.0, "air": 0.6}
# style: (what it is, values, the recordings laid on the strike)
CLAPS = {
    "club": ("big club clap: made bursts with real hands on them", {**_CLAP, "snap": 0.6, "width": 1.0, "room": 0.35, "drive": 0.45, "air": 0.8},
             ("hit.clap_group", "hit.clap_tight")),
    "house": ("warm house clap with real hands", _CLAP, ("hit.clap_group", "hit.clap_dry")),
    "afro": ("dry low hand clap for Afro house", {**_CLAP, "tune": -2.0, "snap": 0.3, "room": 0.25, "drive": 0.2},
             ("hit.clap_body", "hit.clap_group")),
    "amapiano": ("short light clap-snap", {**_CLAP, "tune": 3.0, "length": 0.6, "snap": 0.7, "width": 0.3, "room": 0.2, "drive": 0.15},
                 ("hit.clap_dry",)),
    "reggaeton": ("dembow snare: shell tone, made noise and a recorded snare",
                  {**_CLAP, "tune": 2.0, "length": 0.65, "snap": 0.8, "width": 0.2, "room": 0.15, "drive": 0.5, "body": 0.8},
                  ("hit.snare_acoustic",)),
    "khaleeji": ("wide group clap, many hands", {**_CLAP, "length": 1.1, "width": 0.8, "room": 0.4, "drive": 0.3},
                 ("hit.clap_group", "hit.clap_body")),
}

# style: (closed hat, open hat, shaker, ride, percussion), each a recording played take by take
TOPS = {
    "club": ("hit.hat_real", "hit.ohat_real", "hit.shaker_fast", "hit.ride", "hit.tambourine_jingle"),
    "house": ("hit.hat_real", "hit.ohat_real", "hit.shaker_fast", "hit.ride", "hit.conga_high"),
    "afro": ("hit.hat_real", "hit.ohat_real", "hit.shaker_soft", "hit.ride_bell", "hit.conga"),
    "amapiano": ("hit.hat_real", "hit.ohat_real", "hit.shaker_soft", "hit.ride_sizzle", "hit.woodblock"),
    "reggaeton": ("hit.hat_real", "hit.ohat_real", "hit.shaker_fast", "hit.ride_bell", "hit.cowbell_muted"),
    "khaleeji": ("hit.hat_real", "hit.ohat_real", "hit.tambourine_jingle", "hit.ride", "hit.darbuka_tek"),
}

# the track "level" to write with each piece, on top of the automatic balance by role (which a sound cannot set itself):
# set until the beat's 2.5 to 5 kHz came to about 3 to 4 dB over a measured remix's drums, from 6 (drum_judge); nobody has heard it
LEVELS = {"kick": 0, "clap": -15, "hat": -5, "openhat": -5, "shaker": -9, "ride": -6, "perc": -5}

# ---- what differs from the base, by measurement against released beats (no listening verdict on drums counts: the
# listening model could not tell good kits from bad ones)
# dB a style's kick is cut by around 260 Hz ("dip_db"). Released range of the kick's low middle: not known, n=1 (set 1's
# kick, split out; in other released remixes the splitter puts the kick's lows with the bass). So no style is cut.
DIP_DB: dict[str, float] = {}
# How long a kick's body is held before it falls: what ``kick_choice`` writes, and the kit kicks' own default where named
# in ``HELD_ALWAYS``, so that a hand-written kick without "sustain" is not thin (one was 14 dB down at 100 ms, where the
# released club kicks are 2 to 4 down).
SUSTAIN = {"club": 0.7, "house": 0.5, "afro": 0.65, "amapiano": 0.0, "reggaeton": 0.4, "khaleeji": 0.5}
HELD_ALWAYS = ("club", "house", "afro")        # these take the chooser's "sustain" and "length" when none is written
# The length the chooser writes, in beats: club and house full to 100 ms and gone by 200, as the two released club kicks
# read (0.88 of a beat still rang at 200 ms); no Afro house kick has been read. A kit's default is the one at 124 BPM.
LENGTH_BEATS = {"amapiano": 0.7, "afro": 1.05, "club": 0.53, "house": 0.53}


def usual_length(kit: str, bpm: float = 124) -> float:
    return round(min(max(LENGTH_BEATS.get(kit, 0.88) * 60 / bpm, 0.24), 0.55), 2)


KNOCK_BELOW = {"house": 700, "afro": 700}       # Hz: the recorded bass drum's beater knock is kept under this
VARIED = ("afro",)                              # the kick's length, click and level differ a little from hit to hit
ROUNDS = ((1.0, 0.0, 0.0), (0.9, 0.05, -0.8), (1.06, -0.05, -0.4))    # three in turn: length, click added, dB
HAT_AIR = {"club": 1.0, "house": 1.0, "afro": 1.0}     # lift of hats and shaker over 6 kHz (0 to 1), their tips rounded off
LEVELS_BY = {"club": {"hat": 1, "openhat": 1, "shaker": -3}, "house": {"hat": 4, "openhat": 4, "shaker": 0},
             "afro": {"hat": 3, "openhat": 3, "shaker": -1}}


def levels(style: str) -> dict:
    """The track levels to write with a style's kit (``LEVELS``, with what that style changes)."""
    kit = {"afro_house": "afro"}.get(style, style)
    return {**LEVELS, **LEVELS_BY.get(kit, {})}
