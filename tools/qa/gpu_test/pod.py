#!/usr/bin/env python3
"""GPU test, the side that runs on the pod. Stdlib only until the install step has built /v.

Each measurement is one subprocess (`--worker`), so peak RAM (ru_maxrss) and sampled GPU memory belong to that step
alone. After every step the numbers are written to RESULT_PATH, which the runner copies out over SSH. This machine holds
no GitHub token: the runner pushed the code and the songs here. Numbers only: no words, titles or audio leave this
machine; stems are deleted as soon as they are judged.

Env: SONGS_DIR (holding NN-*.mp3) RESULT_PATH POD_DEADLINE_S.
SHORT=n cuts every song to n seconds and drops the repeats (rehearsal). LOCAL_BASELINE=1 runs the CPU reference on this
machine: no install. FORCE_TORCH_INDEX rehearses the GPU install without a GPU.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

WIN = {"06": 170.0, "19": 175.0, "22": 190.0}   # the 60 s windows of stemlab's CPU results
ROOT = Path(__file__).resolve().parents[3]
TMP = Path(os.environ.get("GPU_TMP", "/tmp/gputest"))
VENV_PY = "/v/bin/python"
# ctranslate2 wants CUDA 12 libraries; torch 2.15 brings CUDA 13 ones with the same cuDNN file names, so these stay apart
WHISPER_LIBS = "/wl/nvidia/cublas/lib:/wl/nvidia/cudnn/lib"


# ------------------------------------------------------------------ workers, under the venv's Python
def _settings(a):
    return {"device": a["device"], "batch": a.get("batch"), "threads": a.get("threads")}


def _torch_peaks():
    import torch
    if not torch.cuda.is_available():
        return {}
    return {"torch_peak_alloc_mb": round(torch.cuda.max_memory_allocated() / 2 ** 20),
            "torch_peak_reserved_mb": round(torch.cuda.max_memory_reserved() / 2 ** 20)}


def w_env(a):
    import numpy
    import torch
    d = {"torch": torch.__version__, "torch_cuda": torch.version.cuda, "cuda_available": torch.cuda.is_available(),
         "numpy": numpy.__version__, "python": sys.version.split()[0], "torch_threads": torch.get_num_threads(),
         "cpus": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count(),
         "runpodctl": bool(shutil.which("runpodctl")), "pod_key_present": bool(os.environ.get("RUNPOD_API_KEY")),
         "pod_id_present": bool(os.environ.get("RUNPOD_POD_ID")), "pod_cpu_count": os.environ.get("RUNPOD_CPU_COUNT"),
         "disk_free_gb": shutil.disk_usage("/").free // 2 ** 30,
         "whisper_libs": {n: any((Path(p) / n).exists() for p in WHISPER_LIBS.split(":"))
                          for n in ("libcublas.so.12", "libcudnn.so.9")}}
    if d["cuda_available"]:
        d["gpu"] = torch.cuda.get_device_name(0)
        d["vram_mb"] = round(torch.cuda.get_device_properties(0).total_memory / 2 ** 20)
    if os.path.exists("/proc/meminfo"):
        d["ram_mb"] = int(open("/proc/meminfo").readline().split()[1]) // 1024
    if os.path.exists("/proc/cpuinfo"):
        d["cpu_model"] = next((ln.split(":")[1].strip() for ln in open("/proc/cpuinfo") if "model name" in ln), None)
    return d


def w_fetch(a):
    from djai.lean import stems_local as L
    L.fetch_all()
    return {}


def w_load(a):
    """Model load on the device, without the SHA-256 pass (timed by a second `fetch` step)."""
    from djai.lean import stems_local as L
    L.fetch = lambda url, sha, dest: dest
    t = time.perf_counter()
    L.load_model(a["model"], {**L.SETTINGS, **_settings(a)})
    return {"load_s": round(time.perf_counter() - t, 2), **_torch_peaks()}


def w_separate(a):
    """Song, or its window, through the real `separate`. The window is cut here so CPU and GPU see the same PCM."""
    import hashlib

    import soundfile as sf

    from djai.lean import stems_local as L
    from djai.lean.audio_io import load
    out = Path(a["out"])
    out.mkdir(parents=True, exist_ok=True)
    mix = a["song"]
    pcm_sha = None
    if a.get("seconds"):
        x = load(mix, L.SAMPLE_RATE)
        i = int(a.get("start", 0) * L.SAMPLE_RATE)
        x = x[i:i + int(a["seconds"] * L.SAMPLE_RATE)]
        pcm_sha = hashlib.sha256(x.tobytes()).hexdigest()[:16]
        mix = str(out / "mix.wav")
        sf.write(mix, x, L.SAMPLE_RATE, subtype="FLOAT")
    marks = {"load_s": 0.0, "infer_end": None, "device": None, "batch": None}

    def loader(name, cfg):
        t = time.perf_counter()
        m = L.load_model(name, cfg)
        marks["load_s"] += time.perf_counter() - t
        marks["device"], marks["batch"] = getattr(m, "device", None), getattr(m, "batch", None)
        return m

    def progress(f):
        if f >= 0.9 and marks["infer_end"] is None:
            marks["infer_end"] = time.perf_counter()

    t0 = time.perf_counter()
    r = L.separate(mix, out, _settings(a), model_loader=loader, progress=progress)
    audio, wall = r["seconds"], r["wall_s"]
    return {"audio_s": round(audio, 2), "wall_s": round(wall, 2), "min_per_audio_min": round(wall / audio, 3),
            "load_s": round(marks["load_s"], 2), "infer_s": round(marks["infer_end"] - t0 - marks["load_s"], 2),
            "cleanup_write_s": round(wall - (marks["infer_end"] - t0), 2), "device": marks["device"],
            "batch": marks["batch"], "pcm_sha": pcm_sha, "mix": mix, **_torch_peaks()}


def w_judge(a):
    """ears/stemcheck without word timings, on the pod and in the CPU reference alike."""
    from djai.lean.ears.stemcheck import check_files
    o = Path(a["out"])
    t = time.perf_counter()
    rep = check_files(a["mix"], str(o / "drums.wav"), str(o / "vocals.wav"), [str(o / "melody.wav")])
    n = rep["numbers"]
    return {"judge_s": round(time.perf_counter() - t, 2), "verdict": rep["verdict"], "score": rep["score"],
            "findings": [[f["code"], f["severity"]] for f in rep["findings"]],
            "leak_re_stem_db": {k: v.get("re_stem_db") for k, v in n["leak"].items()},
            "sum_residual_db": n["sum"]["residual_db"], "levels_db": n["level_re_mix_db"]}


def w_prefetch(a):
    """Beat This! and Whisper weights, so their download time stays out of their speed."""
    import faster_whisper
    from beat_this.inference import File2Beats
    File2Beats(checkpoint_path="final0", device="cpu", dbn=False)
    faster_whisper.download_model("large-v3-turbo")
    return {}


def w_beats(a):
    import beat_this.inference as bi

    from djai.lean.grid import estimate_beats
    real = bi.File2Beats
    bi.File2Beats = lambda **k: real(**{**k, "device": a["device"]})
    t = time.perf_counter()
    beats, downs = estimate_beats(a["song"])
    return {"wall_s": round(time.perf_counter() - t, 2), "beats": len(beats), "downbeats": len(downs), **_torch_peaks()}


def w_whisper(a):
    """The real `transcribe` with only device and compute type changed. Reports counts; the words stay here."""
    import faster_whisper

    from djai.lean.lyrics import transcribe
    real = faster_whisper.WhisperModel
    faster_whisper.WhisperModel = lambda size, device, compute_type: real(size, device=a["device"], compute_type=a["compute"])
    t = time.perf_counter()
    r = transcribe(a["vocals"])
    return {"wall_s": round(time.perf_counter() - t, 2), "word_count": len(r["words"]), "windows": len(r["windows"])}


def w_train(a):
    """Training throughput for the owner's own separator: the BS-Roformer 4-stem architecture from its yaml, fresh
    weights, random audio, full forward, loss, backward and Adam step. Says nothing about learning, only speed and
    memory at one batch size; one subprocess per batch so peaks do not carry over."""
    import torch
    import yaml

    from djai.lean import stems_local as L
    from djai.lean.bs_roformer.bs_roformer import BSRoformer

    class Loader(yaml.SafeLoader):
        pass
    Loader.add_constructor("tag:yaml.org,2002:python/tuple", lambda ld, n: tuple(ld.construct_sequence(n)))
    spec = L.MODELS["bsr4"]
    cfg = L._weights_dir(L.SETTINGS) / spec["yaml"][0].rsplit("/", 1)[1]
    conf = yaml.load(cfg.read_text(encoding="utf-8"), Loader=Loader)["model"]     # noqa: S506 -- SafeLoader subclass
    dev, batch, chunk, amp = a["device"], a["batch"], a.get("chunk", spec["chunk"]), a["amp"]
    out = {"batch": batch, "chunk_s": round(chunk / L.SAMPLE_RATE, 2), "amp": amp, "stems": conf["num_stems"], "dim": conf["dim"], "depth": conf["depth"]}
    try:
        model = BSRoformer(**conf).to(dev).train()
        out["params_m"] = round(sum(p.numel() for p in model.parameters()) / 1e6, 1)
        opt = torch.optim.Adam(model.parameters(), lr=1e-5)
        scaler = torch.amp.GradScaler("cuda", enabled=amp)
        x = torch.randn(batch, 2, chunk, device=dev) * 0.1
        y = torch.randn(batch, conf["num_stems"], 2, chunk, device=dev) * 0.05
        steps, t0, stop = 0, None, a["seconds"]
        while t0 is None or time.perf_counter() - t0 < stop:
            opt.zero_grad(set_to_none=True)
            with torch.amp.autocast("cuda", enabled=amp):
                loss = model(x, target=y)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            if dev == "cuda":
                torch.cuda.synchronize()
            if steps == 2:          # the first steps set up caches and graphs
                t0 = time.perf_counter()
            steps += 1
        rate = (steps - 3) / max(time.perf_counter() - t0, 1e-9) if steps > 3 else None
        out.update(steps=steps, steps_per_s=rate and round(rate, 3), audio_s_per_s=rate and round(rate * batch * chunk / L.SAMPLE_RATE, 1),
                   loss_finite=bool(torch.isfinite(loss).item()))
    except torch.cuda.OutOfMemoryError:
        out["oom"] = True
    return {**out, **_torch_peaks()}


# ------------------------------------------------------------------ orchestrator
class Run:
    def __init__(self):
        self.local = bool(os.environ.get("LOCAL_BASELINE"))
        self.short = float(os.environ.get("SHORT") or 0)
        self.result = Path(os.environ.get("RESULT_PATH") or TMP / "results-local.json")
        self.deadline = time.time() + float(os.environ.get("POD_DEADLINE_S", 4800))
        self.py = sys.executable if self.local else VENV_PY
        if not self.local:      # the image pins OMP_NUM_THREADS to 1; left alone torch could also count the host's cores
            n = os.environ.get("RUNPOD_CPU_COUNT") or str(len(os.sched_getaffinity(0)))
            os.environ["OMP_NUM_THREADS"] = os.environ["STEM_THREADS"] = n
        self.res = {"state": "started", "steps": {}, "started_at": time.time()}
        self.has_gpu = shutil.which("nvidia-smi") is not None and not self.local

    def upload(self):
        tmp = self.result.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.res, indent=1))
        os.replace(tmp, self.result)      # the runner never copies half a file

    def sampler(self, stop, peak):
        q = ["nvidia-smi", "--query-gpu=memory.used,utilization.gpu", "--format=csv,noheader,nounits"]
        utils = []
        while not stop.wait(2.0):
            try:
                m, u = subprocess.run(q, capture_output=True, text=True, timeout=10).stdout.split("\n")[0].split(",")
            except Exception:           # noqa: BLE001 -- a missed sample is no loss
                continue
            peak["gpu_mem_peak_mb"] = max(peak.get("gpu_mem_peak_mb", 0), int(m))
            utils.append(int(u))
            peak["gpu_util_mean"] = round(sum(utils) / len(utils))

    def step(self, key, worker, args, env=None):
        """One subprocess. A failure is recorded and the run goes on; the caller decides what depends on it."""
        if self.deadline - time.time() < 60:
            self.res["steps"][key] = {"skipped": "deadline"}
            self.upload()
            return None
        out, errf = TMP / f"{key}.json", TMP / f"{key}.err"
        cmd = [self.py, __file__, "--worker", worker, json.dumps(args), str(out)]
        e = {**os.environ, "PYTHONPATH": str(ROOT / "src"), **(env or {})}
        peak, stop = {}, threading.Event()
        if self.has_gpu:
            threading.Thread(target=self.sampler, args=(stop, peak), daemon=True).start()
        t = time.time()
        rec = {}
        with open(errf, "wb") as err:
            p = subprocess.Popen(cmd, env=e, stdout=subprocess.DEVNULL, stderr=err)
            rc = None
            while rc is None:
                if hasattr(os, "wait4"):
                    pid, st, ru = os.wait4(p.pid, os.WNOHANG)
                    if pid:
                        rc = os.waitstatus_to_exitcode(st)
                        rec["peak_rss_mb"] = ru.ru_maxrss // 1024
                else:
                    rc = p.poll()
                if rc is None:
                    if time.time() > self.deadline:
                        p.kill()
                        rec["killed"] = "deadline"
                    time.sleep(0.5)
        stop.set()
        rec.update(peak, step_s=round(time.time() - t, 1), rc=rc)
        if rc == 0 and out.exists():
            rec.update(json.loads(out.read_text()))
        else:
            rec["error"] = errf.read_text(errors="replace")[-1500:]
        self.res["steps"][key] = rec
        print(key, {k: v for k, v in rec.items() if k != "error"}, "FAILED" if rc else "", flush=True)
        self.upload()
        return rec if rc == 0 else None

    def sh_step(self, key, script):
        """Set-up commands, timed."""
        t = time.time()
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
        rec = {"step_s": round(time.time() - t, 1), "rc": r.returncode}
        if r.returncode:
            rec["error"] = (r.stdout + r.stderr)[-1500:]
        self.res["steps"][key] = rec
        print(key, rec.get("step_s"), "FAILED" if r.returncode else "", flush=True)
        self.upload()
        return r.returncode == 0

    def install(self):
        smi = subprocess.run("nvidia-smi", capture_output=True, text=True).stdout if self.has_gpu else ""
        m = re.search(r"CUDA Version: (\d+)\.(\d+)", smi)
        self.res["host_cuda"] = m.group(0).split(": ")[1] if m else None
        drv = re.search(r"Driver Version: ([\d.]+)", smi)
        self.res["host_driver"] = drv.group(1) if drv else None
        # torch 2.15.0 has wheels for CUDA 13.2 and up only; an older host driver gets the last CUDA 12.6 build
        if forced := os.environ.get("FORCE_TORCH_INDEX"):
            idx, ver = forced, "2.15.0"
        elif not m:
            idx, ver = "cpu", "2.15.0"
        elif int(m.group(1)) >= 13:
            idx, ver = "cu132", "2.15.0"
        else:
            idx, ver = "cu126", "2.14.1"
        c = ROOT / "constraints-lean.txt"
        return self.sh_step("install", f"""set -e
