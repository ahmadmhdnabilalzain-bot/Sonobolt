#!/usr/bin/env python3
"""Real end-to-end job against the actual web app, over HTTP, with the real engine.

    . env.sh; export PYTHONPATH=$PWD/src
    python tools/qa/e2e_job.py --data $DJ/work/out/e2e_data --inputs $DJ/work/inputs job corrupt kill kill2 full

Scenarios (each starts its own server on 127.0.0.1 and stops it after):
  job      3 songs as one zip, DJ mix: customer view, the emailed link (written to a file, never sent),
           download, invoice, then simulated expiry: audio gone, evidence stays
  corrupt  2 songs + one damaged file: the damaged file is refused, the mix still completes
  kill     3 songs, the server is killed mid-job and restarted: resumed, or failed with a void invoice;
           meanwhile a second server on the same data folder must refuse to start
  kill2    killed twice: the job fails with a clear message and a void invoice
  full     3 songs, Full songs preset

Test values only (no personal data, no payment). Writes <data>/report_<scenario>.json and exits 1
on any failed check. Needs a free CPU: a job takes minutes per song. It never touches $DJ/work/tracks.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import random
import re
import secrets
import signal
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import requests

NAME, EMAIL = "E2E Test", "e2e@example.test"
AUDIO = {".mp3", ".wav", ".flac", ".m4a", ".npy", ".npz", ".ogg"}
TERMINAL = {"done", "failed", "review"}
HIDDEN = re.compile(r"stem|demucs|critic|whisper|mvsep|separat|model|stage|verdict|finding|traceback", re.I)


class Server:
    def __init__(self, data: Path, port: int, token: str, **env):
        self.data, self.port, self.token, self.env = data, port, token, env
        self.url = f"http://127.0.0.1:{port}"
        self.proc = None

    def start(self) -> None:
        env = {**os.environ, "DJAI_DATA": str(self.data), "DJAI_ADMIN_TOKEN": self.token,
               "PYTHONUNBUFFERED": "1", "DJAI_MAIL_DRYRUN": str(self.data / "mail.jsonl"),
               "DJAI_PUBLIC_URL": self.url, **self.env}
        log = open(self.data / "server.log", "ab")
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "djai.lean.web.app:app", "--host", "127.0.0.1",
             "--port", str(self.port), "--workers", "1"],
            env=env, stdout=log, stderr=log, start_new_session=os.name != "nt")
        for _ in range(120):
            try:
                if requests.get(self.url + "/health", timeout=2).status_code == 200:
                    return
            except requests.RequestException:
                pass
            if self.proc.poll() is not None:
                raise SystemExit(f"server exited with {self.proc.returncode}; see {self.data / 'server.log'}")
            time.sleep(1)
        raise SystemExit("server did not become healthy")

    def kill(self) -> None:
        """Hard kill of the server and its children (demucs), like a crash or `docker kill`."""
        if self.proc is None or self.proc.poll() is not None:
            return
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)], capture_output=True)
        else:
            os.killpg(self.proc.pid, signal.SIGKILL)
        self.proc.wait(30)


class Checks:
    def __init__(self):
        self.rows = []

    def __call__(self, name: str, ok, detail="") -> bool:
        self.rows.append({"check": name, "ok": bool(ok), "detail": str(detail)[:300]})
        print(f"[{'ok' if ok else 'FAIL'}] {name} {detail if not ok else ''}", flush=True)
        return bool(ok)

    @property
    def failed(self):
        return [r for r in self.rows if not r["ok"]]


def corrupt_file(src: Path, dest: Path) -> Path:
    """A real MP3's first 64 KB (so it passes the header check), then noise."""
    rng = random.Random(7)
    dest.write_bytes(src.read_bytes()[:65536] + rng.randbytes(4 * 1024 * 1024))
    return dest


