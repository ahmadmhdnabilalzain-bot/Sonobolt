"""Inactive source/metadata author only. No target imports or feature/model reads."""
from pathlib import Path
import ast
import hashlib
import json
import re
import uuid
import zipfile

R=Path.cwd(); H=R/'.runtime/gtzan-final0-feature-comparison'; P=H/'payload'
O=R/'.runtime/official-native-logit-comparison'; P.mkdir(exist_ok=False)
def enc(v): return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def ref(p,path=None):
    b=p.read_bytes(); return {'path':path or p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(p,b):
    with p.open('xb') as f: f.write(b)
def sub(s,a,b):
    assert s.count(a)==1,a; return s.replace(a,b)

attempt=uuid.uuid4().hex
remote='/tmp/djai-gtzan-final0-features-'+attempt
opremote='/tmp/dispatch_gtzan_final0_features_'+attempt+'.py'
zipremote='/tmp/gtzan-final0-feature-source-'+attempt+'.zip'
for name in ('feature_assessor.py','feature_controls.py','feature_model.py'):
    write(P/name,(H/name).read_bytes())
for name in ('assess_saved.py','official_decoder.py'):
    write(P/name,(O/'payload'/name).read_bytes())
oldruntime=json.loads((O/'payload/RUNTIME.json').read_bytes())
inventorypath=R/'.runtime/cloud-reports/b03-final0-dbn-runtime-admission1.json'
inventory=json.loads(inventorypath.read_bytes())
full=('beat-this','madmom','einops','mido','rotary-embedding-torch','soxr','torchaudio','soundfile','cffi')
metadata_only=('numpy','scipy','torch')
paths={m['resolved_path'] for k in full for m in inventory['distribution_closure'][k]['members']}
for k in metadata_only:
    paths.update(m['resolved_path'] for m in inventory['distribution_closure'][k]['members'] if m['record_member'].endswith(('/METADATA','/RECORD')))
runtime_rows=[r for r in inventory['files'] if r['path'] in paths]
assert len(runtime_rows)==len(paths)
runtime=dict(oldruntime, schema='gtzan-final0-feature-runtime-v1', required_files=runtime_rows,
    versions={k:inventory['distribution_closure'][k]['version'] for k in (*full,*metadata_only)},
    module_prefixes=['beat_this','madmom','einops','mido','rotary_embedding_torch','soxr','torchaudio','soundfile','_soundfile','_soundfile_data','cffi','_cffi_backend'],
    scope='Exact retained distribution bodies for BeatThis/madmom/einops/mido/rotary/soxr/torchaudio/soundfile/cffi and NumPy/SciPy/Torch metadata+RECORD. Original finite required rows before/final; imported listed-prefix paths must match. No complete Torch/NumPy native runtime closure or fresh availability claim until actual admission.')
write(P/'RUNTIME.json',enc(runtime))
manifestpath=R/'benchmarks/gtzan-features-pilot/manifest.json'
original_manifest=json.loads(manifestpath.read_bytes())
selectionpath=R/'benchmarks/gtzan-features-pilot/selection.json'
selection=json.loads(selectionpath.read_bytes())
assert ref(selectionpath)['sha256']==original_manifest['selection_sha256']
assert [r['id'] for r in original_manifest['items']]==selection['ids'] and len(selection['ids'])==10
cases=[]
for item in original_manifest['items']:
    prefix='benchmarks/gtzan-features-pilot/'+item['id']
    annotation=ref(R/(prefix+'.beats'))
    assert annotation['sha256']==item['annotation_sha256']
    cases.append({'id':item['id'],'genre':item['genre'],
        'feature':{'path':prefix+'.npy','bytes':(R/(prefix+'.npy')).stat().st_size,'sha256':item['feature_sha256']},
        'feature_shape':item['feature_shape'],'feature_dtype':item['feature_dtype'],
        'bundle_member':item['bundle_member'],'annotation':annotation})
protocol={'schema':'gtzan-final0-feature-protocol-v1','cases':cases,
    'runtime_reference':ref(P/'RUNTIME.json','RUNTIME.json'),
    'feature_manifest_reference':ref(manifestpath),'selection_reference':ref(selectionpath),
    'license_references':[ref(R/'benchmarks/gtzan-features-pilot'/n) for n in ('FEATURE-LICENSE.txt','ANNOTATION-LICENSE')],
    'checkpoint':inventory['checkpoint_reference'],
    'measurement':{'cycles':8,'beat_tolerance_seconds':.07,'downbeat_tolerance_seconds':.07,'feature_fps':50},
    'methods':json.loads((O/'payload/PROTOCOL.json').read_bytes())['methods'],
    'limits':{'deadline_seconds':600,'analysis_seconds':510,'render_reserve_seconds':90,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536,'cpu_threads':2},
    'inference':{'model_loads':1,'weights_only':True,'map_location':'cpu','spect2frames_calls':10,'official_chunk_size':1500,'official_border_size':6,'official_overlap_mode':'keep_first','float16':False,'input_cast':'publisher float16 to float32, no other transform'},
    'maximum_audio_calls':0,'maximum_download_calls':0,'maximum_render_calls':0,'maximum_separation_calls':0,
    'reference_barrier':'Seal all ten full float32 logits and both fixed official prediction methods before parsing any original .beats timing body for scoring.',
    'selection_scope':'Exact original ten genre-stratified entries. No exclusions after current predictions. Pop stays in event metrics with literal zero cycle denominator.',
    'feature_scope':'Publisher CC BY4 spectrogram inputs from exact existing archive members; no original recording acquisition/rights claim and no current native-audio frontend validation.',
    'reference_scope':'Seconds/position only. Eight closed consecutive position cycles require nine original position1 endpoints and all consecutive positions. No fabricated JAMS measure, beat unit, native header or acoustic duration. Original event matching70ms/no extra predictions unchanged.',
    'development_scope':'Old small0 predictions and labels inspected already. Current final0 results unearned; dataset-level GTZAN exclusion is publisher-described, cross-dataset song/artist overlap unknown. Development only, no reference-selected winner or natural acceptance.',
    'expected_reference_cycle_window_count_before_current_prediction':51,
    'expected_reference_windows_by_id':{r['id']:r['potential_eight_closed_position_cycle_windows'] for r in json.loads((R/'.runtime/gtzan-final0-feasibility-preparation/FEASIBILITY.json').read_bytes())['fixed_cases']}}
assert protocol['checkpoint']=={'path':'/workspaces/djai-engine/.runtime/beat-this-final0-acquisition/final0.ckpt','bytes':81058141,'sha256':'8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331'}
write(P/'PROTOCOL.json',enc(protocol))

s=(O/'payload/run_assessment.py').read_text()
s=sub(s,'"""Root-only saved native logits, fixed decoder, then unchanged eight-window score."""','"""Root-only ten publisher features, current final0, then fixed feature-clock assessment."""')
s=sub(s,'    from assessment_controls import run_controls\n    from assess_saved import score_reference', '    from feature_controls import run_controls\n    from feature_assessor import parse_reference, score_feature_reference\n    from feature_model import load_existing_model')
s=s.replace('Saved-logit diagnostic','Feature diagnostic').replace('official-native-logit','gtzan-final0-feature')
s=sub(s,"    proofs = {}; semantic = []; freeze = None; decoded = []; original_artifacts = []", "    proofs = {}; semantic = []; freeze = None; decoded = []")
s=sub(s,"'model_calls':0,'audio_calls':0,'renders':0", "'model_calls':0,'model_loads':0,'audio_calls':0,'download_calls':0,'renders':0")
a=s.index("        if len(protocol['cases']) != 2"); b=s.index("        runtime=record",a)
s=s[:a]+'''        if len(protocol['cases']) != 10 or protocol['measurement']['cycles'] != 8:
            raise ValueError('Exact ten original entries/eight position cycles required.')
        source_manifest=record(ROOT/protocol['feature_manifest_reference']['path'],protocol['feature_manifest_reference'])
        selection=record(ROOT/protocol['selection_reference']['path'],protocol['selection_reference'])
        if [row['id'] for row in protocol['cases']]!=selection['ids']:
            raise ValueError('Original fixed ten selection differs.')
        for row,item in zip(protocol['cases'],source_manifest['items']):
            if (row['id']!=item['id'] or row['feature']['sha256']!=item['feature_sha256']
                    or row['annotation']['sha256']!=item['annotation_sha256']
                    or row['feature_shape']!=item['feature_shape'] or row['feature_dtype']!=item['feature_dtype']):
                raise ValueError('Original publisher member/source identity differs.')
            retain(ROOT/row['feature']['path'],row['feature'])
            # Retain original reference bytes without parsing their timings.
            retain(ROOT/row['annotation']['path'],row['annotation'])
        checkpoint_path=Path(protocol['checkpoint']['path'])
        checkpoint_reference=retain(checkpoint_path,protocol['checkpoint'])
''' + s[b:]
a=s.index("        if outcome['software_controls']['passed'] != 5:");b=s.index("        observed = budget.clock()",a)
s=s[:a]+'''        if outcome['software_controls']['passed'] != 5:
            raise ValueError('All five adapter arithmetic controls required before model loading.')
        frontend,load_record=load_existing_model(checkpoint_path,proofs[checkpoint_path][0],pure,guard)
        outcome['model_loads']=1; outcome['model_loading']=load_record
        # Validate only exact loaded package paths; no source rebaseline.
        outcome['runtime_imports_before_features']=imported_runtime()
        for row in protocol['cases']:
            guard(); feature_path=ROOT/row['feature']['path']; raw=feature_path.read_bytes()
            if (len(raw),hashlib.sha256(raw).hexdigest())!=(row['feature']['bytes'],row['feature']['sha256']):
                raise ValueError('Original feature bytes changed.')
            pure()
            values=np.load(io.BytesIO(raw),allow_pickle=False)
            if (list(values.shape)!=row['feature_shape'] or values.ndim!=2 or values.shape[1]!=128
                    or not 1<=len(values)<=1600 or values.dtype!=np.dtype('float16') or not np.isfinite(values).all()):
                raise ValueError('Exact publisher float16 T x128 full feature member required.')
            import torch
            guard(); beat,down=frontend(torch.as_tensor(values.astype(np.float32)))
            outcome['model_calls']+=1
            guard()
            if any(v.shape!=(len(values),) or v.dtype!=torch.float32 or not torch.isfinite(v).all() for v in (beat,down)):
                raise ValueError('Original complete float32 model heads required.')
            a=beat.numpy(); b=down.numpy()
            prediction=decode_official(a,b,guard)
            prediction.update(id=row['id'],feature_reference=deepcopy(row['feature']),
                feature_frames=len(values),feature_fps=50,
                full_logits={'beat':a.tolist(),'downbeat':b.tolist(),'dtype':'float32',
                    'beat_raw_sha256':hashlib.sha256(a.tobytes()).hexdigest(),
                    'downbeat_raw_sha256':hashlib.sha256(b.tobytes()).hexdigest()},
                model_reference=deepcopy(checkpoint_reference))
            decoded.append(prediction)
            del values,raw,beat,down,a,b
        guard()
        if outcome['model_calls']!=10 or outcome['model_loads']!=1:
            raise ValueError('Exactly one model load and ten whole feature predictions required.')
        seal={'schema':'gtzan-final0-feature-ten-predictions-sealed-v1','status':'saved_before_reference_timing_read',
            'cases':decoded,'model_loading':load_record,'checkpoint_reference':checkpoint_reference,
            'reference_timing_read_before_seal':False,'both_fixed_official_methods':True,
            'scoring_primary_rule':'Report both official minimal and DBN; no label-selected winner'}
        seal_ref=publish(HERE/'PREDICTIONS-SEALED.json',seal); pure()
        scores=[]
        for i,row in enumerate(protocol['cases']):
            guard(); path=ROOT/row['annotation']['path']; raw=path.read_bytes()
            if (len(raw),hashlib.sha256(raw).hexdigest())!=(row['annotation']['bytes'],row['annotation']['sha256']):
                raise ValueError('Original timing annotation changed.')
            pure(); reference=parse_reference(raw)
            methods={method:score_feature_reference(reference,decoded[i]['methods'][method],row['feature_shape'][0],protocol['measurement'])
                for method in ('minimal','dbn')}
            for value in methods.values():
                if value['window_denominator']!=protocol['expected_reference_windows_by_id'][row['id']]:
                    raise ValueError('Original reference-only cycle denominator differs; no subset change.')
            scores.append({'id':row['id'],'feature_reference':row['feature'],'annotation_reference':row['annotation'],
                'methods':methods,'native_audio_header':None,'old_small0_results_inherited':False})
        outcome.update(status='complete_development_assessment_only',assessments=scores,
            prediction_seal_reference=seal_ref,reference_timing_read_before_prediction_seal=False,
            windows_passing_by_method={method:sum(v['methods'][method]['development_windows_passing'] for v in scores) for method in ('minimal','dbn')},
            window_denominator=51,all_ten_event_metrics=True,heldout_generalization=False,entry_eligible=False,
            feature_only=True,native_frontend_validated=False,meter_unit_qualified_bars=False,
            official_runtime_modules=imported_runtime(),runtime_scope=runtime['scope'])
''' + s[b:]
s=sub(s,"len(freeze['external_files']) != 296", "len(freeze['external_files']) != 300")
write(P/'run_assessment.py',s.encode())

manifest=json.loads((O/'payload/COMMAND-MANIFEST.json').read_bytes())
oldattempt=manifest['attempt'];oldremote=manifest['candidate_metadata_root']
manifest=json.loads(json.dumps(manifest).replace(oldremote,remote).replace(oldattempt,attempt))
manifest.update(schema='gtzan-final0-feature-command-v1',maximum_model_calls=10,maximum_model_loads=1,
    maximum_beat_calls=10,maximum_download_calls=0,reference_timing_barrier=protocol['reference_barrier'],
    expected_arithmetic_control_names=['F1_exact_mixed_position_cycles_without_fabricated_units',
    'F2_eight_pulses_and_short_reference_are_not_eight_cycles','F3_missing_ninth_predicted_boundary_refuses',
    'F4_missing_interior_reference_position_is_unavailable','F5_extra_prediction_and_outside70ms_refuse'])
write(P/'COMMAND-MANIFEST.json',enc(manifest))
freeze=json.loads((O/'payload/SOURCE-FREEZE.json').read_bytes())
for row in freeze['external_files']: assert ref(R/row['path'])==row
additional=[manifestpath,selectionpath,R/'benchmarks/gtzan-features-pilot/FEATURE-LICENSE.txt',R/'benchmarks/gtzan-features-pilot/ANNOTATION-LICENSE']
assert not set(p.relative_to(R).as_posix() for p in additional)&set(r['path'] for r in freeze['external_files'])
freeze['external_files']+=list(map(ref,additional))
freeze.update(schema='gtzan-final0-feature-source-freeze-v1',candidate_root=remote,
    owned_files=[ref(p,p.name) for p in sorted(P.iterdir())],
    scope='Fixed ten original publisher features/current existing final0/both official decoders; no audio or new assets; feature-clock development correspondence only.')
freeze['row_count']=len(freeze['owned_files'])+len(freeze['external_files'])
assert len(freeze['owned_files'])==9 and len(freeze['external_files'])==300 and freeze['row_count']==309
write(P/'SOURCE-FREEZE.json',enc(freeze))
for p in P.glob('*.py'): ast.parse(p.read_bytes())
names=[row['path'] for row in freeze['owned_files']]+['SOURCE-FREEZE.json']
zp=H/'SOURCE10.zip'
with zipfile.ZipFile(zp,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for n in names:z.writestr(n,(P/n).read_bytes())
with zipfile.ZipFile(zp) as z:
    assert z.namelist()==names and z.testzip() is None and all(z.read(n)==(P/n).read_bytes() for n in names)

s=(O/'dispatch_once.py').read_text()
s=s.replace(oldremote,remote).replace('/tmp/dispatch_official_native_logits_'+oldattempt+'.py',opremote).replace(oldattempt,attempt)
s=s.replace('official-native-logit','gtzan-final0-feature').replace('OFFICIAL_NATIVE_LOGIT_METADATA','GTZAN_FINAL0_FEATURE_METADATA')
s=sub(s,'"""Root-only saved-logit joint decoder development assessment; zero model or audio calls."""','"""Root-only fixed ten GTZAN publisher features with existing final0; no audio or downloads."""')
s=sub(s,"freeze['row_count']==306 and len(freeze['owned_files'])==10 and len(freeze['external_files'])==296", "freeze['row_count']==309 and len(freeze['owned_files'])==9 and len(freeze['external_files'])==300")
s=sub(s,"assert len(rows)==11 and len({row['path'] for row in rows})==11", "assert len(rows)==10 and len({row['path'] for row in rows})==10")
s=sub(s,"len(z.infolist())==11", "len(z.infolist())==10")
s=sub(s,"assert (plan['maximum_model_calls'],plan['maximum_beat_calls'],plan['maximum_voice_calls'],plan['renders'],plan['original_analysis_or_separation_calls'])==(0,0,0,0,0)", "assert (plan['maximum_model_calls'],plan['maximum_beat_calls'],plan['maximum_voice_calls'],plan['renders'],plan['original_analysis_or_separation_calls'])==(10,10,0,0,0)\n    assert plan['maximum_model_loads']==1 and plan['maximum_download_calls']==0")
s=sub(s,"len(protocol['cases'])==2", "len(protocol['cases'])==10")
s=sub(s,"for role in ('logits','annotation'):", "for role in ('feature','annotation'):")
s=sub(s,"row=case[role];path=Path(row['path']) if role=='logits' else safe(ROOT,row['path'])", "row=case[role];path=safe(ROOT,row['path'])")
s=sub(s,"post={'rows':306", "post={'rows':309")
s=sub(s,"assert value['model_calls']==0 and value['audio_calls']==0 and value['software_controls']['passed']==5 and len(value['assessments'])==2", "assert value['model_calls']==10 and value['model_loads']==1 and value['download_calls']==0 and value['audio_calls']==0 and value['software_controls']['passed']==5 and len(value['assessments'])==10\n            assert value['feature_only'] is True and value['native_frontend_validated'] is False and value['meter_unit_qualified_bars'] is False")
for key,p in [('FREEZE',P/'SOURCE-FREEZE.json'),('MANIFEST',P/'COMMAND-MANIFEST.json'),('ARCHIVE',zp)]:
    rr=ref(p);s=re.sub(key+r'_BYTES=\d+',key+'_BYTES='+str(rr['bytes']),s);s=re.sub(key+"_SHA='[a-f0-9]+'",key+"_SHA='"+rr['sha256']+"'",s)
op=H/'dispatch_once.py';write(op,s.encode());ast.parse(s)
def funcs(p):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(p.read_bytes()).body if isinstance(n,ast.FunctionDef)}
before,after=funcs(O/'dispatch_once.py'),funcs(op)
assert len(after)==11 and all(v==before[k] for k,v in after.items() if k!='main')
constant={n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(s).body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('FREEZE_BYTES','FREEZE_SHA','MANIFEST_BYTES','MANIFEST_SHA','ARCHIVE_BYTES','ARCHIVE_SHA')}
for key,p in [('FREEZE',P/'SOURCE-FREEZE.json'),('MANIFEST',P/'COMMAND-MANIFEST.json'),('ARCHIVE',zp)]:
    rr=ref(p);assert (constant[key+'_BYTES'],constant[key+'_SHA'])==(rr['bytes'],rr['sha256'])
proposal={'schema':'gtzan-final0-feature-comparison-source-proposal-v1','status':'held_source_only_requires_independent_peer',
    'source_freeze':ref(P/'SOURCE-FREEZE.json'),'source_archive':ref(zp),'operator':ref(op),'manifest':ref(P/'COMMAND-MANIFEST.json'),
    'protocol':ref(P/'PROTOCOL.json'),'runtime':ref(P/'RUNTIME.json'),'row_count':309,'owned_files':9,'external_files':300,
    'feature_inputs':10,'asset_data_transferred_in_source_packet':False,'feature_body_reads_during_source_preparation':False,
    'checkpoint_body_read_during_source_preparation':False,'runtime_required_files':len(runtime_rows),
    'runtime_required_bytes':sum(r['bytes'] for r in runtime_rows),'runtime_scope':runtime['scope'],
    'unchanged_event_assessor_reference':ref(P/'assess_saved.py'),'unchanged_official_decoder_reference':ref(P/'official_decoder.py'),
    'feature_assessor_reference':ref(P/'feature_assessor.py'),'feature_controls_reference':ref(P/'feature_controls.py'),
    'model_loader_reference':ref(P/'feature_model.py'),'runner_reference':ref(P/'run_assessment.py'),
    'predecessor_operator_reference':ref(O/'dispatch_once.py'),'unchanged_operator_helpers':10,
    'zip_names_exact':names,'attempt':attempt,'candidate_root':remote,'remote_operator':opremote,'remote_archive':zipremote,
    'metadata_frame_prefix':'GTZAN_FINAL0_FEATURE_METADATA','cwd':'/workspaces/djai-engine',
    'invocation':['/workspaces/djai-engine/.venv/bin/python','-I','-B',opremote,'--no-jobs-asserted','--archive',zipremote,'--operator-bytes',str(ref(op)['bytes']),'--operator-sha256',ref(op)['sha256']],
    'scope':'One original600/510 analysis budget. One offline weights_only CPU checkpoint load, official model construction and unmodified Spect2Frames shared across ten full existing publisher features. Both official minimal/DBN, all predictions/logits sealed before timing parse, original70ms/no-extra/nine-endpoint rules via explicit feature-clock adapter. All ten event scores; pop zero window. No new model/audio/download/separation/render or natural eligibility. Exact fresh asset/runtime admission required; no actual timing/pass inferred.'}
write(H/'SOURCE-PROPOSAL.json',enc(proposal))
print(json.dumps({p.name:ref(p) for p in [op,zp,P/'SOURCE-FREEZE.json',H/'SOURCE-PROPOSAL.json']},indent=2))
