"""Fetch the owner's songs from a share link and put them into the private intro-test release (DJAI-387).

usage: python tools/stemtrain/intro_fetch.py URL [--dry-run] [--release R] [--repo OWNER/NAME] [--max-gb 6]

Runs in the workflow .github/workflows/intro-inputs-fetch.yml (a GitHub-hosted runner, the workflow's own token); cloud sessions
cannot create releases and the owner is never asked for a GitHub step. The link may be:
- a Google Drive file or folder (``gdown``; a folder is limited by gdown to its first 50 files: share a zip, or run twice),
- Dropbox (``?dl=1`` is forced; also a Dropbox Transfer link dropbox.com/t/<id>: if ``dl=1`` answers with a web page instead of a zip, the
  download link inside the page is looked for, otherwise it fails with a clear message), OneDrive (a file or zip; the shares API turns the link into a direct download),
- a direct https link to an audio file or a zip.
WeTransfer links need a browser session and are refused with a clear message.
Only audio is kept (mp3, wav, flac, m4a, aac, ogg, aiff/aif), also from inside zips (an unsafe path in a zip is skipped). Everything else
is ignored. The files are numbered and uploaded by ``intro_inputs.upload`` (one asset ``NN-<sha12>.<ext>`` per song, ``intro-inputs.json``
last); nothing here names or numbers files itself. The log shows counts, names and durations only. Audio never goes in Git: the
download and the staging folder live outside the repository (a runner temp folder).
"""
from __future__ import annotations

import argparse
import base64
import ipaddress
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import urllib.parse
import zipfile
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import intro_inputs as II  # noqa: E402

AUDIO_EXT = II.AUDIO_EXT
DRIVE_HOSTS = {"drive.google.com", "docs.google.com"}
DROPBOX_HOSTS = {"dropbox.com", "www.dropbox.com", "dl.dropboxusercontent.com"}
ONEDRIVE_HOSTS = {"1drv.ms", "onedrive.live.com", "onedrive.com", "www.onedrive.com"}
WETRANSFER_HOSTS = {"wetransfer.com", "we.tl", "www.wetransfer.com"}
GDOWN_FOLDER_CAP = 50
MAX_ZIP_DEPTH = 2


def host_of(url: str) -> str:
    return (urllib.parse.urlsplit(url).hostname or "").lower()


def kind_of(url: str) -> str:
    """gdrive-file | gdrive-folder | dropbox | dropbox-transfer (dropbox.com/t/<id>) | onedrive | wetransfer | direct. Only https links are taken."""
    url = (url or "").strip()
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise SystemExit("the link must be an https URL (a share link or a direct download link)")
    host = host_of(url)
    if host in DRIVE_HOSTS:
        return "gdrive-folder" if "/folders/" in parts.path or parts.path.rstrip("/").endswith("/folders") else "gdrive-file"
    if host in DROPBOX_HOSTS:
        return "dropbox-transfer" if parts.path.startswith("/t/") else "dropbox"
    if host in ONEDRIVE_HOSTS or host.endswith(".sharepoint.com"):
        return "onedrive"
    if host in WETRANSFER_HOSTS:
        return "wetransfer"
    return "direct"


def dropbox_direct(url: str) -> str:
    """The same Dropbox link with dl=1 (the file itself, a folder as a zip)."""
    parts = urllib.parse.urlsplit(url)
    q = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True) if k not in ("dl", "raw")]
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(q + [("dl", "1")])))


def onedrive_direct(url: str) -> str:
    """OneDrive's shares API: 'u!' + url-safe base64 of the share link, /root/content (a file; a folder link is not supported)."""
    enc = base64.urlsafe_b64encode(url.encode()).decode().rstrip("=")
    return f"https://api.onedrive.com/v1.0/shares/u!{enc}/root/content"


def refuse_private_host(url: str, resolve=socket.getaddrinfo) -> None:
    """A direct link must not point into the runner's own network (loopback, private, link-local, metadata endpoints)."""
    host = host_of(url)
    try:
        infos = resolve(host, 443, proto=socket.IPPROTO_TCP)
    except OSError as e:
        raise SystemExit(f"cannot resolve {host}: {e}") from None
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            raise SystemExit(f"{host} resolves to a non-public address; refused")


