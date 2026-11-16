"""Fetch the licence-safe set from its public hosts onto a machine with open network (a RunPod pod, a GitHub runner,
the owner's PC), check every file against ``licence_safe_index.json``, and optionally cut the windows the tools read.

    python tools/qa/stembench/licence_safe_fetch.py plan                     # what would be fetched, from where (no network)
    python tools/qa/stembench/licence_safe_fetch.py fetch ROOT [--tracks ID ...] [--split train|test] [--max-mb N]
    python tools/qa/stembench/licence_safe_fetch.py clips ROOT OUT [--tracks ID ...] [--count 3] [--seconds 30]

``fetch`` writes each file at ``ROOT/<path in the index>`` and keeps it only if its sha256 is the index's; a file that
cannot be found or does not match is reported and left out (its track is then incomplete and is listed). Hosts:

- Internet Archive (``archive.org/details/ITEM``): the item's file list from ``archive.org/metadata/ITEM``; each index
  file is matched by its base name, and when an item holds the stems inside a zip (Pick A Side), the zip is fetched
  and searched by base name.
- Zenodo (``zenodo.org/records/N``, AlbumDB): the record's file list from the REST API; zips are searched the same way.
- Freesound (``freesound.org/people/USER/sounds|packs/...``): the index file name carries the sound id
  (``bass_851412_Mirage-bass.mp3``); the preview URL is read from that sound's page. Only the login-free 128 kbps
  previews exist, and those are what the index hashed.

``clips`` writes the windows ``licence_safe.windows`` picks, as 24-bit FLAC per role with the gain that undoes the
peak normalisation in ``clips.json``, so a machine with a small disk (or a test that moves only what it reads,
DJAI-240) holds about 1 GB instead of the packs. ``licence_safe.clips`` reads them when ``ROOT/_clips`` exists.

Only CC0 and CC BY tracks are in the index (``licence_safe.load_index`` refuses anything else); MUSDB and other
research-only paths are refused (DJAI-212). No audio is ever committed (DJAI-037).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import licence_safe as LS  # noqa: E402

UA = "sonobolt-licence-safe-fetch/1 (+https://creativecommons.org)"     # a generic client name, no personal details
IA_META, IA_DL = "https://archive.org/metadata/", "https://archive.org/download/"
ZENODO_API = "https://zenodo.org/api/records/"


def host_of(page: str) -> tuple[str, str]:
    """('ia', item) | ('zenodo', record id) | ('freesound', user) from a track's ``source_page``."""
    u = urllib.parse.urlparse(page)
    parts = [p for p in u.path.split("/") if p]
    if u.netloc.endswith("archive.org") and parts[:1] == ["details"]:
        return "ia", parts[1]
    if u.netloc.endswith("zenodo.org") and parts[:1] == ["records"]:
        return "zenodo", parts[1]
    if u.netloc.endswith("freesound.org") and parts[:1] == ["people"]:
        return "freesound", parts[1]
    raise ValueError(f"no fetch rule for {page}")


def sound_id(name: str) -> str | None:
    """Freesound id inside an index file name such as ``bass_851412_Mirage-bass.mp3``."""
    m = re.match(r"[a-z]+_(\d+)_", name)
    return m.group(1) if m else None


def plan(tracks: list[dict]) -> list[dict]:
    """Per track: host, key, the files wanted (no network)."""
    out = []
    for t in tracks:
        kind, key = host_of(t["source_page"])
        out.append({"id": t["id"], "host": kind, "key": key, "files": len(t["files"]), "licence": t["licence_id"],
                    "page": t["source_page"]})
    return out


# --------------------------------------------------------------------------- network (replaced in tests)
class Net:
    """HTTP GET with retries. A 5xx, 429, a reset or a timeout is retried with exponential backoff (5, 15, 45, 120,
    120 s); any other HTTP answer (404, 403) is final at once, since asking again cannot change it."""
    DELAYS = (5, 15, 45, 120, 120)

    def __init__(self, opener=None, sleep=time.sleep):
        self.open = opener or (lambda url: urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}),
                                                                 timeout=120))
        self.sleep = sleep

    @staticmethod
    def transient(e: OSError) -> bool:
        code = getattr(e, "code", None)
        return code is None or code >= 500 or code == 429

    def get(self, url: str, dest: Path | None = None, tries: int = len(DELAYS) + 1):
        for i in range(tries):
            try:
                with self.open(url) as r:
                    if dest is None:
                        return r.read()
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with open(dest, "wb") as f:
                        shutil.copyfileobj(r, f, 1 << 20)
                    return dest
            except OSError as e:
                if i == tries - 1 or not self.transient(e):
                    raise
                self.sleep(self.DELAYS[min(i, len(self.DELAYS) - 1)])

    def json(self, url: str):
        return json.loads(self.get(url).decode("utf-8"))


