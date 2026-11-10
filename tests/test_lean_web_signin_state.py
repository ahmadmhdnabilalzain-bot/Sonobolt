"""Sign-in state on the share (OPS-PER-USE part F): one-time codes, pending sign-ups, opened documents and the guess
and inbox counters live in ``accounts/signin_state.json``, not in memory. Behaviour is the same as before (see
test_lean_web_accounts.py, which is unchanged); these tests are about the file: a restart, expiry, concurrency
across threads and processes, decoys, and a file that is missing or cannot be trusted."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("fastapi")

from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import djai  # noqa: E402
from djai.lean.web import accounts as acc  # noqa: E402
from djai.lean.web import security, statefile  # noqa: E402
from test_lean_web_accounts import ME, Clock, code_in, env, open_docs, sign_up_fully, signup  # noqa: E402,F401

EMAIL = "victim@example.com"
SRC = str(Path(djai.__file__).resolve().parent.parent)


def manager(data: Path, clock) -> acc.Accounts:
    """A fresh manager over ``data``: what a restarted (or second) process builds."""
    return acc.Accounts(data, SimpleNamespace(), clock, lambda doc, lang: "")


@pytest.fixture
def two(tmp_path):
    clock = Clock()
    return tmp_path, clock, manager(tmp_path, clock)


def raw(data: Path) -> str:
    return (data / "accounts" / acc.STATE_FILE).read_text(encoding="utf-8")


def stored(data: Path) -> dict:
    return json.loads(raw(data))


def verify(m: acc.Accounts, code: str, bound: str, email: str = EMAIL, ip: str = "198.51.100.7"):
    return m.check_code(email, code, ip, ("signin", "signup"), bound)


def status_of(fn, *a, **kw) -> int:
    try:
        fn(*a, **kw)
    except HTTPException as exc:
        return exc.status_code
    return 200


# ---------------------------------------------------------------- the file


def test_the_file_holds_the_hmac_never_the_code_and_the_pending_sign_up(two):
    data, clock, m = two
    pending = {"name": "Layla", "email": EMAIL, "dob": "1990-05-17"}
    code = m.issue(EMAIL, "signup", "browser-1", pending)
    state = stored(data)
    assert state["v"] == acc.STATE_VERSION and set(state) == {
        "v", "codes", "opened", "wrong_per_email", "wrong_known", "inbox_hour", "inbox_day", "wrong_day", "email_lock"}
    [(key, entry)] = state["codes"].items()
    assert key == f"{EMAIL}|signup|{acc.sha('browser-1')}"
    assert entry == {"purpose": "signup", "hash": m._code_hash(EMAIL, "signup", code), "expires": clock.t + acc.CODE_TTL_S,
                     "tries": 0, "payload": pending}
    assert code not in raw(data)


def test_a_code_issued_before_a_restart_verifies_after_it_and_only_once(two):
    data, clock, m = two
    pending = {"name": "Layla", "email": EMAIL}
    code = m.issue(EMAIL, "signup", "browser-1", pending)
    restarted, second = manager(data, clock), manager(data, clock)
    assert restarted._codes == {} and restarted.wrong_per_email.dump() == {}          # nothing carried in memory
    assert verify(restarted, code, "browser-1") == ("signup", pending)          # the pending sign-up came back too
    assert status_of(verify, second, code, "browser-1") == 400          # used: gone for the other process as well
    assert stored(data)["codes"] == {}


def test_five_tries_and_the_guess_counter_survive_a_restart(two):
    data, clock, m = two
    m.issue(EMAIL, "signin", "b")
    for _ in range(3):
        assert status_of(verify, m, "000000", "b") == 400
    again = manager(data, clock)
    assert len(stored(data)["wrong_per_email"][EMAIL]) == 3
    assert stored(data)["codes"][f"{EMAIL}|signin|{acc.sha('b')}"]["tries"] == 3
    assert [status_of(verify, again, "000000", "b") for _ in range(2)] == [400, 400]
    assert status_of(verify, manager(data, clock), "000000", "b") == 400          # the code died at its 5th miss
    assert stored(data)["codes"] == {}


def test_opened_documents_survive_a_restart(env):  # noqa: F811
    client, app, clock, _ = env
    open_docs(client)
    token = client.cookies.get(acc.OPENED_COOKIE)
    later = manager(app.state.accounts.data_dir, clock)
    docs = later.opened(SimpleNamespace(cookies={acc.OPENED_COOKIE: token}))
    assert set(docs) == {"terms", "privacy"} and docs["terms"]["opened_at"] == clock.t
    clock.t += acc.OPENED_TTL_S + 1          # an hour on, the opening no longer counts and is gone from the file
    with pytest.raises(HTTPException):
        later.opened(SimpleNamespace(cookies={acc.OPENED_COOKIE: token}))
    assert stored(app.state.accounts.data_dir)["opened"] == {}


def test_a_sign_up_completes_after_the_memory_is_wiped(env):  # noqa: F811
    """The whole flow over HTTP with nothing but the file to go on: the documents opened, the pending sign-up, the
    code and the counters are read back from disk, as after a wake from zero."""
    client, app, clock, mail = env
    accounts = app.state.accounts
    open_docs(client)
    assert signup(client).status_code == 202
    code = code_in(mail, ME["email"].casefold())
    accounts._codes, accounts._opened = {}, {}
    for w in accounts._windows.values():
        w.replace({})
    r = client.post("/api/auth/verify", json={"email": ME["email"].casefold(), "code": code})
    assert r.status_code == 200 and r.json()["signed_in"]
    [record] = accounts.signups.read()
    assert record["name"] == ME["name"] and "terms_opened_at" in record          # the opened-document proof came back


# ---------------------------------------------------------------- expiry


def test_expired_entries_are_dropped_on_the_next_read_or_write(two):
    data, clock, m = two
    m.issue(EMAIL, "signin", "b")
    assert m.inbox_hour.try_add(EMAIL, clock.t, 5) == 1 and m.wrong_known.try_add(EMAIL, clock.t, 10) == 1
    with m._state():
        m.inbox_hour.try_add(EMAIL, clock.t, 5)
        m.inbox_day.try_add(EMAIL, clock.t, 20)
        m.wrong_per_email.try_add(EMAIL, clock.t, 20)
    state = stored(data)
    assert state["codes"] and state["inbox_hour"] and state["inbox_day"] and state["wrong_per_email"]

    clock.t += acc.CODE_TTL_S                       # the code has expired: gone, and it cannot verify
    with m._state():
        pass
    state = stored(data)
    assert state["codes"] == {} and state["wrong_per_email"] and state["inbox_hour"]
    clock.t += 3600 - acc.CODE_TTL_S + 1            # an hour: the hour counters go, the day counter stays
    with manager(data, clock)._state():
        pass
    state = stored(data)
    assert state["wrong_per_email"] == {} and state["inbox_hour"] == {} and state["inbox_day"]
    clock.t += 86400
    with manager(data, clock)._state():
        pass
    assert stored(data)["inbox_day"] == {}


def test_an_expired_code_does_not_verify_and_does_not_count_as_a_guess(two):
    data, clock, m = two
    code = m.issue(EMAIL, "signin", "b")
    clock.t += acc.CODE_TTL_S
    assert status_of(verify, manager(data, clock), code, "b") == 400
    assert manager(data, clock).wrong_per_email.count(EMAIL, clock.t) == 0


def test_a_read_that_changes_nothing_writes_nothing(two, monkeypatch):
    data, clock, m = two
    m.issue(EMAIL, "signin", "b")
    writes = []
    real = statefile.StateFile.write
    monkeypatch.setattr(statefile.StateFile, "write", lambda self, d: writes.append(1) or real(self, d))
    with m._state():
        pass
    assert writes == []


# ---------------------------------------------------------------- atomic reservation of guesses


def test_concurrent_guesses_on_separate_managers_cannot_pass_the_cap(two):
    """Sixty threads, each with a manager of its own (so no shared in-process lock): only the file lock keeps the
    count honest."""
    data, clock, m = two
    for i in range(60):
        m.issue(EMAIL, "signin", f"b{i}")
    results, managers = [], [manager(data, clock) for _ in range(60)]
    start = threading.Barrier(60)

    def guess(i):
        start.wait()
        results.append(status_of(verify, managers[i], "000000", f"b{i}", ip=f"198.51.{i}.7"))
    threads = [threading.Thread(target=guess, args=(i,)) for i in range(60)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    # the daily lock (10 wrong codes) trips before the hourly cap (20): either way only the file lock keeps it exact
    assert sorted(results) == [400] * acc.LOCK_WRONG + [429] * (60 - acc.LOCK_WRONG)
    assert len(stored(data)["wrong_day"][EMAIL]) == acc.LOCK_WRONG and len(stored(data)["email_lock"][EMAIL]) == 1


def test_a_right_code_is_not_a_wrong_guess_even_when_threads_race(two):
    data, clock, m = two
    codes = {f"b{i}": m.issue(EMAIL, "signin", f"b{i}") for i in range(10)}
    results = []

    def go(bound):
        results.append(status_of(verify, manager(data, clock), codes[bound], bound, ip="198.51.100.9"))
    threads = [threading.Thread(target=go, args=(b,)) for b in codes]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results == [200] * 10 and stored(data)["wrong_per_email"] == {} and stored(data)["codes"] == {}


def test_the_inbox_cap_is_reserved_atomically_across_managers(two):
    data, clock, m = two
    ms, out = [manager(data, clock) for _ in range(12)], []

    def send(i):
        out.append(status_of(ms[i].limit_sends, "inbox@example.com", f"203.0.113.{i}"))
    threads = [threading.Thread(target=send, args=(i,)) for i in range(12)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert out.count(200) == acc.INBOX_PER_HOUR and out.count(429) == 12 - acc.INBOX_PER_HOUR
    assert len(stored(data)["inbox_hour"]["inbox@example.com"]) == acc.INBOX_PER_HOUR


GUESSER = """
import json, sys
sys.path.insert(0, sys.argv[1])
from types import SimpleNamespace
from fastapi import HTTPException
from djai.lean.web import accounts as acc
data, first, n, now = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5])
m = acc.Accounts(data, SimpleNamespace(), lambda: now, lambda d, l: "")
out = []
for i in range(first, first + n):
    try:
        m.check_code("victim@example.com", "000000", "198.51.%d.7" % i, ("signin",), "b%d" % i)
        out.append(200)
    except HTTPException as exc:
        out.append(exc.status_code)
