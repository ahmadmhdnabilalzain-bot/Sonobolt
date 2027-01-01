"""The producer's recorded sounds on disk: which files, from where, under which licence, and that they are those files.

    python -m djai.lean.producer.packs list                 # every pack: licence, size, how much of it is here
    python -m djai.lean.producer.packs fetch                # the usual packs (CORE_PACKS): downloads what is missing
    python -m djai.lean.producer.packs fetch  all | PACK ... # every pack, or the named ones; other bytes are refused
    python -m djai.lean.producer.packs verify [PACK ...]    # reads every file again and compares its SHA-256
    python -m djai.lean.producer.packs pin    MANIFEST      # writer's tool: fills in the SHA-256 and size of new files

A pack is one manifest ``pack_<name>.json`` beside this module (found by its name, so a builder adds packs by adding files)::

    {"pack": "vcsl",
     "title": "Versilian Community Sample Library",
     "page": "https://github.com/sgossner/VCSL",
     "base": "https://raw.githubusercontent.com/sgossner/VCSL/<commit>/",      # pinned: a commit, never a branch
     "license": "CC0-1.0",
     "license_url": "https://github.com/sgossner/VCSL/blob/<commit>/LICENSE",
     "evidence": "This collection is under a Creative Commons 0 license.",    # the maker's own words
     "credit": "",                                                            # required for CC-BY
     "files": {"kick/one.wav": {"from": "Bass/one.wav", "sha256": "...", "bytes": 1234}}}

``from`` may name a file inside an archive, as ``vol-1/pack.zip!Kicks/Kick.wav``: the archive is fetched once and that
member is taken out; the hash and size are the member's, so the archive may be repacked but its sounds may not change.
``pack.zip!Instruments/x.fmsi!note.wav`` goes one step further: one recording out of a Fantasia instrument file. Of an
archive over ``BIG`` bytes only the members asked for are fetched, by HTTP ranges.

A file may carry ``license``, ``license_url``, ``evidence`` and ``credit`` of its own where a pack mixes them (recordings
of many people). A fetch that is broken off goes on where it stood: a file that is here and right is not asked for again (an
archive is asked for again while any file of it is missing). Audio lives outside Git (DJAI-037) in the folder ``DJAI_PRODUCER_SOUNDS``, by default
``~/.cache/djai/producer_sounds``, as ``<folder>/<pack>/<file>``. Only ``fetch`` and ``pin`` open the network.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import struct
import threading
import time
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Callable, Iterable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from ..filehash import sha256_file

ENV = "DJAI_PRODUCER_SOUNDS"
MANIFESTS = Path(__file__).parent
ALLOWED = ("CC0-1.0", "PUBLIC-DOMAIN", "CC-BY-3.0", "CC-BY-4.0")     # usable inside a paid, automatic service
# the least a machine that remixes Arabic pop needs, about 340 MB: piano, strings and violin, flute and oboe, zither, nylon guitar, bass
CORE_PACKS = ("inst_upright", "inst_strings", "inst_winds", "inst_tranh", "inst_classical", "inst_meatbass",
              "inst_qanun", "inst_sitar", "inst_bamboo", "inst_balafon")


BIG, AHEAD = 64 << 20, 4 << 20      # an archive over BIG is read by ranges, AHEAD bytes or more at a time


class Offline(ValueError):
    """Nothing answered: there is no network, or the host does not reply."""


@dataclass(frozen=True)
class File:
    name: str                   # where it lies inside the pack's folder
    url: str
    sha256: str
    bytes: int
    license: str
    license_url: str
    evidence: str
    credit: str


@dataclass(frozen=True)
class Pack:
    name: str
    title: str
    page: str
    license: str
    files: dict[str, File]

    def path(self, file: str, folder: str | Path | None = None) -> Path:
        return root(folder) / self.name / self.files[file].name

    def here(self, file: str, folder: str | Path | None = None) -> bool:
        """The file is there with the recorded size (``verify`` compares the bytes)."""
        try:
            return self.path(file, folder).stat().st_size == self.files[file].bytes
        except (OSError, KeyError):
            return False


def root(folder: str | Path | None = None) -> Path:
    return Path(folder or os.environ.get(ENV) or Path.home() / ".cache" / "djai" / "producer_sounds")


def _inside(name: str) -> str:
    p = Path(name)
    if p.is_absolute() or ".." in p.parts or not name:
        raise ValueError(f"{name!r} does not stay inside the pack's folder")
    return name


def read_pack(manifest: str | Path) -> Pack:
    """One manifest, checked: a licence we may use, its proof, a credit where it is owed, every file pinned."""
    d = json.loads(Path(manifest).read_text(encoding="utf-8"))
    name, files = d["pack"], {}
    for file, f in d["files"].items():
        get = lambda key: f.get(key, d.get(key, ""))
        lic, said = get("license"), f"pack {name}, {file}"
        if lic not in ALLOWED:
            raise ValueError(f"{said}: licence {lic!r} is not one of {', '.join(ALLOWED)}")
        if not get("evidence") or not str(get("license_url")).startswith("https://"):
            raise ValueError(f"{said}: needs the licence's address and the maker's own words")
        if lic.startswith("CC-BY") and not get("credit"):
            raise ValueError(f"{said}: {lic} needs its credit line")
        if len(f.get("sha256", "")) != 64 or not f.get("bytes"):
            raise ValueError(f"{said}: not pinned (run: packs pin {Path(manifest).name})")
        url = _url(d["base"], f["from"])
        if not url.startswith("https://"):
            raise ValueError(f"{said}: {url} is not https")
        files[_inside(file)] = File(file, url, f["sha256"], int(f["bytes"]), lic, get("license_url"), get("evidence"), get("credit"))
    return Pack(name, d.get("title", name), d.get("page", ""), d.get("license", ""), files)


@lru_cache(maxsize=1)
def packs() -> dict[str, Pack]:
    """Every pack beside this module, by name."""
    out: dict[str, Pack] = {}
    for manifest in sorted(MANIFESTS.glob("pack_*.json")):
        pack = read_pack(manifest)
        if pack.name in out:
            raise ValueError(f"the pack {pack.name} is declared twice")
        out[pack.name] = pack
    return out


def _url(base: str, source: str) -> str:
    """``base + source``, quoted; the member of an archive stays behind a ``!`` (``_take``)."""
    archive, _, member = source.partition("!")
    return base + urllib.parse.quote(archive) + (f"!{member}" if member else "")


def _fmsi(data: bytes, name: str) -> bytes:
    """One recording of a Fantasia instrument file as a WAV. In ``FMSINST1`` each is its frame count, its name, then float32
    at 44.1 kHz, the whole left side and after it the whole right. The header is written here, so the same recording is
    always the same bytes; where the two sides are one, the WAV is mono."""
    if not data.startswith(b"FMSINST1"):
        raise ValueError("not a Fantasia instrument file")
    at = data.find(name.encode())
    frames = int.from_bytes(data[at - 4:at], "little") if at >= 4 else 0
    start = at + len(name.encode())
    if at < 4 or not 0 < frames <= (len(data) - start) // 8:
        raise KeyError(name)
    left, right = data[start:start + frames * 4], data[start + frames * 4:start + frames * 8]
    sides = 1 if left == right else 2
    body = left if sides == 1 else np.stack([np.frombuffer(left, "<f4"), np.frombuffer(right, "<f4")], axis=1).tobytes()
    return struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + len(body), b"WAVE", b"fmt ", 16, 3, sides, 44100, 176400 * sides,
                       4 * sides, 32, b"data", len(body)) + body


class _Remote(io.RawIOBase):
    """A file on a server as ``zipfile`` reads it: by ranges, each at least ``AHEAD`` bytes."""

    def __init__(self, url: str, size: int):
        self.url, self.size, self.at, self.start, self.held = url, size, 0, 0, b""

    def seekable(self) -> bool:
        return True

    def readable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.at

    def seek(self, offset: int, whence: int = 0) -> int:
        self.at = offset + (0 if whence == 0 else self.at if whence == 1 else self.size)
        return self.at

    def read(self, n: int = -1) -> bytes:
        n = self.size - self.at if n < 0 else max(min(n, self.size - self.at), 0)
        if not n:
            return b""
        if not (self.start <= self.at and self.at + n <= self.start + len(self.held)):
            self.start, self.held = self.at, _download(self.url, (self.at, min(self.at + max(n, AHEAD), self.size) - 1))
        out = self.held[self.at - self.start:self.at - self.start + n]
        if len(out) != n:
            raise ValueError(f"{self.url}: the server sent less than was asked for")
        self.at += n
        return out


def _size(url: str) -> int | None:
    """The bytes of a file whose server hands out ranges; None when it does not."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "sound-fetch", "Range": "bytes=0-0"}), timeout=120) as r:
            total = r.headers.get("Content-Range", "").rpartition("/")[2]
            return int(total) if r.status == 206 and total.isdigit() else None
    except OSError:
        return None                               # the whole download will say what is wrong


