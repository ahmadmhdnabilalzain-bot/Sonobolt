"""The listening page: built from a made run and a made song, then used in Chromium where there is one.

Every beat of both recordings is a short tone of its own pitch, so what the page actually plays says where in the music it is:
the switch between remix and original is measured on the captured output, not on the page's own numbers."""
import json
import shutil
import subprocess

import numpy as np
import pytest
import soundfile as sf

from djai.lean.producer import listen_page, material

RATE = 44100
SONG_BPM, REMIX_BPM, SONG_BARS, REMIX_BARS = 100.0, 120.0, 11, 12
BEAT0 = 13230                                          # the song's bar 1: 0.3 s in
ORIGINAL_HZ, REMIX_HZ, STEP_HZ = 500.0, 5000.0, 60.0   # beat k of a recording is a tone of base + k * STEP_HZ
# remix bars -> song bars: at 1 the band's own sound, at 3 the singer, 7 to 9 nobody sings, at 9 the singer in half time
MUSIC_TAKE, VOICE_TAKE, HALF_TAKE = {"take": [1, 3], "at": 1}, {"take": [3, 7], "at": 3}, {"take": [9, 11], "at": 9, "stretch": 2}
LATER_TAKE = {"take": [8, 9], "at": 12}     # the band again from song bar 8, which the break (remix bar 8) counts on to


def beats(frames, first, beat_s, base, amp):
    out, n = np.zeros(frames, np.float32), int(0.04 * RATE)
    t = np.arange(n) / RATE
    for k in range(int((frames - first) / (beat_s * RATE))):
        at = first + int(round(k * beat_s * RATE))
        if at + n <= frames:
            out[at:at + n] = amp * np.sin(2 * np.pi * (base + k * STEP_HZ) * t)
    return np.stack([out, out], axis=1)


def score():
    return {"style": "club", "bpm": REMIX_BPM, "bars": REMIX_BARS,
            "sections": [{"name": "x", "kind": "intro", "from": 1, "to": 3, "energy": 0.3}, {"name": "y", "kind": "verse", "from": 3, "to": 7, "energy": 0.6},
                         {"name": "z", "kind": "break", "from": 7, "to": 9, "energy": 0.4}, {"name": "w", "kind": "drop", "from": 9, "to": 12, "energy": 1.0},
                         {"name": "v", "kind": "outro", "from": 12, "to": 13, "energy": 0.3}],     # one bar: too narrow for its name on a phone
            "tracks": [{"name": "band", "part": "music", "play": [MUSIC_TAKE, LATER_TAKE]},
                       {"name": "singer", "part": "voice", "play": [VOICE_TAKE, HALF_TAKE]},
                       {"name": "kick", "sound": "kick.punch", "play": [{"pattern": "X...x...x...x...", "from": 1, "to": 13}]}]}