def as_zip(paths: list[Path]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for p in paths:
            z.write(p, f"songs/{p.name}")
    return buf.getvalue()


def detail(srv: Server, job_id: str) -> dict:
    """The owner's view of a job; the customer's is checked in ``check_delivery``."""
    return requests.get(f"{srv.url}/api/admin/jobs/{job_id}", headers={"X-Admin-Token": srv.token}, timeout=30).json()


def submit(srv: Server, paths: list[Path], preset: str, hours: float, zipped: bool = False) -> dict:
    handles = ([("files", ("songs.zip", io.BytesIO(as_zip(paths)), "application/zip"))] if zipped
               else [("files", (p.name, p.open("rb"), "audio/mpeg")) for p in paths])
    try:
        r = requests.post(srv.url + "/api/jobs", files=handles, timeout=600, data={
            "preset": preset, "hours": str(hours), "rights": "1", "age": "1", "terms": "1",
            "name": NAME, "email": EMAIL})
    finally:
        for _, (_, f, _) in handles:
            f.close()
    r.raise_for_status()
    return r.json()


SEEN_WORDS: dict[str, set[str]] = {}


def wait(srv: Server, job_id: str, *, until=lambda j: j["status"] in TERMINAL, timeout=4 * 3600, timings=None) -> dict:
    """Poll until ``until(job)``; ``timings`` collects first-seen times of each running stage."""
    t0, last = time.time(), None
    while time.time() - t0 < timeout:
        try:
            job = detail(srv, job_id)
        except requests.RequestException as exc:
            if srv.proc.poll() is not None:
                raise SystemExit(f"server died while waiting (exit {srv.proc.returncode})") from exc
            time.sleep(5)
            continue
        SEEN_WORDS.setdefault(job_id, set()).update(lyric_shingles(srv.data / "jobs" / job_id))
        cur = (job.get("status"), job.get("stage"))
        if cur != last:
            print(f"{time.strftime('%H:%M:%S')} {cur[0]} / {cur[1]}", flush=True)
            if timings is not None:
                timings.append({"t": round(time.time() - t0, 1), "status": cur[0], "stage": cur[1]})
            last = cur
        if until(job):
            return job
        time.sleep(3)
    raise SystemExit(f"job {job_id} still {last} after {timeout} s: a hang")


def stage_seconds(timings: list[dict]) -> dict:
    out = {}
    for a, b in zip(timings, timings[1:]):
        if a["status"] == "running":
            out[a["stage"]] = round(b["t"] - a["t"], 1)
    return out


def lyric_shingles(job_dir: Path) -> set[str]:
    """Runs of 4 sung words from the job's own transcripts, to search for in what stays. ``wait`` collects them
    while the job runs, as the transcripts go when the mix is ready (DJAI-157)."""
    out = set()
    for f in job_dir.glob("work/tracks/*/asr*.json"):
        words = re.findall(r'"(?:word|text)":\s*"([^"]+)"', f.read_text(encoding="utf-8", errors="replace"))
        words = [w.strip().lower() for w in words if w.strip()]
        out |= {" ".join(words[i:i + 4]) for i in range(0, max(0, len(words) - 3), 7)}
    return {s for s in out if len(s) > 15}


def finish_review(srv: Server, job: dict, c: Checks) -> dict:
    """A mix the critic held: approve it through the admin route, as a person would."""
    if job["status"] != "review":
        return job
    held = requests.get(srv.url + "/api/admin/reviews", headers={"X-Admin-Token": srv.token}, timeout=30).json()
    print("held for review:", json.dumps([r["review"] for r in held["reviews"] if r["id"] == job["id"]])[:800], flush=True)
    r = requests.post(f"{srv.url}/api/admin/jobs/{job['id']}/review", json={"approve": True, "note": "e2e run"},
                      headers={"X-Admin-Token": srv.token}, timeout=30)
    c("held mix can be approved", r.status_code == 200, r.text[:200])
    return detail(srv, job["id"])


def check_delivery(srv: Server, job: dict, c: Checks, tmp: Path) -> dict:
    jid = job["id"]
    c("job is done", job["status"] == "done", job.get("error"))
    if job["status"] != "done":
        return {}
    jd = srv.data / "jobs" / jid
    left = sorted(p.relative_to(jd).as_posix() for p in jd.rglob("*") if p.is_file())
    c("at ready only the mix and the records are left (DJAI-157)",
      left == ["attestation.json", "job.json", "out/mix.mp3", "out/mix_report.json", "out/set_plan.json"], left)
    res = requests.get(srv.url + job["result"]["download_url"], params={"download": 1}, timeout=600)
    c("mix downloads", res.status_code == 200 and res.headers["content-type"].startswith("audio/mpeg"), res.status_code)
    mp3 = tmp / f"{jid}.mp3"
    mp3.write_bytes(res.content)
    probed = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                             "default=nw=1:nk=1", str(mp3)], capture_output=True, text=True).stdout.strip()
    dur = float(probed or 0)
    c("mix is playable and about the reported length", abs(dur - job["result"]["duration_s"]) < 2, (dur, job["result"]["duration_s"]))
    part = requests.get(srv.url + job["result"]["download_url"], headers={"Range": "bytes=0-99"}, timeout=60)
    c("download supports Range", part.status_code == 206 and len(part.content) == 100, part.status_code)
    mp3.unlink()
    inv = requests.get(f"{srv.url}/api/jobs/{jid}/invoice", timeout=30).json()
    c("invoice is final for the delivered length", inv.get("billing") == "final", inv.get("billing"))
    c("invoice is never above the quote", float(inv["total_amount"]) <= float(inv["quoted_total"]), inv)
    c("public invoice has no name or email", EMAIL not in json.dumps(inv) and NAME not in json.dumps(inv))
    c("invoice is in AED with no VAT line", inv.get("currency") == "AED" and "vat" not in json.dumps(inv).lower(), inv)
    public = requests.get(f"{srv.url}/api/jobs/{jid}", timeout=30)
    c("job link has no name or email", EMAIL not in public.text and NAME not in public.text)
    c("customer view hides the process", public.json()["state"] == "ready" and public.json()["percent"] == 100
      and not HIDDEN.search(public.text), public.text[:300])
    tracks = public.json()["tracks"]
    c("one line per track, measured", tracks and all(set(t) == {"title", "bpm", "camelot", "key", "energy"} and t["bpm"]
                                                     and t["camelot"] and t["key"] and 0 <= t["energy"] <= 1 for t in tracks), tracks)
    c("invoice page renders", requests.get(f"{srv.url}/api/jobs/{jid}/invoice.html", timeout=30).status_code == 200)
    mails = [json.loads(x) for x in (srv.data / "mail.jsonl").read_text(encoding="utf-8").splitlines()]
    c("the email went to the order's address, once", [m["to"] for m in mails] == [EMAIL], [m["to"] for m in mails])
    link = re.search(r"/download/\S+", mails[-1]["text"]).group(0)
    got = requests.get(srv.url + link, timeout=600)
    c("emailed link downloads the same mix", got.status_code == 200 and got.content == res.content, got.status_code)
    c("emailed link supports Range", requests.get(srv.url + link, headers={"Range": "bytes=0-99"}, timeout=60).status_code == 206)
    c("the 24 hours start at the send", abs(job["expires_at"] - job["delivery"]["sent_at"] - 24 * 3600) < 5
      and public.json()["emailed"] is True, job["delivery"])
    log = (srv.data / "server.log").read_text(encoding="utf-8", errors="replace")
    token = link.rsplit("/", 1)[1]
    c("download token in no log or record", token not in log and token not in (srv.data / "jobs" / jid / "job.json").read_text(encoding="utf-8"))
    return {"duration_s": job["result"]["duration_s"], "tracks": len(job["result"]["tracklist"]),
            "transitions": len(job["result"]["transitions"]), "invoice_total": inv["total_amount"],
            "quality": job.get("quality"), "revise": job["result"].get("revise"), "track_lines": tracks, "link": link}


