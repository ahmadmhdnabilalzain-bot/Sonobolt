"""The amapiano remix with two hand-shaped 16-bar builds that passed the gate on song 100 (given to daw-survey; not used).

    PYTHONPATH=src python make_am.py SONG_FOLDER OUT.json [--cure FILE.json]
"""
import json
import re
import sys


from djai.lean.producer import agent, buildups, kick_choice, material, score as sc, styles

m = material.load(sys.argv[1])
S = styles.style("amapiano", "pop")
BPM = int(min(max(round(m.bpm), 112), 117))
PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
DEG = dict(zip(styles.DEGREES, range(13)))

# ---- the singer: whole 16-bar windows of the song ------------------------------------------------------------------------
def covered(a: float, b: float) -> float:
    return sum(max(0.0, min(b, y) - max(a, x)) for x, y in m.phrases)

def windows():
    starts = sorted({int(x) for x, _ in m.phrases if int(x) + 16 <= m.bars + 1})
    return [(a, covered(a, a + 16)) for a in starts]

def free(a, taken):
    return all(abs(a - t) >= 16 for t in taken)

hook = m.tunes.get("hook")
WIN = windows()
verse = next(a for a, c in WIN if c >= 7)
where = [int(w) for w in (getattr(hook, "where", None) or []) if int(w) + 16 <= m.bars + 1 and covered(int(w), int(w) + 16) >= 7]
chorus = next((a for a in where if free(a, [verse])), None)
if chorus is None:
    chorus = max((w for w in WIN if free(w[0], [verse])), key=lambda w: w[1])[0]
verse2 = next((a for a, c in WIN if a > verse and c >= 7 and free(a, [verse, chorus])), verse)

# ---- the form ------------------------------------------------------------------------------------------------------------
FORM = [("intro", "intro", 8, 0.45, None), ("verse 1", "verse", 16, 0.5, verse), ("chorus", "chorus", 16, 0.65, chorus),
        ("build 1", "build", 16, 0.35, None), ("drop 1", "drop", 16, 1.0, None), ("verse 2", "verse", 16, 0.55, verse2),
        ("build 2", "build", 16, 0.35, None), ("drop 2", "drop", 16, 1.0, None), ("outro", "outro", 8, 0.5, None)]
sections, at = [], 1
for name, kind, n, energy, song in FORM:
    sections.append({"name": name, "kind": kind, "from": at, "to": at + n, "energy": energy, "song": song})
    at += n
BARS = at - 1

def song_chord(bar: float) -> str:
    name = m.chords[0][1]
    for b, c in m.chords:
        if b <= bar + 1e-6:
            name = c
    return name

def parse(chord):
    r = re.match(r"^([A-G])([#b]?)(.*)$", chord)
    q = r[3]
    return (PC[r[1]] + {"#": 1, "b": -1, "": 0}[r[2]]) % 12, q.startswith("m") and not q.startswith("maj"), "maj7" in q

chords = []                                      # one a remix bar: the song's chord under the singer, the chorus's elsewhere
for s in sections:
    base = s["song"] or chorus
    for i in range(s["to"] - s["from"]):
        chords.append([s["from"] + i, song_chord(base + i % 16)])

def span(name):
    s = next(x for x in sections if x["name"] == name)
    return s["from"], s["to"]

tracks = []
def track(name, sound, play, **more):
    tracks.append({"name": name, "sound": sound, "play": play, **more})

def pick(role, energy, fill=False, n=0):
    found = S.patterns(role, energy, fill=fill) or S.patterns(role, 0.6)
    return found[min(n, len(found) - 1)]

# ---- drums, by section ---------------------------------------------------------------------------------------------------
USE = {"intro": ("kick", "hats", "percussion"), "verse": ("kick", "snare", "hats", "percussion"),
       "chorus": ("kick", "snare", "hats", "percussion"), "drop": ("kick", "snare", "hats", "percussion"),
       "outro": ("kick", "hats", "percussion")}
plays, sounds = {}, {}
for s in sections:
    for role in USE.get(s["kind"], ()):
        p = pick(role, s["energy"])
        key = (role, p.sound)
        end = s["to"] - (1 if s["kind"] in ("chorus", "verse") and role == "kick" else 0)     # a bar of air before a build
        plays.setdefault(key, []).append({"pattern": p.pattern, "from": s["from"], "to": end})
for (role, sound), p in plays.items():
    track(f"{role} {sound}", {"kick": "kit.amapiano_kick", "clap": "kit.amapiano_clap", "shaker": "kit.amapiano_shaker", "perc": "kit.amapiano_perc"}.get(sound, sound), p, role={"snare": "snare", "hats": "hats"}.get(role, role))

# ---- the log drum: under every sung part, loud in the drops, out of the builds -------------------------------------------
notes_of = {c.name: c for c in [type("C", (), {"name": d["name"], "notes": d["notes"], "bars": d["bars"]}) for d in
            [x if isinstance(x, dict) else {"name": x.name, "notes": x.notes, "bars": x.bars} for x in S.bass["patterns"]]]}