export UV_CACHE_DIR=/tmp/uvc   # the image points it at /workspace; here it hard-links into /v
apt-get update -qq && apt-get install -y -qq ffmpeg libsndfile1
python3 -m pip install -q --break-system-packages uv || python3 -m pip install -q uv
python3 -m uv venv -q --python 3.11 /v
python3 -m uv pip install -q --python {VENV_PY} --index-url https://download.pytorch.org/whl/{idx} torch=={ver} torchaudio
grep -vE '^(torch|torchaudio)==' {c} > /tmp/c.txt
python3 -m uv pip install -q --python {VENV_PY} -c /tmp/c.txt numpy scipy soundfile soxr librosa pyyaml einops rotary-embedding-torch beat-this faster-whisper
python3 -m uv pip install -q --python {VENV_PY} --target /wl nvidia-cublas-cu12 'nvidia-cudnn-cu12==9.*'
rm -rf /tmp/uvc
""")

    def song_path(self, n):
        return next(str(p) for p in Path(os.environ["SONGS_DIR"]).glob(f"{n}-*.mp3"))

    def separate_and_judge(self, key, a, keep=False):
        s = self.step(f"sep_{key}", "separate", a)
        if s:
            self.step(f"judge_{key}", "judge", {"out": a["out"], "mix": s["mix"]})
        if not keep:
            shutil.rmtree(a["out"], ignore_errors=True)
        return s

    def main(self):
        TMP.mkdir(parents=True, exist_ok=True)
        self.upload()
        if not self.local and not self.install():
            return "failed"
        device = "cuda" if self.has_gpu else "cpu"
        base = {"device": device, "threads": int(os.environ["STEM_THREADS"]) if os.environ.get("STEM_THREADS") else None}
        short = self.short
        second = bool(os.environ.get("SECOND_CARD"))     # what the first card left open, not its repeats
        songs = ("06",) if short or second else tuple(WIN)
        if not self.step("env", "env", {}):
            return "failed"
        if os.environ.get("ENV_ONLY"):
            return "done"
        if not self.step("fetch_first", "fetch", {}):
            return "failed"
        self.step("fetch_hash_only", "fetch", {})
        for m in ("bsr4", "mega"):
            self.step(f"load_{m}", "load", {"model": m, **base})
        for n in songs:     # 60 s windows, against the CPU reference
            self.separate_and_judge(f"w{n}", {"song": self.song_path(n), "start": WIN[n], "seconds": short or 60,
                                              "out": str(TMP / f"w{n}"), **base})
        if self.local:
            return "done"
        # the full song, end to end: the figure the pricing rests on
        fo = str(TMP / "full06")
        full = dict(song=self.song_path("06"), out=fo, **base, **({"start": 0, "seconds": short} if short else {}))
        s = self.separate_and_judge("full06", full, keep=True)
        if not s:
            return "failed"
        song = s["mix"] if short else self.song_path("06")
        self.step("prefetch_beat_whisper", "prefetch", {})
        if not second:
            self.step("beats_cpu", "beats", {"song": song, "device": "cpu"})
        wa = {"vocals": str(Path(fo) / "vocals.wav")}
        if device == "cuda":
            self.step("beats_gpu", "beats", {"song": song, "device": "cuda"})
            self.step("whisper_gpu", "whisper", {**wa, "device": "cuda", "compute": "float16"},
                      env={"LD_LIBRARY_PATH": WHISPER_LIBS})
        if not second:
            self.step("whisper_cpu", "whisper", {**wa, "device": "cpu", "compute": "int8"})
        shutil.rmtree(fo, ignore_errors=True)
        if short:
            return "done"
        if device == "cuda":    # about 10 minutes: does this card train a model of this size, and how fast?
            for chunk in (485100, 242550, 132300):      # 11 s (the yaml's), 5.5 s, 3 s. Mixed precision: this attention
                for b in (1, 2, 4, 8):                  # code has no kernel for float32 gradients on these cards
                    r = self.step(f"train_{chunk // 44100}s_b{b}", "train",
                                  {"device": device, "batch": b, "chunk": chunk, "amp": True, "seconds": 45})
                    if not r or r.get("oom"):
                        break
        if second:
            return "done"
        for b in (1, 2, 8):     # is GPU_BATCH = 4 right? (window 06 at batch 4 ran above)
            self.separate_and_judge(f"w06_batch{b}", {"song": self.song_path("06"), "start": WIN["06"], "seconds": 60,
                                                      "out": str(TMP / "wb"), **base, "batch": b})
        for n in ("19", "22"):
            self.separate_and_judge(f"full{n}", {"song": self.song_path(n), "out": str(TMP / f"full{n}"), **base})
        return "done"

    def go(self):
        try:
            self.res["state"] = self.main()
        except Exception:               # noqa: BLE001 -- the driver reads this instead of guessing
            self.res["state"] = "failed"
            self.res["error"] = traceback.format_exc()[-1500:]
        self.res["total_s"] = round(time.time() - self.res["started_at"], 1)
        self.upload()
        print("state", self.res["state"], flush=True)


WORKERS = {"env": w_env, "fetch": w_fetch, "load": w_load, "separate": w_separate, "judge": w_judge,
           "prefetch": w_prefetch, "beats": w_beats, "whisper": w_whisper, "train": w_train}

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        Path(sys.argv[4]).write_text(json.dumps(WORKERS[sys.argv[2]](json.loads(sys.argv[3]))))
    else:
        Run().go()
