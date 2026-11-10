#!/usr/bin/env python3
"""Nightly backup job (the container job ``sonobolt-backup``; ``python -m tools.ops.backup_job``).

Reads DJAI_DATA (records only, via backup.collect: never a song, stem or mix), tars and gzips them, encrypts to the age
PUBLIC key in DJAI_BACKUP_AGE_RECIPIENT with the ``age`` binary, uploads ``records-<UTC time>.tar.gz.age`` to container
DJAI_BACKUP_CONTAINER of storage account DJAI_BACKUP_ACCOUNT, then deletes all but the newest DJAI_BACKUP_KEEP copies.

Environment: DJAI_DATA (default /data/djai), DJAI_BACKUP_AGE_RECIPIENT, DJAI_BACKUP_ACCOUNT, DJAI_BACKUP_CONTAINER,
DJAI_BACKUP_KEEP (default 14: the infra value, and Privacy 7 wants a purged record out of the backups within 14 days),
AZURE_CLIENT_ID (the user-assigned identity). Recipient unset: prints "backups off", exit 0. Any failure: exit 1.
An unencrypted archive is never written anywhere. Stdlib + requests (already an app dependency); no Azure SDK.
"""
from __future__ import annotations

import io
import os
import re
import subprocess
import sys
import tarfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

try:
    from . import backup
except ImportError:          # run as a plain script
    import backup  # type: ignore[no-redef]

PREFIX = "records-"
SUFFIX = ".tar.gz.age"
NAME_RE = re.compile(r"^records-\d{8}T\d{6}Z\.tar\.gz\.age$")
BLOB_VERSION = "2023-11-03"
DEFAULT_KEEP = 14


class BackupError(Exception):
    pass


def make_archive(data: Path) -> tuple[bytes, int]:
    if not data.is_dir():
        raise BackupError(f"data folder {data} not found")
    sink = io.BytesIO()
    n = backup.make(data, sink)
    return sink.getvalue(), n


def encrypt(plain: bytes, recipient: str) -> bytes:
    if not recipient.startswith("age1") or " " in recipient:
        raise BackupError("DJAI_BACKUP_AGE_RECIPIENT is not an age public key (age1...)")
    try:
        p = subprocess.run(["age", "-r", recipient], input=plain, capture_output=True, timeout=300, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BackupError(f"age failed to run: {exc}") from None
    if p.returncode != 0 or not p.stdout.startswith(b"age-encryption.org/"):
        raise BackupError(f"age failed: {p.stderr.decode(errors='replace').strip()[:200]}")
    return p.stdout


def blob_name(now: datetime) -> str:
    return f"{PREFIX}{now.strftime('%Y%m%dT%H%M%SZ')}{SUFFIX}"


def prune(store, keep: int) -> list[str]:
    """Delete every backup but the newest ``keep`` (names sort by time). Only names this job wrote are touched."""
    names = sorted((n for n in store.list() if NAME_RE.match(n)), reverse=True)
    old = names[keep:]
    for n in old:
        store.delete(n)
    return old


def run(env, store, now: datetime | None = None) -> str:
    recipient = (env.get("DJAI_BACKUP_AGE_RECIPIENT") or "").strip()
    if not recipient:
        return "backups off"
    try:
        keep = int(env.get("DJAI_BACKUP_KEEP") or DEFAULT_KEEP)
    except ValueError:
        raise BackupError("DJAI_BACKUP_KEEP is not a number") from None
    if keep < 1:
        raise BackupError("DJAI_BACKUP_KEEP must be at least 1")
    plain, n = make_archive(Path(env.get("DJAI_DATA") or "/data/djai"))
    sealed = encrypt(plain, recipient)
    name = blob_name(now or datetime.now(timezone.utc))
    store.put(name, sealed)
    pruned = prune(store, keep)
    return f"backup ok: {name}, {n} record files, {len(sealed)} bytes encrypted, kept newest {keep}, pruned {len(pruned)}"


class AzureBlobStore:
    """One container over the Blob REST API, authorised by the managed identity's token."""

    def __init__(self, account: str, container: str, client_id: str | None = None, session=None):
        if not re.fullmatch(r"[a-z0-9]{3,24}", account) or not re.fullmatch(r"[a-z0-9-]{3,63}", container):
            raise BackupError("DJAI_BACKUP_ACCOUNT / DJAI_BACKUP_CONTAINER missing or malformed")
        import requests
        self.s = session or requests.Session()
        self.base = f"https://{account}.blob.core.windows.net/{container}"
        self.client_id = client_id

    def _token(self) -> str:
        env = os.environ
        res = "https://storage.azure.com/"
        if env.get("IDENTITY_ENDPOINT"):          # Container Apps / App Service
            params = {"resource": res, "api-version": "2019-08-01"}
            headers = {"X-IDENTITY-HEADER": env.get("IDENTITY_HEADER", "")}
            url = env["IDENTITY_ENDPOINT"]
            if self.client_id:
                params["client_id"] = self.client_id
        else:          # IMDS (VMs)
            url, headers = "http://169.254.169.254/metadata/identity/oauth2/token", {"Metadata": "true"}
            params = {"resource": res, "api-version": "2018-02-01"}
            if self.client_id:
                params["client_id"] = self.client_id
        r = self.s.get(url, params=params, headers=headers, timeout=15)
        if r.status_code != 200:
            raise BackupError(f"managed identity token request failed: HTTP {r.status_code}")
        return r.json()["access_token"]

    def _req(self, method, url, ok, **kw):
        h = {"Authorization": f"Bearer {self._token()}", "x-ms-version": BLOB_VERSION, **kw.pop("headers", {})}
        r = self.s.request(method, url, headers=h, timeout=120, **kw)
        if r.status_code not in ok:
            raise BackupError(f"{method} {url.split('?')[0].rsplit('/', 1)[-1]} failed: HTTP {r.status_code}")
        return r

    def put(self, name: str, data: bytes) -> None:
        self._req("PUT", f"{self.base}/{name}", (201,), data=data,
                  headers={"x-ms-blob-type": "BlockBlob", "Content-Type": "application/octet-stream"})

    def list(self) -> list[str]:
        out, marker = [], ""
        while True:
            url = f"{self.base}?restype=container&comp=list&prefix={PREFIX}" + (f"&marker={marker}" if marker else "")
            root = ET.fromstring(self._req("GET", url, (200,)).content)
            out += [e.text or "" for e in root.iter("Name")]
            marker = (root.findtext("NextMarker") or "").strip()
            if not marker:
                return out

    def delete(self, name: str) -> None:
        self._req("DELETE", f"{self.base}/{name}", (202, 404))


def main(env=None) -> int:
    env = os.environ if env is None else env
    if not (env.get("DJAI_BACKUP_AGE_RECIPIENT") or "").strip():
        print("backups off")
        return 0
    try:
        store = AzureBlobStore(env.get("DJAI_BACKUP_ACCOUNT", ""), env.get("DJAI_BACKUP_CONTAINER", ""),
                               env.get("AZURE_CLIENT_ID"))
        print(run(env, store))
        return 0
    except (BackupError, SystemExit, OSError, tarfile.TarError, ValueError, KeyError, ET.ParseError) as exc:
        print(f"backup FAILED: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:          # network errors from requests and anything unforeseen: still non-zero
        print(f"backup FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
