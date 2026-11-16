#!/usr/bin/env python3
"""Cut the MUSDB18-HQ benchmark clips (tools/stemlab/clips.py, same windows) without downloading the 22.7 GB zip: the
zip is read over HTTP range requests from Zenodo, member by member, so only the test tracks' WAVs travel and nothing
but the 30 s windows is written to disk.

usage: python tools/stemlab/clips_remote.py OUT_DIR [--url URL]

Why: on 16 Nov 2026 Zenodo answered 403 to the RunPod pods (run 43890475162) while it answered the agent's session. The
clips (20 x 5 FLAC, about 300 MB) then go to the private draft release djai-private-musdb-eval-20261116 as
evaluation-only inputs of the eval jobs (DJAI-240: research use for comparison only, never training, never product
audio, never Git); the release is deleted after the final scoreboard (docs/stems/RUNS.md).
"""
from __future__ import annotations

import argparse
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clips  # noqa: E402

URL = "https://zenodo.org/api/records/3338373/files/musdb18hq.zip/content"
UA = "sonobolt-stems-eval/1 (research evaluation, MUSDB18-HQ test set)"


class RangeFile(io.RawIOBase):
    """A seekable read-only file over HTTP range requests (what zipfile needs: seek, tell, read)."""

    def __init__(self, url: str, opener=None):
        self.url, self.pos = url, 0
        self.open = opener or (lambda req: urllib.request.urlopen(req, timeout=300))
        r = self.open(urllib.request.Request(url, headers={"User-Agent": UA, "Range": "bytes=0-0"}))
        self.size = int(r.headers["Content-Range"].split("/")[1])
        r.read()

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = {0: off, 1: self.pos + off, 2: self.size + off}[whence]
        return self.pos

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        if n == 0 or self.pos >= self.size:
            return b""
        end = min(self.size, self.pos + n) - 1
        r = self.open(urllib.request.Request(self.url, headers={"User-Agent": UA, "Range": f"bytes={self.pos}-{end}"}))
        data = r.read()
        self.pos += len(data)
        return data

    def readinto(self, b):
        data = self.read(len(b))
        b[:len(data)] = data
        return len(data)


def cut(z, out: Path, seconds: int = 30) -> list[dict]:
    """clips.py's rule and ids, writing each clip as soon as it is cut (clips.main holds every window of 50 tracks in
    memory, about 2 GB, which this session's memory limit refused). The 17 labelled picks are m00-m16 in PICKS order;
    the pop/ballad candidates keep only their start and levels until the 3 with the quietest drums are known."""
    import soundfile as sf
    meta, pop, sr = [], [], 44100

    def write(i: int, g: str, t: str, how: str, start: int, lv: dict, st: dict) -> None:
        d = out / f"m{i:02d}"
        d.mkdir(parents=True, exist_ok=True)
        win = slice(start * sr, (start + seconds) * sr)
        sf.write(d / "mixture.flac", clips.read(z, t, "mixture")[win], sr, subtype="PCM_16")
        for k, x in st.items():
            sf.write(d / f"{k}.flac", x[win], sr, subtype="PCM_16")
        meta.append({"id": f"m{i:02d}", "track": t, "genre": g, "assigned": how, "start_s": start, "seconds": seconds,
                     "level_re_mix_db": lv})
        print(meta[-1]["id"], g, "|", t, start, lv, flush=True)

    jobs = [(g, t, how) for g, (ts, how) in clips.PICKS.items() for t in ts]
    for i, (g, t, how) in enumerate(jobs):
        st = {k: clips.read(z, t, k) for k in clips.STEMS}
        start, lv = clips.best_window(st, seconds)
        write(i, g, t, how, start, lv, st)
    for t in clips.POP_ROCK:
        st = {k: clips.read(z, t, k) for k in clips.STEMS}
        start, lv = clips.best_window(st, seconds)
        pop.append((lv["drums"], t, start, lv))
        print("pop candidate", t, lv["drums"], flush=True)
    for j, (_, t, start, lv) in enumerate(sorted(pop, key=lambda r: r[0])[:3]):     # stable: ties keep POP_ROCK order, as clips.py
        st = {k: clips.read(z, t, k) for k in clips.STEMS}
        write(len(jobs) + j, clips.POP, t, "Pop/Rock label; drums level rule", start, lv, st)
    (out / "clips.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--url", default=URL)
    ap.add_argument("--seconds", type=int, default=30)
    a = ap.parse_args(argv)
    z = zipfile.ZipFile(io.BufferedReader(RangeFile(a.url), buffer_size=8 << 20))
    cut(z, Path(a.out), a.seconds)
    return 0


if __name__ == "__main__":
    sys.exit(main())
