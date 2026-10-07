"""Explicit installation and offline loading of the broad separation checkpoint."""
from datetime import datetime, timezone
import json
import tempfile
import urllib.request
from .audio import ROOT
from .cache import file_hash, atomic_json

MODEL_ROOT = ROOT / 'models' / 'hdemucs-musdb'
MODEL_URL = 'https://download.pytorch.org/torchaudio/models/hdemucs_high_musdbhq_only.pt'
SOURCES = ['drums', 'bass', 'other', 'vocals']


def installed_stem_model():
    manifest = MODEL_ROOT / 'manifest.json'
    if not manifest.exists():
        return None
    data = json.loads(manifest.read_text(encoding='utf-8'))
    path = MODEL_ROOT / 'checkpoint.pt'
    if not path.is_file() or file_hash(path) != data.get('sha256'):
        raise ValueError('Stem checkpoint integrity failed. Run install-stem-model to repair.')
    return path, data


def install_stem_model():
    try:
        existing = installed_stem_model()
    except (ValueError, OSError):
        existing = None
    if existing:
        return existing[1]
    import importlib.metadata
    version = importlib.metadata.version('torchaudio')
    MODEL_ROOT.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=MODEL_ROOT, suffix='.download', delete=False) as stream:
            from pathlib import Path
            temporary = Path(stream.name)
            count = 0
            with urllib.request.urlopen(MODEL_URL, timeout=60) as response:
                for block in iter(lambda: response.read(1024*1024), b''):
                    count += len(block)
                    if count > 400*1024**2:
                        raise ValueError('Stem model exceeds download budget.')
                    stream.write(block)
        if count != 334697255:
            raise ValueError('Unexpected checkpoint length; review publisher model before installing.')
        result = {'name': 'HDEMUCS_HIGH_MUSDB', 'sha256': file_hash(temporary), 'bytes': count,
                  'source_url': MODEL_URL, 'torchaudio_version': version, 'sources': SOURCES,
                  'sample_rate_hz': 44100, 'channels': 2, 'installed_at': datetime.now(timezone.utc).isoformat(),
                  'training': 'MUSDB-HQ training set, per publisher; not PLUS model.',
                  'integrity': 'Locally recorded digest of TLS download, not an independent publisher checksum.',
                  'license_sources': ['https://github.com/pytorch/audio/blob/v2.8.0/LICENSE', 'https://github.com/facebookresearch/demucs/blob/main/LICENSE']}
        temporary.replace(MODEL_ROOT / 'checkpoint.pt')
        atomic_json(MODEL_ROOT / 'manifest.json', result)
        return result
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def load_stem_model():
    installed = installed_stem_model()
    if installed is None:
        raise ValueError('Stem model missing. Run install-stem-model; inference never downloads it.')
    import torch
    from torchaudio.models import hdemucs_high
    torch.set_num_threads(2)
    # Meta construction avoids allocating a second initialized weight copy.
    with torch.device('meta'):
        model = hdemucs_high(sources=SOURCES)
    state = torch.load(installed[0], map_location='cpu', weights_only=True, mmap=True)
    model.load_state_dict(state, assign=True)
    return model.eval(), installed[1]
