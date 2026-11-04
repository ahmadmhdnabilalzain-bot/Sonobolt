"""``python -m djai.lean.ears OUT_DIR [--work DIR ...] [--learned]``"""
from __future__ import annotations

import argparse
import sys

from .report import critique


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.ears",
                                 description="Producer-style automatic review of a rendered DJAI mix")
    ap.add_argument("out_dir", help="render output dir (mix.wav/mix.mp3 + mix_report.json)")
    ap.add_argument("--work", action="append", default=[],
                    help="analysis work dir(s) holding <song>/energy.json (repeatable)")
    ap.add_argument("--learned", action="store_true",
                    help="also run the optional Audiobox Aesthetics ear (needs audiobox_aesthetics)")
    a = ap.parse_args(argv)
    rep = critique(a.out_dir, work_dirs=a.work, use_learned=a.learned)
    print(f"score {rep['score']}/10 {rep['verdict']}  findings {len(rep['findings'])}  "
          f"({rep['elapsed_s']} s) -> {a.out_dir}/critique.md")
    for f in rep["findings"][:10]:
        print(f"  {f.get('timestamp', '   -   '):>8}  {f['severity']:.2f}  {f['critic']:<7} {f['title']}")
    for k, v in rep["errors"].items():
        if not k.endswith("_trace"):
            print(f"  ERROR in {k}: {v}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
