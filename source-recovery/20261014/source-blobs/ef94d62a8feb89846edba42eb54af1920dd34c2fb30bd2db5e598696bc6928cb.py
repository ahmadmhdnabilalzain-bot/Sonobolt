"""Metadata-only HDEMUCS admission composition; never imports a project/package.

Root/peer review fixes INPUTS before this script reads any checkpoint bytes.
Two full file/physical/membership passes surround exclusive JSON publication.
"""
import hashlib
import importlib.machinery
import importlib.metadata
import json
import os
from pathlib import Path
import stat
import sys
import time

ROOT = Path('/workspaces/djai-engine')
HERE = ROOT/'development/natural-voice-constructed-reference-candidate/composition/ready'
INPUTS = HERE/'INPUTS.json'
DESTINATION = ROOT/'.runtime/cloud-reports/natural-voice-constructed-runtime-admission.json'
STARTED = time.monotonic()
FILES = {}
SNAPSHOTS = {}


def tick():
    if time.monotonic()-STARTED >= 600:
        raise ValueError('Metadata composition exceeded its own bounded I/O time; no inference.')


def physical(path):
    row = path.lstat()
    if (not path.is_absolute() or path.resolve() != path or not stat.S_ISREG(row.st_mode)
            or row.st_nlink != 1 or not 0 <= row.st_size <= 2*1024**3):
        raise ValueError('Physical bounded single-link regular metadata/runtime leaf required: '+str(path))
    ancestors = []
    for parent in path.parents:
        item = parent.lstat()
        if parent.resolve() != parent or not stat.S_ISDIR(item.st_mode):
            raise ValueError('Original physical directory ancestor required.')
        ancestors.append((str(parent), item.st_dev, item.st_ino, item.st_mode))
    return (row.st_dev,row.st_ino,row.st_mode,row.st_nlink,row.st_size,
            row.st_mtime_ns,row.st_ctime_ns),tuple(ancestors)


def full_ref(path, expected=None):
    tick(); path=Path(path); before=physical(path); digest=hashlib.sha256(); count=0
    with path.open('rb') as stream:
        opened=os.fstat(stream.fileno())
        if (opened.st_dev,opened.st_ino,opened.st_mode,opened.st_nlink,opened.st_size,
                opened.st_mtime_ns,opened.st_ctime_ns) != before[0]:
            raise ValueError('Opened original file differs from its physical path.')
        while block:=stream.read(min(1024**2,before[0][4]-count+1)):
            tick();count+=len(block);digest.update(block)
            if count>before[0][4]:raise ValueError('Original file grew during proof.')
    ref={'path':str(path),'bytes':count,'sha256':digest.hexdigest()}
    if count!=before[0][4] or physical(path)!=before or expected is not None and ref!=expected:
        raise ValueError('Original expected bytes/physical identity changed: '+str(path))
    if SNAPSHOTS.setdefault(str(path),(ref,before))!=(ref,before):
        raise ValueError('Captured authority cannot be rebased.')
    return ref


def read(ref):
    if not 0<ref['bytes']<=16*1024**2:raise ValueError('Fixed metadata read cap exceeded.')
    full_ref(ref['path'],ref)
    with Path(ref['path']).open('rb') as stream:raw=stream.read(ref['bytes']+1)
    if len(raw)!=ref['bytes'] or hashlib.sha256(raw).hexdigest()!=ref['sha256']:
        raise ValueError('Original metadata changed during its bounded parse.')
    value=json.loads(raw,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
    full_ref(ref['path'],ref)
    return value


def put(ref):
    row={k:ref[k] for k in ('path','bytes','sha256')}
    if row['path'] in FILES and FILES[row['path']]!=row:
        raise ValueError('Two source observations disagree about one original leaf.')
    FILES[row['path']]=row


def membership(observation, members):
    if sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))!=members:
        raise ValueError('Original current114 source membership changed.')
    for name,row in observation['distribution_closure'].items():
        actual=importlib.metadata.distribution(name)
        observed=sorted((str(p),str(Path(actual.locate_file(p)).resolve()))
            for p in actual.files or () if not str(p).endswith(('.pyc','.pyo')) and '__pycache__' not in str(p))
        if (actual.version!=row['version'] or observed!=sorted((p['record_member'],p['resolved_path']) for p in row['members'])
                or any(p not in FILES for _,p in observed)):
            raise ValueError('Original distribution version/RECORD file membership differs: '+name)
    if len(observation['distribution_closure'])!=40 or len(observation['fingerprint_metadata'])!=18:
        raise ValueError('Expected existing40 distributions/eighteen fingerprint states.')
    for name,row in observation['fingerprint_metadata'].items():
        try:actual=importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            if row['status']!='missing':raise ValueError('Original metadata disappeared.')
            continue
        paths=[p for p in actual.files or () if str(p).endswith('.dist-info/METADATA')]
        if (row['status']!='present' or actual.version!=row['version'] or len(paths)!=1
                or str(Path(actual.locate_file(paths[0])).resolve())!=row['metadata_path']
                or row['metadata_path'] not in FILES):
            raise ValueError('Original fingerprint metadata/version changed: '+name)


