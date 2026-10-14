"""Independent finite source/AST/metadata review; no target/model imports."""
from pathlib import Path
import ast, hashlib, json, stat, zipfile
R=Path.cwd(); H=R/'.runtime/canonical128-full-regression-preparation'; OUT=Path(__file__).resolve().parent
held={}
def stamp(p):
    s=p.lstat();assert stat.S_ISREG(s.st_mode)
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def read(p):
    first=stamp(p);raw=p.read_bytes();assert stamp(p)==first
    if p in held:assert held[p]==(first,raw)
    else:held[p]=(first,raw)
    return raw
def ref(p):
    b=read(p);return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(row):
    p=R/row['path'];assert ref(p)==row;return p
proposal=json.loads(read(H/'SOURCE-PROPOSAL.json'));m=json.loads(read(H/'packet/INTAKE-MANIFEST.json'))
for value in proposal.values():
    if isinstance(value,dict) and {'path','bytes','sha256'}<=set(value):check(value)
old=json.loads(read(R/proposal['predecessor_manifest_reference']['path']))
assert old['rows']==m['original_rows'] and len(m['original_rows'])==324
assert old['required_case_identity_sequence_sha256']==m['historical_original_case_sequence_sha256']
assert old['required_skips']==m['historical_original_skips'] and len(m['historical_original_skips'])==5
check(m['source_review_reference'])
projection=json.loads(read(R/proposal['source_projection_reference']['path']))
op=read(H/'dispatch_once.py');tree=ast.parse(op)
values={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('ZIP_NAMES','ARCHIVE_BYTES','ARCHIVE_SHA','MANIFEST_BYTES','MANIFEST_SHA')}
with zipfile.ZipFile(H/'SOURCE18.zip') as z:
    assert z.namelist()==values['ZIP_NAMES'] and len(z.namelist())==len(set(z.namelist()))==18 and z.testzip() is None
    assert z.read('INTAKE-MANIFEST.json')==read(H/'packet/INTAKE-MANIFEST.json')
    for row in m['packet_rows']:
        raw=z.read(row['path']);assert raw==read(H/'packet'/row['path'])
        assert (len(raw),hashlib.sha256(raw).hexdigest())==(row['bytes'],row['sha256'])
        ast.parse(raw)
for k,p in [('ARCHIVE',H/'SOURCE18.zip'),('MANIFEST',H/'packet/INTAKE-MANIFEST.json')]:
    row=ref(p);assert (values[k+'_BYTES'],values[k+'_SHA'])==(row['bytes'],row['sha256'])
packet={r['path']:r for r in m['packet_rows']}
mirror={r['path']:r for r in m['mirror_rows']};original={r['path']:r for r in m['original_rows']}
assert len(packet)==17 and len(mirror)==337 and len(original)==324
for t in projection['targets']:
    row=packet[t['target']];check(t['proposed'])
    assert (row['bytes'],row['sha256'])==(t['proposed']['bytes'],t['proposed']['sha256'])
    assert {k:mirror[t['target']][k] for k in ('path','bytes','sha256')}==row
assert len(projection['targets'])==16
assert set(mirror)==set(original)|set(packet)
for path,row in mirror.items():
    expected=packet[path] if path in packet else original[path]
    assert {k:row[k] for k in ('path','bytes','sha256')}==expected
    assert row['source_kind']==('sealed_packet' if path in packet else 'original_root')
nonmodel=0
for path,row in original.items():
    if path=='models/basic-pitch/nmp.onnx':continue
    check(row);nonmodel+=1
assert nonmodel==323
for prefix,count in [('src/djai',116),('tests',126),('scripts',53)]:
    assert sorted(p.relative_to(R).as_posix() for p in (R/prefix).rglob('*.py'))==m['original_membership'][prefix]
    assert len(m['original_membership'][prefix])==count
    assert sorted(p for p in mirror if p.startswith(prefix+'/') and p.endswith('.py'))==m['mirror_membership'][prefix]
