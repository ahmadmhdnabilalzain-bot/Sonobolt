"""Malware scan of every customer upload, by ClamAV on our own machine (``clamd``), over its INSTREAM socket protocol.

Only the standard library talks to the daemon: a file is sent to it in length-prefixed chunks, and the daemon answers
``stream: OK`` or ``stream: <signature> FOUND`` (``zINSTREAM``, the NUL-terminated form). Nothing leaves the server
that runs clamd, which is the point of the choice. Cloud scanners such as VirusTotal are not used: their public APIs
forbid commercial use and share every file with third parties, which would hand customers' music to others, against the
privacy policy (no audio goes to anyone else) and the copyright position (the Operator must not distribute it).

``DJAI_CLAMD`` is ``host:port`` (for example ``127.0.0.1:3310``) or an absolute unix socket path
(``/run/clamav/clamd.ctl``). Production refuses to start without it (``config_problems``, ``app.refuse_unready_
production``). Development and tests may run without it: nothing is scanned, and that is logged once.

After a cold start clamd needs 30 to 60 s to load its signatures and refuses connections meanwhile, so the connect (never
the scan) is retried for up to ``CONNECT_WAIT_S`` = 90 s, and an order's request may simply take that long (deploy/
README.md says what covers it). It fails closed. A file flagged FOUND (``Infected``), and every case where the scan could not be completed (the daemon
unreachable, an ERROR reply such as the daemon's size limit, a timeout, a dropped connection, an unreadable reply:
``ScanFailed``), refuse the whole order (``routes/orders.py``): nothing is kept and nothing is charged. clamd must be
configured so that a file it cannot fully scan is an answer other than OK (``AlertExceedsMax yes``, deploy/README.md).

What is scanned: each file the customer uploads, and each song extracted from an uploaded zip, after the cheap checks of
its name, the zip's structure and its first bytes, and before ffprobe or any decoder reads it. The zip itself is not
scanned: it is only read by Python's ``zipfile`` and thrown away, never stored, and it can be far larger than one song,
while clamd's stream limit (``StreamMaxLength``) is set to the size of one song. ClamAV's own archive scanning stays off
for the same reason: we unpack the zip ourselves and scan what comes out.
"""
from __future__ import annotations

import logging
import os
import socket
import struct
import time
from pathlib import Path

log = logging.getLogger(__name__)

CHUNK = 1 << 20          # bytes per INSTREAM chunk; each is sent with a 4-byte big-endian length in front
TIMEOUT_S = 120.0          # per socket operation; clamd answers only after the whole stream, so this covers one file's scan
CONNECT_WAIT_S = 90.0          # clamd refuses connections while it loads its signatures (30 to 60 s after a cold start)
_REPLY_MAX = 4096
_warned_off = False


class ScanRefused(Exception):
    """The order must be refused. ``reason`` is the deletion-log reason of the uploads that go with it."""
    reason = "scan_failed"


class Infected(ScanRefused):
    """clamd flagged the file. ``signature`` is the malware's name in ClamAV's database (never a file name)."""
    reason = "malware_refused"

    def __init__(self, signature: str):
        super().__init__(signature)
        self.signature = signature[:80]


class ScanFailed(ScanRefused):
    """The scan could not be completed. The message is an error type, never text from the file or the daemon."""
    reason = "scan_failed"


def _target(address: str) -> str | tuple[str, int]:
    """A unix socket path, or (host, port). ``ValueError`` for anything else."""
    a = address.strip()
    if a.startswith("unix:"):
        a = a[5:]
    if a.startswith("/"):
        return a
    host, sep, port = a.rpartition(":")
    host = host.strip("[]")
    if not sep or not host or not port.isdigit() or not 0 < int(port) < 65536:
        raise ValueError(f"{address!r} is neither host:port nor an absolute socket path")
    return host, int(port)


