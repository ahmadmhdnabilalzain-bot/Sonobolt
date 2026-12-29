"""Private: songs by NUMBER through the customer's build with the map retry: what each candidate broke."""
import sys
from pathlib import Path
from djai.lean import groove_build
S = Path("GRID_WORK")
for n in sys.argv[1:]:
    out = S / "retry" / n; out.mkdir(parents=True, exist_ok=True)
    rep = groove_build.build_song(S / "private" / n / "song.mp3", S / "private" / n / "new", out, listen=False, deck=True)
    facts = (rep.get("one_tempo") or {}).get("pulse") or {}
    import hashlib
    mp3 = (rep.get("output") or {}).get("path")
    print(n, "sha", hashlib.sha256(Path(mp3).read_bytes()).hexdigest()[:8] if mp3 else None, "map", facts.get("map"), "| status", rep.get("status"), "| tried", [(t["map"], [(f["name"], f["value"]) for f in t["faults"]]) for t in rep.get("maps_tried", [])], "| seconds", rep.get("seconds"), flush=True)