def run(cmd: list[str], runner=subprocess.run) -> None:
    r = runner(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        tail = " | ".join((r.stderr or r.stdout or "").strip().splitlines()[-3:])[:300]
        raise SystemExit(f"{cmd[0]} failed ({r.returncode}): {tail}")


DROPBOX_DOWNLOAD_HOST_SUFFIXES = ("dropbox.com", "dropboxusercontent.com")
MAX_PAGE_BYTES = 4 << 20


def looks_like_html(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            head = f.read(2048).lstrip().lower()
    except OSError:
        return False
    return head.startswith((b"<!doctype html", b"<html", b"<head", b"<?xml")) or b"<html" in head[:512]


def find_download_urls(html: str) -> list[str]:
    """Dropbox download links inside a Transfer page, best first: https links on a Dropbox host that say dl=1, 'download' or 'zip'."""
    import re
    text = html.replace("\\/", "/").replace("\\u0026", "&").replace("&amp;", "&").replace("\\u003d", "=")
    out: list[str] = []
    for m in re.finditer(r"https://[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]+", text):
        u = m.group(0).rstrip(".,;)'\"")
        host = host_of(u)
        if not host.endswith(DROPBOX_DOWNLOAD_HOST_SUFFIXES):
            continue
        low = u.lower()
        if "dl=1" in low or "download" in low or "/zip" in low or "zip_download" in low:
            if u not in out:
                out.append(u)
    out.sort(key=lambda u: (0 if "dl=1" in u.lower() else 1, len(u)))
    return out


def audio_or_zip_files(dest: Path) -> list[Path]:
    return [p for p in dest.rglob("*") if p.is_file() and p.suffix.lower() in AUDIO_EXT + (".zip",) and not looks_like_html(p)]


def fetch_dropbox(url: str, dest: Path, max_gb: float, runner=subprocess.run) -> None:
    """Dropbox shared links and Transfer links: dl=1 first. A page (HTML) instead of the files: look for the download link inside it."""
    def curl(target: str) -> None:
        run(["curl", "-fL", "--proto", "=https", "--proto-redir", "=https", "--max-filesize", str(int(max_gb * (1 << 30))), "--retry", "3",
             "-sS", "-OJ", "--output-dir", str(dest), target], runner)

    curl(dropbox_direct(url))
    pages = [p for p in dest.rglob("*") if p.is_file() and looks_like_html(p)]
    if not pages:
        if any(p.is_file() for p in dest.rglob("*")):
            return
        raise SystemExit("the Dropbox link gave no file")
    tried: list[str] = []
    for page in pages:
        if page.stat().st_size > MAX_PAGE_BYTES:
            continue
        candidates = find_download_urls(page.read_text(encoding="utf-8", errors="replace"))
        page.unlink()
        for cand in candidates[:5]:
            tried.append(cand)
            try:
                curl(cand)
            except SystemExit:
                continue
            if audio_or_zip_files(dest):
                return
            for p in [p for p in dest.rglob("*") if p.is_file() and looks_like_html(p)]:
                p.unlink()
    raise SystemExit("the Dropbox link answered with a web page and no download link was found in it"
                     + (f" ({len(tried)} candidate link(s) did not give files)" if tried else "")
                     + ": please send a Dropbox shared link (dropbox.com/scl/... or /s/...), a Google Drive link, or a direct link to a zip")


def download(url: str, dest: Path, kind: str, max_gb: float = 6.0, runner=subprocess.run, resolve=socket.getaddrinfo) -> None:
    """Fetch the link into dest. gdown for Drive, curl (https only, size-capped, server file name) for the rest."""
    dest.mkdir(parents=True, exist_ok=True)
    if kind == "wetransfer":
        raise SystemExit("WeTransfer links need a browser session and cannot be fetched by a workflow: please send a Google Drive, "
                         "Dropbox or OneDrive link, or a direct link to a zip")
    if kind == "gdrive-folder":
        run(["gdown", "--folder", "--remaining-ok", url, "-O", str(dest)], runner)
        if len([p for p in dest.rglob("*") if p.is_file()]) >= GDOWN_FOLDER_CAP:
            print(f"warning: Google Drive folders give at most {GDOWN_FOLDER_CAP} files here; share a zip, or split the folder and run again "
                  "(songs already uploaded keep their numbers)")
        return
    if kind == "gdrive-file":
        run(["gdown", "--fuzzy", url, "-O", str(dest) + "/"], runner)
        return
    if kind in ("dropbox", "dropbox-transfer"):
        fetch_dropbox(url, dest, max_gb, runner)
        return
    target = {"onedrive": onedrive_direct}.get(kind, lambda u: u)(url)
    if kind == "direct":
        refuse_private_host(target, resolve)
    run(["curl", "-fL", "--proto", "=https", "--proto-redir", "=https", "--max-filesize", str(int(max_gb * (1 << 30))), "--retry", "3",
         "-sS", "-OJ", "--output-dir", str(dest), target], runner)


def safe_member(name: str) -> bool:
    """A zip member path that stays inside the folder: not absolute, no '..', also when written with backslashes."""
    p = PurePosixPath(name.replace("\\", "/"))
    return bool(p.name) and not p.is_absolute() and ".." not in p.parts and ":" not in (p.parts[0] if p.parts else "")


def unique(stage: Path, name: str) -> Path:
    p = stage / Path(name).name
    n = 2
    while p.exists():
        p = stage / f"{Path(name).stem}-{n}{Path(name).suffix}"
        n += 1
    return p


def collect(src: Path, stage: Path, depth: int = 0, ignored: list | None = None) -> list[Path]:
    """Audio files under src (zips opened, at most MAX_ZIP_DEPTH deep) copied flat into stage. Everything else is counted as ignored."""
    stage.mkdir(parents=True, exist_ok=True)
    ignored = [] if ignored is None else ignored
    out: list[Path] = []
    for f in sorted(p for p in src.rglob("*") if p.is_file()):
        suffix = f.suffix.lower()
        if suffix in AUDIO_EXT:
            if f.name.startswith("._") or "__MACOSX" in f.parts:          # macOS zip resource forks are not audio
                ignored.append(f.name)
                continue
            dst = unique(stage, f.name)
            shutil.copy2(f, dst)
            out.append(dst)
        elif suffix == ".zip" and depth < MAX_ZIP_DEPTH:
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    with zipfile.ZipFile(f) as zf:
                        for i, m in enumerate(zf.infolist()):
                            if m.is_dir():
                                continue
                            if not safe_member(m.filename) or Path(m.filename).suffix.lower() not in AUDIO_EXT + (".zip",):
                                ignored.append(Path(m.filename).name)
                                continue
                            folder = Path(tmp) / str(i)                 # one folder per member: equal names inside the zip cannot clash
                            folder.mkdir()
                            with zf.open(m) as s, open(folder / Path(m.filename).name, "wb") as d:
                                shutil.copyfileobj(s, d)
                except zipfile.BadZipFile:
                    ignored.append(f.name)
                    continue
                out += collect(Path(tmp), stage, depth + 1, ignored)
        else:
            ignored.append(f.name)
    return out


def duration_s(path: Path, runner=subprocess.run) -> float | None:
    try:
        r = runner(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)], capture_output=True, text=True, timeout=60)
        return float(json.loads(r.stdout)["format"]["duration"]) if r.returncode == 0 else None
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        return None


