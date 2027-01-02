"""Draft: one whole score from what the other tools answer (DJAI-683). It joins; it picks nothing of its own.

    python -m djai.lean.producer.draft FOLDER --style house [--form "built drops"] [--variant piano] [--bpm B] [--seed N] --out OUT.json

``draft(material, style, form=None, variant=None, bpm=None, seed=0)`` gives ``{"score", "choices", "not_known"}``. Each line of
``choices`` is ``{"what", "tool", "answer", "tracks"}``; a line of ``not_known`` is ``{"what", "tool", "why"}``: a tool gave
nothing, and the score holds its documented default there or nothing. The producer changes this draft instead of writing a
score from nothing; checks and renders judge it. OUT.choices.txt holds the two lists.

Who answers what: tempo and drum, chord, master tables ``styles``; sections, takes and what plays ``forms``; kick
``kick_choice``; hats and percussion ``drum_groove``; the region's rhythm ``rhythm_choice``; bass ``"bass_line"``; builds
``build_up``; borders ``section_turns``; the recording's strip ``style_rules``. The chords are the song's own, read where its
takes lie.

Limits: where a style names several patterns for one energy the first in its file is taken, since no tool chooses among
them. Nothing here was heard, and a draft is not a finished remix.
"""
from __future__ import annotations

import argparse
import inspect
import json
import sys
from pathlib import Path

from . import agent, forms, kick_choice, pattern_tools, rhythm_choice, score as scores, sound_registry, style_rules, styles

KICK = kick_choice.choose
DRUM_NAMES = {"kick": "kick", "snare": "clap"}


def _load(folder):
    from . import material      # deferred: slow

    return material.load(folder)


class _Said:
    """The choices and the gaps as they come, and track names kept one each."""

    def __init__(self):
        self.choices, self.not_known, self.tracks = [], [], []

    def add(self, track: dict) -> str:
        name, k = track["name"], 2
        while any(t["name"] == name for t in self.tracks):
            name, k = f"{track['name']} {k}", k + 1
        self.tracks.append({**track, "name": name})
        return name

    def chose(self, what: str, tool: str, answer, tracks: list | None = None) -> None:
        self.choices.append({"what": what, "tool": tool, "answer": str(answer), "tracks": tracks or []})

    def gap(self, what: str, tool: str, why) -> None:
        line = {"what": what, "tool": tool, "why": str(why)}
        if line not in self.not_known:
            self.not_known.append(line)


def _takes(said: _Said, plan: dict) -> tuple[list, list]:
    """The form's takes as tracks: the singer (chops in a drop), the song's tune where it leads, the song under the singer."""
    rows, hook_takes = {}, []
    for s in plan["sections"]:
        for t in s["takes"]:
            clip = {k: v for k, v in t.items() if k != "part"}
            if t["part"] == "voice":
                key = ("voice chops" if s["kind"] == "drop" else "voice", t["part"], "voice")
            elif "lead" in s["plays"]:
                key = ("hook", t["part"], "lead")
                hook_takes.append(clip)
            else:
                key = ("song under him" if t["part"] in ("melody", "music") else t["part"], t["part"], "song")
            rows.setdefault(key, []).append(clip)
    names = []
    for (name, part, role), plays in rows.items():
        track = {"name": name, "part": part, "role": role, "play": plays}
        if name == "hook":
            track["strip"] = [dict(d) for d in style_rules.LIGHT_STRIP]
        names.append(said.add(track))
    said.chose("takes", "form", f"{sum(len(v) for v in rows.values())} takes of the song", names)
    if hook_takes:
        said.chose("recorded hook's chain", "style_rules", "its light strip", ["hook"])
    return hook_takes, [p for (name, _, role), plays in rows.items() if role == "voice" for p in plays]


def _chords(said: _Said, material, plan: dict) -> list:
    """The song's own chord where each take lies, half a bar at a time; where nothing of the song plays, the last is held."""
    if not material.chords:
        said.gap("chords", "material", "no chords were read for this song")
        return []
    takes = [(t["take"], t["at"], t.get("stretch", 1)) for s in plan["sections"]
             for t in sorted(s["takes"], key=lambda t: t["part"] != "voice")]
    out, last = [], material.chords[0][1]
    for half in range(2, 2 * plan["bars"] + 2):
        bar = half / 2
        here = next((a + (bar - at) / stretch for (a, b), at, stretch in takes if at <= bar < at + (b - a) * stretch), None)
        if here is not None:
            before = [name for where, name in material.chords if where <= here + 1e-6]
            last = before[-1] if before else material.chords[0][1]
        if not out or out[-1][1] != last:
            out.append([int(bar) if bar == int(bar) else bar, last])
    said.chose("chords", "material", "the song's own chords where its takes lie")
    return out


