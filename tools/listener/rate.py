"""Rate join clips by ear: a page on this computer only (127.0.0.1), nothing is sent anywhere.

    python tools/listener/rate.py CLIPS_DIR [--ratings FILE] [--port 8765]

CLIPS_DIR is what ``python -m djai.lean.listener clips`` wrote (test mixes only): clips.json + one MP3 per join.
Each clip plays at once; press 1-5 (or click) and the next clip starts. Words are optional: type, Enter, number.
R replays, S skips. A clip is about 14-30 s and you can rate before it ends, so 20 clips take about 10 minutes.
The page never shows the listener's or the critic's score, so they cannot steer your ear.

Ratings go to FILE (default: %LOCALAPPDATA%/Sonobolt/listener/ratings.json), which must be outside any Git
work tree. A clip rated again keeps every rating; ``fit`` uses the latest.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Rate the joins</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{font:16px/1.5 system-ui,sans-serif;max-width:640px;margin:40px auto;padding:0 16px;background:#111;color:#eee}
h1{font-size:20px;margin:0 0 4px} .muted{color:#999;font-size:14px}
.bar{height:6px;background:#333;border-radius:3px;margin:16px 0}.bar i{display:block;height:6px;background:#e8b04a;border-radius:3px}
.stars{display:flex;gap:8px;margin:20px 0}
.stars button{flex:1;font-size:22px;padding:14px 0;border:1px solid #555;border-radius:8px;background:#1c1c1c;color:#eee;cursor:pointer}
.stars button:hover,.stars button:focus{border-color:#e8b04a;outline:none}
input{width:100%;box-sizing:border-box;padding:10px;font-size:15px;background:#1c1c1c;color:#eee;border:1px solid #555;border-radius:8px}
audio{width:100%;margin-top:12px} .row{display:flex;justify-content:space-between}
</style></head><body>
<h1>How smooth is this join?</h1>
<div class="muted">1 = would never share it &middot; 3 = acceptable &middot; 5 = what you would play yourself</div>
<div class="bar"><i id="p" style="width:0"></i></div>
<div class="row"><span id="what"></span><span class="muted" id="time"></span></div>
<audio id="a" controls autoplay></audio>
<div class="stars" id="s"></div>
<label class="muted" for="w">A few words (optional): type, press Enter, then the number</label>
<input id="w" autocomplete="off" placeholder="e.g. bass doubles, vocal cut mid-word, too long">
<p class="muted">Keys: 1-5 rate and go on &middot; R replay &middot; S skip</p>
<script>
let clips=[],i=0,t0=Date.now();const a=document.getElementById('a'),w=document.getElementById('w');
for(let n=1;n<=5;n++){const b=document.createElement('button');b.textContent=n;b.onclick=()=>rate(n);document.getElementById('s').append(b)}
function show(){if(i>=clips.length){document.body.innerHTML='<h1>All rated. Thank you.</h1><p class="muted">You can close this tab.</p>';return}
 const c=clips[i];a.src='clip/'+encodeURIComponent(c.file);a.play().catch(()=>{});w.value='';
 document.getElementById('what').textContent='Join '+(i+1)+' of '+clips.length;
 document.getElementById('p').style.width=(100*i/clips.length)+'%'}
async function rate(n){if(i>=clips.length)return;const body=JSON.stringify({clip:clips[i].id,rating:n,words:w.value.trim(),
 listened_s:Math.round(a.currentTime*10)/10});i++;show();   // move on first: a fast second press rates the next clip, not this one again
 const r=await fetch('rate',{method:'POST',headers:{'Content-Type':'application/json'},body}).catch(()=>null);
 if(!r||!r.ok)alert('That rating was not saved. Is the rate.py window still open?')}
document.addEventListener('keydown',e=>{if(e.target===w){if(e.key==='Enter')w.blur();return}
 if(/^[1-5]$/.test(e.key)){e.preventDefault();rate(+e.key)}else if(e.key==='r'||e.key==='R'){a.currentTime=0;a.play()}
 else if(e.key==='s'||e.key==='S'){i++;show()}});
setInterval(()=>{const s=Math.round((Date.now()-t0)/1000);document.getElementById('time').textContent=Math.floor(s/60)+':'+String(s%60).padStart(2,'0')},1000);
fetch('clips').then(r=>r.json()).then(j=>{clips=j;show()});
</script></body></html>"""


def default_ratings() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Sonobolt" / "listener" / "ratings.json"


def in_git(p: Path) -> bool:
    d = p.parent
    d.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["git", "-C", str(d), "rev-parse", "--is-inside-work-tree"], capture_output=True, text=True)
    return r.returncode == 0 and r.stdout.strip() == "true"


def make_handler(clips_dir: Path, ratings: Path, order: list[dict]):
    files = {c["file"] for c in order}

    class H(BaseHTTPRequestHandler):
        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):        # noqa: N802 - http.server's name
            if self.path in ("/", "/index.html"):
                return self._send(200, PAGE.encode(), "text/html; charset=utf-8")
            if self.path == "/clips":
                return self._send(200, json.dumps([{"id": c["id"], "file": c["file"]} for c in order]).encode(),
                                  "application/json")
            if self.path.startswith("/clip/"):
                from urllib.parse import unquote
                name = unquote(self.path[len("/clip/"):])
                if name in files:          # only the clips listed in clips.json: no path from the browser reaches the disk
                    return self._send(200, (clips_dir / name).read_bytes(), "audio/mpeg")
            self._send(404, b"not found", "text/plain")

        def do_POST(self):       # noqa: N802
            if self.path != "/rate":
                return self._send(404, b"not found", "text/plain")
            r = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if r.get("clip") not in {c["id"] for c in order} or r.get("rating") not in (1, 2, 3, 4, 5):
                return self._send(400, b"bad rating", "text/plain")
            data = json.loads(ratings.read_text(encoding="utf-8")) if ratings.exists() else {"ratings": []}
            data["ratings"].append({"clip": r["clip"], "rating": r["rating"], "words": str(r.get("words", ""))[:500],
                                    "listened_s": r.get("listened_s"), "clips_dir": str(clips_dir),
                                    "at": time.strftime("%Y-%m-%dT%H:%M:%S")})
            tmp = ratings.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
            tmp.replace(ratings)           # never a half-written file
            self._send(200, b"ok", "text/plain")

        def log_message(self, *a):
            pass
    return H


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("clips", type=Path)
    ap.add_argument("--ratings", type=Path, default=default_ratings())
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    if in_git(a.ratings):
        raise SystemExit(f"{a.ratings} is inside a Git work tree: keep ratings out of Git (use --ratings)")
    order = json.loads((a.clips / "clips.json").read_text())
    done = set()
    if a.ratings.exists():
        done = {r["clip"] for r in json.loads(a.ratings.read_text(encoding="utf-8")).get("ratings", [])}
    todo = [c for c in order if c["id"] not in done]
    import random
    random.Random(7).shuffle(todo)          # mixes and joins interleaved, so one mix's sound doesn't set the scale
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(a.clips, a.ratings, todo))
    print(f"{len(todo)} clips to rate ({len(done)} already rated). Open http://127.0.0.1:{a.port}/  - ratings: {a.ratings}")
    srv.serve_forever()


if __name__ == "__main__":
    main()
