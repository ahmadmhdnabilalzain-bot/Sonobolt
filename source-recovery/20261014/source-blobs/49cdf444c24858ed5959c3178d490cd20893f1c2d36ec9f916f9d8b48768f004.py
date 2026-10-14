"""Source-only finite successor construction. Does not import project code."""
import ast, hashlib, json, shutil, difflib
from pathlib import Path
R=Path('C:/Users/Opera/Projects/DJAI')
O=R/'.runtime/customer-readiness-next-step/natural-learned-selection-successor'
B=R/'.runtime/customer-readiness-next-step/natural-production-kernels-first-connected-retained-refusal-successor/packet'
assert not O.exists()
P=O/'proposed/src/djai/prepared_set';P.mkdir(parents=True)
for name in ('natural_roles.py','natural_producer.py'):
 shutil.copyfile(B/'src/djai/prepared_set'/name,P/name)
 original=O/'originals'/name;original.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(B/'src/djai/prepared_set'/name,original)
selector='''"""Bind learned observations to original automatic worker/runtime evidence.

This selector grants no meter, confidence, musical quality or dual logits. The
application's separately calibrated method is the only positive role policy.
"""
from copy import deepcopy
from . import intro_contract as C, authority as a


def select_learned_rhythm(report, closure, *, checkpoint_sha256):
    original=C._buffer([report,closure]); source=report['source']
    observation=report['analysis'].get('rhythm_model')
    if observation is None:return None,[],[]
    if type(observation) is not dict:raise ValueError('Learned rhythm observation must be an exact object.')
    branches=[row for row in report['processing']['automatic_branches']
              if row['name']=='rhythm_model' and row['status']=='complete']
    reference=observation.get('artifact_reference')
    if (len(branches)!=1 or type(reference) is not dict or set(reference)!={'path','sha256'}
            or branches[0]['result_path']!=reference['path']
            or closure['source_sha256']!=source['sha256']):
        raise ValueError('Original learned branch, report or closure identity differs.')
    dependencies=closure['dependencies']; paths=[row['path'] for row in dependencies]
    if len(paths)!=len(set(paths)):raise ValueError('Duplicate original learned dependency path.')
    def dependency(ref):
        rows=[row for row in dependencies if row['path']==ref['path']]
        if len(rows)!=1 or any(rows[0][key]!=ref[key] for key in ref):
            raise ValueError('Learned artifact/model/runtime is absent from the original closure.')
        private=a.prove_automatic_dependency(rows[0])
        return C._proof({key:private[key] for key in ('path','bytes','sha256')}),private
    artifact_proof,artifact_owner=dependency(reference)
    artifact,read_proof=C._read(artifact_proof)
    if read_proof!=artifact_proof:raise ValueError('Original learned artifact owner changed while reading.')
    rhythm=artifact.get('rhythm')
    if (type(rhythm) is not dict or artifact.get('status')!='complete'
            or artifact.get('source_sha256')!=source['sha256']
            or artifact.get('source_duration_seconds')!=source['duration_seconds']
            or artifact.get('duration_seconds')!=source['duration_seconds']
            or artifact.get('dual_logits_available') is not False
            or artifact.get('musical_quality_verified') is not False
            or artifact.get('configuration',{}).get('cpu_threads')!=2
            or artifact.get('configuration',{}).get('max_source_seconds')!=1200
            or artifact.get('model',{}).get('sha256')!=checkpoint_sha256
            or rhythm.get('checkpoint_sha256')!=checkpoint_sha256
            or rhythm.get('score_kind')!='uncalibrated_model'):
        raise ValueError('Original learned source/model/configuration or uncertainty differs.')
    expected=deepcopy(rhythm)
    expected.update(source_sha256=artifact['source_sha256'],source_duration_seconds=artifact['source_duration_seconds'],
                    artifact_reference=deepcopy(reference),dual_logits_available=False,musical_quality_verified=False)
    if C._buffer(expected)!=C._buffer(observation):
        raise ValueError('Learned report is not the exact original artifact observation.')
    assets=artifact.get('runtime_and_model_assets')
    if (type(assets) is not list or not assets or len(assets)>1024
            or any(type(row) is not dict or not {'path','bytes','sha256'}<=set(row) for row in assets)
            or len({row['path'] for row in assets})!=len(assets)
            or not any(row['sha256']==checkpoint_sha256 for row in assets)):
        raise ValueError('Complete original learned model/runtime asset closure required.')
    proofs=[artifact_proof];owners=[artifact_owner]
    for row in assets:
        proof,owner=dependency({key:row[key] for key in ('path','bytes','sha256')})
        proofs.append(proof);owners.append(owner)
    C._verify(proofs);a.verify(owners)
    if C._buffer([report,closure])!=original:raise ValueError('Original learned report/closure changed.')
    return deepcopy(observation),proofs,owners
'''
(P/'natural_learned_observation.py').write_text(selector,encoding='utf-8',newline='\n')
roles=(P/'natural_roles.py').read_text()
roles=roles.replace('def observe_reports(request, reports):','def observe_reports(request, reports, *, rhythm_observations=None):')
roles=roles.replace("    original = C._buffer([request,reports]); entries = []", "    original = C._buffer([request,reports,rhythm_observations]); entries = []\n    if rhythm_observations is not None and len(rhythm_observations)!=len(reports):\n        raise ValueError('Every selected original rhythm observation is required.')")
roles=roles.replace("    for track,report in zip(request['tracks'],reports):","    for index,(track,report) in enumerate(zip(request['tracks'],reports)):")
roles=roles.replace("        geometry = observe_geometry(report['analysis']['rhythm'],duration)","        selected=report['analysis']['rhythm'] if rhythm_observations is None else rhythm_observations[index]\n        if rhythm_observations is not None and (selected.get('source_sha256')!=report['source']['sha256']\n                or selected.get('source_duration_seconds')!=duration):\n            raise ValueError('Selected learned geometry belongs to another original source.')\n        geometry = observe_geometry(selected,duration)")
roles=roles.replace("    if C._buffer([request,reports]) != original:","    if C._buffer([request,reports,rhythm_observations]) != original:")
(P/'natural_roles.py').write_text(roles,encoding='utf-8',newline='\n')
producer=(P/'natural_producer.py').read_text()
needle="    entries=[]; actual_proofs=policy_proofs+[code]; owned=[]"
replacement="""    from .natural_learned_observation import select_learned_rhythm
    selected_rhythms=[]; learned_proofs=[]; learned_owners=[]
    for report,closure in zip(reports,closures):
        selected,proofs,owners=select_learned_rhythm(report,closure,
            checkpoint_sha256=methods['native_bar_geometry']['model_reference']['sha256'])
        if selected is None:return observed
        selected_rhythms.append(selected);learned_proofs.extend(proofs);learned_owners.extend(owners)
    observed=observe_reports(request,reports,rhythm_observations=selected_rhythms)
    entries=[]; actual_proofs=policy_proofs+[code]+learned_proofs; owned=list(learned_owners)"""