def _taker(download: Callable[[str], bytes]) -> Callable[[str], bytes]:
    """``download`` that also takes one member out of a ZIP (``url!member``). An archive is opened once: by ranges when it is
    big and the server gives them, else downloaded whole."""
    archives: dict[str, Future] = {}
    inners: dict[tuple[str, str], Future] = {}     # instrument files, from each of which many recordings are taken
    lock = threading.Lock()

    def once(table: dict, key, make):
        with lock:
            first = key not in table
            got = table.setdefault(key, Future())
        if first:
            try:
                got.set_result(make())
            except BaseException as exc:
                got.set_exception(exc)
        return got.result()

    def opened(archive: str) -> zipfile.ZipFile:
        size = _size(archive) if download is _download else None
        return zipfile.ZipFile(_Remote(archive, size) if size and size > BIG else io.BytesIO(download(archive)))

    def take(url: str) -> bytes:
        archive, _, member = url.partition("!")
        if not member:
            return download(url)
        inner, _, zone = member.partition("!")
        try:
            z = once(archives, archive, lambda: opened(archive))
            if not zone:
                return z.read(inner)
            return _fmsi(once(inners, (archive, inner), lambda: z.read(inner)), zone)
        except (KeyError, zipfile.BadZipFile) as exc:
            raise ValueError(f"{archive}: no member {member!r} could be read") from exc

    return take


