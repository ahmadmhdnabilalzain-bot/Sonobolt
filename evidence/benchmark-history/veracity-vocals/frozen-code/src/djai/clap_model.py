"""Pinned CLAP acquisition and offline integrity checks; no inference/import of ML runtime."""
import hashlib,json,shutil,tempfile,time,urllib.request
from pathlib import Path
from .audio import ROOT
from .cache import atomic_json

MODEL_ROOT=ROOT/'models/clap-htsat-unfused'
REPOSITORY='laion/clap-htsat-unfused'
REVISION='8fa0f1c6d0433df6e97c127f64b2a1d6c0dcda8a'
BASE=f'https://huggingface.co/{REPOSITORY}/resolve/{REVISION}/'
# Git blob SHA1 for ordinary files; publisher LFS SHA256 for the checkpoint.
ASSETS={
 'README.md':(4454,'b866f5bee496710d19b98792fc0f68481b181f2a','git'),
 'config.json':(5390,'70624c940dc3d35b36bc9de57ee5a958c86e032a','git'),
 'merges.txt':(456356,'6636bda4a1fd7a63653dffb22683b8162c8de956','git'),
 'preprocessor_config.json':(541,'e8636819eeb1b19f1e5b6f572eca1a101144062e','git'),
 'pytorch_model.bin':(614525833,'1cd3c601bc4afe0fa87be3de4c13dd2cfadd249fac1e29acf74a9b296c3219bb','lfs'),
 'special_tokens_map.json':(280,'d5698132694f4f1bcff08fa7d937b1701812598e','git'),
 'tokenizer.json':(2108746,'99f518e1ee65361b4d772c6f805508dbf30cfd8b','git'),
 'tokenizer_config.json':(384,'058e2e071e2a76af9dc9a10940053477ce8329d3','git'),
 'vocab.json':(798293,'4ebe4bb3f3114daf2e4cc349f24873a1175a35d7','git')}
BLOCK=1024*1024
DEADLINE_SECONDS=1200

def _inventory():
    if not MODEL_ROOT.exists():return
    if MODEL_ROOT.is_symlink() or not MODEL_ROOT.is_dir():raise ValueError('CLAP model root must be a regular directory')
    for path in MODEL_ROOT.iterdir():
        if path.name not in set(ASSETS)|{'manifest.json'} or path.is_symlink() or not path.is_file():raise ValueError('Unexpected CLAP asset/path: '+path.name)

def _verify(path,name):
    size,publisher,kind=ASSETS[name]
    if path.is_symlink() or not path.is_file() or path.stat().st_size!=size:raise ValueError('CLAP asset length/path mismatch: '+name)
    sha=hashlib.sha256();git=hashlib.sha1(f'blob {size}\0'.encode())
    with path.open('rb') as stream:
        while block:=stream.read(BLOCK):sha.update(block);git.update(block)
    local=sha.hexdigest()
    if (git.hexdigest() if kind=='git' else local)!=publisher:raise ValueError('CLAP publisher digest mismatch: '+name)
    return {'bytes':size,'sha256':local,'publisher_identity':publisher,'publisher_identity_kind':kind,'url':BASE+name}

def _semantics(folder):
    if 'license: apache-2.0' not in (folder/'README.md').read_text(encoding='utf-8').split('---',2)[1]:raise ValueError('Pinned model-card license declaration missing')
    config=json.loads((folder/'config.json').read_text(encoding='utf-8'))
    prep=json.loads((folder/'preprocessor_config.json').read_text(encoding='utf-8'))
    if config.get('model_type')!='clap' or config.get('architectures')!=['ClapModel'] or prep.get('sampling_rate')!=48000 or prep.get('max_length_s')!=10:raise ValueError('Unexpected CLAP model/preprocessor configuration')

