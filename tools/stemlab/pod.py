#!/usr/bin/env python3
"""Stem benchmark (DJAI-195), the side that runs on the pod. Numbers only leave this machine: no audio, no words.

Every model in RUN goes through ZFTurbo's Music-Source-Separation-Training (MSST, MIT) at the pinned commit with its own
config's chunk size, overlap, batch and sample rate. Inputs: MUSDB18-HQ test clips with truth stems (SDR and the judge)
and our own song windows (judge only). Then, picked by SDR on the MUSDB clips alone: averaging ensembles, frequency-band
mixes, cascades (a drums/bass model run on mix minus the best vocals), post-models, and a judge matrix of drums x vocals
recipes. The judge is `djai.lean.ears.stemcheck` unchanged, on stems_local's own drums cleanup, melody = mix - drums - vocals.

`python3 pod.py` (stdlib) installs /v and re-runs itself under it. Checkpoints load with torch's weights_only loader;
a pickled class it refuses is replaced by an inert stand-in that holds data and runs nothing.
Env: SONGS_DIR (NN-*.mp3; musdb/ is cut here by clips.py unless present) RESULT_PATH POD_EXPIRES_AT. SHORT=n: rehearsal, n seconds,
two clips, the REHEARSE models. FORCE_TORCH_INDEX: the GPU install on a machine without a GPU.

DJAI-297 (16 Nov 2026): STEMLAB_SET picks the models. "a" (job eval-scoreboard): the models whose weights carry a licence
that allows a commercial product (MIT, Apache; ``eligible``), then the cascades and the tuning variants (overlap and chunk
of the best eligible model per stem, ``variants``); "b" (job eval-competitors): every other public model and the
post-models, for the comparison only; unset: all, in RUN order. Every choice that depends on scores (the combinations'
top 3, the cascades' vocals, the variants) is ranked on the **tune** half of the clips only (tools/qa/stems_split.py), so
the held-out half stays unseen by every choice. Models with a non-commercial licence are not run (EXCLUDED: the 10 Nov
decision in docs/stems/FINETUNE-RUN.md).
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MSST_SHA = "ab30c8d8f1d7579161ad097ba3a7c26a63329859"
W = Path(os.environ.get("STEMLAB_WORK", "/root/w"))
IN = Path(os.environ.get("SONGS_DIR", "/root/in/songs"))
RESULT = Path(os.environ.get("RESULT_PATH", "/root/in/results.json"))
SHORT = float(os.environ.get("SHORT") or 0)
SR = 44100
VPY = "/v/bin/python"
SONG_WINDOWS = ("05", "14", "18", "25", "26", "28", "30")     # stemlab's 60 s windows; 07 (Arabic) out by owner decision
BASE_DRUMS, BASE_VOCALS = "msst-bsroformer-4stem-ep17", "msst-mega53-bsroformer"   # today's launch set
# Order is priority: what the deadline cuts comes last. Ids are tools/stemlab/models.json entries.
RUN = [BASE_DRUMS, BASE_VOCALS, "jarredou-bsrofo-sw-6stem", "msst-scnet-xl-ihf", "aname-huge-scnet-v1-2",
       "syh-bsroformer-4stem-ft", "msst-bs-conformer-medium", "demucs-htdemucs-ft-drums", "demucs-htdemucs-ft-bass",
       "demucs-htdemucs-4stem", "msst-mdx23c-musdb-4stem", "gilliaan-bsroformer-drums-v1", "noblebarkrr-mega53-drums",
       "noblebarkrr-mega53-bass", "msst-dttnet-drums", "msst-dttnet-bass", "kim-melroformer-vocals", "becruily-vocals",
       "unwa-big-beta6x", "gabox-voc-fv6", "unwa-kim-ft", "viperx-bsroformer-ep317-vocals",
       "unwa-bs-revive-v1", "unwa-bs-resurrection-vocals", "anvuew-bsroformer-vocals-ft1", "syh-melroformer-big-v1",
       "becruily-instrumental", "unwa-inst-v1e", "becruily-deux", "noblebarkrr-mega53-vocal", "aname-huge-scnet-bleedless",
       "aname-huge-scnet-fullness", "msst-scnet-xl", "msst-scnet-masked-xl-ihf", "msst-scnet-large", "demucs-htdemucs-6stem",
       "demucs-htdemucs-ft-vocals", "demucs-htdemucs-ft-other", "uvr-mdx23c-instvoc-hq", "msst-subroformer-base-4stem",
       "aname-melroformer-4stem-large", "syh-melroformer-4stem-large", "viperx-bsroformer-ep368-vocals", "unwa-bs-leap-voc",
       "aname-duality-v1", "gabox-inst-fv9", "viperx-bsroformer-ep937-other",
       "msst-bs-polarformer-vocals"]   # last: its PoPE attention timed out on CPU
POST = {"pas-bleed-suppressor-v1": "instrumental", "gabox-denoise-debleed": "instrumental", "apollo-jusperlee-restoration": "vocals"}
REHEARSE = ["msst-dttnet-drums", "demucs-htdemucs-4stem", "demucs-htdemucs-ft-vocals"]     # small: CPU rehearsal
# Not run: a non-commercial licence (FINETUNE-RUN.md, 10 Nov 2026: a benchmark that steers a product is not clearly
# "not directed towards commercial advantage").
EXCLUDED = {"gilliaan-bsroformer-drums-v1": "CC BY-NC-SA 4.0 weights", "becruily-deux": "CC BY-NC 4.0 weights"}
STEMLAB_SET = os.environ.get("STEMLAB_SET", "")
VARIANT_OVERLAPS = (4, 8)          # num_overlap tried on the best eligible model of each stem (its own config's is kept)
CHUNK_TYPES = ("bs_roformer", "mel_band_roformer")     # STFT models that take any chunk: these also try twice the chunk
NAMES = {"vocals": "vocals", "vocal": "vocals", "drums": "drums", "bass": "bass", "other": "other", "instrumental": "instrumental",
         "restored": "restored"}
# MUSDB18-HQ (Zenodo 3338373, research use only). Fetched and cut here: two GitHub runners died holding the 22.7 GB zip
MUSDB_URL = "https://zenodo.org/api/records/3338373/files/musdb18hq.zip/content"
MUSDB_MD5 = "12d4f2ecd55245a4688754dd76363103"      # Zenodo's published checksum
MUSDB_SHA256 = "baac80d0483c61d74b2e5f3be75fa557eec52898339e6aa45c1fa48833c5d21d"   # ours, of a copy that matched the MD5
JUDGE_RESERVE_S = 60 * 60       # kept back from separation for cascades, post-models and the judge matrix
if os.environ.get("STEMLAB_SET") == "a":
    JUDGE_RESERVE_S = 75 * 60   # set a: also the cascades' and the tuning variants' runs (about 15 + 40 minutes)


# ------------------------------------------------------------------ pure numbers (tested in test_stemlab.py)
def sdr(ref, est):
    """Global SDR in dB over the clip, both channels (the MDX/MVSEP 'uSDR', not museval's framewise median)."""
    import numpy as np
    return float(10 * np.log10(((ref ** 2).sum() + 1e-9) / (((ref - est) ** 2).sum() + 1e-9)))


def si_sdr(ref, est):
    """Scale-invariant SDR in dB, mean of the channels."""
    import numpy as np
    out = []
    for r, e in zip(ref.T, est.T):
        a = (e @ r) / (r @ r + 1e-9)
        out.append(10 * np.log10(((a * r) ** 2).sum() + 1e-9) - 10 * np.log10(((a * r - e) ** 2).sum() + 1e-9))
    return float(np.mean(out))


def eligible(model: dict) -> bool:
    """True when the weights' licence allows a commercial product: MIT or Apache, never a non-commercial or share-alike
    one, never "none found" (all rights reserved). What the licence says is in models.json's ``licence`` (checked by
    hand there); the training data's own terms are a separate risk, recorded in third_party/."""
    lic = str(model.get("licence") or "").lower()
    return bool(re.search(r"\bmit\b|apache", lic)) and not re.search(r"\bnc\b|-nc-|non-?commercial|-sa-|share", lic)


def run_list(cat: dict, which: str) -> list:
    """The models of one STEMLAB_SET, in RUN order, without EXCLUDED."""
    ids = [m for m in RUN if m not in EXCLUDED]
    if which == "a":
        return [m for m in ids if eligible(cat[m])]
    if which == "b":
        return [m for m in ids if not eligible(cat[m])]
    return ids


def band_mix(low, high, hz):
    """Below `hz` from `low`, above from `high`: complementary STFT masks with a one-bin ramp, so it sums back."""
    import numpy as np
    from scipy.signal import istft, stft
    n = 4096
    f, _, A = stft(low.T, SR, nperseg=n)
    _, _, B = stft(high.T, SR, nperseg=n)
    g = np.clip((hz + SR / n - f) / (SR / n), 0, 1)[:, None]       # 1 below hz, 0 a bin above
    y = istft(A * g + B * (1 - g), SR, nperseg=n)[1].T
    return y[:len(low)].astype("float32")


# ------------------------------------------------------------------ store
def out_dir(src, cid):
    return W / "o" / re.sub(r"[^\w.-]", "_", src) / cid


def stem(src, cid, name):
    import numpy as np
    if src == "truth":
        return np.load(W / "clips" / cid / f"{name}.npy")
    return np.load(out_dir(src, cid) / f"{name}.npy").astype("float32")


def save(src, cid, name, x):
    import numpy as np
    d = out_dir(src, cid)
    d.mkdir(parents=True, exist_ok=True)
    np.save(d / f"{name}.npy", x.astype("float16"))


def has(src, cid, name):
    return (out_dir(src, cid) / f"{name}.npy").exists()


# ------------------------------------------------------------------ workers, under /v
def w_prep(a):
    """Clips as float32 (frames, 2) .npy: MUSDB with truth (instrumental = drums + bass + other), song windows without."""
    import numpy as np
    import soundfile as sf
    from djai.lean.audio_io import load
    meta = json.loads((IN / "musdb" / "clips.json").read_text(encoding="utf-8"))
    wins = json.loads((ROOT / "docs/stems-lab/s9/final/windows.json").read_text(encoding="utf-8"))
    clips = []
    for m in meta[:2] if SHORT else meta:
        d = W / "clips" / m["id"]
        d.mkdir(parents=True, exist_ok=True)
        n = int((SHORT or m["seconds"]) * SR)
        st = {k: sf.read(IN / "musdb" / m["id"] / f"{k}.flac", dtype="float32", always_2d=True)[0][:n]
              for k in ("mixture", "vocals", "drums", "bass", "other")}
        st["mix"] = st.pop("mixture")
        st["instrumental"] = st["drums"] + st["bass"] + st["other"]
        for k, x in st.items():
            np.save(d / f"{k}.npy", x)
        clips.append({"id": m["id"], "kind": m.get("kind", "musdb"), "genre": m["genre"], "track": m["track"],
                      "seconds": n / SR})        # kind "ref": a licence-safe window with true stems (eval_clips.py)
    for nn in SONG_WINDOWS[:1] if SHORT else SONG_WINDOWS:
        found = next(IN.glob(f"{nn}-*.mp3"), None)
        if found is None:            # the owner's songs stay on his PC unless shipped (the scoreboard runs without them)
            continue
        x = load(found, SR)
        i = int(wins[nn]["start"] * SR)
        x = x[i:i + int((SHORT or 60) * SR)]
        d = W / "clips" / f"s{nn}"
        d.mkdir(parents=True, exist_ok=True)
        np.save(d / "mix.npy", x)
        clips.append({"id": f"s{nn}", "kind": "song", "genre": wins[nn]["genre"], "seconds": len(x) / SR,
                      "pcm_sha16": hashlib.sha256(x.tobytes()).hexdigest()[:16]})
    return {"clips": clips}


def fetch(url, dest, size=None, sha=None):
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["curl", "-fsSL", "--retry", "5", "--retry-delay", "5", "-o", str(dest) + ".part", url], check=True)
        os.replace(str(dest) + ".part", dest)
    if size and dest.stat().st_size != size:
        raise RuntimeError(f"size {dest.stat().st_size} != {size}")
    if sha:
        h = hashlib.sha256()
        with open(dest, "rb") as f:
            for b in iter(lambda: f.read(1 << 24), b""):
                h.update(b)
        if h.hexdigest() != sha:
            raise RuntimeError("sha256 mismatch")
    return dest