def _named(names: Iterable[str] | None) -> list[Pack]:
    every = packs()
    if unknown := [n for n in names or () if n not in every]:
        raise ValueError(f"no pack {', '.join(unknown)}: there are {', '.join(every) or 'none'}")
    return [every[n] for n in names] if names else list(every.values())


def _download(url: str, span: tuple[int, int] | None = None) -> bytes:
    """The whole file, or its bytes ``span`` (first and last, both kept)."""
    headers = {"User-Agent": "sound-fetch"} | ({"Range": f"bytes={span[0]}-{span[1]}"} if span else {})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120) as r:
                return r.read()
        except OSError as exc:
            code = getattr(exc, "code", None)            # an HTTP answer has one, a dead line has none
            if attempt == 3 or code in (401, 403, 404):
                raise (ValueError if code else Offline)(f"{url}: {exc}") from exc
            time.sleep(2 ** attempt)
    raise AssertionError


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f"{path.name}.{os.getpid()}-{threading.get_ident()}.part")   # two renders may fetch it
    part.write_bytes(data)
    part.replace(path)


def credits(names: Iterable[str] | None = None) -> str:
    """The licence and credit record of the packs, as text."""
    out = []
    for pack in _named(names):
        seen = {}
        for f in pack.files.values():
            seen.setdefault((f.license, f.credit, f.license_url, f.evidence), []).append(f.name)
        out.append(f"{pack.name}: {pack.title} <{pack.page}>")
        for (lic, credit, url, words), files in seen.items():
            out.append(f"  {len(files)} files, {lic}: \"{words}\" ({url})" + (f"\n  credit: {credit}" if credit else ""))
    return "\n".join(out) + "\n"


BY_NEED = "fetch-by-need"           # a file of this name in the sounds folder: the set-up's standing choice


def on_demand() -> bool:
    """Instruments are not fetched in advance; whoever plays one fetches it. ``DJAI_PRODUCER_FETCH=need`` (any other value:
    no), and where it is not set, what the set-up wrote in the sounds folder."""
    if said := os.environ.get("DJAI_PRODUCER_FETCH", "").strip():
        return said == "need"
    return (root() / BY_NEED).is_file()


def need(files: Iterable[tuple[str, str]]) -> int:
    """Fetches those of ``(pack, file)`` that are not there. A failure names the pack; nothing else is played instead."""
    missing: dict[str, list] = {}
    for pack, file in files:
        if not packs()[pack].path(file).is_file():
            missing.setdefault(pack, []).append((pack, file))
    came = 0
    for name, wanted in sorted(missing.items()):
        try:
            came += fetch(only=wanted)
        except (ValueError, OSError) as exc:
            raise (Offline if isinstance(exc, Offline) else ValueError)(f"cannot fetch the sound pack {name}: {exc}") from exc
    return came


