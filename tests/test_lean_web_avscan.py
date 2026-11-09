"""Malware scan of every upload (``web/avscan.py``): ClamAV's clamd over the INSTREAM protocol, fail closed.

clamd is replaced by ``FakeClamd``, an in-process server that speaks the real protocol (command, length-prefixed chunks,
a zero length to end, a NUL-terminated reply) and answers FOUND when the stream holds the EICAR test string, as the real
daemon does. One test runs against a real clamd and is skipped when none answers (``DJAI_TEST_CLAMD``, default
127.0.0.1:3310). The audio engine is mocked."""
from __future__ import annotations

import json
import logging
import os
import socket
import socketserver
import struct
import threading
import time

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from djai.lean.web import avscan, deletion_log  # noqa: E402
from djai.lean.web.app import refuse_unready_production  # noqa: E402
from djai.lean.web.routes.orders import SCAN_REFUSED  # noqa: E402
from test_lean_web import ORDER, THREE, FakeEngine, song  # noqa: E402
from test_lean_web_flow import make, order, zipped  # noqa: E402
from test_lean_web_hardening import ready  # noqa: E402
from test_lean_web_payments import shop, upload  # noqa: E402

# The EICAR test file, in two pieces so that this source file is not itself taken for malware by a scanner.
EICAR = ("X5O!P%@AP[4\\PZX54(P^)7CC)7}$" + "EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*").encode()
INFECTED = song(121, tag="evil") + EICAR


