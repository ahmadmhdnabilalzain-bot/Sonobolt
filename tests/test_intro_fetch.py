"""tools/stemtrain/intro_fetch.py: share-link kinds, audio collection (zips included) and the upload through intro_inputs. No network, no real audio."""
import json
import socket
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "stemtrain"))
import intro_fetch as F  # noqa: E402
import intro_inputs as II  # noqa: E402


@pytest.mark.parametrize("url,kind", [
    ("https://drive.google.com/file/d/1AbC/view?usp=sharing", "gdrive-file"),
    ("https://drive.google.com/open?id=1AbC", "gdrive-file"),
    ("https://drive.google.com/drive/folders/1XyZ?usp=sharing", "gdrive-folder"),
    ("https://drive.google.com/drive/u/0/folders/1XyZ", "gdrive-folder"),
    ("https://www.dropbox.com/scl/fo/abc/xyz?rlkey=k&dl=0", "dropbox"),
    ("https://www.dropbox.com/s/abc/songs.zip?dl=0", "dropbox"),
    ("https://www.dropbox.com/t/AbCdEfGh123", "dropbox-transfer"),
    ("https://dropbox.com/t/AbCdEfGh123?utm=x", "dropbox-transfer"),
    ("https://1drv.ms/u/s!AbCdEf", "onedrive"),
    ("https://onedrive.live.com/?id=1&cid=2", "onedrive"),
    ("https://contoso-my.sharepoint.com/:u:/g/personal/x/y", "onedrive"),
    ("https://wetransfer.com/downloads/abc/def", "wetransfer"),
    ("https://we.tl/t-abc123", "wetransfer"),
    ("https://example.com/songs.zip", "direct"),
    ("https://cdn.example.org/a/b/song.mp3?token=1", "direct"),
])
def test_kind_of(url, kind):
    assert F.kind_of(url) == kind


@pytest.mark.parametrize("bad", ["", "not a url", "http://example.com/a.zip", "ftp://x/y.zip", "file:///etc/passwd", "https://", "//example.com/a.zip"])
def test_only_https_links_are_taken(bad):
    with pytest.raises(SystemExit, match="https"):
        F.kind_of(bad)


def test_dropbox_is_forced_to_dl_1_and_keeps_its_key():
    u = F.dropbox_direct("https://www.dropbox.com/scl/fo/abc/xyz?rlkey=k1&dl=0&st=zz")
    assert "dl=1" in u and "dl=0" not in u and "rlkey=k1" in u and u.startswith("https://www.dropbox.com/scl/fo/abc/xyz?")
    assert F.dropbox_direct("https://www.dropbox.com/s/abc/songs.zip").endswith("?dl=1")


def test_onedrive_share_link_becomes_the_shares_api_download():
    import base64
    link = "https://1drv.ms/u/s!AbCdEf"
    u = F.onedrive_direct(link)
    assert u.startswith("https://api.onedrive.com/v1.0/shares/u!") and u.endswith("/root/content")
    enc = u.split("u!")[1].split("/")[0]
    assert base64.urlsafe_b64decode(enc + "=" * (-len(enc) % 4)).decode() == link and "=" not in enc


def test_wetransfer_fails_clearly_before_anything_is_downloaded(tmp_path):
    with pytest.raises(SystemExit, match="WeTransfer.*Google Drive, Dropbox or OneDrive"):
        F.download("https://we.tl/t-abc", tmp_path / "x", "wetransfer")


def test_direct_links_into_the_runners_own_network_are_refused():
    def resolve_to(ip):
        return lambda host, port, proto=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443))]
    for ip in ("127.0.0.1", "10.1.2.3", "169.254.169.254", "192.168.0.9", "0.0.0.0"):
        with pytest.raises(SystemExit, match="non-public"):
            F.refuse_private_host("https://evil.example/a.zip", resolve_to(ip))
    F.refuse_private_host("https://cdn.example.org/a.zip", resolve_to("93.184.216.34"))


