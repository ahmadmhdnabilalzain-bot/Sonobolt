#!/usr/bin/env python3
"""Cut the benchmark clips from MUSDB18-HQ (Zenodo record 3338373, research use only) before any model runs.

usage: clips.py MUSDB18HQ.ZIP OUT_DIR [--seconds 30]
Writes OUT_DIR/<id>/{mixture,vocals,drums,bass,other}.flac and OUT_DIR/clips.json. Test split only: the MUSDB-trained
models never saw it. Genre labels are SigSep's tracklist.csv; the owner-genre column is ours, and where it is our reading
rather than the label it says so. The window rule is fixed here, on the truth stems: the window whose quietest stem is
loudest, so no stem is silent and SDR stays defined. Pop/ballad: the three Pop/Rock tracks with the quietest drums in
their window (a ballad proxy), chosen by that number alone.
"""
import argparse
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import soundfile as sf

STEMS = ("vocals", "drums", "bass", "other")
# owner genre -> (MUSDB test tracks, how the genre was assigned). R&B and Latin/reggaeton have no test track.
PICKS = {
    "EDM/electronic": (["Girls Under Glass - We Feel Alright", "PR - Happy Daze", "PR - Oh No", "Skelpolu - Resurrection"], "label Electronic"),
    "Metal/rock": (["Hollow Ground - Ill Fate", "James Elder & Mark M Thompson - The English Actor", "Timboz - Pony",
                    "We Fell From The Sky - Not You", "Angels In Amplifiers - I'm Alright"], "label Heavy Metal, and Rock"),
    "Rap/hip-hop": (["Little Chicago's Finest - My Own", "M.E.R.C. Music - Knockout", "Side Effects Project - Sing With Me"], "label Rap"),
    "Reggae (nearest to reggaeton/latin)": (["Arise - Run Run Run", "The Sunshine Garcia Band - For I Am The Moon"], "label Reggae; not reggaeton"),
    "World/funk (our reading)": (["Sambasevam Shanmugam - Kaathaadi", "Enda Reilly - Cur An Long Ag Seol", "Moosmusic - Big Dummy Shake"],
                                 "labelled Pop/Rock; Tamil, Irish-language and funk by our reading"),
}
POP = "Pop/ballad (quietest drums among Pop/Rock)"
POP_ROCK = ["Al James - Schoolboy Facination", "AM Contra - Heart Peripheral", "Ben Carrigan - We'll Talk About It All Tonight",
            "BKS - Bulldozer", "BKS - Too Much", "Bobby Nobody - Stitch Up", "Buitraker - Revo X", "Carlos Gonzalez - A Place For Us",
            "Cristina Vane - So Easy", "Detsky Sad - Walkie Talkie", "Forkupines - Semantics", "Georgia Wonder - Siren",
            "Juliet's Rescue - Heartbeats", "Louis Cressy Band - Good Time", "Lyndsey Ollard - Catching Up", "Motor Tapes - Shore",
            "Mu - Too Bright", "Nerve 9 - Pray For The Rain", "Punkdisco - Oral Hygiene", "Raft Monk - Tiring", "Secretariat - Borderline",
            "Secretariat - Over The Top", "Signe Jakobsen - What Have You Done To Me", "Speak Softly - Broken Man",
            "Speak Softly - Like Horses", "The Doppler Shift - Atrophy", "The Easton Ellises - Falcon 69",
            "The Easton Ellises (Baumi) - SDRNR", "The Long Wait - Dark Horses", "The Mountaineering Club - Mallory",
            "Tom McKenzie - Directions", "Triviul feat. The Fiend - Widow", "Zeno - Signs"]


def best_window(stems: dict, seconds: int, sr: int = 44100):
    """(start_s, {stem: dB re mix}) of the window, on a 1 s grid, whose quietest stem is loudest."""
    n = min(len(x) for x in stems.values()) // sr
    blocks = {k: (x[:n * sr] ** 2).reshape(n, -1).sum(1) for k, x in stems.items()}
    mix = sum(stems.values())
    mixb = (mix[:n * sr] ** 2).reshape(n, -1).sum(1)
    win = lambda b: np.convolve(b, np.ones(seconds), "valid")
    lv = {k: 10 * np.log10(win(b) / (win(mixb) + 1e-12) + 1e-12) for k, b in blocks.items()}
    i = int(np.argmax(np.min(np.stack(list(lv.values())), 0)))
    return i, {k: round(float(v[i]), 1) for k, v in lv.items()}


def read(z, track, name):
    top = "musdb18hq/" if "musdb18hq/" in z.namelist()[0] else ""
    with z.open(f"{top}test/{track}/{name}.wav") as f:
        x, sr = sf.read(io.BytesIO(f.read()), dtype="float32", always_2d=True)
    assert sr == 44100, sr
    return x


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("zip")
    ap.add_argument("out")
    ap.add_argument("--seconds", type=int, default=30)
    a = ap.parse_args(argv)
    out = Path(a.out)
    z = zipfile.ZipFile(a.zip)
    rows, pop = [], []
    jobs = [(g, t, how) for g, (ts, how) in PICKS.items() for t in ts] + [(POP, t, "Pop/Rock label; drums level rule") for t in POP_ROCK]
    for g, t, how in jobs:
        st = {k: read(z, t, k) for k in STEMS}
        start, lv = best_window(st, a.seconds)
        cut = slice(start * 44100, (start + a.seconds) * 44100)     # keep the window only: 53 whole tracks overflow a 7 GB runner
        row = {"track": t, "genre": g, "assigned": how, "start_s": start, "seconds": a.seconds, "level_re_mix_db": lv,
               "stems": {k: x[cut] for k, x in st.items()}}
        (pop if g == POP else rows).append(row)
    rows += sorted(pop, key=lambda r: r["level_re_mix_db"]["drums"])[:3]
    meta = []
    for i, r in enumerate(rows):
        cid = f"m{i:02d}"
        d = out / cid
        d.mkdir(parents=True, exist_ok=True)
        mix = read(z, r["track"], "mixture")[r["start_s"] * 44100:(r["start_s"] + r["seconds"]) * 44100]
        sf.write(d / "mixture.flac", mix, 44100, subtype="PCM_16")
        for k, x in r.pop("stems").items():
            sf.write(d / f"{k}.flac", x, 44100, subtype="PCM_16")
        meta.append({"id": cid, **r})
    (out / "clips.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    for m in meta:
        print(m["id"], m["genre"], "|", m["track"], m["start_s"], m["level_re_mix_db"])


if __name__ == "__main__":
    main()