print(json.dumps(out))
"""


def test_guesses_from_separate_processes_share_one_cap(two):
    data, clock, m = two
    for i in range(45):
        m.issue(EMAIL, "signin", f"b{i}")
    env_ = {**os.environ, "PYTHONUTF8": "1"}
    procs = [subprocess.Popen([sys.executable, "-c", GUESSER, SRC, str(data), str(15 * k), "15", str(clock.t)],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env_)
             for k in range(3)]
    results = []
    for p in procs:
        out, err = p.communicate(timeout=240)
        assert p.returncode == 0, err
        results += json.loads(out)
    assert results.count(400) == acc.LOCK_WRONG and results.count(429) == 45 - acc.LOCK_WRONG
    assert len(stored(data)["wrong_day"][EMAIL]) == acc.LOCK_WRONG and len(stored(data)["email_lock"][EMAIL]) == 1


# ---------------------------------------------------------------- decoys


def test_an_email_without_an_account_does_the_same_work_as_one_with(env, monkeypatch):  # noqa: F811
    client, app, clock, mail = env
    sign_up_fully(client, mail)
    accounts = app.state.accounts
    client.post("/api/auth/signout", json={})
    writes, hashes = [], []
    real_write, real_hash = statefile.StateFile.write, acc.Accounts._code_hash
    monkeypatch.setattr(statefile.StateFile, "write", lambda self, d: writes.append(1) or real_write(self, d))
    monkeypatch.setattr(acc.Accounts, "_code_hash", lambda self, *a: hashes.append(1) or real_hash(self, *a))

    def run(email):
        other = TestClient(app, base_url="https://testserver")
        other.get("/")
        other.headers["X-CSRF-Token"] = other.cookies.get(security.CSRF_COOKIE)
        writes.clear(), hashes.clear()
        sent = len(stored(accounts.data_dir)["inbox_hour"].get(email, ()))
        assert other.post("/api/auth/signin", json={"email": email}).status_code == 202
        assert len(stored(accounts.data_dir)["inbox_hour"][email]) == sent + 1          # the send counts either way
        bound = other.cookies.get(acc.BIND_COOKIE)
        key = f"{email}|signin|{acc.sha(bound)}"
        entry = stored(accounts.data_dir)["codes"][key]
        n_writes, n_hashes = len(writes), len(hashes)
        guess = status_of(accounts.check_code, email, "000000", "198.51.100.3", ("signin",), bound)
        return entry, n_writes, n_hashes, guess, len(writes), len(hashes)

    known = run("layla@example.com")
    unknown = run("nobody@example.com")
    (e1, *rest1), (e2, *rest2) = known, unknown
    assert set(e1) == set(e2) == {"purpose", "hash", "expires", "tries", "payload"}
    assert e1["purpose"] == e2["purpose"] == "signin" and e1["payload"] is None and e2["payload"] is None
    assert e1["expires"] == e2["expires"] and e1["tries"] == e2["tries"] == 0
    assert rest1 == rest2 and rest1[2] == 400                          # same writes, same HMACs, same refusal
    state = stored(accounts.data_dir)
    for email in ("layla@example.com", "nobody@example.com"):          # and both counted the guess
        assert len(state["wrong_per_email"][email]) == 1


# ---------------------------------------------------------------- a file that is missing or cannot be trusted


def test_a_missing_file_is_an_empty_state_and_is_not_created_by_a_read(tmp_path):
    clock = Clock()
    m = manager(tmp_path, clock)
    assert status_of(verify, m, "123456", "b") == 400
    assert not (tmp_path / "accounts" / acc.STATE_FILE).exists()          # nothing owed, nothing counted, nothing written
    code = m.issue(EMAIL, "signin", "b")
    (tmp_path / "accounts" / acc.STATE_FILE).unlink()          # lost (a restore, an operator)
    assert status_of(verify, m, code, "b") == 400          # gone with it: a new code is asked for
    assert status_of(m.limit_sends, EMAIL, "203.0.113.1") == 200


BAD = {
    "garbage": b"\x00\xff not json",
    "truncated": b'{"v": 1, "codes": {"x": {"purpose": "sig',
    "an array": b"[]",
    "wrong version": json.dumps({"v": 2, "codes": {}, "opened": {}, "wrong_per_email": {}, "wrong_known": {},
                                 "inbox_hour": {}, "inbox_day": {}}).encode(),
    "missing counters": json.dumps({"v": 1, "codes": {}, "opened": {}}).encode(),
    "a code without its hash": json.dumps({"v": 1, "codes": {"k": {"purpose": "signin", "expires": 9e9, "tries": 0}},
                                           "opened": {}, "wrong_per_email": {}, "wrong_known": {}, "inbox_hour": {},
                                           "inbox_day": {}}).encode(),
    "a counter of strings": json.dumps({"v": 1, "codes": {}, "opened": {}, "wrong_per_email": {"a": ["x"]},
                                        "wrong_known": {}, "inbox_hour": {}, "inbox_day": {}}).encode(),
}


@pytest.mark.parametrize("name", BAD)
def test_a_damaged_file_fails_closed_and_recovers(two, caplog, name):
    data, clock, m = two
    code = m.issue(EMAIL, "signin", "b")
    (data / "accounts" / acc.STATE_FILE).write_bytes(BAD[name])
    other = manager(data, clock)
    with caplog.at_level("ERROR"):
        assert status_of(verify, other, code, "b") == 400          # the right code does not get in
    assert any("ALERT" in r.getMessage() for r in caplog.records)
    assert "not json" not in caplog.text and "purpose" not in caplog.text          # the content is never logged
    assert stored(data)["codes"] == {}          # replaced by a sound, empty state
    fresh = other.issue(EMAIL, "signin", "b")          # and sign-in works again
    assert verify(other, fresh, "b")[0] == "signin"


def test_a_damaged_file_does_not_reset_this_processs_guess_counter(two):
    data, clock, m = two
    for i in range(acc.LOCK_WRONG):
        m.issue(EMAIL, "signin", f"b{i}")
        assert status_of(verify, m, "000000", f"b{i}", ip=f"198.51.{i}.7") == 400
    (data / "accounts" / acc.STATE_FILE).write_bytes(b"{")
    code = m.issue(EMAIL, "signin", "late")
    assert status_of(verify, m, code, "late", ip="198.51.200.7") == 429          # not even the right code: still locked
    assert len(stored(data)["wrong_day"][EMAIL]) == acc.LOCK_WRONG and stored(data)["email_lock"][EMAIL]


def test_a_file_that_cannot_be_read_refuses_instead_of_letting_a_guess_through(two, monkeypatch):
    data, clock, m = two
    code = m.issue(EMAIL, "signin", "b")

    def unreadable(self):
        raise PermissionError("share offline")
    monkeypatch.setattr(statefile.StateFile, "read", unreadable)
    assert status_of(verify, m, code, "b") == 503
    assert status_of(m.issue, EMAIL, "signin", "b2") == 503
    monkeypatch.undo()
    assert verify(m, code, "b")[0] == "signin"          # nothing was lost or burnt meanwhile


def test_a_failed_write_refuses_leaves_the_old_file_and_no_temp_file(two, monkeypatch):
    data, clock, m = two
    code = m.issue(EMAIL, "signin", "b")
    before = (data / "accounts" / acc.STATE_FILE).read_bytes()

    def broken(src, dst):
        raise OSError("disk full")
    monkeypatch.setattr("djai.lean.web.util.os.replace", broken)
    assert status_of(verify, m, "000000", "b") == 503          # the guess could not be recorded: refused
    monkeypatch.undo()
    assert (data / "accounts" / acc.STATE_FILE).read_bytes() == before          # atomic: the old file, whole
    assert sorted(p.name for p in (data / "accounts").iterdir()) == [acc.STATE_FILE, "signin_state.lock"]
    assert verify(m, code, "b")[0] == "signin"


def test_deleting_an_account_drops_its_pending_codes_from_the_file(env):  # noqa: F811
    client, app, clock, mail = env
    sign_up_fully(client, mail)
    accounts = app.state.accounts
    accounts.issue("layla@example.com", "signin", "another-browser")          # a code owed to someone else
    assert client.post("/api/account/delete/start").status_code == 200
    assert len([k for k in stored(accounts.data_dir)["codes"] if k.startswith("layla@example.com|")]) == 2
    r = client.post("/api/account/delete", json={"code": code_in(mail, "layla@example.com")})
    assert r.status_code == 200 and r.json()["deleted"]
    assert not [k for k in stored(accounts.data_dir)["codes"] if k.startswith("layla@example.com|")]


# ---------------------------------------------------------------- purge, caps, quarantine, leftovers, mode

PENDING = {"name": "Layla Haddad", "phone": "+971501234567", "dob": "1990-05-17", "ip": "203.0.113.9"}


def test_an_expired_pending_sign_up_is_gone_after_a_purge_without_any_request(two):
    data, clock, m = two
    m.issue(EMAIL, "signup", "b", PENDING)
    assert "Layla Haddad" in raw(data)
    clock.t += acc.CODE_TTL_S - 1
    acc.purge_expired(data, clock)          # what the tick job calls: no Accounts of the web app, no sign-in request
    assert "Layla Haddad" in raw(data)          # not expired yet: kept
    clock.t += 1
    acc.purge_expired(data, clock)
    text = raw(data)
    assert stored(data)["codes"] == {} and "Layla" not in text and "+9715" not in text and "203.0.113.9" not in text


def test_a_purge_drops_old_openings_and_counter_events_and_writes_nothing_when_nothing_changed(two, monkeypatch):
    data, clock, m = two
    with m._state():
        m.inbox_hour.try_add(EMAIL, clock.t, 5)
        m.wrong_per_email.try_add(EMAIL, clock.t, 20)
        m._opened["x"] = {"_at": clock.t}
    writes = []
    real = statefile.StateFile.write
    monkeypatch.setattr(statefile.StateFile, "write", lambda self, d: writes.append(1) or real(self, d))
    acc.purge_expired(data, clock)
    assert writes == []
    clock.t += 3601
    acc.purge_expired(data, clock)
    state = stored(data)
    assert writes == [1] and state["inbox_hour"] == {} and state["wrong_per_email"] == {} and state["opened"] == {}


def test_a_purge_with_no_state_file_creates_none(tmp_path):
    acc.purge_expired(tmp_path, Clock())
    assert not (tmp_path / "accounts" / acc.STATE_FILE).exists()


def test_start_purges_what_expired_while_the_app_slept(two):
    data, clock, m = two
    m.issue(EMAIL, "signup", "b", PENDING)
    clock.t += 3 * 86400
    later = manager(data, clock)
    later.settings = SimpleNamespace(cleanup_interval_s=0, production=False)
    later.start()
    assert stored(data)["codes"] == {} and "Layla" not in raw(data)


def test_the_accounts_thread_purges_every_round(two, monkeypatch):
    data, clock, m = two
    m.settings = SimpleNamespace(cleanup_interval_s=1, production=False)
    monkeypatch.setattr(acc, "PURGE_S", 0.05)
    m.issue(EMAIL, "signup", "b", PENDING)
    m.start()
    try:
        clock.t += acc.CODE_TTL_S
        for _ in range(200):
            if "Layla" not in raw(data):
                break
            threading.Event().wait(0.05)
        assert "Layla" not in raw(data)
    finally:
        m.stop()


def test_a_full_state_refuses_new_codes_with_an_alert_and_old_codes_still_verify(two, monkeypatch, caplog):
    data, clock, m = two
    monkeypatch.setattr(acc, "MAX_CODES", 3)
    codes = [m.issue(EMAIL, "signin", f"b{i}") for i in range(3)]
    with caplog.at_level("ERROR"):
        assert status_of(m.issue, EMAIL, "signin", "b3") == 503
        assert status_of(m.issue, EMAIL, "signin", "b4") == 503
        assert status_of(m.limit_sends, "other@example.com", "203.0.113.1", new_code=True) == 503
    assert sum("ALERT" in r.getMessage() and "full" in r.getMessage() for r in caplog.records) == 1          # once a minute
    assert len(stored(data)["codes"]) == 3
    assert "other@example.com" not in stored(data)["inbox_hour"]          # the refusal spent no inbox slot
    assert verify(m, codes[0], "b0")[0] == "signin"          # what is owed still works
    assert m.issue(EMAIL, "signin", "b3")                   # and a freed place is taken at once
    clock.t += acc.CODE_TTL_S                                # expiry frees room without any purge
    assert m.issue(EMAIL, "signin", "b9")


def test_a_state_past_its_size_refuses_new_codes(two, monkeypatch):
    data, clock, m = two
    m.issue(EMAIL, "signup", "b", {**PENDING, "pad": "x" * 5000})
    monkeypatch.setattr(acc, "MAX_STATE_BYTES", 4000)
    assert status_of(m.issue, EMAIL, "signin", "b2") == 503
    clock.t += acc.CODE_TTL_S
    assert m.issue(EMAIL, "signin", "b2")


def test_a_damaged_file_is_kept_aside_for_a_day_then_removed(two):
    data, clock, m = two
    m.issue(EMAIL, "signup", "b", PENDING)
    good = (data / "accounts" / acc.STATE_FILE).read_bytes()
    (data / "accounts" / acc.STATE_FILE).write_bytes(good[:-20])          # torn
    other = manager(data, clock)
    assert status_of(verify, other, "123456", "b") == 400
    [aside] = list((data / "accounts").glob(acc.STATE_FILE + ".corrupt-*"))
    assert aside.name.endswith(str(int(clock.t))) and aside.read_bytes() == good[:-20]
    assert stored(data)["codes"] == {}          # and a sound file is in place
    clock.t += acc.CORRUPT_KEEP_S - 1
    acc.purge_expired(data, clock)
    assert aside.exists()
    clock.t += 1
    acc.purge_expired(data, clock)
    assert not aside.exists()


def test_stale_temp_files_are_removed_at_start_and_other_files_are_left(two):
    data, clock, m = two
    m.issue(EMAIL, "signup", "b", PENDING)
    folder = data / "accounts"
    for name in (acc.STATE_FILE + ".4242.17.tmp", acc.STATE_FILE + ".9.9.tmp"):
        (folder / name).write_text('{"codes": {"k": {"payload": {"name": "Layla"}}}}', encoding="utf-8")
    (folder / "other.tmp").write_text("keep", encoding="utf-8")
    later = manager(data, clock)
    later.settings = SimpleNamespace(cleanup_interval_s=0, production=False)
    later.start()
    assert sorted(p.name for p in folder.iterdir()) == ["other.tmp", acc.STATE_FILE, "signin_state.lock"]


@pytest.mark.skipif(os.name == "nt", reason="POSIX file modes")
def test_the_state_file_is_private_to_the_service(two):
    data, clock, m = two
    m.issue(EMAIL, "signup", "b", PENDING)
    m.issue(EMAIL, "signin", "b2")          # a replace, not only the first create
    assert (data / "accounts" / acc.STATE_FILE).stat().st_mode & 0o777 == 0o600


@pytest.mark.skipif(os.name == "nt", reason="POSIX file modes")
def test_a_file_kept_aside_is_private_whatever_mode_it_had(two):
    data, clock, m = two
    m.issue(EMAIL, "signup", "b", PENDING)
    path = data / "accounts" / acc.STATE_FILE
    path.write_bytes(b"{")
    path.chmod(0o644)
    status_of(verify, manager(data, clock), "123456", "b")
    [aside] = list(path.parent.glob(acc.STATE_FILE + ".corrupt-*"))
    assert aside.stat().st_mode & 0o777 == 0o600


# ---------------------------------------------------------------- a full state never blocks a customer


def test_the_deletion_code_is_issued_when_the_state_is_full(two, monkeypatch):
    data, clock, m = two
    monkeypatch.setattr(acc, "MAX_CODES", 2)
    for i in range(2):
        m.issue(EMAIL, "signin", f"b{i}")
    assert status_of(m.issue, EMAIL, "signin", "late") == 503
    m.limit_sends("customer@example.com", "203.0.113.5")          # as the delete route calls it: no room check
    assert m.issue("customer@example.com", "delete", "A-1")
    assert f"customer@example.com|delete|{acc.sha('A-1')}" in stored(data)["codes"]


def open_document(client, doc="terms"):
    r = client.get(f"/api/auth/open/{doc}", follow_redirects=False)
    assert r.status_code == 303
    return r


def fresh_browser(app):
    client = TestClient(app, base_url="https://testserver")
    client.get("/")
    return client


def test_a_flood_of_document_opens_cannot_refuse_sign_in(env, monkeypatch):  # noqa: F811
    _, app, _, _ = env
    accounts = app.state.accounts
    monkeypatch.setattr(acc, "MAX_STATE_BYTES", 1500)          # a few openings are far past it; only codes and counters count
    for _ in range(8):
        open_document(fresh_browser(app))
    assert len(stored(accounts.data_dir)["opened"]) == 8 and len(raw(accounts.data_dir)) > acc.MAX_STATE_BYTES
    accounts.limit_sends("someone@example.com", "203.0.113.7", new_code=True)
    assert accounts.issue("someone@example.com", "signin", "b")


def test_opened_documents_have_their_own_cap_and_the_oldest_goes(env, monkeypatch):  # noqa: F811
    _, app, clock, _ = env
    accounts = app.state.accounts
    monkeypatch.setattr(acc, "MAX_OPENED", 3)
    browsers = []
    for _ in range(5):
        clock.t += 1
        browsers.append(fresh_browser(app))
        open_document(browsers[-1])
    kept = stored(accounts.data_dir)["opened"]
    assert len(kept) == 3
    assert {acc.sha(b.cookies.get(acc.OPENED_COOKIE)) for b in browsers[2:]} == set(kept)          # the three newest


def test_opening_a_document_always_redirects_when_the_state_is_full(env, monkeypatch):  # noqa: F811
    _, app, _, _ = env
    accounts = app.state.accounts
    monkeypatch.setattr(acc, "MAX_CODES", 1)
    accounts.issue(EMAIL, "signin", "b")
    assert status_of(accounts.issue, EMAIL, "signin", "b2") == 503          # full
    response = open_document(fresh_browser(app), "privacy")
    assert response.headers["location"] == "/privacy" and acc.OPENED_COOKIE in response.headers["set-cookie"]
