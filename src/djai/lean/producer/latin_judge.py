"""The Latin set judged where the owner hears it: in a full mixed beat, under the chorus melody of store song 66.

    python -m djai.lean.producer.latin_judge SONG_FOLDER_66 [--out DIR]

Eight bars of reggaeton at 96 BPM through the studio's renderer: kick, dembow snare stack, hats, the Latin figures of
``latin_patterns`` with two timbale fills, sub bass, montuno on the tres, a brass swell and fall, and the song's own hook
as the studio reads it (nylon guitar, brass from bar 5). The beat is measured the way ``remix-parts.json`` measured the
drum part and the whole mix of the drop of a human remix of this song, with and without the Latin percussion. Limits: the
reference is a house remix at 128 BPM split from a finished record, whose drum part is mostly kick: a yardstick for tone and
weight, not for the rhythm; **numbers are not listening**.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

from . import drum_judge, latin_patterns, sound_registry
from . import score as sc

BPM, BARS = 96, 8
LATIN = ("tumbao", "martillo", "cascara", "mambo_bell", "campana", "guiro", "maracas", "clave", "timbal", "latin")


class Bare:
    """What the renderer asks of a song when a score takes nothing from one."""
    rate, bpm, bars, cents = 44100, float(BPM), 16, 0
    parts: list = []
    tunes: dict = {}
    folder = None

    def facts(self) -> dict:
        return {"bars": self.bars, "parts": [], "tunes": []}


def read(song, tune: str) -> tuple[list[str], list[list]]:
    """The chords under the tune's own bars of the song, and its notes with MIDI pitches."""
    got = song.tunes[tune]
    chords = [next((name for at, name in reversed(song.chords) if at <= got["from"] + i + 1e-6), song.chords[0][1])
              for i in range(got["bars"])]
    return chords, [[b, s, ln, sc.midi(p), v] for b, s, ln, p, v in got["notes"]]