LOG_FOR = {"intro": None, "verse 1": "pop: verse, sparse", "verse 2": "pop: verse, sparse", "chorus": "pop: chorus pocket",
           "drop 1": "bounce: three three two", "drop 2": "last drop: solo", "outro": None}

def log_note(chord, degree):
    pc, minor, maj7 = parse(chord)
    root = 28 + (pc - 28) % 12           # E1 to Eb2, 41 to 78 Hz, as the style says
    down = degree.startswith("-")
    d = degree.removeprefix("-")
    d = "3" if d == "b3" and not minor else "7" if d == "b7" and maj7 else d
    return max(root + DEG[d] - (12 if down else 0), 28)

log_plays = []
for s in sections:
    name = LOG_FOR.get(s["name"])
    if not name:
        continue
    c, n = notes_of[name], s["to"] - s["from"]
    out = []
    for bar in range(n):
        chord = chords[s["from"] - 1 + bar][1]
        for b, step, length, degree, *vel in c.notes:
            if (b - 1) % c.bars == bar % c.bars:
                out.append([bar + 1, step, length, log_note(chord, degree), vel[0] if vel else 0.8])
    log_plays.append({"notes": out, "bars": n, "from": s["from"], "to": s["to"]})
track("log drum", S.bass["sound"], log_plays, role="bass", duck={"by": "kick kick", "depth_db": 5, "beats": 0.4})

# ---- the kick: the newest choice (note of the home chord, length, click), and the log drum's level against it ------------
kick = kick_choice.choose(m.key, chords, BPM, "amapiano", S.bass["sound"])
for t in tracks:
    if t["name"].startswith("kick "):
        t.update(sound=kick["sound"], values=kick["values"])
    if t["name"].startswith("log drum build"):
        t["level"] = kick["bass_level"] + (8 if t["name"].endswith("1") else 7)
    if t["name"] == "log drum":
        t["level"] = kick["bass_level"]
print("kick", kick["note"], kick["values"], "bass level", round(kick["bass_level"], 1), kick["faults"])

# ---- keys, the singer, the song's own recording --------------------------------------------------------------------------
keys = [s for s in sections if s["kind"] in ("verse", "chorus", "drop")]
track("keys", "keys.tine", [{"comp": "..x.....x..x....", "from": s["from"], "to": s["to"]} for s in keys], role="chords",
      duck={"by": "log drum", "depth_db": 5, "beats": 0.5})
track("pad", "pad.warm", [{"comp": "x...............", "from": s["from"], "to": s["to"]} for s in sections if s["kind"] in ("intro", "outro")],
      role="texture")
tracks.append({"name": "voice", "part": "voice", "play": [{"take": [s["song"], s["song"] + (s["to"] - s["from"])], "at": s["from"]}
                                                          for s in sections if s["song"]]})
hook_part = "melody" if "melody" in m.parts else "music"
tracks.append({"name": "song hook", "part": hook_part, "role": "lead", "level": 3,
               "play": [{"take": [chorus, chorus + 16], "at": span(n)[0]} for n in ("drop 1", "drop 2")]})

# ---- the two builds, unlike each other -----------------------------------------------------------------------------------
fx, chops, made = [], {}, []
for i, name in enumerate(("build 1", "build 2")):
    a, b = span(name)
    line = [verse2, min(verse2 + 2, m.bars)] if i else None
    got = buildups.build("hand_drums" if i == 0 else "chord_pulse", a, b - a, "amapiano", m.key, seed=i,
                         chords=[[bar, c] for bar, c in chords if a <= bar < b], music_bar=chorus,
                         tune="hook" if hook is not None else None, not_like=made[-1]["ingredients"] if made else None)
    made.append(got)
    for t in got["tracks"]:
        t = dict(t, name=f"{t['name']} {i + 1}")
        # a build climbs from under the chorus to just under the drop; the second, a dense one, starts lower still
        t["level"] = t.get("level", 0) - (2 if i == 0 else 4)
        moves = dict(t.get("moves") or {})
        moves.setdefault("level", [[a, -8], [b - 1, -4]])
        t["moves"] = moves
        tracks.append(t)
    fx += got["fx"]
    if not any(f["kind"] == "riser" for f in got["fx"]):
        fx.append({"kind": "riser", "from": a, "to": b - 0.25, "level": 15 if i == 0 else 14})
    # the gate's build: a top that climbs and a beat of nothing before the drop
    if i == 0:                                    # the second build doubles claps instead of rolling a snare
        fx.append({"kind": "snare_roll", "from": b - 6, "to": b - 0.25, "level": 6})
    else:
        fx.append({"kind": "reverse", "at": b - 0.25, "level": 0})
    fx.append({"kind": "silence", "from": b - 0.25, "to": b})
    # the low end leaves in a step, not all at once: the log drum quietly for the first six bars, gone for the last two
    low = {"name": f"log drum build {i + 1}", "sound": S.bass["sound"], "role": "bass", "level": kick["bass_level"] + (8 if i == 0 else 7),
           "play": [{"notes": [[bar + 1, step, 6 if i == 0 else 5, log_note(chords[a - 1 + bar][1], "1"), 0.7] for bar in range(b - a - 2)
                              for step in ((1,) if i == 0 else (1, 11))],
                     "bars": b - a - 2, "from": a, "to": b - 2}], "moves": {"highpass": [[a, 30], [b - 2, 90]]}}
    tracks.append(low)
    # the top climbs from the chorus's level upward the whole build: sixteenths of the shaker, louder bar by bar
    # the second build climbs on other things than the first: open hats off the beat, then claps doubling
    if i == 0:
        tracks.append({"name": "climb shaker 1", "sound": "kit.amapiano_shaker", "role": "hats", "level": 11,
                       "play": [{"pattern": "xxxxxxxxxxxxxxxx", "from": a, "to": b}], "moves": {"level": [[a, -18], [a + 4, -5, "fast"], [b - 1, 0]]}})
    else:
        tracks.append({"name": "climb open hat 2", "sound": "kit.amapiano_openhat", "role": "hats", "level": 12,
                       "play": [{"pattern": "..x...x...x...x.", "from": a, "to": a + 4}, {"pattern": "x.x.x.x.x.x.x.x.", "from": a + 4, "to": b}],
                       "moves": {"level": [[a, -16], [b - 4, -6, "fast"], [b - 1, 3]]}})
        tracks.append({"name": "climb claps 2", "sound": "kit.amapiano_clap", "role": "snare", "level": 3,
                       "play": [{"pattern": "....x.......x...", "from": a, "to": a + 4}, {"pattern": "x...x...x...x...", "from": a + 4, "to": b - 2},
                                {"pattern": "x.x.x.x.x.x.x.x.", "from": b - 2, "to": b}], "moves": {"level": [[a, -12], [b - 1, -2, "fast"]]}})
    chops.update(got["chops"] or {})
