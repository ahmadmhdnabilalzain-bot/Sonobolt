"""The versions of a remix for DJs and for streaming (step 49 of the fifty, DJAI-699), all from the one score.

    python -m djai.lean.producer.render_versions SONG_FOLDER SCORE.json OUT_FOLDER

``export(score, material, out)`` writes into ``out``, which lies outside the checkout:

* ``mix``           the remix as the score has it
* ``extended``      16 bars more of the beat before it and after it, for a DJ: drums only, without their moves and ducks
* ``radio``         the mix with at most 4 bars of intro before the first other section and 4 bars of outro after the last
* ``instrumental``  without the singer and the chops of the singer
* ``a_cappella``    the singer and those chops alone, without the remix's effects, at ``A_CAPPELLA_LUFS``
* ``versions.json`` length, loudness, bars and warnings of each

Limits: the radio edit is a cut of the mix, not a new arrangement, so a long remix stays long; the extended beat is the first
and the last 8 bars in which the kick runs, whatever drums those had; nobody has listened to any of them.
"""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

import numpy as np
import soundfile as sf

from . import score as sc
from . import sound_registry
from .material import load
from .render import VOICE_PARTS, Cache, RenderError, render

CHECKOUT = Path(__file__).resolve().parents[4]
EXTRA_BARS = 16
BLOCK = 8                       # the beat is copied in blocks of this many bars
RADIO_ENDS = 4
A_CAPPELLA_LUFS = -14
DRUM_ROLES = ("kick", "snare", "hats", "percussion")


def _is_voice(track: dict, score: dict) -> bool:
    if track.get("part") in VOICE_PARTS:
        return True
    sound = track.get("sound") or ""
    return sound.startswith("chop.") and (score.get("chops") or {}).get(sound[5:], {}).get("part") in VOICE_PARTS


def _only(score: dict, keep: list[str]) -> dict:
    """The score with the tracks in ``keep``: buses, ducks and silences know no others."""
    out = copy.deepcopy(score)
    out["tracks"] = [t for t in out["tracks"] if t["name"] in keep]
    for t in out["tracks"]:
        if (t.get("duck") or {}).get("by") not in (None, *keep):
            del t["duck"]
    buses = {name: {**bus, "tracks": [n for n in bus["tracks"] if n in keep]} for name, bus in (out.get("buses") or {}).items()}
    out["buses"] = {name: bus for name, bus in buses.items() if bus["tracks"]}
    for item in out.get("fx") or []:
        if "but" in item:
            item["but"] = [n for n in item["but"] if n in keep]
            if not item["but"]:
                del item["but"]
    return out


def instrumental(score: dict) -> dict:
    return _only(score, [t["name"] for t in score["tracks"] if not _is_voice(t, score)])


def a_cappella(score: dict) -> dict:
    keep = [t["name"] for t in score["tracks"] if _is_voice(t, score)]
    if not keep:
        raise RenderError("no voice track in this score: there is nothing for an a cappella")
    out = _only(score, keep)
    for t in out["tracks"]:
        t.pop("duck", None)
    out["fx"] = []
    out["sections"] = [{"name": "a cappella", "kind": "verse", "from": 1, "to": out["bars"] + 1, "energy": 0.5}]
    out["master"] = {"lufs": A_CAPPELLA_LUFS, "clip_db": 0}
    return out


def _role(track: dict) -> str | None:
    if track.get("role"):
        return track["role"]
    sound = sound_registry.sounds().get(track.get("sound", ""))
    return sound.role if sound else None


def _covers(clip: dict, bar: int) -> bool:
    return clip.get("from", 0) <= bar and clip.get("to", 0) >= bar + 1


def _donors(score: dict, drums: list[dict]) -> tuple[int, int]:
    """The first bars of the first and of the last ``BLOCK`` bars in which the kick (else any drum) runs."""
    bars = score["bars"]
    for tracks in ([t for t in drums if _role(t) == "kick"], drums):
        runs = [d for d in range(1, bars - BLOCK + 2)
                if all(any(_covers(c, b) for t in tracks for c in t.get("play") or []) for b in range(d, d + BLOCK))]
        if runs:
            return runs[0], runs[-1]
    raise RenderError("no drums run for 8 bars anywhere in this score: there is no beat to mix in and out on")


def _cut(clip: dict, donor: int, to: int) -> dict | None:
    """What of a drum clip sounds in the ``BLOCK`` bars from ``donor``, put at bar ``to``, its repeats in step."""
    a, b = max(float(clip["from"]), donor), min(float(clip["to"]), donor + BLOCK)
    if b <= a:
        return None
    out = {**copy.deepcopy(clip), "from": to + a - donor, "to": to + b - donor}
    late = int(round(a - float(clip["from"])))          # bars of the clip already gone by at ``a``
    if "pattern" in out:
        bars = out["pattern"].split("|")
        out["pattern"] = "|".join(bars[(late + k) % len(bars)] for k in range(len(bars)))
    else:
        rows = "hits" if "hits" in out else "notes"
        out[rows] = [[(row[0] - 1 - late) % out["bars"] + 1, *row[1:]] for row in out[rows]]
    return out


