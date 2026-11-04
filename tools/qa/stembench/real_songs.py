"""Run the judge over the separators that exist on this machine, like with like: the same 60 s window
of songs 06, 19, 22 for every model, and CC-licensed Jamendo songs 31 and 32 whole (HTDemucs only: no MVSEP stems exist for them).

    python tools/qa/stembench/real_songs.py OUT.json        # reads $DJ/work and $DJ/stemlab, writes only OUT.json
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench as B  # noqa: E402

from djai.lean.ears import stemcheck as C  # noqa: E402

RATE = 44100
DJ = Path(os.environ["DJ"].replace("/c/", "C:/"))
W, LAB = DJ / "work", DJ / "stemlab" / "out"
WINDOWS = {"06": 170.0, "19": 175.0, "22": 190.0}         # stemlab's w06/w19/w22 windows
DRUMS = {"drums", "kick", "snare", "toms", "hh", "congas", "percussion", "tambourine", "timpani"}
VOX = {"vocals", "vocal", "lead-vocal", "back-vocal"}


def dec(p) -> np.ndarray:
    """Whole-file decode (gapless honoured), as the stemlab's cut.py."""
    b = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-ac", "2", "-ar", str(RATE), "-f", "f32le", "-"],
                       capture_output=True, check=True).stdout
    return np.frombuffer(b, "<f4").reshape(-1, 2)


def grouped(d: Path, start=None, dur=None) -> dict | None:
    fs = list(d.glob("*.wav")) or list(d.glob("*.mp3"))
    if not any(f.stem == "drums" for f in fs) or not any(f.stem in VOX for f in fs):
        return None
    out = {"drums": 0, "vocals": 0, "melody": 0}
    for f in fs:
        x = dec(f)
        if start is not None:
            x = x[int(start * RATE):int((start + dur) * RATE)]
        key = "drums" if f.stem in DRUMS else "vocals" if f.stem in VOX else "melody"
        n = len(x) if np.isscalar(out[key]) else min(len(x), len(out[key]))
        out[key] = x[:n] + (0 if np.isscalar(out[key]) else out[key][:n])
    return out


def summary(rep: dict) -> dict:
    n = rep["numbers"]
    return {"verdict": rep["verdict"], "score": rep["score"],
            "codes": [f"{f['code']}:{f['severity']:.2f}" for f in rep["findings"]],
            "sum_db": n["sum"]["residual_db"], "lag": n["alignment"]["sum_lag"], "stem_lag": n["alignment"]["stem_lag"],
            **{k: v["re_stem_db"] for k, v in n["leak"].items()},
            "ridge_vd": n["ridge"]["vocals_in_drums"]["contrast_db"], "sust": n["drums_tonal"]["sustained_db"],
            "suvu": n["drums_sung_vs_unsung"]["delta_db"], "m_hit": n["melody_hit_db"], "gap_voice": n["drums_tonal"]["gap_voice_band_db"],
            "floor": n["vocal_floor"]["floor_db"], "chop": n["chopped"]["share"],
            "pre": n["pre_echo"]["rise_db"], "pre_mix": n["pre_echo"]["mix_rise_db"],
            "gate_v": n["gating"]["vocals"]["steps_per_min"], "gate_m": n["gating"]["melody"]["steps_per_min"],
            "mn_v": n["musical_noise"]["vocals"]["spottiness_db"], "mn_m": n["musical_noise"]["melody"]["spottiness_db"],
            "mn_mix": n["musical_noise"]["mix"]["spottiness_db"]}


def main():
    out_path = Path(sys.argv[1])
    res = {}

    def run(song, name, mix, st, asr, offset, dur):
        if st is None:
            return
        words = C.load_words(asr, offset, dur) if asr and Path(asr).exists() else None
        s = summary(C.check(mix, st["drums"], st["vocals"], st["melody"], RATE, words))
        res.setdefault(song, {})[name] = s
        print(song, f"{name:12s}", s["verdict"], s["score"], s["codes"], flush=True)
        out_path.write_text(json.dumps(res, indent=1))

    for nn, start in WINDOWS.items():
        mix = sf.read(str(LAB / f"w{nn}.wav"), dtype="float32", always_2d=True)[0]
        asr = W / "tracks" / nn / "asr_mvsep.json"
        run(nn, "mvsep", mix, grouped(W / "mvsep" / nn, start, 60.0), asr, start, 60.0)
        run(nn, "htdemucs", mix, grouped(LAB / f"ht_{nn}" / "htdemucs" / f"w{nn}"), asr, start, 60.0)
        cands = [(re.sub(rf"_?{nn}$", "", p.name), p) for root in (LAB, LAB / "build")
                 for p in sorted(root.glob(f"*{nn}")) if p.is_dir() and not p.name.startswith(("ht_", "a53"))]   # a53: 53 raw overlapping stems, no partition
        for name, d in cands:
            st = grouped(d)
            if st is not None and len(st["drums"]) >= len(mix) - RATE:
                run(nn, name, mix, st, asr, start, 60.0)
    for nn in ("31", "32"):
        t = W / "tracks" / nn
        mix, st = dec(W / "inputs" / f"{nn}.mp3"), grouped(t / "stems" / "htdemucs" / nn)
        run(nn + "cc", "htdemucs", mix, st, t / "asr.json", 0.0, None)
        # a real voice, not the bench's formant synth: its own vocal stem moved into its drums at a known level
        run(nn + "cc", "ht+v>d-30", mix, B.inject(st, "vocals", "drums", -30), t / "asr.json", 0.0, None)


if __name__ == "__main__":
    main()
