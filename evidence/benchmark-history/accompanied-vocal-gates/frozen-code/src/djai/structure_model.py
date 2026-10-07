"""Explicitly installed, publisher-verified single-fold structure checkpoint."""
from .audio import ROOT
from .cache import atomic_json, file_hash
import requests
import json
import hashlib

ENSEMBLE_DIRECTORY=ROOT/'models'/'allinone-ensemble'
REVISION='379e5fd010b3fdd0ee8381ff8cbcfa51d70b5c19'


def installed_structure_ensemble():
    path=ENSEMBLE_DIRECTORY/'manifest.json'
    if not path.exists():
        return None
    record=json.loads(path.read_text(encoding='utf-8'))
    if len(record['checkpoints'])!=8:
        raise ValueError('Incomplete structure ensemble.')
    canonical_digest=hashlib.sha256(json.dumps(record['checkpoints'],sort_keys=True).encode()).hexdigest()
    if record.get('sha256') != canonical_digest or record.get('revision') != REVISION:
        raise ValueError('Structure ensemble manifest integrity failed.')
    if len({r['name'] for r in record['checkpoints']}) != 8:
        raise ValueError('Duplicate ensemble checkpoint.')
    for item in record['checkpoints']:
        name=item['name']
        if '/' in name or '\\' in name or not name.startswith('harmonix-fold'):
            raise ValueError('Invalid ensemble filename.')
        checkpoint=ENSEMBLE_DIRECTORY/name
        if not checkpoint.exists() or checkpoint.stat().st_size!=item['bytes'] or file_hash(checkpoint)!=item['sha256']:
            raise ValueError('Ensemble checkpoint integrity failed.')
    return record


def install_structure_ensemble():
    existing=installed_structure_ensemble()
    if existing:
        return existing
    response=requests.get(f'https://huggingface.co/api/models/taejunkim/allinone/tree/{REVISION}?recursive=true',timeout=30)
    response.raise_for_status()
    entries=sorted([r for r in response.json() if r['path'].startswith('harmonix-fold') and r['path'].endswith('.pth')],key=lambda r:r['path'])
    if len(entries)!=8 or sum(r['size'] for r in entries)>12*1024**2:
        raise ValueError('Unexpected publisher ensemble inventory.')
    ENSEMBLE_DIRECTORY.mkdir(parents=True,exist_ok=True)
    checkpoints=[]
    for entry in entries:
        name=entry['path']
        if '/' in name or '\\' in name:
            raise ValueError('Unexpected checkpoint path.')
        target=ENSEMBLE_DIRECTORY/name
        sha=entry['lfs']['oid']
        url=f'https://huggingface.co/taejunkim/allinone/resolve/{REVISION}/{name}'
        if not target.exists() or file_hash(target)!=sha:
            temporary=target.with_suffix('.part')
            try:
                with requests.get(url,stream=True,timeout=60) as stream, temporary.open('wb') as output:
                    stream.raise_for_status()
                    count=0
                    for block in stream.iter_content(65536):
                        count+=len(block)
                        if count>entry['size']:
                            raise ValueError('Checkpoint exceeds publisher size.')
                        output.write(block)
                if count!=entry['size'] or file_hash(temporary)!=sha:
                    raise ValueError('Ensemble digest mismatch.')
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)
        checkpoints.append({'name':name,'bytes':entry['size'],'sha256':sha,'url':url})
    digest=hashlib.sha256(json.dumps(checkpoints,sort_keys=True).encode()).hexdigest()
    record={'model':'All-In-One Harmonix eight-fold ensemble','sha256':digest,
            'hash_kind':'SHA256 of canonical checkpoint inventory','checkpoints':checkpoints,
            'revision':REVISION,'license':'MIT per publisher model card','combination':'Arithmetic mean of logits before sigmoid/softmax.'}
    atomic_json(ENSEMBLE_DIRECTORY/'manifest.json',record)
    return record

DIRECTORY = ROOT/'models'/'allinone-fold0'
FILENAME = 'harmonix-fold0-0vra4ys2.pth'
SHA256 = '0db596dfb0995f41d62f6267d76a9d54c046f1649bd35e1dbeca0c5f9a7b8acd'
SIZE = 1400571


def installed_structure_model():
    import json
    path, manifest = DIRECTORY/FILENAME, DIRECTORY/'manifest.json'
    if not path.is_file() or not manifest.is_file():
        return None
    if path.stat().st_size != SIZE or file_hash(path) != SHA256:
        raise ValueError('Structure checkpoint integrity check failed.')
    record=json.loads(manifest.read_text(encoding='utf-8'))
    if record.get('sha256') != SHA256 or record.get('bytes') != SIZE:
        raise ValueError('Structure manifest identity mismatch.')
    return record


def install_structure_model():
    existing = installed_structure_model()
    if existing:
        return existing
    DIRECTORY.mkdir(parents=True,exist_ok=True)
    metadata = requests.get('https://huggingface.co/api/models/taejunkim/allinone',timeout=30)
    metadata.raise_for_status()
    revision = metadata.json()['sha']
    url = f'https://huggingface.co/taejunkim/allinone/resolve/{revision}/{FILENAME}'
    response = requests.get(url,timeout=60,stream=True)
    response.raise_for_status()
    temporary = DIRECTORY/(FILENAME+'.part')
    try:
        count = 0
        with temporary.open('wb') as out:
            for block in response.iter_content(65536):
                count += len(block)
                if count > SIZE:
                    raise ValueError('Structure checkpoint exceeds publisher size.')
                out.write(block)
        if count != SIZE or file_hash(temporary) != SHA256:
            raise ValueError('Structure checkpoint does not match publisher digest.')
        temporary.replace(DIRECTORY/FILENAME)
    finally:
        temporary.unlink(missing_ok=True)
        response.close()
    manifest = {'model': 'All-In-One harmonix-fold0', 'sha256': SHA256,'bytes': SIZE,
                'url': url,'revision': revision,'license': 'MIT per publisher model card',
                'runtime': 'all-in-one-infer 3.1.0 / pure PyTorch attention',
                'preprocessing_note': 'DJAI uses HDemucs stems; upstream used HTDemucs. Accuracy impact unverified.'}
    atomic_json(DIRECTORY/'manifest.json',manifest)
    return manifest


def load_structure_model(ensemble=False):
    manifest = installed_structure_ensemble() if ensemble else installed_structure_model()
    if manifest is None:
        raise ValueError('Run install-structure-model before inference.')
    import torch
    from omegaconf import OmegaConf
    from allin1_infer.models.allinone import AllInOne
    torch.set_num_threads(2)
    paths=[ENSEMBLE_DIRECTORY/r['name'] for r in manifest['checkpoints']] if ensemble else [DIRECTORY/FILENAME]
    models=[]
    for path in paths:
        checkpoint = torch.load(path,map_location='cpu',weights_only=True)
        config = OmegaConf.create(checkpoint['config'])
        model = AllInOne(config)
        model.load_state_dict(checkpoint['state_dict'])
        model.eval()
        models.append(model)
    if not ensemble:
        return models[0],manifest
    class SequentialEnsemble:
        cfg=models[0].cfg
        def __call__(self,inputs):
            from types import SimpleNamespace
            functions=sections=None
            for model in models:
                result=model(inputs)
                functions=result.logits_function if functions is None else functions+result.logits_function
                sections=result.logits_section if sections is None else sections+result.logits_section
            return SimpleNamespace(logits_function=functions/len(models),logits_section=sections/len(models))
    return SequentialEnsemble(),manifest