def _why(e: Exception) -> str:
    return f"{type(e).__name__}: {e}"[:200]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _keep(tmp: Path, dest: Path, want: str) -> bool:
    if sha256(tmp) != want:
        tmp.unlink(missing_ok=True)
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(tmp), dest)
    return True


def _from_zips(net: Net, zips: list[tuple[str, str]], need: dict[str, dict], root: Path, work: Path, max_mb: float) -> None:
    """``zips``: (name, url). Each zip is fetched once and every still-needed base name looked up inside it."""
    for name, url in zips:
        if not need:
            return
        z = work / Path(name).name
        net.get(url, z)
        if z.stat().st_size > max_mb * 1e6:
            z.unlink()
            continue
        with zipfile.ZipFile(z) as zf:
            for info in zf.infolist():
                f = need.get(Path(info.filename).name)
                if f is None or info.is_dir():
                    continue
                tmp = work / "x.part"
                with zf.open(info) as src, open(tmp, "wb") as dst:
                    shutil.copyfileobj(src, dst, 1 << 20)
                if _keep(tmp, root / f["path"], f["sha256"]):
                    need.pop(Path(info.filename).name)
        z.unlink()


GIVE_UP_AFTER = 3          # files of one pack that failed after their retries: the host is down for it, skip the rest


def fetch_track(t: dict, root: Path, net: Net, max_mb: float = 4000) -> dict:
    """Fetch one track's files into ``root``. Returns {"id", "ok", "missing": [...]} by index path, plus "errors"
    (one reason per failed request) when something failed. One failed file does not stop the others; after
    ``GIVE_UP_AFTER`` failed files the rest of the pack is skipped (each listed as missing, the reason recorded)."""
    LS.refuse_restricted(root, t["id"])
    have = [f for f in t["files"] if (root / f["path"]).exists() and sha256(root / f["path"]) == f["sha256"]]
    need = {Path(f["path"]).name: f for f in t["files"] if f not in have}
    kind, key = host_of(t["source_page"])
    errors: list[str] = []

    def one(base: str, url: str, work: Path) -> None:
        if len(errors) >= GIVE_UP_AFTER:
            return
        try:
            tmp = net.get(url, work / "f.part")
        except OSError as e:
            errors.append(f"{base}: {_why(e)}")
            if len(errors) == GIVE_UP_AFTER:
                errors.append(f"pack skipped after {GIVE_UP_AFTER} failed files")
            return
        if _keep(tmp, root / need[base]["path"], need[base]["sha256"]):
            need.pop(base)

    with tempfile.TemporaryDirectory(dir=root) as d:
        work = Path(d)
        try:
            if need and kind == "ia":
                files = net.json(IA_META + key).get("files", [])
                names = {Path(x["name"]).name: x["name"] for x in files}
                for base in [b for b in list(need) if b in names]:
                    one(base, IA_DL + key + "/" + urllib.parse.quote(names[base]), work)
                zips = [(x["name"], IA_DL + key + "/" + urllib.parse.quote(x["name"])) for x in files
                        if x["name"].lower().endswith(".zip")]
                if len(errors) < GIVE_UP_AFTER:
                    _from_zips(net, zips, need, root, work, max_mb)
            elif need and kind == "zenodo":
                files = net.json(ZENODO_API + key).get("files", [])
                direct = {Path(x["key"]).name: x["links"]["self"] for x in files}
                for base in [b for b in list(need) if b in direct]:
                    one(base, direct[base], work)
                if len(errors) < GIVE_UP_AFTER:
                    _from_zips(net, [(x["key"], x["links"]["self"]) for x in files if x["key"].lower().endswith(".zip")],
                               need, root, work, max_mb)
            elif need and kind == "freesound":
                for base in list(need):
                    sid = sound_id(base)
                    if sid is None or len(errors) >= GIVE_UP_AFTER:
                        continue
                    try:
                        page = net.get(f"https://freesound.org/people/{key}/sounds/{sid}/").decode("utf-8", "replace")
                    except OSError as e:
                        errors.append(f"{base}: page {_why(e)}")
                        continue
                    m = re.search(rf"https://cdn\.freesound\.org/previews/\d+/{sid}_\d+-hq\.mp3", page)
                    if m:
                        one(base, m.group(0), work)
        except (OSError, ValueError, zipfile.BadZipFile) as e:      # the file list or a zip: the pack is skipped
            errors.append(f"pack: {_why(e)}")
    missing = sorted(f["path"] for f in need.values())
    r = {"id": t["id"], "ok": len(t["files"]) - len(missing), "missing": missing}
    return {**r, "errors": errors} if errors else r


