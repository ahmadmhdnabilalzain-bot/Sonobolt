"""Huge-SCNet's file is a training checkpoint holding optimiser objects. Stock weights_only=True loader, with the two optimiser classes
mapped to inert stubs by name so nothing from bitsandbytes or the scheduler is imported or run. Model tensors go to safetensors."""
import sys, torch
from safetensors.torch import save_file
class Stub:
    def __init__(self, *a, **k): pass
    def __setstate__(self, s): self.state = s
class Stub2(Stub): pass
ck = sys.argv[1]; out = sys.argv[2]
import collections
with torch.serialization.safe_globals([dict, (lambda *a: {}, 'collections.defaultdict'), (Stub, 'bitsandbytes.optim.adamw.AdamW8bit'), (Stub2, 'torch.optim.lr_scheduler.ReduceLROnPlateau')]):
    raw = torch.load(ck, map_location='cpu', weights_only=True)
print({k: (type(v).__name__, v if isinstance(v, (int, float, str)) else None) for k, v in raw.items()})
for key in ('state_dict', 'model_state_dict', 'model'):
    if key in raw: sd = raw[key]; print('using', key); break
save_file({k: v.clone().contiguous() for k, v in sd.items()}, out); print(len(sd), 'tensors', sum(v.numel() for v in sd.values()) / 1e6, 'M params', {str(v.dtype) for v in sd.values()})
