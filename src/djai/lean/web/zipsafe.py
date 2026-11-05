"""Safe reading of an uploaded zip (OWASP file upload and zip-bomb guidance).

Nothing here trusts the archive: a member's path is only ever used to read its base name
(the caller writes under a sanitized name it chooses), declared sizes are checked before any
byte is written and the real bytes are counted while they are written. Rejected outright:
paths that climb or are absolute, links, encrypted members, nested archives, too many entries,
members or totals over the job's limits, and compression ratios no audio file has. Ignored:
``__MACOSX``, hidden files and anything that is not an allowed audio type (a cover image, say).
The caller then checks each file's content, as this module only knows names and sizes.
"""
from __future__ import annotations

import hashlib
import os
import re
import stat
import zipfile
from pathlib import Path

MAX_ENTRIES = 2000          # directories and ignored files count: this bounds the reading itself
MAX_DIRECTORY = 16 * 1024 * 1024          # bytes of file list: far above MAX_ENTRIES long names, and all read into RAM
MAX_RATIO = 20              # uncompressed / compressed; music barely compresses, silence-heavy WAV about 5
CHUNK = 1 << 20
JUNK = {"thumbs.db", "desktop.ini"}
ARCHIVES = {".zip", ".zipx", ".rar", ".7z", ".tar", ".gz", ".tgz", ".bz2", ".tbz2", ".xz", ".txz", ".zst",
            ".lz", ".lzma", ".cab", ".iso", ".jar", ".apk", ".dmg", ".ar", ".arj", ".z"}
ZIP_ERRORS = (zipfile.BadZipFile, zipfile.LargeZipFile, NotImplementedError, RuntimeError, EOFError, OSError,
              ValueError)


class ZipRejected(ValueError):
    """The message is shown to the customer."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def check_directory(fileobj) -> None:
    """Read the size of the file list from the archive's tail: opening the archive would load it all into memory."""
    fileobj.seek(0, 2)
    size = fileobj.tell()
    tail_at = max(0, size - 65557)
    fileobj.seek(tail_at)
    tail = fileobj.read()
    end = tail.rfind(b"PK")
    if end < 0 or end + 22 > len(tail):
        return          # not a zip: the open that follows reports it
    entries = int.from_bytes(tail[end + 10:end + 12], "little")
    directory = int.from_bytes(tail[end + 12:end + 16], "little")
    if tail[end - 20:end - 16] == b"PK":          # Zip64: these figures are the ones zipfile believes
        fileobj.seek(int.from_bytes(tail[end - 12:end - 4], "little"))
        record = fileobj.read(56)
        entries = int.from_bytes(record[32:40], "little")
        directory = int.from_bytes(record[40:48], "little")
    if entries > MAX_ENTRIES or directory > MAX_DIRECTORY:
        raise ZipRejected("That zip holds too many files.", 413)


def member_name(info: zipfile.ZipInfo) -> str:
    """The name as written. Many tools store UTF-8 without setting the flag, so Python reads it as CP437."""
    name = info.filename
    if not info.flag_bits & 0x800:
        try:
            name = name.encode("cp437").decode("utf-8")
        except UnicodeError:
            pass
    return name.replace("\\", "/")


def _climbs(name: str) -> bool:
    return name.startswith("/") or bool(re.match(r"[A-Za-z]:", name)) or ".." in name.split("/") or "\0" in name


def audio_members(archive: zipfile.ZipFile, allowed: tuple[str, ...], max_file: int, budget: int) -> list[zipfile.ZipInfo]:
    """The members to extract, in name order, after checking every entry's header."""
    infos = archive.infolist()
    if len(infos) > MAX_ENTRIES:
        raise ZipRejected("That zip holds too many files.", 413)
    picked, declared = [], 0
    for info in infos:
        name = member_name(info)
        if _climbs(name) or stat.S_ISLNK(info.external_attr >> 16):
            raise ZipRejected("That zip contains an unsafe path, so it was not opened.")
        parts = name.rstrip("/").split("/")
        if info.is_dir() or "__MACOSX" in parts or any(p.startswith(".") for p in parts) or parts[-1].lower() in JUNK:
            continue
        ext = os.path.splitext(parts[-1])[1].lower()
        if ext in ARCHIVES:
            raise ZipRejected("That zip contains another archive. Please put the songs in one zip.", 415)
        if ext not in allowed:
            continue
        if info.flag_bits & 1:
            raise ZipRejected("That zip is password-protected. Please upload it without a password.", 415)
        if info.file_size > max_file:
            raise ZipRejected(f"“{parts[-1]}” in that zip is over the size limit for one song.", 413)
        if info.file_size > MAX_RATIO * max(info.compress_size, 1):
            raise ZipRejected("That zip expands far more than music can, so it was not opened.", 413)
        declared += info.file_size
        if declared > budget:
            raise ZipRejected("The songs in that zip are over the total size limit.", 413)
        picked.append(info)
    return sorted(picked, key=lambda i: member_name(i).lower())


def extract_member(archive: zipfile.ZipFile, info: zipfile.ZipInfo, dest: Path, budget: int) -> dict:
    """Write one member to ``dest``. The real bytes are held to the checked limits: headers can lie."""
    limit = min(info.file_size, budget, MAX_RATIO * max(info.compress_size, 1))
    h, size, head = hashlib.sha256(), 0, b""
    with archive.open(info) as src, open(dest, "wb") as out:
        while chunk := src.read(CHUNK):
            size += len(chunk)
            if size > limit:
                raise ZipRejected("That zip expands far more than it claims, so it was not opened.", 413)
            if len(head) < 64:
                head += chunk[:64 - len(head)]
            h.update(chunk)
            out.write(chunk)
    return {"filename": member_name(info).rsplit("/", 1)[-1], "sha256": h.hexdigest(), "bytes": size, "head": head}
