import json, numpy as np, os
from djai.lean.audio_io import load
from djai.lean.ears.scratch_ear import ScratchEar
os.environ["DJAI_PANNS_DIR"] = "/home/user/models/panns-cnn14"
ear = ScratchEar("/home/user/models/panns-cnn14")
SR = 44100
R = "/home/user/research/scratching/reference/"
out = {}
blakey = load(R + "dj_blakey_90s_16_songs.mp3")
for e, s0, s1 in [(60.987, -2.1, -0.2), (94.169, -4.0, -0.4), (206.727, -4.0, -0.3), (245.574, -1.3, 0.0), (2.57, -2.57, -0.05)]:
    out[f"blakey_scratch_{e}"] = ear(blakey, SR, e + s0, e + s1)
for e in (108.379, 147.47, 162.4, 231.747, 279.371, 180.384):   # plain transitions / no scratch: the 2 s before
    out[f"blakey_plain_{e}"] = ear(blakey, SR, e - 2.0, e)
vik = load(R + "mr_viktor_daily_thrill.mp3")
for a, b, name in ((10.8, 41.2, "intro"), (41.2, 136.0, "main")):
    out[f"viktor_{name}"] = ear(vik, SR, a, b)
for d, n in (("demos-v7/private/pair1", "v7_C"), ("demos-v7/private/pair2", "v7_C"), ("demos-v6-kick/private/pair2", "blend_scratch_B"),
             ("demos-v6-kick/private/pair1", "blend_scratch_C"), ("demos-v5-kick/private/pair2", "kick_stabs_C"), ("demos-v4/clips", "v4_baby_ahh_power_in"),
             ("demos-v4/clips", "v4_word_hits")):
    p = f"/home/user/research/scratching/{d}/{n}"
    m = json.load(open(p + ".json")); x = load(p + ".mp3"); tb = m["tb_s"]
    sp = m["report"]["scratch"].get("span") or [tb - 2, tb]
    out[f"ours_{d.split('/')[0]}_{d.split('/')[-1]}_{n}"] = ear(x, SR, sp[0], tb)
json.dump(out, open(R + "work/ear_calibration.json", "w"), indent=1)
for k, v in out.items():
    s = [w["scratching"] for w in v["windows"]]
    print(f"{k:50s} n={v['n']:3d} median={v['median']:.3f} p10={np.percentile(s,10):.3f} p90={np.percentile(s,90):.3f} max={v['max']:.3f}")
