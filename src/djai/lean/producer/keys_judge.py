"""A keys sound where it will be used (DJAI-694, DJAI-696): the song's own chorus tune and chords on it, inside a full beat,
mixed by the studio, and its part measured the way the ``other`` part of a human remix of that song was measured.

    python -m djai.lean.producer.keys_judge SONG_FOLDER OUT [--sounds keys.grand ...]

``OUT`` (outside the checkout: it holds the singer) gets ``beat_<sound>.wav`` and ``keys.json``. Limits: the reference's
``other`` part is every pitched instrument of a finished record as our splitter left it, ours is our own two tracks before
the master; its ``rise_10ms_db`` is not compared (how it was taken is not written down); **numbers are not listening**.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from . import drum_judge

BPM, BARS = 128, 8
OURS = ("keys.grand", "keys.house_piano", "keys.felt", "keys.tine", "keys.lofi", "keys.reed", "keys.clav", "keys.drawbar",
        "keys.organ_stab")
_ROOTS = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9,
          "A#": 10, "Bb": 10, "B": 11}
_TONES = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10), "maj7": (0, 4, 7, 11)}
STABS = ((1, 2, 0.85), (4, 2, 0.7), (7, 2, 0.8), (11, 2, 0.7), (14, 2, 0.75))        # the pushed stabs of house


def voicing(name: str, low: int = 55) -> list[int]:
    """The chord's tones from G3 up, the root left to the bass when there are four."""
    root = name[:2] if name[:2] in _ROOTS else name[:1]
    tones = [(_ROOTS[root] + t) % 12 for t in _TONES.get(name[len(root):], _TONES[""])]
    tones = tones[1:] if len(tones) == 4 else tones
    return sorted(low + (p - low) % 12 for p in tones)


def chords_from(chords: list, start: float, bars: int = BARS) -> list[str]:
    """One chord a bar: the one sounding at the bar's beginning in the song."""
    out = []
    for k in range(bars):
        sounding = [name for at, name in chords if at <= start + k + 1e-6]
        out.append(sounding[-1] if sounding else (chords[0][1] if chords else "Am"))
    return out


def chorus(material) -> int:
    """The song bar the chorus is taken from: where the hook was read, else where eight bars of the voice are loudest."""
    if "hook" in material.tunes:
        return int(getattr(material.tunes["hook"], "from"))
    loud = []
    for a in range(1, max(material.bars - BARS, 2), 4):
        x = material.take("voice", a, a + BARS, material.bpm)
        loud.append((float(np.mean(np.square(x))), a))
    return max(loud)[1]


def score(sound: str, chords: list[str], tune: str | None, cents: int = 0) -> dict:
    """Eight bars of a drop: the beat, an off-beat bass on the roots, the chords as stabs and the tune above, on ``sound``."""
    def drum(name, of, pattern, **more):
        return {"name": name, "sound": of, "play": [{"pattern": pattern, "from": 1, "to": BARS + 1}], **more}

    stabs, bass = [], []
    for k, name in enumerate(chords):
        stabs += [[k + 1, step, length, pitch, velocity] for step, length, velocity in STABS for pitch in voicing(name)]
        root = 28 + (_ROOTS[name[:2] if name[:2] in _ROOTS else name[:1]] - 4) % 12
        bass += [[k + 1, step, 2, root, 0.85] for step in (3, 7, 11, 15)]
    duck = {"by": "kick", "depth_db": 5, "beats": 0.4}
    tracks = [drum("kick", "kick.house", "X...X...X...X..."), drum("clap", "clap.snap", "....X.......X..."),
              drum("hat", "hat.closed", "xgogxgogxgogxgog", swing=0.14), drum("open", "hat.open", "..x...x...x...x."),
              drum("shaker", "shaker.soft", "ogxgogxgogxgogxg", pan=0.2),
              {"name": "bass", "sound": "bass.house", "duck": duck, "play": [{"notes": bass, "bars": BARS, "from": 1, "to": BARS + 1}]},
              {"name": "chords", "sound": sound, "role": "chords", "duck": duck,
               "play": [{"notes": stabs, "bars": BARS, "from": 1, "to": BARS + 1}]}]
    if tune:
        tracks.append({"name": "tune", "sound": sound, "role": "lead", "play": [{"tune": tune, "from": 1, "to": BARS + 1}]})
    return {"style": "house", "variant": "piano", "bpm": BPM, "bars": 16, "key": "A minor", "cents": cents,
            "sections": [{"name": "drop", "kind": "drop", "from": 1, "to": 17, "energy": 1}], "tracks": tracks,
            "master": {"lufs": -9}}


def reference() -> dict:
    """The ``other`` part of the first remix's drop."""
    remixes = json.loads(drum_judge.REFERENCE.read_text(encoding="utf-8"))["remixes"]
    return next(v["other"] for k, v in next(iter(remixes.values())).items() if k.startswith("drop"))


def compare(ours: dict, ref: dict) -> dict:
    """Band by band as shapes (each part against its own level), 100 Hz to 10 kHz, where keys live."""
    gaps = {c: round((a - ours["level_db"]) - (b - ref["level_db"]), 1)
            for c, a, b in zip(drum_judge.CENTRES, ours["thirds_db"], ref["thirds_db"]) if 100 <= c <= 10200}
    return {"level_db": [ours["level_db"], ref["level_db"]], "peak_over_rms_db": [ours["peak_over_rms_db"], ref["peak_over_rms_db"]],
            "side_db": {k: [ours["side_db"][k], ref["side_db"][k]] for k in ("120_500", "500_2k", "2k_8k")},
            "bands_mean_gap_db": round(float(np.mean(np.abs(list(gaps.values())))), 1),
            "bands_over_6_db": {str(c): g for c, g in gaps.items() if abs(g) > 6}}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("song", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--sounds", nargs="+", default=list(OURS))
    args = ap.parse_args(argv)
    if (Path(__file__).resolve().parents[4] / ".git").exists() and args.out.resolve().is_relative_to(Path(__file__).resolve().parents[4]):
        ap.error("OUT holds the singer's song: it may not lie inside the checkout")
    import soundfile as sf

    from . import material, render      # deferred: slow

    song = material.load(args.song)
    start = chorus(song)
    chords = chords_from(song.chords, start)
    tune = next((name for name in ("riff", "hook", "verse") if name in song.tunes), None)
    args.out.mkdir(parents=True, exist_ok=True)
    told = {"chorus_from_song_bar": start, "tune": tune, "tunes_read": list(song.tunes), "sounds": {}}
    for sound in args.sounds:
        got = render.render(score(sound, chords, tune, song.cents), song, bars=(1, BARS + 1))
        keys = sum(got.tracks[n] for n in ("chords", "tune") if n in got.tracks)
        everything = sum(got.tracks[n] for n in got.tracks)
        told["sounds"][sound] = compare(drum_judge.measure(keys, everything, got.rate), reference())
        sf.write(args.out / f"beat_{sound}.wav", np.clip(got.mix, -1, 1), got.rate)
        sys.stdout.write(f"{sound}: {json.dumps(told['sounds'][sound])}\n")
    (args.out / "keys.json").write_text(json.dumps(told, indent=1), encoding="utf-8")
    sys.stdout.write(f"chorus from song bar {start}, tune {tune}, read: {', '.join(song.tunes) or 'none'}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
