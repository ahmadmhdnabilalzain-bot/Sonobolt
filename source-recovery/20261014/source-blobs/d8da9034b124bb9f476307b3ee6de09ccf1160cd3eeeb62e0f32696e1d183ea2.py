"""Root-owned metadata-only derivative; no target imports or model loading.

Preserve every original admitted row, prove its actual bytes afresh, add the
declared final0/source authorities and bind exact new model roles. This runs
before, and cannot start/reset, the separate numerical comparison grant.
"""
import argparse,hashlib,importlib.machinery,importlib.metadata,json,os,signal,time
from pathlib import Path
from copy import deepcopy
ROOT=Path('/workspaces/djai-engine')
FAMILY=ROOT/'development/beat-this-final0-comparison-candidate'
OLD=ROOT/'.runtime/cloud-reports/b03-fixed-dbn-runtime-admission1.json'
OLD_PIN=(7771802,'99c85441800edbaac8451ba03c5d90005cfcd25c845aa7fde371dc6b91ed6457')
PROPOSAL_PIN=(30262,'c71e1c39d9b29f3ac7c9438826f81e53093204ebb18e115ccfe9c2a134d3780c')
HELPER_PIN=(22832,'d1a27921206f7ae296a0153b9adbcb73b33c6d0f1e2660b97a7bda8537e921b4')
ACQUISITION=ROOT/'development/beat-this-final0-acquisition-candidate'
ACQUISITION_FREEZE_PIN=(2919,'c00d104815343918b2fc20cb5c9c073a0a3210eb050a9112e2d3ec44bb48c0ab')
OUTPUT=ROOT/'.runtime/cloud-reports/b03-final0-dbn-runtime-admission1.json'