def fetch(names: Iterable[str] | None = None, *, folder: str | Path | None = None, jobs: int = 8,
          download: Callable[[str], bytes] = _download, only: Iterable[tuple[str, str]] | None = None) -> int:
    """Downloads every file that is not there; bytes that are not the recorded ones are refused. Returns how many came.
    ``only``: just these ``(pack, file)``."""
    todo = []
    wanted = None if only is None else set(only)
    if wanted is not None:
        names = sorted({pack for pack, _ in wanted})
        if not names:
            return 0
    chosen = _named(names)
    for pack in chosen:
        for name, f in pack.files.items():
            if wanted is not None and (pack.name, name) not in wanted:
                continue
            path = pack.path(name, folder)
            if not (path.is_file() and path.stat().st_size == f.bytes and sha256_file(path) == f.sha256):
                todo.append((pack, f, path))

    take = _taker(download)
    dead: list[str] = []
    gone = threading.Event()

    def one(item) -> None:
        pack, f, path = item
        if gone.is_set():
            return
        try:
            data = take(f.url)
        except Offline as exc:                  # no use asking for the rest
            dead.append(str(exc))
            gone.set()
            return
        if hashlib.sha256(data).hexdigest() != f.sha256:
            raise ValueError(f"{pack.name}, {f.name}: the downloaded file is not the one that was recorded")
        _write(path, data)

    with ThreadPoolExecutor(max(jobs, 1)) as pool:
        list(pool.map(one, todo))
    if gone.is_set():
        left = sum(not path.is_file() for _, _, path in todo)
        raise Offline(f"no network: {left} of {len(todo)} files are still to come. What has come is kept; run the same command "
                      f"again when there is a line. ({dead[0]})")
    for pack in chosen:
        _write(root(folder) / pack.name / "CREDITS.txt", credits([pack.name]).encode())
    return len(todo)


def verify(names: Iterable[str] | None = None, *, folder: str | Path | None = None) -> list[str]:
    """Missing and changed files; [] when all is well."""
    out = []
    for pack in _named(names):
        for name, f in pack.files.items():
            path = pack.path(name, folder)
            if not path.is_file():
                out.append(f"{pack.name}: {name} is missing")
            elif sha256_file(path) != f.sha256:
                out.append(f"{pack.name}: {name} is not the recorded file")
    return out


def pin(manifest: str | Path, *, jobs: int = 8, download: Callable[[str], bytes] = _download, folder: str | Path | None = None) -> int:
    """For whoever writes a manifest: downloads the files that have no hash yet, records SHA-256 and size, and keeps them."""
    path = Path(manifest)
    d = json.loads(path.read_text(encoding="utf-8"))
    todo = [(file, f) for file, f in d["files"].items() if not f.get("sha256")]
    take = _taker(download)

    def one(item) -> None:
        file, f = item
        data = take(_url(d["base"], f["from"]))
        if data.startswith(b"version https://git-lfs"):
            raise ValueError(f"{f['from']}: a Git LFS pointer, not the file (use the media host in \"base\")")
        f["sha256"], f["bytes"] = hashlib.sha256(data).hexdigest(), len(data)
        _write(root(folder) / d["pack"] / _inside(file), data)

    with ThreadPoolExecutor(max(jobs, 1)) as pool:
        list(pool.map(one, todo))
    head = json.dumps({k: v for k, v in d.items() if k != "files"}, ensure_ascii=False, indent=1)[:-2]
    rows = ",\n".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in d["files"].items())
    path.write_text(f'{head},\n "files": {{\n{rows}\n }}\n}}\n', encoding="utf-8")
    return len(todo)


def main(argv=None) -> int:
    import argparse
    import sys

    ap = argparse.ArgumentParser(prog="python -m djai.lean.producer.packs")
    sub = ap.add_subparsers(dest="do", required=True)
    for do in ("fetch", "verify", "list"):
        sub.add_parser(do).add_argument("pack", nargs="*")
    sub.add_parser("pin").add_argument("manifest")
    a = ap.parse_args(argv)
    try:
        if a.do == "pin":
            sys.stdout.write(f"{pin(a.manifest)} files pinned\n")
        elif a.do == "fetch":
            usual = not a.pack or a.pack == ["core"]
            sys.stdout.write(f"{fetch(list(CORE_PACKS) if usual else None if a.pack == ['all'] else a.pack)} files fetched into {root()}\n")
        elif a.do == "verify":
            wrong = verify(a.pack)
            sys.stdout.write("\n".join(wrong or ["ok"]) + "\n")
            return 1 if wrong else 0
        else:
            for p in _named(a.pack):
                here = sum(p.here(f) for f in p.files)
                sys.stdout.write(f"{p.name}: {p.license}, {here}/{len(p.files)} files here, "
                                 f"{sum(f.bytes for f in p.files.values()) / 1e6:.1f} MB  {p.page}\n")
            sys.stdout.write(f"folder: {root()}\n")
    except Offline as exc:
        sys.stderr.write(f"packs: {exc}\n")
        return 1
    except ValueError as exc:
        ap.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