def summary(rep: list[dict]) -> dict:
    """Counts for the log and the job's status: tracks complete, and each skipped pack with its reason."""
    bad = [r for r in rep if r["missing"]]
    return {"tracks": len(rep), "complete": len(rep) - len(bad), "incomplete": len(bad),
            "files_missing": sum(len(r["missing"]) for r in bad),
            "skipped": [{"id": r["id"], "missing": len(r["missing"]), "ok": r["ok"],
                         "reason": (r.get("errors") or [r.get("error") or "files not found or hash differs"])[-1]}
                        for r in bad]}


# --------------------------------------------------------------------------- windows for small disks
def export_clips(entry: dict, root: Path, out: Path, count: int = 3, seconds: int = 30) -> list[dict]:
    """The track's windows as ``out/<id>/w<k>_<role>.flac`` (24-bit, peak-normalised) and ``clips.json`` with the gain
    and the start sample of each window, so ``licence_safe.clips`` returns the same windows (to 24-bit precision)."""
    import soundfile as sf
    stems = LS.read_track(entry, root)
    d = out / entry["id"]
    d.mkdir(parents=True, exist_ok=True)
    meta = []
    for k, a in enumerate(LS.windows(stems, seconds, count=count)):
        gains = {}
        for role, x in stems.items():
            w = x[a:a + seconds * LS.RATE]
            peak = float(abs(w).max()) or 1.0
            sf.write(str(d / f"w{k}_{role}.flac"), w / peak, LS.RATE, subtype="PCM_24")
            gains[role] = peak
        meta.append({"window": k, "start": int(a), "gain": gains})
    (d / "clips.json").write_text(json.dumps({"id": entry["id"], "seconds": seconds, "windows": meta}, indent=1))
    return meta


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["plan", "fetch", "clips"])
    ap.add_argument("paths", nargs="*", type=Path)
    ap.add_argument("--tracks", nargs="*")
    ap.add_argument("--split", choices=["train", "test"])
    ap.add_argument("--max-mb", type=float, default=4000)
    ap.add_argument("--count", type=int, default=3)
    ap.add_argument("--seconds", type=int, default=30)
    a = ap.parse_args(argv)
    tracks = [t for t in LS.load_index() if (not a.tracks or t["id"] in a.tracks) and (not a.split or t["split"] == a.split)]
    if a.cmd == "plan":
        print(json.dumps(plan(tracks), indent=1))
        return 0
    root = LS.root_dir(str(a.paths[0]))
    root.mkdir(parents=True, exist_ok=True)
    if a.cmd == "fetch":
        net, rep = Net(), []
        for t in tracks:
            try:
                r = fetch_track(t, root, net, a.max_mb)
            except Exception as e:          # noqa: BLE001 -- a host failure is recorded per track, the rest goes on
                r = {"id": t["id"], "ok": 0, "missing": [f["path"] for f in t["files"]], "error": _why(e)}
            rep.append(r)
            print(json.dumps(r), flush=True)
        (root / "fetch_report.json").write_text(json.dumps(rep, indent=1))
        s = summary(rep)
        (root / "fetch_summary.json").write_text(json.dumps(s, indent=1))
        print(f"{s['complete']} of {s['tracks']} tracks complete" + "".join(
            f"; skipped {k['id']} ({k['missing']} file(s) missing: {k['reason']})" for k in s["skipped"]))
        return 1 if s["incomplete"] else 0
    out = Path(a.paths[1])
    LS.refuse_restricted(out)
    for t in tracks:
        print(t["id"], len(export_clips(t, root, out, a.count, a.seconds)), "windows", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
