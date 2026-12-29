"""Private: the recordings of chosen songs from the intro store, by NUMBER only (names are never printed)."""
import json, re, subprocess, sys
from pathlib import Path
P = Path(sys.argv[1]); want = [int(a) for a in sys.argv[2:]]
REPO = "repos/ahmadmhdnabilalzain-bot/sonobolt"
rel = json.loads(subprocess.run(["gh", "api", f"{REPO}/releases?per_page=100"], capture_output=True, check=True).stdout)
rid = next(r["id"] for r in rel if r["name"] == "djai-private-intro-test-inputs")
assets = []
for page in range(1, 5):
    assets += json.loads(subprocess.run(["gh", "api", f"{REPO}/releases/{rid}/assets?per_page=100&page={page}"], capture_output=True, check=True).stdout)
for n in want:
    hit = [a for a in assets if (m := re.match(r"(\d+)-", a["name"])) and int(m[1]) == n]
    print(n, "assets", len(hit), "kinds", sorted(Path(a["name"]).suffix for a in hit), flush=True)
    audio = [a for a in hit if Path(a["name"]).suffix.lower() in (".mp3", ".m4a", ".wav", ".flac", ".aac", ".ogg")]
    if not audio:
        continue
    d = P / f"{n:02d}"; d.mkdir(parents=True, exist_ok=True)
    with open(d / "song.mp3", "wb") as fh:      # ffmpeg reads by content, whatever the ending
        subprocess.run(["gh", "api", "-H", "Accept: application/octet-stream", f"{REPO}/releases/assets/{audio[0]['id']}"], stdout=fh, check=True)
    print(n, "bytes", (d / "song.mp3").stat().st_size, flush=True)
