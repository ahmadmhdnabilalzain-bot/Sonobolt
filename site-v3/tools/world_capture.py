"""Stills, clips and frame times of the app pages' world (src/app/world/), from the real app with the fake engine.

The app runs locally exactly as tests/test_lean_web_site_e2e.py runs it (uvicorn, FakeEngine, the mail dry-run file), with one
change: the fake engine waits at each step until this script lets it go, so a still can be taken at each stage of a job.
Songs are synthetic (ffmpeg tones and noise in a dance pattern, five tempos), each with the fake engine's marker appended;
the browser decodes the real audio in them, the fake engine reads the marker. Nothing here is the owner's music.

Frames for clips are rendered in the page's capture mode (?capture): the world's clock is set from outside, one 1/60 s step
per frame, and the page's CSS animations are stepped to the same clock. So a clip is a true 60 fps file, but it does not
show that a phone draws 60 frames a second; `perf` measures that, on this PC only.

  python site-v3/tools/world_capture.py OUT_DIR [stills] [clips] [perf]
"""
from __future__ import annotations

import base64
import contextlib
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

if not sys.flags.utf8_mode:          # the app writes its JSON as UTF-8 text with the platform default; on Windows that is cp1252
    sys.exit(subprocess.run([sys.executable, "-X", "utf8", *sys.argv]).returncode)
REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "src"), str(REPO / "tests")]
sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")          # the app logs non-ASCII; a Windows console is cp1252

from djai.lean.web.app import create_app
from djai.lean.web.jobs import Settings
from test_lean_web import FakeEngine

FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
PHONE = {"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2, "is_mobile": True, "has_touch": True}
DESK = {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 1}
ARGS = ["--use-angle=d3d11", "--ignore-gpu-blocklist", "--enable-gpu-rasterization", "--autoplay-policy=no-user-gesture-required"]
TEMPOS = [(118, "Northbound", 196), (122, "Low Tide", 244), (124, "Paper Lanterns", 212), (126, "Glass House", 268), (128, "Last Train Home", 228)]


class StagedEngine(FakeEngine):
    """The fake engine, held at three points until released: before separating, before analysing, before rendering."""

    def __init__(self):
        super().__init__()
        self.go = {k: threading.Event() for k in ("stems", "analysis", "render")}

    def separate(self, *a, **k):
        self.go["stems"].wait(600)
        return super().separate(*a, **k)

    def analyze(self, *a, **k):
        self.go["analysis"].wait(600)
        return super().analyze(*a, **k)

    def render(self, *a, **k):
        self.go["render"].wait(600)
        return super().render(*a, **k)


def make_song(path: Path, bpm: int, seed: int, dur: int) -> None:
    """About 3.5 minutes: an intro without the kick, a breakdown, a drop. Real audio, then the fake engine's marker."""
    b = 60 / bpm
    kick = f"sin(2*PI*(46+110*exp(-mod(t,{b})*28))*mod(t,{b}))*exp(-mod(t,{b})*7)*(gte(t,24)*lt(t,110)+gte(t,140))"
    bass = f"0.32*sin(2*PI*{49 + seed * 3}*t)*gte(mod(t,{b}),{b / 2})*exp(-mod(t-{b / 2},{b})*4)*gte(t,40)"
    hats = f"0.18*(random({seed})*2-1)*exp(-mod(t+{b / 2},{b / 2})*55)*gte(t,12)"
    pad = f"0.11*(sin(2*PI*{220 + seed * 11}*t)+sin(2*PI*{277 + seed * 9}*t)+sin(2*PI*{330 + seed * 7}*t))*(0.4+0.6*gte(t,104)*lt(t,142))"
    expr = f"0.7*({kick}+{bass}+{hats}+{pad})"
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=44100:d={dur}",
                    "-ac", "1", "-b:a", "128k", str(path)], check=True)
    path.write_bytes(path.read_bytes() + f"BPM={bpm};DUR={dur};EN={0.35 + seed * 0.13:.2f};CH=2;s{seed}".encode() + b"\x00" * 256)


@contextlib.contextmanager
def serving(tmp: Path, engine):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    os.environ["DJAI_MAIL_DRYRUN"] = str(tmp / "mail.jsonl")          # as tests/conftest.py: no mail server is ever reached
    os.environ.pop("DJAI_SMTP_HOST", None)
    import shutil
    real = shutil.disk_usage
    shutil.disk_usage = lambda p: real(p)._replace(free=10 ** 15)          # as conftest: the disk guard sees a large disk
    app = create_app(Settings(data_dir=tmp / "data", cleanup_interval_s=0), engine)
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    while not srv.started:
        time.sleep(0.05)
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        srv.should_exit = True
        th.join(10)


