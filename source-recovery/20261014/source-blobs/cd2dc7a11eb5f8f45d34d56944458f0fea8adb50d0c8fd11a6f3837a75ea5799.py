"""Source/stdlib-only authoring. Never imports experiment or numerical modules."""
from pathlib import Path
import ast,hashlib,json,re,uuid,zipfile
R=Path.cwd();H=R/'.runtime/official-native-logit-comparison';P=H/'payload';P.mkdir(exist_ok=False)
O=R/'.runtime/natural-observation-joint-decoder';A=R/'.runtime/guitarset-eight-bar-development-preparation'
def enc(v):return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def ref(p,path=None):
 b=p.read_bytes();return {'path':path or p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(p,b):
 with p.open('xb') as s:s.write(b)
def sub(s,a,b):
 assert s.count(a)==1,a;s=s.replace(a,b);return s
attempt=uuid.uuid4().hex;remote='/tmp/djai-official-native-logits-'+attempt;opremote='/tmp/dispatch_official_native_logits_'+attempt+'.py';zipremote='/tmp/official-native-logits-source-'+attempt+'.zip'
for name in ('ARTIFACT-0.json','ARTIFACT-1.json','ORIGINAL-QUALIFIED.json','assess_saved.py'):write(P/name,(O/'payload'/name).read_bytes())
write(P/'assessment_controls.py',(A/'assessment_controls.py').read_bytes())
inventorypath=R/'.runtime/cloud-reports/b03-final0-dbn-runtime-admission1.json';inventory=json.loads(inventorypath.read_bytes())
versions={k:inventory['distribution_closure'][k]['version'] for k in ('beat-this','madmom','numpy','scipy','torch','einops','mido')}
paths={v['resolved_path'] for k in ('beat-this','madmom','einops','mido') for v in inventory['distribution_closure'][k]['members']}
for k in ('numpy','scipy','torch'):
 paths.update(v['resolved_path'] for v in inventory['distribution_closure'][k]['members'] if v['record_member'].endswith(('/METADATA','/RECORD')))
runtime_rows=[v for v in inventory['files'] if v['path'] in paths];assert len(runtime_rows)==len(paths)
assert not any('/models/' in v['path'] or v['path'].endswith(('.ckpt','.pt','.pkl')) for v in runtime_rows)
current=R/'.runtime/beat-this-installed-decoder-source-current';retained=json.loads((current/'RETAINED.json').read_bytes())
for v in retained['source_rows']:
 p=current/'source/model'/Path(v['path']).name;assert ref(p)['sha256']==v['sha256'];assert next(r for r in runtime_rows if r['path']==v['path'])['sha256']==v['sha256']
abi=R/'.runtime/cloud-reports/madmom-build-action-64fb5f56078047ff9a98bf0aaf8895cc/mandatory_actual_abi_dbn-stdout.txt';assert ref(abi)['sha256']==inventory['compiled_import_receipt']['sha256']
runtime={'schema':'official-native-logit-runtime-v1','historical_inventory_reference':ref(inventorypath),'historical_actual_constructor_reference':ref(abi),'current_two_source_probe_reference':ref(current/'RETAINED.json'),'versions':versions,'required_files':runtime_rows,'module_prefixes':['beat_this','madmom','einops','mido'],'scope':'Exact historical code-only madmom/BeatThis/einops/mido distribution files, NumPy/SciPy/Torch metadata+RECORD. Reprove all required original files inside actual scope; no claim of complete native-library runtime closure or current import success before execution. No model files.'}
write(P/'RUNTIME.json',enc(runtime))
protocol=json.loads((O/'payload/PROTOCOL.json').read_bytes());protocol.update(schema='official-native-logit-protocol-v1',reference_scope='Same unchanged eight development windows, report both fixed methods; no reference-selected winner.',runtime_reference=ref(P/'RUNTIME.json','RUNTIME.json'))
protocol['methods']={'minimal':{'type':'minimal','fps':50},'dbn':{'type':'dbn','fps':50,'beats_per_bar':[3,4],'min_bpm':55.0,'max_bpm':215.0,'transition_lambda':100,'installed_madmom_defaults':{'num_tempi':60,'observation_lambda':16,'threshold':0.05,'correct':True,'num_threads':1}}}
protocol['qualification']='GuitarSet development comparison with known training-set overlap and same composition. DBN only hypothesizes3/4 pulses per cycle; no general2/6-meter, beat-unit, phrase, Arabic or intro eligibility claim.'
protocol['comparison']='Official minimal and DBN on the exact same complete native-soxr float32 logits; no audio/decode/model/checkpoint/separation call. Both methods for both sources saved before JAMS or old scored qualification is parsed.'
write(P/'PROTOCOL.json',enc(protocol))
wrapper='''"""Direct installed official postprocessors; no model, weights, fitting or reference input."""
def decode_official(beat, downbeat, guard):
    import numpy as np
    import torch
    from beat_this.model.postprocessor import Postprocessor
    torch.set_num_threads(2)
    a=torch.from_numpy(beat.copy());b=torch.from_numpy(downbeat.copy())
    result={}
    for method in ('minimal','dbn'):
        guard()
        decoder=Postprocessor(type=method,fps=50)
        guard()
        with torch.inference_mode():
            beats,downbeats=decoder(a,b)
        guard()
        for values in (beats,downbeats):
            if values.ndim!=1 or not np.isfinite(values).all() or np.any(np.diff(values)<=0) or np.any(values<0) or np.any(values>=len(beat)/50):
                raise ValueError('Official prediction must be ordered finite native-frame times.')
        if method=='dbn' and (decoder.dbn.beats_per_bar.tolist()!=[3,4] or decoder.dbn.fps!=50 or decoder.dbn.threshold!=0.05 or decoder.dbn.correct is not True):
            raise ValueError('Pinned official DBN configuration differs.')
        result[method]={'beats_seconds':beats.tolist(),'downbeats_seconds':downbeats.tolist()}
    return {'methods':result,'new_model_calls':0,'new_audio_calls':0,'selected_customer_winner':None}
'''
write(P/'official_decoder.py',wrapper.encode())
s=(O/'payload/run_assessment.py').read_text()
s=sub(s,'from joint_decoder import decode_saved_logits','from official_decoder import decode_official')
s=sub(s,'from decoder_controls import run_controls','from assessment_controls import run_controls')
s=sub(s,'    import numpy as np\n','')
s=s.replace('saved-logit-joint-decoder','official-native-logit').replace('joint-decoder-both-predictions-sealed-v1','official-native-logit-both-methods-sealed-v1')
s=sub(s,"        guard(); outcome['software_controls'] = run_controls(guard)","""        runtime=record(HERE/'RUNTIME.json',protocol['runtime_reference'])
        runtime_by_path={r['path']:r for r in runtime['required_files']}
        for row in runtime['required_files']:retain(row['path'],row)
        from importlib import metadata
        actual_versions={name:metadata.version(name) for name in runtime['versions']}
        if actual_versions!=runtime['versions']:raise ValueError('Original installed release versions differ.')
        def imported_runtime():
            rows=[]
            for name,module in sorted(sys.modules.items()):
                if not any(name==p or name.startswith(p+'.') for p in runtime['module_prefixes']):continue
                path=getattr(module,'__file__',None)
                if path is None:continue
                if path not in runtime_by_path:raise ValueError('Unexpected official runtime module path: '+name)
                retain(path,runtime_by_path[path]);rows.append({'module':name,'reference':runtime_by_path[path]})
            return rows
        guard(); outcome['software_controls'] = run_controls()
        guard()
        import numpy as np
        outcome['runtime_versions']=actual_versions""")
s=sub(s,'prediction = decode_saved_logits(beat.tolist(),down.tolist(),fps=50,guard=guard)','prediction = decode_official(beat,down,guard)\n                prediction[\'official_imported_modules\']=imported_runtime()')
s=sub(s,"'scoring_primary_rule':'highest fixed generative likelihood; stable event-order tie break'","'scoring_primary_rule':'Both fixed official methods reported; no reference-selected winner'")
a=s.index('            alternatives = []; primary_full = None');b=s.index('        observed = budget.clock()',a)
s=s[:a]+'''            methods={}
            for method in ('minimal','dbn'):
                view=deepcopy(original_artifacts[i]);view['prediction']=deepcopy(decoded[i]['methods'][method])
                score=score_reference(reference,view,row['native_header'],protocol['measurement'])
                if score['window_denominator']!=4:raise ValueError('Exact four original reference windows per source required.')
                methods[method]=score
            baseline=score_reference(reference,original_artifacts[i],row['native_header'],protocol['measurement'])
            minimal_equal=all(decoded[i]['methods']['minimal'][key]==original_artifacts[i]['prediction'][key]
                for key in ('beats_seconds','downbeats_seconds'))
            scores.append({'id':row['id'],'source_reference':row['audio'],'logits_reference':row['logits'],
                'methods':methods,'original_minimal_baseline_scores':baseline,
                'official_minimal_equals_original_predictions':minimal_equal})
        outcome.update(status='complete_development_assessment_only',assessments=scores,
            prediction_seal_reference=seal_ref,reference_timing_read_before_prediction_seal=False,
            windows_passing_by_method={method:sum(v['methods'][method]['development_windows_passing'] for v in scores) for method in ('minimal','dbn')},
            window_denominator=8,heldout_generalization=False,entry_eligible=False,
            official_runtime_modules=imported_runtime(),runtime_scope=runtime['scope'])
''' +s[b:]
write(P/'run_assessment.py',s.encode())
manifest=json.loads((O/'payload/COMMAND-MANIFEST.json').read_bytes());oldattempt=manifest['attempt'];oldremote=manifest['candidate_metadata_root'];manifest=json.loads(json.dumps(manifest).replace(oldremote,remote).replace(oldattempt,attempt))
manifest.update(schema='official-native-logit-command-v1',reference_timing_barrier=protocol['comparison'],expected_arithmetic_control_names=['C1_exact_eight_mixed_meter_cycles_and_ninth_boundary','C2_eight_pulses_do_not_satisfy_eight_cycles','C3_missing_explicit_ninth_predicted_boundary_refuses','C4_missing_reference_position_is_unavailable_not_pass','C5_extra_interior_predicted_event_breaks_complete_correspondence'])
write(P/'COMMAND-MANIFEST.json',enc(manifest))
freeze=json.loads((O/'payload/SOURCE-FREEZE.json').read_bytes())
for v in freeze['external_files']:assert ref(R/v['path'])==v
freeze.update(schema='official-native-logit-source-freeze-v1',candidate_root=remote,owned_files=[ref(p,p.name) for p in sorted(P.iterdir())],scope='Fixed official minimal+DBN saved native logits; zero model/audio/render calls; training overlap retained.')
freeze['row_count']=len(freeze['owned_files'])+len(freeze['external_files']);assert len(freeze['owned_files'])==10 and freeze['row_count']==306
write(P/'SOURCE-FREEZE.json',enc(freeze))
for p in P.glob('*.py'):ast.parse(p.read_bytes())
zp=H/'SOURCE11.zip';names=[r['path'] for r in freeze['owned_files']]+['SOURCE-FREEZE.json']
with zipfile.ZipFile(zp,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for n in names:z.writestr(n,(P/n).read_bytes())
with zipfile.ZipFile(zp) as z:
 assert z.namelist()==names and z.testzip() is None and all(z.read(n)==(P/n).read_bytes() for n in names)
s=(O/'dispatch_once.py').read_text();s=s.replace(oldremote,remote).replace('/tmp/dispatch_joint_logit_decoder_'+oldattempt+'.py',opremote).replace(oldattempt,attempt)
s=s.replace('saved-logit-joint-decoder','official-native-logit').replace('joint-logit-decoder','official-native-logit').replace('JOINT_DECODER_METADATA','OFFICIAL_NATIVE_LOGIT_METADATA')
for key,p in [('FREEZE',P/'SOURCE-FREEZE.json'),('MANIFEST',P/'COMMAND-MANIFEST.json'),('ARCHIVE',zp)]:
 rr=ref(p);s=re.sub(key+r'_BYTES=\d+',key+'_BYTES='+str(rr['bytes']),s);s=re.sub(key+"_SHA='[a-f0-9]+'",key+"_SHA='"+rr['sha256']+"'",s)
op=H/'dispatch_once.py';write(op,s.encode());ast.parse(s)
def funcs(p):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(p.read_bytes()).body if isinstance(n,ast.FunctionDef)}
before,after=funcs(O/'dispatch_once.py'),funcs(op);assert all(v==before[k] for k,v in after.items() if k!='main') and len(after)==11
constants={n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(s).body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('FREEZE_BYTES','FREEZE_SHA','MANIFEST_BYTES','MANIFEST_SHA','ARCHIVE_BYTES','ARCHIVE_SHA')}
for key,p in [('FREEZE',P/'SOURCE-FREEZE.json'),('MANIFEST',P/'COMMAND-MANIFEST.json'),('ARCHIVE',zp)]:
 rr=ref(p);assert (constants[key+'_BYTES'],constants[key+'_SHA'])==(rr['bytes'],rr['sha256'])
proposal={'schema':'official-native-logit-comparison-source-proposal-v1','status':'held_source_only_requires_independent_peer','attempt':attempt,'source_freeze':ref(P/'SOURCE-FREEZE.json'),'source_archive':ref(zp),'operator':ref(op),'manifest':ref(P/'COMMAND-MANIFEST.json'),'protocol':ref(P/'PROTOCOL.json'),'runtime':ref(P/'RUNTIME.json'),'row_count':306,'runtime_required_files':len(runtime_rows),'runtime_required_bytes':sum(r['bytes'] for r in runtime_rows),'runtime_scope':runtime['scope'],'zip_names_exact':names,'predecessor_operator':ref(O/'dispatch_once.py'),'unchanged_operator_helpers':10,'assessor_reference':ref(P/'assess_saved.py'),'unchanged_five_arithmetic_control_reference':ref(P/'assessment_controls.py'),'current_installed_source_probe':ref(current/'RETAINED.json'),'candidate_root':remote,'remote_operator':opremote,'remote_archive':zipremote,'metadata_frame_prefix':'OFFICIAL_NATIVE_LOGIT_METADATA','cwd':'/workspaces/djai-engine','invocation':['/workspaces/djai-engine/.venv/bin/python','-I','-B',opremote,'--no-jobs-asserted','--archive',zipremote,'--operator-bytes',str(ref(op)['bytes']),'--operator-sha256',ref(op)['sha256']],'scope':'Same two original complete native logits; fixed official minimal and DBN, unchanged five assessor controls before decoding and unchanged eight-window scoring after both prediction sets sealed. Zero model/audio/checkpoint/separation/render calls. Dependencies admitted by exact original historical rows at execution; no install or current availability claim before admission. All methods reported, no fitting or winner selected by reference.3/4 pulse-group hypotheses only; development training overlap and no natural eligibility.'}
write(H/'SOURCE-PROPOSAL.json',enc(proposal));print(json.dumps({p.name:ref(p) for p in [op,zp,P/'SOURCE-FREEZE.json',H/'SOURCE-PROPOSAL.json']},indent=2))