def _sound(said: _Said, name: str, what: str, usual: str) -> str:
    if name in sound_registry.sounds():
        return name
    said.gap(what, "style", f"the style names only the family {name!r}; the score's usual sound {usual!r} is written")
    return usual


def _beat(said: _Said, table, plan: dict, beat: list, heard: list, kick_sound: str | None, groove, seed: int) -> None:
    """Kick and clap from the style's patterns; hats and percussion from the groove tool, section by section."""
    rows: dict = {}
    for s in beat:
        for role in ("kick", "snare"):
            if role not in s["plays"]:
                continue
            found = table.patterns(role, s["energy"])
            if not found:
                said.gap(f"{role} pattern", "style", f"no {role} pattern for the energy {s['energy']:g}")
                continue
            rows.setdefault((role, found[0].sound, found[0].name), []).append({"pattern": found[0].pattern, "from": s["from"], "to": s["to"]})
    for role in ("kick", "snare"):
        mine = {key: plays for key, plays in rows.items() if key[0] == role}
        if not mine:
            continue
        family = next(iter(mine))[1]
        sound = kick_sound if role == "kick" and kick_sound else _sound(said, family, f"sound {family}", scores.USUAL_DRUM[role])
        name = said.add({"name": DRUM_NAMES[role], "sound": sound, "play": [p for plays in mine.values() for p in plays]})
        said.chose(f"{DRUM_NAMES[role]} pattern", "style", ", ".join(sorted({key[2] for key in mine})), [name])
    names = []
    for i, s in enumerate(beat, 1):
        if not {"hats", "percussion"} & set(s["plays"]):
            continue
        sung = [[int(a), round((a % 1) * 16) + 1] for a, _ in heard if s["from"] <= a < s["to"]]
        try:
            made = groove(table.name, s["from"], s["to"], voice=sung or None, seed=seed)
        except Exception as exc:  # noqa: BLE001 - a tool that cannot answer is said, the rest is still drafted
            said.gap(f"hats {s['name']}", "drum_groove", exc)
            continue
        names += [said.add({**t, "name": f"{t['name']} {i}"}) for t in made]
    if names:
        said.chose("hats and percussion", "drum_groove", f"{len(names)} tracks, section by section", names)


def _rhythm(said: _Said, material, style: str, bpm: float, sections: list) -> None:
    try:
        heard = material.take("drums", 1, material.bars + 1, material.bpm)
        beat = rhythm_choice.read_beat(heard, material.rate, material.bpm)
        origin = rhythm_choice.origin_of(material.words, material.maqam)
        found = rhythm_choice.placed(rhythm_choice.propose(beat, bpm, style, origin, 1), sections)
    except Exception as exc:  # noqa: BLE001 - no drums to read, or no rhythm for them
        said.gap("regional rhythm", "rhythm_choice", exc)
        return
    if not found or not found[0]["sections"]:
        said.gap("regional rhythm", "rhythm_choice", rhythm_choice.why_none(beat) or "no rhythm fits this song's drums")
        return
    first = found[0]
    name = said.add({"name": f"{first['name']} layer", "rhythm": first["name"],
                     "play": [{"from": s["from"], "to": s["to"]} for s in first["sections"]]})
    said.chose("regional rhythm", "rhythm_choice", f"{first['name']}: {first['reason']}", [name])


def _comps(said: _Said, table, plan: dict, chords: list) -> None:
    plays, used = [], set()
    for s in plan["sections"]:
        if "chords" not in s["plays"] or s["kind"] == "build" or not chords:
            continue
        found = table.patterns("chords", s["energy"])
        if not found:
            said.gap(f"chord rhythm {s['name']}", "style", f"no chord pattern for the energy {s['energy']:g}")
            continue
        clip = found[0]
        steps = ["."] * (16 * clip.bars)
        for note in clip.notes:
            steps[(int(note[0]) - 1) * 16 + int(note[1]) - 1] = "x"
        plays.append({"comp": "".join(steps), "from": s["from"], "to": s["to"]})
        used.add(clip.name)
    if plays:
        sound = _sound(said, table.chords["sound"], "chord sound", scores.USUAL_NOTES["chords"])
        name = said.add({"name": "chords", "sound": sound, "role": "chords", "play": plays})
        said.chose("chord rhythm", "style", ", ".join(sorted(used)), [name])


