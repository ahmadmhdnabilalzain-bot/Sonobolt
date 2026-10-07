"""Freeze and run one known-development audio resource probe, not an accuracy test."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import uuid
import sys

from djai.audio import ROOT,probe,executable
from djai.cache import atomic_json,file_hash
from djai.turbo_int8_model import installed_turbo_int8_model as installed_turbo_model,MODEL_ROOT

OUT=ROOT/'benchmarks'/'turbo-int8-resource-probe'
PROTOCOL=OUT/'protocol.json'
SOURCE=ROOT/'benchmarks/pjs-pilot/original/PJS_corpus_ver1.1/pjs085/pjs085_song.wav'
MODULES=('turbo_probe_worker.py','turbo_lyric_model.py','turbo_int8_model.py','lyrics_worker.py','audio.py','jobs.py','cache.py')
PACKAGES=('faster-whisper','ctranslate2','numpy','soundfile','tokenizers','huggingface-hub')


def identities():
    return {'code':{name:file_hash(ROOT/'src/djai'/name) for name in MODULES},
            'driver_sha256':file_hash(Path(__file__)),
            'python_version':sys.version,
            'decoder_sha256':{name:file_hash(Path(executable(name))) for name in ('ffmpeg','ffprobe')},
            'packages':{name:importlib.metadata.version(name) for name in PACKAGES},
            'manifest_sha256':file_hash(MODEL_ROOT/'manifest.json'),
            'source_sha256':file_hash(SOURCE)}


def freeze():
    if PROTOCOL.exists():raise FileExistsError('Preserve the existing pre-execution protocol.')
    model=installed_turbo_model()
    if model is None:raise ValueError('Install and verify the pinned local assets first.')
    metadata=probe(SOURCE)
    if not 0<metadata['duration_seconds']<=30:raise ValueError('Probe source must fit one30second window.')
    protocol={'purpose':'Same known-development singing input with explicitly prequantized weights for local CPU resource feasibility; not independent accuracy.',
              'source':str(SOURCE),'source_metadata':metadata,'model':model,'identities':identities(),
              'worker':'djai.turbo_probe_worker','result_name':'turbo-probe.json',
              'parameters':{'checkpoint_profile':'prequantized-int8'},'limits':{'timeout_seconds':600,'memory_mib':3072,'available_memory_floor_mib':256},
              'policy':{'automatic_language':True,'reference_prompt':None,'outer_vocal_and_silence_gates':'bypassed_resource_probe_only'},
              'limitations':['This song was previously examined; do not call its output held-out accuracy.',
                             'A successful short invocation does not establish20minute or all-language resource fit.',
                             'Memory is the existing process-tree sampled RSS, not a hard operating-system allocation cap.']}
    OUT.mkdir(parents=True,exist_ok=True)
    atomic_json(PROTOCOL,protocol)
    return protocol


def check(protocol):
    if identities()!=protocol['identities']:raise ValueError('Frozen code/environment/model/source identity changed.')
    if installed_turbo_model()!=protocol['model']:raise ValueError('Installed model differs from frozen verification.')
    if json.loads(PROTOCOL.read_text(encoding='utf-8'))!=protocol:raise ValueError('Protocol changed.')


def run(protocol):
    from djai.jobs import run_worker
    check(protocol)
    destination=OUT/('evaluation-'+uuid.uuid4().hex)
    destination.mkdir()
    result={'status':'running','protocol_sha256':file_hash(PROTOCOL)}
    atomic_json(destination/'results.json',result)
    try:
        output=run_worker(SOURCE,destination,module=protocol['worker'],result_name=protocol['result_name'],
                          parameters=protocol['parameters'],timeout_seconds=600,memory_mib=3072)
        result.update(status='complete',result_path=output['result_path'],
                      result_sha256=file_hash(Path(output['result_path'])),resources=output['resources'])
    except Exception as error:
        result.update(status='failed',error=f'{type(error).__name__}: {error}')
    status_files=list(destination.glob('job-*/job-status.json'))
    if len(status_files)>1:raise ValueError('Resource probe unexpectedly created multiple worker jobs.')
    result['worker_status_records']=[{'path':str(path),'sha256':file_hash(path),
        'record':json.loads(path.read_text(encoding='utf-8'))} for path in status_files]
    check(protocol)
    if result['status']=='complete' and file_hash(Path(result['result_path']))!=result['result_sha256']:
        raise ValueError('Probe output changed before final publication.')
    result['final_freeze_verified']=True
    atomic_json(destination/'results.json',result)
    print(destination/'results.json')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--freeze',action='store_true');group.add_argument('--run',action='store_true')
    args=parser.parse_args()
    if args.freeze:freeze();print(PROTOCOL)
    else:
        protocol=json.loads(PROTOCOL.read_text(encoding='utf-8'))
        if args.run:raise SystemExit(0 if run(protocol)['status']=='complete' else 2)
        check(protocol);print('Frozen resource protocol verified.')
