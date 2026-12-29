"""One report line per store number. Numbers and check names only: no text field that can carry a title."""
import json, os, sys
from pathlib import Path

S = Path(__file__).resolve().parent
OUTNAME = os.environ.get("OUTNAME", "OUT")
for n in sys.argv[1:]:
    out = S / OUTNAME / n
    reports = list(out.glob("*_qa.json"))
    if not reports:
        print(f"{n} | no report | not ready")
        continue
    q = json.loads(reports[0].read_text(encoding="utf-8"))
    o = q.get("one_tempo") or {}
    b, p, one = o.get("bar_check") or {}, o.get("pulse") or {}, o.get("beat_one") or {}
    bad = [c for c in q.get("checks") or [] if not c.get("judged") or not c.get("passed")]
    shown = "; ".join(
        f"{c['name']} {'NOT JUDGED' if not c.get('judged') else 'failed'}{' (advisory)' if c.get('advisory') else ''}"
        f" bar {c.get('bar')} value {None if c.get('value') is None else round(float(c['value']), 2)} limit {c.get('limit')}"
        for c in bad) or "none"
    ready = (q.get("status") == "ok" and q.get("deliver") != "hold" and b and not b.get("off") and not b.get("disputed")
             and not b.get("not_judged") and not any(not c.get("advisory") for c in bad))
    mp3 = any(out.glob("*.mp3"))
    print(f"{n} | {q.get('bpm')} | {b.get('verdict', 'no bar check')}, off {b.get('off')}, disputed {b.get('disputed')}, "
          f"not judged {b.get('not_judged')}, of {b.get('bars')} | pulse {p.get('score')} map {p.get('map')} | "
          f"beat_one shift {one.get('shift_beats')} margin {one.get('margin')} known {one.get('known')} | {shown} | "
          f"{'ready' if ready else 'not ready'}{'' if mp3 else ' (no MP3)'} [status {q.get('status')}]")
