"""A house score for a song from the producer's tools only: no move, bar or note is chosen by hand here, and one level (BUILD_LEVEL).

    python assemble.py SONG_FOLDER OUT.json

(OUT.json is the score as assembled; OUT-full.json the same with the bass and chords written out.) Written for
train 2 at 27082ea9 with daw-survey's build tool (f1af25e7).

Every choice comes from a tool or from the style file: the form (``forms.plan``, laid on the house style's own arrangement),
the drum and chord patterns (``styles.style``), the kick (``kick_choice``), the builds (``buildups.build``), the bass
(``"bass_line": true``) and the chords' voicing (``"comp"``). What had to be bridged in code, because no tool does it, is
marked GAP and printed.
"""
import json
import sys

from djai.lean.producer import agent, buildups, buildups_fit, forms, kick_choice, material, score as scores, styles

M = material.load(sys.argv[1])
S = styles.style("house", "piano")
GAPS: list[str] = []


def gap(text: str) -> None:
    if text not in GAPS:
        GAPS.append(text)


# ---- the form: the style's arrangement, handed to the form tool ----------------------------------------------------------
NAME = "piano: the song's hook is the drop"
BUILD_LEVEL = -5.0          # dB under the loudest 8 bars: the middle of what released builds do (4 to 7 under their drops)
gap("no tool writes how far a build lies under its drop: the desk's 2.5 dB leaves it short of the gate's 3, so -5 is written")
arrangement = next(a for a in S.arrangements if a.name == NAME)
gap("the form tool cannot read a style's arrangement: each section's job and singing had to be named in code")
hooked = (tune := M.tunes.get("riff")) is not None and tune.part not in forms.VOICE_PARTS
JOB = {"intro": "mix-in", "verse": "verse", "build": "build", "drop": "drop-hook", "break": "break", "chorus": "ride", "outro": "mix-out"}
sections = []
for s in arrangement.sections:
    sung = "voice" in s.roles
    voice = {"verse": "verses", "chorus": "more", "break": "verses", "build": "loop", "drop": "none" if hooked else "hook-lines"}.get(s.kind, "none")
    plays = tuple(r for r in s.roles)
    sections.append(forms.Section(JOB[s.kind], s.bars, s.energy, plays, voice if sung or s.kind == "drop" else "none",
                                  why="" if "bass" in s.roles else "no bass: the style's arrangement leaves it out"))
_, play_at, *_ = styles._taken(S.tempo, M.bpm)
gap("no tool says at what tempo to take the song in a style: a private function of styles was called")
BPM = round(play_at)
made = forms.Form(NAME, "full", BPM, "house.toml", arrangement.words, tuple(sections))
forms.form = lambda name: made
plan = forms.plan(NAME, M, bpm=BPM)
print("plan:", plan["bars"], "bars at", BPM, "| kept", plan["kept"], "| notes", plan["notes"], "| recorded hook:", hooked)


# ---- takes, drums, chords --------------------------------------------------------------------------------------------------
kinds = [(s, forms.JOBS[s["job"]]) for s in plan["sections"]]
voice_takes, song_takes, hook_takes = [], [], []
for s, kind in kinds:
    for t in s["takes"]:
        clip = {"take": t["take"], "at": t["at"], "fade": [0, 0.25]}
        if t["part"] == "voice":
            voice_takes.append(clip)
        elif s["job"] == "drop-hook":
            hook_takes.append(clip)
        else:
            song_takes.append(clip)

chord_list, last = [], M.chords[0][1]
every = [(t["take"][0], t["take"][1], t["at"]) for s, _ in kinds for t in sorted(s["takes"], key=lambda t: t["part"] != "voice")]
for half in range(2, 2 * plan["bars"] + 2):
    bar = half / 2
    at = next((a + bar - where for a, b, where in every if where <= bar < where + b - a), None)
    if at is not None:
        last = ([name for x, name in M.chords if x <= at + 1e-6] or [M.chords[0][1]])[-1]
    if not chord_list or chord_list[-1][1] != last:
        chord_list.append([int(bar) if bar == int(bar) else bar, last])
gap("no tool gives the remix's chords from the takes of the plan: where nobody plays the song, the last chord is held")

first_drop = next(s for s, k in kinds if k == "drop")
drop_chords = [c for c in chord_list if first_drop["from"] <= c[0] < first_drop["to"]] or chord_list
kick = kick_choice.choose(M.key, drop_chords, BPM, "house", "bass.house", None, M)
print("kick:", kick["sound"], kick["values"], "| bass level", kick["bass_level"], "| faults", kick["faults"])
gap("the kick chooser's bass level has no place in \"bass_line\"")

