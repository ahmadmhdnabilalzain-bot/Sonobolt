import importlib.util
import json
import sys
import threading
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlencode

import pytest

MODULE = Path(__file__).resolve().parents[1] / "key_entry.py"
spec = importlib.util.spec_from_file_location("pilot_key_entry", MODULE)
key_entry = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = key_entry
spec.loader.exec_module(key_entry)


@pytest.fixture
def endpoint(tmp_path):
    key_file = tmp_path / "dummy-key.bin"
    server = key_entry.make_server(key_file)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server, key_file
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)


def request(server, method, path, body=None, **headers):
    connection = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
    headers.setdefault("Origin", f"http://127.0.0.1:{server.server_port}")
    headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
    connection.request(method, path, body=body, headers=headers)
    response = connection.getresponse()
    result = response.status, response.read()
    connection.close()
    return result


def payload(server, key="dummy-credential-value-for-test-only"):
    return urlencode({"csrf": server.nonce, "api_key": key})


def test_real_windows_dpapi_roundtrip(tmp_path):
    destination = tmp_path / "encrypted.bin"
    secret = "dummy-credential-value-for-test-only"
    key_entry.store_key(secret, destination)
    encrypted = destination.read_bytes()
    assert secret.encode() not in encrypted
    assert key_entry.decrypt_key(destination) == secret


def test_password_form_has_no_secret_and_security_headers(endpoint):
    server, _ = endpoint
    status, html = request(server, "GET", f"/{server.nonce}")
    assert status == 200
    assert b'type="password"' in html
    assert b'autocomplete="off"' in html
    assert b'Google' in html
    assert b'dummy-credential' not in html


def test_success_stores_once_without_reflecting_secret(endpoint):
    server, destination = endpoint
    status, response = request(server, "POST", f"/{server.nonce}", payload(server))
    assert status == 200
    assert b"Stored" in response
    assert b"dummy-credential" not in response
    assert server.complete.is_set()
    original = destination.read_bytes()
    status, _ = request(server, "POST", f"/{server.nonce}", payload(server))
    assert status == 409
    assert destination.read_bytes() == original


@pytest.mark.parametrize("headers", [
    {"Origin": "https://attacker.invalid"},
    {"Host": "attacker.invalid"},
    {"Origin": "null"},
])
def test_rejects_untrusted_origin_or_host(endpoint, headers):
    server, destination = endpoint
    assert request(server, "POST", f"/{server.nonce}", payload(server), **headers)[0] == 403
    assert not destination.exists()


@pytest.mark.parametrize("path_kind,body_kind,expected", [
    ("wrong", "valid", 404),
    ("query", "valid", 404),
    ("valid", "csrf", 403),
    ("valid", "oversize", 413),
    ("valid", "invalid", 400),
    ("valid", "duplicate", 400),
])
def test_rejects_invalid_request_without_writing(endpoint, path_kind, body_kind, expected):
    server, destination = endpoint
    path = f"/{server.nonce}"
    if path_kind == "wrong":
        path = "/wrong"
    elif path_kind == "query":
        path += "?api_key=must-not-be-used"
    body = payload(server)
    if body_kind == "csrf":
        body = urlencode({"csrf": "wrong", "api_key": "dummy-credential-value-for-test-only"})
    elif body_kind == "oversize":
        body = "a" * 4097
    elif body_kind == "invalid":
        body = payload(server, "contains spaces and cannot be a key")
    elif body_kind == "duplicate":
        body += "&api_key=duplicate"
    assert request(server, "POST", path, body)[0] == expected
    assert not destination.exists()


def test_existing_encrypted_file_is_preserved(tmp_path):
    destination = tmp_path / "existing.bin"
    destination.write_bytes(b"preserve existing content")
    with pytest.raises(FileExistsError):
        key_entry.store_key("dummy-credential-value-for-test-only", destination)
    assert destination.read_bytes() == b"preserve existing content"


@pytest.mark.parametrize("case,expected", [("host", 403), ("query", 404)])
def test_rejection_response_survives_pending_bounded_post_body(endpoint, case, expected):
    server, destination = endpoint
    path = f"/{server.nonce}"
    headers = {}
    if case == "host":
        headers["Host"] = "attacker.invalid"
    else:
        path += "?unused=1"
    # Repeated real connections exercise the Windows close/reset race seen
    # when the server rejected headers with a POST body still pending.
    for _ in range(20):
        status, response = request(server, "POST", path, "x" * 2048, **headers)
        assert status == expected
        assert response
    assert not destination.exists()


def test_status_contains_no_secret(tmp_path):
    server = key_entry.make_server(tmp_path / "encrypted.bin")
    destination = tmp_path / "status.json"
    try:
        key_entry.write_status(server, destination, "waiting")
        state = json.loads(destination.read_text())
        assert set(state) == {"url", "pid", "key_file_exists", "state"}
        assert state["state"] == "waiting"
    finally:
        server.server_close()
