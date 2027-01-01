"""Played khaleeji, Arabic and desi rhythms as clips of the remix score (DJAI-696).

    tracks("maqsum", start=33, bars=16, bpm=117)      # score tracks, one a stroke, ready for the score's "tracks"

A rhythm is written bar by bar: ``A`` the plain bar, ``B`` with the small strokes between, ``F`` the fill. ``phrase`` says
which bar comes when ("ABAF"); with ``fill_every`` only every that many bars end in the fill. A pattern has 16 places a
bar, or 12 where the feel is in threes (they are spread over the same four beats, so it lies on the remix's grid).
``X`` hard, ``x`` normal, ``o`` soft, ``g`` ghost, ``F`` hard with a flam, ``.`` nothing.

The first stroke of a bar is exactly on the grid; every other moves by up to ``human_ms``, seeded, and every velocity by a
little. Which take of a recording sounds is the sampler's turn-taking (``sounds_hits``). The strokes are recordings of
the pinned packs; where there is no recording of the instrument meant, ``stand_ins`` says what plays instead.

Where a pattern comes from is in its ``source``. "Our judgement" means no written source was found or read for it.
Nothing here has been heard by anybody.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

FLAM_MS = 25.0                   # the grace stroke before an "F"; our judgement
HARD = {"X": 1.0, "x": 0.8, "o": 0.55, "g": 0.3, "F": 0.95}
UNEVEN = 0.06                    # how far a velocity moves, as a share; our judgement


@dataclass(frozen=True)
class Voice:
    sound: str
    level: float = 0.0          # dB against the rhythm's main drum; our judgement, not measured in a mix
    pan: float = 0.0
    stand_in: str = ""          # "x for the y" when the recording is not of the instrument meant


@dataclass(frozen=True)
class Rhythm:
    family: str                  # "arabic", "khaleeji", "desi"
    places: int                  # written places a bar of four beats
    bars: dict[str, dict[str, str]]
    words: str
    source: str
    level: float = 0.0           # dB for all its voices: a rhythm of many is turned down as a whole


VOICES = {
    "dum": Voice("hit.darbuka_dum"),
    "tek": Voice("hit.darbuka_tek", -3, 0.12),
    "ka": Voice("hit.darbuka2_3", -8, -0.12),
    "riq": Voice("hit.tambourine_jingle", -9, 0.3, "tambourine jingles for the riq"),
    "daff": Voice("hit.frame_open", -4, -0.2, "large frame drum for the daff"),
    "daff_muted": Voice("hit.frame_muted", -6, -0.2, "large frame drum, muted, for the daff"),
    "tabl": Voice("hit.frame_open", -2, 0.0, "large frame drum for the tabl"),
    "mirwas": Voice("hit.darbuka2_5", -7, 0.22, "second darbuka's stroke for the mirwas"),
    "clap_a": Voice("hit.clap_body", -6, -0.35),
    "clap_b": Voice("hit.clap_solo", -9, 0.35),
    "na": Voice("hit.tabla_na", -4, 0.1),
    "tun": Voice("hit.tabla_tun", -5, 0.1),
    "te": Voice("hit.tabla_te", -8, 0.1),
    "ghe": Voice("hit.tabla_ghe", 0, -0.1),
    "ke": Voice("hit.tabla_ke", -8, -0.1),
    "dagga": Voice("hit.djembe", -2, 0.0, "djembe for the dhol's bass skin"),
    "tilli": Voice("hit.cajon_slap", -6, 0.15, "cajon slap for the dhol's stick skin"),
}

_DUM_TEK_CHART = "https://sites.ualberta.ca/~michaelf/Theory/Durub%20chart%20rev%202009.pdf and " \
                 "https://babayagamusic.com/Music/oriental-dance-rhythm-diagrams-and-descriptions.htm (dum and tek places)"

RHYTHMS = {
    "maqsum": Rhythm("arabic", 16, {
        "A": {"dum": "X.......X.......", "tek": "..x...x.....x...", "riq": "x.o.x.o.x.o.x.o."},
        "B": {"dum": "X.......X.......", "tek": "..x...x.....x...", "ka": "...gog.g..go.goo", "riq": "x.o.x.o.x.o.x.o."},
        "F": {"dum": "X.......X.......", "tek": "..x...x.....F.xX", "ka": ".........oxo.o..", "riq": "x.o.x.o.X.o.X.X."},
    }, "the common four: dum tek . tek dum . tek", _DUM_TEK_CHART + "; ornaments, riq and fill: our judgement"),
    "saidi": Rhythm("arabic", 16, {
        "A": {"dum": "X.....x.X.......", "tek": "..x.........x...", "riq": "X.x.x.x.X.x.x.x."},
        "B": {"dum": "X.....x.X.......", "tek": "..x.........x...", "ka": "...go......o..go", "riq": "X.x.x.x.X.x.x.x."},
        "F": {"dum": "X.....x.X.......", "tek": "..x.........F.xx", "ka": ".........ox..o..", "riq": "X.x.x.x.X.x.X.X."},
    }, "dum tek . dum dum . tek: the two dums together in the middle", _DUM_TEK_CHART + "; ornaments, riq and fill: our judgement"),
    "malfuf": Rhythm("arabic", 16, {
        "A": {"dum": "X.......X.......", "tek": "...x..x....x..x.", "riq": "x...x...x...x..."},
        "B": {"dum": "X.......X.......", "tek": "...x..x....x..x.", "ka": ".oo.o..o.oo.o..o", "clap_a": "....x.......x..."},
        "F": {"dum": "X.......X.......", "tek": "...x..x....F.xxx", "clap_a": "....x.......X.X."},
    }, "a running two: dum . . tek . . tek ., twice a bar", _DUM_TEK_CHART + "; the rest: our judgement"),
    "khaliji": Rhythm("khaleeji", 16, {
        "A": {"dum": "X..x....X..x....", "tek": "......x.......x.", "mirwas": ".oo..o.o.oo..o.o", "tabl": "X.......X.......",
              "clap_a": "....X.......X...", "clap_b": "..x...x...x...x."},
        "B": {"dum": "Xx.xx...Xx.xx...", "tek": "......x.......x.", "mirwas": ".....o.o.....o.o", "tabl": "X.......X.......",
              "clap_a": "x..x..x.x..x..x.", "clap_b": "..x...x...x...x."},
        "F": {"dum": "X..x....X..x....", "tek": "......x.....F.xx", "tabl": "X.......X...X...", "clap_a": "....X.......XxXx",
              "clap_b": "..x...x...x.x.x."},
    }, "the Gulf's three-plus-three-plus-two, claps interlocking", _DUM_TEK_CHART + "; claps, mirwas, tabl: our judgement", level=-3),
    "adani": Rhythm("khaleeji", 16, {
        "A": {"dum": "X.......x.x.....", "tek": "......x.........", "daff": "....x.......x...", "mirwas": "..oo.......oo.o.",
              "clap_a": "x...x...x...x..."},
        "B": {"dum": "X.......x.x.....", "tek": "......x.........", "ka": ".oo.oo.....oo.oo", "daff": "....x.......x...",
              "clap_a": "x...x...x...x...", "clap_b": "..x...x...x...x."},
        "F": {"dum": "X.......x.x.....", "tek": "......x.....F.x.", "daff_muted": "............xxxx", "clap_a": "x...x...x.x.x.X."},
    }, "the Aden rhythm: a long first dum, then two close", _DUM_TEK_CHART + "; daff, mirwas, claps: our judgement"),
    "bandari": Rhythm("khaleeji", 12, {
        "A": {"dum": "X.....X.....", "tek": "..x..x..xx.x", "riq": "x.ox.ox.ox.o", "clap_a": "...x.....x.."},
        "B": {"dum": "X.....X.....", "tek": "..x..x..x.x.", "ka": ".o.o..o...o.", "riq": "x.ox.ox.ox.o", "clap_a": "...x.....x.."},
        "F": {"dum": "X.....X.....", "tek": "..x..x...Fxx", "riq": "x.ox.ox.oxxx", "clap_a": "...x.....xxx"},
    }, "the southern coast's six-eight feel over four beats", "our judgement: no written notation was found"),
    "bhangra": Rhythm("desi", 12, {
        "A": {"dagga": "X....xx..x..", "tilli": "x.xx.xx.xx.x", "clap_a": "...x.....x.."},
        "B": {"dagga": "X....xX..x.x", "tilli": "x.xx.xxxxx.x", "clap_a": "...x.....x.."},
        "F": {"dagga": "X....xX..xxF", "tilli": "x.xx.xxxxxxx", "clap_a": "...x.....xxx"},
    }, "the swung chaal of the dhol: stick skin on the swung eighths", "our judgement: no written notation was found or read"),
    "keherwa": Rhythm("desi", 16, {
        "A": {"ghe": "X.x.........x...", "na": "x...x...x.....x.", "te": "......x.........", "ke": "..........o.....",
              "tun": "............x..."},
        "B": {"ghe": "X.x.........x...", "na": "x...x...x.....x.", "te": ".g.g.gxg.g.g.g.g", "ke": "..........o.....",
              "tun": "............x..."},
        "F": {"ghe": "X.x.....x.x.X...", "na": "x...x...x.x.x.xF", "te": ".g.g.g.g.g.g.g..", "tun": "............x..."},
    }, "eight beats: Dha Ge Na Ti Na Ke Dhi Na",
        "https://www.nios.ac.in/media/documents/Hindustani_Music_242/hindustanimusicpracticalbook2/ch_HMB2-4.pdf "
        "(the bols, from a search excerpt); the fills: our judgement"),
    "dadra": Rhythm("desi", 12, {
        "A": {"ghe": "X.x...x.....", "na": "x...x.x...x.", "tun": "..x.....x..."},
        "B": {"ghe": "X.x...x.....", "na": "x...x.x...x.", "tun": "..x.....x...", "te": ".g.g.g.g.g.g"},
        "F": {"ghe": "X.x...x.x.x.", "na": "x...x.x.x.xF", "tun": "..x........."},
    }, "six beats in two halves: Dha Dhi Na, Dha Tu Na", "https://en.wikipedia.org/wiki/Dadra and the NIOS book "
        "(the bols, from search excerpts); the fills: our judgement"),
}


def plan(bars: int, phrase: str = "ABAF", fill_every: int = 4) -> str:
    """Which written bar each bar is. A fill closes every ``fill_every`` bars; elsewhere the phrase's fill is its B."""
    out = []
    for i in range(bars):
        letter = phrase[i % len(phrase)]
        if letter == "F" and (i + 1) % fill_every and len(phrase) > 1:
            letter = "B"
        out.append(letter)
    return "".join(out)


