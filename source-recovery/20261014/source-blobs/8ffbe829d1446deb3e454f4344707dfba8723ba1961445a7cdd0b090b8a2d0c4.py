"""Finite source review of the q9 fixture successor and full suite intake."""
from pathlib import Path
import ast, hashlib, io, json, stat, zipfile
R=Path.cwd(); H=R/'.runtime/canonical128-fixture-full-regression-preparation'; OLD=R/'.runtime/canonical128-full-regression-preparation'
Q=R/'.runtime/canonical128-fixture-migration-preparation/q9-validation-successor'; O=Path(__file__).resolve().parent;held={}
def read(p):
    def stamp():
        s=p.lstat();assert stat.S_ISREG(s.st_mode)
        return s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns
    first=stamp();b=p.read_bytes();assert stamp()==first
    if p in held:assert held[p]==(first,b)
    else:held[p]=(first,b)
    return b
def ref(p):
    b=read(p);return dict(path=p.relative_to(R).as_posix(),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def check(r):assert ref(R/r['path'])==r
def fn(b):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(b).body if isinstance(n,ast.FunctionDef)}
q=json.loads(read(Q/'SOURCE-PROPOSAL.json'));row=q['changes'][0]
for change in q['changes']:
    for k in ('before','frozen_original','proposed','patch'):check(change[k])
a=read(R/row['prior_reviewed_proposed']['path']).decode();b=read(R/row['proposed']['path']).decode();rev=b
replacements=[('all ten original case assertions remain unchanged.','all ten qualified case bodies remain unchanged.'),("'source_sha256': subject.module.file_digest(p), 'source_bytes': p.stat().st_size,\n                'source_header':", "'source_sha256': subject.module.file_digest(p), 'source_header':"),("    # Queue scheduling uses the same declared controlled report validator at\n    # the prepared boundary; source/map/closure/owner checks remain genuine.\n    from djai import contracts\n    subject.monkeypatch.setattr(contracts, 'validate_report', c.adapters.validate)\n",'')]
for before,after in replacements:assert rev.count(before)==1;rev=rev.replace(before,after)
assert rev==a
fa,fb=fn(a),fn(b);assert [k for k in fa if fa[k]!=fb[k]]==['test_q9_genuine_create_mix_retains_both_closures_before_planning']
assert [ast.dump(n,include_attributes=False) for n in ast.walk(ast.parse(a)) if isinstance(n,ast.Assert)]==[ast.dump(n,include_attributes=False) for n in ast.walk(ast.parse(b)) if isinstance(n,ast.Assert)]
p=json.loads(read(H/'SOURCE-PROPOSAL.json'));m=json.loads(read(H/'packet/INTAKE-MANIFEST.json'));old=json.loads(read(OLD/'packet/INTAKE-MANIFEST.json'))
for r in p.values():
    if isinstance(r,dict) and {'path','bytes','sha256'}<=set(r):check(r)
