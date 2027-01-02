import json, sys
doc = json.load(open(sys.argv[1]))
drums = [t["name"] for t in doc["tracks"] if t.get("role") in ("kick", "snare", "hats", "percussion") or t["name"].split(" ")[0] in ("kick", "snare", "hats", "percussion")]
kicks = [d for d in drums if "kick" in d]
cure = {"buses": {"kick cure": {"tracks": kicks, "strip": [{"kind": "clip", "ceiling_db": -6, "relative": True, "knee_db": 4}]},
                  "drum cure": {"tracks": [d for d in drums if d not in kicks], "strip": [{"kind": "clip", "ceiling_db": -10, "relative": True, "knee_db": 4},
                                                          {"kind": "compressor", "ratio": 3, "threshold_db": -6, "attack_ms": 3, "release_ms": 90}]}},
        "tracks": {"log drum": {"level": -5}}}
json.dump(cure, open(sys.argv[2], "w"))
print("drum tracks in the cure:", drums)
