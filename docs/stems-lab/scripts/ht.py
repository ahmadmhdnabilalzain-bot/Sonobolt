"""HTDemucs with the repo's CLI defaults except -j 1, in-process so peak RAM can be read."""
import ctypes, ctypes.wintypes as W, json, sys, time
import torch; torch.set_num_threads(8)
import demucs.separate as S
class PMC(ctypes.Structure):
    _fields_ = [('cb', W.DWORD), ('PageFaultCount', W.DWORD)] + [(n, ctypes.c_size_t) for n in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
inp, out = sys.argv[1], sys.argv[2]
t = time.perf_counter(); c = time.process_time()
S.main(['-n', 'htdemucs', '-j', '1', '--float32', '-o', out, inp])
wall = time.perf_counter() - t; cpu = time.process_time() - c
p = PMC(); p.cb = ctypes.sizeof(p); k = ctypes.windll.kernel32; k.GetCurrentProcess.restype = W.HANDLE
ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [W.HANDLE, ctypes.POINTER(PMC), W.DWORD]
ctypes.windll.psapi.GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(p), p.cb)
print(json.dumps(dict(input=inp, wall_s=wall, cpu_s=cpu, peak_ws_gb=p.PeakWorkingSetSize/2**30, peak_commit_gb=p.PeakPagefileUsage/2**30)))
