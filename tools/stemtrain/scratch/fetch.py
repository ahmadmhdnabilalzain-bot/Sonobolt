"""Download the "Use" sources of docs/stems/OWN-SCRATCH-DATA.md and write the manifest the mixer reads.

    python -m tools.stemtrain.scratch.fetch plan|fetch|manifest OUT [--only ID ...]

``fetch`` puts each source in ``OUT/<id>/`` with ``done.json`` (licence and one [path, category, group] per clip); a
source that has one is skipped, a part download resumes. ``manifest`` writes ``OUT/manifest.jsonl`` from every done.json.
A source whose licence cannot be read as CC0 or CC BY is refused. Needs: ffmpeg (only for files soundfile cannot read),
git (VCSL), pyarrow (lem)."""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import soundfile as sf

from . import manifest as M

SOURCES = Path(__file__).with_name("sources.json")
UA = {"User-Agent": "stemtrain-fetch/1"}
LICENCES = {"cc-by-4.0": "CC-BY-4.0", "cc-by-3.0": "CC-BY-3.0", "cc0": "CC0-1.0", "cc0-1.0": "CC0-1.0",
            "cc-zero": "CC0-1.0"}                                   # Zenodo's id for CC0 is cc-zero
AUDIO = (".wav", ".flac", ".mp3", ".ogg", ".aif", ".aiff", ".m4a")
VAL_PERCENT = 3
VCSL_DIRS = ["Membranophones/Struck Membranophones/" + n for n in ("Darbuka", "Frame Drum", "Conga")] + \
            ["Idiophones/Struck Idiophones/" + n for n in ("Cajon", "Claps", "Shaker, Small", "Shaker, Large",
                                                           "Tambourine 1", "Tambourine 2")]


def split_of(source: str, group: str) -> str:
    return "val" if int(hashlib.sha256(f"{source}:{group}".encode()).hexdigest(), 16) % 100 < VAL_PERCENT else "train"


def licence_of(words: str, where: str) -> str:
    lic = LICENCES.get(str(words).strip().lower())
    if lic is None:
        raise SystemExit(f"{where}: licence {words!r} is not CC0 / CC BY; refused")
    return lic


# --------------------------------------------------------------------------- network (replaced in tests)
def get_json(url: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return json.load(r)


def digest(path: Path, algo: str) -> str:
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def download(url: str, dest: Path, check: str = "", tries: int = 8) -> Path:
    """Resumable GET into ``dest``; ``check`` is "md5:hex" or "sha256:hex". An existing ``dest`` was already verified."""
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    for i in range(tries):
        have = part.stat().st_size if part.exists() else 0
        req = urllib.request.Request(url, headers={**UA, **({"Range": f"bytes={have}-"} if have else {})})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                with open(part, "ab" if have and r.status == 206 else "wb") as f:
                    shutil.copyfileobj(r, f, 1 << 20)
                    size = r.headers.get("Content-Length")
                    if size and f.tell() < int(size) + (have if r.status == 206 else 0):
                        raise OSError("short read")
            break
        except urllib.error.HTTPError as e:
            if e.code == 416:                       # the part is already whole; the checksum decides
                break
            if (e.code < 500 and e.code != 429) or i == tries - 1:
                raise
        except OSError:
            if i == tries - 1:
                raise
        import time
        time.sleep(min(120, 5 * 2 ** i))
    if check:
        algo, want = check.split(":", 1)
        if digest(part, algo) != want:
            part.unlink()
            raise SystemExit(f"{dest.name}: {algo} does not match; deleted, run fetch again")
    part.rename(dest)
    return dest


# --------------------------------------------------------------------------- what to keep from each archive
def classify(layout: str, name: str, extra: dict) -> tuple[str, str] | None:
    """(category, group) of an archive member, or None when it is not wanted."""
    p = name.split("/")
    base = p[-1]
    if "__MACOSX" in p or base.startswith("._") or not base.lower().endswith(AUDIO):
        return None
    stem = base.rsplit(".", 1)[0]
    if layout == "vocalset":            # data_by_vowel / data_by_technique repeat the same takes
        if "data_by_singer" in p and "spoken" not in p:
            return "vocals", p[p.index("data_by_singer") + 1]
    elif layout == "larynx":            # SSDnnn_song_signal_crosstalk_singer_take: close mic without guitar bleed
        f = stem.split("_")
        if len(f) >= 6 and f[2] == "CM" and f[3] == "C0":
            return "vocals", f[4]
    elif layout == "kurdish":
        if "audio" in p[:-1]:
            return "vocals", p[-2]
    elif layout == "emvd":
        return "vocals", stem.split("_")[0]
    elif layout == "vocadito":
        if "Audio" in p[:-1]:
            return "vocals", extra.get(stem.split("_")[-1], stem)
    elif layout == "urmp":
        m = re.match(r"AuSep_\d+_([a-z]+)_(\d+_.+)$", stem)
        if m:
            return ("bass" if m[1] == "db" else "melody"), m[2]
    elif layout == "guitarset":
        return "melody", stem.split("_")[0]                                     # player
    elif layout == "waivops":
        return "drums", stem
    elif layout == "egmd":              # one performance is rendered with many kits (the last number)
        return "drums", "/".join(p[-3:-1] + [re.sub(r"_\d+$", "", stem)])
    return None


def safe_path(root: Path, name: str) -> Path:
    out = (root / name).resolve()
    if not out.is_relative_to(root.resolve()) or out == root.resolve():
        raise SystemExit(f"archive entry {name!r} points outside {root}")
    return out


def members(archive: Path):
    """(name, open()) for every regular file of a zip or tar."""
    if archive.name.endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            for i in z.infolist():
                if not i.is_dir():
                    yield i.filename, lambda i=i: z.open(i)
    else:
        with tarfile.open(archive, "r|*") as t:
            for i in t:
                if i.isfile():                                                  # links are never followed
                    yield i.name, lambda i=i: t.extractfile(i)


def readable(path: Path) -> Path | None:
    """``path``, or its WAV conversion when soundfile cannot read it; None when neither works."""
    try:
        if sf.info(str(path)).frames > 0:
            return path
    except (RuntimeError, OSError):
        pass
    out = path.with_name(path.name + ".conv.wav")
    ok = shutil.which("ffmpeg") and subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), str(out)]).returncode == 0
    path.unlink()
    return out if ok and out.exists() else None