def tracks(name: str, start: int, bars: int, bpm: float, *, seed: int = 0, phrase: str = "ABAF", fill_every: int = 4,
           human_ms: float = 7.0, level: float = 0.0, groove_name: str | None = None) -> list[dict]:
    """The rhythm from remix bar ``start`` for ``bars`` bars, as score tracks, one a voice, each one clip of that length, so
    no two bars are timed alike. ``level`` goes on top of each voice's own. ``groove_name``: what the tracks are called
    after (the rhythm's name when left out), so that two stretches of one rhythm can both stand in a score."""
    r = RHYTHMS[name]
    letters = plan(bars, phrase, fill_every)
    rng = np.random.default_rng([seed, bars, list(RHYTHMS).index(name)])
    room, grace = human_ms * bpm / 15000, FLAM_MS * bpm / 15000
    hits: dict[str, list] = {}
    for bar, letter in enumerate(letters):
        for voice, pattern in r.bars[letter].items():
            row = hits.setdefault(voice, [])
            for i, c in enumerate(pattern):
                if c == ".":
                    continue
                step = 1 + i * 16 / r.places
                if i:
                    step += float(rng.uniform(-room, room))
                velocity = min(max(HARD[c] * (1 + float(rng.uniform(-UNEVEN, UNEVEN))), 0.05), 1.0)
                row.append([bar + 1, round(step, 4), round(velocity, 3)])
                if c == "F":
                    at, before = step - grace, bar
                    if at < 1:
                        at, before = at + 16, (bar - 1) % bars
                    row.append([before + 1, round(at, 4), round(velocity * 0.5, 3)])
    out = []
    for voice, row in hits.items():
        v = VOICES[voice]
        out.append({"name": f"{groove_name or name} {voice}", "sound": v.sound, "role": "percussion",
                    "level": v.level + r.level + level, "pan": v.pan,
                    "play": [{"hits": sorted(row), "bars": bars, "from": start, "to": start + bars}]})
    return out


def stand_ins(name: str) -> dict[str, str]:
    """The voices of a rhythm that are not recordings of the instrument meant."""
    voices = {v for bar in RHYTHMS[name].bars.values() for v in bar}
    return {v: VOICES[v].stand_in for v in sorted(voices) if VOICES[v].stand_in}


def manual() -> str:
    """One line a rhythm, for the producer's brief."""
    return "PLAYED RHYTHMS (rhythms.tracks(name, start, bars, bpm))\n" + "\n".join(
        f"- {n} ({r.family}): {r.words}" for n, r in RHYTHMS.items())
