"""One-shot loopback credential entry; never log, return, or publish the key."""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

DEFAULT_KEY_FILE = Path("C:/Users/Opera/.djai/secrets/gemini-api-key.bin")
MAX_BODY = 4096


class DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]


def _dpapi(data: bytes, *, decrypt: bool = False) -> bytes:
    if os.name != "nt":
        raise RuntimeError("Windows user encryption is required")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    source = DataBlob(len(data), buffer)
    destination = DataBlob()
    function = crypt32.CryptUnprotectData if decrypt else crypt32.CryptProtectData
    function.argtypes = [
        ctypes.POINTER(DataBlob), ctypes.c_void_p, ctypes.POINTER(DataBlob),
        ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(DataBlob),
    ]
    function.restype = wintypes.BOOL
    # CRYPTPROTECT_UI_FORBIDDEN: the call must not open another secret prompt.
    if not function(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(destination)):
        raise RuntimeError("Windows credential encryption failed")
    try:
        return ctypes.string_at(destination.pbData, destination.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(destination.pbData, ctypes.c_void_p))


def validate_key(value: str) -> None:
    if not 20 <= len(value) <= 256 or not value.isascii() or any(
        character.isspace() or ord(character) < 33 or ord(character) > 126
        for character in value
    ):
        raise ValueError("Invalid credential format")


def store_key(value: str, destination: Path = DEFAULT_KEY_FILE) -> None:
    validate_key(value)
    if destination.exists():
        raise FileExistsError("An encrypted credential already exists")
    encrypted = _dpapi(value.encode("ascii"))
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation also protects against a concurrent writer.
    with destination.open("xb") as file:
        file.write(encrypted)


def decrypt_key(path: Path = DEFAULT_KEY_FILE) -> str:
    """Only call inside the authorized API runner; never print the return value."""
    value = _dpapi(Path(path).read_bytes(), decrypt=True).decode("ascii")
    validate_key(value)
    return value


class KeyEntryServer(HTTPServer):
    def __init__(self, destination: Path):
        self.key_file = Path(destination)
        self.nonce = secrets.token_urlsafe(32)
        self.complete = threading.Event()
        super().__init__(("127.0.0.1", 0), KeyEntryHandler)
        self.timeout = 0.5
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host}"
        self.url = f"{self.origin}/{self.nonce}"

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(5)
        return connection, address