def safe_load(path):
    """torch's weights_only loader. A class it refuses becomes an inert stand-in: nothing from the pickle is imported or run."""
    import torch
    stubs = []
    for _ in range(60):
        try:
            return torch.load(path, map_location="cpu", weights_only=True), stubs
        except Exception as e:      # noqa: BLE001 -- only the 'Unsupported global' case is retried
            m = re.search(r"GLOBAL ([\w.]+)", str(e))
            if not m or m.group(1) in stubs:
                raise
            name = m.group(1)
            if name in ("collections.defaultdict", "collections.OrderedDict"):     # SETITEMS needs a real dict
                torch.serialization.add_safe_globals([(lambda *a, **k: {}, name)])
            elif "." not in name:         # a builtin container type, e.g. dict: harmless, so the real one
                if name not in ("dict", "list", "set", "frozenset", "tuple", "slice", "complex", "int", "float", "str", "bool", "bytes"):
                    raise
                torch.serialization.add_safe_globals([__builtins__[name] if isinstance(__builtins__, dict) else getattr(__builtins__, name)])
            else:
                stub = type(name.rsplit(".", 1)[1], (dict,), {"__init__": lambda s, *a, **k: None, "__setstate__": lambda s, st: None})
                torch.serialization.add_safe_globals([(stub, name)])
            stubs.append(name)
    raise RuntimeError("too many stand-ins")


