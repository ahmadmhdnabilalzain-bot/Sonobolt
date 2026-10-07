"""Explicit publisher-verified HTDemucs acquisition and restricted offline load."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import tempfile
import urllib.request

from .audio import ROOT
from .cache import atomic_json

MODEL_ROOT = ROOT/'models'/'htdemucs-original'
MODEL_URL = 'https://dl.fbaipublicfiles.com/demucs/hybrid_transformer/955717e8-8726e21a.th'
SIZE = 84141911
MD5 = 'b57e3704651588e6702539cd7e8f87f6'
SHA_PREFIX = '8726e21a'


def _verify(path):
    if path.stat().st_size != SIZE:
        raise ValueError('HTDemucs checkpoint size mismatch')
    md5 = hashlib.md5()
    sha = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):
            md5.update(block)
            sha.update(block)
    if md5.hexdigest() != MD5 or not sha.hexdigest().startswith(SHA_PREFIX):
        raise ValueError('HTDemucs publisher checksum mismatch')
    return sha.hexdigest()


def installed_htdemucs():
    manifest = MODEL_ROOT/'manifest.json'
    if not manifest.is_file():
        return None
    data = json.loads(manifest.read_text(encoding='utf-8'))
    path = MODEL_ROOT/'955717e8-8726e21a.th'
    digest = _verify(path)
    if data.get('sha256') != digest or data.get('source_url') != MODEL_URL or data.get('bytes') != SIZE:
        raise ValueError('HTDemucs manifest integrity mismatch')
    return path,data


def install_htdemucs():
    existing = installed_htdemucs()
    if existing:
        return existing[1]
    MODEL_ROOT.mkdir(parents=True,exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=MODEL_ROOT,suffix='.download',delete=False) as output:
            temporary = Path(output.name)
            size = 0
            with urllib.request.urlopen(MODEL_URL,timeout=60) as response:
                for block in iter(lambda:response.read(1024*1024),b''):
                    size += len(block)
                    if size > SIZE:
                        raise ValueError('HTDemucs download exceeds expected size')
                    output.write(block)
        digest = _verify(temporary)
        manifest = {'name':'original-htdemucs-955717e8','sha256':digest,'bytes':SIZE,
                    'source_url':MODEL_URL,'publisher_md5':MD5,'publisher_sha256_prefix':SHA_PREFIX,
                    'installed_at':datetime.now(timezone.utc).isoformat(),
                    'sources':['drums','bass','other','vocals'],'sample_rate_hz':44100,'channels':2,
                    'training':'MUSDB plus 800 additional songs; arbitrary evaluation overlap unknown.',
                    'license':'Upstream repository declares MIT; no separately overriding weight terms located.',
                    'license_source':'https://github.com/facebookresearch/demucs/blob/main/LICENSE',
                    'integrity':'Official TLS download verified against official HTTP metadata MD5 and filename SHA256 prefix; full SHA256 recorded locally.'}
        temporary.replace(MODEL_ROOT/'955717e8-8726e21a.th')
        atomic_json(MODEL_ROOT/'manifest.json',manifest)
        return manifest
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _restricted_package(path):
    import torch
    import numpy as np
    from fractions import Fraction
    from demucs_infer.htdemucs import HTDemucs
    # Exact legacy checkpoint class names, reviewed explicitly. Dynamic numpy
    # dtype construction also needs the concrete float64 dtype class.
    allowed = [(HTDemucs,'demucs.htdemucs.HTDemucs'),Fraction,
               (np._core.multiarray.scalar,'numpy.core.multiarray.scalar'),
               np.dtype,np.dtypes.Float64DType]
    allowed_names = {'demucs.htdemucs.HTDemucs','fractions.Fraction',
                     'numpy.core.multiarray.scalar','numpy.dtype'}
    unknown = set(torch.serialization.get_unsafe_globals_in_checkpoint(path))-allowed_names
    if unknown:
        raise ValueError('Unsupported HTDemucs checkpoint globals: '+', '.join(sorted(unknown)))
    with torch.serialization.safe_globals(allowed):
        return torch.load(path,map_location='cpu',weights_only=True,mmap=True)


def load_htdemucs():
    installed = installed_htdemucs()
    if installed is None:
        raise ValueError('HTDemucs is not installed; inference never downloads weights')
    import torch
    from demucs_infer.htdemucs import HTDemucs
    torch.set_num_threads(2)
    package = _restricted_package(installed[0])
    if not isinstance(package,dict) or package.get('klass') is not HTDemucs:
        raise ValueError('Checkpoint is not the expected HTDemucs class')
    if not isinstance(package.get('args'),(list,tuple)) or not isinstance(package.get('kwargs'),dict):
        raise ValueError('Invalid HTDemucs constructor configuration')
    state = package.get('state')
    if not isinstance(state,dict) or '__quantized' in state or not all(isinstance(v,torch.Tensor) for v in state.values()):
        raise ValueError('Unsupported HTDemucs state serialization')
    model = HTDemucs(*package['args'],**package['kwargs'])
    model.load_state_dict(state,strict=True)
    if model.samplerate != 44100 or model.audio_channels != 2 or model.sources != ['drums','bass','other','vocals']:
        raise ValueError('HTDemucs audio configuration differs from expected checkpoint')
    return model.cpu().eval(),installed[1]
