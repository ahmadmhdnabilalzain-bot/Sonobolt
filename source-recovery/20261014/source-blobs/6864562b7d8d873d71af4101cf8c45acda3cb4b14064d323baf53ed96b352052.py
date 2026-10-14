"""Stdlib-only sealing of a source operator; never invoke target code."""
import ast, hashlib, json, uuid, zipfile
from pathlib import Path
ROOT=Path('C:/Users/Opera/Projects/DJAI')
HERE=Path(__file__).resolve().parent
SOURCE=ROOT/'.runtime/customer-readiness-next-step/natural-contract-pair-fixture-successor'
BASE=ROOT/'.runtime/customer-readiness-next-step/prepared-connected-range-refusal-integration/dispatch_once.py'
def ref(path):
    b=path.read_bytes();return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(path,b):
    with path.open('xb') as f:f.write(b)
    assert path.read_bytes()==b
freeze_path=SOURCE/'packet/SOURCE-FREEZE.json';manifest_path=SOURCE/'packet/COMMAND-MANIFEST.json';archive_path=SOURCE/'SOURCE139.zip'
freeze=json.loads(freeze_path.read_bytes());manifest=json.loads(manifest_path.read_bytes())
assert ref(archive_path)['sha256']=='eee7b3369a0c94efaca411852cf509dbe14197d7b2e9918d4f6d792cbcd913a8'
assert ref(freeze_path)['sha256']=='545ce2f7975ee8e395791f0ca88cbc73872b3cf10c992d3a89cd0f82a0ff3b67'
assert len(freeze['owned_files'])==138 and len(freeze['external_files'])==314
with zipfile.ZipFile(archive_path) as z:
    names=z.namelist();assert len(names)==len(set(names))==139 and z.testzip() is None
    assert set(names)=={r['candidate_path'] for r in freeze['owned_files']}|{'SOURCE-FREEZE.json'}
    for r in freeze['owned_files']:
        b=z.read(r['candidate_path']);assert (len(b),hashlib.sha256(b).hexdigest())==(r['bytes'],r['sha256'])
        assert b==(SOURCE/'packet'/r['candidate_path']).read_bytes()
    assert z.read('SOURCE-FREEZE.json')==freeze_path.read_bytes()
for r in freeze['external_files']:
    p=ROOT/r['path'];b=p.read_bytes();assert (len(b),hashlib.sha256(b).hexdigest())==(r['bytes'],r['sha256'])
attempt=uuid.uuid4().hex
remote='/tmp/djai-natural-contract-five-'+attempt
self_path='/tmp/dispatch_natural_contract_five_'+attempt+'.py'
archive_remote='/tmp/natural-contract-five-source-'+attempt+'.zip'
wrapper_remote='/tmp/natural-contract-five-cwd-'+attempt+'.py'
base_text=BASE.read_text(encoding='utf-8');tree=ast.parse(base_text)
helpers=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name!='main']
assert [n.name for n in helpers]==['parents','read','physical','fields','hold','capture','prove','publish','encode','members']
header='"""Five isolated natural contract controls; observations/refusal only, no models or renders."""\nimport argparse, base64, hashlib, io, json, os, stat, subprocess, sys, zipfile\nfrom pathlib import Path, PurePosixPath\n'
constants={'ROOT':"Path('/workspaces/djai-engine')",'HERE':repr(remote),'SELF':repr(self_path),'ARCHIVE':repr(archive_remote)}
header += 'ROOT='+constants['ROOT']+'\nHERE=Path('+constants['HERE']+')\nSELF=Path('+constants['SELF']+')\nARCHIVE=Path('+constants['ARCHIVE']+')\n'
for prefix,p in [('FREEZE',freeze_path),('MANIFEST',manifest_path),('ARCHIVE',archive_path),('GUARD',ROOT/'.runtime/run_guarded_check_tmp.py')]:
    r=ref(p);header+=prefix+'_BYTES='+repr(r['bytes'])+'\n'+prefix+'_SHA='+repr(r['sha256'])+'\n'
