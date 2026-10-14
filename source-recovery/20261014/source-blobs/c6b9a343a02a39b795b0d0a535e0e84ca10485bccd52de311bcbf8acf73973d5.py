"""Source/byte transport preparation only; no target, array or model imports."""
from pathlib import Path
import ast, hashlib, json, re, stat, uuid, zipfile
R=Path.cwd(); H=Path(__file__).resolve().parent; P=H/'payload'
OLD=R/'.runtime/gtzan-final0-feature-comparison'
A=R/'.runtime/gtzan-final0-current-admission-preparation'
C=R/'.runtime/gtzan-current-admission-cwd-successor-c514b9c041c044b2b763f1df54db0ddd'
P.mkdir(exist_ok=False); held={}
def sha(b):return hashlib.sha256(b).hexdigest()
def stamp(p):
    s=p.lstat();assert stat.S_ISREG(s.st_mode)
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def read(p):
    first=stamp(p);raw=p.read_bytes();assert stamp(p)==first
    if p in held:assert held[p]==(first,raw)
    else:held[p]=(first,raw)
    return raw
def ref(p,path=None):
    b=read(p);return dict(path=path or p.relative_to(R).as_posix(),bytes=len(b),sha256=sha(b))
def enc(v):return (json.dumps(v,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n').encode()
def write(p,b):
    with p.open('xb') as f:f.write(b)
def sub(s,a,b):
    assert s.count(a)==1,(a,s.count(a));return s.replace(a,b)
admission=json.loads(read(A/'SOURCE-PROPOSAL.json')); actual=json.loads(read(C/'SSH.stdout.txt'))
assert actual['counts']==dict(matched=0,mismatch_or_invalid_owner=0,missing=24)
assert actual['fresh_data_root_absent_at_probe'] is True
rows=admission['literal_rows']; data_root=admission['new_owner_root']
assert len(rows)==24 and sum(r['bytes'] for r in rows)==3863311
data_rows=[dict(r,path=Path(r['path']).name) for r in rows]
assert len({r['path'] for r in data_rows})==24
with zipfile.ZipFile(H/'INPUTS24.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for old,row in zip(rows,data_rows):
        raw=read(R/old['path']);assert ref(R/old['path'])==old
        z.writestr(row['path'],raw)
with zipfile.ZipFile(H/'INPUTS24.zip') as z:
    assert z.namelist()==[r['path'] for r in data_rows] and z.testzip() is None
    assert all(z.read(n['path'])==read(R/o['path']) for o,n in zip(rows,data_rows))
attempt=uuid.uuid4().hex; remote='/tmp/djai-gtzan-final0-features-'+attempt
opremote='/tmp/dispatch_gtzan_final0_features_'+attempt+'.py'
zipremote='/tmp/gtzan-final0-feature-source-'+attempt+'.zip'
datazipremote='/tmp/gtzan-existing-inputs24-'+attempt+'.zip'
unpackremote='/tmp/unpack_gtzan_existing_inputs24_'+attempt+'.py'
oldplan=json.loads(read(OLD/'payload/COMMAND-MANIFEST.json'))
plan=json.loads(json.dumps(oldplan).replace(oldplan['candidate_metadata_root'],remote).replace(oldplan['attempt'],attempt))
write(P/'COMMAND-MANIFEST.json',enc(plan))
protocol=json.loads(read(OLD/'payload/PROTOCOL.json'))
oldprotocol=json.loads(read(OLD/'payload/PROTOCOL.json'))
for case in protocol['cases']:
    for role in ('feature','annotation'):case[role]['path']=Path(case[role]['path']).name
for key in ('feature_manifest_reference','selection_reference'):
    protocol[key]['path']=Path(protocol[key]['path']).name
for row in protocol['license_references']:row['path']=Path(row['path']).name
protocol['input_copy_lineage']={'fixed_data_root':data_root,'scope':'New exact licensed byte copies with newly captured Linux physical owners. Original acquisition paths remain historical. No past owner restoration or current inference claim.',
    'actual_missing_inventory_reference':ref(C/'SSH.stdout.txt'),
    'copies':[{'historical_source_reference':old,'new_reference':dict(row,path=data_root+'/'+row['path'])} for old,row in zip(rows,data_rows)]}
write(P/'PROTOCOL.json',enc(protocol))
unchanged=['assess_saved.py','official_decoder.py','feature_assessor.py','feature_controls.py','feature_model.py','RUNTIME.json']
for name in unchanged:write(P/name,read(OLD/'payload'/name))
runner=read(OLD/'payload/run_assessment.py').decode()
runner=sub(runner,"ROOT = Path('/workspaces/djai-engine')","ROOT = Path('/workspaces/djai-engine')\nDATA = Path("+repr(data_root)+")")
runner=sub(runner,"len(freeze['external_files']) != 300","len(freeze['external_files']) != 296 or len(freeze['input_metadata_files']) != 4")
runner=sub(runner,"        for row in freeze['external_files']:retain(ROOT/row['path'],row)","        for row in freeze['external_files']:retain(ROOT/row['path'],row)\n        if freeze['input_data_root'] != str(DATA) or protocol['input_copy_lineage']['fixed_data_root'] != str(DATA):\n            raise ValueError('Exact fresh licensed-input owner root required.')\n        for row in freeze['input_metadata_files']:retain(DATA/row['path'],row)")
for a,b in [("ROOT/protocol['feature_manifest_reference']['path']","DATA/protocol['feature_manifest_reference']['path']"),("ROOT/protocol['selection_reference']['path']","DATA/protocol['selection_reference']['path']")]:runner=sub(runner,a,b)
assert runner.count("ROOT/row['feature']['path']")==2 and runner.count("ROOT/row['annotation']['path']")==2
runner=runner.replace("ROOT/row['feature']['path']","DATA/row['feature']['path']").replace("ROOT/row['annotation']['path']","DATA/row['annotation']['path']")
write(P/'run_assessment.py',runner.encode())
freeze=json.loads(read(OLD/'payload/SOURCE-FREEZE.json'))
missing_metadata=[r for r in freeze['external_files'] if r['path'].startswith('benchmarks/gtzan-features-pilot/')]
assert len(missing_metadata)==4
freeze['external_files']=[r for r in freeze['external_files'] if r not in missing_metadata]
freeze['input_metadata_files']=[dict(r,path=Path(r['path']).name) for r in missing_metadata]
freeze['historical_missing_metadata_rows']=missing_metadata
freeze['input_data_root']=data_root;freeze['candidate_root']=remote
freeze['owned_files']=[ref(P/r['path'],r['path']) for r in freeze['owned_files']]
assert len(freeze['owned_files'])+len(freeze['external_files'])+len(freeze['input_metadata_files'])==freeze['row_count']==309
for row in freeze['external_files']:assert ref(R/row['path'])==row
write(P/'SOURCE-FREEZE.json',enc(freeze))
names=[r['path'] for r in freeze['owned_files']]+['SOURCE-FREEZE.json']
with zipfile.ZipFile(H/'SOURCE10.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for n in names:z.writestr(n,read(P/n))
with zipfile.ZipFile(H/'SOURCE10.zip') as z:
    assert z.namelist()==names and z.testzip() is None and all(z.read(n)==read(P/n) for n in names)
op=read(OLD/'dispatch_once.py').decode()
op=op.replace(oldplan['candidate_metadata_root'],remote).replace(oldplan['attempt'],attempt)
op=sub(op,"SELF=Path(" ,"DATA=Path("+repr(data_root)+")\nSELF=Path(")
op=sub(op,"len(freeze['external_files'])==300","len(freeze['external_files'])==296 and len(freeze['input_metadata_files'])==4")
anchor="    protocol=json.loads(payload['PROTOCOL.json'])"
op=sub(op,anchor,"    assert freeze['input_data_root']==str(DATA)\n    for row in freeze['input_metadata_files']:\n        path=safe(DATA,row['path']);assert path.parent==DATA\n        held[path]=hold(path,row['bytes'],row['sha256'])\n"+anchor)
op=sub(op,"row=case[role];path=safe(ROOT,row['path'])","row=case[role];path=safe(DATA,row['path']);assert path.parent==DATA")
for key,p in [('FREEZE',P/'SOURCE-FREEZE.json'),('MANIFEST',P/'COMMAND-MANIFEST.json'),('ARCHIVE',H/'SOURCE10.zip')]:
    rr=ref(p);op=re.sub(key+r'_BYTES=\d+',key+'_BYTES='+str(rr['bytes']),op);op=re.sub(key+"_SHA='[a-f0-9]+'",key+"_SHA='"+rr['sha256']+"'",op)
write(H/'dispatch_once.py',op.encode())
oldop=read(OLD/'dispatch_once.py').decode();oldtree=ast.parse(oldop)
helpers='\n\n'.join(ast.get_source_segment(oldop,n) for n in oldtree.body if isinstance(n,ast.FunctionDef) and n.name!='main')
dataref=ref(H/'INPUTS24.zip')
unpack='''"""Root-only exact24 existing licensed-byte copies, exclusive fixed TMP owner."""
import argparse, hashlib, io, json, os, stat, sys, time, zipfile
from pathlib import Path, PurePosixPath
STARTED=time.monotonic()
ROOT=Path('/workspaces/djai-engine')
'''+f"DATA=Path({data_root!r})\nSELF=Path({unpackremote!r})\nARCHIVE=Path({datazipremote!r})\nARCHIVE_BYTES={dataref['bytes']}\nARCHIVE_SHA={dataref['sha256']!r}\nROWS={data_rows!r}\n"+helpers+'''

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-bytes',type=int,required=True)
    parser.add_argument('--self-sha256',required=True)
    args=parser.parse_args()
    assert sys.platform=='linux' and sys.version_info[:2]==(3,11)
    assert Path.cwd()==ROOT and Path(__file__).resolve()==SELF
    assert Path(sys.executable).resolve()==(ROOT/'.venv/bin/python').resolve(strict=True)
    held={SELF:hold(SELF,args.self_bytes,args.self_sha256),ARCHIVE:hold(ARCHIVE,ARCHIVE_BYTES,ARCHIVE_SHA)}
    assert len(ROWS)==24 and sum(r['bytes'] for r in ROWS)==3863311
    payload={}
    with zipfile.ZipFile(io.BytesIO(held[ARCHIVE][1])) as z:
        assert z.namelist()==[r['path'] for r in ROWS] and len(set(z.namelist()))==24 and z.testzip() is None
        for row in ROWS:
            name=row['path']; p=PurePosixPath(name)
            assert len(p.parts)==1 and not p.is_absolute() and p.as_posix()==name and '\\\\' not in name
            info=z.getinfo(name);assert not info.flag_bits&1 and info.file_size==row['bytes']<=1024**2
            raw=z.read(name);assert (len(raw),hashlib.sha256(raw).hexdigest())==(row['bytes'],row['sha256'])
            payload[name]=raw
    prove(held)
    assert time.monotonic()<STARTED+60 and DATA.parent==Path('/tmp') and not os.path.lexists(DATA)
    prior=parents(DATA.parent);DATA.mkdir(exist_ok=False);owner=parents(DATA)
    generated={}; completion=DATA/'COPIED.json'
    def final():
        assert time.monotonic()<STARTED+60 and parents(DATA)==owner and parents(DATA.parent)==prior
        assert sorted(p.name for p in DATA.iterdir())==sorted(p.name for p in generated)
        prove(held);prove(generated)
    try:
        for name,raw in payload.items():
            assert time.monotonic()<STARTED+60
            generated[DATA/name]=publish(DATA/name,raw)
        final()
        result={'schema':'gtzan-existing24-fresh-copy-receipt-v1','status':'complete_exact_byte_copy_only',
            'original_physical_continuity_claimed':False,'data_root':str(DATA),'source_archive':{'path':str(ARCHIVE),'bytes':ARCHIVE_BYTES,'sha256':ARCHIVE_SHA},
            'files':[{'path':str(p),'bytes':q[2],'sha256':q[3],'new_original_physical':q[0]} for p,q in generated.items()],
            'file_count':24,'payload_bytes':3863311,'array_or_model_imports':0,'inference_calls':0}
        generated[completion]=publish(completion,encode(result),completion=True)
        final(); print(json.dumps(result,sort_keys=True,separators=(',',':')),flush=True);final()
    except BaseException as primary:
        if completion in generated:
            try:
                if physical(completion)==generated[completion][0]:completion.unlink()
            except BaseException as secondary:primary.add_note('Original completion cleanup also failed: '+repr(secondary))
        raise

if __name__=='__main__':main()
'''
write(H/'unpack_inputs_once.py',unpack.encode())
def funcs(raw):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
oldf=funcs(oldop);newf=funcs(op);unpackf=funcs(unpack)
assert all(newf[k]==v==unpackf[k] for k,v in oldf.items() if k!='main')
assert len(oldf)-1==10
for p in P.glob('*.py'):ast.parse(read(p))
assert funcs(read(P/'feature_controls.py'))==funcs(read(OLD/'payload/feature_controls.py'))
for name in unchanged:assert read(P/name)==read(OLD/'payload'/name)
commands={'cwd':str('/workspaces/djai-engine'),
 'unpack':['/workspaces/djai-engine/.venv/bin/python','-I','-B',unpackremote,'--self-bytes',str(ref(H/'unpack_inputs_once.py')['bytes']),'--self-sha256',ref(H/'unpack_inputs_once.py')['sha256']],
 'inference':['/workspaces/djai-engine/.venv/bin/python','-I','-B',opremote,'--no-jobs-asserted','--archive',zipremote,'--operator-bytes',str(ref(H/'dispatch_once.py')['bytes']),'--operator-sha256',ref(H/'dispatch_once.py')['sha256']]}
write(H/'COMMANDS.json',enc(commands))
proposal={'schema':'gtzan-final0-exact24-tmp-recovery-source-proposal-v1','status':'held_source_only_requires_peer_and_root_copy',
 'source_archive':ref(H/'SOURCE10.zip'),'source_freeze':ref(P/'SOURCE-FREEZE.json'),'operator':ref(H/'dispatch_once.py'),
 'licensed_data_archive':ref(H/'INPUTS24.zip'),'data_unpacker':ref(H/'unpack_inputs_once.py'),'commands':ref(H/'COMMANDS.json'),
 'protocol':ref(P/'PROTOCOL.json'),'manifest':ref(P/'COMMAND-MANIFEST.json'),'runner':ref(P/'run_assessment.py'),
 'actual_missing_probe':ref(C/'SSH.stdout.txt'),'original_source_proposal':ref(OLD/'SOURCE-PROPOSAL.json'),
 'original_current_admission_proposal':ref(A/'SOURCE-PROPOSAL.json'),'previous_attempt_preserved':admission['failure_reference'],
 'transport':[{'local_reference':ref(p),'remote_path':remote_path} for p,remote_path in [(H/'INPUTS24.zip',datazipremote),(H/'unpack_inputs_once.py',unpackremote),(H/'SOURCE10.zip',zipremote),(H/'dispatch_once.py',opremote)]],
 'data_root':data_root,'candidate_root':remote,'fresh_attempt':attempt,'rows':309,'owned_files':9,'external_files':296,'fresh_data_metadata_rows':4,
 'exact_licensed_copy_associations':protocol['input_copy_lineage']['copies'],'licensed_payload_bytes':3863311,'licensed_payload_files':24,
 'unchanged_bodies':{name:ref(P/name) for name in unchanged},'inherited_operator_and_unpacker_helpers_AST_exact':10,
 'runner_delta':'Fixed DATA root, four metadata inputs admitted separately from unchanged296 ROOT source rows, protocol input paths now fixed-root basenames. All scoring/inference/control/statistical rules unchanged.',
 'operator_delta':'Fresh one-use paths/pins; explicit four metadata DATA rows and20 case DATA refs. No generic outsideROOT bypass. Same10 helpers and original stream collection/finality.',
 'protocol_delta':'Only24 input reference path substitutions plus explicit original path/new copy lineage. Selection/feature shape/dtype/hash/measurement/methods/checkpoint/inference/limits/reference windows unchanged.',
 'scope':'Byte copies are fresh owners, not restored historical Linux paths. Ten full existing CC BY4 publisher features and MIT annotations; no raw audio/models/new acquisition/Git. Original one600/510 budget/CPU2/3072 and all ten predictions before annotation parsing. Unmodified original failed attempt and all source packet remain retained; no inference outcome claimed.',
 'metadata_only_preparation':True,'target_imports':0,'cloud_calls':0,'local_array_reads':0,'natural_acceptance':False,'production_activation':False}
write(H/'SOURCE-PROPOSAL.json',enc(proposal))
for p,(first,raw) in list(held.items()):assert stamp(p)==first and read(p)==raw
print(json.dumps({p.name:ref(p) for p in [H/'SOURCE-PROPOSAL.json',H/'dispatch_once.py',H/'unpack_inputs_once.py',H/'INPUTS24.zip',H/'SOURCE10.zip',P/'SOURCE-FREEZE.json']},indent=2))