def check_expiry(srv: Server, job_id: str, c: Checks) -> None:
    jd = srv.data / "jobs" / job_id
    shingles = SEEN_WORDS.get(job_id, set())
    srv.kill()
    rec = json.loads((jd / "job.json").read_text(encoding="utf-8"))
    rec["expires_at"] = time.time() - 60          # as if the 24 hours had passed
    (jd / "job.json").write_text(json.dumps(rec), encoding="utf-8")
    srv.start()                                   # the cleanup runs at start
    for _ in range(60):
        job = detail(srv, job_id)
        if job.get("audio_deleted"):
            break
        time.sleep(1)
    c("audio deleted after expiry", job.get("audio_deleted"), job)
    mix = requests.get(f"{srv.url}/api/jobs/{job_id}/mix.mp3", timeout=30)
    c("download answers 410 Gone", mix.status_code == 410, mix.status_code)
    kept = [p for p in jd.rglob("*") if p.is_file()]
    c("no audio left in the job folder", not [p for p in kept if p.suffix.lower() in AUDIO], [p.name for p in kept])
    c("uploads, songs and work are gone", not any((jd / d).exists() for d in ("uploads", "songs", "work")))
    att = json.loads((jd / "attestation.json").read_text(encoding="utf-8"))
    c("evidence record stays", att.get("job_id") == job_id and att.get("files_sha256") and att.get("statements"))
    c("order record stays", (jd / "job.json").exists() and (jd / "out" / "set_plan.json").exists())
    c("invoice stays", requests.get(f"{srv.url}/api/jobs/{job_id}/invoice", timeout=30).status_code == 200)
    leaked = []
    for p in [*kept, srv.data / "server.log", srv.data / "invoices" / f"{job_id}.json"]:
        text = p.read_text(encoding="utf-8", errors="replace").lower() if p.exists() else ""
        leaked += [(p.name, s) for s in shingles if s in text]
    c(f"no lyrics in what stays or in the log ({len(shingles)} word runs searched)", not leaked, leaked[:3])
    log = (srv.data / "server.log").read_text(encoding="utf-8", errors="replace")
    c("no name or email in the server log", EMAIL not in log and NAME not in log)


