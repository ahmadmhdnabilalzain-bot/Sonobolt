"""Writes the remix score of trial song 99 under the club rules: song bars, numbers and chord names.

    PYTHONPATH=src python make_score.py SONG_FOLDER OUT.json [--public]

The bass is the song's own line, read from the song folder when the score is written; ``--public`` leaves its notes out.
"""
import json
import sys
import tomllib
from pathlib import Path

from djai.lean.producer import material, score as score_rules, style_rules, styles


def climb(top: int, velocity: float = 0.45) -> list:
    """A one-bar roll as "hits": sixteenths, then thirty-seconds that stop short of the one, rising by ``top`` semitones."""
    at = [*range(1, 9), *[9 + i / 2 for i in range(8)]]
    return [[1, s, round(velocity + (1 - velocity) * i / (len(at) - 1), 2), round(top * i / (len(at) - 1))] for i, s in enumerate(at)]


def split(pattern: str) -> tuple[str, str]:
    """A darbuka pattern as its two drums: X is the doum, x and softer the tek."""
    return "".join(c if c in "X|" else "." for c in pattern), "".join(c if c in "xog|" else "." for c in pattern)

mat = material.load(sys.argv[1])
PUBLIC = "--public" in sys.argv
line = style_rules.bass_line(mat)
style = tomllib.loads((styles.FOLDER / "club.toml").read_text(encoding="utf-8"))
BPM = 126                       # the song's 124, 1.6 % up
HOOK = (77, 81)                 # the song's own recording of its hook: nobody sings, the melody plays

# the singer in the song's order: (remix bar, song bar from, song bar to); each place keeps its beat in the bar
A, B, C, D = (9.25, 12.25, 28.4), (25.5, 38.5, 54.5), (63.16, 62.16, 76.5), (78.0, 90.0, 111.5)
LOOP = 46.625                   # the chorus line, its first word after the breath
SECTIONS = [("intro", "intro", 8, 0.55), ("verse, no low end", "verse", 16, 0.3), ("beat back", "chorus", 18, 0.75),
            ("build", "build", 4, 0.6), ("drop 1", "drop", 16, 0.95), ("sung break", "break", 15, 0.3),
            ("beat back 2", "chorus", 23, 0.8), ("drop 2", "drop", 16, 1.0), ("outro", "outro", 8, 0.55)]

S, at = [], 1
for name, kind, n, energy in SECTIONS:
    S.append({"name": name, "kind": kind, "from": at, "to": at + n, "energy": energy})
    at += n
TOTAL = at - 1
SPAN = {s["name"]: (s["from"], s["to"]) for s in S}


def song_bar(remix: int) -> int:
    """The song bar that stands under a whole remix bar: the singer's take there, the hook's bars in the drops and intro."""
    for name in ("intro", "drop 1", "drop 2", "outro"):
        a, b = SPAN[name]
        if a <= remix < b:
            return HOOK[0] + (remix - a) % (HOOK[1] - HOOK[0])
    a, b = SPAN["build"]
    if a <= remix < b:
        return int(LOOP)
    for place, first, _ in (D, C, B, A):
        if remix >= int(place):
            return remix - int(place) + int(first)
    return HOOK[0]


def chords_at(bar: int) -> list[str]:
    inside = [name for at_, name in mat.chords if bar <= at_ < bar + 1]
    before = [name for at_, name in mat.chords if at_ <= bar]
    return [before[-1] if before else "Dm", *inside]


PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def triad(name: str, low: int = 55) -> list[str]:
    root = (PC[name[0]] + {"#": 1, "b": -1}.get(name[1:2], 0)) % 12
    rest = name[2 if name[1:2] in ("#", "b") else 1:]
    third = 3 if rest.startswith("m") and not rest.startswith("maj") else 4
    notes = sorted(low + (root + i - low) % 12 for i in (0, third, 7))
    return [f"{NAMES[m % 12]}{m // 12 - 1}" for m in notes]


def bass(a: int, b: int) -> dict:
    """The song's bass line under remix bars a to b, octaves folded into what the sound plays."""
    notes = []
    for k, bar in enumerate(range(a, b)):
        for _, step, length, pitch, velocity in style_rules.bass_clip(line, song_bar(bar), song_bar(bar) + 1):
            m = score_rules.midi(pitch)
            while m > 50:
                m -= 12
            while m < 28:
                m += 12
            notes.append([k + 1, step, length, f"{NAMES[int(m) % 12]}{int(m) // 12 - 1}", velocity])
    out = {"from": a, "to": b, "bars": b - a, "notes": [] if PUBLIC else notes}
    if PUBLIC:
        out["why"] = (f"the song's own bass line, its rests too, song bars {song_bar(a)} on ({len(notes)} notes); written by "
                      "style_rules.bass_clip from the song folder, not kept in the repository")
    return out