def installed_clap_model():
    """Return verified manifest or None; offline and never downloads/repairs."""
    _inventory();path=MODEL_ROOT/'manifest.json'
    if not path.exists():
        # Existing partial assets must not be silently treated as valid if changed.
        for name in ASSETS:
            if (MODEL_ROOT/name).exists():_verify(MODEL_ROOT/name,name)
        return None
    manifest=json.loads(path.read_text(encoding='utf-8'))
    if manifest.get('repository')!=REPOSITORY or manifest.get('revision')!=REVISION or set(manifest.get('assets',{}))!=set(ASSETS):raise ValueError('CLAP manifest identity mismatch')
    for name in ASSETS:
        if _verify(MODEL_ROOT/name,name)!=manifest['assets'][name]:raise ValueError('CLAP local manifest digest mismatch: '+name)
    _semantics(MODEL_ROOT)
    return manifest

def _download(name,path,started):
    size=ASSETS[name][0];count=0
    if time.monotonic()-started>=DEADLINE_SECONDS:raise TimeoutError('CLAP installation exceeded1200-second deadline')
    with urllib.request.urlopen(BASE+name,timeout=min(30,DEADLINE_SECONDS-(time.monotonic()-started))) as response,path.open('xb') as output:
        length=response.headers.get('Content-Length')
        if length is not None and int(length)!=size:raise ValueError('Unexpected CLAP response size: '+name)
        while True:
            if time.monotonic()-started>=DEADLINE_SECONDS:raise TimeoutError('CLAP installation exceeded1200-second deadline')
            block=response.read(min(BLOCK,size-count+1))
            if not block:break
            count+=len(block)
            if count>size:raise ValueError('Oversized CLAP asset: '+name)
            output.write(block)
    if time.monotonic()-started>=DEADLINE_SECONDS:raise TimeoutError('CLAP installation exceeded1200-second deadline')
    return _verify(path,name)

def install_clap_model():
    """Explicit network operation. Caller must authorize614MB download separately."""
    existing=installed_clap_model()
    if existing is not None:return existing
    MODEL_ROOT.parent.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(MODEL_ROOT.parent).free<1024**3:raise ValueError('Reserve at least1GiB free disk before CLAP installation')
    started=time.monotonic()
    # Staging outside model root; failed downloads cannot overwrite valid assets.
    with tempfile.TemporaryDirectory(prefix='clap-staging-',dir=MODEL_ROOT.parent) as temporary:
        staged=Path(temporary);assets={}
        for name in ASSETS:
            existing_path=MODEL_ROOT/name
            if existing_path.exists():
                assets[name]=_verify(existing_path,name)
                # Small config copies permit validation before publication. No checkpoint copy.
                if name!='pytorch_model.bin':shutil.copyfile(existing_path,staged/name)
            else:assets[name]=_download(name,staged/name,started)
        _semantics(staged)
        if time.monotonic()-started>=DEADLINE_SECONDS:raise TimeoutError('CLAP installation deadline exceeded')
        MODEL_ROOT.mkdir(exist_ok=True);_inventory()
        for name in ASSETS:
            destination=MODEL_ROOT/name
            if destination.exists():_verify(destination,name);continue
            # Exclusive hard-link publication on same filesystem; never overwrites.
            destination.hardlink_to(staged/name)
        manifest={'repository':REPOSITORY,'revision':REVISION,'assets':assets,
            'license':'Apache-2.0 declaration in pinned model card; this is not a license for training-corpus audio.',
            'source':f'https://huggingface.co/{REPOSITORY}/tree/{REVISION}',
            'tree_api':f'https://huggingface.co/api/models/{REPOSITORY}/tree/{REVISION}',
            'checkpoint_format':'PyTorch bin; future loader must use restricted weights_only CPU deserialization, no unrestricted pickle fallback.',
            'limitations':['No target-instrument accuracy established.','Local inference must explicitly require installed assets and local_files_only; this module never runs inference.','Model/dependency runtime and3GiB memory viability remain to be measured.']}
        atomic_json(MODEL_ROOT/'manifest.json',manifest)
    return installed_clap_model()