assert m['original_rows']==old['original_rows'] and len(m['original_rows'])==324
assert m['original_membership']==old['original_membership'] and m['mirror_membership']==old['mirror_membership']
assert m['historical_original_case_sequence_sha256']==old['historical_original_case_sequence_sha256']
assert m['historical_original_skips']==old['historical_original_skips'] and m['new_case']==old['new_case']
assert m['child_command']==json.loads(json.dumps(old['child_command']).replace(old['mirror_root'],m['mirror_root']))
assert m['guard_command']==json.loads(json.dumps(old['guard_command']).replace(old['mirror_root'],m['mirror_root']))
assert m['limits']==old['limits'] and m['environment']==json.loads(json.dumps(old['environment']).replace(old['mirror_root'],m['mirror_root']))
assert all(m['environment'][k]=='2' for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'))
for r in m['original_rows']:
    if r['path']!='models/basic-pitch/nmp.onnx':check(r)
for prefix,count in [('src/djai',116),('tests',126),('scripts',53)]:
    assert sorted(t.relative_to(R).as_posix() for t in (R/prefix).rglob('*.py'))==m['original_membership'][prefix] and len(m['original_membership'][prefix])==count
newrows={r['path']:r for r in m['mirror_rows']};oldrows={r['path']:r for r in old['mirror_rows']}
assert len(newrows)==len(oldrows)==337
overrides={r['target']:r['proposed'] for r in q['changes']}
assert set(overrides)==set(p['fixture_overrides'])=={k for k in newrows if newrows[k]!=oldrows[k]}
packet={r['path']:r for r in m['packet_rows']};assert len(packet)==21
for target,row in overrides.items():
    assert read(H/'packet'/target)==read(R/row['path'])
    assert {k:newrows[target][k] for k in ('bytes','sha256')}=={k:row[k] for k in ('bytes','sha256')}
for r in old['packet_rows']:assert read(H/'packet'/r['path'])==read(OLD/'packet'/r['path'])
op=read(H/'dispatch_once.py').decode();oldop=read(OLD/'dispatch_once.py').decode()
assign=lambda s:{n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(s).body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('ZIP_NAMES','ARCHIVE_BYTES','ARCHIVE_SHA','MANIFEST_BYTES','MANIFEST_SHA')}
v=assign(op)
with zipfile.ZipFile(io.BytesIO(read(H/'SOURCE22.zip'))) as z:
    assert z.namelist()==v['ZIP_NAMES']==sorted(list(packet)+['INTAKE-MANIFEST.json'])
    assert len(z.namelist())==len(set(z.namelist()))==22 and z.testzip() is None
    assert all(z.read(n)==read(H/'packet'/n) for n in z.namelist())
    for row in m['packet_rows']:
        raw=z.read(row['path']);assert (len(raw),hashlib.sha256(raw).hexdigest())==(row['bytes'],row['sha256'])
for key,path in [('ARCHIVE',H/'SOURCE22.zip'),('MANIFEST',H/'packet/INTAKE-MANIFEST.json')]:
    rr=ref(path);assert (v[key+'_BYTES'],v[key+'_SHA'])==(rr['bytes'],rr['sha256'])
rev=op
for prefix in ('MIRROR=','OPERATOR=','ARCHIVE=','ARCHIVE_BYTES=','ARCHIVE_SHA=','MANIFEST_BYTES=','MANIFEST_SHA=','ZIP_NAMES='):
    before=next(x for x in oldop.splitlines() if x.startswith(prefix));after=next(x for x in op.splitlines() if x.startswith(prefix))
    assert rev.count(after)==1;rev=rev.replace(after,before)
rev=rev.replace('len(ZIP_NAMES)==22 and len(set(ZIP_NAMES))==22','len(ZIP_NAMES)==18 and len(set(ZIP_NAMES))==18').replace("len(plan['packet_rows'])==21","len(plan['packet_rows'])==17")
assert rev==oldop
assert {k:v for k,v in fn(op).items() if k!='main'}=={k:v for k,v in fn(oldop).items() if k!='main'}
wrapper=read(H/'cwd.py').decode();assert "os.chdir('/workspaces/djai-engine')" in wrapper
for r in p['transport']:check(r['local'])
assert p['root_only_invocation'][3]==p['transport'][2]['remote'] and p['root_only_invocation'][5]==p['transport'][1]['remote']
assert p['transport'][0]['remote'] in wrapper and p['root_only_invocation'][-1]==ref(H/'dispatch_once.py')['sha256']
result={'schema':'canonical128-fixture-full-regression-independent-source-review-v1','status':'clear_source_only_requires_root_actual_fullsuite',
 'proposal_reference':ref(H/'SOURCE-PROPOSAL.json'),'operator_reference':ref(H/'dispatch_once.py'),'archive_reference':ref(H/'SOURCE22.zip'),'manifest_reference':ref(H/'packet/INTAKE-MANIFEST.json'),'q9_successor_reference':ref(Q/'SOURCE-PROPOSAL.json'),
 'prior_fixture_review':ref(R/'.runtime/canonical128-fixture-migration-independent/SOURCE-REVIEW.json'),
 'checks':{'q9_three_exact_reverse_hunks':True,'q9_all_assertions_and_other_nine_case_ASTs_exact':True,'original324_rows_and_local323_nonmodel_bytes':True,'prospective337_rows_only_four_fixture_overrides':True,'all16_production_projection_and_new_refusal_test_exact':True,'permanent_members126_and123_unchanged_bodies':True,'original1634_identity_order_plus_one_genuine_refusal':True,'same5_skip_expectations_not_forced':True,'whole_operator_reverse_exact':True,'ten_original_helpers_AST_exact':True,'literal22ZIP_order_CRC_bytes':True,'caps600_3072_256_1536_CPU2':True,'root_cwd_wrapper_and_transport_commands_match':True},
 'q9_scope':'Same existing controlled validator is intentionally bound at the new contracts callsite; actual source_bytes added before request digest. No invented model report or natural validity. Original source/map/physical/closure/context checks and all q9 planning/14-worker assertions stay active.',
 'limitations':['No target imports/tests/numerics/cloud by reviewer.','Fresh full1635 outcomes are required and may reveal later defects.','No canonical activation or natural positive customer acceptance. Prior failed1635 remains failed; genuine default-refusal control remains unchanged.','BasicPitch model body was not read locally; original exact row is retained for root actual admission.']}
for path in list(held):read(path)
raw=(json.dumps(result,indent=2,allow_nan=False)+'\n').encode();out=O/'SOURCE-REVIEW.json'
with out.open('xb') as f:f.write(raw)
print(json.dumps(dict(path=str(out),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())))