def w_sep(a):
    """One model over the clips. a: model (catalogue entry), clips, out (id), input: [[src, stem, sign], ...] or None = mix."""
    import numpy as np
    import torch
    sys.path.insert(0, str(W / "msst"))
    from utils.model_utils import demix, prefer_target_instrument
    from utils.settings import get_model_from_config
    m, dev = a["model"], "cuda" if torch.cuda.is_available() else "cpu"
    t0 = time.perf_counter()
    ext = Path(m["ckpt_url"].split("?")[0]).suffix
    ck = fetch(m["ckpt_url"], W / "ckpt" / f"{m['id']}{ext}", m.get("ckpt_bytes"), m.get("ckpt_sha256"))
    cfg = fetch(m["config_url"], W / "cfg" / f"{m['id']}.yaml")
    for k in (m.get("config_patch") or {}).get("delete_model_keys", []):
        cfg.write_text(re.sub(rf"(?m)^\s+{k}:.*\n", "", cfg.read_text(encoding="utf-8")), encoding="utf-8")
    fetch_s = time.perf_counter() - t0
    model, config = get_model_from_config(m["model_type"], str(cfg))
    if a.get("overlap"):                         # a tuning variant: the model's own weights, another overlap
        config.inference.num_overlap = int(a["overlap"])
    if a.get("chunk_mult"):                      # ... or a longer chunk (STFT models only, see CHUNK_TYPES)
        key = config.inference if "chunk_size" in config.inference else config.audio
        key.chunk_size = int(key.chunk_size * a["chunk_mult"])
    sd, stubs = safe_load(ck)
    for k in ("state", "state_dict", "model_state_dict"):
        if isinstance(sd, dict) and k in sd:
            sd = sd[k]
    model.load_state_dict(sd)
    model = model.to(dev).eval()
    load_s = time.perf_counter() - t0 - fetch_s
    names = [n.lower() for n in prefer_target_instrument(config)]
    keep = set(a.get("keep") or m["stems_scored"])
    msr = int(getattr(config.audio, "sample_rate", 0) or getattr(config.training, "samplerate", SR)) if "audio" in config else SR
    infer, audio = 0.0, 0.0
    for cid in a["clips"]:
        terms = a.get("input") or [["mix", None, 1]]
        x = sum(s * (np.load(W / "clips" / cid / "mix.npy") if src == "mix" else stem(src, cid, st)) for src, st, s in terms)
        mix = x.T.astype("float32")
        if msr != SR:
            import librosa
            mix = librosa.resample(mix, orig_sr=SR, target_sr=msr)
        norm = bool(getattr(config.inference, "normalize", False))
        if norm:
            mu, sd_ = mix.mean(0).mean(), mix.mean(0).std() + 1e-8
            mix = (mix - mu) / sd_
        torch.cuda.synchronize() if dev == "cuda" else None
        t = time.perf_counter()
        y = demix(config, model, mix, dev, model_type=m["model_type"])
        torch.cuda.synchronize() if dev == "cuda" else None
        infer += time.perf_counter() - t
        audio += x.shape[0] / SR
        if not isinstance(y, dict):
            y = {names[0]: y}
        got = {}
        for k, v in y.items():
            v = v * sd_ + mu if norm else v
            if msr != SR:
                v = librosa.resample(v, orig_sr=msr, target_sr=SR)
            v = np.asarray(v, "float32").T[:len(x)]
            name = NAMES.get(k.lower())
            if name == "other" and "other" not in keep and "instrumental" in keep:      # 2-stem models call it other
                name = "instrumental"
            if name in keep or (a.get("post") and k.lower() == names[0]):
                got[a.get("post") or name] = v
        if "vocals" in got and "instrumental" not in got and not a.get("post") and not a.get("input"):
            got["instrumental"] = x - got["vocals"]
        if "instrumental" in got and "vocals" not in got and not a.get("post") and not a.get("input"):
            got["vocals"] = x - got["instrumental"]
        for k, v in got.items():
            save(a["out"], cid, k, v)
    peak = torch.cuda.max_memory_allocated() // 2 ** 20 if dev == "cuda" else None
    return {"fetch_s": round(fetch_s, 1), "load_s": round(load_s, 1), "infer_s": round(infer, 1), "audio_s": round(audio, 1),
            "min_per_audio_min": round(infer / max(audio, 1e-9), 4), "stems": sorted(got), "stand_ins": stubs,
            "device": dev, "torch_peak_mb": peak, "settings": {k: getattr(config.inference, k, None) for k in ("num_overlap", "batch_size", "chunk_size")}
            | {"audio_chunk_size": getattr(config.audio, "chunk_size", None) if "audio" in config else None, "sample_rate": msr}}


