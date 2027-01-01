"""The one page the owner opens: what is on it and in what order, in plain words, under 16 MB, and playing on a phone-sized
screen in a browser. Made sounds, no song."""
import html
import json
import re
import shutil
import subprocess

import numpy as np
import pytest

from djai.lean.producer import owner_page

RATE = 44100


def tone(seconds, hz=440.0, amp=0.2):
    t = np.arange(int(seconds * RATE)) / RATE
    return np.stack([amp * np.sin(2 * np.pi * hz * t)] * 2, axis=1).astype(np.float32)


def noise(seconds):
    return (0.2 * np.random.default_rng(1).standard_normal((int(seconds * RATE), 2))).astype(np.float32)          # MP3's hardest case


def built(tmp_path, long=8.0, **changes):
    args = {"number": 21, "rate": RATE,
            "sounds": {"remix": noise(long), "singer": tone(4), "before": tone(2, 330), "after": tone(2, 392), "instrumental": noise(long)},
            "midis": {"Melody notes": b"MThd-one", "The singer's melody notes": b"MThd-two"},
            "keys": {"original": ("G minor", 125.0, False), "remix": ("G minor", 125.0, False)},
            "melody": "The melody in the drop is the song's own recording.",
            "picture": '<svg role="img" aria-label="the melody"></svg>', **changes}
    got = owner_page.make(tmp_path / "page.html", **args)
    return (tmp_path / "page.html").read_text(encoding="utf-8"), got


def words(page):
    """What he reads: the page without its sounds, styles and scripts."""
    page = re.sub(r"<(style|script|svg)\b.*?</\1>", " ", page, flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())


def test_the_page_holds_all_in_the_order_asked(tmp_path):
    page, _ = built(tmp_path)
    text = words(page)
    order = ["Song 21", "Measured:", "Not judged", "The whole remix", "The singer over the new beat", "The melody", "Melody notes",
             "Before", "After", "Key and tempo", "Instrumental"]
    assert [text.index(x) for x in order] == sorted(text.index(x) for x in order), text
    assert page.count("<audio controls") == 5 and page.count("data:audio/mpeg;base64,") == 5 and page.count("data:audio/midi;base64,") == 2
    assert "G minor" in text and "125" in text and "song's own recording" in text


def test_he_reads_plain_words_and_no_file_name_or_internal_word(tmp_path):
    page, _ = built(tmp_path)
    text = words(page).lower()
    for word in (".mp3", ".mid", ".flac", ".json", "stem", "score", "producer", "render", "delivery", "commit", "sha", "dbfs", "lufs"):
        assert word not in text, word
    assert not re.search(r"\b[0-9a-f]{8,}\b", text) and 'src="http' not in page and "<link" not in page


def test_a_key_the_reader_was_not_sure_of_is_said_plainly(tmp_path):
    page, _ = built(tmp_path, keys={"original": ("G minor", 125.0, False), "remix": ("A minor", 128.0, True)})
    assert "A minor (not certain)" in words(page)


def test_without_a_singer_or_an_instrumental_the_page_says_so_instead(tmp_path):
    page, _ = built(tmp_path, sounds={"remix": noise(4), "singer": None, "before": tone(2), "after": tone(2), "instrumental": None})
    assert page.count("<audio controls") == 3 and "There is no instrumental" in words(page)


def test_a_full_length_song_stays_under_16_mb_with_the_remix_at_a_high_rate(tmp_path):
    page, got = built(tmp_path, long=284.0)                                  # the length of the rehearsal's remix
    size = (tmp_path / "page.html").stat().st_size
    assert size == got["bytes"] and size < 16_000_000, size
    assert got["remix_kbps"] >= 192 and got["instrumental_kbps"] >= 96


def test_an_instrumental_that_cannot_fit_is_left_to_the_folder_and_said(tmp_path):
    page, got = built(tmp_path, sounds={"remix": noise(620), "singer": None, "before": tone(2), "after": tone(2), "instrumental": noise(620)})
    assert (tmp_path / "page.html").stat().st_size < 16_000_000 and got["instrumental_kbps"] is None
    assert "too long to sit on this page" in words(page)


# ------------------------------------------------------------------ on a phone
DRIVE = """
const { chromium, devices } = require('playwright');
(async () => {
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ ...devices['Pixel 5'] })).newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  await page.goto('file://' + process.argv[2]);
  const lengths = await page.$$eval('audio', async all => Promise.all(all.map(a => new Promise(done => {
    const now = () => done(a.duration);
    if (a.readyState >= 1) now(); else { a.addEventListener('loadedmetadata', now); a.load(); setTimeout(() => done(-1), 8000); }
  }))));
  const played = await page.$eval('audio', async a => { a.muted = true; await a.play(); await new Promise(r => setTimeout(r, 500)); return a.currentTime; });
  const wide = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  console.log(JSON.stringify({ lengths, played, wide, errors }));
  await browser.close();
})();
"""


def test_every_sound_loads_and_plays_at_phone_size(tmp_path):
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require('playwright').chromium.executablePath()"], capture_output=True).returncode:
        pytest.skip("no node with playwright here")
    built(tmp_path)
    script = tmp_path / "drive.js"
    script.write_text(DRIVE, encoding="utf-8")
    done = subprocess.run([node, str(script), str(tmp_path / "page.html")], capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout.strip().splitlines()[-1])
    assert not got["errors"] and got["wide"] <= 0, got
    assert [round(x) for x in got["lengths"]] == [8, 4, 2, 2, 8] and got["played"] > 0.1, got
