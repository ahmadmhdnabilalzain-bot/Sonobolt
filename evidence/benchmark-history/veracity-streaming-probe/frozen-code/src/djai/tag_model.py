"""PANNs Cnn6 checkpoint: explicit setup, verified local inference only.

Inference architecture follows Kong et al., PANNs (2020), and the publisher's
audioset_tagging_cnn Cnn6 configuration. This implementation uses the stored
Fourier/mel filters directly and does not need the upstream training package.
"""
import csv
import hashlib
import json
from pathlib import Path
import tempfile
import urllib.request
from .audio import ROOT
from .cache import atomic_json, file_hash

MODEL_ROOT = ROOT/'models'/'panns-cnn6'
ASSETS = {
    'checkpoint.pth': 'https://zenodo.org/records/3987831/files/Cnn6_mAP%3D0.343.pth?download=1',
    'labels.csv': 'https://raw.githubusercontent.com/qiuqiangkong/audioset_tagging_cnn/master/metadata/class_labels_indices.csv',
    'ontology.json': 'https://raw.githubusercontent.com/audioset/ontology/master/ontology.json',
}


def installed_tag_model():
    path = MODEL_ROOT/'manifest.json'
    if not path.exists():
        return None
    manifest = json.loads(path.read_text(encoding='utf-8'))
    for name in ASSETS:
        if not (MODEL_ROOT/name).exists() or file_hash(MODEL_ROOT/name) != manifest['assets'][name]['sha256']:
            raise ValueError('Sound model integrity failed. Run install-sound-model to repair.')
    return manifest


def install_tag_model():
    try:
        current = installed_tag_model()
    except (ValueError, OSError, KeyError):
        current = None
    if current:
        return current
    MODEL_ROOT.mkdir(parents=True, exist_ok=True)
    metadata = {}
    for name, url in ASSETS.items():
        path = MODEL_ROOT/name
        # Existing model bytes are accepted only against the published MD5.
        reuse = name == 'checkpoint.pth' and path.exists() and hashlib.md5(path.read_bytes()).hexdigest() == 'e25e26b84585b14c7754c91e48efc9be'
        if not reuse:
            limit = 32*1024**2 if name == 'checkpoint.pth' else 2*1024**2
            with urllib.request.urlopen(url, timeout=60) as response:
                data = response.read(limit+1)
            if len(data) > limit:
                raise ValueError('Sound-model asset exceeds download budget.')
            if name == 'checkpoint.pth' and hashlib.md5(data).hexdigest() != 'e25e26b84585b14c7754c91e48efc9be':
                raise ValueError('Published sound checkpoint checksum mismatch.')
            with tempfile.NamedTemporaryFile(dir=MODEL_ROOT, delete=False) as temporary:
                temporary.write(data)
            Path(temporary.name).replace(path)
        metadata[name] = {'url': url, 'sha256': file_hash(path), 'bytes': path.stat().st_size}
    manifest = {'name': 'PANNs Cnn6 AudioSet', 'assets': metadata, 'classes': 527,
                'training': 'AudioSet, per publisher; local corpus overlap not yet audited.',
                'checkpoint_publisher_md5': 'e25e26b84585b14c7754c91e48efc9be',
                'coverage': 'Clip-level sound scores; no local per-class accuracy or calibration established.',
                'sample_rate_hz': 32000, 'window_size': 1024, 'hop_size': 320, 'mel_bins': 64,
                'source': 'https://zenodo.org/records/3987831'}
    atomic_json(MODEL_ROOT/'manifest.json', manifest)
    return manifest


class Cnn6Inference:
    def __init__(self):
        self.manifest = installed_tag_model()
        if self.manifest is None:
            raise ValueError('Sound model missing. Run install-sound-model first.')
        import torch
        torch.set_num_threads(2)
        self.state = torch.load(MODEL_ROOT/'checkpoint.pth', map_location='cpu', weights_only=True)['model']
        with (MODEL_ROOT/'labels.csv').open(encoding='utf-8') as stream:
            self.labels = list(csv.DictReader(stream))
        if len(self.labels) != 527 or [int(r['index']) for r in self.labels] != list(range(527)):
            raise ValueError('Sound vocabulary is not aligned to the checkpoint.')
        self.ontology = {r['id']: r for r in json.loads((MODEL_ROOT/'ontology.json').read_text(encoding='utf-8'))}

    def descendants(self, root):
        pending, found = [root], set()
        while pending:
            node = pending.pop()
            if node in found:
                continue
            found.add(node)
            pending.extend(self.ontology.get(node, {}).get('child_ids', []))
        return found

    def __call__(self, waveform):
        import torch
        import torch.nn.functional as f
        s = self.state
        def bn(x, prefix):
            return f.batch_norm(x, s[prefix+'.running_mean'], s[prefix+'.running_var'],
                                s[prefix+'.weight'], s[prefix+'.bias'], training=False, eps=1e-5)
        with torch.inference_mode():
            x = torch.as_tensor(waveform, dtype=torch.float32).reshape(1, 1, -1)
            x = f.pad(x, (512,512), mode='reflect')
            real = f.conv1d(x, s['spectrogram_extractor.stft.conv_real.weight'], stride=320)
            imag = f.conv1d(x, s['spectrogram_extractor.stft.conv_imag.weight'], stride=320)
            power = (real.square()+imag.square()).transpose(1,2).unsqueeze(1)
            x = 10*torch.log10(torch.clamp(power@s['logmel_extractor.melW'], min=1e-10))
            x = bn(x.transpose(1,3), 'bn0').transpose(1,3)
            for index in range(1,5):
                prefix = f'conv_block{index}'
                x = f.conv2d(x, s[prefix+'.conv1.weight'], padding=2)
                x = f.avg_pool2d(f.relu(bn(x, prefix+'.bn1')), 2)
            x = x.mean(dim=3)
            x = x.amax(dim=2)+x.mean(dim=2)
            x = f.relu(f.linear(x, s['fc1.weight'], s['fc1.bias']))
            return torch.sigmoid(f.linear(x, s['fc_audioset.weight'], s['fc_audioset.bias']))[0].numpy()