def code_for(tmp: Path, email: str, before: int) -> str:
    path = tmp / "mail.jsonl"
    for _ in range(200):
        got = [m for m in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if m["to"] == email] if path.exists() else []
        if len(got) > before:
            return re.search(r"Your code: (\d{6})", got[-1]["text"]).group(1)
        time.sleep(0.05)
    raise AssertionError("no code mail")


def sign_up(ctx, page, base, tmp, email):
    page.goto(f"{base}/sign-up/")
    page.fill("#f-name", "Layla Haddad")
    page.fill("#f-phone", "+971501234567")
    page.fill("#f-email", email)
    page.fill("#f-dob", "1990-05-17")
    for doc in ("terms", "privacy"):
        with ctx.expect_page() as popup:
            page.click(f"[data-doc={doc}]")
        popup.value.close()
    page.locator("input[name=accept]").check()
    page.click("form[data-form] button[type=submit]")
    page.fill("[name=code]", code_for(tmp, email, 0))
    page.click("[data-code-form] button[type=submit]")
    page.wait_for_url(re.compile(r".*/create/.*"))


STEP_CSS = """(vt) => { for (const a of document.getAnimations()) { if (a.__v0 == null) { a.__v0 = vt; a.pause(); }
  const d = a.effect && a.effect.getTiming ? a.effect.getComputedTiming() : null; a.currentTime = Math.max(0, (vt - a.__v0) * 1000); } }"""


def frame(page, t, path=None):
    """One frame at world time t: the world drawn for t, the page's CSS animations stepped to the same clock."""
    page.evaluate(STEP_CSS, t)
    page.evaluate("(t) => window.__wseek && window.__wseek(t)", t)
    if path:
        page.screenshot(path=str(path), type="jpeg" if str(path).endswith(".jpg") else "png", quality=92 if str(path).endswith(".jpg") else None)


def world_ready(page):
    page.wait_for_function("() => window.__world === true && typeof window.__wseek === 'function'", timeout=30000)


def add(page, files):
    page.set_input_files("[data-file]", [str(f) for f in files])


def run(out: Path, what: set[str]):
    out.mkdir(parents=True, exist_ok=True)
    tmp = out / "_work"
    tmp.mkdir(exist_ok=True)
    songs = []
    for i, (bpm, title, dur) in enumerate(TEMPOS):
        p = tmp / f"{title}.mp3"
        if not p.exists():
            make_song(p, bpm, i, dur)
        songs.append(p)
    zp = tmp / "Friday set.zip"
    if not zp.exists():
        with zipfile.ZipFile(zp, "w") as z:
            for p in songs:
                z.write(p, p.name)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.environ.get("CHANNEL", "msedge"), args=ARGS)
        try:
            if "stills" in what:
                for lang in ("", "ar/"):
                    for vname, view in (("phone", PHONE), ("desktop", DESK)):
                        if os.environ.get("ONLY") and os.environ["ONLY"] != f"{vname}-{lang[:2] or 'en'}":
                            continue
                        stills(browser, out, tmp / f"s-{vname}-{lang[:2] or 'en'}", lang, vname, view, songs, zp)
            if "clips" in what:
                for lang in ("", "ar/"):
                    clips(browser, out, tmp / f"c-{lang[:2] or 'en'}", lang, songs)
            if "perf" in what:
                perf(browser, out, tmp / "p", songs)
        finally:
            browser.close()