def _build_one(build, wish: dict) -> dict:
    """The build tool's answer, all its pieces: it is asked only for what it says it takes."""
    accepted = inspect.signature(build).parameters
    wish = {k: v for k, v in wish.items() if k in accepted}
    made = build(**wish)
    for piece in range(2, made.get("of", 1) + 1):
        for track in build(**wish, piece=piece)["tracks"]:
            there = next((t for t in made["tracks"] if t["name"] == track["name"]), None)
            if there is None:
                made["tracks"].append(track)
            else:
                there["play"] += track["play"]
    return made


def _builds(said: _Said, material, plan: dict, score: dict, build, seed: int) -> None:
    before = None
    for i, s in enumerate((s for s in plan["sections"] if s["kind"] == "build"), 1):
        bars = s["to"] - s["from"]
        under = next((t["take"][0] for t in s["takes"] if t["part"] in ("music", "melody")), None)
        here = [c for c in score["chords"] if c[0] < s["from"]][-1:] + [c for c in score["chords"] if s["from"] <= c[0] < s["to"]]
        wish = {"from_bar": s["from"], "bars": bars, "style": score["style"], "key": score["key"], "seed": seed + i - 1,
                "chords": here or None, "bass_line": True}
        if before:
            wish["not_like"] = before
        if under is not None and "music" in material.parts:
            wish["music_bar"] = under
        if bars < 8 and s.get("build"):
            wish["reason"] = s["build"]
        try:
            made = _build_one(build, wish)
        except Exception as exc:  # noqa: BLE001 - the tool's refusal is its answer
            said.gap(f"build {i}", "build_up", exc)
            continue
        tracks = made["tracks"]
        if "bass_line" not in inspect.signature(build).parameters:
            own = [t for t in tracks if str(t.get("sound", "")).startswith("bass.")]
            if own:
                said.gap(f"build {i} bass", "build_up", "the build writes its own bass, which bass_line refuses: left out")
                tracks = [t for t in tracks if t not in own]
        before = made["ingredients"]
        names = [said.add(t) for t in tracks]
        score["fx"] += made.get("fx") or []
        score["chops"].update(made.get("chops") or {})
        said.chose(f"build {i}", "build_up", f"{made['kind']}: {', '.join(made['ingredients'])}", names)


def _doubling(said: _Said, table, hook_takes: list) -> None:
    if not hook_takes:
        return
    sound = next((s for s in table.hook.get("sounds", []) if s in sound_registry.sounds()), None)
    if "under" not in scores.WAYS or sound is None:
        said.gap("hook doubling", "doubling", "this studio cannot write an instrument under the recording yet" if "under" not in scores.WAYS
                 else "the style lists no sound for it")
        return
    plays = [{"under": "melody", "song": list(t["take"]), "from": t["at"], "to": t["at"] + t["take"][1] - t["take"][0]} for t in hook_takes]
    name = said.add({"name": "hook doubling", "sound": sound, "role": "lead", "play": plays})
    said.chose("hook doubling", "style", f"{sound}: the first the style lists; nothing chooses among them", [name])


