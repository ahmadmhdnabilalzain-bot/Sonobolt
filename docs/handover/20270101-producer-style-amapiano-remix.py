"""A whole amapiano remix of a song folder, written by rules (no model asked): numbers, chord names and song bars only.

    PYTHONPATH=src python make_am.py SONG_FOLDER OUT.json [--cure FILE.json]
"""
import json
import os
import re
import sys


from djai.lean.producer import agent, buildups, buildups_fit, kick_choice, material, score as sc, styles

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
        ("build 1", "build", 8, 0.35, None), ("drop 1", "drop", 16, 1.0, None), ("verse 2", "verse", 16, 0.55, verse2),
        ("build 2", "build", 8, 0.35, None), ("drop 2", "drop", 16, 1.0, None), ("outro", "outro", 8, 0.5, None)]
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
kick = kick_choice.choose(m.key, [], BPM, "amapiano", S.bass["sound"])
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

# ---- the two builds: daw-survey's proposer, which offers only builds that pass on this song --------------------------------
(a1, b1), (a2, b2) = span("build 1"), span("build 2")
line = [float(verse2), float(min(verse2 + 2, m.bars))]
cache = sys.argv[2].rsplit("/", 1)[0] + "/builds.txt"
if os.path.exists(cache):
    said = open(cache).read()
else:
    said = buildups_fit.tool(m, a1, chorus, second=a2, bars=b1 - a1, voice_line=line, tune="hook", style="amapiano", bpm=BPM)
    open(cache, "w").write(said)
calls = re.findall(r"build_up\(from_bar=([\d.]+), bars=(\d+), kind=\"(\w+)\".*?(?:not_like=(\[[^\]]*\]))?\)", said)
print("builds offered:", [(c[0], c[2]) for c in calls])
assert len(calls) == 2, "no pair offered:\n" + said
fx, chops, made = [], {}, []
for i, (start, bars, kind, unlike) in enumerate(calls):
    a = int(float(start))
    got = buildups.build(kind, a, int(bars), "amapiano", m.key or "A minor", voice_line=line, tune="hook" if hook is not None else None,
                         chords=buildups.chords_under(m.chords, chorus, a, int(bars)), music_bar=chorus if "music" in m.parts else None,
                         not_like=json.loads(unlike) if unlike else None)
    made.append(got)
    for t in got["tracks"]:
        tracks.append(dict(t, name=f"{t['name']} {i + 1}"))
    fx += got["fx"]
    chops.update(got["chops"] or {})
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
