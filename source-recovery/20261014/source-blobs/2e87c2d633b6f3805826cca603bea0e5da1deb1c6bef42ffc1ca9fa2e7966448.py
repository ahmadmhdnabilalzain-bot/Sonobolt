"""Root-only one-use metadata activation; no project/runtime import or inference."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT/'development/hdemucs-single-source-calibration-candidate'
ARCHIVE = HERE/'inactive-source-proposal'
RECEIPT = ROOT/'.runtime/cloud-reports/hdemucs-single-source-calibration-runtime-admission.json'
COMPOSITION = ROOT/'.runtime/hdemucs-single-runtime-composition/SOURCE-FREEZE.json'
RESERVATION = ROOT/'.runtime/hdemucs-single-calibration-activation-reservation.json'
PROPOSAL_PIN = (19250, 'e4ba6858cef04b0bf305237cfd908c2a3d83f2f9910fe2681f1b63090d9cbd37')
RECEIPT_PIN = (4661633, '776c8ca05b4102d6975e54467129663763e39d06a9af81dc804d30ce9d1bb1eb')
COMPOSITION_PIN = (20420, '3b6c0a75f6dffa645916c9fa1bd0da57386a6eecffe7d026bb7e9a5fd459ea60')
CLOUD_RECEIPT = '/workspaces/djai-engine/.runtime/cloud-reports/hdemucs-single-source-calibration-runtime-admission.json'
MAX = 16*1024**2


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()


def pin(raw):
    return {'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest()}


def physical(path):
    require(path.is_absolute() and path.resolve()==path, 'Physical absolute original path required.')
    ancestors=[]
    for parent in path.parents:
        s=parent.lstat()
        require(stat.S_ISDIR(s.st_mode) and not getattr(s,'st_file_attributes',0)&0x400, 'Indirect ancestor refused.')
        ancestors.append((str(parent),s.st_dev,s.st_ino,s.st_mode))
    s=path.lstat()
    require(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not getattr(s,'st_file_attributes',0)&0x400
            and 0<=s.st_size<=MAX, 'Bounded regular single-link original required.')
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns),tuple(ancestors)


def read(path, expected=None):
    original=physical(path)
    with path.open('rb') as stream:
        s=os.fstat(stream.fileno())
        require((s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns)==original[0][:-1],
                'Opened original differs; pathname ctime remains checked before/after on Windows.')
        raw=stream.read(MAX+1)
    require(len(raw)==original[0][4] and physical(path)==original, 'Original changed during metadata read.')
    require(expected is None or pin(raw)==expected, 'Expected original bytes/SHA differ: '+str(path))
    return raw,original


def new(path, raw):
    require(path.parent.resolve()==path.parent, 'New output parent is indirect.')
    with path.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    read(path,pin(raw))


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--activate',action='store_true');args=ap.parse_args()
    require(args.activate and sys.dont_write_bytecode and Path.cwd().resolve()==ROOT,
            'Root must explicitly activate once with -B from the exact repository root.')
    require(Path(__file__).resolve()==ROOT/'.runtime/activate_hdemucs_single_calibration_once.py', 'Activation origin differs.')
    require(not ARCHIVE.exists() and not RESERVATION.exists() and not (HERE/'READY-FREEZE.json').exists(),
            'Activation already reserved/archived; never replay or overwrite.')
    own,own_stamp=read(Path(__file__).resolve())
    old,old_stamp=read(HERE/'SOURCE-PROPOSAL.json',dict(zip(('bytes','sha256'),PROPOSAL_PIN)))
    proposal=json.loads(old);require(len(proposal['files'])==6 and len(proposal['external_files'])==120, 'Original126 proposal differs.')
    originals={};stamps={}
    for name,row in proposal['files'].items():
        require(Path(name).name==name, 'Only six explicit original proposal leaves may be archived.')
        originals[name],stamps[name]=read(HERE/name,row)
    originals['SOURCE-PROPOSAL.json']=old;stamps['SOURCE-PROPOSAL.json']=old_stamp
    external={}
    for name,row in proposal['external_files'].items():
        require(not Path(name).is_absolute() and '..' not in Path(name).parts, 'Original external authority escaped repository.')
        raw,stamp=read(ROOT/name,row);external[name]=(raw,stamp)
    receipt_raw,receipt_stamp=read(RECEIPT,dict(zip(('bytes','sha256'),RECEIPT_PIN)))
    receipt=json.loads(receipt_raw);source=json.loads(originals['SOURCE-ORIGIN.json'])['files']
    rows=receipt['files'];admitted={r['path']:r for r in rows}
    require(receipt['schema']=='hdemucs-single-source-calibration-runtime-v1' and len(rows)==19667
            and len(admitted)==len(rows) and receipt['source_members']==sorted(source) and len(source)==114,
            'Actual fresh calibration runtime receipt association differs.')
    for name,row in source.items():
        require(admitted.get('/workspaces/djai-engine/'+name)=={'path':'/workspaces/djai-engine/'+name,**row},
                'Runtime receipt omits a reviewed current source member.')
    for name in ('calibrate.py','PROTOCOL.json'):
        path='/workspaces/djai-engine/development/hdemucs-single-source-calibration-candidate/'+name
        require(admitted.get(path)=={'path':path,**pin(originals[name])}, 'Runtime receipt omits original driver/protocol.')
    config=json.loads(originals['CONFIG.json']);protocol=json.loads(originals['PROTOCOL.json'])
    require(config['status']=='inactive_pending_fresh_root_reviewed_runtime_admission'
            and config['runtime_admission_reference'] is None and config['sources']==[protocol['source']]
            and admitted.get(protocol['source']['path'])==protocol['source'], 'Original inactive configuration/source differs.')
    composition_raw,composition_stamp=read(COMPOSITION,dict(zip(('bytes','sha256'),COMPOSITION_PIN)))
    composition=json.loads(composition_raw);require(composition['total_count']==131, 'Reviewed composition freeze differs.')
    proposed=dict(config);proposed['status']='root_reviewed_ready_for_single_source_calibration'
    proposed['runtime_admission_reference']={'path':CLOUD_RECEIPT,**pin(receipt_raw)}
    ready_config=encode(proposed)
    # All reads and current114 membership proofs precede irreversible reservation.
    require(sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))==sorted(source), 'Current114 membership changed.')
    for name,(raw,stamp) in external.items():
        again,after=read(ROOT/name,pin(raw));require(again==raw and after==stamp,'Original external identity changed.')
    new(RESERVATION,encode({'status':'reserved_one_use_metadata_activation','host_os':os.name,
        'original_proposal':pin(old),'actual_cloud_receipt':{'path':CLOUD_RECEIPT,**pin(receipt_raw)},
        'config_before':pin(originals['CONFIG.json']),'config_after':pin(ready_config),'activation_source':pin(own),
        'scope':'Local receipt is a literal copy; no claim that cloud runtime leaves are physically verified on Windows.'}))
    ARCHIVE.mkdir()
    for name,raw in originals.items():new(ARCHIVE/name,raw)
    for name,raw in originals.items():read(ARCHIVE/name,pin(raw))
    original_config=physical(HERE/'CONFIG.json');require(original_config==stamps['CONFIG.json'],'Original CONFIG physical identity changed.')
    with (HERE/'CONFIG.json').open('r+b') as stream:
        s=os.fstat(stream.fileno());require((s.st_dev,s.st_ino)==original_config[0][:2],'Opened CONFIG ownership changed.')
        require(stream.read(MAX+1)==originals['CONFIG.json'],'Original CONFIG bytes changed before activation.')
        stream.seek(0);stream.write(ready_config);stream.truncate();stream.flush();os.fsync(stream.fileno())
    read(HERE/'CONFIG.json',pin(ready_config))
    for name,raw in originals.items():
        read(ARCHIVE/name,pin(raw))
        if name!='CONFIG.json':
            again,after=read(HERE/name,pin(raw));require(after==stamps[name],'Non-CONFIG original physical identity changed.')
    for name,(raw,stamp) in external.items():
        again,after=read(ROOT/name,pin(raw));require(again==raw and after==stamp,'Current source/external identity changed after activation.')
    require(read(RECEIPT,pin(receipt_raw))[1]==receipt_stamp and read(COMPOSITION,pin(composition_raw))[1]==composition_stamp
            and read(Path(__file__).resolve(),pin(own))[1]==own_stamp, 'Activation receipt/composer/source changed.')
    members={name:pin(read(HERE/name)[0]) for name in proposal['files']}
    members.update({'inactive-source-proposal/'+name:pin(raw) for name,raw in originals.items()})
    provenance={RECEIPT.relative_to(ROOT).as_posix():pin(receipt_raw),COMPOSITION.relative_to(ROOT).as_posix():pin(composition_raw),
        Path(__file__).resolve().relative_to(ROOT).as_posix():pin(own)}
    current_external={**proposal['external_files'],**provenance}
    freeze={'schema':'root-activated-single-source-calibration-ready-v1','status':'ready_for_root_guarded_single_source_calibration_no_inference_run',
        'files':members,'external_files':current_external,'owned_count':len(members),'external_count':len(current_external),
        'total_count':len(members)+len(current_external),'cloud_runtime_receipt':{'path':CLOUD_RECEIPT,**pin(receipt_raw)},
        'original126_archive':'inactive-source-proposal/SOURCE-PROPOSAL.json','current_sources':114,
        'only_modified_existing_leaf':'CONFIG.json',
        'scope':'Original seven-file archive byte-exact. Runtime receipt literal hash admitted; original cloud composer performed full runtime physical checks. This host activation does not replay them or claim inference.'}
    new(HERE/'READY-FREEZE.json',encode(freeze))
    # Final checks are byte/physical only; no observer/import/model follows.
    read(HERE/'CONFIG.json',pin(ready_config))
    for name,raw in originals.items():read(ARCHIVE/name,pin(raw))
    for name,(raw,stamp) in external.items():require(read(ROOT/name,pin(raw))[1]==stamp,'Final source/external proof changed.')
    require(read(RECEIPT,pin(receipt_raw))[1]==receipt_stamp,'Final literal admission receipt changed.')
    print(json.dumps({'status':'one_use_calibration_metadata_activation_complete','archive_files':7,'current_sources':114,
        'config':pin(ready_config),'ready_freeze':pin(read(HERE/'READY-FREEZE.json')[0]),'owned':len(members),
        'external':len(current_external),'total':freeze['total_count'],'numerical_inference_executed':False},sort_keys=True))


if __name__=='__main__':
    main()
