#!/usr/bin/env python3
"""GPU test, the side that runs on the pod. Stdlib only until the install step has built /v.

Each measurement is one subprocess (`--worker`), so peak RAM (ru_maxrss) and sampled GPU memory belong to that step
alone. After every step the numbers go to a draft release asset (results-N.json), so a crash keeps what was measured.
Numbers only: no words, titles or audio leave this machine; stems are deleted as soon as they are judged.

Env: GH_TOKEN GH_REPO RELEASE_ID SONG_ASSETS(json) RESULT_NAME POD_DEADLINE_S.
SHORT=n cuts every song to n seconds and drops the repeats (rehearsal). LOCAL_BASELINE=1 runs the CPU reference on this
machine with the mp3s in SONGS_DIR, no install and no upload. FORCE_TORCH_INDEX rehearses the GPU install without a GPU.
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
WHISPER_LIBS = "/v/lib/python3.11/site-packages/nvidia/cublas/lib:/v/lib/python3.11/site-packages/nvidia/cudnn/lib"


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
         "pod_id_present": bool(os.environ.get("RUNPOD_POD_ID")),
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


# ------------------------------------------------------------------ orchestrator
class Run:
    def __init__(self):
        self.local = bool(os.environ.get("LOCAL_BASELINE"))
        self.short = float(os.environ.get("SHORT") or 0)
        self.token = os.environ.pop("GH_TOKEN", None)     # workers never see it
        self.repo, self.release = os.environ.get("GH_REPO"), os.environ.get("RELEASE_ID")
        self.name = os.environ.get("RESULT_NAME", "results-local.json")
        self.deadline = time.time() + float(os.environ.get("POD_DEADLINE_S", 4800))
        self.py = sys.executable if self.local else VENV_PY
        self.res = {"state": "started", "steps": {}, "started_at": time.time()}
        self.asset = None
        self.has_gpu = shutil.which("nvidia-smi") is not None and not self.local

    def api(self, *args):
        return subprocess.run(["curl", "-sS", "-H", f"Authorization: Bearer {self.token}", *args],
                              capture_output=True, text=True, timeout=120).stdout

    def upload(self):
        (TMP / self.name).write_text(json.dumps(self.res, indent=1))
        if not self.token:
            return
        try:        # the driver tolerates the moment between delete and upload
            if self.asset:
                self.api("-X", "DELETE", f"https://api.github.com/repos/{self.repo}/releases/assets/{self.asset}")
            got = json.loads(self.api("-H", "Content-Type: application/json", "--data-binary", f"@{TMP / self.name}",
                                      f"https://uploads.github.com/repos/{self.repo}/releases/{self.release}/assets?name={self.name}"))
            self.asset = got.get("id")
        except Exception as e:          # noqa: BLE001 -- a lost upload must not stop the measurement
            print("upload failed:", type(e).__name__)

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
apt-get update -qq && apt-get install -y -qq ffmpeg libsndfile1 curl
python3 -m pip install -q --break-system-packages uv || python3 -m pip install -q uv
python3 -m uv venv -q --python 3.11 /v
python3 -m uv pip install -q --python {VENV_PY} --index-url https://download.pytorch.org/whl/{idx} torch=={ver} torchaudio
grep -vE '^(torch|torchaudio)==' {c} > /tmp/c.txt
python3 -m uv pip install -q --python {VENV_PY} -c /tmp/c.txt numpy scipy soundfile soxr librosa pyyaml einops rotary-embedding-torch beat-this faster-whisper
python3 -m uv pip install -q --python {VENV_PY} nvidia-cublas-cu12 'nvidia-cudnn-cu12==9.*'
""")

    def song_path(self, n):
        if self.local:
            return next(str(p) for p in Path(os.environ["SONGS_DIR"]).glob(f"{n}-*.mp3"))
        return str(TMP / f"{n}.mp3")

    def download(self):
        ids = json.loads(os.environ["SONG_ASSETS"])
        script = "set -e\n" + "\n".join(
            f'curl -fsSL -H "Authorization: Bearer $T" -H "Accept: application/octet-stream" '
            f'"https://api.github.com/repos/{self.repo}/releases/assets/{i}" -o {TMP}/{n}.mp3' for n, i in ids.items())
        t = time.time()
        r = subprocess.run(["bash", "-c", script], env={**os.environ, "T": self.token}, capture_output=True, text=True)
        self.res["steps"]["download_songs"] = {"step_s": round(time.time() - t, 1), "rc": r.returncode}
        self.upload()
        return r.returncode == 0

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
        if not self.local and not (self.install() and self.download()):
            return "failed"
        device = "cuda" if self.has_gpu else "cpu"
        base = {"device": device, "threads": int(os.environ["STEM_THREADS"]) if os.environ.get("STEM_THREADS") else None}
        short = self.short
        songs = ("06",) if short else tuple(WIN)
        if not self.step("env", "env", {}) or not self.step("fetch_first", "fetch", {}):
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
        self.step("beats_cpu", "beats", {"song": song, "device": "cpu"})
        wa = {"vocals": str(Path(fo) / "vocals.wav")}
        if device == "cuda":
            self.step("beats_gpu", "beats", {"song": song, "device": "cuda"})
            self.step("whisper_gpu", "whisper", {**wa, "device": "cuda", "compute": "float16"},
                      env={"LD_LIBRARY_PATH": WHISPER_LIBS})
        self.step("whisper_cpu", "whisper", {**wa, "device": "cpu", "compute": "int8"})
        shutil.rmtree(fo, ignore_errors=True)
        if short:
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
           "prefetch": w_prefetch, "beats": w_beats, "whisper": w_whisper}

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        Path(sys.argv[4]).write_text(json.dumps(WORKERS[sys.argv[2]](json.loads(sys.argv[3]))))
    else:
        Run().go()
