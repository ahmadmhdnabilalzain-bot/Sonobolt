"""Mega53 ckpt -> safetensors holding backbone + the kept heads only (half precision, no pickle at load). usage: -I export_subset.py CKPT YAML OUT.safetensors a,b,c"""
import sys, torch, yaml
from safetensors.torch import save_file
ck, cf, out, keep = sys.argv[1:5]; keep = keep.split(',')
class L(yaml.SafeLoader): pass
L.add_constructor('tag:yaml.org,2002:python/tuple', lambda l, n: tuple(l.construct_sequence(n)))
names = list(yaml.load(open(cf, encoding='utf8'), Loader=L)['training']['instruments']); remap = {f'mask_estimators.{names.index(k)}.': f'mask_estimators.{j}.' for j, k in enumerate(keep)}
sd = torch.load(ck, map_location='cpu', weights_only=True, mmap=True); o = {}
for k, v in sd.items():
    if k.startswith('mask_estimators.'):
        p = '.'.join(k.split('.')[:2]) + '.'
        if p in remap: o[remap[p] + k[len(p):]] = v.clone()
    else: o[k] = v.clone()
save_file(o, out, metadata={'source': 'ZFTurbo Music-Source-Separation-Training v1.0.21 mvsep_mega_model_bs_roformer_53_stems_v1.ckpt', 'heads': ','.join(keep), 'license': 'MIT (author statement, issue 245)'}); print(len(o), 'tensors', {k: 0 for k in list(o)[:0]})
