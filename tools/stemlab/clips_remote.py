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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--url", default=URL)
    ap.add_argument("--seconds", type=int, default=30)
    a = ap.parse_args(argv)
    f = io.BufferedReader(RangeFile(a.url), buffer_size=8 << 20)
    orig = clips.zipfile.ZipFile
    clips.zipfile.ZipFile = lambda _path: orig(f)          # clips.main opens its zip argument; hand it the remote one
    try:
        clips.main(["remote.zip", a.out, "--seconds", str(a.seconds)])
    finally:
        clips.zipfile.ZipFile = orig
    return 0


if __name__ == "__main__":
    sys.exit(main())
