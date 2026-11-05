"""Real speed and memory of the design on this machine: one training step and inference, random audio, no data loading.

    python tools/qa/ownstems/speed.py OUT.json [--threads 8]

Numbers feed docs/OWN-STEMS-PLAN.md. Each size runs in its own process, so peak memory is per configuration.
"""
from __future__ import annotations

import ctypes
import json
import subprocess
import sys
import time


def peak_mb() -> float:
    if sys.platform != "win32":
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    from ctypes import wintypes

    class C(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [(k, ctypes.c_size_t) for k in (
            "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
            "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
    c = C()
    c.cb = ctypes.sizeof(C)
    k, api = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    k.GetCurrentProcess.restype = wintypes.HANDLE
    api.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(C), wintypes.DWORD]
    if not api.GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(c), c.cb):
        raise OSError("couldn't read peak memory")
    return c.PeakWorkingSetSize / 1e6


def one(channels: tuple[int, ...], seconds: float, threads: int, mode: str) -> dict:
    import torch

    from djai.lean.stems_own.model import ModelConfig, Separator, loss_fn, parameter_count
    torch.set_num_threads(threads)
    torch.manual_seed(0)
    m = Separator(ModelConfig(channels=channels))
    x = torch.randn(1, 2, int(seconds * 44100)) * 0.1
    y = torch.stack([x * 0.4, x * 0.3, x * 0.2, x * 0.1], dim=1)
    res = {"channels": channels, "params_M": round(parameter_count(m) / 1e6, 2), "seconds": seconds, "threads": threads, "mode": mode}
    if mode == "train":
        opt = torch.optim.Adam(m.parameters(), lr=3e-4)
        times = []
        for _ in range(4):
            t = time.perf_counter()
            opt.zero_grad(set_to_none=True)
            loss_fn(m(x), y).backward()
            opt.step()
            times.append(time.perf_counter() - t)
        res["step_s"] = round(sorted(times[1:])[1], 3)          # median, the first step sets up memory
        res["audio_s_per_s"] = round(seconds / res["step_s"], 3)
    else:
        m.eval()
        times = []
        with torch.no_grad():
            for _ in range(3):
                t = time.perf_counter()
                m(x)
                times.append(time.perf_counter() - t)
        res["forward_s"] = round(sorted(times)[1], 3)
        res["min_per_audio_min_at_overlap_2"] = round(2 * res["forward_s"] / seconds, 3)
    res["peak_ram_mb"] = round(peak_mb())
    return res


if __name__ == "__main__":
    if sys.argv[1] == "--one":
        print(json.dumps(one(tuple(json.loads(sys.argv[2])), float(sys.argv[3]), int(sys.argv[4]), sys.argv[5])))
    else:
        threads = int(sys.argv[3]) if len(sys.argv) > 3 else 8
        out = []
        for channels, seconds, mode in (((64, 128, 256), 11.0, "infer"), ((32, 64, 128), 11.0, "infer"),
                                        ((32, 64, 128), 5.5, "train"), ((64, 128, 256), 2.75, "train"), ((64, 128, 256), 5.5, "train")):
            r = subprocess.run([sys.executable, __file__, "--one", json.dumps(channels), str(seconds), str(threads), mode],
                               capture_output=True, text=True)
            rec = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"channels": channels, "seconds": seconds, "mode": mode, "failed": r.stderr[-300:]}
            print(rec, flush=True)
            out.append(rec)
        with open(sys.argv[1], "w") as f:
            json.dump(out, f, indent=1)
