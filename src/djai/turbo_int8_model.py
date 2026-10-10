"""Pinned prequantized Turbo acquisition and offline integrity checks; no inference/import of ML runtime."""
import hashlib,json,shutil,tempfile,time,urllib.request
from pathlib import Path
from .audio import ROOT
from .cache import atomic_json

MODEL_ROOT=ROOT/'models/whisper-large-v3-turbo-int8'
REPOSITORY='Kernicterus/whisper-large-v3-turbo-ct2-int8'
REVISION='13adbbd86e0ad62c910282db9cfbc49c1378239d'
BASE=f'https://huggingface.co/{REPOSITORY}/resolve/{REVISION}/'
# Git blob SHA1 for ordinary files; publisher LFS SHA256 for the checkpoint.
ASSETS={
 'README.md':(3462,'0d84947aa7907ab26f963135da0cd739d1ca8cf8','git'),
 'config.json':(2263,'0351d1d6870005e865747b781b5d7c23ea0459cd','git'),
 'preprocessor_config.json':(340,'931c77a740890c46365c7ae0c9d350ba3cca908f','git'),
 'tokenizer.json':(2710337,'17456db595adc78a973f97d69d8cb50bc87c0b1c','git'),
 'vocabulary.json':(1068114,'0adcd01e7c237205d593b707e66dd5d7bc785d2d','git'),
 'model.bin':(814054531,'7482f978f9493b93b3d0bf68a148a1a62ca02547e8ee981358ff8ef2de8a9418','lfs')}
BLOCK=1024*1024
DEADLINE_SECONDS=1800

def _inventory():
    if not MODEL_ROOT.exists():return
    if MODEL_ROOT.is_symlink() or not MODEL_ROOT.is_dir():raise ValueError('Turbo model root must be a regular directory')
    for path in MODEL_ROOT.iterdir():
        if path.name not in set(ASSETS)|{'manifest.json'} or path.is_symlink() or not path.is_file():raise ValueError('Unexpected Turbo asset/path: '+path.name)

def _verify(path,name):
    size,publisher,kind=ASSETS[name]
    if path.is_symlink() or not path.is_file() or path.stat().st_size!=size:raise ValueError('Turbo asset length/path mismatch: '+name)
    sha=hashlib.sha256();git=hashlib.sha1(f'blob {size}\0'.encode())
    with path.open('rb') as stream:
        while block:=stream.read(BLOCK):sha.update(block);git.update(block)
    local=sha.hexdigest()
    if (git.hexdigest() if kind=='git' else local)!=publisher:raise ValueError('Turbo publisher digest mismatch: '+name)
    return {'bytes':size,'sha256':local,'publisher_identity':publisher,'publisher_identity_kind':kind,'url':BASE+name}

def _semantics(folder):
    import re
    card=(folder/'README.md').read_text(encoding='utf-8')
    if 'license: mit' not in card.split('---',2)[1]:raise ValueError('Pinned MIT model-card declaration missing')
    config=json.loads((folder/'config.json').read_text(encoding='utf-8'))
    prep=json.loads((folder/'preprocessor_config.json').read_text(encoding='utf-8'))
    tokenizer=json.loads((folder/'tokenizer.json').read_text(encoding='utf-8'))
    vocabulary=json.loads((folder/'vocabulary.json').read_text(encoding='utf-8'))
    if prep.get('sampling_rate')!=16000 or prep.get('feature_size')!=128 or prep.get('hop_length')!=160 or prep.get('n_fft')!=400:raise ValueError('Unexpected Turbo frontend')
    tokens=dict(tokenizer['model']['vocab'])
    for token in tokenizer.get('added_tokens',[]):
        content=token['content'];index=token['id']
        if content in tokens and tokens[content]!=index:raise ValueError('Conflicting tokenizer index')
        tokens[content]=index
    ids=config.get('lang_ids',[])
    if not ids or len(set(ids))!=len(ids):raise ValueError('Invalid language IDs')
    by_id={value:key for key,value in tokens.items()}
    languages=[]
    for index in ids:
        token=by_id.get(index,'')
        match=re.fullmatch(r'<\|([a-z]{2,3})\|>',token)
        if not match or vocabulary[index]!=token:raise ValueError('Language vocabulary/tokenizer mismatch')
        languages.append(match.group(1))
    if not {'ar','ja'}.issubset(languages):raise ValueError('Required Arabic/Japanese language tokens absent')
    return {'frontend':prep,'language_codes':languages,'language_token_count':len(languages),'language_evidence':'Pinned config language IDs cross-checked against tokenizer and conversion vocabulary; not accuracy evidence.'}