def draft(material, style: str, form: str | None = None, variant: str | None = None, bpm: float | None = None, seed: int = 0,
          kick=None, build=None, groove=None) -> dict:
    """``{"score", "choices", "not_known"}``; ``kick``, ``build`` and ``groove`` stand for those tools (the defaults: the
    studio's own). ``ValueError`` when there is no such style or form."""
    table, said = styles.style(style, variant), _Said()
    form = form or (table.forms[0] if table.forms else None)
    if form not in forms.names():
        raise ValueError(f"name a form: {', '.join(forms.names())}")
    if bpm is None:
        _, bpm, _, way = styles._taken(table.tempo, material.bpm)
        bpm = round(bpm, 2)
        said.chose("tempo", "style", f"{bpm:g} BPM, the song taken {way}")
    else:
        said.chose("tempo", "asked", f"{bpm:g} BPM")
    plan = forms.plan(form, material, "full", bpm)
    said.chose("form", "form", f"{form}: {plan['bars']} bars" + "".join(f"; {n}" for n in plan["notes"]))
    sections = []
    for s in plan["sections"]:
        row = {k: s[k] for k in ("name", "kind", "from", "to", "energy")}
        if "bass" not in s["plays"]:
            row["why"] = f"no bass: {s.get('why') or 'the form leaves it out'}"
        elif s.get("why"):
            row["why"] = s["why"]
        sections.append(row)
    score = {"style": style, **({"variant": variant} if variant else {}), "bpm": bpm, "bars": plan["bars"], "key": material.key,
             "cents": material.cents, "sections": sections, "chords": [], "bass_line": True, "buses": {}, "chops": {}, "fx": [],
             "master": {"lufs": table.lufs, **({"clip_db": table.clip_db} if table.clip_db is not None else {})}}
    said.chose("master", "style", f"{table.lufs:g} LUFS")
    said.chose("bass", "bass_line", "the song's own, written when the studio plays")
    said.chose("levels", "style", "none written: the renderer puts every role where the style wants it")

    hook_takes, voice = _takes(said, plan)
    score["chords"] = _chords(said, material, plan)
    words = [[w["from"], w["to"]] for w in material.words] or [p for line in material.lyrics["lines"] for p in line["places"]]
    heard = pattern_tools.sung({"play": voice}, words)

    score["tracks"] = said.tracks
    line = None
    try:
        full = agent.written_out({**score, "tracks": list(said.tracks)}, material)
        line = next((t for t in full["tracks"] if t.get("role") == "bass"), None)
    except Exception as exc:  # noqa: BLE001 - the bass cannot be read here: the kick is chosen without it
        said.gap("bass line for the kick", "bass_line", exc)
    chosen = None
    for given in ([line, None] if line else [None]):
        try:
            chosen = (kick or KICK)(material.key, material.chords, bpm, style, "bass.sub", given, material)
            break
        except Exception as exc:  # noqa: BLE001 - refused with the line: it is asked again without
            said.gap("kick against the bass line" if given else "kick", "kick_choice", exc)

    beat = [s for s in plan["sections"] if "kick" in s["plays"] and s["kind"] != "build"]
    _beat(said, table, plan, beat, heard, chosen and chosen["sound"], groove or pattern_tools.drum_groove, seed)
    if chosen:
        drum = next((t for t in said.tracks if t["name"] == "kick"), None)
        if drum is not None:
            drum.update({"values": chosen["values"], "level": chosen["level"]})
        answer = f"{chosen['sound']} on {chosen.get('note')}" + "".join(f"; {f}" for f in chosen.get("faults") or [])
        if chosen.get("bass_level") is not None:
            answer += f"; bass level {chosen['bass_level']:g} not written: bass_line sets its own"
        said.chose("kick", "kick_choice", answer, ["kick"] if drum is not None else [])
    _rhythm(said, material, style, bpm, sections)
    _comps(said, table, plan, score["chords"])
    _builds(said, material, plan, score, build or pattern_tools.build_up, seed)

    turns = pattern_tools.section_turns(sections, heard, style, seed, voice_tracks=["voice"] if voice else None)
    names = [said.add(t) for t in turns["tracks"]]
    score["fx"] += turns["fx"]
    for t in said.tracks:
        if t["name"] == "voice" and turns.get("voice_fx"):
            t["fx"] = turns["voice_fx"]
    said.chose("borders", "section_turns", ", ".join(f"bar {x['at']:g} {x.get('way') or x.get('means')}" for x in turns["turns"]), names)
    _doubling(said, table, hook_takes)
    return {"score": score, "choices": said.choices, "not_known": said.not_known}


def told(got: dict) -> str:
    rows = [f"{c['what']} | {c['tool']} | {c['answer']}" for c in got["choices"]]
    rows += [f"NOT KNOWN {x['what']} | {x['tool']} | {x['why']}" for x in got["not_known"]]
    return "\n".join(rows) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.producer.draft", description=__doc__.splitlines()[0])
    ap.add_argument("folder", help="the song's booth folder")
    ap.add_argument("--style", required=True, choices=styles.names())
    ap.add_argument("--form", help=f"one of: {', '.join(forms.names())}; left out, the first the style likes")
    ap.add_argument("--variant")
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        got = draft(_load(a.folder), a.style, a.form, a.variant, a.bpm, a.seed)
    except ValueError as exc:
        print(exc)
        return 1
    a.out.write_text(json.dumps(got["score"], indent=1), encoding="utf-8")
    a.out.with_suffix(".choices.txt").write_text(told(got), encoding="utf-8")
    wrong = scores.check(agent.written_out({k: v for k, v in got["score"].items() if k != "bass_line"}), None)
    print(told(got) + ("" if not wrong else "CANNOT BE PLAYED: " + "; ".join(wrong)))
    return int(bool(wrong))


if __name__ == "__main__":
    sys.exit(main())