header+='ZIP_NAMES='+repr(names)+'\nCASE_NAMES='+repr(manifest['case_names'])+'\n\n'
operator=header+'\n\n'.join(ast.get_source_segment(base_text,n) for n in helpers)+'\n\n'+(HERE/'main.py.txt').read_text(encoding='utf-8')
operator_ast=ast.parse(operator)
actual={n.name:ast.dump(n,include_attributes=False) for n in operator_ast.body if isinstance(n,ast.FunctionDef)}
assert all(actual[n.name]==ast.dump(n,include_attributes=False) for n in helpers)
write(HERE/'dispatch_once.py',operator.encode())
wrapper="import os,runpy,sys\nos.chdir('/workspaces/djai-engine')\nsys.argv[0]="+repr(self_path)+"\nrunpy.run_path(sys.argv[0],run_name='__main__')\n"
write(HERE/'cwd.py',wrapper.encode())
op=ref(HERE/'dispatch_once.py')
argv=['/workspaces/djai-engine/.venv/bin/python','-B',wrapper_remote,'--no-jobs-asserted','--archive',archive_remote,'--operator-bytes',str(op['bytes']),'--operator-sha256',op['sha256']]
proposal={'schema':'natural-contract-five-dispatch-source-v1','status':'inactive_source_only_requires_independent_peer',
    'source_proposal_reference':ref(SOURCE/'SOURCE-PROPOSAL.json'),'source_freeze_reference':ref(freeze_path),
    'source_manifest_reference':ref(manifest_path),'source_archive_reference':ref(archive_path),'operator_reference':op,
    'wrapper_reference':ref(HERE/'cwd.py'),'original_operator_reference':ref(BASE),
    'helper_functions_ast_exact':[n.name for n in helpers],
    'remote_candidate_root':remote,'root_only_invocation':{'cwd':'/workspaces/djai-engine','argv':argv},
    'transfer_allowlist':[{'local':ref(p),'remote':r} for p,r in [(archive_path,archive_remote),(HERE/'dispatch_once.py',self_path),(HERE/'cwd.py',wrapper_remote)]],
    'limits':manifest['limits'],'case_names':manifest['case_names'],'expected_count':5,'expected_skip_count':0,
    'source_rows':452,'canonical_members':116,'prospective_members':130,'permanent_tests':126,'scripts':53,
    'source_metadata_preflight':{'zip_members':139,'literal_order_crc_all_bodies':True,'external314_local_bodies':True,'helper10_ast':True},
    'scope':['One genuine create_mix invocation with two genuine baseline analyses via the original pair adapter API; zero optional learned workers and zero renders.',
        'Five case names/oracles from corrected author packet unchanged. Saved pair/native coordinate records are current byte-exact transport copies, not historical physical-owner continuity.',
        'All314 canonical external inputs and138 candidate bodies/recursive130 are held before guard and after metadata/footer. Exact138 candidate plus freeze139 archive stays unmodified.',
        'Main schema/command/collection adapted explicitly; only ten reusable helpers are claimed AST exact.',
        'Collector is bounded32 metadata leaves/4MiB each/16MiB total, sameSSH strict base64 length/hash frames. Failed producer omissions are literal; no success inferred from source preflight.',
        'Default natural acceptance, production activation, models/media acquisitions and customer-positive claims remain false.'],
    'framing':{'begin':'NATURAL_CONTRACT_FIVE_METADATA_BEGIN','end':'NATURAL_CONTRACT_FIVE_METADATA_END','max_decoded_bytes':16*1024**2},
    'author_cloud_imports_tests_numerical_or_canonical_changes':False}
write(HERE/'SOURCE-PROPOSAL.json',(json.dumps(proposal,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps({'proposal':ref(HERE/'SOURCE-PROPOSAL.json'),'operator':op,'wrapper':ref(HERE/'cwd.py'),'remote':remote}))