def score(latin: bool = True, tune: str | None = None, chords: list[str] | None = None, lead: list | None = None) -> dict:
    t = latin_patterns.tracks

    def track(name, sound, pattern, first=1, to=BARS + 1, **more):
        return {"name": name, "sound": sound, "play": [{"pattern": pattern, "from": first, "to": to}], **more}

    def notes(name, sound, rows, first, to, bars, **more):
        return {"name": name, "sound": sound, "play": [{"notes": rows, "bars": bars, "from": first, "to": to}], **more}

    drums = [track("kick", "kit.reggaeton_kick", "X...X...X...X...", level=4),
             track("hat", "kit.reggaeton_hat", "x.o.x.o.x.o.x.o.", level=-3, pan=0.1), *t("dembow_layers", 1, BARS + 1)]
    percussion = []
    if latin:
        percussion = [*t("tumbao", 1, BARS + 1), *t("guiro", 1, BARS + 1), *t("cascara", 1, 5), *t("martillo", 1, 5),
                      *t("mambo_bell", 5, BARS + 1), *t("maracas", 5, BARS + 1),
                      *latin_patterns.fill("timbal_roll", 4), *latin_patterns.fill("timbal_break", BARS)]
    chords, lead = chords or ["Gm", "Gm"], lead or []
    # sub on each bar's root in the tresillo, the fifth leading back
    sub = []
    for bar, chord in enumerate(chords, 1):
        root = latin_patterns.chord_tones(chord, 31)[0]
        sub += [[bar, 1, 3, root, 0.95], [bar, 4, 3, root, 0.8], [bar, 7, 4, root, 0.85], [bar, 11, 2, root + 7, 0.75],
                [bar, 13, 4, root, 0.85]]
    # the montuno keeps out of the tune's register and strokes
    montuno = latin_patterns.clear_of(latin_patterns.montuno(chords, low=55, velocity=0.65, octaves=False), lead, 50, 84)
    music = [notes("bass", "bass.sub", sub, 1, BARS + 1, len(chords)),
             notes("montuno", "latin.tres", montuno, 1, BARS + 1, len(chords), level=-4, pan=-0.25),
             notes("swell", "latin.brass_swell", [[1, 9, 8, 62, 0.8]], 4, 5, 1, level=-3),
             notes("fall", "latin.brass_fall", [[1, 13, 3, 67, 0.95]], BARS, BARS + 1, 1, level=-4)]
    if tune:
        music += [{"name": "hook", "sound": "guitar.nylon", "level": 4, "play": [{"tune": tune, "from": 1, "to": BARS + 1}]},
                  {"name": "hook brass", "sound": "brass.stabs", "level": -3,
                   "play": [{"tune": tune, "from": 5, "to": BARS + 1, "octave": -1}]}]
    for d in percussion:
        d["name"] = f"latin {d['name']}"
    for d in drums[1:] + percussion:
        d["sends"] = {"room": latin_patterns.ROOM_DB}
    glue = {"tracks": [d["name"] for d in drums + percussion], "level": latin_patterns.GROUP_DB,
            "strip": [dict(step) for step in latin_patterns.GROUP]}
    return {"style": "reggaeton", "bpm": BPM, "bars": 16, "key": "G minor",
            "sections": [{"name": "drop", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
            "tracks": drums + percussion + music, "buses": {"drums": glue}, "master": {"lufs": -8.5}}


def render(material, latin: bool = True, tune: str | None = None, **heard):
    from . import credits
    from . import render as desk      # deferred: slow

    # credits.py does not yet know the kit.* and latin.* sounds and refuses the score. All are CC0 or made here and owe
    # nothing; only for this test render are they answered so, until credits.py learns them.
    real = credits.sources
    credits.sources = lambda name: [] if name.startswith(("latin.", "kit.")) else real(name)
    try:
        return desk.render(score(latin, tune, **heard), material, bars=(1, BARS + 1))
    finally:
        credits.sources = real


def grouped(x: np.ndarray, sent: np.ndarray, rate: int) -> np.ndarray:
    """The drum tracks' sum as the desk hands it on: the group's strip, and the room's return of what is sent to it."""
    from . import devices
    from .render_mix import run

    for step in latin_patterns.GROUP:
        x = run("drums", devices.chain((step["kind"], {k: v for k, v in step.items() if k != "kind"})), x)
    wet = run("room", devices.returns("room", BPM), sent * np.float32(10 ** (latin_patterns.ROOM_DB / 20)), 1.0)
    return x * np.float32(10 ** (latin_patterns.GROUP_DB / 20)) + wet[:len(x)]


def parts(got, written: dict) -> dict:
    """The drum group as heard (after its strip, with its room), the Latin drum tracks alone, and the mix."""
    names = {tr["name"]: tr["sound"] for tr in written["tracks"]}
    sounds = sound_registry.sounds()
    is_drum = lambda s: sounds[s].kind == "drum"      # latin.tres and the latin brass are music, not drums
    add = lambda keep: sum((got.tracks[n] for n in names if keep(n)), np.zeros_like(got.mix))
    drums = add(lambda n: is_drum(names[n]))
    sent = add(lambda n: is_drum(names[n]) and n != "kick")
    after = grouped(drums, sent, got.rate)
    return {"drums": after, "whole": sum(got.tracks.values()) - drums + after,      # before the master, as the desk adds it up
            "latin": add(lambda n: n.startswith("latin ") and is_drum(names[n])), "mix": got.mix}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("song", type=Path, help="the booth song folder of store song 66")
    ap.add_argument("--out", type=Path, help="write the beats as wav here (outside the repository)")
    args = ap.parse_args(argv)
    from . import material as songs      # deferred: slow

    song = songs.load(args.song)
    tune = next((t for t in ("hook", "riff") if t in song.tunes), None)
    if not tune:
        ap.error("no hook or riff was read in this song")
    sys.stdout.write(f"under the song's {tune}, key {song.key}\n")
    chords, lead = read(song, tune)
    sys.stdout.write(f"chords under it: {' '.join(chords)}\n")
    ref = drum_judge.reference()
    for latin in (True, False):
        got = render(song, latin, tune, chords=chords, lead=lead)
        p = parts(got, score(latin, tune, chords, lead))
        sys.stdout.write(f"\n=== {'with' if latin else 'without'} the Latin percussion; warnings: {got.report['warnings']}\n")
        sys.stdout.write(drum_judge.report(drum_judge.measure(p["drums"], p["whole"], got.rate), ref) + "\n")
        mix = drum_judge.measure(p["mix"], p["mix"], got.rate)
        sys.stdout.write(f"master: peak over average {mix['peak_over_rms_db']} dB, side against middle "
                         + ", ".join(f"{k} {v:g}" for k, v in mix["side_db"].items()) + "\n")
        if latin:
            alone = drum_judge.measure(p["latin"], sum(got.tracks.values()), got.rate)
            sys.stdout.write(f"the Latin drum tracks before the group: {alone['level_db']} dB of the whole, side {alone['side_db']}\n")
        if args.out:
            import soundfile as sf

            args.out.mkdir(parents=True, exist_ok=True)
            sf.write(args.out / f"latin_66_{'with' if latin else 'without'}.wav", got.mix, got.rate, subtype="PCM_24")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