def w_env(a):
    import numpy
    import torch
    d = {"torch": torch.__version__, "cuda": torch.cuda.is_available(), "numpy": numpy.__version__, "cpus": os.cpu_count(),
         "disk_free_gb": shutil.disk_usage("/").free // 2 ** 30}
    if d["cuda"]:
        d.update(gpu=torch.cuda.get_device_name(0), vram_mb=torch.cuda.get_device_properties(0).total_memory // 2 ** 20)
    return d


def judge_job(cid, dsrc, vsrc, truth):
    """One recipe on one clip, the way stems_local builds stems: drums cleaned, melody the remainder."""
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    from djai.lean import stems_local as L
    from djai.lean.ears import stemcheck as C
    X = stem("truth", cid, "mix")
    d, v = stem(dsrc, cid, "drums"), stem(vsrc, cid, "vocals")
    d = L.deecho(L.tonal_cut(d, X - d - v, SR, **L.SETTINGS["tonal"]), SR, **L.SETTINGS["deecho"])
    mel = X - d - v
    r = C.check(X, d, v, mel, SR, None)
    nu = r["numbers"]
    row = {"score": r["score"], "verdict": r["verdict"], "leak": {k: nu["leak"][k]["re_stem_db"] for k in nu["leak"]},
           "sustained_db": nu["drums_tonal"]["sustained_db"], "findings": [[f["code"], round(f["effective_severity"], 2)] for f in r["findings"]]}
    if truth:
        T = lambda k: stem("truth", cid, k)
        row["sdr"] = {"drums": round(sdr(T("drums"), d), 2), "vocals": round(sdr(T("vocals"), v), 2),
                      "melody": round(sdr(T("bass") + T("other"), mel), 2)}
    return row


def judge_workers():
    """The container's own CPUs and memory, not the host's: os.cpu_count() said 128 on the pod and 127 judges ran it out
    of memory. One judge of a 60 s window peaks near 2.5 GB."""
    def read(p):
        try:
            return Path(p).read_text().split()
        except OSError:
            return None
    q = read("/sys/fs/cgroup/cpu.max")
    cpus = int(q[0]) // int(q[1]) if q and q[0] != "max" else int(os.environ.get("RUNPOD_CPU_COUNT") or min(os.cpu_count() or 2, 8))
    m = read("/sys/fs/cgroup/memory.max")
    mem_gb = int(m[0]) / 2 ** 30 if m and m[0] != "max" else 24
    return max(1, min(cpus - 1, int(mem_gb // 3)))


# ------------------------------------------------------------------ orchestrator, under /v
class Run:
    def __init__(self):
        self.res = {"state": "started", "steps": {}, "sdr": {}, "judge": {}, "started_at": time.time(), "msst": MSST_SHA}
        # the pod deletes itself at POD_EXPIRES_AT whatever happens here: stop well before, so the numbers get out
        exp = os.environ.get("POD_EXPIRES_AT")
        self.deadline = int(exp) - 12 * 60 if exp else time.time() + float(os.environ.get("POD_DEADLINE_S", 4 * 3600))
        self.bd, self.bv = (REHEARSE[0], REHEARSE[2]) if SHORT else (BASE_DRUMS, BASE_VOCALS)
        self.res["base"] = [self.bd, self.bv]
        cat = json.loads((ROOT / "tools/stemlab/models.json").read_text(encoding="utf-8"))
        self.cat = {m["id"]: m for m in cat["models"]}
        self.clips, self.done, self.futures = [], {}, {}
        self.res["set"] = STEMLAB_SET or "all"
        self.res["excluded"] = EXCLUDED

    def upload(self):
        tmp = RESULT.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.res))
        os.replace(tmp, RESULT)

    def step(self, key, worker, args, limit_s=None):
        """One subprocess; a failure is recorded and the run goes on."""
        left = self.deadline - time.time()
        if left < 60:
            self.res["steps"][key] = {"skipped": "deadline"}
            return None
        fn = re.sub(r"[^\w.-]", "_", key)
        out, err = W / f"{fn}.json", W / f"{fn}.err"
        t = time.time()
        try:
            with open(err, "wb") as e:
                rc = subprocess.run([sys.executable, __file__, "--worker", worker, json.dumps(args), str(out)],
                                    stdout=subprocess.DEVNULL, stderr=e, timeout=min(limit_s or left, left)).returncode
        except subprocess.TimeoutExpired:
            rc = "timeout"
        rec = {"step_s": round(time.time() - t, 1), "rc": rc}
        if rc == 0:
            rec.update(json.loads(out.read_text()))
        else:
            rec["error"] = err.read_text(errors="replace")[-1200:]
        self.res["steps"][key] = rec
        print(key, {k: v for k, v in rec.items() if k not in ("error", "clips")}, "FAILED" if rc else "", flush=True)
        self.upload()
        return rec if rc == 0 else None

    def install(self):
        smi = subprocess.run(["nvidia-smi"], capture_output=True, text=True).stdout if shutil.which("nvidia-smi") else ""
        m = re.search(r"CUDA Version: (\d+)", smi)
        idx = os.environ.get("FORCE_TORCH_INDEX") or ("cu132" if m and int(m.group(1)) >= 13 else "cu126" if m else "cpu")
        ver = "2.14.1" if idx == "cu126" else "2.15.0"
        script = f"""set -e
export UV_CACHE_DIR=/tmp/uvc
apt-get update -qq && apt-get install -y -qq ffmpeg libsndfile1 git > /dev/null
python3 -m pip install -q --break-system-packages uv || python3 -m pip install -q uv
python3 -m uv venv -q --python 3.11 /v
python3 -m uv pip install -q --python {VPY} --index-url https://download.pytorch.org/whl/{idx} torch=={ver} torchaudio
grep -vE '^(torch|torchaudio)==' {ROOT}/constraints-lean.txt > /tmp/c.txt
python3 -m uv pip install -q --python {VPY} -c /tmp/c.txt numpy scipy soundfile soxr librosa pyyaml einops tqdm \
  rotary-embedding-torch beartype==0.14.1 ml_collections omegaconf==2.2.3 julius lameenc PoPE-pytorch
python3 -m uv pip install -q --python {VPY} --no-deps demucs==4.0.0 openunmix==1.3.0
# demucs imports diffq for quantised weights only; none here are, so an empty name stands in for the compiled package
echo "DiffQuantizer = UniformQuantizer = restore_quantized_state = None" > $({VPY} -c 'import site; print(site.getsitepackages()[0])')/diffq.py
git clone -q https://github.com/ZFTurbo/Music-Source-Separation-Training {W}/msst && git -C {W}/msst checkout -q {MSST_SHA}
"""
        return self.shell("install", script, torch_index=idx)

    def shell(self, key, script, **rec):
        t = time.time()
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
        self.res["steps"][key] = {"step_s": round(time.time() - t, 1), "rc": r.returncode, **rec,
                                  **({"error": (r.stdout + r.stderr)[-1500:]} if r.returncode else {})}
        print(key, self.res["steps"][key], flush=True)
        self.upload()
        return r.returncode == 0

    # ---------------------------------------------------------- scoring
    def musdb(self):
        """The clips that rank models and pick combinations: MUSDB only, as in PR #204."""
        return [c["id"] for c in self.clips if c["kind"] == "musdb"]

    def truth(self):
        """Every clip with true stems: MUSDB and the licence-safe windows (kind "ref"), all scored."""
        return [c["id"] for c in self.clips if c["kind"] in ("musdb", "ref")]

    def score_sdr(self, src):
        """SDR and SI-SDR per stem and clip, against truth; instrumental against drums + bass + other."""
        rows = {}
        for cid in self.truth():
            for k in ("vocals", "drums", "bass", "other", "instrumental"):
                if has(src, cid, k):
                    ref, est = stem("truth", cid, k), stem(src, cid, k)
                    if not ref.any():       # a licence-safe track without this stem (an instrumental): no SDR
                        continue
                    rows.setdefault(cid, {})[k] = [round(sdr(ref, est), 2), round(si_sdr(ref, est), 2)]
        self.res["sdr"][src] = rows

    def judge(self, dsrc, vsrc):
        key = f"{dsrc}|{vsrc}"
        if key in self.futures or not all(has(dsrc, c["id"], "drums") and has(vsrc, c["id"], "vocals") for c in self.clips):
            return
        from concurrent.futures import ProcessPoolExecutor
        from concurrent.futures.process import BrokenProcessPool
        try:
            self.futures[key] = {c["id"]: self.pool.submit(judge_job, c["id"], dsrc, vsrc, c["kind"] != "song") for c in self.clips}
        except BrokenProcessPool:       # a worker died (memory): its queued rows are lost and recorded as errors; go on
            self.pool = ProcessPoolExecutor(self.res["judge_workers"])
            self.futures[key] = {c["id"]: self.pool.submit(judge_job, c["id"], dsrc, vsrc, c["kind"] != "song") for c in self.clips}

    def collect(self, wait=False):
        for key, fs in self.futures.items():
            for cid, f in fs.items():
                if (wait or f.done()) and cid not in self.res["judge"].get(key, {}):
                    try:
                        self.res["judge"].setdefault(key, {})[cid] = f.result(timeout=max(self.deadline - time.time(), 1))
                    except Exception as e:      # noqa: BLE001 -- recorded
                        self.res["judge"].setdefault(key, {})[cid] = {"error": f"{type(e).__name__}: {e}"[:300]}
        self.upload()

    def tune_ids(self):
        """The truth clips on the tune half (tools/qa/stems_split.py), the only ones a choice may look at. The halves
        are assigned over the whole intended set (every MUSDB clip cut here and the whole licence-safe index), so a
        track that failed to download moves no other track to the other side."""
        if getattr(self, "_tune", None) is None:
            sys.path.insert(0, str(ROOT / "tools" / "qa"))
            import stems_split as SP
            universe = [{"set": c["kind"], "genre": c["genre"], "track": c.get("track", c["id"])} for c in self.clips
                        if c["kind"] == "musdb"]
            try:
                universe += SP.licence_safe_clips()
            except Exception:       # noqa: BLE001 -- the index needs scipy; without it the clips decide
                universe += [{"set": "licence-safe", "genre": c["genre"], "track": c["track"]} for c in self.clips if c["kind"] == "ref"]
            side = SP.assign(universe)
            self.res["split"] = {c["id"]: side.get(c.get("track", c["id"]), SP.HELD_OUT) for c in self.clips if c["kind"] != "song"}
            self._tune = [cid for cid, s in self.res["split"].items() if s == SP.TUNE]
        return self._tune

    def rank(self, k, among=None):
        """Sources ranked by mean SDR on `k` over the tune half's clips that have that stem, best first. (PR #204
        ranked on all MUSDB clips; since DJAI-297 nothing is chosen on held-out clips.)"""
        ms = [c for c in self.tune_ids() if any(k in v.get(c, {}) for v in self.res["sdr"].values())]
        if not ms:
            return []
        got = [(sum(self.res["sdr"][s][c][k][0] for c in ms) / len(ms), s) for s in (among or self.res["sdr"])
               if s in self.res["sdr"] and all(k in self.res["sdr"][s].get(c, {}) for c in ms)]
        return [s for _, s in sorted(got, reverse=True)]

    def separate(self, mid, out=None, **extra):
        m = self.cat[mid]
        out = out or mid
        rec = self.step(f"sep:{out}", "sep", {"model": m, "clips": [c["id"] for c in self.clips], "out": out, **extra},
                        limit_s=25 * 60 if SHORT else 15 * 60)     # a model this slow on the GPU is not a launch option
        shutil.rmtree(W / "ckpt", ignore_errors=True)       # disk: every checkpoint is fetched once
        if rec:
            self.score_sdr(out)
            stems = set(rec["stems"]) if not out.startswith("var-") else set()     # variants: SDR only, no judge
            if "drums" in stems:
                self.judge(out, self.bv)
            if "vocals" in stems and not extra.get("input"):
                self.judge(self.bd, out)
            if {"drums", "vocals"} <= stems:
                self.judge(out, out)
            self.collect()
        return rec

    def variants(self):
        """Tuning variants (DJAI-297): the best eligible real model of each stem on the tune half, run again with
        num_overlap 4 and 8 (where its config says less) and, for STFT models, twice its chunk. Named var-ov<n>:<id>
        and var-ck2:<id>; scored like any source and offered to tools/stemtrain/tune.py as candidates."""
        best = []
        for k in ("vocals", "drums", "bass", "other"):
            got = [s for s in self.rank(k) if s in self.cat and eligible(self.cat[s])]
            if got:
                best.append(got[0])
        self.res["variant_models"] = list(dict.fromkeys(best))
        for mid in dict.fromkeys(best):
            m = self.cat[mid]
            own = int(((m.get("inference") or {}).get("num_overlap")) or 0)
            for n in VARIANT_OVERLAPS:
                if n != own:
                    self.separate(mid, f"var-ov{n}:{mid}", overlap=n)
            if m["model_type"] in CHUNK_TYPES:
                self.separate(mid, f"var-ck2:{mid}", chunk_mult=2)

    def combine(self, name, parts, stem_, fn):
        """A pseudo-source from saved stems: fn(list of arrays) -> array, per clip, all clips."""
        for c in self.clips:
            save(name, c["id"], stem_, fn([stem(p, c["id"], stem_) for p in parts]))
        self.score_sdr(name)
        self.res["combos"][name] = {"stem": stem_, "parts": parts}

    def main(self):
        W.mkdir(parents=True, exist_ok=True)
        if not self.step("env", "env", {}):
            return "failed"
        z = W / "musdb18hq.zip"
        if not (IN / "musdb" / "clips.json").exists() and not self.shell("musdb", f"""set -e
until [ -f {z}.done ]; do [ -f {z}.fail ] && exit 1; sleep 5; done
echo '{MUSDB_MD5}  {z}' | md5sum -c --quiet
echo '{MUSDB_SHA256}  {z}' | sha256sum -c --quiet
{sys.executable} {ROOT}/tools/stemlab/clips.py {z} {IN}/musdb > /dev/null
rm {z}"""):
            return "failed"
        if os.path.exists(f"{z}.done"):
            self.res["steps"]["musdb"]["download_s"] = round(os.path.getmtime(f"{z}.done") - os.path.getmtime(f"{z}.start"))
        p = self.step("prep", "prep", {})
        if not p:
            return "failed"
        self.clips = p["clips"]
        self.res["clips"] = self.clips
        from concurrent.futures import ProcessPoolExecutor
        os.environ["PYTHONPATH"] = str(ROOT / "src")
        sys.path.insert(0, str(ROOT / "src"))
        self.res["judge_workers"] = judge_workers()
        self.pool = ProcessPoolExecutor(self.res["judge_workers"])
        self.res["combos"] = {}
        for mid in REHEARSE if SHORT else run_list(self.cat, STEMLAB_SET):
            if self.deadline - time.time() < JUDGE_RESERVE_S and not SHORT:
                self.res["steps"][f"sep:{mid}"] = {"skipped": "reserve for combinations"}
                continue
            self.separate(mid)
        # -------- combinations, chosen by mean SDR on the MUSDB clips only
        top = {k: self.rank(k)[:3] for k in ("vocals", "drums", "bass", "other")}
        self.res["top"] = top
        for k, ids in top.items():
            for n in (2, 3):
                if len(ids) >= n:
                    self.combine(f"avg{n}:{k}", ids[:n], k, lambda xs: sum(xs) / len(xs))
            for lo in ids:
                for hi in ids:
                    if lo != hi and k in ("drums", "bass", "vocals"):
                        for hz in (150, 300):
                            self.combine(f"band{hz}:{k}:{lo}<{hi}", [lo, hi], k, lambda xs, hz=hz: band_mix(xs[0], xs[1], hz))
        bestv = (self.rank("vocals") or [self.bv])[0]
        bestb = (self.rank("bass") or [self.bv])[0]
        cascades = STEMLAB_SET != "b"
        for mid in dict.fromkeys([s for s in self.rank("drums") if s in self.cat][:3] + [s for s in self.rank("bass") if s in self.cat][:1]) if cascades else []:
            self.separate(mid, f"casc:{mid}", input=[["mix", None, 1], [bestv, "vocals", -1]],
                          keep=[k for k in ("drums", "bass") if k in self.cat[mid]["stems_scored"]])
        for mid in [s for s in self.rank("drums") if s in self.cat][:1] if cascades else []:       # bass out too, before drums
            self.separate(mid, f"casc2:{mid}", input=[["mix", None, 1], [bestv, "vocals", -1], [bestb, "bass", -1]], keep=["drums"])
        if STEMLAB_SET == "a" or SHORT:
            self.variants()
        for mid, st in POST.items() if not SHORT and STEMLAB_SET != "a" else []:     # Apollo ran 25 min on a CPU for 18 s: GPU only
            src = (self.rank(st) or [bestv])[0]
            self.separate(mid, f"post:{mid}", input=[[src, st, 1]], post=st)
        # -------- judge matrix: the two best real models and the best of each combination family, per stem, crossed;
        # plus each genre's best real drums with its best real vocals (routing)
        fam = lambda k: list(dict.fromkeys([s for s in self.rank(k) if s in self.cat][:2] + [
            next((s for s in self.rank(k) if s.startswith(f)), None) for f in ("avg", "band", "casc")]))
        D, V = [s for s in fam("drums") if s], [s for s in fam("vocals") if s]
        self.res["matrix"] = {"drums": D, "vocals": V, "routing": {}}
        for d in D:
            for v in V:
                self.judge(d, v)
        ms = self.musdb()
        for g in sorted({c["genre"] for c in self.clips if c["kind"] == "musdb"}):
            ids = [c["id"] for c in self.clips if c.get("genre") == g]
            best = lambda k: max((s for s in self.res["sdr"] if s in self.cat and all(k in self.res["sdr"][s].get(c, {}) for c in ms)),
                                 key=lambda s: sum(self.res["sdr"][s][c][k][0] for c in ids), default=None)
            pair = (best("drums"), best("vocals"))
            self.res["matrix"]["routing"][g] = pair
            if all(pair):
                self.judge(*pair)
        self.collect(wait=True)
        self.pool.shutdown(wait=False, cancel_futures=True)
        return "done"

    def go(self):
        try:
            self.res["state"] = self.main()
        except Exception:       # noqa: BLE001 -- the driver reads this
            self.res["state"] = "failed"
            self.res["error"] = traceback.format_exc()[-2000:]
        self.res["total_s"] = round(time.time() - self.res["started_at"], 1)
        self.upload()
        print("state", self.res["state"], flush=True)
        return self.res["state"]


WORKERS = {"prep": w_prep, "sep": w_sep, "env": w_env}

if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        sys.path.insert(0, str(ROOT / "src"))
        Path(sys.argv[4]).write_text(json.dumps(WORKERS[sys.argv[2]](json.loads(sys.argv[3]))))
    elif sys.executable != VPY and not os.environ.get("STEMLAB_LOCAL"):      # stdlib python: install, then run under /v
        r = Run()
        W.mkdir(parents=True, exist_ok=True)
        z = W / "musdb18hq.zip"         # the download runs alongside the install; main() waits for it
        if not (IN / "musdb" / "clips.json").exists():
            subprocess.Popen(["bash", "-c", f"touch {z}.start; curl -fsSL --retry 10 --retry-delay 15 --speed-limit 100000 --speed-time 120 -o {z} '{MUSDB_URL}' "
                                            f"&& touch {z}.done || touch {z}.fail"], start_new_session=True)
        if not r.install():
            r.res["state"] = "failed"
            r.upload()
            sys.exit(1)
        os.execv(VPY, [VPY, __file__])
    else:
        sys.exit(0 if Run().go() == "done" else 1)      # a failed run must not look like success to the pod's entry