drums: dict[str, list] = {}
comps = []
for s, kind in kinds:
    if kind == "build":
        continue                                          # the build tool writes the beat of a build
    a, b, e = s["from"], s["to"], s["energy"]
    for role in ("kick", "snare", "hats", "percussion"):
        if role not in s["plays"]:
            continue
        usual, fills = S.patterns(role, e), S.patterns(role, e, fill=True)
        if not usual:
            gap(f"the style has no {role} pattern for the energy {e:g}")
            continue
        chosen = {p.sound: p for p in reversed(usual)}.values() if role == "hats" else usual[:1]
        for p in chosen:
            rows = drums.setdefault((role, p.sound), [])
            fill = next((f for f in fills if f.sound == p.sound), None)
            if fill and b - a > 4:
                rows += [{"pattern": p.pattern, "from": a, "to": b - 1}, {"pattern": fill.pattern, "from": b - 1, "to": b}]
            else:
                rows.append({"pattern": p.pattern, "from": a, "to": b})
    if "chords" in s["plays"] and (rhythms := S.patterns("chords", e)):
        clip = rhythms[0]
        steps = ["."] * (16 * clip.bars)
        for note in clip.notes:
            steps[(int(note[0]) - 1) * 16 + int(note[1]) - 1] = "x"
        comps.append({"comp": "".join(steps), "from": a, "to": b})
gap("which pattern a section takes is decided by nothing but its energy: the first that fits was taken")

tracks = []
for (role, sound), rows in drums.items():
    name = f"{role} {sound.split('.')[-1]}"
    track = {"name": name, "sound": sound, "role": role, "play": rows}
    if role == "kick":
        track["sound"], track["values"] = kick["sound"], kick["values"]
    if role in ("hats", "percussion"):
        track["swing"] = S.swing["usual"]
    if sound in ("kit.house_hat", "kit.house_openhat"):
        track["choke"] = "hats"
    tracks.append(track)
gap("no tool puts the song's own swing on the new drums: the style's usual swing was written")
if comps:
    tracks.append({"name": "piano", "sound": S.chords["sound"], "role": "chords", "play": comps})
if voice_takes:
    tracks.append({"name": "voice", "part": "voice", "play": voice_takes})
part = next((p for p in ("melody", "music") if p in M.parts), None)
if song_takes:
    tracks.append({"name": "song", "part": part, "role": "song", "play": song_takes})
if hook_takes:
    tracks.append({"name": "hook", "part": part, "role": "lead", "play": hook_takes})

# ---- the builds: the proposer offers only builds that pass on this song, the second unlike the first ------------------------
builds = [s for s, k in kinds if k == "build"]
got_offered: list = []
real_pick = buildups_fit.pick


def keep(*args, **kwargs):
    offered, left = real_pick(*args, **kwargs)
    got_offered.extend(offered)
    return offered, left


buildups_fit.pick = keep


def song_bar_before(bar: float) -> float:
    """The song bar that sounds under the remix just before this bar."""
    seen = [(where + b - a, b) for a, b, where in every if where < bar]
    return max(seen)[1] if seen else every[0][0]


gap("no tool says which song bar lies under a build: the end of the take before it was used")
loop = forms._Song(M).loop
line = [loop, loop + 2]
print(buildups_fit.tool(M, builds[0]["from"], int(song_bar_before(builds[0]["from"])), builds[1]["from"], 8, line, style="house", bpm=BPM,
                        second_music_bar=int(song_bar_before(builds[1]["from"])), bass_line=True)[:1500])
fx, chops = [], {}
for i, (s, offer) in enumerate(zip(builds, got_offered)):
    got = offer["build"]
    for t in got["tracks"]:
        tracks.append({**t, "name": f"{t['name']} b{i + 1}"})
    fx += got["fx"]
    chops.update(got["chops"])
    fx += [{"kind": "impact", "at": s["to"]}, {"kind": "crash", "at": s["to"]}]
used = [(o["build"]["kind"], o["build"]["ingredients"]) for o in got_offered]
print("builds:", used)
if len(used) == 2:
    print("need_different:", buildups.need_different(got_offered[0]["build"], got_offered[1]["build"]))
else:
    gap(f"the proposer offered {len(used)} passing build(s) for two places")

out = {"style": "house", "variant": "piano", "bpm": BPM, "bars": plan["bars"], "key": M.key, "cents": M.cents,
       "sections": [{"name": s["name"], "kind": k, "from": s["from"], "to": s["to"], "energy": s["energy"],
                     **({"level": BUILD_LEVEL} if k == "build" else {}),
                     **({"why": "no bass: the build is empty of lows from its start, as the released builds are"}
                        if k == "build" and any(o["build"]["from"] == s["from"] and "lows_early" in o["build"]["ingredients"] for o in got_offered) else {})}
                    for s, k in kinds],
       "chords": chord_list, "tracks": tracks, "fx": fx, "master": {"lufs": S.lufs}, "bass_line": True}
if chops:
    out["chops"] = chops
json.dump({**out, "gaps": GAPS}, open(sys.argv[2], "w"), indent=0)
full = agent.written_out(out, M)
wrong = scores.check(full, M.facts())
print("score.check:", "clean" if not wrong else wrong[:10])
json.dump(full, open(sys.argv[2].replace(".json", "-full.json"), "w"))
print("GAPS:", *GAPS, sep="\n - ")
