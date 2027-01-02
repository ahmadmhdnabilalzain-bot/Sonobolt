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
            "midis": {"before": b"MThd-one", "after": b"MThd-two", "singer": b"MThd-three"}, "bars": 8,
            "rolls": {"before": [(0.0, 0.5, 69), (1.0, 0.25, 72)], "after": [(0.0, 0.5, 69), (1.0, 0.25, 72), (4.0, 1.0, 76)]},
            "keys": {"original": ("G minor", 125.0, False), "remix": ("G minor", 125.0, False)},
            "melody": "The melody in the drop is the song's own recording.",
            "places": [("First build", 2.0), ("First drop", 5.0)], "singer_words": "16 bars: a verse line, then the chorus.",
            "sides": ("The song's own instrument, as in the original.", "A qanun playing the tune."),
            "words_kept": 76,
            "measured": {"singer", "key", "tempo", "clicks"}, **changes}
    got = owner_page.make(tmp_path / "page.html", **args)
    return (tmp_path / "page.html").read_text(encoding="utf-8"), got


def words(page):
    """What he reads: the page without its sounds, styles and scripts."""
    page = re.sub(r"<(style|script|svg)\b.*?</\1>", " ", page, flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())


def test_the_page_holds_all_in_the_order_asked(tmp_path):
    page, _ = built(tmp_path)
    text = words(page)
    order = ["Song 21", "Measured:", "Not judged", "The whole remix", "The singer over the new beat", "The melody", "Original",
             "Remix", "Key and tempo", "Instrumental"]
    assert [text.index(x) for x in order] == sorted(text.index(x) for x in order), text
    assert page.count("<audio controls") == 4 and page.count("data:audio/mpeg;base64,") == 4 and page.count("data:audio/midi;base64,") == 3
    assert "G minor" in text and "125" in text and "song's own recording" in text


def test_the_melody_is_seen_as_notes_and_heard_original_above_remix(tmp_path):
    page, _ = built(tmp_path)
    original, remix = page.split("<figcaption>Original</figcaption>")[1].split("<figcaption>Remix</figcaption>")
    remix = remix.split("</figure>")[0]
    for part, notes in ((original.split("</figure>")[0], 2), (remix, 3)):
        assert part.count('class="note"') == notes and part.count("<svg") == 1 and part.count("<audio controls") == 1
        assert part.index("<svg") < part.index("<audio") < part.index("data:audio/midi")      # the download small beside it
    assert "Each block is a note" in words(page) and "polyline" not in page                   # no line of a pitch reader


def test_the_instrumental_comes_as_a_second_page_and_the_remix_keeps_its_rate(tmp_path):
    page, got = built(tmp_path, long=284.0)                                  # the length of the rehearsal's remix
    size = (tmp_path / "page.html").stat().st_size
    assert size == got["bytes"] and size < 16_000_000 and got["remix_kbps"] == 256, got
    assert "The instrumental comes as a second file with this one." in words(page) and "folder" not in words(page)
    second = owner_page.make_instrumental(tmp_path / "second.html", number=21, sound=noise(284), rate=RATE)
    text = words((tmp_path / "second.html").read_text(encoding="utf-8"))
    assert (tmp_path / "second.html").stat().st_size == second["bytes"] < 16_000_000 and second["kbps"] >= 192
    assert "Song 21: your remix without the singer" in text and "folder" not in text
    assert (tmp_path / "second.html").read_text(encoding="utf-8").count("<audio controls") == 1


def card_of(page):
    return page.split('id="long"')[1].split("</section>")[0]


def test_a_page_that_is_a_file_says_only_what_stays_true_and_shows_no_button(tmp_path):
    page, _ = built(tmp_path)                                     # a file in his hand: the default
    card = card_of(page)
    assert "<button" not in card and "href" not in card and " disabled>" not in page
    assert words("<p" + card.split("<p", 1)[1]) == ("The long version for DJs comes as its own file a few minutes after this one. "
                                                   "It is called song21-long-version.html")
    for word in ("being made", "ready", "could not be made", "follows"):
        assert word not in words(page).lower(), word
    assert owner_page.long_name(21) == "song21-long-version.html" and owner_page.long_name(None) == "long-version.html"


def test_a_page_the_app_serves_has_the_button_and_turns_to_ready(tmp_path):
    built(tmp_path, served=True)
    page = tmp_path / "page.html"
    being = card_of(page.read_text(encoding="utf-8"))
    assert "Extended mix: being made</button>" in being and "disabled" in being and "href" not in being
    owner_page.set_extended(page, "ready", 21)
    ready = card_of(page.read_text(encoding="utf-8"))
    assert 'href="song21-long-version.html"' in ready and "<button" not in ready and "being made" not in ready
    owner_page.set_extended(page, "failed", 21)
    failed = card_of(page.read_text(encoding="utf-8"))
    assert "The extended mix could not be made. The remix above is complete." in words("<p" + failed.split("<p", 1)[1])
    assert "href" not in failed and "<button" not in failed
    second = owner_page.make_extended(tmp_path / "longer.html", number=21, sound=noise(20), rate=RATE)
    text = words((tmp_path / "longer.html").read_text(encoding="utf-8"))
    assert "Song 21: the extended mix" in text and second["kbps"] == 256


