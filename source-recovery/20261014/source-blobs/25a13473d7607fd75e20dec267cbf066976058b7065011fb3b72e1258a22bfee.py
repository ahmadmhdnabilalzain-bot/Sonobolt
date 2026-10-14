"""Source/stdlib metadata construction only. Does not import or run subjects."""
import ast, hashlib, json, re, uuid, zipfile
from pathlib import Path
ROOT=Path.cwd(); HOME=ROOT/'.runtime/natural-observation-joint-decoder'; P=HOME/'payload'
T=ROOT/'.runtime/guitarset-eight-bar-development-preparation/executable-preparation'
def enc(v): return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def ref(p,path=None):
    b=p.read_bytes();return {'path':path or p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(p,b):
    with p.open('xb') as f:f.write(b)
attempt=uuid.uuid4().hex
remote='/tmp/djai-joint-logit-decoder-'+attempt
opremote='/tmp/dispatch_joint_logit_decoder_'+attempt+'.py'
zipremote='/tmp/joint-logit-decoder-source-'+attempt+'.zip'
qpath=ROOT/'.runtime/guitarset-eight-bar-actual-independent/QUALIFIED.json';qraw=qpath.read_bytes();q=json.loads(qraw)
assert (len(qraw),hashlib.sha256(qraw).hexdigest())==(85891,'fb42b46e78d6c4d97da231f03db0f813ed35a0888685593ef963c685b79f4dd2')
write(P/'ORIGINAL-QUALIFIED.json',qraw)
sourcezip=ROOT/'.runtime/guitarset-eight-bar-stream-actual-214fbc00db56440da18451a32b9d3864-restored-cwd/ORIGINAL-METADATA.zip'
assert ref(sourcezip)['sha256']=='93fbf52c62460f9cea05e7fb32d634239496cf82792398caf55c6f1f5f3a60cc'
cases=[]
with zipfile.ZipFile(sourcezip) as z:
    assert z.testzip() is None
    for i,r in enumerate(q['per_source']):
        member='workers/'+r['artifact_reference']['path'].split('/worker-',1)[1]
        member='workers/worker-'+member.removeprefix('workers/')
        raw=z.read(member);a=json.loads(raw)
        assert (len(raw),hashlib.sha256(raw).hexdigest())==(r['artifact_reference']['bytes'],r['artifact_reference']['sha256'])
        name='ARTIFACT-'+str(i)+'.json';write(P/name,raw)
        cases.append({'id':r['id'],'audio':r['source_reference'],'annotation':r['annotation_reference'],
            'native_header':r['native_header'],'artifact_copy':name,'artifact_original_reference':r['artifact_reference'],
            'logits':{'path':a['raw_logits']['path'],'bytes':9446,'sha256':a['raw_logits']['sha256']}})
write(P/'assess_saved.py',(T.parent/'assess_saved.py').read_bytes())
oldprotocol=json.loads((T/'payload/PROTOCOL.json').read_bytes())
algorithm={'schema':'joint-logit-decoder-fixed-algorithm-v1','status':'prospectively_fixed_before_execution',
 'emissions':'Independent Bernoulli frame labels for beat and downbeat. Baseline sums log(1-sigmoid(logit)) over all frames/heads. Pulse adds beat logit; phase zero adds downbeat logit. Weights exactly one.',
 'timeline':{'fps':50,'maximum_frames':1501,'actual_original_expected_frames':1117,'expected_dtype':'float32'},
 'state_domain':{'group_counts':[2,3,4,6],'period_frames':list(range(14,55)),'adjacent_period_change_limit':1,'paths_per_state':2},
 'priors':'Uniform group, initial period, initial bar phase and initial event offset 0..period-1. Uniform transition over allowed next periods; right censor sums transition probability for next event outside original timeline.',
 'candidate_retention':'Two best complete terminal paths per group/last period across all terminal phases/times/ranks; deduplicate same pulse/downbeat sequences, keep highest latent-path likelihood. At most 328 exports. This is not an exhaustive posterior or marginal sequence probability.',
 'primary':'Highest fixed full log likelihood; stable group/event/terminal-period ordering breaks ties for preregistered scoring only. No customer winner.',
 'ambiguity':'Retain every exported alternative; mark gap<=ln(10) as descriptive comparable retained likelihood. No confidence calibration or absence-of-other-hypotheses claim.',
 'reference_barrier':'Decode both NPZs and publish all predictions before parsing either JAMS or the historical Q that includes reference scores. Original minimal model predictions are historical comparator only.',
 'fixed_without_reference_fit':True,'reference_offsets_weights_threshold_fitting':False,
 'limitations':['Integer frame quantization','Bounded local tempo drift, not arbitrary rubato','Assumed pulse grouping is not verified meter or musical unit','Complete latent paths only; sparse/ambiguous model heads can yield wrong primary','Same composition and GuitarSet training overlap; no heldout/Arabic/product acceptance']}
write(P/'ALGORITHM.json',enc(algorithm))
protocol={'schema':'saved-logit-joint-decoder-protocol-v1','status':'held_source_only_unexecuted','cases':cases,
 'measurement':oldprotocol['measurement'],'original_qualification_reference':ref(qpath),
 'original_metadata_archive_reference':ref(sourcezip),'unchanged_assessor_reference':ref(P/'assess_saved.py','assess_saved.py'),
 'input_scope':'Exactly two complete already produced native-soxr model logit arrays. No audio/model loading, inference, separation, renders, crop, offset or gained substitute.',
 'reference_scope':'Exact same eight eligible development windows and unchanged tolerances; all alternatives scored descriptively, no reference-selected winner.',
 'qualification':'Development comparison only; training overlap and same composition. No calibrated meter/phrase/intro eligibility/Arabic generalization.',
 'limits':oldprotocol['limits'],'maximum_model_calls':0,'maximum_audio_calls':0,'maximum_render_calls':0}
write(P/'PROTOCOL.json',enc(protocol))
manifest=json.loads((T/'payload/COMMAND-MANIFEST.json').read_bytes())
oldattempt=manifest['attempt']; manifest=json.loads(json.dumps(manifest).replace(oldattempt,attempt).replace('/tmp/djai-guitarset-eight-bar-','/tmp/djai-joint-logit-decoder-'))
manifest.update(schema='joint-logit-decoder-command-v1',expected_software_controls=5,maximum_model_calls=0,maximum_beat_calls=0,
 reference_timing_barrier=algorithm['reference_barrier'])
del manifest['expected_arithmetic_controls']
write(P/'COMMAND-MANIFEST.json',enc(manifest))
freeze=json.loads((T/'payload/SOURCE-FREEZE.json').read_bytes())
for r in freeze['external_files']:assert ref(ROOT/r['path'])==r,r['path']
freeze.update(schema='saved-logit-joint-decoder-source-freeze-v1',candidate_root=remote,
    owned_files=[ref(p,p.name) for p in sorted(P.iterdir())],row_count=306,
    scope='Source-only saved-logit decoder development experiment; zero model/audio/render calls.')
assert len(freeze['owned_files'])==10 and len(freeze['external_files'])==296
write(P/'SOURCE-FREEZE.json',enc(freeze))
for p in P.glob('*.py'):ast.parse(p.read_bytes(),filename=str(p))
zp=HOME/'SOURCE11.zip';names=[r['path'] for r in freeze['owned_files']]+['SOURCE-FREEZE.json']
with zipfile.ZipFile(zp,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name in names:z.writestr(name,(P/name).read_bytes())
with zipfile.ZipFile(zp) as z:
    assert z.namelist()==names and z.testzip() is None
    for name in names:assert z.read(name)==(P/name).read_bytes()
s=(T/'dispatch_once.py').read_text()
s=s.replace('Root-only two whole-source GuitarSet calls and development assessment; no activation.','Root-only saved-logit joint decoder development assessment; zero model or audio calls.')
s=s.replace('/tmp/djai-guitarset-eight-bar-'+oldattempt,remote).replace('/tmp/dispatch_guitarset_eight_bar_once_'+oldattempt+'.py',opremote)
for key,p in [('FREEZE',P/'SOURCE-FREEZE.json'),('MANIFEST',P/'COMMAND-MANIFEST.json'),('ARCHIVE',zp)]:
    r=ref(p);s=re.sub(key+'_BYTES=\d+',key+'_BYTES='+str(r['bytes']),s)
    s=re.sub(key+"_SHA='[a-f0-9]+'",key+"_SHA='"+r['sha256']+"'",s)
s=s.replace("'guitarset-eight-bar-executable-source-freeze-v1'","'saved-logit-joint-decoder-source-freeze-v1'")
s=s.replace("freeze['row_count']==303 and len(freeze['owned_files'])==7","freeze['row_count']==306 and len(freeze['owned_files'])==10")
s=s.replace("len(rows)==8 and len({row['path'] for row in rows})==8","len(rows)==11 and len({row['path'] for row in rows})==11").replace('len(z.infolist())==8','len(z.infolist())==11')
s=s.replace("'guitarset-whole-source-assessment-command-v1' and plan['expected_arithmetic_controls']==5","'joint-logit-decoder-command-v1' and plan['expected_software_controls']==5")
s=s.replace("plan['attempt']=='"+oldattempt+"'","plan['attempt']=='"+attempt+"'")
s=s.replace('==(2,2,0,0,0)','==(0,0,0,0,0)')
needle="    guard=ROOT/'.runtime/run_guarded_check_tmp.py';assert held[guard][2:]==(GUARD_BYTES,GUARD_SHA)"
insert="""    protocol=json.loads(payload['PROTOCOL.json'])
    assert protocol['schema']=='saved-logit-joint-decoder-protocol-v1' and len(protocol['cases'])==2
    for case in protocol['cases']:
        for role in ('logits','annotation'):
            row=case[role];path=Path(row['path']) if role=='logits' else safe(ROOT,row['path'])
            assert path.is_absolute() and row['bytes']<=16*1024**2
            held[path]=hold(path,row['bytes'],row['sha256'])
"""
assert s.count(needle)==1;s=s.replace(needle,insert+needle)
s=s.replace('guitarset-eight-bar-dispatch-v1','joint-logit-decoder-dispatch-v1').replace("'rows':303","'rows':306").replace('guitarset-eight-bar-terminal-v1','joint-logit-decoder-terminal-v1')
s=s.replace('whole-guitarset-eight-bar-assessment-runner-v1','saved-logit-joint-decoder-runner-v1')
s=s.replace("value['model_calls']==2 and value['arithmetic_controls']['passed']==5 and len(value['cases'])==2","value['model_calls']==0 and value['audio_calls']==0 and value['software_controls']['passed']==5 and len(value['assessments'])==2")
a=s.index("    allowed=('job.json'");b=s.index("    for leaf in ('DISPATCH.json'",a);s=s[:a]+s[b:]
s=s.replace('guitarset-eight-bar-original-metadata-stream-v1','joint-logit-decoder-original-metadata-stream-v1').replace('GUITARSET_EIGHT_BAR_METADATA','JOINT_DECODER_METADATA')
op=HOME/'dispatch_once.py';write(op,s.encode())
ta=ast.parse((T/'dispatch_once.py').read_bytes());tb=ast.parse(op.read_bytes())
helpers=('parents','read','physical','fields','hold','capture','prove','publish','encode','members')
for name in helpers:
    def node(t):return next(x for x in t.body if isinstance(x,ast.FunctionDef) and x.name==name)
    assert ast.dump(node(ta),include_attributes=False)==ast.dump(node(tb),include_attributes=False),name
constants={n.targets[0].id:ast.literal_eval(n.value) for n in tb.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('FREEZE_BYTES','FREEZE_SHA','MANIFEST_BYTES','MANIFEST_SHA','ARCHIVE_BYTES','ARCHIVE_SHA')}
rr=ref(op)
proposal={'schema':'joint-decoder-source-proposal-v1','status':'held_source_only_unexecuted','attempt':attempt,
 'operator':rr,'source_archive':ref(zp),'source_freeze':ref(P/'SOURCE-FREEZE.json'),'manifest':ref(P/'COMMAND-MANIFEST.json'),
 'payloads':freeze['owned_files'],'row_count':306,'zip_names_exact':names,'unchanged_helpers':list(helpers),
 'predecessor_operator':ref(T/'dispatch_once.py'),'external_current_source_membership':[116,126,53],
 'remote_operator':opremote,'remote_archive':zipremote,'candidate_root':remote,
 'invocation':['/workspaces/djai-engine/.venv/bin/python','-I','-B',opremote,'--no-jobs-asserted','--archive',zipremote,'--operator-bytes',str(rr['bytes']),'--operator-sha256',rr['sha256']],
 'cwd':'/workspaces/djai-engine','metadata_frame_prefix':'JOINT_DECODER_METADATA',
 'local_validation':'Stdlib source AST, all source hashes and exact ZIP names/CRC/bytes only; no subject imports, controls, decoding, model/audio calls or reference scoring.',
 'scope':'Five software controls then two saved full-logit decodes, zero new inference/audio/render calls, unchanged8-window scorer. Model truth and natural/product acceptance remain unearned.'}
write(HOME/'SOURCE-PROPOSAL.json',enc(proposal))
print(json.dumps({p.name:ref(p) for p in (op,zp,P/'SOURCE-FREEZE.json',P/'COMMAND-MANIFEST.json',HOME/'SOURCE-PROPOSAL.json')},indent=2))
