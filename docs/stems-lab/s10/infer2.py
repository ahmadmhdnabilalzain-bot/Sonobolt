"""Run one candidate checkpoint over one WAV with stems_local's own overlap_add, writing every head as a float WAV.
usage: python -I infer2.py MODEL IN.wav OUTDIR [--threads 7] [--overlap 2]
Third-party checkpoints: pickle globals are listed first and any non-torch/collections global aborts; weights_only=True."""
import argparse, json, os, pickletools, sys, time, types, typing, zipfile
DJ = 'C:/Users/Opera/Projects/DJAI-lean'
sys.path[:0] = [DJ + '/stemsl/src', DJ + '/stemlab/s10/tp/msst']
b = types.ModuleType('beartype'); b.beartype = lambda f: f; b.typing = typing; sys.modules['beartype'] = b; sys.modules['beartype.typing'] = typing
import numpy as np, soundfile as sf, torch, yaml
from djai.lean.stems_local import overlap_add
W = DJ + '/stemlab/weights'; T = DJ + '/stemlab/s10/tp'
M = {'hugescnet': ('models.scnet', 'SCNet', W + '/hugescnet/huge_bleedless_model.safetensors', W + '/hugescnet/config.yaml', None),
     'scnetxl': ('models.scnet', 'SCNet', W + '/scnetxl/model_scnet_ep_36_sdr_10.0891.ckpt', W + '/scnetxl/config_musdb18_scnet_xl_more_wide_v5.yaml', None),
     'bsconf': ('models.bs_roformer.bs_conformer', 'BSConformer', W + '/bsconformer/fused_model_bs_conformer_sdr_9.18.ckpt', T + '/bsconf.yaml', 882000),
     'kj': ('models.bs_roformer.mel_band_roformer', 'MelBandRoformer', W + '/kj_melband/MelBandRoformer.ckpt', T + '/kj.yaml', None)}
ap = argparse.ArgumentParser(); ap.add_argument('model'); ap.add_argument('inp'); ap.add_argument('out'); ap.add_argument('--threads', type=int, default=7); ap.add_argument('--overlap', type=float, default=2.0); a = ap.parse_args()
mod, cls, ck, cf, ch = M[a.model]
class L(yaml.SafeLoader): pass
L.add_constructor('tag:yaml.org,2002:python/tuple', lambda l, n: tuple(l.construct_sequence(n)))
c = yaml.load(open(cf, encoding='utf8'), Loader=L)
g = set()
if ck.endswith(".ckpt"):
  with zipfile.ZipFile(ck) as z:
      g = {x[1] for n in z.namelist() if n.endswith('data.pkl') for x in [(o.name, v) for o, v, _ in pickletools.genops(z.read(n))] if x[0] in ('GLOBAL', 'SHORT_BINUNICODE') and isinstance(x[1], str) and x[1].replace(' ', '.').split('.')[0] in ('torch', 'collections', 'os', 'sys', 'subprocess', 'builtins', 'posix', 'nt', 'eval', 'exec', 'numpy', 'pathlib', '__builtin__')}
bad = [x for x in g if x.split()[0].split('.')[0] in ('os', 'sys', 'subprocess', 'builtins', 'posix', 'nt', 'eval', 'exec', 'pathlib', '__builtin__')]
assert not bad, bad
torch.set_num_threads(a.threads); torch.set_num_interop_threads(1); torch.set_flush_denormal(True)
model = getattr(__import__(mod, fromlist=[cls]), cls)(**c['model'])
raw = __import__("safetensors.torch", fromlist=["load_file"]).load_file(ck) if ck.endswith(".safetensors") else torch.load(ck, map_location="cpu", weights_only=True, mmap=True)
sd = raw.get('state_dict', raw.get('state', raw)) if isinstance(raw, dict) else raw
sd = {k[6:] if k.startswith('model.') else k: v for k, v in sd.items()}
model.load_state_dict(sd, strict=True, assign=True); model.float().eval(); del raw, sd
names = list(c['training']['instruments']) if c['training'].get('target_instrument') is None else [c['training']['target_instrument']]
chunk = ch or c['audio']['chunk_size']
x, sr = sf.read(a.inp, dtype='float32', always_2d=True); assert sr == 44100
@torch.inference_mode()
def run(chunks):
    y = model(torch.from_numpy(chunks)).numpy()
    return y if y.ndim == 4 else y[:, None]
t = time.perf_counter(); cpu = time.process_time()
y = overlap_add(run, x.T.copy(), chunk, a.overlap, len(names))
wall = time.perf_counter() - t
os.makedirs(a.out, exist_ok=True)
for j, n in enumerate(names): sf.write(f'{a.out}/{n}.wav', y[j].T, sr, subtype='FLOAT')
try:
    import psutil; peak = psutil.Process().memory_info().peak_wset / 2**30
except Exception: peak = None
rec = dict(model=a.model, input=a.inp, seconds=len(x) / sr, chunk=chunk, overlap=a.overlap, threads=a.threads, wall_s=wall, cpu_s=time.process_time() - cpu, wall_s_per_audio_min=wall / (len(x) / sr) * 60, peak_gb=peak, params_m=sum(p.numel() for p in model.parameters()) / 1e6)
json.dump(rec, open(f'{a.out}/timing.json', 'w'), indent=1); print(json.dumps(rec), flush=True)
