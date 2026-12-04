"""The review page: self-contained, relative links, no network, notes and playhead wired to the picture's geometry.

Synthetic audio only. The browser test uses the Chromium that Playwright ships and is skipped where it is missing."""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from djai.lean import audio_io, intro_review, intro_review_page  # noqa: E402
from djai.lean.intro_fixtures import intro_case  # noqa: E402
from test_lean_intro_qa import render  # noqa: E402


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    d = tmp_path_factory.mktemp("rev")
    e = render(intro_case("house", 0), n_bars=8)
    rep = {"fx_timeline": [{"name": "riser", "start_s": e.entry_s - 3, "end_s": e.entry_s - 0.2}]}
    data = intro_review.render_edit_review(e, rep, d / "song_review.png")
    audio_io.save_wav(d / "song_edit.wav", e.audio[:int(e.rate * 20)], e.rate)
    html = intro_review_page.write_review_page(data, d / "song_review.png", d / "song_edit.wav", d / "song_review.html",
                                               title="Song One", status="ok", tier="club")
    return d, e, data, html


def payload(html: Path) -> dict:
    m = re.search(r'<script id="data" type="application/json">(.*?)</script>', html.read_text(), re.S)
    return json.loads(m.group(1))


def test_page_is_self_contained_with_relative_audio_and_picture(built):
    d, e, data, html = built
    text = html.read_text()
    p = payload(html)
    assert p["audio"] == "song_edit.wav" and p["png"] == "song_review.png" and p["tier"] == "club"
    assert not re.search(r"https?://", text) and "<link" not in text and "src=\"//" not in text
    for banned in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "import("):
        assert banned not in text
    assert "function audibleTime" in text and "createLatencyProbe" in text       # the site player's clock, inlined
    assert "export " not in text.split('<script>')[1]
    assert (d / "song_review.json").is_file()


def test_payload_carries_the_pictures_geometry_and_counter(built):
    _, e, data, html = built
    p = payload(html)
    assert p["geometry"]["panels"] == data["geometry"]["panels"] and len(p["geometry"]["panels"]) == 3
    assert p["switch_s"] == data["switch_s"]
    assert [c[1] for c in p["counter"] if abs(c[0] - e.beats[32]) < 1e-3] == ["9.1"]
    assert p["summary"]["effects"] == ["riser"]
    assert "loudness" not in p                                                  # arrays stay out of the page


def test_title_is_escaped(built, tmp_path):
    _, _, data, _ = built
    h = intro_review_page.write_review_page(data, tmp_path / "a.png", tmp_path / "a.wav", tmp_path / "x_review.html",
                                            title='<b>"hi"</b> </script>')
    t = h.read_text()
    assert "<b>" not in t.split("<title>")[1].split("</title>")[0]
    assert t.count("</script>") == 2                                            # data and page script: the title cannot close one


def test_index_lists_every_song_refused_first_and_escapes(built, tmp_path):
    _, _, data, _ = built
    for name, status, tier in (("b_song", "ok", "club"), ("a_song", "refused", None), ("c<x>", "ok", "hype")):
        intro_review_page.write_review_page(data, tmp_path / "p.png", tmp_path / "p.wav", tmp_path / f"{name}_review.html",
                                            title=name, status=status, tier=tier)
    idx = intro_review_page.write_index(tmp_path).read_text()
    assert idx.index("a_song") < idx.index("b_song") < idx.index("c&lt;x&gt;")
    assert 'href="a_song_review.html"' in idx and ">hype<" in idx and ">-<" in idx and not re.search(r"https?://", idx)
    empty = tmp_path / "empty"
    empty.mkdir()
    assert "no songs yet" in intro_review_page.write_index(empty).read_text()


def test_browser_click_seeks_playhead_follows_and_notes_download(built):
    pw = pytest.importorskip("playwright.sync_api")
    d, e, data, html = built
    g = data["geometry"]["panels"]
    with pw.sync_playwright() as p:
        exe = "/opt/pw-browsers/chromium"
        b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"],
                              **({"executable_path": exe} if Path(exe).exists() else {}))
        pg = b.new_page(viewport={"width": 1600, "height": 1000}, accept_downloads=True)
        errors = []
        pg.on("pageerror", lambda x: errors.append(str(x)))
        pg.on("request", lambda r: errors.append("net " + r.url) if not r.url.startswith("file:") else None)
        pg.goto(html.as_uri())
        pg.wait_for_function("document.getElementById('img').complete && document.getElementById('a').readyState >= 1")
        box = pg.locator("#img").bounding_box()
        zoom = g[1]
        want = 5.0
        x = box["x"] + (zoom["left_px"] + (want - zoom["t0"]) / (zoom["t1"] - zoom["t0"]) * (zoom["right_px"] - zoom["left_px"])) / data["geometry"]["width_px"] * box["width"]
        y = box["y"] + (zoom["top_px"] + 20) / data["geometry"]["height_px"] * box["height"]
        pg.mouse.click(x, y)
        pg.wait_for_timeout(300)
        t = pg.evaluate("document.getElementById('a').currentTime")
        assert abs(t - want) < 0.25                                             # a pixel on the zoom is ~5 ms; playback moved on a little
        heads = pg.evaluate("[...document.querySelectorAll('.ph')].map(h => h.style.display)")
        assert heads[1] == "block"
        pg.fill("#txt", "kick late here")
        pg.click("#add")
        with pg.expect_download() as dl:
            pg.click("#dl")
        doc = json.loads(Path(dl.value.path()).read_text())
        assert dl.value.suggested_filename == "song_notes.json"
        assert doc["notes"][0]["text"] == "kick late here" and 4.5 < doc["notes"][0]["t_s"] < 6.5 and doc["notes"][0]["bar_beat"]
        assert not errors, errors
        b.close()