def _later(score: dict, by: int) -> None:
    """Every place in remix bars ``by`` bars later; the song bars (takes, chops) stay."""
    for item in [*score.get("sections", []), *(p for t in score["tracks"] for p in t.get("play") or []),
                 *(f for t in score["tracks"] for f in t.get("fx") or []), *(score.get("fx") or [])]:
        for key in ("from", "to", "at"):
            if key in item:
                item[key] += by
    score["chords"] = [[bar + by, chord] for bar, chord in score.get("chords") or []]
    for t in score["tracks"]:
        for points in (t.get("moves") or {}).values():
            for point in points:
                point[0] += by


def extended(score: dict) -> dict:
    out = copy.deepcopy(score)
    bars = out["bars"]
    extra = min(EXTRA_BARS, (sc.BARS[1] - bars) // (2 * BLOCK) * BLOCK)
    if extra <= 0:
        raise RenderError(f"{bars} bars: there is no room under {sc.BARS[1]} for a longer mix")
    drums = [t for t in out["tracks"] if "sound" in t and not t["sound"].startswith("chop.") and _role(t) in DRUM_ROLES]
    first, last = _donors(out, drums)
    beat = []
    for t in drums:
        clips = [cut for donor, at in ((first, 1), (last, bars + extra + 1)) for k in range(extra // BLOCK)
                 for c in t.get("play") or [] if "from" in c and "tune" not in c and (cut := _cut(c, donor, at + k * BLOCK))]
        if clips:
            copied = {k: copy.deepcopy(v) for k, v in t.items() if k not in ("name", "play", "moves", "duck", "fx")}
            beat.append((t["name"], {"name": f"{t['name']} mix", **copied, "play": clips}))
    _later(out, extra)
    out["tracks"] += [t for _, t in beat]
    for bus in (out.get("buses") or {}).values():
        bus["tracks"] += [t["name"] for original, t in beat if original in bus["tracks"]]
    end = bars + extra + 1
    out["sections"] = [{"name": "mix in", "kind": "intro", "from": 1, "to": extra + 1, "energy": 0.5}, *out.get("sections", []),
                       {"name": "mix out", "kind": "outro", "from": end, "to": end + extra, "energy": 0.5}]
    out["bars"] = bars + 2 * extra
    return out


def radio(score: dict) -> tuple[float, float]:
    """The remix bars of the radio edit, the second not included."""
    rows = score.get("sections") or []
    a, b = 1.0, score["bars"] + 1.0
    head = next((s["from"] for s in rows if s["kind"] != "intro"), None)
    tail = next((s["to"] for s in reversed(rows) if s["kind"] != "outro"), None)
    if head is not None:
        a, b = max(a, head - RADIO_ENDS), min(b, tail + RADIO_ENDS)
    return float(a), float(b)


def export(score: dict, material, out: str | Path, *, cache: Cache | None = None, workers: int | None = None) -> dict:
    """Writes the versions (see the module) and returns what ``versions.json`` says."""
    out = Path(out).resolve()
    if (CHECKOUT / "src").is_dir() and out.is_relative_to(CHECKOUT):
        raise RenderError(f"{out} lies inside the checkout, which is public: the audio goes elsewhere")
    out.mkdir(parents=True, exist_ok=True)
    said: dict = {}

    def write(name: str, mix: np.ndarray, rate: int, bars: tuple, report: dict):
        sf.write(out / f"{name}.flac", mix, rate, format="FLAC", subtype="PCM_24")
        said[name] = {"bars": list(bars), "seconds": round(len(mix) / rate, 3), "lufs": report["master"].get("lufs"),
                      "warnings": report["warnings"]}

    full = render(score, material, cache=cache, workers=workers)
    write("mix", full.mix, full.rate, (1.0, score["bars"] + 1.0), full.report)
    a, b = radio(score)
    cut = np.array(full.mix[full.at(a):full.at(b)])
    beat = int(round(60 * full.rate / score["bpm"]))
    for length, edge in ((beat, slice(None, beat)), (4 * beat, slice(-4 * beat, None))):         # a beat in, a bar out
        ramp = np.linspace(0, 1, length, dtype=np.float32)
        cut[edge] *= (ramp if edge.start is None else ramp[::-1])[:, None]
    write("radio", cut, full.rate, (a, b), full.report)
    del full, cut
    for name, make in (("instrumental", instrumental), ("a_cappella", a_cappella), ("extended", extended)):
        try:
            other = make(score)
            got = render(other, material, cache=cache, workers=workers)
        except RenderError as why:
            said[name] = {"not_made": str(why)}
            continue
        write(name, got.mix, got.rate, (1.0, other["bars"] + 1.0), got.report)
        del got
    (out / "versions.json").write_text(json.dumps(said, indent=1), encoding="utf-8")
    return said


def main(argv: list[str] | None = None) -> int:
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("song")
    ask.add_argument("score", type=Path)
    ask.add_argument("out", type=Path)
    got = ask.parse_args(argv)
    said = export(json.loads(got.score.read_text(encoding="utf-8")), load(got.song), got.out)
    for name, row in said.items():
        print(name, row.get("not_made") or f"{row['seconds']:.0f} s, {row['lufs']} LUFS, {len(row['warnings'])} warnings")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
