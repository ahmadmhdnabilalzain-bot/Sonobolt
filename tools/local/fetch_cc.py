import json, urllib.request, urllib.parse, shutil, sys
from pathlib import Path
from huggingface_hub import HfApi, hf_hub_download
R = "jamendolyrics/jamendolyrics"
W = Path(sys.argv[1]); M = json.load(open(sys.argv[2], encoding="utf-8"))
api = HfApi(); files = api.list_repo_files(R, repo_type="dataset")
print(len(files), [f for f in files if "annot" in f][:4], [f for f in files if f.endswith(".mp3")][:2])
for n, e in M.items():
    stem = e["file"].rsplit(".", 1)[0]
    cand = [f for f in files if f.endswith("/" + e["file"]) and "subsets" in f] or [f for f in files if f.endswith("/" + e["file"])]
    p = hf_hub_download(R, cand[0], repo_type="dataset", local_dir=str(W / "newcorpus/hf"))
    shutil.copy(p, W / "inputs" / f"{n}.mp3")
    for f in files:
        if stem in f and "annotations" in f or (stem in f and f.endswith(".txt")):
            hf_hub_download(R, f, repo_type="dataset", local_dir=str(W / "newcorpus/hf"))
    print(n, cand[0], flush=True)
