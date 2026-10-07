"""Optional PANNs Cnn14 eval adapter; no implicit acquisition.

Architecture attribution: Qiuqiang Kong, audioset_tagging_cnn commit
 d2f4b8c18eab44737fcc0de1248ae21eb43f6aa4, LICENSE.MIT.
Checkpoint separately published under CC-BY-4.0 on Zenodo 3987831.
"""
import csv
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import time
import urllib.request
from .audio import ROOT
from .cache import atomic_json, file_hash
from .tag_model import Cnn6Inference

MODEL_ROOT = ROOT/'models'/'panns-cnn14'
BYTES = 327428481
MD5 = '541141fa2ee191a88f24a3219fff024e'
URL = 'https://zenodo.org/api/records/3987831/files/Cnn14_mAP=0.431.pth/content'
ASSETS = ('checkpoint.pth', 'labels.csv', 'ontology.json', 'LICENSE.MIT')
COMMIT = 'd2f4b8c18eab44737fcc0de1248ae21eb43f6aa4'


def installed_tag_model_cnn14():
    path = MODEL_ROOT/'manifest.json'
    if not path.exists():
        return None
    manifest = json.loads(path.read_text(encoding='utf-8'))
    if manifest.get('checkpoint_publisher_md5') != MD5 or manifest.get('classes') != 527:
        raise ValueError('Invalid Cnn14 manifest.')
    for name in ASSETS:
        asset = MODEL_ROOT/name
        if not asset.is_file() or asset.stat().st_size != manifest['assets'][name]['bytes'] or file_hash(asset) != manifest['assets'][name]['sha256']:
            raise ValueError('Cnn14 asset integrity failed.')
    if (MODEL_ROOT/'checkpoint.pth').stat().st_size != BYTES:
        raise ValueError('Cnn14 checkpoint size mismatch.')
    return manifest


def install_tag_model_cnn14():
    current = installed_tag_model_cnn14()
    if current:
        return current
    from . import tag_model
    prior = tag_model.installed_tag_model()
    if prior is None:
        raise ValueError('Install verified Cnn6 vocabulary assets before Cnn14 setup.')
    with (tag_model.MODEL_ROOT/'labels.csv').open(encoding='utf-8') as stream:
        labels = list(csv.DictReader(stream))
    if len(labels) != 527 or [int(r['index']) for r in labels] != list(range(527)):
        raise ValueError('Invalid AudioSet class order.')
    MODEL_ROOT.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(MODEL_ROOT).free < 700*1024**2:
        raise ValueError('Reserve 700 MiB free disk space for Cnn14 setup.')
    started = time.monotonic()
    with tempfile.TemporaryDirectory(dir=MODEL_ROOT, prefix='staging-') as scratch:
        staged = Path(scratch)
        digest = hashlib.md5()
        count = 0
        with urllib.request.urlopen(URL, timeout=30) as response, (staged/'checkpoint.pth').open('xb') as output:
            while True:
                if time.monotonic()-started > 600:
                    raise TimeoutError('Cnn14 acquisition exceeded 600 seconds.')
                block = response.read(1024*1024)
                if not block:
                    break
                count += len(block)
                if count > BYTES:
                    raise ValueError('Cnn14 checkpoint exceeds expected byte budget.')
                digest.update(block)
                output.write(block)
        if count != BYTES or digest.hexdigest() != MD5:
            raise ValueError('Cnn14 publisher checkpoint checksum/size mismatch.')
        for name in ('labels.csv', 'ontology.json'):
            shutil.copyfile(tag_model.MODEL_ROOT/name, staged/name)
            if file_hash(staged/name) != prior['assets'][name]['sha256']:
                raise ValueError('Vocabulary changed during acquisition.')
        license_url = 'https://raw.githubusercontent.com/qiuqiangkong/audioset_tagging_cnn/'+COMMIT+'/LICENSE.MIT'
        with urllib.request.urlopen(license_url, timeout=30) as response:
            license_data=response.read(20001)
        if len(license_data)>20000 or b'The MIT License' not in license_data:
            raise ValueError('Invalid pinned code license notice.')
        (staged/'LICENSE.MIT').write_bytes(license_data)
        assets = {name: {'bytes': (staged/name).stat().st_size, 'sha256': file_hash(staged/name),
                         'url': URL if name=='checkpoint.pth' else license_url if name=='LICENSE.MIT' else prior['assets'][name]['url']} for name in ASSETS}
        manifest = {'name': 'PANNs Cnn14 AudioSet', 'classes': 527, 'assets': assets,
            'checkpoint_publisher_md5': MD5, 'checkpoint_license': 'CC-BY-4.0', 'code_license': 'MIT',
            'code_attribution': 'Copyright (c) 2018-2020 Qiuqiang Kong', 'upstream_commit': COMMIT,
            'license_source': 'https://zenodo.org/api/records/3987831',
            'code_license_source': 'https://github.com/qiuqiangkong/audioset_tagging_cnn/blob/'+COMMIT+'/LICENSE.MIT',
            'source': 'https://zenodo.org/records/3987831', 'training': 'AudioSet; VocalSet overlap unknown.',
            'sample_rate_hz':32000,'window_size':1024,'hop_size':320,'mel_bins':64,'fmin':50,'fmax':14000,
            'coverage':'Uncalibrated clip tags; published overall mAP does not establish local vocal recognition.'}
        for name in ASSETS:
            (staged/name).replace(MODEL_ROOT/name)
        atomic_json(MODEL_ROOT/'manifest.json', manifest)
    return installed_tag_model_cnn14()