def put(root: Path, name: str, src, clips: list, category: str, group: str) -> None:
    dest = safe_path(root, name)
    conv = dest.with_name(dest.name + ".conv.wav")
    if not conv.exists() and not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".part")
        with open(tmp, "wb") as f:
            shutil.copyfileobj(src, f, 1 << 20)
        tmp.rename(dest)
    out = conv if conv.exists() else readable(dest)
    if out is None:
        print(f"unreadable, left out: {name}", file=sys.stderr)
        return
    clips.append([out.relative_to(root.resolve()).as_posix(), category, group])


def extract(archive: Path, root: Path, layout: str, clips: list, extra: dict | None = None) -> None:
    for name, opener in members(archive):
        k = classify(layout, name, extra or {})
        if k:
            with opener() as src:
                put(root, name, src, clips, *k)


# --------------------------------------------------------------------------- sources
def zenodo(s: dict, dl: Path) -> tuple[str, str, list[Path]]:
    """Licence gate first, then the download. Returns (licence, page, archives)."""
    rec = get_json(f"https://zenodo.org/api/records/{s['record']}")
    page = f"https://zenodo.org/records/{s['record']}"
    lic = licence_of((rec["metadata"].get("license") or {}).get("id"), page)
    have = {f["key"]: f for f in rec["files"]}
    keys = s["files"]
    if keys == "*":                 # WaivOps: every audio archive; labels and MIDI-only archives are not wanted
        keys = [k for k in have if k.endswith((".tar.gz", ".zip", ".tar.xz")) and not re.search(r"(json|_mid)\.", k)]
    return lic, page, [download(have[k]["links"]["self"], dl / k, have[k].get("checksum", "")) for k in keys]


def fsl_category(annotations: list[dict]) -> str | None:
    """One role that every annotator of the loop agrees on; vocal, fx-only, mixed and disputed loops are dropped."""
    seen = set()
    for a in annotations:
        if a.get("discard"):
            return None
        on = {k for k, v in (a.get("instrumentation") or {}).items() if v}
        if not on or on & {"vocal", "fx"}:
            return None
        roles = {{"percussion": "drums", "bass": "bass", "chords": "melody", "melody": "melody"}.get(k) for k in on}
        if len(roles) != 1 or None in roles:
            return None
        seen |= roles
    return seen.pop() if len(seen) == 1 else None