LINES = [{"name": "ears_voice_in_front", "state": "fault", "bar": 9, "text": "bars 9 to 13 (drop): the singer is buried behind the instruments"},
         {"name": "kick_bass", "state": "unsure", "bar": 5, "text": "The bass may sit on the kick."},
         {"name": "loudness", "state": "unsure", "bar": None, "text": "Loudness is <b>1 dB</b> under the style's."},
         {"name": "true_peak", "state": "ok", "bar": None, "text": "fine"},
         {"name": "phrases", "state": "not measured", "bar": None, "text": "no phrases"}]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("listen")
    song, run = root / "7", root / "run"
    song.mkdir()
    (run / "turns" / "01").mkdir(parents=True)
    (run / "turns" / "02").mkdir()
    frames = BEAT0 + int(SONG_BARS * 240 / SONG_BPM * RATE)
    original = beats(frames, BEAT0, 60 / SONG_BPM, ORIGINAL_HZ, 0.8)
    for name in ("mix", "drums", "bass", "vocals", "other"):
        np.save(song / f"{name}.npy", np.rint(original * 32767).astype(np.int16))
    (song / "song.json").write_text(json.dumps({"no": "7", "bpm": SONG_BPM, "beat0": BEAT0, "bars": SONG_BARS, "scale": 1 / 32767}))
    sf.write(run / "remix.flac", beats(int(REMIX_BARS * 240 / REMIX_BPM * RATE), 0, 60 / REMIX_BPM, REMIX_HZ, 0.4), RATE)
    (run / "best_score.json").write_text(json.dumps(score()))
    (run / "result.json").write_text(json.dumps({"best": 2}))
    (run / "turns" / "01" / "turn.json").write_text(json.dumps({"no": 1, "kind": "score", "score": {}, "lines": [
        {"name": "clicks", "state": "fault", "bar": 2, "text": "an earlier turn's line"}]}))
    (run / "turns" / "02" / "turn.json").write_text(json.dumps({"no": 2, "kind": "score", "score": score(), "lines": LINES}))
    apart = tmp_path_factory.mktemp("clip") / "clip.mp3"
    sf.write(apart, beats(RATE, 0, 0.3, 900.0, 0.5), RATE)
    clip = apart.read_bytes()
    made = listen_page.make(run, song, root / "page.html", clips=[("Drums", clip, clip), ("Singer over the new beat", None, clip)],
                            facts=["The remix: key A minor, tempo 128.0 BPM"], picture='<svg role="img" aria-label="the melody"></svg>')
    return root, run, song, made


def data_of(page: str) -> dict:
    return json.loads(page.split('<script id="data" type="application/json">')[1].split("</script>")[0])


# ------------------------------------------------------------------ what the page holds
def test_one_self_contained_file_with_both_recordings_inside(built):
    root, _, _, made = built
    page = (root / "page.html").read_text(encoding="utf-8")
    assert made["page"] == root / "page.html" and made["bytes"] == (root / "page.html").stat().st_size
    assert "http://" not in page and "https://" not in page and "<script src" not in page and "<link" not in page
    assert made["remix_bytes"] > 10_000 and made["original_bytes"] > 10_000 and made["bytes"] > made["remix_bytes"] + made["original_bytes"]
    assert list(root.glob("*.mp3")) == [] and list(root.glob("*.wav")) == []


def test_it_names_the_song_by_number_only(built):
    data = data_of((built[0] / "page.html").read_text(encoding="utf-8"))
    assert data["song"] == "7"
    record = json.loads((built[2] / "song.json").read_text())
    (built[2] / "song.json").write_text(json.dumps({**record, "no": "Some Title"}))
    try:
        assert listen_page.page_data(built[1], built[2])["song"] == ""
    finally:
        (built[2] / "song.json").write_text(json.dumps(record))


def test_sections_takes_and_the_best_turn_s_findings(built):
    data = data_of((built[0] / "page.html").read_text(encoding="utf-8"))
    assert [(s["label"], s["from"], s["to"]) for s in data["sections"]] == [("Intro", 1, 3), ("Verse", 3, 7), ("Break", 7, 9), ("Drop", 9, 12), ("Outro", 12, 13)]
    assert data["maps"] == [{"at": 1, "end": 3, "a": 1, "s": 1, "voice": False}, {"at": 3, "end": 7, "a": 3, "s": 1, "voice": True},
                            {"at": 9, "end": 13, "a": 9, "s": 2, "voice": True}, {"at": 12, "end": 13, "a": 8, "s": 1, "voice": False}]
    assert [(f["title"], f["state"], f["bar"], f["who"]) for f in data["findings"]] == [
        ("Loudness", "unsure", None, "measured"), ("Kick and bass", "unsure", 5, "measured"), ("Singer in front", "fault", 9, "listening model")]
    assert data["passed"] == 1 and data["unmeasured"] == 1
    shared = material.song_of(built[2])[0]                              # its made hits are read 2.5 ms early of 0.3 s
    assert (data["bar_s"], data["song_bar_s"], data["beat0_s"]) == (2.0, 2.4, pytest.approx(shared.beat0 / shared.rate))
    assert data["beat0_s"] == pytest.approx(0.3, abs=0.005)