def report(files: list[Path], ignored: list) -> None:
    print(f"audio files kept: {len(files)}; other files ignored: {len(ignored)}")
    total = 0.0
    for p in sorted(files, key=lambda x: x.name.lower()):
        d = duration_s(p)
        total += d or 0
        print(f"  {p.name}  {'%d:%02d' % divmod(int(d), 60) if d else 'duration unknown'}")
    print(f"total duration: {int(total // 60)} min {int(total % 60)} s")


def fetch_and_upload(url: str, release: str = II.RELEASE, repo: str | None = None, dry_run: bool = False, max_gb: float = 6.0,
                     downloader=download, runner=subprocess.run) -> dict:
    kind = kind_of(url)
    print(f"link kind: {kind}")
    work = Path(tempfile.mkdtemp(prefix="intro-fetch-"))
    try:
        raw, stage = work / "raw", work / "audio"
        downloader(url, raw, kind, max_gb)
        ignored: list = []
        files = collect(raw, stage, ignored=ignored)
        if not files:
            raise SystemExit(f"no audio files ({', '.join(AUDIO_EXT)}) in that link; {len(ignored)} other file(s) ignored")
        report(files, ignored)
        shutil.rmtree(raw, ignore_errors=True)          # the downloaded originals are not needed once the audio is staged
        return II.upload(stage, release, repo, dry_run, run=runner)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("url")
    ap.add_argument("--release", default=II.RELEASE)
    ap.add_argument("--repo", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max-gb", type=float, default=6.0)
    a = ap.parse_args(argv)
    fetch_and_upload(a.url, a.release, a.repo, a.dry_run, a.max_gb)
    return 0


if __name__ == "__main__":
    sys.exit(main())
