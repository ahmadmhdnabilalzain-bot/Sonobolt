"""One ``NN-song.zip`` of the re-split (job resplit-mega) into a song folder for the DJ, and a check of that song.

    python tools/stemtrain/jobs/song_folder.py NN-song.zip SONG_FILE OUT_DIR

OUT_DIR/NN/: the three files of the song -- ``song.<ext>`` (the original, copied untouched), ``instrumental.flac``,
``beat_bass.flac`` -- and apart, under ``measuring/`` (read, never played): ``vocals``, ``melody``, ``drums``, ``bass``.
``check.json`` holds numbers only. A song passes on ``lengths``, ``sums`` and ``no_clipping``; the two leak readings are
for comparing songs and flagging which to listen to: without true parts they cannot say what a head itself missed."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from djai.lean.audio_io import load  # noqa: E402
from djai.lean.splitter_service import cleaning as C  # noqa: E402
from djai.lean.stems_local import attacks  # noqa: E402

RATE = 44100
FILES = ("instrumental", "beat_bass")
MEASURING = ("vocals", "melody", "drums", "bass")
SUM_LIMIT_DB = -80.0                 # 24-bit rounding is far under this
PEAK_LIMIT_DBTP = -0.9               # the job's ceiling is -1
NAME = re.compile(r"([0-9]{2,3})-song\.zip")


def db(part: float, whole: float) -> float:
    return float(10 * np.log10((part + 1e-20) / (whole + 1e-20)))


def band(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    return sosfiltfilt(butter(4, (lo, hi), "bandpass", fs=RATE, output="sos"), x, axis=0)


def share(of: np.ndarray, inside: np.ndarray) -> float:
    """dB: the least-squares share of ``of`` found in ``inside`` (-200: none of it)."""
    power = float(np.vdot(of, of))
    return float(20 * np.log10(abs(np.vdot(of, inside) / power) + 1e-10)) if power > 1e-9 else -200.0


def jumps(x: np.ndarray, at: np.ndarray, width: int = int(0.03 * RATE)) -> float:
    """Share of the moments ``at`` where ``x`` has twice the energy just after that it had just before."""
    got = [np.sum(x[t:t + width] ** 2) > 2 * np.sum(x[t - width:t] ** 2) + 1e-9 for t in at if width <= t < len(x) - width]
    return float(np.mean(got)) if got else 0.0


def check(song: np.ndarray, parts: dict) -> dict:
    """``song`` (n, 2) as decoded; ``parts``: the FILES and MEASURING arrays of its zip."""
    lengths = {k: len(v) for k, v in parts.items()}
    same = all(n == len(song) for n in lengths.values())
    n = min(len(song), *lengths.values())
    song, p = song[:n], {k: v[:n] for k, v in parts.items()}
    inst, beat, voc, mel = p["instrumental"], p["beat_bass"], p["measuring/vocals"], p["measuring/melody"]
    whole = inst + voc                                       # the song at the files' common gain
    gain = float(np.vdot(song, whole) / (np.vdot(song, song) + 1e-20))
    errors = {"song_minus_instrumental_is_vocals": db(np.sum((gain * song - whole) ** 2), np.sum(whole ** 2)),
              "instrumental_minus_beat_bass_is_melody": db(np.sum((inst - beat - mel) ** 2), np.sum(inst ** 2))}
    peak = max(C.true_peak(v.astype(np.float32)) for v in (inst, beat))
    peak_db = float(20 * np.log10(peak + 1e-12))
    drums, mono_drums = p["measuring/drums"], p["measuring/drums"].mean(1)
    hits = attacks(mono_drums, RATE)
    between = (hits[:-1] + hits[1:]) // 2 if len(hits) > 1 else hits
    high_mel = band(mel, 2000, 8000).mean(1)
    return {"lengths": bool(same), "frames": int(len(song)),
            "sums": bool(max(errors.values()) < SUM_LIMIT_DB), **{k: round(v, 1) for k, v in errors.items()},
            "no_clipping": bool(peak_db <= PEAK_LIMIT_DBTP), "peak_dbtp": round(peak_db, 2), "gain": round(gain, 6),
            # voice left: the share of the extracted voice still in the instrumental, in the voice band
            "voice_left_db": round(share(band(voc, 200, 5000), band(inst, 200, 5000)), 1),
            # drums left: the raw drums head found in the melody, and how often the melody jumps at a drum hit
            "drums_left_db": round(share(band(drums, 2000, 8000), band(mel, 2000, 8000)), 1),
            "melody_jumps_at_hits": round(jumps(high_mel, hits), 2),
            "melody_jumps_between_hits": round(jumps(high_mel, between), 2), "hits": int(len(hits))}


def build(packed: Path, song: Path, out: Path) -> dict:
    """The song folder ``out/NN`` and its check. The zip's member names are fixed, so nothing else is extracted."""
    m = NAME.fullmatch(Path(packed).name)
    if not m:
        raise SystemExit("the zip is not named NN-song.zip")
    folder = Path(out) / m.group(1)
    (folder / "measuring").mkdir(parents=True, exist_ok=True)
    wanted = [*FILES, *(f"measuring/{k}" for k in MEASURING)]
    with zipfile.ZipFile(packed) as z:
        for name in wanted:
            with z.open(f"{name}.flac") as src, open(folder / f"{name}.flac", "wb") as dst:
                shutil.copyfileobj(src, dst)
    shutil.copyfile(song, folder / f"song{Path(song).suffix.lower()}")
    parts = {}
    for name in wanted:
        x, rate = sf.read(str(folder / f"{name}.flac"), dtype="float32", always_2d=True)
        if rate != RATE:
            raise SystemExit(f"{name}: not 44.1 kHz")
        parts[name] = x
    rec = {"order": int(m.group(1)), **check(load(folder / f"song{Path(song).suffix.lower()}"), parts)}
    (folder / "check.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("zip", type=Path)
    ap.add_argument("song", type=Path)
    ap.add_argument("out", type=Path)
    a = ap.parse_args(argv)
    rec = build(a.zip, a.song, a.out)
    print(json.dumps(rec))
    return 0 if rec["lengths"] and rec["sums"] and rec["no_clipping"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
