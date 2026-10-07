"""Pinned small Whisper conversion for bounded CPU INT8 comparison."""
from pathlib import Path
import json
import tempfile
import urllib.request
from .audio import ROOT
from .cache import atomic_json,file_hash

MODEL_ROOT=ROOT/'models'/'whisper-small-int8'
REVISION='536b0662742c02347bc0e980a01041f333bce120'
MODEL_HASH='3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671'
FILES={'config.json':2370,'model.bin':483546902,'tokenizer.json':2203239,'vocabulary.txt':459861}


def installed_fast_model():
    path=MODEL_ROOT/'manifest.json'
    if not path.exists():
        return None
    data=json.loads(path.read_text(encoding='utf-8'))
    for name in FILES:
        if not (MODEL_ROOT/name).exists() or file_hash(MODEL_ROOT/name)!=data['assets'][name]['sha256']:
            raise ValueError('Small Whisper asset integrity failed; reinstall the model.')
    if data['assets']['model.bin']['sha256']!=MODEL_HASH:
        raise ValueError('Small Whisper identity differs from the pinned publisher checkpoint.')
    return data


def install_fast_model():
    try:
        current=installed_fast_model()
    except (ValueError,OSError,KeyError):
        current=None
    if current:
        return current
    MODEL_ROOT.mkdir(parents=True,exist_ok=True)
    assets={}
    for name,size in FILES.items():
        temporary=None
        try:
            url=f'https://huggingface.co/Systran/faster-whisper-small/resolve/{REVISION}/{name}'
            with tempfile.NamedTemporaryFile(dir=MODEL_ROOT,delete=False) as stream:
                temporary=Path(stream.name)
                count=0
                with urllib.request.urlopen(url,timeout=60) as response:
                    for block in iter(lambda:response.read(1024**2),b''):
                        count+=len(block)
                        if count>size:
                            raise ValueError('Model asset exceeds its pinned byte count.')
                        stream.write(block)
            if count!=size:
                raise ValueError('Incomplete model download.')
            digest=file_hash(temporary)
            if name=='model.bin' and digest!=MODEL_HASH:
                raise ValueError('Publisher model checksum mismatch.')
            temporary.replace(MODEL_ROOT/name)
            assets[name]={'sha256':digest,'bytes':count,'url':url}
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()
    from whisper.tokenizer import LANGUAGES
    result={'name':'Whisper small via CTranslate2 INT8 CPU','assets':assets,'sha256':MODEL_HASH,
            'revision':REVISION,'license':'MIT per model card','language_vocabulary':dict(list(LANGUAGES.items())[:99]),
            'source':'https://huggingface.co/Systran/faster-whisper-small','compute_type':'int8',
            'coverage':'Development comparison; local singing/language-wide quality unverified.'}
    atomic_json(MODEL_ROOT/'manifest.json',result)
    return result


def load_fast_model():
    manifest=installed_fast_model()
    if manifest is None:
        raise ValueError('Install small-int8 lyric model first.')
    from faster_whisper import WhisperModel
    model=WhisperModel(str(MODEL_ROOT),device='cpu',compute_type='int8',cpu_threads=2,num_workers=1,local_files_only=True)
    return model,manifest