def pin(path,expected):
    with path.open('rb') as stream: raw=stream.read(expected[0]+1)
    assert (len(raw),hashlib.sha256(raw).hexdigest())==expected,str(path)
    return raw

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--compose',action='store_true',required=True)
    parser.parse_args()
    assert os.name=='posix' and Path.cwd()==ROOT and not OUTPUT.exists()
    def expired(*unused): raise TimeoutError('Metadata composition finite300s allowance expired')
    signal.signal(signal.SIGALRM,expired); signal.alarm(300)
    started=time.monotonic()
    raw=pin(FAMILY/'original-measure_b03.py.txt',HELPER_PIN)
    h={'__name__':'_final0_metadata_helpers','__file__':str(FAMILY/'original-measure_b03.py.txt')}
    exec(compile(raw,h['__file__'],'exec'),h)
    retain,read,proof,encode,publish=(h[k] for k in ('retain','read_json','proof','encode','publish'))
    retained={}
    composer_ref=retain(Path(__file__).resolve(),retained)
    retain(FAMILY/'original-measure_b03.py.txt',retained,{'path':str(FAMILY/'original-measure_b03.py.txt'),'bytes':HELPER_PIN[0],'sha256':HELPER_PIN[1]})
    old_ref=retain(OLD,retained,{'path':str(OLD),'bytes':OLD_PIN[0],'sha256':OLD_PIN[1]})
    old=read(old_ref,retained)
    assert old['schema']=='b03-fixed-dbn-runtime-admission-v1'
    assert len(old['files'])==20299 and len(old['distribution_closure'])==45 and len(old['fingerprint_metadata'])==18
    assert len({r['path'] for r in old['files']})==len(old['files'])
    before=encode(old)
    for row in old['files']: retain(row['path'],retained,row)
    proposal_path=FAMILY/'SOURCE-PROPOSAL.json'
    pin(proposal_path,PROPOSAL_PIN)
    proposal_ref=retain(proposal_path,retained)
    proposal=read(proposal_ref,retained)
    assert proposal['runtime_schema']=='b03-final0-dbn-runtime-admission-v1'
    assert len(proposal['files'])==23 and len(proposal['external_files'])==119
    for row in proposal['files']+proposal['external_files']:
        retain(ROOT/row['path'],retained,{'path':str(ROOT/row['path']),'bytes':row['bytes'],'sha256':row['sha256']})
    freeze_path=ACQUISITION/'SOURCE-FREEZE.json'
    pin(freeze_path,ACQUISITION_FREEZE_PIN)
    freeze_ref=retain(freeze_path,retained); freeze=read(freeze_ref,retained)
    rows=freeze['files']+freeze['original_proposal_files']
    assert len(rows)==9
    for row in rows:
        retain(ROOT/row['path'],retained,{'path':str(ROOT/row['path']),'bytes':row['bytes'],'sha256':row['sha256']})
    receipt_path=ROOT/'.runtime/cloud-reports/beat-this-final0-acquisition.json'
    receipt_ref=retain(receipt_path,retained,{'path':str(receipt_path),'bytes':5559,'sha256':'45b93fe6c06a860310d77613eb30abd1fe938bcd59b422c6a92ad8a944ec3fd4'})
    receipt=read(receipt_ref,retained)
    assert receipt['status']=='acquired_bytes_not_loaded' and receipt['model']=='final0'
    assert receipt['model_loaded'] is False and receipt['inference_performed'] is False
    checkpoint={k:receipt['checkpoint_reference'][k] for k in ('path','bytes','sha256')}
    assert checkpoint=={'path':str(ROOT/'.runtime/beat-this-final0-acquisition/final0.ckpt'),'bytes':81058141,'sha256':'8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331'}
    retain(checkpoint['path'],retained,checkpoint)
    assert h['physical'](checkpoint['path'])[0]==tuple(receipt['checkpoint_reference']['physical'])
    for name,expected in [('final0-acquisition-stdout.txt',(725,'da4d86621968d7114c8d65eff3f0a9d6d3153bc72e9bf5c0d015a436bc30ca9a')),('final0-acquisition-stderr.txt',(0,'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'))]:
        p=ROOT/'.runtime/cloud-reports'/name
        retain(p,retained,{'path':str(p),'bytes':expected[0],'sha256':expected[1]})
    for name,original in old['distribution_closure'].items():
        actual=importlib.metadata.distribution(name)
        actual_rows=sorted((str(p),str(Path(actual.locate_file(p)).resolve())) for p in actual.files or () if not str(p).endswith(('.pyc','.pyo')) and '__pycache__' not in str(p))
        assert actual.version==original['version'] and actual_rows==sorted((r['record_member'],r['resolved_path']) for r in original['members']),name
        assert all(p in retained for _,p in actual_rows),name
    for name,original in old['fingerprint_metadata'].items():
        try: actual=importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            assert original['status']=='missing',name
            continue
        paths=[p for p in actual.files or () if str(p).endswith('.dist-info/METADATA')]
        assert original['status']=='present' and actual.version==original['version'] and len(paths)==1,name
        assert str(Path(actual.locate_file(paths[0])).resolve())==original['metadata_path'] and original['metadata_path'] in retained,name
    for name,origin in old['import_roots'].items():
        spec=importlib.machinery.PathFinder.find_spec(name)
        assert spec is not None and spec.origin is not None and str(Path(spec.origin).resolve())==origin and origin in retained,name
    source_members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    test_members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    assert source_members==old['source_members']==proposal['source_members'] and len(source_members)==114
    assert test_members==old['test_members'] and len(test_members)==125
    fresh=deepcopy(old)
    fresh['schema']='b03-final0-dbn-runtime-admission-v1'
    fresh['status']='metadata_composed_not_inference_or_quality_admitted'
    fresh['checkpoint_reference']=checkpoint
    fresh['model_manifest_reference']=receipt_ref
    fresh['original_runtime_reference']=old_ref
    fresh['previous_composition_inputs_reference']=old['composition_inputs_reference']
    fresh['previous_composition_source_reference']=old['composition_source_reference']
    fresh['previous_source_selection_reference']=old['source_selection_reference']
    fresh['composition_inputs_reference']=proposal_ref
    fresh['composition_source_reference']=composer_ref
    fresh['source_selection_reference']=proposal_ref
    fresh['acquisition_source_freeze_reference']=freeze_ref
    fresh['proof_schedule']='three_full_original_runtime_barriers_v1'
    fresh['composition_scope']='Full byte/member revalidation of preserved historical20299 plus explicit acquiredfinal0/provenance/currentproposal. No target imports or numerical work.'
    proof(retained)
    assert encode(old)==before and source_members==sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    fresh['files']=[deepcopy(retained[p][0]) for p in sorted(retained)]
    assert len(fresh['files'])>20299
    fresh_by_path={r['path']:r for r in fresh['files']}
    for row in old['files']: assert fresh_by_path.get(row['path'])==row
    result_bytes=encode(fresh)
    assert 0<len(result_bytes)<=16*1024**2
    owner=None; parents=None
    try:
        with OUTPUT.open('xb') as stream:
            descriptor=os.fstat(stream.fileno())
            owner=(descriptor.st_dev,descriptor.st_ino,descriptor.st_mode)
            parents=h['physical'](OUTPUT)[1]
            stream.write(result_bytes);stream.flush();os.fsync(stream.fileno())
            descriptor=os.fstat(stream.fileno())
            assert (descriptor.st_dev,descriptor.st_ino,descriptor.st_mode)==owner and descriptor.st_nlink==1
        stamp=h['physical'](OUTPUT)
        assert stamp[0][:3]==owner and stamp[1]==parents
        result_ref=retain(OUTPUT,retained,{'path':str(OUTPUT),'bytes':len(result_bytes),'sha256':hashlib.sha256(result_bytes).hexdigest()})
        assert read(result_ref,retained)==fresh
        proof(retained)
        assert encode(old)==before
        assert source_members==sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
        assert test_members==sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
        stamp=h['physical'](OUTPUT)
        assert stamp[0][:3]==owner and stamp[1]==parents
    except BaseException:
        if owner is not None:
            try:
                stamp=h['physical'](OUTPUT)
                if stamp[0][:3]==owner and stamp[1]==parents: OUTPUT.unlink()
            except (FileNotFoundError,ValueError): pass
        raise
    print(encode({'metadata_only_final0_composition_complete':True,'runtime_reference':result_ref,'files':len(fresh['files']),'distribution_count':45,'fingerprint_states':18,'original_rows_preserved':20299,'elapsed_seconds':time.monotonic()-started,'model_loaded':False,'inference_performed':False}).decode('utf-8'))
    signal.alarm(0)

if __name__=='__main__': main()
