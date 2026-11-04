"""Make MVSEP stems for the private inputs and keep them in a private draft release.

Runs in GitHub Actions (the only place MVSEP_API_KEY exists). One tar per song
(`NN-stems.tar`, the layout `analyze.import_mvsep` reads). A song whose tar is
already in the release is skipped, so a re-run does not pay twice. Cost guard:
`mvsep.cost_plan` refuses anything over MVSEP_MAX_USD_PER_SONG before upload.
Logs carry order numbers and credits only.
usage: mvsep_release.py INPUTS_DIR STEMS_TAG
"""
import json, subprocess, sys, tarfile, tempfile
from pathlib import Path

from djai.lean.web import mvsep


def gh(*a):
    return subprocess.run(["gh", *a], check=True, capture_output=True, text=True).stdout


def duration(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(p)], check=True, capture_output=True, text=True).stdout)


def main(inputs, tag):
    try:
        gh("release", "view", tag)
    except subprocess.CalledProcessError:
        gh("release", "create", tag, "--draft", "--title", "Private MVSEP stems (not for git)",
           "--notes", "Private stems for DJAI testing. Never commit these.")
    have = {a["name"] for a in json.loads(gh("release", "view", tag, "--json", "assets"))["assets"]}
    client = mvsep.MvsepClient(mvsep.api_key())
    print("credits at start:", client.balance(), flush=True)
    failed = []
    for src in sorted(Path(inputs).glob("[0-9][0-9]-*.mp3")):
        n = src.name[:2]
        name = f"{n}-stems.tar"
        if name in have:
            print(n, "already released", flush=True)
            continue
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / n
            try:
                client.fetch_stems(src, dest, duration(src), log=lambda m: print(n, m, flush=True))
            except mvsep.MvsepRefused as e:   # static, key-free text; this song falls back to local HTDemucs
                print(n, "refused:", e, flush=True)
                failed.append(n)
                continue
            tar = Path(td) / name
            with tarfile.open(tar, "w") as t:
                for r in mvsep.ROLES:
                    t.add(dest / f"{r}.mp3", arcname=f"{n}/{r}.mp3")
            gh("release", "upload", tag, str(tar))
            print(n, "released", flush=True)
    print("credits at end:", client.balance(), "not separated:", failed, flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