def test_no_notes_are_said_to_be_none_and_not_drawn(tmp_path):
    page, _ = built(tmp_path, rolls={"before": [], "after": [(0.0, 1.0, 60)]})
    assert page.count("<svg") == 1 and "No notes were read here." in words(page)


def test_he_reads_plain_words_and_no_file_name_or_internal_word(tmp_path):
    page, _ = built(tmp_path)
    text = words(page).lower()
    for word in (".mp3", ".mid", ".flac", ".json", "stem", "score", "producer", "render", "delivery", "commit", "sha", "dbfs", "lufs"):
        assert word not in text, word
    assert not re.search(r"\b[0-9a-f]{8,}\b", text) and 'src="http' not in page and "<link" not in page


def test_a_key_the_reader_was_not_sure_of_is_said_plainly(tmp_path):
    page, _ = built(tmp_path, keys={"original": ("G minor", 125.0, False), "remix": ("A minor", 128.0, True)})
    assert "A minor (not certain)" in words(page)


def test_the_places_of_the_remix_are_under_it_and_the_players_say_what_they_play(tmp_path):
    page, _ = built(tmp_path)
    text = words(page)
    assert text.index("The whole remix") < text.index("First build 0:02") < text.index("First drop 0:05") < text.index("The singer over")
    assert 'data-t="5.0"' in page and "16 bars: a verse line, then the chorus." in text
    assert "Original The song's own instrument, as in the original." in text and "Remix A qanun playing the tune." in text


def test_without_a_singer_or_an_instrumental_the_page_says_so_instead(tmp_path):
    page, _ = built(tmp_path, sounds={"remix": noise(4), "singer": None, "before": tone(2), "after": tone(2), "instrumental": None})
    assert page.count("<audio controls") == 3 and "There is no instrumental" in words(page)


def test_a_very_long_remix_still_fits_under_16_mb(tmp_path):
    page, got = built(tmp_path, sounds={"remix": noise(620), "singer": None, "before": tone(2), "after": tone(2), "instrumental": noise(620)})
    assert (tmp_path / "page.html").stat().st_size < 16_000_000 and got["remix_kbps"] < 192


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
  const drawn = await page.$$eval('svg', all => all.map(s => { const r = s.getBoundingClientRect(); return [r.width, r.height]; }));
  await page.tap('button[data-t="5.0"]');
  await page.waitForTimeout(600);
  const jumped = await page.$eval('#remix', a => [a.currentTime, a.paused]);
  const narrow = await (await browser.newContext({ viewport: { width: 320, height: 568 }, hasTouch: true, isMobile: true })).newPage();
  await narrow.goto('file://' + process.argv[2]);
  const split = await narrow.$$eval('table th, table td', all => all.filter(c => c.textContent.split(' ').length === 1).filter(c => {
    const r = document.createRange(); r.selectNodeContents(c); return r.getClientRects().length > 1; }).map(c => c.textContent));
  const over = await narrow.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  console.log(JSON.stringify({ lengths, played, wide, errors, jumped, drawn, split, over }));
  await browser.close();
})();
"""


def test_every_sound_loads_and_plays_at_phone_size(tmp_path):
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require('playwright').chromium.executablePath()"], capture_output=True).returncode:
        pytest.skip("no node with playwright here")
    built(tmp_path, keys={"original": ("G minor", 125.0, False), "remix": ("G minor", 126.5, False)})
    script = tmp_path / "drive.js"
    script.write_text(DRIVE, encoding="utf-8")
    done = subprocess.run([node, str(script), str(tmp_path / "page.html")], capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout.strip().splitlines()[-1])
    assert not got["errors"] and got["wide"] <= 0, got
    assert got["split"] == [] and got["over"] <= 0, got                           # on the smallest screen no word is broken
    assert [round(x) for x in got["lengths"]] == [8, 4, 2, 2] and got["played"] > 0.1, got
    assert len(got["drawn"]) == 2 and all(w > 250 and h >= 60 for w, h in got["drawn"]), got           # the notes can be seen
    assert 5.0 < got["jumped"][0] < 7.0 and got["jumped"][1] is False, got


def test_the_singer_s_words_kept_stand_under_key_and_tempo(tmp_path):
    text = words(built(tmp_path)[0])
    assert text.index("Key and tempo") < text.index("Singer's words kept 76 %") < text.index("Instrumental (the remix") 
    assert "Singer's words kept not measured" in words(built(tmp_path, words_kept=None)[0])


def test_the_first_lines_claim_only_what_was_measured(tmp_path):
    text = words(built(tmp_path)[0])
    assert ("Measured: the singer is in time with the new beat, the key and tempo are the ones shown below, and no clicks were "
            "found in anything we made.") in text and "Not measured" not in text
    text = words(built(tmp_path, measured={"tempo", "clicks"})[0])
    assert ("Measured: the tempo is the one shown below and no clicks were found in anything we made. "
            "Not measured: whether the singer is in time with the new beat and the key.") in text
    text = words(built(tmp_path, measured={"singer", "key", "tempo"})[0])
    assert "clicks were found" not in text and "Not measured: whether anything clicks." in text