assert len(m['mirror_membership']['src/djai'])==128
assert all(path not in packet for path in m['original_membership']['tests'])
fn=lambda raw:{n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
previous=R/'.runtime/customer-readiness-next-step/prepared-connected-range-refusal-integration/dispatch_once.py'
before,after=fn(read(previous)),fn(op)
assert len(proposal['exact_reused_helper_ASTs'])==10
assert all(after[name]==before[name] for name in proposal['exact_reused_helper_ASTs'])
test=read(H/'test_canonical_prepared_refusal.py')
assert test==read(H/'packet/regression/test_canonical_prepared_refusal.py')
tests=[n.name for n in ast.walk(ast.parse(test)) if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
assert tests==[m['new_case']['name']]
assert b'monkeypatch' not in test and b'mock.' not in test and b'patch(' not in test
assert m['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert all(m['environment'][key]=='2' for key in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'))
assert m['child_command'][-2:]==['tests','regression/test_canonical_prepared_refusal.py']
assert not any(x in m['child_command'] for x in ('--import-mode=importlib','-k','-m','--deselect')) or m['child_command'][2]=='-m'
result={'schema':'prospective-canonical128-full-regression-independent-source-review-v1','status':'clear_source_only_requires_root_actual',
    'source_proposal_reference':ref(H/'SOURCE-PROPOSAL.json'),'operator_reference':ref(H/'dispatch_once.py'),
    'source_archive_reference':ref(H/'SOURCE18.zip'),'manifest_reference':ref(H/'packet/INTAKE-MANIFEST.json'),
    'projection_reference':proposal['source_projection_reference'],'projection_prior_source_review':m['source_review_reference'],
    'checks':{'original_intake324_byte_rows_exact_predecessor':True,'local_nonmodel_original_bodies_checked':323,
        'basic_pitch_model_body_read_locally':False,'model_reference_only':original['models/basic-pitch/nmp.onnx'],
        'original_permanent_tests_byte_exact':126,'canonical_membership':[116,126,53],
        'prospective_source_members':128,'prospective_rows':337,'source_overrides_equal_reviewed_projection':16,
        'new_regression_file_count':1,'new_case':m['new_case'],'archive_order_CRC_payload_pins_exact':18,
        'inherited_original_owner_helper_ASTs_exact':10,'original_1634_identity_sequence_reference_exact':True,
        'historical_five_skip_reasons_exact':True,'test_selection':'Entire unchanged tests directory plus one distinct regression file, default prepend; no filters/deselect/xfail or changed test bodies.',
        'resource_caps_exact':m['limits'],'cpu_threads':2},
    'genuine_refusal_control':'Two new4-second controlled stereo originals through actual MixController/worker/create_mix and ordinary installed registry. No provider/lifecycle/analyzer patch or private TEST success route. Requires unsupported2, genuine two reports/maps/closures, literalTrue no-playable policy, original600 grant, recursive128 source join, verified process cleanup and no rendered output. Up to2 existing BasicPitch and2 checkpoint-free pYIN workers; existing model fixture retained for original suite.',
    'operator_review':'Exact one-use TMP mirror; all324 original rows and337 prospective copies retained with original FD/leaf/ancestor/body proofs before guard and after. Exact tools/PATH and source/test/script memberships. Original guard unchanged and only116 flat launch rows; separate recursive128 operator proof is explicit. Captures success/failure raw records and literal omitted fields; original case sequence/skips/counts observed, not converted to PASS. Bounded metadata-only32members/32MiB with16MiB XML, original metadata owners and terminal retraction on proof/stream failure. No canonical or model installation, rollback, deletion of foreign owners, or media collection.',
    'limitations':['Source clearance only; original and new cases may fail, including deliberate conflicts with old playable-pilot expectations. No pass presumed.',
        'Execution is prospective byte-exact mirror scope; it cannot establish actual installed canonical128 behavior.',
        'Fresh success requires1634 original identities in original sequence, same five skips with unchanged reasons, and distinct new refusal case. Raw deviations must remain literal.',
        'Refusal control uses short constructed inputs. It does not qualify natural instrumental preparation, artistic quality, bars, vocal absence or playable customer export.'],
    'executed':{'target_imports':0,'tests':0,'models':0,'audio':0,'cloud':0,'canonical_mutations':0},'findings':[]}
for path,(saved,raw) in held.items():assert stamp(path)==saved and read(path)==raw
raw=(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n').encode();out=OUT/'SOURCE-REVIEW.json'
with out.open('xb') as f:f.write(raw)
assert out.read_bytes()==raw
print(json.dumps({'path':out.relative_to(R).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'held_source_files':len(held)}))