class FakeClamd:
    """``mode``: ``scan`` (OK, or FOUND when EICAR is in the stream), ``error`` (the daemon's size-limit ERROR),
    ``hang`` (never answers), ``drop`` (closes without an answer), ``garbage`` (an answer that is none of the three),
    ``unterminated`` ("stream: OK" without the NUL, then the connection is cut), ``limit`` (reads one chunk, answers the
    size-limit ERROR and closes while the client is still sending)."""

    def __init__(self, mode: str = "scan", events: list | None = None, port: int = 0):
        self.mode, self.events = mode, events if events is not None else []
        self.chunks: list[int] = []
        self.payloads: list[bytes] = []
        self.lock = threading.Lock()
        outer = self

        class Handler(socketserver.BaseRequestHandler):
            def handle(self):
                try:
                    outer.serve(self.request)
                except OSError:
                    pass

        self.server = socketserver.ThreadingTCPServer(("127.0.0.1", port), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.address = f"127.0.0.1:{self.server.server_address[1]}"

    @staticmethod
    def exactly(sock, n: int) -> bytes:
        data = b""
        while len(data) < n:
            part = sock.recv(n - len(data))
            if not part:
                raise ConnectionError("closed")
            data += part
        return data

    def serve(self, sock) -> None:
        sock.settimeout(10)
        assert self.exactly(sock, len(b"zINSTREAM\0")) == b"zINSTREAM\0"
        payload, sizes = b"", []
        while size := struct.unpack("!I", self.exactly(sock, 4))[0]:
            sizes.append(size)
            payload += self.exactly(sock, size)
            if self.mode == "limit":          # the daemon's StreamMaxLength: it stops reading and answers
                break
        with self.lock:
            self.chunks += sizes
            self.payloads.append(payload)
            self.events.append("scan")
        if self.mode == "hang":
            time.sleep(3)
        elif self.mode in ("error", "limit"):
            sock.sendall(b"INSTREAM size limit exceeded. ERROR\0")
        elif self.mode == "unterminated":
            sock.sendall(b"stream: OK")
        elif self.mode == "garbage":
            sock.sendall(b"hello\0")
        elif self.mode == "scan":
            sock.sendall(b"stream: Eicar-Test-Signature FOUND\0" if EICAR in payload else b"stream: OK\0")

    @property
    def scans(self) -> int:
        return len(self.payloads)

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def clamd(monkeypatch):
    """``clamd(mode)`` starts a fake daemon and points ``DJAI_CLAMD`` at it."""
    started = []
    monkeypatch.setattr(avscan, "TIMEOUT_S", 1.0)
    monkeypatch.setattr(avscan, "CONNECT_WAIT_S", 0.3)          # a daemon that is down is not waited for 90 s in tests

    def start(mode: str = "scan", events: list | None = None) -> FakeClamd:
        server = FakeClamd(mode, events)
        started.append(server)
        monkeypatch.setenv("DJAI_CLAMD", server.address)
        return server

    yield start
    for server in started:
        server.close()


def refused(client, response, reason: str, status: int) -> None:
    """The answer is the plain message, and nothing of the order is left: no job, no folder, and the deletion log
    names the uploads it removed with the new reason."""
    assert response.status_code == status and response.json()["detail"] == SCAN_REFUSED
    manager = client.app.state.manager
    assert manager._jobs == {} and not any(manager.jobs_dir.iterdir())
    lines = [x for x in manager.deletions.read() if x.get("op") == "deleted"]
    assert lines and {x["reason"] for x in lines} == {reason} and {x["kind"] for x in lines} == {"upload"}
    assert deletion_log.verify(manager.deletions.path)["ok"]


# ---------------------------------------------------------------- the protocol

def test_a_file_goes_to_clamd_in_chunks_and_a_clean_answer_returns_quietly(tmp_path, clamd):
    server = clamd()
    big = bytes(range(256)) * 10240 + b"tail"          # 2.5 MiB and a little: three chunks
    f = tmp_path / "big.mp3"
    f.write_bytes(big)
    assert avscan.Clamd(server.address).scan(f) is None
    assert server.payloads == [big] and server.chunks == [avscan.CHUNK, avscan.CHUNK, len(big) - 2 * avscan.CHUNK]


def test_clamd_finding_malware_raises_infected_with_its_signature(tmp_path, clamd):
    server = clamd()
    f = tmp_path / "x.mp3"
    f.write_bytes(INFECTED)
    with pytest.raises(avscan.Infected) as err:
        avscan.Clamd(server.address).scan(f)
    assert err.value.signature == "Eicar-Test-Signature" and err.value.reason == "malware_refused"


def closed_port() -> str:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return f"127.0.0.1:{s.getsockname()[1]}"


@pytest.mark.parametrize("mode", ["error", "hang", "drop", "garbage", "unterminated", "down"])
def test_every_way_a_scan_can_fail_is_scan_failed(tmp_path, clamd, mode):
    address = closed_port() if mode == "down" else clamd(mode).address
    f = tmp_path / "x.mp3"
    f.write_bytes(song(120))
    t0 = time.time()
    with pytest.raises(avscan.ScanFailed) as err:
        avscan.Clamd(address, timeout=0.5).scan(f)
    assert err.value.reason == "scan_failed" and time.time() - t0 < 2.5


def test_clamd_closing_mid_stream_with_its_size_limit_error_is_scan_failed(tmp_path, clamd):
    """The daemon's StreamMaxLength: it answers ERROR and closes while the app is still sending (a broken pipe or a
    reset on our side, or just the ERROR): never a pass."""
    server = clamd("limit")
    f = tmp_path / "big.mp3"
    f.write_bytes(b"\0" * (24 * avscan.CHUNK))
    with pytest.raises(avscan.ScanFailed) as err:
        avscan.Clamd(server.address, timeout=5).scan(f)
    assert err.value.reason == "scan_failed"


def test_a_clamd_still_loading_its_signatures_is_waited_for_and_the_file_is_scanned_once(tmp_path):
    address = closed_port()          # refuses connections, as clamd does while it loads
    late = []
    threading.Timer(0.8, lambda: late.append(FakeClamd(port=int(address.rsplit(":", 1)[1])))).start()
    f = tmp_path / "x.mp3"
    f.write_bytes(song(120))
    t0 = time.time()
    try:
        avscan.Clamd(address, timeout=2, connect_wait=15).scan(f)
        assert time.time() - t0 >= 0.5 and late[0].scans == 1
    finally:
        for server in late:
            server.close()


def test_only_the_connect_is_retried_never_a_scan_that_failed(tmp_path, clamd):
    server = clamd("error")
    f = tmp_path / "x.mp3"
    f.write_bytes(song(120))
    t0 = time.time()
    with pytest.raises(avscan.ScanFailed):
        avscan.Clamd(server.address, timeout=2, connect_wait=15).scan(f)
    assert server.scans == 1 and time.time() - t0 < 3


def test_a_missing_file_is_not_a_clean_file(tmp_path, clamd):
    with pytest.raises(avscan.ScanFailed):
        avscan.Clamd(clamd().address).scan(tmp_path / "gone.mp3")


@pytest.mark.parametrize("address, target", [
    ("127.0.0.1:3310", ("127.0.0.1", 3310)), ("clamav:3310", ("clamav", 3310)), ("[::1]:3310", ("::1", 3310)),
    ("/run/clamav/clamd.ctl", "/run/clamav/clamd.ctl"), ("unix:/run/clamd.sock", "/run/clamd.sock")])
def test_addresses(address, target):
    assert avscan.Clamd(address).target == target


@pytest.mark.parametrize("address", ["clamav", "clamav:", ":3310", "clamav:http", "clamav:0", "clamav:70000", "run/clamd.ctl"])
def test_a_bad_address_is_refused(address):
    with pytest.raises(ValueError):
        avscan.Clamd(address)


# ---------------------------------------------------------------- configuration

def test_production_refuses_to_start_without_clamd_or_with_a_bad_address(tmp_path, monkeypatch):
    settings = ready(tmp_path, monkeypatch)          # a complete production setup, DJAI_CLAMD included
    refuse_unready_production(settings)
    monkeypatch.delenv("DJAI_CLAMD")
    with pytest.raises(RuntimeError, match="DJAI_CLAMD"):
        refuse_unready_production(settings)
    monkeypatch.setenv("DJAI_CLAMD", "not an address")
    with pytest.raises(RuntimeError, match="DJAI_CLAMD must be host:port"):
        refuse_unready_production(settings)


def test_development_without_clamd_scans_nothing_and_says_so_once(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(avscan, "_warned_off", False)
    f = tmp_path / "x.mp3"
    f.write_bytes(INFECTED)
    with caplog.at_level(logging.WARNING, logger=avscan.log.name):
        avscan.scan(f)
        avscan.scan(f)
    assert caplog.text.count("NOT scanned") == 1


def test_production_never_passes_a_file_it_did_not_scan(tmp_path):
    f = tmp_path / "x.mp3"
    f.write_bytes(song(120))
    with pytest.raises(avscan.ScanFailed):
        avscan.scan(f, production=True)          # DJAI_CLAMD removed after the start


def test_the_new_reasons_are_declared():
    assert {"malware_refused", "scan_failed"} <= deletion_log.REASONS


# ---------------------------------------------------------------- the order

def test_clean_uploads_are_all_scanned_and_the_order_goes_through(tmp_path, clamd):
    server = clamd()
    with make(tmp_path) as client:
        r = order(client, *THREE)
        assert r.status_code == 201 and server.scans == len(THREE)
        assert {EICAR in p for p in server.payloads} == {False}


def test_malware_in_an_allowed_file_refuses_the_whole_order_and_keeps_nothing(tmp_path, clamd, caplog):
    server = clamd()
    caplog.set_level(logging.INFO, logger="djai.jobs")
    with make(tmp_path) as client:
        files = [THREE[0], ("Beta Track.mp3", INFECTED), THREE[2]]
        refused(client, order(client, *files), "malware_refused", 422)
        assert server.scans == 2          # the third file was never read
        events = [json.loads(r.getMessage()) for r in caplog.records if '"upload_refused"' in r.getMessage()]
        assert [(e["reason"], e["signature"]) for e in events] == [("malware", "Eicar-Test-Signature")]
        assert "Beta" not in caplog.text and "Alpha" not in caplog.text          # no file names for the operator


def test_malware_inside_a_zip_member_refuses_the_whole_order(tmp_path, clamd):
    server = clamd()
    with make(tmp_path) as client:
        z = zipped(("album/one.mp3", THREE[0][1]), ("album/two.mp3", INFECTED), ("album/three.mp3", THREE[2][1]))
        refused(client, order(client, ("songs.zip", z)), "malware_refused", 422)
        assert server.scans == 3 and sum(EICAR in p for p in server.payloads) == 1          # members, not the zip


def test_a_clean_zip_passes(tmp_path, clamd):
    server = clamd()
    with make(tmp_path) as client:
        r = order(client, ("songs.zip", zipped(("one.mp3", THREE[0][1]), ("two.mp3", THREE[1][1]))))
        assert r.status_code == 201 and server.scans == 2


@pytest.mark.parametrize("mode", ["error", "hang", "drop", "garbage", "unterminated", "down"])
def test_a_scan_that_cannot_finish_refuses_the_order_fail_closed(tmp_path, clamd, monkeypatch, mode):
    if mode == "down":
        monkeypatch.setenv("DJAI_CLAMD", closed_port())
    else:
        clamd(mode)
    with make(tmp_path) as client:
        refused(client, order(client, *THREE), "scan_failed", 503)
        z = zipped(("one.mp3", THREE[0][1]), ("two.mp3", THREE[1][1]))
        refused(client, order(client, ("songs.zip", z)), "scan_failed", 503)


class Recording(FakeEngine):
    """Notes every ffprobe in the list the fake clamd notes its scans in."""

    def __init__(self, events):
        super().__init__()
        self.events = events

    def probe(self, path):
        self.events.append("probe")
        return super().probe(path)


def test_the_checks_run_in_order_extension_sniff_scan_probe(tmp_path, clamd):
    events: list[str] = []
    server = clamd(events=events)
    with make(tmp_path, Recording(events)) as client:
        # the extension first: a .txt never reaches the scanner
        assert order(client, ("a.txt", INFECTED), ("b.mp3", THREE[1][1])).status_code == 415 and server.scans == 0
        # then the first bytes: a zip member that is no audio is not scanned either
        z = zipped(("a.mp3", THREE[0][1]), ("b.mp3", b"not audio at all" + EICAR))
        assert order(client, ("x.zip", z)).status_code == 415 and server.scans == 0
        # then the scan of every member, and only then ffprobe's reading of any of them
        z = zipped(("a.mp3", THREE[0][1]), ("b.mp3", THREE[1][1]), ("c.mp3", THREE[2][1]))
        assert order(client, ("x.zip", z)).status_code == 201
        assert events[:6] == ["scan"] * 3 + ["probe"] * 3


def test_malware_in_a_zip_never_reaches_ffprobe(tmp_path, clamd):
    events: list[str] = []
    clamd(events=events)
    with make(tmp_path, Recording(events)) as client:
        z = zipped(("a.mp3", THREE[0][1]), ("b.mp3", INFECTED))
        assert order(client, ("x.zip", z)).status_code == 422
        assert "probe" not in events


def test_a_refused_order_is_never_charged_and_its_key_stays_free(tmp_path, clamd):
    server = clamd()
    client, app, gateway = shop(tmp_path)
    with client:
        key = "scan-refused-0123456789"
        bad = [THREE[0], THREE[1], ("Gamma.mp3", INFECTED)]
        r = client.post("/api/jobs", data={"minutes": "10", **ORDER},
                        files=[("files", (n, d, "audio/mpeg")) for n, d in bad], headers={"Idempotency-Key": key})
        assert r.status_code == 422 and r.json()["detail"] == SCAN_REFUSED
        assert gateway.calls == [] and app.state.manager._jobs == {}          # no checkout, no hold, no job
        again = upload(client, key)          # the same order key with clean files
        assert again.status_code == 201 and again.json()["checkout_url"] and server.scans == 3 + 3


# ---------------------------------------------------------------- a real clamd, when there is one

def _real_address() -> str | None:
    address = os.environ.get("DJAI_TEST_CLAMD", "127.0.0.1:3310")
    try:
        with avscan.Clamd(address, timeout=1)._connect() as s:
            s.sendall(b"zPING\0")
            return address if s.recv(16).startswith(b"PONG") else None
    except Exception:          # noqa: BLE001 - none reachable
        return None


REAL = _real_address()


@pytest.mark.skipif(REAL is None, reason="no clamd answers at DJAI_TEST_CLAMD (default 127.0.0.1:3310)")
def test_a_real_clamd_flags_eicar_and_passes_a_song(tmp_path):
    clam = avscan.Clamd(REAL, timeout=60)
    clean, evil = tmp_path / "clean.mp3", tmp_path / "evil.mp3"
    clean.write_bytes(song(120))
    evil.write_bytes(INFECTED)
    clam.scan(clean)
    with pytest.raises(avscan.Infected) as err:
        clam.scan(evil)
    assert "Eicar" in err.value.signature
