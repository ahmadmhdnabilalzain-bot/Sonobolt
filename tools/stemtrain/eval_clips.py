"""The scoreboard's songs (DJAI-241), cut once on the pod, in tools/stemlab/pod.py's clip layout.

usage: python tools/stemtrain/eval_clips.py OUT --licence-safe ROOT [--musdb-zip ZIP] [--no-musdb] [--rehearse]

- MUSDB18-HQ test clips (research-only, evaluation only, DJAI-240): ``tools/stemlab/clips.py``'s 20 windows of 30 s,
  fixed before any model ran (PR #204). The zip is fetched from Zenodo and checked against Zenodo's MD5 and our
  SHA-256 (``tools/stemlab/pod.py``) unless ``--musdb-zip`` names a local copy, and deleted after cutting.
- Licence-safe windows (CC0 / CC BY): every track of ``tools/qa/stembench/licence_safe_index.json``, fetched with
  ``licence_safe_fetch.py`` (sha256 against the index), one 30 s window by ``licence_safe.windows(count=1)``. The mix is
  the sum of the stems; a role the track lacks is written silent (pod.py gives it no SDR). A track that cannot be fetched
  or read is left out with its reason in OUT/clips_skipped.json (exit 1 only when no licence-safe window is left). Stems and mix share one
  gain so the mix peaks at 0.99 (SDR does not change with a common gain).

Writes OUT/<id>/{mixture,vocals,drums,bass,other}.flac and OUT/clips.json (``kind``: "musdb" or "ref"). Melody is
written as ``other``. Audio stays on the pod; only numbers leave it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools" / "qa" / "stembench"))
import licence_safe as LS  # noqa: E402
import licence_safe_fetch as LF  # noqa: E402

MUSDB_URL = "https://zenodo.org/api/records/3338373/files/musdb18hq.zip/content"     # = tools/stemlab/pod.py
MUSDB_MD5 = "12d4f2ecd55245a4688754dd76363103"
MUSDB_SHA256 = "baac80d0483c61d74b2e5f3be75fa557eec52898339e6aa45c1fa48833c5d21d"
SECONDS = 30


def _digest(path: Path, algo: str) -> str:
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


# Zenodo answered 403 to a RunPod pod on 16 Nov 2026 (run 43890475162) while it answered this session: both of the
# record's download URLs are tried, in rounds with growing waits, and a partial file is resumed.
MUSDB_URLS = (MUSDB_URL, "https://zenodo.org/records/3338373/files/musdb18hq.zip?download=1")
WAITS_S = (30, 60, 120, 240, 240)
UA = "sonobolt-stems-eval/1 (research evaluation, MUSDB18-HQ test set)"


def download(z: Path, run=subprocess.run, sleep=None) -> None:
    """The MUSDB18-HQ zip into ``z``; every failed attempt is printed. Raises after the last round."""
    import time
    sleep = sleep or time.sleep
    errors = []
    for i in range(len(WAITS_S) + 1):
        for url in MUSDB_URLS:
            r = run(["curl", "-fsSL", "-A", UA, "-C", "-", "--retry", "3", "--retry-delay", "15", "-o", str(z), url],
                    capture_output=True, text=True)
            if r.returncode == 0:
                return
            errors.append(f"round {i + 1} {url.split('/')[2]}{url.split('3338373')[1][:24]}: curl {r.returncode} {r.stderr.strip()[:120]}")
            print(errors[-1], flush=True)
        if i < len(WAITS_S):
            sleep(WAITS_S[i])
    raise SystemExit("musdb18hq.zip could not be downloaded: " + " | ".join(errors[-2:]))


def musdb(out: Path, zip_path: Path | None) -> list[dict]:
    own = zip_path is None
    z = zip_path or out.parent / "musdb18hq.zip"
    if own and not z.exists():
        download(z)
    if _digest(z, "md5") != MUSDB_MD5 or _digest(z, "sha256") != MUSDB_SHA256:
        raise SystemExit("musdb18hq.zip: checksum differs from Zenodo's")
    subprocess.run([sys.executable, str(ROOT / "tools" / "stemlab" / "clips.py"), str(z), str(out)], check=True,
                   stdout=subprocess.DEVNULL)
    if own:
        z.unlink()
    meta = json.loads((out / "clips.json").read_text(encoding="utf-8"))
    return [{**m, "kind": "musdb", "set": "musdb"} for m in meta]


def musdb_from_tar(out: Path, tar: Path) -> list[dict]:
    """The 20 MUSDB clips cut elsewhere by the same rule (tools/stemlab/clips_remote.py = clips.py on the remote zip),
    shipped as a private-release input when Zenodo refuses the pod (16 Nov 2026). Evaluation only (DJAI-240)."""
    import tarfile
    with tarfile.open(tar) as t:
        names = t.getnames()
        if any(n.startswith(("/", "..")) or "/../" in n for n in names):
            raise SystemExit(f"{tar.name}: unsafe member path")
        t.extractall(out, filter="data")
    meta = json.loads((out / "clips.json").read_text(encoding="utf-8"))
    if len(meta) != 20:
        raise SystemExit(f"{tar.name}: {len(meta)} MUSDB clips, expected 20")
    return [{**m, "kind": "musdb", "set": "musdb"} for m in meta]


def licence_safe(out: Path, root: Path, ids: list[str] | None = None, skipped: list | None = None) -> list[dict]:
    """One window per track. A track whose pack cannot be fetched or whose audio cannot be read is left out and
    appended to ``skipped`` ({"track", "reason"}); clip ids stay those of the full index order, so they do not shift."""
    rows, net = [], LF.Net()
    skipped = [] if skipped is None else skipped
    tracks = [t for t in sorted(LS.load_index(), key=lambda t: t["id"]) if not ids or t["id"] in ids]
    for i, t in enumerate(tracks):
        try:
            got = LF.fetch_track(t, root, net)
        except Exception as e:      # noqa: BLE001 -- recorded, the other tracks go on
            got = {"missing": ["?"], "errors": [f"{type(e).__name__}: {e}"[:200]]}
        if got["missing"]:
            skipped.append({"track": t["id"], "reason": f"{len(got['missing'])} file(s) not fetched"
                            + (f" ({got['errors'][-1]})" if got.get("errors") else "")})
            print(f"{t['id']}: {skipped[-1]['reason']}, left out", flush=True)
            continue
        try:
            st = LS.clips(t, root, count=1, seconds=SECONDS)
        except (OSError, RuntimeError, ValueError) as e:      # soundfile's LibsndfileError is a RuntimeError
            skipped.append({"track": t["id"], "reason": f"unreadable: {type(e).__name__}: {e}"[:300]})
            print(f"{t['id']}: {skipped[-1]['reason']}, left out", flush=True)
            continue
        if not st:
            skipped.append({"track": t["id"], "reason": "no window where every stem plays"})
            continue
        st = st[0]
        silent = np.zeros_like(next(iter(st.values())))
        parts = {"vocals": st.get("vocals", silent), "drums": st.get("drums", silent), "bass": st.get("bass", silent),
                 "other": st.get("melody", silent)}
        mix = sum(parts.values())
        g = 0.99 / (float(np.max(np.abs(mix))) + 1e-9)
        cid = f"l{i:02d}"
        d = out / cid
        d.mkdir(parents=True, exist_ok=True)
        for k, x in {"mixture": mix, **parts}.items():
            sf.write(str(d / f"{k}.flac"), (x * g).astype(np.float32), LS.RATE, subtype="PCM_24")
        rows.append({"id": cid, "track": t["id"], "genre": t["genre"], "kind": "ref", "set": "licence-safe",
                     "seconds": SECONDS, "roles": sorted(k for k in ("vocals", "drums", "bass", "melody") if k in st),
                     "licence": t["licence_id"], "attribution": t["attribution"]})
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--licence-safe", type=Path, required=True)
    ap.add_argument("--musdb-zip", type=Path)
    ap.add_argument("--musdb-clips", type=Path, help="a tar of the MUSDB clips already cut (tools/stemlab/clips_remote.py)")
    ap.add_argument("--no-musdb", action="store_true")
    ap.add_argument("--rehearse", action="store_true", help="two small CC0 tracks, no MUSDB")
    a = ap.parse_args(argv)
    LS.refuse_restricted(a.licence_safe)
    a.out.mkdir(parents=True, exist_ok=True)
    skipped: list[dict] = []
    # MUSDB's 22.7 GB download and the licence-safe fetch use different hosts: run them side by side
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(1) as pool:
        m = None if (a.no_musdb or a.rehearse) else pool.submit(musdb_from_tar, a.out, a.musdb_clips) if a.musdb_clips \
            else pool.submit(musdb, a.out, a.musdb_zip)
        ls = licence_safe(a.out, a.licence_safe, ["deadrobot-web-crawler", "wainwright-fdt-y"] if a.rehearse else None, skipped)
        meta = (m.result() if m else []) + ls
    (a.out / "clips.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    (a.out / "clips_skipped.json").write_text(json.dumps(skipped, indent=1), encoding="utf-8")
    n_ref = sum(m["kind"] == "ref" for m in meta)
    print(f"{sum(m['kind'] == 'musdb' for m in meta)} MUSDB clips, {n_ref} licence-safe windows, {len(skipped)} tracks skipped")
    return 0 if n_ref else 1


if __name__ == "__main__":
    sys.exit(main())