def stills(browser, out, tmp, lang, vname, view, songs, zp):
    tmp = tmp / str(time.time_ns())          # a fresh server each run: no account left from the last one
    tmp.mkdir(parents=True, exist_ok=True)
    engine = StagedEngine()
    L = lang[:2] or "en"
    with serving(tmp, engine) as base:
        ctx = browser.new_context(**view)
        page = ctx.new_page()
        page.on("pageerror", lambda e: print("PAGEERROR", e))
        page.on("console", lambda m: print("CONSOLE", m.text) if m.type == "error" else None)
        shot = lambda name, t: frame(page, t, out / f"{name}-{L}-{vname}.jpg")
        if L == "en":
            page.goto(f"{base}/sign-up/?capture")
            world_ready(page)
            page.wait_for_timeout(1500)
            shot("signup", 4.0)
            page.goto(f"{base}/terms?capture")
            world_ready(page)
            page.wait_for_timeout(800)
            shot("terms", 4.0)
        sign_up(ctx, page, base, tmp, "layla@example.com")
        page.goto(f"{base}/{lang}create/?capture")
        world_ready(page)
        page.wait_for_selector("[data-drop]")
        shot("create-empty", 2.0)
        add(page, songs)
        page.evaluate("() => window.__wready()")
        page.wait_for_function("() => /\\d/.test(document.querySelector('[data-est-line]').textContent)")
        for t in (2.5, 3.0, 4.0, 6.0):
            frame(page, t)
        shot("create-5-songs", 8.0)
        page.goto(f"{base}/{lang}create/?capture")
        world_ready(page)
        page.wait_for_selector("[data-drop]")
        add(page, [zp])
        page.wait_for_function("() => /\\d/.test(document.querySelector('[data-est-line]').textContent)")
        shot("create-zip", 8.0)
        # the order: five songs, the four ticks, placed
        page.goto(f"{base}/{lang}create/?capture")
        world_ready(page)
        page.wait_for_selector("[data-drop]")
        add(page, songs)
        page.evaluate("() => window.__wready()")
        page.wait_for_function("() => !document.querySelector('[data-continue]').disabled")
        frame(page, 3.0)
        page.click("[data-continue]")
        page.wait_for_selector("[data-order]")
        for t in (3.2, 3.6, 4.2, 5.0):
            frame(page, t)
        shot("confirm", 6.0)
        place(page)
        t = 7.0
        for t in (7.0, 7.5, 8.0, 9.0):
            frame(page, t)
        shot("progress-1-desk", 10.0)
        engine.go["stems"].set()
        wait_station(page, "lanes", 11.0)
        shot("progress-2-lanes", 13.0)
        engine.go["analysis"].set()
        wait_station(page, "driver", 14.0)
        shot("progress-3-driver", 16.3)
        engine.go["render"].set()
        wait_station(page, "range", 17.0)
        page.wait_for_selector("audio.player")
        frame(page, 18.5)
        shot("ready", 20.0)
        if L == "en":
            page.goto(f"{base}/{lang}my-mixes/?capture")
            world_ready(page)
            page.wait_for_selector("[data-list]:not([hidden])")
            shot("my-mixes", 4.0)
        ctx.close()
        for e in engine.go.values():
            e.set()


def place(page):
    """Places the order on the confirm screen; the page then follows the job."""
    for k in ("rights", "age", "residence", "terms"):
        page.check(f"[data-t={k}]")
    page.click("[data-place]")
    for _ in range(600):
        frame(page, 6.0)          # the page's own fades run on the stepped clock too
        if page.evaluate("() => /job=/.test(location.hash) && !!document.querySelector('[data-title]')"):
            break
        err = page.evaluate("() => (document.querySelector('[data-order-err]') || {}).textContent || ''")
        if err:
            raise AssertionError(f"order refused: {err}")
        page.wait_for_timeout(100)
    page.wait_for_timeout(2500)


def wait_station(page, name, t, limit=40):
    """Steps the world clock until the station the page's job asks for is on screen (the page polls every 2 s)."""
    for _ in range(limit * 10):
        frame(page, t)
        if page.evaluate("() => window.__stats().station") == name:
            for k in range(50):          # through the cut
                frame(page, t + k / 60)
            return
        page.wait_for_timeout(100)
    raise AssertionError(f"station {name} never came")