def test_the_louder_one_is_turned_down_to_the_other(built):
    gain = data_of((built[0] / "page.html").read_text(encoding="utf-8"))["gain"]
    assert gain["remix"] == 1.0 and 0.4 < gain["original"] < 0.65          # the made original is 6 dB hotter


def test_it_refuses_to_write_song_audio_into_a_git_tree(built, tmp_path):
    (tmp_path / ".git").mkdir()
    with pytest.raises(ValueError, match="Git"):
        listen_page.make(built[1], built[2], tmp_path / "page.html")


def test_a_run_without_a_remix_says_so(built, tmp_path):
    with pytest.raises(FileNotFoundError, match="remix.flac"):
        listen_page.make(tmp_path, built[2], tmp_path / "page.html")


def test_opened_where_it_cannot_run_it_says_what_to_do(built):
    # a file preview that runs no script shows the page as it is written
    written = (built[0] / "page.html").read_text(encoding="utf-8").split("<script")[0]
    assert "open it in a web browser" in written


# ------------------------------------------------------------------ in a browser
DRIVE = r"""
const { chromium } = require('playwright');
const fs = require('fs');
const page_file = process.argv[2], out = {};
const TAP = `
const plain = AudioNode.prototype.connect;
window.__heard = [];
AudioNode.prototype.connect = function (to, ...rest) {
  if (to instanceof AudioDestinationNode) {
    const ctx = to.context;
    if (!ctx.__tap) {
      const code = 'registerProcessor("tap", class extends AudioWorkletProcessor { process(i) { const c = i[0][0]; if (c) this.port.postMessage([currentFrame, c.slice()]); return true; } })';
      ctx.__tap = plain.call(ctx.createGain(), ctx.createGain());       // a node that gathers, until the worklet is there
      const gather = ctx.__tap;
      ctx.audioWorklet.addModule(URL.createObjectURL(new Blob([code], { type: 'text/javascript' }))).then(() => {
        const tap = new AudioWorkletNode(ctx, 'tap');
        tap.port.onmessage = e => window.__heard.push([e.data[0], Array.from(e.data[1])]);
        plain.call(gather, tap); plain.call(tap, to); window.__tapped = ctx.sampleRate;
      });
    }
    plain.call(this, ctx.__tap);
  }
  return plain.call(this, to, ...rest);
};`;

function bursts(blocks, rate) {
  // [time, pitch] of every tone: where it starts, and its strongest frequency over its first 30 ms
  const found = [], quiet = Math.round(0.1 * rate), n = Math.round(0.03 * rate);
  const x = new Map();
  for (const [frame, data] of blocks) data.forEach((v, i) => x.set(frame + i, v));
  const frames = [...x.keys()].sort((a, b) => a - b);
  let last = -quiet;
  for (const f of frames) {
    if (Math.abs(x.get(f)) < 0.06) continue;
    if (f - last >= quiet) {
      let best = [0, 0];
      for (let hz = 500; hz <= 7900; hz += 20) {
        let re = 0, im = 0;
        for (let i = 0; i < n; i++) { const v = x.get(f + i) || 0, a = 2 * Math.PI * hz * i / rate; re += v * Math.cos(a); im += v * Math.sin(a); }
        const p = re * re + im * im;
        if (p > best[0]) best = [p, hz];
      }
      found.push([f / rate, best[1]]);
    }
    last = f;
  }
  return found;
}

const state = p => p.evaluate(() => ({
  count: document.getElementById('count').textContent, sub: document.getElementById('sub').textContent,
  pressed: [...document.querySelectorAll('[data-which]')].filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.dataset.which),
  playing: document.getElementById('play').textContent === 'Pause', toggle: document.getElementById('play').hasAttribute('aria-pressed'),
  where: document.getElementById('where').textContent, status: document.getElementById('status').textContent,
  notes: document.getElementById('notes').value }));

const layout = p => p.evaluate(() => {
  const els = [...document.querySelectorAll('button, textarea')];
  const y = s => document.querySelector(s).getBoundingClientRect().top;
  return { sideways: document.documentElement.scrollWidth - window.innerWidth,
    cutNames: [...document.querySelectorAll('#strip .s')].filter(d => d.textContent && d.scrollWidth > d.clientWidth).length,
    faultBeforeChips: y('#fault') < y('#chips'),
    unnamed: els.filter(e => !(e.getAttribute('aria-label') || e.textContent || (e.labels && e.labels.length))).length,
    small: els.filter(e => { const r = e.getBoundingClientRect(); return r.width < 24 || r.height < 24; }).map(e => e.outerHTML.slice(0, 80)),
    outside: els.filter(e => { const r = e.getBoundingClientRect(); return r.left < -0.5 || r.right > window.innerWidth + 0.5; }).length };
});

(async () => {
  const browser = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] });
  for (const [name, view] of [['phone', { viewport: { width: 360, height: 740 }, hasTouch: true, isMobile: true }], ['desktop', { viewport: { width: 1280, height: 800 } }]]) {
    // from the file itself: nothing may be asked of the network
    const context = await browser.newContext(view);
    const page = await context.newPage(), asked = [], errors = [];
    let answer = true;
    page.on('dialog', d => answer ? d.accept() : d.dismiss());
    page.on('request', r => { if (!/^(file|data|blob):/.test(r.url())) asked.push(r.url()); });
    page.on('pageerror', e => errors.push(String(e)));
    page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
    await page.goto('file://' + page_file);
    await page.waitForSelector('#play:not([disabled])', { timeout: 20000 });
    await page.screenshot({ path: page_file + '.' + name + '.png', fullPage: true });
    const seen = { layout: await layout(page), start: await state(page) };
    await page.getByRole('button', { name: 'Play', exact: true }).click();
    await page.waitForTimeout(300);
    seen.playing = await state(page);
    await page.getByRole('button', { name: 'Pause', exact: true }).click();
    seen.paused = await state(page);
    await page.getByRole('button', { name: /^Break, remix bars 7 to 8/ }).first().click();
    seen.atBreak = await state(page);
    await page.getByRole('button', { name: 'Original', exact: true }).click();
    seen.originalAtBreak = await state(page);
    await page.getByRole('button', { name: 'Remix', exact: true }).click();
    seen.back = await state(page);
    await page.getByRole('button', { name: /forward one bar/i }).click();
    seen.forward = await state(page);
    await page.getByRole('button', { name: 'Original', exact: true }).click();
    await page.getByRole('button', { name: 'Remix', exact: true }).click();
    seen.thereAndBack = await state(page);
    await page.getByRole('button', { name: /back one bar/i }).click();
    seen.backward = await state(page);
    await page.getByRole('button', { name: 'Play before: Drums' }).click();
    await page.waitForTimeout(200);
    seen.clip = await state(page);
    seen.clipPlaying = await page.getByRole('button', { name: 'Stop before: Drums' }).count();
    await page.locator('#play').click();                                     // the remix again: the clip stops
    await page.waitForTimeout(100);
    seen.clipStopped = await page.getByRole('button', { name: 'Play before: Drums' }).count();
    await page.locator('#play').click();
    await page.getByRole('button', { name: /I hear a fault/ }).click();
    seen.fault = await state(page);
    await page.getByRole('button', { name: /Copy/ }).click();
    await page.waitForFunction(() => /opied|elect/.test(document.getElementById('status').textContent), null, { timeout: 3000 });
    seen.copied = await state(page);
    await page.reload();
    await page.waitForSelector('#play:not([disabled])', { timeout: 20000 });
    seen.reloaded = await state(page);
    answer = false;
    await page.getByRole('button', { name: /Clear/ }).click();
    seen.kept = await state(page);
    answer = true;
    await page.getByRole('button', { name: /Clear/ }).click();
    seen.cleared = await state(page);
    await page.getByRole('button', { name: /^Problem.*bar 9/ }).first().click();     // a marker on the bar
    seen.marker = await state(page);
    await page.getByRole('button', { name: 'Pause', exact: true }).click();
    await page.getByRole('button', { name: /Kick and bass/ }).last().click();        // the same in the list
    seen.listed = await state(page);
    await page.locator('body').click({ position: { x: 2, y: 2 } });                  // keys, with nothing focused
    await page.evaluate(() => document.activeElement.blur());
    await page.keyboard.press('Space'); seen.space = await state(page);
    await page.keyboard.press('s'); seen.keyS = await state(page);
    await page.keyboard.press('ArrowRight'); seen.arrow = await state(page);
    await page.keyboard.press('f'); seen.keyF = await state(page);
    await page.keyboard.press('Space'); seen.spaceAgain = await state(page);
    seen.asked = asked; seen.errors = errors;
    seen.tabbed = [];
    await page.evaluate(() => document.activeElement.blur());
    for (let i = 0; i < 6; i++) { await page.keyboard.press('Tab'); seen.tabbed.push(await page.evaluate(() => document.activeElement.tagName)); }
    out[name] = seen;
    await context.close();
  }
  // a finding tapped before the audio is there, an interruption, and the end of the original
  {
    const context = await browser.newContext({ viewport: { width: 360, height: 740 } });
    await context.addInitScript(() => {
      const plain = BaseAudioContext.prototype.decodeAudioData;
      BaseAudioContext.prototype.decodeAudioData = function (data, ok, no) { setTimeout(() => plain.call(this, data, ok, no), 700); };
    });
    const page = await context.newPage(), errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    await page.goto('file://' + page_file);
    await page.getByRole('button', { name: /Kick and bass/ }).last().click({ force: true });
    await page.waitForSelector('#play:not([disabled])', { timeout: 20000 });
    await page.waitForTimeout(200);
    out.early = { state: await state(page), errors };
    await page.locator('#play').click();
    await page.waitForTimeout(300);
    await page.evaluate(() => window.listenPage.ctx.suspend());                 // a call comes in
    await page.waitForTimeout(300);
    out.interrupted = await state(page);
    await page.getByRole('button', { name: /^Drop, remix bars/ }).first().click();
    for (let i = 0; i < 3; i++) await page.getByRole('button', { name: /forward one bar/i }).click();
    await page.getByRole('button', { name: 'Original', exact: true }).click();
    await page.locator('#play').click();
    await page.waitForFunction(() => document.getElementById('play').textContent === 'Play', null, { timeout: 12000 });
    await page.getByRole('button', { name: 'Play', exact: true }).click();
    await page.waitForTimeout(300);
    out.afterEnd = await state(page);
    await context.close();
  }
  // the switch, measured on what comes out: the same file under an address that allows a worklet to listen
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  await context.route('**/*', r => r.request().url() === 'https://listen.test/' ? r.fulfill({ contentType: 'text/html', path: page_file }) : r.continue());
  await context.addInitScript(TAP);
  const page = await context.newPage();
  await page.goto('https://listen.test/');
  await page.waitForSelector('#play:not([disabled])', { timeout: 20000 });
  await page.waitForFunction(() => window.__tapped, null, { timeout: 5000 });
  const rate = await page.evaluate(() => window.__tapped);
  out.switches = [];
  for (const section of [/^Verse, remix bars/, /^Drop, remix bars/]) {
    await page.getByRole('button', { name: section }).first().click();
    await page.evaluate(() => { window.__heard = []; });
    await page.getByRole('button', { name: 'Play', exact: true }).click();
    await page.waitForTimeout(1300);
    await page.getByRole('button', { name: 'Original', exact: true }).click();
    const there = await page.evaluate(() => window.listenPage.lastSwitch.when);
    await page.waitForTimeout(1100);
    await page.getByRole('button', { name: 'Remix', exact: true }).click();
    const back = await page.evaluate(() => window.listenPage.lastSwitch.when);
    await page.waitForTimeout(900);
    await page.getByRole('button', { name: 'Pause', exact: true }).click();
    out.switches.push({ there, back, bursts: bursts(await page.evaluate(() => window.__heard), rate) });
  }
  await browser.close();
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
"""