assert producer.count(needle)==1;producer=producer.replace(needle,replacement)
producer=producer.replace("        rhythm=report['analysis']['rhythm']","        rhythm=selected_rhythms[index]")
producer=producer.replace("            'canonical_source_reference':canonical,'separation_reference':separation_ref,","            'canonical_source_reference':canonical,'separation_reference':separation_ref,\n            'learned_rhythm_artifact_reference':deepcopy(rhythm['artifact_reference']),")
(P/'natural_producer.py').write_text(producer,encoding='utf-8',newline='\n')
T=O/'tests';T.mkdir()
old=R/'.runtime/customer-readiness-next-step/natural-producer-branch-regression-preparation'
for name in ('controlled_sources.py','test_natural_execution.py'):
 shutil.copyfile(old/name,T/name)
test=(old/'test_natural_producer_branch.py').read_text()
test=test.replace('test_genuine_producer_selects_original_window_and_binds_one_residual_call_per_source','test_genuine_producer_uses_bound_learned_window_and_one_residual_call_per_source')
test=test.replace("    reports=[];closures=[]","    runtime=f.save(tmp_path/'NOT-A-RUNTIME.json',{'software_only':True})\n    reports=[];closures=[]")
test=test.replace("        reports.append(report)\n        separation=", """        learned=deepcopy(report['analysis']['rhythm'])
        learned.update(method='software_bound_learned_prediction',score_kind='uncalibrated_model')
        # Baseline has no matched eight-cycle window; positive preparation must
        # come entirely from the separately saved learned observation.
        report['analysis']['rhythm'].update(beats_seconds=[],downbeats_seconds=[],bpm=None,status='unavailable')
        artifact={'status':'complete','source_sha256':source['sha256'],'source_duration_seconds':duration,
            'duration_seconds':duration,'rhythm':learned,'model':checkpoint,
            'runtime_and_model_assets':[checkpoint,runtime],'configuration':{'cpu_threads':2,'max_source_seconds':1200},
            'implementation_fingerprint':'explicit_software_fixture','dual_logits_available':False,'musical_quality_verified':False}
        model_ref=f.save(tmp_path/('learned-'+str(len(reports))+'.json'),artifact)
        observation=deepcopy(learned);observation.update(source_sha256=source['sha256'],source_duration_seconds=duration,
            artifact_reference={k:model_ref[k] for k in ('path','sha256')},dual_logits_available=False,musical_quality_verified=False)
        report['analysis']['rhythm_model']=observation
        report['processing']['automatic_branches'].append({'name':'rhythm_model','status':'complete','result_path':model_ref['path']})
        reports.append(report)
        separation=""")
test=test.replace("row['separation_reference'],checkpoint,*", "row['separation_reference'],checkpoint,runtime,model_ref,*")
test=test.replace("    result=P.produce(request,reports,closures,folder,context,checkpoint,guard=context.guard,publish=publish)","    original_reports=C._buffer(reports)\n    result=P.produce(request,reports,closures,folder,context,checkpoint,guard=context.guard,publish=publish)\n    assert C._buffer(reports)==original_reports")
test=test.replace("        assert entry['canonical_boundary_frames']==", "        assert entry['learned_rhythm_artifact_reference']==reports[index]['analysis']['rhythm_model']['artifact_reference']\n        assert reports[index]['analysis']['rhythm']['beats_seconds']==[]\n        assert entry['canonical_boundary_frames']==")
(T/'test_natural_learned_producer.py').write_text(test,encoding='utf-8',newline='\n')
for file in [*P.glob('*.py'),*T.glob('*.py')]:compile(ast.parse(file.read_text()),str(file),'exec')
for name in ('natural_roles.py','natural_producer.py'):
 diff=''.join(difflib.unified_diff((O/'originals'/name).read_text().splitlines(True),(P/name).read_text().splitlines(True),fromfile='original/'+name,tofile='proposed/'+name))
 d=O/'diffs'/(name+'.patch');d.parent.mkdir(exist_ok=True);d.write_text(diff,encoding='utf-8')
print('Held source-only draft '+str(O))