def main():
    if sys.argv[1:]!=['--compose'] or not sys.dont_write_bytecode:
        raise ValueError('Fixed -I -B metadata composition command required.')
    own=full_ref(Path(__file__).resolve()); inputs_ref=full_ref(INPUTS); inputs=read(inputs_ref)
    if inputs.get('schema')!='constructed-natural-reference-composition-inputs-v1':
        raise ValueError('Exact original composition inputs required.')
    if (inputs.get('status')!='root_reviewed_ready_for_metadata_composition'
            or not isinstance(inputs.get('source_admission_reference'),dict)):
        raise ValueError('Inactive source proposal: exact root source-admission receipt required.')
    distribution=read(inputs['distribution_observation_reference'])
    imported=read(inputs['import_observation_reference'])
    inferred=read(inputs['inference_mapping_observation_reference'])
    guard=read(inputs['closed_beat_guard_reference'])
    streams=[]
    for key in ('closed_beat_stdout_reference','closed_beat_stderr_reference'):
        ref=inputs[key]; full_ref(ref['path'],ref); streams.append(ref)
    if (guard.get('status')!='complete' or guard.get('returncode')!=0
            or guard.get('source_inventory_unchanged') is not True
            or guard.get('stdout_sha256')!=streams[0]['sha256']
            or guard.get('stderr_sha256')!=streams[1]['sha256']
            or imported.get('status')!='actual_imports_complete_no_inference'
            or len(inferred['post_inference_mapped_files'])!=405
            or len(inferred['new_native_files_not_pre_admitted'])!=10):
        raise ValueError('Original actual import/inference metadata did not close successfully.')
    if streams[0]['bytes']>1024**2:raise ValueError('Original stdout exceeds fixed footer bound.')
    with Path(streams[0]['path']).open('rb') as handle:stdout=handle.read(streams[0]['bytes']+1)
    if hashlib.sha256(stdout).hexdigest()!=streams[0]['sha256']:
        raise ValueError('Original actual stdout changed.')
    footer=json.loads(stdout.splitlines()[-1])
    if footer!={'terminal_observation_complete':True,
                'summary_reference':inputs['inference_mapping_observation_reference']}:
        raise ValueError('Original successful terminal footer is not bound to these mapped observations.')
    for row in distribution['files']+imported['mapped_files']:
        put(row)
    for row in inferred['post_inference_mapped_files']:
        put(row['reference'])
    current=read(inputs['current_source_admission_reference'])
    members=sorted(n for n in current['files'] if n.startswith('src/djai/') and n.endswith('.py'))
    if len(members)!=114 or current['source_python_count']!=114 or len(current['files'])!=243:
        raise ValueError('Original post-floor cloud243/current114 admission required.')
    # All243 source/test/guard/helper/witness rows are checked as provenance.
    # Only actual114 project runtime members are added to executable admission.
    for name,row in current['files'].items():
        path=Path(name)
        if path.is_absolute() or '..' in path.parts:raise ValueError('Invalid original source member path.')
        actual=full_ref(ROOT/path,{'path':str(ROOT/path),**row})
        if name in members:put(actual)
    ready_driver=inputs['ready_driver_reference']; full_ref(ready_driver['path'],ready_driver);put(ready_driver)
    if ready_driver['path']!=str(ROOT/'development/natural-voice-constructed-reference-candidate/ready/measure_constructed_reference.py'):
        raise ValueError('Unexpected ready driver scope.')
    source_receipt=read(inputs['source_admission_reference'])
    if (source_receipt.get('status')!='original_sources_byte_admitted'
            or source_receipt.get('sources')!=inputs['sources']
            or source_receipt.get('metadata_references')!=inputs['metadata_references']):
        raise ValueError('Original two recordings/four notices differ from successful admission.')
    for ref in inputs['sources']+inputs['metadata_references']:
        full_ref(ref['path'],ref);put(ref)
    for key in ('source_admission_reference','protocol_reference','metric_reference'):
        full_ref(inputs[key]['path'],inputs[key]);put(inputs[key])
    protocol=read(inputs['protocol_reference'])
    if ([{key:row[key] for key in ('path','bytes','sha256')} for row in protocol['source_rows']]
            !=inputs['sources']
            or protocol.get('schema')!='constructed-natural-reference-protocol-v1'):
        raise ValueError('Original predeclared protocol/source association differs.')
    for key in ('checkpoint_reference','model_manifest_reference','original_guard_reference'):
        full_ref(inputs[key]['path'],inputs[key]);put(inputs[key])
    checkpoint=inputs['checkpoint_reference'];manifest=read(inputs['model_manifest_reference'])
    if (checkpoint['path']!=str(ROOT/'models/hdemucs-musdb/checkpoint.pt')
            or checkpoint['bytes']!=334697255
            or checkpoint['sha256']!='85ce4420e0852344b816487b4c4bb821bd406376b93bf684b2b76aa56404c46a'
            or manifest['name']!='HDEMUCS_HIGH_MUSDB' or manifest['sha256']!=checkpoint['sha256']
            or manifest['bytes']!=checkpoint['bytes']
            or manifest['source_url']!='https://download.pytorch.org/torchaudio/models/hdemucs_high_musdbhq_only.pt'):
        raise ValueError('Original installed model differs from the explicit reviewed checkpoint.')
    for key in ('distribution_observation_reference','import_observation_reference',
                'inference_mapping_observation_reference','current_source_admission_reference',
                'closed_beat_guard_reference','closed_beat_stdout_reference','closed_beat_stderr_reference'):
        put(inputs[key])
    put(own);put(inputs_ref)
    if len(FILES)>25000 or sum(r['bytes'] for r in FILES.values())>4*1024**3:
        raise ValueError('Metadata-only fullfile composition exceeded its explicit finite scope.')
    for path,row in sorted(FILES.items()):full_ref(path,row)
    membership(distribution,members)
    origins={}
    for name in ('djai','psutil','numpy','soundfile','torch','torchaudio'):
        spec=importlib.machinery.PathFinder.find_spec(name)
        if spec is None or spec.origin is None:raise ValueError('Selected root origin unavailable: '+name)
        path=str(Path(spec.origin).resolve())
        if path not in FILES:raise ValueError('Selected root origin omitted from fullbyte closure: '+name)
        if name=='djai' and path!=str(ROOT/'src/djai/__init__.py'):
            raise ValueError('Wrong production package root.')
        origins[name]=path
    value={'schema':'constructed-natural-reference-runtime-admission-v1',
        'files':[FILES[n] for n in sorted(FILES)],'source_members':members,'import_roots':origins,
        **{key:inputs[key] for key in ('distribution_observation_reference','import_observation_reference',
                                     'inference_mapping_observation_reference','current_source_admission_reference',
                                     'source_admission_reference','protocol_reference','metric_reference')},
        'fingerprint_metadata':distribution['fingerprint_metadata'],
        'unresolved_optional_linkage':distribution['unresolved_ldd_rows'],
        'scope':'Fresh metadata-only post-floor cloud243/current114, full40 RECORD/eighteen metadata/405 mapped bytes, installed HDEMUCS checkpoint, exact two originals/four notices and predeclared constructed-reference protocol/metric. No package/project imports, decoding, inference, quality, bar or intro qualification.',
        'composition_source_reference':own,'composition_inputs_reference':inputs_ref}
    payload=(json.dumps(value,indent=2,allow_nan=False)+'\n').encode('utf-8')
    if len(payload)>16*1024**2:raise ValueError('Fresh metadata publication exceeds16MiB.')
    expected={'path':str(DESTINATION),'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest()}
    # Directory physical identity is retained without nlink/mtime (other jobs may
    # create unrelated metadata siblings); no existing file is overwritten.
    parent=DESTINATION.parent; p=parent.lstat()
    if parent.resolve()!=parent or not stat.S_ISDIR(p.st_mode):raise ValueError('Output parent is not physical.')
    ancestors=[(str(a),a.lstat().st_dev,a.lstat().st_ino,a.lstat().st_mode) for a in [parent,*parent.parents]]
    for name,_,_,mode in ancestors:
        if Path(name).resolve()!=Path(name) or not stat.S_ISDIR(mode):raise ValueError('Indirect output ancestor.')
    with DESTINATION.open('xb') as stream:stream.write(payload)
    written=full_ref(DESTINATION,expected)
    membership(distribution,members)
    # All read-only metadata queries finish before original byte/physical proof.
    for path,(ref,original) in tuple(SNAPSHOTS.items()):
        full_ref(path,ref)
        if physical(Path(path))!=original:raise ValueError('Original retained authority changed.')
    if ancestors!=[(str(a),a.lstat().st_dev,a.lstat().st_ino,a.lstat().st_mode) for a in [parent,*parent.parents]]:
        raise ValueError('Original output ancestors changed after publication.')
    tick()
    print(json.dumps({'status':'metadata_composed_NO_numerical_launch','admission_reference':written,
        'files':len(FILES),'source_members':len(members),'distribution_count':40,
        'fingerprint_states':18,'inference_mapped_files':405,'new_inference_mappings':10,
        'fullbyte_total':sum(r['bytes'] for r in FILES.values()),
        'two_original_physical_fullbyte_passes':True,'runtime_imports_executed':False},sort_keys=True))


if __name__=='__main__':
    main()