def test_download_commands_are_https_only_size_capped_and_use_gdown_for_drive(tmp_path):
    calls = []

    def runner(cmd, capture_output=True, text=True):
        calls.append(cmd)
        if cmd[0] == "curl":
            Path(cmd[cmd.index("--output-dir") + 1], "songs.zip").write_bytes(b"PK")
        return subprocess.CompletedProcess(cmd, 0, "", "")
    pub = lambda host, port, proto=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]  # noqa: E731
    F.download("https://drive.google.com/drive/folders/1Xy", tmp_path / "a", "gdrive-folder", runner=runner)
    F.download("https://drive.google.com/file/d/1Ab/view", tmp_path / "b", "gdrive-file", runner=runner)
    F.download("https://www.dropbox.com/s/a/songs.zip?dl=0", tmp_path / "c", "dropbox", runner=runner)
    F.download("https://cdn.example.org/a.zip", tmp_path / "d", "direct", max_gb=2, runner=runner, resolve=pub)
    assert calls[0][:3] == ["gdown", "--folder", "--remaining-ok"] and calls[1][:2] == ["gdown", "--fuzzy"]
    for c in calls[2:]:
        assert c[0] == "curl" and "=https" in c and "--max-filesize" in c and "-OJ" in c
    assert str(2 << 30) in calls[3] and calls[2][-1].endswith("dl=1")
    failing = lambda cmd, capture_output=True, text=True: subprocess.CompletedProcess(cmd, 22, "", "403 Forbidden")  # noqa: E731
    with pytest.raises(SystemExit, match="curl failed .22.: 403"):
        F.download("https://cdn.example.org/a.zip", tmp_path / "e", "direct", runner=failing, resolve=pub)


def make_zip(path: Path, members: dict):
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in members.items():
            zf.writestr(name, data)


def test_collect_keeps_only_audio_from_folders_and_zips_and_skips_unsafe_members(tmp_path):
    raw, stage = tmp_path / "raw", tmp_path / "stage"
    (raw / "sub").mkdir(parents=True)
    (raw / "a.mp3").write_bytes(b"A")
    (raw / "sub" / "b.FLAC").write_bytes(b"B")
    (raw / "cover.jpg").write_bytes(b"x")
    (raw / "notes.txt").write_bytes(b"x")
    make_zip(raw / "pack.zip", {"x/c.wav": b"C", "x/d.ogg": b"D", "x/readme.md": b"r", "__MACOSX/x/._c.wav": b"junk",
                                "../evil.mp3": b"E", "/abs/f.mp3": b"F", "dup/a.mp3": b"A2"})
    inner = tmp_path / "inner.zip"
    make_zip(inner, {"deep/e.m4a": b"E1"})
    make_zip(raw / "outer.zip", {"inner.zip": inner.read_bytes()})
    (raw / "broken.zip").write_bytes(b"not a zip")
    ignored = []
    got = F.collect(raw, stage, ignored=ignored)
    names = sorted(p.name for p in got)
    assert names == ["a-2.mp3", "a.mp3", "b.FLAC", "c.wav", "d.ogg", "e.m4a"]
    assert sorted(p.name for p in stage.iterdir()) == names and not any("evil" in n or n == "f.mp3" for n in names)
    assert {"cover.jpg", "notes.txt", "readme.md", "broken.zip"} <= set(ignored)
    assert all(p.parent == stage for p in got)


def test_safe_member():
    assert F.safe_member("a/b.mp3") and F.safe_member("b.mp3")
    for bad in ("../a.mp3", "a/../../b.mp3", "/etc/a.mp3", "..\\a.mp3", "C:\\x\\a.mp3", ""):
        assert not F.safe_member(bad), bad


class FakeGh:
    def __init__(self):
        self.calls, self.uploaded = [], []

    def __call__(self, cmd, capture_output=True, text=True, check=False):
        self.calls.append(cmd)
        sub, rc = cmd[1:3], 0
        if sub[0] == "api" and "/releases?" in cmd[2]:
            out = "[]"          # no release yet
        elif sub == ["release", "upload"]:
            f = Path(cmd[-1])
            self.uploaded.append((f.name, f.read_bytes()))
        return subprocess.CompletedProcess(cmd, rc, "", "")