@pytest.fixture(scope="module")
def browsed(built, tmp_path_factory):
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require('playwright').chromium.executablePath()"], capture_output=True).returncode:
        pytest.skip("no Chromium with Playwright on this machine")
    script = tmp_path_factory.mktemp("drive") / "drive.js"
    script.write_text(DRIVE)
    done = subprocess.run([node, str(script), str(built[0] / "page.html")], capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


@pytest.mark.parametrize("size", ["phone", "desktop"])
def test_it_fits_and_every_control_has_a_name_and_room_for_a_finger(browsed, size):
    seen = browsed[size]
    assert seen["layout"] == {"sideways": 0, "unnamed": 0, "small": [], "outside": 0, "cutNames": 0, "faultBeforeChips": True}
    assert seen["asked"] == [] and seen["errors"] == [] and "BUTTON" in seen["tabbed"]


@pytest.mark.parametrize("size", ["phone", "desktop"])
def test_every_button_does_what_it_says(browsed, size):
    s = browsed[size]
    assert s["start"]["pressed"] == ["remix"] and not s["start"]["playing"]
    assert s["start"]["sub"].startswith("Club") and "1 check passed" in s["start"]["count"]
    assert s["playing"]["playing"] and not s["paused"]["playing"]
    assert "bar 7" in s["atBreak"]["where"] and "Break" in s["atBreak"]["where"] and "no singer" in s["atBreak"]["status"].lower()
    assert s["originalAtBreak"]["pressed"] == ["original"] and "original bar 7" in s["originalAtBreak"]["where"]
    assert "no singer" in s["originalAtBreak"]["status"].lower()
    assert s["back"]["pressed"] == ["remix"] and "bar 7" in s["back"]["where"]
    assert "bar 8" in s["forward"]["where"] and "bar 7" in s["backward"]["where"]
    assert "Song 7" in s["fault"]["notes"] and "bar 7" in s["fault"]["notes"] and "Break" in s["fault"]["notes"]
    assert "opied" in s["copied"]["status"] or "select" in s["copied"]["status"].lower()
    assert s["reloaded"]["notes"] == s["fault"]["notes"]                   # not lost with the tab
    assert s["kept"]["notes"] == s["fault"]["notes"] and s["cleared"]["notes"] == ""        # Clear asks first
    assert s["marker"]["playing"] and "bar 8" in s["marker"]["where"]       # a bar of run-up before bar 9
    assert s["listed"]["playing"] and "bar 4" in s["listed"]["where"]


@pytest.mark.parametrize("size", ["phone", "desktop"])
def test_the_keys(browsed, size):
    s = browsed[size]
    assert s["space"]["playing"] != s["listed"]["playing"] and s["spaceAgain"]["playing"] == s["listed"]["playing"]
    assert s["keyS"]["pressed"] == ["original"] and "original bar" in s["keyS"]["where"]
    assert s["keyF"]["notes"].count("\n") == 0 and "original" in s["keyF"]["notes"]


def song_of(t_remix: float, take: dict) -> float:
    """Seconds of the original that belong to a second of the remix, through one take of the score."""
    bar = 1 + t_remix / (240 / REMIX_BPM)
    return BEAT0 / RATE + (take["take"][0] + (bar - take["at"]) / take.get("stretch", 1) - 1) * 240 / SONG_BPM


@pytest.mark.parametrize("which, take", [(0, VOICE_TAKE), (1, HALF_TAKE)])
def test_the_switch_lands_on_the_same_musical_place_within_20_ms(browsed, which, take):
    run = browsed["switches"][which]
    heard = [(t, "remix" if hz > 4000 else "original", round((hz - (REMIX_HZ if hz > 4000 else ORIGINAL_HZ)) / STEP_HZ)) for t, hz in run["bursts"]]

    def place(at: float, kind: str, before: bool) -> float:
        """Where in its recording ``kind`` stood at time ``at``, from the tone of it heard nearest on that side."""
        # a tone the switch cut into does not start where its beat does: those within 50 ms of the switch are not read
        side = [(t, k) for t, which_, k in heard if which_ == kind and ((t < at - 0.05) if before else (t >= at + 0.05))]
        t, k = max(side) if before else min(side)
        return (k * 60 / REMIX_BPM if kind == "remix" else BEAT0 / RATE + k * 60 / SONG_BPM) + (at - t)

    assert {kind for _, kind, _ in heard} == {"remix", "original"}
    off_there = place(run["there"], "original", False) - song_of(place(run["there"], "remix", True), take)
    off_back = song_of(place(run["back"], "remix", False), take) - place(run["back"], "original", True)
    assert abs(off_there) <= 0.020 and abs(off_back) <= 0.020, (off_there, off_back)


@pytest.mark.parametrize("size", ["phone", "desktop"])
def test_there_and_back_in_a_passage_without_a_singer_returns_to_the_same_bar(browsed, size):
    s = browsed[size]
    assert "bar 8" in s["thereAndBack"]["where"] and "bar 8" in s["forward"]["where"]
    assert not s["start"]["toggle"]


def test_a_tap_before_the_audio_is_there_does_no_harm(browsed):
    assert browsed["early"]["errors"] == [] and not browsed["early"]["state"]["playing"]


def test_an_interruption_shows_as_paused(browsed):
    assert not browsed["interrupted"]["playing"]


def test_after_the_end_of_the_original_play_starts_where_the_remix_does(browsed):
    assert "original bar 1," in browsed["afterEnd"]["where"] and "(remix bar 1)" in browsed["afterEnd"]["where"]


def test_before_and_after_the_key_and_the_picture_are_on_the_page(built):
    page = (built[0] / "page.html").read_text(encoding="utf-8")
    written = page.split("<script")[0]
    assert "key A minor, tempo 128.0 BPM" in written and 'aria-label="the melody"' in written
    assert written.count('aria-label="Play before:') == 1 and written.count('aria-label="Play after:') == 2


@pytest.mark.parametrize("size", ["phone", "desktop"])
def test_a_before_or_after_button_plays_its_clip_and_only_one_thing_sounds(browsed, size):
    s = browsed[size]
    assert s["clipPlaying"] == 1 and not s["clip"]["playing"] and s["clipStopped"] == 1


def test_the_page_counts_bars_where_the_material_reader_does(built, tmp_path):
    folder, late = tmp_path / "7", 0.008                                   # the record's kicks come 8 ms after its written grid
    folder.mkdir()
    frames = BEAT0 + int(SONG_BARS * 240 / SONG_BPM * RATE)
    t = np.arange(int(0.18 * RATE)) / RATE
    kick = (0.7 * np.exp(-22 * t) * np.sin(2 * np.pi * (45 * t + 1.6 * (1 - np.exp(-40 * t))))).astype(np.float32)
    drums = np.zeros(frames, np.float32)
    for k in range(SONG_BARS * 4):
        at = BEAT0 + int(round((k * 60 / SONG_BPM + late) * RATE))
        drums[at:at + len(kick)] += kick[:frames - at]
    for name in ("mix", "drums", "bass", "vocals", "other"):
        x = drums if name in ("mix", "drums") else np.zeros(frames, np.float32)
        np.save(folder / f"{name}.npy", np.rint(np.stack([x, x], 1) * 32767).astype(np.int16))
    (folder / "song.json").write_text(json.dumps({"no": "7", "bpm": SONG_BPM, "beat0": BEAT0, "bars": SONG_BARS, "scale": 1 / 32767}))
    shared = material.load(folder).song
    assert shared.at(1) / shared.rate == pytest.approx(BEAT0 / RATE + late, abs=0.002), "the shared reader moves the grid onto the kicks"
    assert listen_page.page_data(built[1], folder)["beat0_s"] == pytest.approx(shared.at(1) / shared.rate, abs=1e-4)
