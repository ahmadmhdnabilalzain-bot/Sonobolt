"""Prepare one metadata-only root probe and exact local byte-transfer proposal."""
from pathlib import Path
import ast, hashlib, json, os, shutil, stat, uuid
R=Path.cwd();H=Path(__file__).resolve().parent; C=R/'.runtime/gtzan-final0-feature-comparison'
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(p,b):
    with p.open('xb') as f:f.write(b)
protocol=json.loads((C/'payload/PROTOCOL.json').read_bytes())
rows=[protocol['feature_manifest_reference'],protocol['selection_reference'],*protocol['license_references']]
for case in protocol['cases']:rows.extend([case['feature'],case['annotation']])
rows=sorted(rows,key=lambda v:v['path']);assert len(rows)==len({v['path'] for v in rows})==24
assert all(Path(v['path']).parent.as_posix()=='benchmarks/gtzan-features-pilot' for v in rows)
assert sum(v['bytes'] for v in rows)<8*1024**2 and max(v['bytes'] for v in rows)<1024**2
fields=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
local=[]
for row in rows:
    p=R/row['path'];before=fields(p.lstat());assert stat.S_ISREG(before[2]) and before[3]==1
    digest=hashlib.sha256();total=0
    with p.open('rb') as f:
        assert fields(os.fstat(f.fileno()))==before
        for block in iter(lambda:f.read(65536),b''):digest.update(block);total+=len(block)
        assert fields(os.fstat(f.fileno()))==before
    assert fields(p.lstat())==before and (total,digest.hexdigest())==(row['bytes'],row['sha256'])
    local.append({'reference':row,'physical_local_at_hash':list(before),'fresh_body_hash_matches_declared_original':True,
        'array_loaded_or_interpreted':False})