def test_fetch_and_upload_reuses_the_intro_inputs_numbering_and_index(tmp_path, capsys):
    def fake_download(url, dest, kind, max_gb):
        dest.mkdir(parents=True)
        (dest / "Zeta.mp3").write_bytes(b"zz" * 10)
        (dest / "alpha.wav").write_bytes(b"aa" * 10)
        make_zip(dest / "more.zip", {"s/Mid.m4a": b"mm" * 10, "s/cover.png": b"p"})
        (dest / "doc.pdf").write_bytes(b"d")
    gh = FakeGh()
    idx = F.fetch_and_upload("https://drive.google.com/drive/folders/1Xy", repo="o/r", downloader=fake_download, runner=gh)
    out = capsys.readouterr().out
    assert "link kind: gdrive-folder" in out and "audio files kept: 3; other files ignored: 2" in out
    assert [(e["order"], e["filename"]) for e in idx["files"]] == [(1, "alpha.wav"), (2, "Mid.m4a"), (3, "Zeta.mp3")]       # intro_inputs' name order
    assert gh.uploaded[-1][0] == II.INDEX and json.loads(gh.uploaded[-1][1])["files"] == idx["files"]
    assert sorted(n for n, _ in gh.uploaded[:-1]) == sorted(e["asset"]["name"] for e in idx["files"])
    assert any(c[1:3] == ["release", "create"] and "--draft" in c for c in gh.calls)
    assert "http" not in out.replace("link kind", "")          # the link itself is not echoed


def test_a_link_with_no_audio_fails_and_uploads_nothing(tmp_path):
    def fake_download(url, dest, kind, max_gb):
        dest.mkdir(parents=True)
        (dest / "a.pdf").write_bytes(b"d")
    gh = FakeGh()
    with pytest.raises(SystemExit, match="no audio files"):
        F.fetch_and_upload("https://example.com/x.zip", repo="o/r", downloader=fake_download, runner=gh)
    assert gh.uploaded == [] and not any(c[1:3] == ["release", "create"] for c in gh.calls)


def test_dry_run_lists_and_touches_no_release(tmp_path):
    def fake_download(url, dest, kind, max_gb):
        dest.mkdir(parents=True)
        (dest / "a.mp3").write_bytes(b"a" * 10)
    gh = FakeGh()
    F.fetch_and_upload("https://example.com/a.mp3", repo="o/r", dry_run=True, downloader=fake_download, runner=gh)
    assert gh.uploaded == [] and not any(c[1:3] in (["release", "create"], ["release", "upload"]) for c in gh.calls)


def test_workflow_takes_the_link_through_the_environment_and_runs_from_main_only():
    wf = (Path(__file__).resolve().parents[1] / ".github/workflows/intro-inputs-fetch.yml").read_text()
    assert "workflow_dispatch" in wf and "contents: write" in wf and "github.ref == 'refs/heads/main'" in wf
    assert 'LINK: ${{ inputs.url }}' in wf and '"$LINK"' in wf
    run_part = wf.split("run: |", 1)[1]
    assert "${{ inputs.url }}" not in run_part and "gdown==" in run_part          # no expansion into the script text; a pinned gdown
    assert "upload-artifact" not in wf


# ---------------------------------------------------------------- Dropbox Transfer links (dropbox.com/t/<id>)
TRANSFER = "https://www.dropbox.com/t/AbCdEfGh123"


def test_transfer_link_gets_dl_1_and_keeps_its_path():
    u = F.dropbox_direct(TRANSFER)
    assert u == "https://www.dropbox.com/t/AbCdEfGh123?dl=1"
    assert F.dropbox_direct(TRANSFER + "?dl=0&foo=1").endswith("foo=1&dl=1")


def test_find_download_urls_reads_plain_escaped_and_html_entity_links_on_dropbox_hosts_only():
    html = (r'<a href="https://www.dropbox.com/t/AbCdEfGh123/zip?dl=1&amp;x=1">x</a>'
            r'<script>{"download_url":"https:\/\/dl.dropboxusercontent.com\/zip_download_get\/Abc?dl=1\u0026t=9"}</script>'
            r'<a href="https://evil.example/zip?dl=1">no</a><a href="https://www.dropbox.com/about">no</a>'
            r'<a href="https://www.dropbox.com/t/other/download">maybe</a>')
    urls = F.find_download_urls(html)
    assert "https://www.dropbox.com/t/AbCdEfGh123/zip?dl=1&x=1" in urls
    assert "https://dl.dropboxusercontent.com/zip_download_get/Abc?dl=1&t=9" in urls
    assert not any("evil.example" in u or u.endswith("/about") for u in urls)
    assert urls[0].lower().count("dl=1") == 1 and "dl=1" in urls[0].lower()          # dl=1 links first