def validate_state(state):
    expected = {'spectrogram_extractor.stft.conv_real.weight': (513,1,1024),
                'spectrogram_extractor.stft.conv_imag.weight': (513,1,1024),
                'logmel_extractor.melW': (513,64), 'fc1.weight': (2048,2048), 'fc1.bias': (2048,),
                'fc_audioset.weight': (527,2048), 'fc_audioset.bias': (527,)}
    def batch(prefix,width):
        for key in ('weight','bias','running_mean','running_var'):
            expected[prefix+'.'+key] = (width,)
    batch('bn0',64)
    prior = 1
    for i,width in enumerate((64,128,256,512,1024,2048),1):
        prefix = f'conv_block{i}'
        expected[prefix+'.conv1.weight'] = (width,prior,3,3)
        expected[prefix+'.conv2.weight'] = (width,width,3,3)
        batch(prefix+'.bn1',width); batch(prefix+'.bn2',width)
        prior = width
    for key,shape in expected.items():
        if key not in state or tuple(state[key].shape) != shape:
            raise ValueError('Cnn14 checkpoint layout mismatch: '+key)
    return expected


def conv_block(x,state,prefix,pool):
    import torch.nn.functional as f
    for index in (1,2):
        x = f.conv2d(x,state[f'{prefix}.conv{index}.weight'],padding=1)
        key=f'{prefix}.bn{index}'
        x=f.relu(f.batch_norm(x,state[key+'.running_mean'],state[key+'.running_var'],
            state[key+'.weight'],state[key+'.bias'],training=False,eps=1e-5))
    return f.avg_pool2d(x,pool)


class Cnn14Inference(Cnn6Inference):
    def __init__(self):
        self.manifest=installed_tag_model_cnn14()
        if self.manifest is None:
            raise ValueError('Cnn14 missing; install it explicitly.')
        import torch
        torch.set_num_threads(2)
        self.state=torch.load(MODEL_ROOT/'checkpoint.pth',map_location='cpu',weights_only=True)['model']
        validate_state(self.state)
        with (MODEL_ROOT/'labels.csv').open(encoding='utf-8') as stream:
            self.labels=list(csv.DictReader(stream))
        if len(self.labels)!=527 or [int(r['index']) for r in self.labels]!=list(range(527)):
            raise ValueError('Cnn14 vocabulary order mismatch.')
        self.ontology={r['id']:r for r in json.loads((MODEL_ROOT/'ontology.json').read_text(encoding='utf-8'))}

    def __call__(self,waveform):
        import torch
        import torch.nn.functional as f
        s=self.state
        x=torch.as_tensor(waveform,dtype=torch.float32)
        if x.ndim!=1 or not 32000<=x.numel()<=32000*10 or not torch.isfinite(x).all():
            raise ValueError('Cnn14 expects finite mono audio between one and ten seconds.')
        with torch.inference_mode():
            x=f.pad(x.reshape(1,1,-1),(512,512),mode='reflect')
            real=f.conv1d(x,s['spectrogram_extractor.stft.conv_real.weight'],stride=320)
            imag=f.conv1d(x,s['spectrogram_extractor.stft.conv_imag.weight'],stride=320)
            power=(real.square()+imag.square()).transpose(1,2).unsqueeze(1)
            x=10*torch.log10(torch.clamp(power@s['logmel_extractor.melW'],min=1e-10))
            x=x.transpose(1,3)
            x=f.batch_norm(x,s['bn0.running_mean'],s['bn0.running_var'],s['bn0.weight'],s['bn0.bias'],training=False,eps=1e-5).transpose(1,3)
            for i in range(1,7):
                x=conv_block(x,s,f'conv_block{i}',2 if i<6 else 1)
            x=x.mean(dim=3);x=x.amax(dim=2)+x.mean(dim=2)
            x=f.relu(f.linear(x,s['fc1.weight'],s['fc1.bias']))
            result=torch.sigmoid(f.linear(x,s['fc_audioset.weight'],s['fc_audioset.bias']))[0]
            if not torch.isfinite(result).all():
                raise ValueError('Nonfinite Cnn14 scores.')
            return result.numpy()