attempt=uuid.uuid4().hex;remote='/tmp/probe_gtzan_existing_inputs_'+attempt+'.py'
data_root='/tmp/djai-gtzan-existing-feature-inputs-'+attempt
source='''"""Root-invoked bounded read-only exact24 GTZAN byte admission; no array imports."""
import argparse, hashlib, json, os, shutil, stat, sys, time
from pathlib import Path
ROOT=Path('/workspaces/djai-engine')
SELF=Path(REMOTE_LITERAL)
FRESH_DATA_ROOT=Path(DATA_LITERAL)
ROWS=ROWS_LITERAL

def fields(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def parents(path):
    rows=[]
    for p in path.parents:
        s=p.lstat()
        if not stat.S_ISDIR(s.st_mode) or p.resolve(strict=True)!=p:
            raise ValueError('Original direct ancestor invalid: '+str(p))
        rows.append((str(p),s.st_dev,s.st_ino,s.st_mode))
    return rows

def hold(path,size,digest,deadline):
    ancestry=parents(path);first=fields(path.lstat())
    if not stat.S_ISREG(first[2]) or first[3]!=1 or path.resolve(strict=True)!=path:
        raise ValueError('Original leaf is not one direct regular owner.')
    if first[4]!=size or not 0<=size<=1024**2:
        raise ValueError('Original exact declared file size differs.')
    total=0;hashvalue=hashlib.sha256()
    with path.open('rb') as f:
        if fields(os.fstat(f.fileno()))!=first:raise ValueError('Original FD differs.')
        while True:
            if time.monotonic()>=deadline:raise TimeoutError('Original60s metadata probe deadline expired.')
            block=f.read(65536)
            if not block:break
            total+=len(block)
            if total>size:raise ValueError('Original declared bytes exceeded.')
            hashvalue.update(block)
        if fields(os.fstat(f.fileno()))!=first:raise ValueError('Original FD changed during read.')
    if fields(path.lstat())!=first or parents(path)!=ancestry:raise ValueError('Original leaf/ancestor changed during read.')
    if (total,hashvalue.hexdigest())!=(size,digest):raise ValueError('Original declared SHA256 differs.')
    return first,ancestry

def main():
    started=time.monotonic();deadline=started+60
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-bytes',type=int,required=True);parser.add_argument('--self-sha256',required=True)
    args=parser.parse_args()
    assert sys.platform=='linux' and sys.version_info[:2]==(3,11)
    assert Path.cwd()==ROOT and Path(__file__).resolve()==SELF
    selfproof=hold(SELF,args.self_bytes,args.self_sha256,deadline)
    assert len(ROWS)==len({r['path'] for r in ROWS})==24 and sum(r['bytes'] for r in ROWS)<8*1024**2
    observations=[];originals={}
    for row in ROWS:
        path=ROOT/row['path']
        assert path.parent==ROOT/'benchmarks/gtzan-features-pilot'
        observed={'expected_reference':row,'original_cloud_path':str(path)}
        try:
            proof=hold(path,row['bytes'],row['sha256'],deadline)
            originals[path]=(row,proof)
            observed.update(status='matched',original_physical=list(proof[0]),original_parents=proof[1])
        except FileNotFoundError as error:
            observed.update(status='missing',error={'type':type(error).__name__,'message':str(error)})
        except (OSError,ValueError) as error:
            observed.update(status='mismatch_or_invalid_owner',error={'type':type(error).__name__,'message':str(error)})
        observations.append(observed)
    storage={str(p):{'total_bytes':shutil.disk_usage(p).total,'free_bytes':shutil.disk_usage(p).free} for p in (ROOT,Path('/tmp'))}
    fresh_absent=not os.path.lexists(FRESH_DATA_ROOT)
    for path,(row,proof) in originals.items():
        if hold(path,row['bytes'],row['sha256'],deadline)!=proof:raise ValueError('Originally matched input changed at terminal proof.')
    if hold(SELF,args.self_bytes,args.self_sha256,deadline)!=selfproof:raise ValueError('Original probe source changed.')
    result={'schema':'gtzan-original24-current-byte-admission-v1','status':'complete_readonly_inventory',
        'source_reference':{'path':str(SELF),'bytes':args.self_bytes,'sha256':args.self_sha256},
        'rows':observations,'counts':{key:sum(r['status']==key for r in observations) for key in ('matched','missing','mismatch_or_invalid_owner')},
        'all24_match':len(originals)==24,'declared_total_bytes':sum(r['bytes'] for r in ROWS),
        'proposed_fresh_data_root':str(FRESH_DATA_ROOT),'fresh_data_root_absent_at_probe':fresh_absent,
        'storage_at_probe':storage,'elapsed_seconds':time.monotonic()-started,'deadline_seconds':60,
        'scope':'Original byte/owner observations only. No NPY decoding, numerical arrays, model/audio imports, target test, media acquisition, filesystem write, historical physical continuity or current inference claim.'}
    raw=json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False)
    assert len(raw.encode())<=128*1024 and time.monotonic()<deadline
    print(raw,flush=True)
    for path,(row,proof) in originals.items():
        if fields(path.lstat())!=proof[0] or parents(path)!=proof[1]:raise ValueError('Original owner changed after stdout.')
    assert hold(SELF,args.self_bytes,args.self_sha256,deadline)==selfproof
    return 0

if __name__=='__main__':raise SystemExit(main())
'''.replace('REMOTE_LITERAL',repr(remote)).replace('DATA_LITERAL',repr(data_root)).replace('ROWS_LITERAL',repr(rows))
ast.parse(source);probe=H/'probe_existing_inputs.py';write(probe,source.encode())
failed=H/'preserved-initial-preflight';failed.mkdir(exist_ok=False)
capture=R/'.runtime/gtzan-final0-feature-stream-actual-62ab46bd357a4a8cb3186df27921b199'
original_failed=[]
for name in ('SSH.stdout.txt','SSH.stderr.txt','SSH.EXIT.txt'):
    p=capture/name;original_failed.append(ref(p));shutil.copyfile(p,failed/name)
