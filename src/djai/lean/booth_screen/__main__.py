import argparse
import logging

from .export import write

ap = argparse.ArgumentParser(prog="djai.lean.booth_screen")
ap.add_argument("score")
ap.add_argument("--songs", required=True)
ap.add_argument("--run", required=True, help="the folder booth.run wrote: mix.wav and receipt.json")
a = ap.parse_args()
logging.getLogger(__name__).warning("screen written: %s", write(a.score, a.songs, a.run))
