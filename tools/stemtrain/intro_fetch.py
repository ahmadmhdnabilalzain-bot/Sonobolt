"""Fetch the owner's songs from a share link and put them into the private intro-test release (DJAI-387).

usage: python tools/stemtrain/intro_fetch.py URL [URL ...] [--dry-run] [--release R] [--repo OWNER/NAME] [--max-gb 6]

Runs in the workflow .github/workflows/intro-inputs-fetch.yml (a GitHub-hosted runner, the workflow's own token); cloud sessions
cannot create releases and the owner is never asked for a GitHub step. The link may be:
- a Google Drive file or folder (``gdown``; a folder is limited by gdown to its first 50 files: share a zip, or run twice),
- Dropbox (``?dl=1`` is forced; also a Dropbox Transfer link dropbox.com/t/<id>: if ``dl=1`` answers with a web page instead of a zip, the
  download link inside the page is looked for, otherwise it fails with a clear message), OneDrive (a file or zip; the shares API turns the link into a direct download),
- a direct https link to an audio file or a zip.
WeTransfer links need a browser session and are refused with a clear message.
Only audio is kept (mp3, wav, flac, m4a, aac, ogg, aiff/aif), also from inside zips (an unsafe path in a zip is skipped). Everything else
is ignored. The files are numbered and uploaded by ``intro_inputs.upload`` (one asset ``NN-<sha12>.<ext>`` per song, ``intro-inputs.json``
last); nothing here names or numbers files itself. The log is public: it shows counts, numbers and durations, never a file name. Audio never goes in Git: the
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
DROPBOX_HOSTS = {"dropbox.com", "www.dropbox.com"}          # *.dropboxusercontent.com (temporary direct links) are plain direct links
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
    for i, p in enumerate(sorted(files, key=lambda x: x.name.lower()), 1):
        d = duration_s(p)
        total += d or 0
        print(f"  file {i}  {'%d:%02d' % divmod(int(d), 60) if d else 'duration unknown'}")
    print(f"total duration: {int(total // 60)} min {int(total % 60)} s")


MAX_LINKS = 200

def split_links(text) -> list[str]:
    """The links of the `url` input: one or many https links separated by whitespace or newlines (a list is taken as is). Order kept,
    repeats dropped. A link that is not https is refused by number, never by its text."""
    parts = text.split() if isinstance(text, str) else [str(t).strip() for t in text]
    links = list(dict.fromkeys(p for p in parts if p))
    if not links:
        raise SystemExit("no link given")
    if len(links) > MAX_LINKS:
        raise SystemExit(f"{len(links)} links; at most {MAX_LINKS} in one run")
    for i, u in enumerate(links, 1):
        try:
            kind_of(u)
        except SystemExit:
            raise SystemExit(f"link {i} of {len(links)} is not an https URL") from None
    return links


def scrub(text: str) -> str:
    """A message without any URL in it (tool errors can quote the link)."""
    import re
    return re.sub(r"https?://\S+", "<link>", str(text))


def mask_links(links: list[str]) -> None:
    """Tell GitHub Actions to hide each link in every later log line (single-use temp links are secrets). The command line itself is not shown."""
    for u in links:
        print(f"::add-mask::{u}", flush=True)


def links_from_event(path: str) -> str:
    """The `url` input read from the workflow event file, so the links never appear in the step's env: block or script text."""
    with open(path, encoding="utf-8") as f:
        return str(((json.load(f).get("inputs") or {}).get("url")) or "")


def fetch_and_upload(links, release: str = II.RELEASE, repo: str | None = None, dry_run: bool = False, max_gb: float = 6.0,
                     downloader=download, runner=subprocess.run) -> dict:
    """Every link in order into one staging folder, one upload at the end (numbering and the index in one pass). A link that fails or has no
    audio is skipped and named by its number and host; the run fails only when no link gave any audio. URLs are never printed."""
    links = split_links(links)
    n = len(links)
    work = Path(tempfile.mkdtemp(prefix="intro-fetch-"))
    try:
        stage = work / "audio"
        ignored: list = []
        files: list[Path] = []
        failed: list[str] = []
        for i, url in enumerate(links, 1):
            kind = kind_of(url)
            label = f"link {i}/{n} ({host_of(url)}, {kind})"
            raw = work / f"raw{i}"
            try:
                downloader(url, raw, kind, max_gb)
                got = collect(raw, stage, ignored=ignored)
                if not got:
                    raise SystemExit("no audio files in it")
                files += got
                print(f"{label}: {len(got)} audio file(s)", flush=True)
            except (SystemExit, OSError) as e:
                failed.append(str(i))
                print(f"::warning::{label}: skipped: {scrub(e)[:300]}", flush=True)
            finally:
                shutil.rmtree(raw, ignore_errors=True)          # the downloaded originals are not needed once the audio is staged
        if not files:
            raise SystemExit(f"nothing succeeded: none of the {n} link(s) gave audio ({', '.join(AUDIO_EXT)})")
        print(f"links ok: {n - len(failed)} of {n}" + (f"; skipped: {', '.join(failed)}" if failed else ""))
        report(files, ignored)
        return II.upload(stage, release, repo, dry_run, run=runner)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("url", nargs="*", help="one or many https links (whitespace separated)")
    ap.add_argument("--from-event", metavar="PATH", help="read the links from the workflow event file (inputs.url) instead of the command line")
    ap.add_argument("--release", default=II.RELEASE)
    ap.add_argument("--repo", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max-gb", type=float, default=6.0)
    ap.add_argument("--mask", action="store_true", help="print ::add-mask:: for every link first (GitHub Actions)")
    a = ap.parse_args(argv)
    links = split_links(links_from_event(a.from_event) if a.from_event else " ".join(a.url))
    if a.mask or a.from_event:
        mask_links(links)
    fetch_and_upload(links, a.release, a.repo, a.dry_run, a.max_gb)
    return 0


if __name__ == "__main__":
    sys.exit(main())