def fetch_fsl(s: dict, root: Path, dl: Path) -> dict:
    lic, page, (audio, ann) = zenodo(s, dl)
    notes: dict[str, list] = {}
    with zipfile.ZipFile(ann) as z:
        for n in z.namelist():
            m = re.search(r"sound-(\d+)\.json$", n)
            if m and "__MACOSX" not in n:
                notes.setdefault(m[1], []).append(json.loads(z.read(n)))
    clips, per = [], {}
    with zipfile.ZipFile(audio) as z:
        meta = json.loads(z.read("metadata.json"))
        for i in z.infolist():
            m = re.match(r"audio/wav/(\d+)_[^/]*$", i.filename)
            info = meta.get(m[1]) if m else None
            if not info:
                continue
            words = re.search(r"(publicdomain/zero/1\.0|licenses/by/[34]\.0)/?$", info.get("license", ""))
            cat = fsl_category(notes.get(m[1], []))
            if not words or not cat:
                continue
            one = "CC0-1.0" if "zero" in words[1] else "CC-BY-" + words[1][-3:]
            before = len(clips)
            with z.open(i) as src:
                put(root, i.filename, src, clips, cat, info["username"])
            if len(clips) > before:
                per[clips[-1][0]] = {"licence": one, "url": f"https://freesound.org/s/{m[1]}/",
                                     "author": info["username"]}
    return {"licence": lic, "url": page, "clips": clips, "per_clip": per}


def fetch_lem(s: dict, root: Path, dl: Path) -> dict:
    import pyarrow.parquet as pq
    page = f"https://huggingface.co/datasets/{s['repo']}"
    info = get_json(f"https://huggingface.co/api/datasets/{s['repo']}")
    lic = licence_of((info.get("cardData") or {}).get("license"), page)
    tree = {x["path"]: x for x in get_json(f"https://huggingface.co/api/datasets/{s['repo']}/tree/main/utau")}
    clips: list = []
    for f in s["files"]:
        sha = (tree[f].get("lfs") or {}).get("oid", "")
        got = download(f"{page}/resolve/main/{f}", dl / Path(f).name, sha and "sha256:" + sha)
        n = 0
        for batch in pq.ParquetFile(got).iter_batches(batch_size=64, columns=["audio", "synthetic", "licence"]):
            for row in batch.to_pylist():
                if not row["synthetic"] and row["licence"] == "CC-BY-4.0":               # per-take gate; one singer
                    put(root, f"{got.stem}/{n:05d}.wav", io.BytesIO(row["audio"]["bytes"]), clips, "vocals", "lem")
                n += 1
    return {"licence": lic, "url": page, "clips": clips}


def fetch_egmd(s: dict, root: Path, dl: Path) -> dict:
    with urllib.request.urlopen(urllib.request.Request(s["url"], headers=UA, method="HEAD"), timeout=120) as r:
        md5 = re.search(r"md5=([\w+/=]+)", ",".join(r.headers.get_all("x-goog-hash") or []))
    got = download(s["url"], dl / "egmd.zip", "md5:" + base64.b64decode(md5[1]).hex() if md5 else "")
    with zipfile.ZipFile(got) as z:
        words = z.read(next(n for n in z.namelist() if n.endswith("/LICENSE"))).decode("utf-8", "replace")
    flat = " ".join(words.split())
    if "Creative Commons Attribution 4.0" not in flat or re.search(r"NonCommercial|NoDerivatives|ShareAlike", flat):
        raise SystemExit("egmd: the bundled LICENSE is not plain CC BY 4.0; refused")
    clips: list = []
    extract(got, root, "egmd", clips)
    return {"licence": "CC-BY-4.0", "url": s["url"], "clips": clips}


def fetch_vcsl(s: dict, root: Path, dl: Path) -> dict:
    repo = root / "repo"
    git = ["git", "-C", str(repo)]
    if not (repo / ".git").exists():
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse", s["url"], str(repo)], check=True)
    subprocess.run(git + ["sparse-checkout", "set", *VCSL_DIRS], check=True)
    if "CC0 1.0 Universal" not in (repo / "LICENSE").read_text(errors="replace"):
        raise SystemExit("vcsl: LICENSE is not CC0; refused")
    clips = []
    for d in VCSL_DIRS:
        for p in sorted((repo / d).rglob("*.wav")):
            clips.append([p.relative_to(root).as_posix(), "percussion", Path(d).name])
    return {"licence": "CC0-1.0", "url": s["url"], "clips": clips}


def fetch_licence_safe(s: dict, root: Path, dl: Path) -> dict:
    """Only ``val_split()``'s tune tracks; the held-out tracks are in neither list and are never requested."""
    import licence_safe_fetch as F
    train, val = M.D.val_split()
    M.D.assert_no_heldout([e["id"] for e in train + val])
    net, clips, per, bad = F.Net(), [], {}, []
    for split, tracks in (("train", train), ("val", val)):
        for t in tracks:
            r = F.fetch_track(t, root, net)
            if r["missing"]:
                bad.append(f"{t['id']} ({len(r['missing'])} file(s))")
            for f in t["files"]:
                if f["path"] not in r["missing"]:
                    clips.append([f["path"], f["role"], t["id"]])
                    per[f["path"]] = {"licence": t["licence_id"], "url": t["source_page"], "author": t["author"],
                                      "split": split}
    if bad:
        raise SystemExit("licence-safe incomplete (run again): " + ", ".join(bad))
    return {"licence": "CC-BY-4.0", "url": s["url"], "clips": clips, "per_clip": per}