def clips(browser, out, tmp, lang, songs):
    tmp = tmp / str(time.time_ns())          # a fresh server each run: no account left from the last one
    tmp.mkdir(parents=True, exist_ok=True)
    engine = StagedEngine()
    L = lang[:2] or "en"
    with serving(tmp, engine) as base:
        ctx = browser.new_context(**PHONE)
        page = ctx.new_page()
        page.on("pageerror", lambda e: print("PAGEERROR", e))
        sign_up(ctx, page, base, tmp, "omar@example.com")
        page.goto(f"{base}/{lang}create/?capture")
        world_ready(page)
        page.wait_for_selector("[data-drop]")
        fdir = tmp / "create"
        fdir.mkdir(exist_ok=True)
        at = {40: 0, 130: 1, 220: 2, 300: 3, 380: 4}          # frame -> song added (a person adding songs one by one)
        for i in range(600):
            if i in at:
                add(page, [songs[at[i]]])
            frame(page, i / 60, fdir / f"{i:04d}.png")
        encode(fdir, out / f"clip-create-{L}-phone.mp4")
        # progress: place the order, then let the fake engine go step by step
        page.wait_for_function("() => !document.querySelector('[data-continue]').disabled")
        page.click("[data-continue]")
        page.wait_for_selector("[data-order]")
        place(page)
        fdir = tmp / "progress"
        fdir.mkdir(exist_ok=True)
        release = {60: "stems", 230: "analysis", 400: "render"}
        t0 = 30.0
        for i in range(600):
            if i in release:
                engine.go[release[i]].set()
            frame(page, t0 + i / 60, fdir / f"{i:04d}.png")
            if i % 6 == 0:
                page.wait_for_timeout(120)          # real time for the page's 2 s poll to happen inside the clip
        encode(fdir, out / f"clip-progress-{L}-phone.mp4")
        ctx.close()


def encode(fdir: Path, dst: Path):
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-framerate", "60", "-i", str(fdir / "%04d.png"), "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-crf", "18", "-r", "60", str(dst)], check=True)
    print("clip", dst)


def perf(browser, out, tmp, songs):
    """Frame times in the page's own live mode (no ?capture), per page and phone/desktop, CPU 1x and 4x, on this PC."""
    tmp = tmp / str(time.time_ns())          # a fresh server each run: no account left from the last one
    tmp.mkdir(parents=True, exist_ok=True)
    engine = StagedEngine()
    rows = []
    with serving(tmp, engine) as base:
        for vname, view in (("phone", PHONE), ("desktop", DESK)):
            ctx = browser.new_context(**view)
            page = ctx.new_page()
            cdp = ctx.new_cdp_session(page)
            sign_up(ctx, page, base, tmp, f"perf-{vname}@example.com")
            for rate in (1, 4):
                cdp.send("Emulation.setCPUThrottlingRate", {"rate": rate})

                def measure(label, secs=5.0, act=None):
                    page.evaluate("() => window.__reset()")
                    if act:
                        act()
                    page.wait_for_timeout(int(secs * 1000))
                    r = page.evaluate("() => window.__stats()")
                    r.update(page=label, view=vname, cpu=rate)
                    rows.append(r)
                    print(json.dumps(r))

                page.goto(f"{base}/create/?level=0")
                page.wait_for_function("() => window.__stats")
                page.wait_for_timeout(1500)
                measure("create, empty")
                measure("create, adding 5 songs (decoding in this browser)", 8.0, lambda: add(page, songs))
                measure("create, 5 lanes at rest")
                measure("create, scrolling", 5.0, lambda: page.evaluate("() => { let y = 0, d = 1; const id = setInterval(() => { y += d * 40; if (y > 900 || y < 0) d = -d; scrollTo(0, y); }, 16); setTimeout(() => clearInterval(id), 4800); }"))
                page.wait_for_function("() => !document.querySelector('[data-continue]').disabled")
                measure("create -> confirm (transition)", 3.0, lambda: page.click("[data-continue]"))
                for e in engine.go.values():
                    e.clear()

                def order():
                    for k in ("rights", "age", "residence", "terms"):
                        page.check(f"[data-t={k}]")
                    page.click("[data-place]")
                    page.wait_for_function("() => /job=/.test(location.hash) && !!document.querySelector('[data-title]')")
                measure("confirm -> order placed, upload (transition)", 4.0, order)
                measure("progress: Desk", 4.0)
                for step, station in (("stems", "lanes"), ("analysis", "driver"), ("render", "range")):
                    def go(step=step, station=station):
                        engine.go[step].set()
                        page.wait_for_function(f"() => window.__stats().station === '{station}'", timeout=30000)
                    measure(f"progress: cut into {station.capitalize()}, then at rest", 4.0, go)
                for p in ("sign-up", "my-mixes", "account"):
                    page.goto(f"{base}/{p}/?level=0")
                    page.wait_for_function("() => window.__stats")
                    page.wait_for_timeout(1500)
                    measure(p)
            ctx.close()
    for e in engine.go.values():
        e.set()
    (out / "perf.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    run(Path(sys.argv[1]), set(sys.argv[2:]) or {"stills", "clips", "perf"})