class KeyEntryHandler(BaseHTTPRequestHandler):
    server: KeyEntryServer

    def log_message(self, format, *args):
        pass

    def respond(self, code: int, message: str, *, page: bool = False):
        if code >= 400 and self.command == "POST":
            self.discard_rejected_body()
        content = message.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8" if page else "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(content)
        self.wfile.flush()

    def discard_rejected_body(self):
        """Avoid TCP resets after rejection; never interpret the discarded bytes."""
        if getattr(self, "_body_read", False) or self.headers.get("Transfer-Encoding"):
            return
        lengths = self.headers.get_all("Content-Length") or []
        if len(lengths) != 1 or not lengths[0].isdigit() or len(lengths[0]) > 4:
            return
        size = int(lengths[0])
        if not 0 < size <= MAX_BODY:
            return
        self._body_read = True
        # This happens only after the rejection decision, with the existing
        # five-second socket timeout. Nothing is decoded, saved or logged.
        try:
            self.rfile.read(size)
        except (OSError, TimeoutError):
            pass

    def trusted_host(self) -> bool:
        return self.headers.get_all("Host") == [self.server.host]

    def do_GET(self):
        if not self.trusted_host():
            self.respond(403, "This address is not permitted.")
            return
        if self.path != f"/{self.server.nonce}":
            self.respond(404, "Page not found.")
            return
        if self.server.complete.is_set() or self.server.key_file.exists():
            self.respond(409, "A credential is already stored. Nothing was replaced.")
            return
        self.respond(200, f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>DJAI Gemini pilot key</title><style>
body{{font-family:system-ui,sans-serif;max-width:650px;margin:6vh auto;padding:24px;background:#f6f7fb;color:#172334}}
main{{background:white;padding:28px;border-radius:12px}}label,input,button{{display:block;width:100%;box-sizing:border-box}}
input,button{{padding:14px;margin-top:12px;font:inherit}}button{{background:#214cb3;color:white;border:0;border-radius:6px}}
p{{line-height:1.6}}input:focus,button:focus{{outline:3px solid #e0ac29;outline-offset:3px}}</style></head>
<body><main><h1>Connect Gemini for this audio pilot</h1>
<p>Stored on this PC with Windows user encryption, never in chat or Git; only sent to Google for the authorized pilot.</p>
<p>This one-song pilot is limited to six generation requests and US$1. Paste your Google AI Studio Gemini API key below.</p>
<form method="post" action="/{self.server.nonce}" autocomplete="off">
<input type="hidden" name="csrf" value="{self.server.nonce}">
<label for="api_key">Gemini API key</label>
<input id="api_key" name="api_key" type="password" autocomplete="off" required minlength="20" maxlength="256" spellcheck="false" autocapitalize="off" aria-describedby="privacy">
<p id="privacy">The field hides the key. This page runs only on your PC and closes after saving.</p>
<button type="submit">Save encrypted key and continue</button></form></main></body></html>''', page=True)

    def do_POST(self):
        # Verify origin and host before reading potentially sensitive request data.
        if not self.trusted_host() or self.headers.get_all("Origin") != [self.server.origin]:
            self.respond(403, "This request is not permitted.")
            return
        if self.path != f"/{self.server.nonce}":
            self.respond(404, "Page not found.")
            return
        if self.server.complete.is_set() or self.server.key_file.exists():
            self.respond(409, "A credential is already stored. Nothing was replaced.")
            return
        lengths = self.headers.get_all("Content-Length") or []
        if len(lengths) != 1 or not lengths[0].isdigit() or self.headers.get("Transfer-Encoding"):
            self.respond(400, "Invalid request.")
            return
        if len(lengths[0]) > 4:
            self.respond(413, "Request is too large.")
            return
        size = int(lengths[0])
        if size > MAX_BODY:
            self.respond(413, "Request is too large.")
            return
        if self.headers.get("Content-Type") != "application/x-www-form-urlencoded":
            self.respond(400, "Invalid request.")
            return
        try:
            self._body_read = True
            body = self.rfile.read(size)
            if len(body) != size:
                raise ValueError("Incomplete request")
            fields = parse_qs(body.decode("ascii"), strict_parsing=True, max_num_fields=2)
            if set(fields) != {"csrf", "api_key"} or any(len(value) != 1 for value in fields.values()):
                raise ValueError("Invalid fields")
            if not secrets.compare_digest(fields["csrf"][0], self.server.nonce):
                self.respond(403, "This request is not permitted.")
                return
            store_key(fields["api_key"][0], self.server.key_file)
        except FileExistsError:
            self.respond(409, "A credential is already stored. Nothing was replaced.")
            return
        except (ValueError, UnicodeError):
            self.respond(400, "The key format is invalid. Please check the pasted key.")
            return
        except (OSError, RuntimeError):
            self.respond(500, "The encrypted key could not be saved. No key was displayed.")
            return
        try:
            self.respond(200, "Stored securely on this PC. You can close this tab; the authorized pilot can continue.")
        finally:
            # Saving has completed even if the browser disconnects before
            # receiving the confirmation; close the one-shot server anyway.
            self.server.complete.set()


def make_server(destination: Path = DEFAULT_KEY_FILE) -> KeyEntryServer:
    return KeyEntryServer(destination)


def write_status(server: KeyEntryServer, path: Path, state: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"url": server.url, "pid": os.getpid(),
                                "key_file_exists": server.key_file.exists(), "state": state}), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true", required=True)
    parser.add_argument("--status-file", type=Path, required=True)
    args = parser.parse_args()
    if DEFAULT_KEY_FILE.exists():
        raise SystemExit("An encrypted credential already exists. Nothing was overwritten.")
    server = make_server()
    try:
        write_status(server, args.status_file, "waiting")
        print(server.url, flush=True)
        deadline = time.monotonic() + 900
        while not server.complete.is_set() and time.monotonic() < deadline:
            server.handle_request()
        write_status(server, args.status_file, "saved" if server.complete.is_set() else "expired")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
