"""The four moments that must hold 60 fps, measured with the page's own work only: adding five songs, Create to Confirm, the
start of the upload and the Ready page opening. For each: the worst frame, and every main-thread task over 16 ms, named
from a devtools.timeline trace (what the Performance panel shows as long tasks).

The songs reach the page through a drop event built in the page from files first handed to a spare input, so the test's own
file hand-over (Playwright giving the browser 17.5 MB) is outside every window. The app and fake engine are world_capture's.

  python site-v3/tools/world_moments.py WORK_DIR [CPU_RATE=1]     prints one line per moment
"""
from __future__ import annotations

import collections
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import world_capture as W  # noqa: E402  (also puts the app on the path, in UTF-8 mode)
from playwright.sync_api import sync_playwright  # noqa: E402

GAPS = "() => { window.__gaps = []; let last = 0; const f = (t) => { if (last) window.__gaps.push(t - last); last = t; requestAnimationFrame(f); }; requestAnimationFrame(f); }"
WORST = "() => { const g = window.__gaps; window.__gaps = []; return Math.round(Math.max(0, ...g)); }"
DROP = """() => { const dt = new DataTransfer(); for (const f of document.getElementById('spare').files) dt.items.add(f);
  dispatchEvent(new DragEvent('drop', { dataTransfer: dt, cancelable: true })); }"""
TASKS = ('RunTask', 'ThreadControllerImpl::RunTask')


def long_tasks(events: list[dict]) -> list[tuple[int, list]]:
    """Main-thread tasks over 16 ms, each with the five largest kinds of work inside it (ms)."""
    threads = collections.Counter(e['tid'] for e in events if e.get('name') in ('Layout', 'FunctionCall'))
    if not threads:
        return []
    tid = threads.most_common(1)[0][0]
    out = []
    for t in (e for e in events if e.get('tid') == tid and e.get('name') in TASKS and e.get('dur', 0) > 16000):
        inside = collections.Counter()
        for e in events:
            if e.get('tid') == tid and e.get('ph') == 'X' and e['name'] not in TASKS and t['ts'] <= e['ts'] and e['ts'] + e.get('dur', 0) <= t['ts'] + t['dur']:
                inside[e['name']] += e.get('dur', 0)
        out.append((round(t['dur'] / 1000), [(k, round(v / 1000)) for k, v in inside.most_common(5)]))
    return out


def main(work: Path, rate: int) -> None:
    work.mkdir(parents=True, exist_ok=True)
    songs = []
    for i, (bpm, title, dur) in enumerate(W.TEMPOS):
        p = work / f'{title}.mp3'
        if not p.exists():
            W.make_song(p, bpm, i, dur)
        songs.append(str(p))
    tmp = work / str(time.time_ns())
    tmp.mkdir()
    engine = W.RealMixEngine()
    with W.serving(tmp, engine) as base, sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.environ.get('CHANNEL', 'msedge'), args=W.ARGS)
        ctx = browser.new_context(**W.PHONE)
        ctx.add_init_script(W.UPLOAD_HOLD)
        page = ctx.new_page()
        cdp = ctx.new_cdp_session(page)
        W.sign_up(ctx, page, base, tmp, 'moments@example.com')
        page.goto(f'{base}/create/?level=0')
        page.wait_for_selector('[data-drop]')
        page.evaluate("() => { const i = document.createElement('input'); i.type = 'file'; i.multiple = true; i.id = 'spare'; i.hidden = true; document.body.append(i); }")
        page.set_input_files('#spare', songs)
        page.wait_for_timeout(1500)
        cdp.send('Emulation.setCPUThrottlingRate', {'rate': rate})
        page.evaluate(GAPS)
        events, done = [], []
        cdp.on('Tracing.dataCollected', lambda e: events.extend(e['value']))
        cdp.on('Tracing.tracingComplete', lambda e: done.append(1))

        def moment(name, act, settle_ms=3000):
            events.clear()
            done.clear()
            cdp.send('Tracing.start', {'categories': 'devtools.timeline,disabled-by-default-devtools.timeline', 'transferMode': 'ReportEvents'})
            page.evaluate(WORST)
            act()
            page.wait_for_timeout(settle_ms)
            worst = page.evaluate(WORST)
            cdp.send('Tracing.end')
            while not done:
                page.wait_for_timeout(100)
            tasks = long_tasks(events)
            print(f'{name}: worst frame {worst} ms; longest main-thread task {max((d for d, _ in tasks), default=0)} ms; {tasks[:3]}', flush=True)

        moment('add five songs', lambda: page.evaluate(DROP), 9000)
        page.wait_for_function("() => !document.querySelector('[data-continue]').disabled")
        moment('create -> confirm', lambda: page.click('[data-continue]'))
        for k in ('rights', 'age', 'residence', 'terms'):
            page.check(f'[data-t={k}]')
        W.SCAN.clear()
        moment('upload start', lambda: (page.click('[data-place]'), page.wait_for_function("() => typeof window.__upTo === 'function'")), 1500)
        page.evaluate('() => window.__upRamp(2000)')
        page.wait_for_function('() => !!(window.__sbw || {}).checking', timeout=60000)
        W.SCAN.set()
        page.wait_for_function("() => /job=/.test(location.hash) && !!document.querySelector('[data-title]')", timeout=60000)
        for e in engine.go.values():
            e.set()
        jid = page.evaluate("() => (location.hash.match(/job=([0-9a-f]+)/) || [])[1]")
        for _ in range(300):          # the server makes the mix first, outside the window
            if page.evaluate("async (id) => (await (await fetch('/api/jobs/' + id)).json()).state", jid) == 'ready':
                break
            page.wait_for_timeout(1000)
        moment('ready opening', lambda: None, 5000)          # the page's own 2 s poll finds the mix inside the window
        browser.close()


if __name__ == '__main__':
    main(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 1)