def stabs(a: int, b: int, rhythm) -> dict:
    notes = [[k + 1, step, length, pitch, velocity] for k, bar in enumerate(range(a, b))
             for step, length, velocity in rhythm for pitch in triad(chords_at(song_bar(bar))[0])]
    return {"from": a, "to": b, "bars": b - a, "notes": notes}


def pat(role: str, name: str) -> list[str]:
    return next(p for p in style["drums"] if p["role"] == role and p["name"] == name)["pattern"].split("|")


def eight(role: str, name: str, fill: str | None = None) -> str:
    rows = pat(role, name)
    out = [rows[i % len(rows)] for i in range(8)]
    if fill:
        out[7] = pat(role, fill)[-1]
    return "|".join(out)


def over(pattern: str, *names: str) -> list[dict]:
    return [{"pattern": pattern, "from": SPAN[n][0], "to": SPAN[n][1]} for n in names]


def take(place, **more) -> dict:
    at_, a, b = place
    return {"take": [a, b], "at": at_, **more}


def cuts(at_: float, beats: float, times: int) -> list[dict]:
    return [{"take": [LOOP, LOOP + beats / 4], "at": at_ + i * beats / 4} for i in range(times)]


def duck(db: float, beats: float = 0.6) -> dict:
    return {"by": "kick", "depth_db": db, "beats": beats}


STAB = ((3, 2, 0.8), (7, 2, 0.8), (11, 2, 0.8), (15, 2, 0.8))
PUSHED = ((1, 3, 0.9), (4, 3, 0.8), (7, 2, 0.8), (11, 2, 0.7), (15, 2, 0.8))
BEAT = ("beat back", "drop 1", "beat back 2", "drop 2")
b0, d1, d2 = SPAN["build"][0], SPAN["drop 1"], SPAN["drop 2"]
doum, tek = split(eight("percussion", "maqsum"))
kdoum, ktek = split(eight("percussion", "khaliji"))
roll = pat("snare", "four-bar roll")