def installed_turbo_int8_model():
    """Return verified manifest or None; offline and never downloads/repairs."""
    _inventory();path=MODEL_ROOT/'manifest.json'
    if not path.exists():
        # Existing partial assets must not be silently treated as valid if changed.
        for name in ASSETS:
            if (MODEL_ROOT/name).exists():_verify(MODEL_ROOT/name,name)
        return None
    manifest=json.loads(path.read_text(encoding='utf-8'))
    if manifest.get('repository')!=REPOSITORY or manifest.get('revision')!=REVISION or set(manifest.get('assets',{}))!=set(ASSETS):raise ValueError('Turbo manifest identity mismatch')
    for name in ASSETS:
        if _verify(MODEL_ROOT/name,name)!=manifest['assets'][name]:raise ValueError('Turbo local manifest digest mismatch: '+name)
    if manifest.get('semantics')!=_semantics(MODEL_ROOT):raise ValueError('Turbo manifest semantic mismatch')
    if manifest.get('license')!='MIT':raise ValueError('Turbo manifest license mismatch')
    return manifest

def _download(name,path,started):
    size=ASSETS[name][0];count=0
    if time.monotonic()-started>=DEADLINE_SECONDS:raise TimeoutError('Turbo installation exceeded1800-second deadline')
    with urllib.request.urlopen(BASE+name,timeout=min(30,DEADLINE_SECONDS-(time.monotonic()-started))) as response,path.open('xb') as output:
        length=response.headers.get('Content-Length')
        if length is not None and int(length)!=size:raise ValueError('Unexpected Turbo response size: '+name)
        while True:
            if time.monotonic()-started>=DEADLINE_SECONDS:raise TimeoutError('Turbo installation exceeded1800-second deadline')
            block=response.read(min(BLOCK,size-count+1))
            if not block:break
            count+=len(block)
            if count>size:raise ValueError('Oversized Turbo asset: '+name)
            output.write(block)
    if time.monotonic()-started>=DEADLINE_SECONDS:raise TimeoutError('Turbo installation exceeded1800-second deadline')
    return _verify(path,name)

def install_turbo_int8_model():
    """Explicit network operation. Caller must authorize817.84 MB download separately."""
    existing=installed_turbo_int8_model()
    if existing is not None:return existing
    MODEL_ROOT.parent.mkdir(parents=True,exist_ok=True)
    started=time.monotonic()
    # Staging outside model root; failed downloads cannot overwrite valid assets.
    with tempfile.TemporaryDirectory(prefix='turbo-int8-staging-',dir=MODEL_ROOT.parent) as temporary:
        staged=Path(temporary);assets={}
        for name in ASSETS:
            existing_path=MODEL_ROOT/name
            if existing_path.exists():
                assets[name]=_verify(existing_path,name)
                # Small config copies permit validation before publication. No checkpoint copy.
                if name!='model.bin':shutil.copyfile(existing_path,staged/name)
            else:
                if shutil.disk_usage(MODEL_ROOT.parent).free<4*1024**3:raise ValueError('Reserve at least4GiB free disk before Turbo installation')
                assets[name]=_download(name,staged/name,started)
        _semantics(staged)
        if time.monotonic()-started>=DEADLINE_SECONDS:raise TimeoutError('Turbo installation deadline exceeded')
        MODEL_ROOT.mkdir(exist_ok=True);_inventory()
        for name in ASSETS:
            destination=MODEL_ROOT/name
            if destination.exists():_verify(destination,name);continue
            # Exclusive hard-link publication on same filesystem; never overwrites.
            destination.hardlink_to(staged/name)
        manifest={'repository':REPOSITORY,'revision':REVISION,'assets':assets,
            'license':'MIT','semantics':_semantics(staged),
            'source':f'https://huggingface.co/{REPOSITORY}/tree/{REVISION}',
            'tree_api':f'https://huggingface.co/api/models/{REPOSITORY}/tree/{REVISION}',
            'checkpoint_format':'Publisher INT8 CTranslate2 conversion; load local CPU INT8 only.',
            'limitations':['No singing accuracy improvement established.','Local inference must explicitly require installed assets and local_files_only; this module never runs inference.','Model/dependency runtime and3GiB memory viability remain to be measured.']}
        with (MODEL_ROOT/'manifest.json').open('x',encoding='utf-8') as stream:
            json.dump(manifest,stream,indent=2,allow_nan=False)
    return installed_turbo_int8_model()


def load_turbo_int8_model():
    """Offline CPU INT8 loader. Caller must enforce process resource limits."""
    manifest=installed_turbo_int8_model()
    if manifest is None:raise FileNotFoundError('Turbo is not installed; use explicit installer first')
    from faster_whisper import WhisperModel
    model=WhisperModel(str(MODEL_ROOT),device='cpu',compute_type='int8',cpu_threads=2,num_workers=1,local_files_only=True)
    return model,manifest