class Clamd:
    """One clamd, reached at ``address``. Stateless: every scan opens its own connection."""

    def __init__(self, address: str, timeout: float | None = None, connect_wait: float | None = None):
        self.target = _target(address)
        self.timeout = TIMEOUT_S if timeout is None else timeout
        self.connect_wait = CONNECT_WAIT_S if connect_wait is None else connect_wait

    def _connect(self) -> socket.socket:
        if isinstance(self.target, tuple):
            return socket.create_connection(self.target, self.timeout)
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)          # absent on Windows: the scan then fails closed
        try:
            s.settimeout(self.timeout)
            s.connect(self.target)
        except BaseException:
            s.close()
            raise
        return s

    def _connect_waiting(self) -> socket.socket:
        """``_connect``, tried again with a growing pause until ``connect_wait`` seconds have passed, as clamd refuses
        connections while it loads its signatures after a cold start. Only the connect is retried, never a scan."""
        deadline, pause = time.monotonic() + self.connect_wait, 0.25
        while True:
            try:
                return self._connect()
            except OSError:
                if time.monotonic() + pause > deadline:
                    raise
                time.sleep(pause)
                pause = min(pause * 2, 5.0)

    def _ask(self, path: Path) -> str:
        with self._connect_waiting() as s, open(path, "rb") as f:
            s.sendall(b"zINSTREAM\0")
            while chunk := f.read(CHUNK):
                s.sendall(struct.pack("!I", len(chunk)) + chunk)
            s.sendall(struct.pack("!I", 0))
            reply = b""
            while b"\0" not in reply and len(reply) < _REPLY_MAX:
                part = s.recv(_REPLY_MAX)
                if not part:
                    break
                reply += part
        if b"\0" not in reply:          # a cut connection after "stream: OK" is no answer
            raise ConnectionError("reply not terminated")
        return reply.split(b"\0")[0].decode("utf-8", "replace").strip()

    def scan(self, path: Path) -> None:
        """Returns when clamd says the file is clean. Raises ``Infected`` or ``ScanFailed``."""
        try:
            reply = self._ask(Path(path))
        except Exception as exc:          # noqa: BLE001 - whatever the reason, the file was not shown to be clean
            raise ScanFailed(type(exc).__name__) from None
        if reply == "stream: OK":
            return
        if reply.startswith("stream: ") and reply.endswith(" FOUND"):
            raise Infected(reply[len("stream: "):-len(" FOUND")])
        raise ScanFailed("unexpected reply")


def scanner() -> Clamd | None:
    """The configured clamd, or None when ``DJAI_CLAMD`` is not set (development): that is logged once."""
    global _warned_off
    address = os.environ.get("DJAI_CLAMD", "").strip()
    if address:
        return Clamd(address)
    if not _warned_off:
        _warned_off = True
        log.warning("DJAI_CLAMD is not set: uploads are NOT scanned for malware (development only)")
    return None


def config_problems() -> list[str]:
    """What production start-up lacks (``app.refuse_unready_production``)."""
    address = os.environ.get("DJAI_CLAMD", "").strip()
    if not address:
        return ["DJAI_CLAMD (host:port or an absolute socket path of the clamd that scans every upload for malware)"]
    try:
        _target(address)
    except ValueError:
        return ["DJAI_CLAMD must be host:port or an absolute socket path of the clamd that scans every upload"]
    return []


def scan(path: Path, production: bool = False) -> None:
    """Scan one stored upload. Without a configured clamd development passes it; production never does."""
    try:
        clam = scanner()
        if clam is None:
            if production:
                raise ScanFailed("DJAI_CLAMD is not set")
            return
        clam.scan(path)
    except ScanFailed as exc:
        log.error("ALERT: the malware scan could not be completed (%s); orders are refused until clamd answers", exc)
        raise
    except ValueError:          # a malformed DJAI_CLAMD outside production
        log.error("ALERT: DJAI_CLAMD is not a valid address; orders are refused")
        raise ScanFailed("DJAI_CLAMD is invalid") from None
