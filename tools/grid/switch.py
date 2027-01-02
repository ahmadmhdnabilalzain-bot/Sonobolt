"""Private: the switch of built files read both ways, as it is today and against one grid (``lean/switch_place``). Numbers only.

    PYTHONPATH=src python tools/grid/switch.py BUILD_FOLDER [BUILD_FOLDER ...]

Per folder: ``folder | today <ms> | grid <ms> | apart <ms>``; a side that cannot be read says so. Signs: plus is the song
later than the intro.
"""
import json
import sys
from pathlib import Path

from scipy.signal import resample_poly

from djai.lean import audio_io, file_check, switch_place


def main(folders: list[str]) -> None:
    for name in folders:
        folder = Path(name)
        report = json.loads(next(folder.glob("*_qa.json")).read_text())
        rate, bpm, bars = audio_io.SAMPLE_RATE, float(report["bpm"]), int(report["intro_bars"])
        sound = audio_io.load(next(folder.glob("*.mp3")), rate)
        mono = resample_poly(sound.mean(axis=1).astype(float), 1, rate // file_check.ASR)
        today, why = file_check.switch_step(mono, bpm, bars)
        second = switch_place.read(mono, file_check.ASR, bpm, bars, float(report["beat1_s"]))
        told = "not read" if today is None else f"{today:.1f}"
        mine = "not known" if second.value is None else f"{second.value:.1f}"
        apart = "-" if today is None or second.value is None else f"{abs(today - second.value):.1f}"
        print(f"{folder.parent.name}/{folder.name} | today {told} | grid {mine} | apart {apart}"
              + ("" if second.value is not None else f" | {second.why}"), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
