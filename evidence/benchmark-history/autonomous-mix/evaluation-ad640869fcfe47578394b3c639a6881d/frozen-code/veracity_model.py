"""Verified offline assets for the experimental CPJKU voice detector.

The separately acquired MIT repository is preserved under models/. Loading is
explicit and belongs inside a resource-guarded worker; no download or fallback.
"""
import json
from pathlib import Path

from .audio import ROOT
from .cache import file_hash

MODEL_ROOT = ROOT / 'models/veracity-svd-audit'
REVISION = '0983900f136173015f3c5d0b116be014edd33905'
AUDIT_SHA256 = 'e3f1c95d85b8524a574240c2f86862f5587dbdf3f604cc8e144e78074952220f'
CHECKPOINT = 'dataset/jamendo/models/model_log_0mean/model.pt'
CHECKPOINT_SHA256 = 'f09cd6a55c83c13640622ce67480443ce282e3124dd22fccee8a898bb2ba9dee'
CHECKPOINT_BYTES = 7433173


def installed_veracity_model():
    """Return audited identity, or None when acquisition has not occurred."""
    audit_path = MODEL_ROOT / 'acquisition-manifest.json'
    if not audit_path.exists():
        return None
    if audit_path.stat().st_size > 32768 or file_hash(audit_path) != AUDIT_SHA256:
        raise ValueError('Veracity acquisition manifest identity changed.')
    audit = json.loads(audit_path.read_text(encoding='utf-8'))
    if audit['status'] != 'complete' or audit['revision'] != REVISION:
        raise ValueError('Unexpected Veracity acquisition state.')
    assets = {}
    entries = audit['files'] + audit['metadata']
    if len(audit['files']) != 18 or len(entries) > 32:
        raise ValueError('Unexpected Veracity asset inventory.')
    total = 0
    for entry in entries:
        name = entry['path']
        path = (MODEL_ROOT / name).resolve()
        if not path.is_relative_to(MODEL_ROOT.resolve()) or name in assets:
            raise ValueError('Invalid Veracity asset path.')
        if not path.is_file() or path.stat().st_size != entry['bytes'] or file_hash(path) != entry['sha256']:
            raise ValueError('Veracity asset identity changed: ' + name)
        total += entry['bytes']
        if total > 16 * 1024**2:
            raise ValueError('Veracity asset budget exceeded.')
        assets[name] = {'sha256': entry['sha256'], 'bytes': entry['bytes']}
    if assets.get(CHECKPOINT) != {'sha256': CHECKPOINT_SHA256, 'bytes': CHECKPOINT_BYTES}:
        raise ValueError('Unexpected Veracity checkpoint.')
    return {
        'name': 'CPJKU veracity model_log_0mean', 'revision': REVISION,
        'acquisition_manifest_sha256': AUDIT_SHA256, 'assets': assets,
        'configuration_path': 'dataset/jamendo/models/model_log_0mean/model.vars',
        'license': 'MIT repository; no separate checkpoint declaration supplied.',
        'coverage': 'Experimental music voice detector; annotation policy and local accuracy require evaluation.',
        'training_overlap': 'Checkpoint-specific recording overlap with local references unknown.',
    }


def load_veracity_state():
    """Restricted tensor-only load, never an unsafe pickle retry."""
    manifest = installed_veracity_model()
    if manifest is None:
        raise ValueError('Verified Veracity assets are not acquired.')
    import torch
    torch.set_num_threads(2)
    state = torch.load(MODEL_ROOT / CHECKPOINT, map_location='cpu', weights_only=True)
    if not isinstance(state, dict) or not 1 <= len(state) <= 512:
        raise ValueError('Expected a bounded Veracity state dictionary.')
    count = 0
    for name, tensor in state.items():
        if not isinstance(name, str) or not 1 <= len(name) <= 256 or not isinstance(tensor, torch.Tensor):
            raise ValueError('Unexpected Veracity checkpoint entry.')
        if tensor.layout != torch.strided or tensor.device.type != 'cpu' or tensor.dtype not in {torch.float32, torch.int64}:
            raise ValueError('Unsupported Veracity tensor representation.')
        count += tensor.numel()
        if count > 4_000_000 or tensor.ndim > 4 or not torch.isfinite(tensor).all().item():
            raise ValueError('Invalid or excessive Veracity tensor data.')
    if installed_veracity_model() != manifest:
        raise ValueError('Veracity assets changed during restricted loading.')
    return state, manifest