# the top thins out over the 8 bars before each build, so that the build has somewhere to climb from
thin = [x["from"] for x in sections if x["kind"] == "build"]
for t in tracks:
    if t["name"].startswith(("hats ", "percussion ", "snare ", "keys")):
        points = []
        for a in thin:
            points += [[a - 8, 0], [a - 7.75, -12, "hold"], [a - 0.01, -12, "hold"], [a, 0, "hold"]]
        t["moves"] = {"level": points}
LIFTS = [float(x) for x in (sys.argv[sys.argv.index("--lift") + 1] if "--lift" in sys.argv else "1.4,0.6").split(",")]
for t in tracks:
    LIFT = LIFTS[int(t["name"][-1]) - 1] if re.search(r" (1|2)$", t["name"]) else 0
    if re.search(r" (1|2)$", t["name"]) and t.get("moves", {}).get("level"):
        t["moves"]["level"] = [[p[0], p[1] + LIFT, *p[2:]] for p in t["moves"]["level"]]
    elif re.search(r" (1|2)$", t["name"]):
        a_, b_ = t["play"][0]["from"], t["play"][-1]["to"]
        t["moves"] = {"level": [[a_, LIFT], [b_ - 0.01, LIFT, "hold"]]}
# the second build is another one to the ear: its kick steps back for the last four bars and congas run in sixteenths
second = next(x for x in sections if x["name"] == "build 2")
for t in tracks:
    if t["name"].endswith(" 2") and str(t.get("sound", "")).startswith("kit.amapiano_kick") or t["name"].endswith(" 2") and "kick" in t["name"] and "climb" not in t["name"]:
        t["level"] = t.get("level", 0) - 9
tracks.append({"name": "climb congas 2", "sound": "kit.amapiano_perc", "role": "percussion", "level": 10,
               "play": [{"pattern": "x.xxx.xxx.xxx.xx", "from": second["from"], "to": second["to"]}],
               "moves": {"level": [[second["from"], -16], [second["to"] - 4, -5, "fast"], [second["to"] - 1, 3]]}})
doc = {"style": "amapiano", "bpm": BPM, "bars": BARS, "key": m.key, "cents": float(m.cents),
       "sections": [{k: v for k, v in s.items() if k != "song"} for s in sections], "chords": chords, "tracks": tracks,
       "fx": fx, "master": {"lufs": -9.0}}
if chops:
    doc["chops"] = chops
if "--cure" in sys.argv:
    cure = json.loads(open(sys.argv[sys.argv.index("--cure") + 1]).read())
    doc.update({k: v for k, v in cure.items() if k in ("buses",)})
    for t in doc["tracks"]:
        t.update(cure.get("tracks", {}).get(t["name"], {}))
    for extra in cure.get("add", []):
        doc.update(extra)
full = agent.written_out(doc, m)
wrong = sc.check(full, m.facts())
print("verse", verse, "chorus", chorus, "verse2", verse2, "bpm", BPM, "from", round(m.bpm, 1), "bars", BARS,
      "builds", [x["ingredients"][0] for x in made], "check", wrong[:6])
json.dump(full, open(sys.argv[2], "w"))