assert (failed/'SSH.stdout.txt').stat().st_size==0 and (failed/'SSH.EXIT.txt').read_text().strip()=='1'
failure={'schema':'gtzan-first-prerequisite-attempt-preserved-v1','status':'failed_before_candidate_guard_or_numerical_work',
    'original_capture_references':original_failed,'original_source_proposal_reference':ref(C/'SOURCE-PROPOSAL.json'),
    'failure':'FileNotFoundError at exact ROOT/benchmarks/gtzan-features-pilot/manifest.json external hold, before candidate mkdir/subprocess guard.',
    'original_attempt':'62ab46bd357a4a8cb3186df27921b199','guard_result_produced':False,'model_calls_entered':False,
    'basis':'Original stderr source location before candidate creation and guard invocation; zero stdout and root supplied closedSSH1. No fabricated guard fields.'}
write(H/'PREVIOUS-ATTEMPT.json',enc(failure))
allowlist=[{'local_reference':r['reference'],'new_remote_path':data_root+'/'+Path(r['reference']['path']).name,
    'role':'publisher_feature' if r['reference']['path'].endswith('.npy') else 'annotation' if r['reference']['path'].endswith('.beats') else 'metadata_or_license'} for r in local]
proposal={'schema':'gtzan-missing-input-current-admission-proposal-v1','status':'source_only_probe_and_transport_proposal_no_copy_or_execution',
    'probe_reference':ref(probe),'protocol_reference':ref(C/'payload/PROTOCOL.json'),'failure_reference':ref(H/'PREVIOUS-ATTEMPT.json'),
    'remote_probe_path':remote,'root_only_invocation':['/workspaces/djai-engine/.venv/bin/python','-I','-B',remote,'--self-bytes',str(ref(probe)['bytes']),'--self-sha256',ref(probe)['sha256']],
    'root_cwd':'/workspaces/djai-engine','probe_bounds':{'file_count':24,'maximum_leaf_bytes':1024**2,'maximum_declared_total_bytes':8*1024**2,'deadline_seconds':60,'output_bytes':128*1024},
    'literal_rows':rows,'local_current_byte_admission':local,'exact_transfer_allowlist':allowlist,
    'transfer_payload_file_count':24,'transfer_payload_bytes':sum(r['bytes'] for r in rows),
    'max_extra_transfer_packet_bytes':6*1024**2,'new_owner_root':data_root,
    'transport_status':'Not performed. Root may transfer exact licensed existing inputs after reviewing current cloud inventory. No body acquisition/download or array interpretation.',
    'preferred_recovery':'If ROOT storage is too small, publish all24 unchanged bodies once into the exact fresh exclusive TMP owner directory; never overwrite old paths or represent new copies as original Linux owners. Keep original archive/member/SHA/selection/license lineage and assign fresh copy physical proofs.',
    'required_source_successor':'After actual inventory, derive a fresh one-use candidate. Replace only literal GTZAN source reference paths in PROTOCOL and four metadata source associations with exact fresh TMP references; preserve all original row bodies/hashes and core inference/assessment/control ASTs. Remove old ROOT metadata admission requirement through an explicit fixed input-root allowlist, not a general outsideROOT containment bypass. The historical manifest keeps its old acquisition paths as historical content.',
    'scope':'Exactly10 existing publisher CC BY4 feature files plus10 MIT annotations and4 existing metadata/license files, total under4MiB. No raw audio, model weights, Git content or new dataset. Array values never loaded locally; byte hashing only as explicitly requested.',
    'source_mutations':False,'cloud_calls':0,'model_or_target_imports':0}
write(H/'SOURCE-PROPOSAL.json',enc(proposal))
print(json.dumps({'probe':ref(probe),'proposal':ref(H/'SOURCE-PROPOSAL.json'),'payload_bytes':proposal['transfer_payload_bytes'],'files':24,'previous_attempt':ref(H/'PREVIOUS-ATTEMPT.json')},indent=2))