def run(scenario: str, args, c: Checks) -> dict:
    data = Path(args.data).absolute() / scenario
    data.mkdir(parents=True, exist_ok=True)
    songs = [Path(args.inputs) / f"{s}.mp3" for s in args.songs.split(",")]
    srv = Server(data, args.port, secrets.token_hex(16))
    report: dict = {"scenario": scenario, "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    srv.start()
    try:
        timings: list[dict] = []
        t0 = time.time()
        if scenario == "job":
            created = submit(srv, songs, "dj", args.hours, zipped=True)
            jid = created["id"]
            job = finish_review(srv, wait(srv, jid, timings=timings), c)
            report.update(check_delivery(srv, job, c, data))
            report["job"] = jid
            check_expiry(srv, jid, c)
            gone = requests.get(srv.url + report.pop("link"), timeout=30)
            c("emailed link answers 410 Gone after expiry", gone.status_code == 410, gone.status_code)
        elif scenario == "corrupt":
            bad = corrupt_file(songs[0], data / "damaged.mp3")
            jid = submit(srv, [*songs[:2], bad], "dj", args.hours)["id"]
            job = finish_review(srv, wait(srv, jid, timings=timings), c)
            rows = {s["filename"]: s for s in job.get("songs", [])}
            c("damaged file is refused with a reason", rows.get("damaged.mp3", {}).get("status") == "refused"
              and rows["damaged.mp3"].get("error"), rows.get("damaged.mp3"))
            report["damaged"] = rows.get("damaged.mp3")
            report.update(check_delivery(srv, job, c, data))
            report.pop("link", None)
            bad.unlink(missing_ok=True)
        elif scenario == "full":
            jid = submit(srv, songs, "full", args.hours * 2)["id"]
            job = finish_review(srv, wait(srv, jid, timings=timings), c)
            report.update(check_delivery(srv, job, c, data))
        elif scenario == "kill":
            jid = submit(srv, songs, "dj", args.hours)["id"]
            wait(srv, jid, until=lambda j: j.get("stage") == args.kill_stage or j["status"] in TERMINAL, timings=timings)
            time.sleep(args.kill_after)
            print(f"killing the server during {args.kill_stage}", flush=True)
            srv.kill()
            srv.start()
            second = Server(data, args.port + 1, srv.token)
            try:
                second.start()
                c("a second worker on the same data folder refuses to start", False, "it started")
                second.kill()
            except SystemExit as exc:
                c("a second worker on the same data folder refuses to start", "exited" in str(exc), exc)
            first = detail(srv, jid)
            c("after restart the job is queued, running or failed, not stuck", first["status"] in ("queued", "running", "failed"), first["status"])
            job = finish_review(srv, wait(srv, jid, timings=timings), c)
            report["after_restart"] = {"status": job["status"], "error": job.get("error"), "attempts": job.get("attempts")}
            if job["status"] == "done":
                report.update(check_delivery(srv, job, c, data))
            else:
                inv = requests.get(f"{srv.url}/api/jobs/{jid}/invoice", timeout=30).json()
                c("failed job has a void invoice and a clear message", inv.get("status") == "void" and job.get("error"), inv)
        elif scenario == "kill2":
            jid = submit(srv, songs, "dj", args.hours)["id"]
            for attempt in (1, 2):
                wait(srv, jid, until=lambda j: j.get("attempts") == attempt and j["stage"] == "stems", timings=timings)
                time.sleep(args.kill_after)
                srv.kill()
                srv.start()
            job = wait(srv, jid, timeout=60)
            inv = requests.get(f"{srv.url}/api/jobs/{jid}/invoice", timeout=30).json()
            report["after_restarts"] = {"status": job["status"], "error": job.get("error")}
            c("two kills: failed, clear message, void invoice", job["status"] == "failed" and "restarted" in (job.get("error") or "")
              and inv.get("status") == "void", (job["status"], job.get("error"), inv.get("status")))
        report["seconds"] = round(time.time() - t0, 1)
        report["stages"] = stage_seconds(timings)
        report["health"] = requests.get(srv.url + "/health", timeout=10).json()
        return report
    finally:
        srv.kill()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenarios", nargs="+", choices=("job", "corrupt", "kill", "kill2", "full"))
    ap.add_argument("--data", required=True, help="data folder for this run (a subfolder per scenario)")
    ap.add_argument("--inputs", required=True, help="folder with the test songs")
    ap.add_argument("--songs", default="31,34,36")
    ap.add_argument("--hours", type=float, default=0.1)
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--kill-stage", default="analysis")
    ap.add_argument("--kill-after", type=float, default=20.0)
    args = ap.parse_args()
    bad = 0
    for sc in args.scenarios:
        c = Checks()
        report = run(sc, args, c)
        report["checks"] = c.rows
        out = Path(args.data).absolute() / f"report_{sc}.json"
        out.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({k: v for k, v in report.items() if k != "checks"}, indent=1, ensure_ascii=False))
        print(f"{sc}: {len(c.rows) - len(c.failed)}/{len(c.rows)} checks passed; report {out}", flush=True)
        bad += len(c.failed)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
