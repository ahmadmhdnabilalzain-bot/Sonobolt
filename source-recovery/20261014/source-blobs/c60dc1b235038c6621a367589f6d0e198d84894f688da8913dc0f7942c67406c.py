"""One predicate source repair; metadata-only, with immutable predecessor packet."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[2]
BASE=Path(__file__).parent
OLD=BASE/'executable-preparation'
NEW=BASE/'status-successor'


def h(raw):return hashlib.sha256(raw).hexdigest()
def enc(x):return (json.dumps(x,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n').encode()
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':h(b)}
def write(p,b):
    with p.open('xb') as f:f.write(b)
def funcs(b):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(b).body if isinstance(n,ast.FunctionDef)}


def main():
    before={p:p.read_bytes() for p in OLD.rglob('*') if p.is_file()}
    assert ref(OLD/'SOURCE-PROPOSAL.json')['sha256']=='e61cc6b14510ecbcecdc6970497f539ccdfe36aae130eadb61e3c5100fbb59bb'
    assert ref(OLD/'payload/run_calibration.py')['sha256']=='e344e6839bf6b6cfb3d55a3e098342ae37c021d44ac099f4a3e97be1467872c2'
    NEW.mkdir(exist_ok=False); (NEW/'payload').mkdir()
    for p in OLD.joinpath('payload').iterdir():
        if p.name!='SOURCE-FREEZE.json':
            raw=p.read_bytes()
            if p.name=='run_calibration.py':
                old=b" or status['returncode']!=0"
                assert raw.count(old)==1
                raw=raw.replace(old,b'')
                assert raw.replace(b"or status['status']!='complete'",b"or status['status']!='complete'"+old)==p.read_bytes()
                ast.parse(raw)
            write(NEW/'payload'/p.name,raw)
    freeze=json.loads((OLD/'payload/SOURCE-FREEZE.json').read_bytes())
    for r in freeze['owned_files']:
        p=NEW/'payload'/r['path'];r.update({k:v for k,v in ref(p).items() if k!='path'})
    write(NEW/'payload/SOURCE-FREEZE.json',enc(freeze))
    with zipfile.ZipFile(NEW/'SOURCE6.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in [r['path'] for r in freeze['owned_files']]+['SOURCE-FREEZE.json']:z.writestr(name,(NEW/'payload'/name).read_bytes())
    op=(OLD/'dispatch_once.py').read_bytes();text=op.decode()
    replacements=[]
    for prefix,name in [('FREEZE','payload/SOURCE-FREEZE.json'),('ARCHIVE','SOURCE6.zip')]:
        a=ref(OLD/name);b=ref(NEW/name)
        for old,new in [(f'{prefix}_BYTES={a["bytes"]}',f'{prefix}_BYTES={b["bytes"]}'),(f"{prefix}_SHA='{a['sha256']}'",f"{prefix}_SHA='{b['sha256']}'")]:
            assert text.count(old)==1;text=text.replace(old,new);replacements.append({'old':old,'new':new})
    output=text.encode();assert funcs(output)==funcs(op)
    reverse=text
    for r in reversed(replacements):reverse=reverse.replace(r['new'],r['old'])
    assert reverse.encode()==op
    write(NEW/'dispatch_once.py',output)
    write(NEW/'PREDECESSOR-PRESERVATION.json',enc({'schema':'residual-six-status-predecessor-preservation-v1','original_directory':str(OLD.relative_to(ROOT)),
        'originals':[ref(p) for p in before],'all_original_bytes_still_at_original_paths':True,'original_unexecuted':True,
        'physical_continuity_not_reconstructed':True}))
    write(NEW/'STATUS-DELTA.json',enc({'schema':'residual-six-status-field-source-successor-v1','old_runner':ref(OLD/'payload/run_calibration.py'),
        'new_runner':ref(NEW/'payload/run_calibration.py'),'sole_functional_change':"Remove or status['returncode']!=0; genuine job-status schema has no returncode.",
        'complete_cleanup_request_result_checks_unchanged':True,'all_other_runner_ASTs_unchanged':all(v==funcs((NEW/'payload/run_calibration.py').read_bytes())[k] for k,v in funcs((OLD/'payload/run_calibration.py').read_bytes()).items() if k!='main'),
        'exact_runner_reverse':True,'operator_constant_replacements':replacements,'all_operator_function_ASTs_unchanged':True,
        'case_ids_gains_thresholds_metrics_protocol_manifest_unchanged':True,'canonical_mutation_target_import_execution':False}))
    proposal=json.loads((OLD/'SOURCE-PROPOSAL.json').read_bytes())
    for key,name in [('source_freeze_reference','payload/SOURCE-FREEZE.json'),('command_manifest_reference','payload/COMMAND-MANIFEST.json'),('source_packet_reference','SOURCE6.zip'),('operator_reference','dispatch_once.py'),('runner_reference','payload/run_calibration.py'),('protocol_reference','payload/PROTOCOL.json'),('reference_evidence_reference','payload/REFERENCE-EVIDENCE.json'),('unchanged_reference_metrics','payload/reference_metrics.py')]:proposal[key]=ref(NEW/name)
    proposal['operator_delta_reference']=ref(OLD/'OPERATOR-DELTA.json')
    proposal['status_successor_delta_reference']=ref(NEW/'STATUS-DELTA.json')
    proposal['preservation']['initial_312_packet']=ref(NEW/'PREDECESSOR-PRESERVATION.json')
    proposal['local_static_checks']['all_operator_function_ASTs_exact_initial_312']=True
    proposal['local_static_checks']['exact_reverse_operator_to_GuitarSet_predecessor']='Original OPERATOR-DELTA plus narrow constant-only STATUS-DELTA reconstructs reviewed predecessor.'
    proposal['root_only_invocation'][-3]=str(proposal['operator_reference']['bytes'])
    proposal['root_only_invocation'][-1]=proposal['operator_reference']['sha256']
    proposal['runtime_barriers'][0]='Root current exact three media SHA admission exists; runner must independently reprove original bytes/owners/headers and model assets. Missing or unsupported input fails before models; no replacement/download.'
    write(NEW/'SOURCE-PROPOSAL.json',enc(proposal))
    for group,parent in [('owned_files',NEW/'payload'),('external_files',ROOT)]:
        for r in freeze[group]:
            b=(parent/r['path']).read_bytes();assert (len(b),h(b))==(r['bytes'],r['sha256'])
    with zipfile.ZipFile(NEW/'SOURCE6.zip') as z:
        assert len(z.namelist())==6 and z.testzip() is None
        assert all(z.read(n)==(NEW/'payload'/n).read_bytes() for n in z.namelist())
    assert all(p.read_bytes()==b for p,b in before.items())
    print(json.dumps({k:ref(NEW/n) for k,n in [('proposal','SOURCE-PROPOSAL.json'),('runner','payload/run_calibration.py'),('freeze','payload/SOURCE-FREEZE.json'),('packet','SOURCE6.zip'),('operator','dispatch_once.py'),('delta','STATUS-DELTA.json')]}))


if __name__=='__main__':main()
