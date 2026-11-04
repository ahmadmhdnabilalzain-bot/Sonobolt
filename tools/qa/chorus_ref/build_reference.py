"""refs_raw.py -> /home/claude/work/structure_reference.json (labels + line indices only, no lyrics)."""
import os
WORK = os.environ.get("DJAI_WORK", "/home/claude/work")
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from refs_raw import REFS
from djai.lean.lyrics_ref import reference_lines
from djai.lean.structure import tokenize

W = Path(WORK) / "tracks"

def kind(label, has_chorus_word):
    l = label.lower()
    l = re.sub(r"[^a-zé\- ]", "", l)
    if "post" in l: return "postchorus"
    if "pre" in l or "pré" in l: return "prechorus"
    if "chorus" in l or "coro" in l: return "chorus"
    if "refrain" in l or "refrán" in l or "refran" in l:
        return "refrain" if has_chorus_word else "chorus"
    if "verse" in l or "verso" in l or "couplet" in l: return "verse"
    if "bridge" in l or "puente" in l or "pont" in l or "breakdown" in l: return "bridge"
    if "intro" in l: return "intro"
    if "outro" in l: return "outro"
    if "interlud" in l: return "inst"
    return "other"

out = {"version": 1, "built": "2026-11-04", "line_index": "structure.align_lines order: LRCLIB synced lines with tokens",
       "kinds": "verse|prechorus|chorus|postchorus|bridge|refrain|intro|outro|inst|other", "songs": {}}
for d in sorted(x for x in W.iterdir() if x.name.isdigit() and int(x.name) <= 30):
    ref = json.loads((d / "lyrics_ref.json").read_text())
    n = len([r for r in reference_lines(ref) if tokenize(r.get("text", ""))])
    e = {"title": ref.get("trackName"), "artist": ref.get("artistName"), "lrclib_id": ref.get("id"), "n_lines": n}
    r = REFS.get(d.name)
    if r is None:
        e.update(source_type="none", sections=[], chorus=[])
    else:
        hc = any(re.search(r"chorus|coro", lab, re.I) for lab, a, b in r["sections"])
        secs = [{"label": lab, "kind": kind(lab, hc), "lines": [a, b]} for lab, a, b in r["sections"]]
        assert all(0 <= s["lines"][0] <= s["lines"][1] < n for s in secs), (d.name, n)
        e.update(source_type=r["type"], source=r["source"], sections=secs,
                 chorus=[s["lines"] for s in secs if s["kind"] == "chorus"])
        if r.get("note"): e["note"] = r["note"]
        if r.get("also"): e["also"] = r["also"]
    out["songs"][d.name] = e
(Path(WORK) / "structure_reference.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
from collections import Counter
print(Counter(e["source_type"] for e in out["songs"].values()))
