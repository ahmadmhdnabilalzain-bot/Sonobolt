"""Puts the amapiano style's drum bus (``[drum_bus]`` in styles/amapiano.toml) on a remix score, until the studio reads it itself.

    python 20270101-producer-style-amapiano-cure.py SCORE.json CURE.json      # CURE.json goes to the remix script's --cure
"""
import json
import sys
import tomllib

from djai.lean.producer import styles

strip = tomllib.loads((styles.FOLDER / "amapiano.toml").read_text(encoding="utf-8"))["drum_bus"]["strip"]
doc = json.load(open(sys.argv[1]))
drums = [t["name"] for t in doc["tracks"]
         if t.get("role") in ("kick", "snare", "hats", "percussion") or t["name"].split(" ")[0] in ("kick", "snare", "hats", "percussion")]
json.dump({"buses": {"drums": {"tracks": drums, "strip": strip}}, "tracks": {"log drum": {"level": -5}}}, open(sys.argv[2], "w"))
print("drum bus:", drums)