class TransferRunner:
    """A fake curl: the first request (dl=1 on the Transfer link) answers with `first`, later requests with the next answers."""

    def __init__(self, answers):
        self.answers, self.calls = list(answers), []

    def __call__(self, cmd, capture_output=True, text=True):
        self.calls.append(cmd)
        if cmd[0] != "curl":
            return subprocess.CompletedProcess(cmd, 0, "", "")
        kind, payload = self.answers.pop(0) if self.answers else ("fail", None)
        out = Path(cmd[cmd.index("--output-dir") + 1])
        if kind == "fail":
            return subprocess.CompletedProcess(cmd, 22, "", "404")
        out.mkdir(parents=True, exist_ok=True)
        (out / ("transfer.zip" if kind == "zip" else "AbCdEfGh123")).write_bytes(payload)
        return subprocess.CompletedProcess(cmd, 0, "", "")


def real_zip(path: Path, members: dict) -> bytes:
    make_zip(path, members)
    return path.read_bytes()


def test_transfer_dl_1_giving_a_zip_is_taken_as_is(tmp_path):
    z = real_zip(tmp_path / "t.zip", {"Songs/a.mp3": b"A", "Songs/Disc 2/b.flac": b"B"})
    r = TransferRunner([("zip", z)])
    F.download(TRANSFER, tmp_path / "raw", "dropbox-transfer", runner=r)
    assert len(r.calls) == 1 and r.calls[0][-1] == TRANSFER + "?dl=1"
    got = F.collect(tmp_path / "raw", tmp_path / "stage")
    assert sorted(p.name for p in got) == ["a.mp3", "b.flac"] and all(p.parent == tmp_path / "stage" for p in got)          # subfolders flattened


def test_transfer_dl_1_giving_html_falls_back_to_the_download_link_in_the_page(tmp_path):
    z = real_zip(tmp_path / "t.zip", {"x/one.m4a": b"1", "x/y/two.wav": b"2", "x/cover.jpg": b"c"})
    page = (b"<!DOCTYPE html><html><head></head><body><script>"
            rb'{"zip":"https:\/\/www.dropbox.com\/t\/AbCdEfGh123\/zip?dl=1\u0026k=7"}</script></body></html>')
    r = TransferRunner([("html", page), ("zip", z)])
    F.download(TRANSFER, tmp_path / "raw", "dropbox-transfer", runner=r)
    assert len(r.calls) == 2 and r.calls[1][-1] == "https://www.dropbox.com/t/AbCdEfGh123/zip?dl=1&k=7"
    assert [p.name for p in (tmp_path / "raw").iterdir()] == ["transfer.zip"]          # the page itself is gone
    got = F.collect(tmp_path / "raw", tmp_path / "stage")
    assert sorted(p.name for p in got) == ["one.m4a", "two.wav"]


def test_transfer_page_without_a_download_link_fails_with_a_clear_message(tmp_path):
    page = b"<html><body>Sign in to download</body></html>"
    r = TransferRunner([("html", page)])
    with pytest.raises(SystemExit, match="web page and no download link.*shared link.*Google Drive.*direct link to a zip"):
        F.download(TRANSFER, tmp_path / "raw", "dropbox-transfer", runner=r)


def test_transfer_candidates_that_fail_or_give_pages_end_in_the_same_clear_message(tmp_path):
    page = b'<html><a href="https://www.dropbox.com/t/AbCdEfGh123/zip?dl=1">z</a><a href="https://www.dropbox.com/t/AbCdEfGh123/download">d</a></html>'
    r = TransferRunner([("html", page), ("fail", None), ("html", page)])
    with pytest.raises(SystemExit, match=r"no download link was found.*2 candidate link"):
        F.download(TRANSFER, tmp_path / "raw", "dropbox-transfer", runner=r)


def test_transfer_link_end_to_end_through_the_upload_with_flattened_subfolders(tmp_path, capsys):
    z = real_zip(tmp_path / "t.zip", {"Album/01 Intro.mp3": b"i" * 8, "Album/Live/02 Live.flac": b"l" * 8, "Album/info.txt": b"t"})

    def fake_download(url, dest, kind, max_gb):
        assert kind == "dropbox-transfer"
        F.download(url, dest, kind, max_gb, runner=TransferRunner([("zip", z)]))
    gh = FakeGh()
    idx = F.fetch_and_upload(TRANSFER, repo="o/r", downloader=fake_download, runner=gh)
    assert [(e["order"], e["filename"]) for e in idx["files"]] == [(1, "01 Intro.mp3"), (2, "02 Live.flac")]
    assert "link kind: dropbox-transfer" in capsys.readouterr().out