tracks = [
    {"name": "kick", "sound": "kick.punch", "values": {"tune": 56},
     "play": over(eight("kick", "four", "gap"), "intro", "beat back", "beat back 2") + over(eight("kick", "four", "turnaround"), "drop 1", "drop 2", "outro")},
    {"name": "clap", "sound": "clap.tight", "level": -4, "sends": {"room": -16, "hall": -24},
     "play": over(eight("snare", "clap on 2 and 4", "fill"), "intro", *BEAT, "outro")},
    {"name": "roll", "sound": "snare.tight", "role": "snare", "sends": {"room": -16},
     "play": [{"pattern": "|".join(roll[:3]), "from": b0, "to": b0 + 3}, {"hits": climb(12), "bars": 1, "from": b0 + 3, "to": b0 + 4}]},
    {"name": "open hat", "sound": "hat.open", "pan": 0.1, "choke": "hats", "play": over(eight("hats", "offbeat open"), *BEAT, "outro")},
    {"name": "closed hat", "sound": "hat.closed", "pan": -0.15, "choke": "hats", "level": -2,
     "play": over(eight("hats", "sixteenths"), "intro", "drop 1", "drop 2")},
    {"name": "darbuka doum", "sound": "perc.doum", "pan": -0.2, "swing": 0.05, "sends": {"room": -18},
     "play": over(doum, "intro", "beat back", "beat back 2", "outro") + over(kdoum, "drop 1", "drop 2")},
    {"name": "darbuka tek", "sound": "perc.tek", "pan": -0.2, "swing": 0.05, "sends": {"room": -18},
     "play": over(tek, "intro", "beat back", "beat back 2", "outro") + over(ktek, "drop 1", "drop 2")},
    {"name": "hand claps", "sound": "clap.tight", "role": "percussion", "pan": 0.25, "level": -2,
     "play": [{"pattern": eight("percussion", "malfuf claps"), "from": a + 8, "to": b} for a, b in (d1, d2)]},
    {"name": "jingles", "sound": "perc.jingles", "pan": 0.35, "level": -3, "play": over(eight("percussion", "riq"), "beat back 2", "drop 1", "drop 2")},
    {"name": "shaker", "sound": "shaker.bright", "role": "percussion", "pan": -0.3, "level": -3, "swing": 0.05,
     "play": over(eight("hats", "sixteenths"), *BEAT, "outro") + over(eight("hats", "light eighths"), "verse, no low end", "sung break")},
    {"name": "bass", "sound": "bass.festival", "duck": duck(10),
     "play": [bass(*SPAN["beat back"]), bass(*d1), bass(*SPAN["beat back 2"]), bass(*d2)]},
    {"name": "stabs", "sound": "chords.supersaw", "duck": duck(7), "sends": {"hall": -18}, "moves": {"width": [[1, 1.4]]},
     "play": [stabs(*d1, STAB), stabs(*d2, PUSHED)]},
    {"name": "recorded hook", "part": "melody", "role": "lead", "duck": duck(2, 0.4), "sends": {"hall": -18},
     "strip": [{"kind": "eq", "highpass": 170}, {"kind": "compressor", "ratio": 2}],
     "play": [{"take": list(HOOK), "at": a + k} for a, b in (SPAN["intro"], d1, d2) for k in range(0, b - a, HOOK[1] - HOOK[0])]},
    {"name": "song instruments", "part": "melody",                       # under the singer, 9 dB below the voice
     "play": [take(A, fade=[1, 0]), take(B), take(C), take(D, fade=[0, 2])]},
    {"name": "voice", "part": "voice", "sends": {"hall": -20, "echo": -18},
     "play": [take(A), take(B), *cuts(b0, 4, 1), *cuts(b0 + 1, 2, 2), *cuts(b0 + 2, 1, 4), *cuts(b0 + 3, 0.5, 6), take(C), take(D),
              *[{"take": [LOOP, LOOP + 1], "at": d2[0] + k} for k in (9, 11, 13)]]},      # the loop over the second drop
]
score = {
    "style": "club", "bpm": BPM, "bars": TOTAL, "key": "D minor", "cents": int(mat.cents), "sections": S, "chords": [],
    "tracks": tracks,
    "fx": [{"kind": "crash", "at": SPAN["beat back"][0]}, {"kind": "riser", "from": b0, "to": b0 + 4},
           {"kind": "silence", "from": b0 + 3.75, "to": b0 + 4}, {"kind": "impact", "at": d1[0]}, {"kind": "crash", "at": d1[0]},
           {"kind": "crash", "at": d1[0] + 8}, {"kind": "downlifter", "from": SPAN["sung break"][0], "to": SPAN["sung break"][0] + 2},
           {"kind": "crash", "at": SPAN["sung break"][0]}, {"kind": "riser", "from": d2[0] - 4, "to": d2[0]},
           {"kind": "impact", "at": d2[0]}, {"kind": "crash", "at": d2[0]}, {"kind": "crash", "at": SPAN["outro"][0], "level": -4}],
    "buses": {"drums": {"tracks": ["kick", "clap", "roll", "open hat", "closed hat", "darbuka doum", "darbuka tek", "hand claps", "jingles", "shaker"],
                        "strip": [{"kind": "clip", "relative": True, "ceiling_db": -12, "knee_db": 4}]},
              "low": {"tracks": ["bass"], "strip": [{"kind": "saturation", "drive_db": 5}, {"kind": "clip", "relative": True, "ceiling_db": -6, "knee_db": 3}]},
              "voice": {"tracks": ["voice"], "strip": [{"kind": "compressor", "ratio": 2.5, "threshold_db": -14, "attack_ms": 5},
                                                       {"kind": "clip", "relative": True, "ceiling_db": -10, "knee_db": 4}]},
              "chords": {"tracks": ["stabs"], "strip": [{"kind": "clip", "relative": True, "ceiling_db": -7, "knee_db": 4}]}},
    "master": {"lufs": -8.5},
}
# the sung choruses sit under the drops: their drums and bass 2 dB down
DOWN = [p for n in ("beat back", "beat back 2") for p in ([SPAN[n][0], -2, "hold"], [SPAN[n][1], -2], [SPAN[n][1], 0, "hold"])]
DOWN += [[SPAN["outro"][0], -3, "hold"]]
for t in tracks:
    if t["name"] in ("kick", "clap", "open hat", "darbuka doum", "darbuka tek", "jingles", "shaker", "bass"):
        t["moves"] = {**t.get("moves", {}), "level": [[1, 0], *DOWN]}
last = None
for bar in range(1, TOTAL + 1):
    names = chords_at(song_bar(bar))
    for name in names[:1]:
        if name != last:
            score["chords"].append([bar, name])
            last = name
Path(sys.argv[2]).write_text(json.dumps(score, indent=1), encoding="utf-8")