def fetch_one(s: dict, out: Path) -> dict:
    root, dl = out / s["id"], out / "_dl" / s["id"]
    root.mkdir(parents=True, exist_ok=True)
    if (root / "done.json").exists():
        return json.loads((root / "done.json").read_text())
    if s["kind"] == "zenodo":
        lic, page, archives = zenodo(s, dl)
        extra = {}
        if s["layout"] == "vocadito":
            for a in archives:
                with zipfile.ZipFile(a) as z:
                    text = z.read("vocadito_metadata.csv").decode()
                extra = {r["track_id"]: r["singer_id"] for r in csv.DictReader(io.StringIO(text))}
        clips: list = []
        for a in archives:                                  # one folder per archive, so names never collide
            found: list = []
            sub = a.name.split(".")[0]
            extract(a, root / sub, s["layout"], found, extra)
            clips += [[f"{sub}/{p}", c, g] for p, c, g in found]
        done = {"licence": lic, "url": page, "clips": clips}
    else:
        done = {"fsl": fetch_fsl, "hf": fetch_lem, "egmd": fetch_egmd, "vcsl": fetch_vcsl,
                "licence-safe": fetch_licence_safe}[s["kind"]](s, root, dl)
    if not done["clips"]:
        raise SystemExit(f"{s['id']}: no clips found; the archive layout is not the expected one")
    done["author"] = s["author"]
    (root / "done.json.part").write_text(json.dumps(done))
    (root / "done.json.part").rename(root / "done.json")
    shutil.rmtree(dl, ignore_errors=True)                   # the archives are not needed again
    return done


def write_manifest(out: Path, sources: list[dict]) -> list[dict]:
    """Every fetched source (not only ``--only``) goes into OUT/manifest.jsonl."""
    heldout, rows, dropped = M.D.heldout_ids(), [], 0
    for s in sources:
        f = out / s["id"] / "done.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text())
        for path, category, group in d["clips"]:
            per = d.get("per_clip", {}).get(path, {})
            row = {"path": f"{s['id']}/{path}", "category": category, "source": s["id"],
                   "licence": per.get("licence", d["licence"]), "url": per.get("url", d["url"]),
                   "author": per.get("author", d["author"]), "group": group,
                   "split": per.get("split") or split_of(s["id"], group)}
            try:
                M.check_row(row, heldout, row["path"])
            except SystemExit as e:
                print(f"dropped: {e}", file=sys.stderr)
                dropped += 1
                continue
            rows.append(row)
    (out / "manifest.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (out / "NOTICE.txt").write_text(M.attribution(rows), encoding="utf-8")
    print(f"{len(rows)} rows ({sum(r['split'] == 'val' for r in rows)} val), {dropped} dropped")
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["plan", "fetch", "manifest"])
    ap.add_argument("out", type=Path)
    ap.add_argument("--only", nargs="+")
    a = ap.parse_args(argv)
    sources = json.loads(SOURCES.read_text())["sources"]
    unknown = set(a.only or []) - {s["id"] for s in sources}
    if unknown:
        raise SystemExit(f"unknown source(s): {', '.join(sorted(unknown))}")
    chosen = [s for s in sources if not a.only or s["id"] in a.only]
    if a.cmd == "plan":
        for s in chosen:
            state = "done" if (a.out / s["id"] / "done.json").exists() else "to fetch"
            where = s.get("url") or s.get("repo") or f"zenodo.org/records/{s['record']}"
            print(f"{s['id']:18} {state:9} {str(s.get('gb', '?')):>6} GB  {where}")
        return 0
    failed = []
    if a.cmd == "fetch":
        for s in chosen:
            try:
                d = fetch_one(s, a.out)
                print(f"{s['id']}: {len(d['clips'])} clips", flush=True)
            except (Exception, SystemExit) as e:                # noqa: BLE001 -- the other sources go on
                failed.append(s["id"])
                print(f"{s['id']}: FAILED {type(e).__name__}: {e}", file=sys.stderr, flush=True)
    else:
        write_manifest(a.out, sources)
    if failed:
        print("failed: " + ", ".join(failed), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
