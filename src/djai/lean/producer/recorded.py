"""A recorded take is left as it was recorded, apart from EQ and light compression (the lead's rule of 2 January 2027). The one
place the rule is held. A take is a take of the song that is not the singer, or a recorded pack instrument that leads. A style
that allows more says so in ``rules.light.allow`` of its file; what it names in ``never`` stays out."""
from __future__ import annotations

from types import SimpleNamespace

from . import sound_registry, styles

# equalisers of every shape (a side EQ and a narrowing width among them), a compressor, and a level that gives way
KEPT = ("eq", "tilt", "dynamic_eq", "resonance", "deesser", "compressor", "glue", "midside", "width", "duck")
MOST_RATIO = 2.5
SINGERS = ("voice", "lead", "backing")


def role_of(track: dict) -> str:
    """The role the score gives the track, else what its part or sound is."""
    if "role" in track:
        return track["role"]
    if "part" in track:
        return "voice" if track["part"] in SINGERS else "song"
    known = sound_registry.sounds().get(track.get("sound", ""))
    return known.role if known else "texture"


def is_take(track: dict, role: str | None = None) -> bool:
    """A take of the song that is not the singer, or a recorded instrument that leads."""
    if "part" in track:
        return track["part"] not in SINGERS and (role or role_of(track)) != "voice"
    known = sound_registry.sounds().get(track.get("sound", ""))
    return bool(known) and known.kind == "notes" and not known.licence.startswith("own synth") and (role or role_of(track)) == "lead"


def _light(score: dict) -> dict:
    style = score.get("style")
    return (styles.style(style, score.get("variant")).rules.get("light") or {}) if style else {}


def allowed(score: dict) -> tuple[set, float]:
    """The device kinds a take may carry in this score's style, and the most its compressor may do."""
    light = _light(score)
    return (set(KEPT) | set(light.get("allow", ()))) - set(light.get("never", ())), float(light.get("most_ratio", MOST_RATIO))


def clean(score: dict, chain: list) -> list:
    """``chain`` (devices as a score writes them) as it may stand on a take."""
    kinds, ratio = allowed(score)
    out = []
    for d in chain:
        if d["kind"] not in kinds:
            continue
        if d["kind"] == "compressor" and "ratio" in d:
            d = d | {"ratio": min(float(d["ratio"]), ratio)}
        if d["kind"] == "width":                                # it may narrow, never widen
            d = d | {k: min(float(d[k]), 1.0) for k in ("width", "high_width") if k in d}
        out.append(d)
    return out


def usual_chain(score: dict, track: dict, role: str) -> list:
    """What the renderer lays on a track whose score writes no strip, as a score writes devices."""
    from .render import _channel            # deferred: the renderer imports much

    style = score.get("style")
    widths = {"kick": 0.0, "bass": 0.0, **(styles.style(style, score.get("variant")).width if style else {})}
    job = SimpleNamespace(role=role, part=track.get("part"), clock=SimpleNamespace(bpm=float(score.get("bpm") or 124.0)))
    return [{"kind": kind, **settings} for kind, settings in _channel(track, job, style, widths)]


def clean_takes(score: dict) -> list[str]:
    """Write every take's strip clean, and take it off a bus of the score's that colours it; what was done, in place."""
    told, names, kinds = [], set(), allowed(score)[0]
    for track in score.get("tracks") or []:
        if not is_take(track):
            continue
        names.add(track["name"])
        chain = track["strip"] if "strip" in track else usual_chain(score, track, role_of(track))
        held = clean(score, chain)
        if held != chain:
            track["strip"] = held
            gone = sorted({d["kind"] for d in chain if d["kind"] not in kinds})
            told.append(f"{track['name']}: a recording, its strip written " + (f"without {', '.join(gone)}" if gone else "lighter")
                        + " (EQ and light compression only)")
    for name, bus in list((score.get("buses") or {}).items()):
        colour = sorted({d["kind"] for d in bus.get("strip") or [] if d["kind"] not in kinds})
        if colour and (there := [n for n in bus["tracks"] if n in names]):
            bus["tracks"] = [n for n in bus["tracks"] if n not in names]
            told.append(f"{', '.join(there)}: taken off the bus {name!r}, which puts {', '.join(colour)} on a recording")
            if not bus["tracks"]:
                del score["buses"][name]
    return told
