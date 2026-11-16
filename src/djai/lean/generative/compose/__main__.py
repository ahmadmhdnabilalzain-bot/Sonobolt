"""``python -m djai.lean.generative.compose --style house --key "A minor" --bars 16 --seed 1 --out DIR``"""
from __future__ import annotations

import argparse
import json

from . import STYLES, Conditioning, generate


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--style", default="house", help=f"one of {', '.join(STYLES)} (aliases such as hip-hop, pop, arabic work)")
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--key")
    ap.add_argument("--bars", type=int, default=16)
    ap.add_argument("--chords", help='text such as "Am F C G"')
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--rhythm", help="arabic pop: maqsum, baladi or mixed")
    ap.add_argument("--lufs", type=float, default=-14.0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    arr, audio = generate(Conditioning(a.style, a.bpm, a.key, None, a.bars, a.chords, None, None, a.rhythm, seed=a.seed),
                          target_lufs=a.lufs, out_dir=a.out)
    print(json.dumps(audio.meta, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
