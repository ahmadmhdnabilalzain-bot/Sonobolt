"""The mix link under stream-only playback (DJAI-334): Range support, no-store, and what counts as a play."""
from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from djai.lean.web.routes.mixes import _starts_a_play  # noqa: E402
from test_lean_web_notices import Clock, delivered, make  # noqa: E402


@pytest.mark.parametrize("header,counts", [
    (None, True), ("bytes=0-", True), ("bytes=0-  ", True), ("BYTES=0-", True),
    ("bytes=0-1", False), ("bytes=0-99", False), ("bytes=100-", False), ("bytes=-500", False),
    ("bytes=0-1,5-9", False), ("garbage", False), ("", False),
])
def test_only_a_whole_fetch_start_counts_as_a_play(header, counts):
    assert _starts_a_play(header) is counts


def test_range_is_supported_answers_206_and_a_probe_is_not_a_download(tmp_path):
    client, mgr = make(tmp_path, Clock())
    with client:
        jid, link = delivered(client, mgr, tmp_path)
        probe = client.get(link, headers={"Range": "bytes=0-1"})
        assert probe.status_code == 206
        assert len(probe.content) == 2
        assert probe.headers["accept-ranges"] == "bytes"
        assert probe.headers["content-range"].startswith("bytes 0-1/")
        assert "downloads" not in mgr._jobs[jid]                      # the probe did not count
        assert client.get(link, headers={"Range": "bytes=5-9"}).status_code == 206
        assert "downloads" not in mgr._jobs[jid]                      # nor did a seek
        first = client.get(link, headers={"Range": "bytes=0-"})
        assert first.status_code == 206 and first.headers["accept-ranges"] == "bytes"
        assert mgr._jobs[jid]["downloads"]["count"] == 1              # the element's first fetch is one play
        assert client.get(link).status_code == 200
        assert mgr._jobs[jid]["downloads"]["count"] == 2


def test_the_mix_is_never_cached_and_never_indexed(tmp_path):
    client, mgr = make(tmp_path, Clock())
    with client:
        _jid, link = delivered(client, mgr, tmp_path)
        for headers in ({}, {"Range": "bytes=0-1"}):
            r = client.get(link, headers=headers)
            assert "no-store" in r.headers["cache-control"]
            assert r.headers["x-robots-tag"] == "noindex" and r.headers["referrer-policy"] == "no-referrer"
