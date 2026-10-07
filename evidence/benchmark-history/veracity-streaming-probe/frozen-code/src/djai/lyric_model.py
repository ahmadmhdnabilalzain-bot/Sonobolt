"""Pinned multilingual Whisper base; explicit setup and offline inference."""
from datetime import datetime, timezone
import importlib.metadata
import json
from pathlib import Path
import tempfile
import urllib.request
from .audio import ROOT
from .cache import atomic_json, file_hash

MODEL_ROOT = ROOT/'models'/'whisper-base'
EXPECTED_HASH = 'ed3a0b6b1c0edf879ad9b11b1af5a0e6ab5db9205f891f668f8b0e6c6326e34e'
MODEL_URL = f'https://openaipublic.azureedge.net/main/whisper/models/{EXPECTED_HASH}/base.pt'


def installed_lyric_model():
    path = MODEL_ROOT/'manifest.json'
    if not path.exists():
        return None
    manifest = json.loads(path.read_text(encoding='utf-8'))
    if not (MODEL_ROOT/'base.pt').exists() or file_hash(MODEL_ROOT/'base.pt') != EXPECTED_HASH:
        raise ValueError('Whisper checkpoint integrity failed. Run install-lyric-model to repair.')
    return manifest


def install_lyric_model():
    try:
        current = installed_lyric_model()
    except (OSError, ValueError):
        current = None
    if current:
        return current
    version = importlib.metadata.version('openai-whisper')
    MODEL_ROOT.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=MODEL_ROOT, delete=False) as stream:
            temporary = Path(stream.name)
            count = 0
            with urllib.request.urlopen(MODEL_URL, timeout=60) as response:
                for block in iter(lambda: response.read(1024**2), b''):
                    count += len(block)
                    if count > 160*1024**2:
                        raise ValueError('Whisper checkpoint exceeds download budget.')
                    stream.write(block)
        if file_hash(temporary) != EXPECTED_HASH:
            raise ValueError('Whisper publisher SHA-256 mismatch.')
        temporary.replace(MODEL_ROOT/'base.pt')
        from whisper.tokenizer import LANGUAGES
        manifest = {'name': 'Whisper multilingual base', 'sha256': EXPECTED_HASH, 'bytes': count,
                    'source_url': MODEL_URL, 'package_version': version, 'license': 'MIT code and weights',
                    'license_source': 'https://github.com/openai/whisper/blob/main/LICENSE',
                    'installed_at': datetime.now(timezone.utc).isoformat(), 'language_vocabulary': dict(list(LANGUAGES.items())[:99]),
                    'coverage': 'Vocabulary is model support, not measured singing/dialect accuracy.'}
        atomic_json(MODEL_ROOT/'manifest.json', manifest)
        return manifest
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def load_lyric_model():
    manifest = installed_lyric_model()
    if manifest is None:
        raise ValueError('Whisper model missing. Run install-lyric-model first.')
    import torch
    import whisper
    torch.set_num_threads(2)
    model = whisper.load_model(str(MODEL_ROOT/'base.pt'), device='cpu')
    model.set_alignment_heads(whisper._ALIGNMENT_HEADS['base'])
    return model, manifest
