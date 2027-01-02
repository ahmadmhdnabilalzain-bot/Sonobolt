"""Puts the amapiano style's drum table (``[drum_bus]`` in styles/amapiano.toml) on a remix score, until the studio reads it.

    python 20270101-producer-style-amapiano-cure.py SCORE.json CURE.json      # CURE.json goes to the remix script's --cure
"""
import json
import sys
import tomllib

from djai.lean.producer import devices_presets, styles

table = tomllib.loads((styles.FOLDER / "amapiano.toml").read_text(encoding="utf-8"))["drum_bus"]
doc = json.load(open(sys.argv[1]))
role_of = lambda t: t.get("role") or t["name"].split(" ")[0]
drums = [t["name"] for t in doc["tracks"] if role_of(t) in ("kick", "snare", "hats", "percussion")]
tracks = {"log drum": {"level": -5}}
for t in doc["tracks"]:
    if role_of(t) in table["softer"]:               # the role's usual chain, with its attack turned down
        chain = [{"kind": k, **v} for k, v in devices_presets.chain_for(role_of(t), "amapiano") if k != "transient"]
        tracks[t["name"]] = {"strip": [{"kind": "transient", "attack_db": table["softer"][role_of(t)]}, *chain]}
json.dump({"buses": {"drums": {"tracks": drums, "strip": table["strip"]}}, "tracks": tracks}, open(sys.argv[2], "w"))
print("drum bus:", drums, "| softened:", sorted(set(tracks) - {"log drum"}))
