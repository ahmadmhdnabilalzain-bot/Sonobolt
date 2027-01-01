"""Private: the new splits of chosen songs, by NUMBER only. Writes under scratchpad/private/NN/new."""
import json, re, subprocess, sys, zipfile
from pathlib import Path
P = Path(sys.argv[1]); want = [int(a) for a in sys.argv[2:]]
REPO = "repos/ahmadmhdnabilalzain-bot/sonobolt"
rel = json.loads(subprocess.run(["gh", "api", f"{REPO}/releases?per_page=100"], capture_output=True, check=True).stdout)
assets = next(r["assets"] for r in rel if r["name"] == "djai-private-stems-resplit-mega53-20261228")
ids = {int(m[1]): a["id"] for a in assets if (m := re.match(r"batch__(\d+)-.*zip$", a["name"]))}
for n in want:
    d = P / f"{n:02d}" / "new"; d.mkdir(parents=True, exist_ok=True)
    if (d / "ready").exists(): continue
    z = d / "s.zip"
    with open(z, "wb") as fh:
        subprocess.run(["gh", "api", "-H", "Accept: application/octet-stream", f"{REPO}/releases/assets/{ids[n]}"], stdout=fh, check=True)
    with zipfile.ZipFile(z) as f:
        print(n, sorted(m.rsplit("/", 1)[-1] for m in f.namelist() if m.endswith((".flac", ".wav", ".mp3"))), flush=True)
        for m in f.namelist():
            base = m.rsplit("/", 1)[-1]
            if base.rsplit(".", 1)[0] in ("drums", "bass", "vocals", "melody", "other", "beat_bass", "instrumental"):
                (d / base).write_bytes(f.read(m))
    z.unlink(); (d / "ready").write_text("")
