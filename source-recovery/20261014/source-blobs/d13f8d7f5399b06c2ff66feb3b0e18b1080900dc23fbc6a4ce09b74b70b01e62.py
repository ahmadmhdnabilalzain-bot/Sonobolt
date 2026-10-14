"""Explicitly authorized pure-stdlib assessment of retained prediction JSON.

No target import, model inference, audio read, parameter fitting, or cloud action.
The exact already-reviewed pure scorer is evaluated in a fresh namespace, after
allowlisting its sole math import and four function definitions.
"""
import ast
import hashlib
import json
from pathlib import Path
import stat

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).parent
OLD=ROOT/'.runtime/cloud-reports/launch-8bc6ae8b20734a60814a6cd21594d3e7'
WORKER=OLD/'worker/b03-fixed-decoders-c5faf42db96947aea4ab791729291256'
NEW=ROOT/'.runtime/guitarset-eight-bar-stream-actual-214fbc00db56440da18451a32b9d3864-restored-cwd/metadata'
SCORER=ROOT/'.runtime/guitarset-eight-bar-development-preparation/executable-preparation/payload/assess_saved.py'
held={}


def sha(b):return hashlib.sha256(b).hexdigest()
def stamp(p):
    s=p.lstat();assert stat.S_ISREG(s.st_mode) and not p.is_symlink()
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def read(p,r=None):
    before=stamp(p);b=p.read_bytes();assert stamp(p)==before
    if p in held:assert held[p]==(before,b)
    else:held[p]=(before,b)
    if r:assert (len(b),sha(b))==(r['bytes'],r['sha256'])
    return b
def ref(p):
    b=read(p);return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}


def main():
    result=json.loads(read(WORKER/'results.json'));launch=json.loads(read(OLD/'launch.json',result['launch_reference']))
    admission_path=ROOT/'.runtime/cloud-reports/b03-final0-dbn-runtime-admission1.json'
    admission=json.loads(read(admission_path,result['runtime_admission_reference']))
    assert result['status']=='complete_development_comparison' and result['case_count']==2 and result['confident_automatic_profiles']==0
    assert admission['schema']=='b03-final0-dbn-runtime-admission-v1' and admission['status']=='metadata_composed_not_inference_or_quality_admitted'
    assert admission['checkpoint_reference']==result['selected_model_reference']
    assert admission['madmom_models_included'] is False
    protocol=json.loads(read(ROOT/'development/beat-this-final0-comparison-candidate/B03-PROTOCOL.json',result['protocol_reference']))
    new_protocol=json.loads(read(ROOT/'.runtime/guitarset-eight-bar-development-preparation/executable-preparation/payload/PROTOCOL.json'))
    for k in ['bars','beat_tolerance_seconds','downbeat_tolerance_seconds','duration_tolerance_seconds']:
        assert protocol['measurement'][k]==new_protocol['measurement'][k]
    source=read(OLD/'source-archive/compare_final0.py')
    selection=json.loads(read(ROOT/'development/beat-this-final0-comparison-candidate/SOURCE-PROPOSAL.json',admission['source_selection_reference']))
    archived=next(r for r in selection['files'] if r['path'].endswith('/compare_final0.py'))
    assert (len(source),sha(source))==(archived['bytes'],archived['sha256'])
    assert b"Postprocessor(type=name, fps=50) for name in ('minimal', 'dbn')" in source
    assert b"forward = Audio2Frames(checkpoint_path=str(selected[0]), device='cpu', float16=False)" in source
    assert b'beat, down = forward(mono, audio.ANALYSIS_RATE)' in source
    assert b'audio.load_audio(Path(source[\'path\']))' in source
    scorer=read(SCORER,{'bytes':7068,'sha256':'a46f37d1a5849cd57d767519059cf962a0ebfe87a5b6972a7fe28c92a5d8d2d6'})
    tree=ast.parse(scorer)
    assert all(isinstance(n,(ast.Expr,ast.Import,ast.FunctionDef)) for n in tree.body)
    assert [a.name for n in tree.body if isinstance(n,ast.Import) for a in n.names]==['math']
    assert [n.name for n in tree.body if isinstance(n,ast.FunctionDef)]==['events','match','event_score','score_reference']
    ns={};exec(compile(tree,str(SCORER),'exec'),ns)
    latest=json.loads(read(NEW/'ASSESSMENT-RESULT.json'))
    cases=[]
    for i,(old,new) in enumerate(zip(result['cases'],latest['cases'])):
        assert old['id']==new['id']
        assert old['source_reference']==dict(new['source_reference'],path='/workspaces/djai-engine/'+new['source_reference']['path'])
        sid=launch['execution']['source_identities'][i]
        assert sid=={'path':old['source_reference']['path'],'size':old['source_reference']['bytes'],'sha256':old['source_reference']['sha256']}
        annrow=old['annotation_reference'];annpath=ROOT/annrow['path'].removeprefix('/workspaces/djai-engine/')
        annotation=json.loads(read(annpath,annrow))
        assert annrow==dict(latest['assessments'][i]['annotation_reference'],path='/workspaces/djai-engine/'+latest['assessments'][i]['annotation_reference']['path'])
        timeline=old['native_source_clock']['source_timeline']
        assert (timeline['frames'],timeline['sample_rate_hz'],timeline['channels'])==(984506,44100,1)
        assert timeline['duration_seconds']==new['native_header']['frames']/new['native_header']['sample_rate_hz']
        logits=json.loads(read(WORKER/f'{i}-logits.json',old['original_logits_reference']))
        assert logits['source_reference']==old['source_reference'] and logits['native_source_clock']==old['native_source_clock']
        assert logits['model_reference']==admission['checkpoint_reference'] and logits['fps']==50 and logits['analysis_sample_rate_hz']==22050
        assert len(logits['beat_logits'])==len(logits['downbeat_logits'])==1117
        scores={};predrefs={};array_equal={}
        fresh_artifact=json.loads(read(next((NEW/f'workers/worker-{i}').glob('job-*/beat-frontends.json')),new['artifact_reference']))
        for decoder in ['minimal','dbn']:
            predref=old['decoders'][decoder]['prediction_reference'];pred=json.loads(read(WORKER/f'{i}-{decoder}.json',predref))
            assert pred['source_reference']==old['source_reference'] and pred['original_logits_reference']==old['original_logits_reference']
            assert pred['decoder']==decoder and pred['provider_qualification']=='unknown'
            arrays=pred['source_projected_prediction']['analysis']['rhythm']
            assert arrays['beats_seconds']==[x for x in pred['raw_beats_seconds'] if x<=timeline['duration_seconds']]
            assert arrays['downbeats_seconds']==[x for x in pred['raw_downbeats_seconds'] if x<=timeline['duration_seconds']]
            # Shape adapter only: not an original worker artifact or model call.
            # The scorer has a native-soxr schema gate. This compatibility tag
            # does NOT relabel the original FFmpeg/22050 analysis frontend.
            adapter={'status':'complete','frontend':'native-soxr','duration_seconds':timeline['duration_seconds'],'prediction':arrays}
            scores[decoder]=ns['score_reference'](annotation,adapter,new['native_header'],new_protocol['measurement'])
            predrefs[decoder]=predref
            assert scores[decoder]['development_windows_passing']==old['decoders'][decoder]['scores']['template_windows_passing']
            assert scores[decoder]['beat_score']==old['decoders'][decoder]['scores']['beat_scores']
            assert scores[decoder]['downbeat_score']==old['decoders'][decoder]['scores']['downbeat_scores']
            if decoder=='minimal':
                array_equal={k:arrays[k]==fresh_artifact['prediction'][k] for k in ['beats_seconds','downbeats_seconds']}
        cases.append({'id':old['id'],'source_reference':old['source_reference'],'annotation_reference':annrow,
            'native_source_clock':old['native_source_clock'],'original_logits_reference':old['original_logits_reference'],
            'prediction_references':predrefs,'logit_count':1117,'historical_minimal_arrays_equal_new_actual_minimal_arrays':array_equal,
            'same_unchanged_scorer_results':scores})
    receipt={'schema':'guitarset-retained-fixed-dbn-eight-bar-reassessment-v1',
        'status':'completed_saved_metadata_assessment_both_decoders_zero_complete_windows',
        'scope':'Pure stdlib reassessment of exact historical saved arrays; no new model call, audio read, runtime admission or current physical claim.',
        'historical_results_reference':ref(WORKER/'results.json'),'historical_launch_reference':ref(OLD/'launch.json'),
        'historical_runtime_admission_reference':ref(admission_path),'historical_comparison_source_reference':ref(OLD/'source-archive/compare_final0.py'),
        'runtime_composition_source_reference':ref(ROOT/'development/beat-unit-runtime-composition-candidate/compose_runtime.py'),
        'runtime_composition_scope':'The composition candidate verifies historical dependencies and adds audit roles. It is not an algorithmic decoder improvement or natural quality admission; not executed here.',
        'unchanged_assessor_reference':ref(SCORER),'new_actual_qualification_reference':ref(HERE/'QUALIFIED.json'),
        'method':'Exact pure scorer source 7068/a46f37 evaluated with sole stdlib math import. A named compatibility shape adapter carries original saved arrays and full original clock, without modifying either prediction or scorer. Its native-soxr tag satisfies only the scorer input shape; it is not an original artifact/provenance claim.',
        'frontend_distinction':{'old':'Archived compare_final0 passes audio.load_audio mono at22050 (FFmpeg f32 decoder) into Audio2Frames; both saved minimal and DBN share those original logits.',
            'new':'New actual worker uses native SoundFile float64/44100 input with soxr and minimal postprocessor.',
            'prediction_bytes_equal':False,'causal_dbn_vs_new_native_minimal_comparison':False,
            'valid_comparison':'Historical minimal versus historical DBN on the same retained logits; separate current native-minimal outcome retained as its own actual experiment.'},
        'configuration':{'checkpoint_reference':admission['checkpoint_reference'],'fixed_processor':'Postprocessor(type=dbn,fps=50)','madmom_source_revision':admission['madmom_source_revision'],'madmom_models_included':False,'fitting_sweeps_interpolation_offset':False},
        'cases':cases,
        'conclusion':{'minimal_complete_windows':0,'dbn_complete_windows':0,'denominator_each_decoder':8,
            'source0':'DBN returns23 beats versus48 reference pulses and6 downbeats versus12 reference endpoints; half-rate selection is evident in saved correspondence.',
            'source1':'DBN returns48 beats with39 matches and12 downbeats with5 matches; eight-bar complete correspondence still fails.',
            'smallest_next_algorithmic_question':'How to preserve pulse-rate and bar-phase ambiguity using existing logits, rather than assume switching to fixed DBN establishes natural bar authority. Any new decoder rule needs a prospective development protocol and independent held-out evaluation.',
            'repeat_same_minimal_or_fixed_dbn_inference_needed_for_this_comparison':False},
        'limitations':['Same two GuitarSet recordings/composition with training overlap; no heldout or Arabic meter claim.',
            'Original raw records have historical cloud references. No current cloud physical/runtime proof was performed.',
            'No new model/audio/target imports, parameter sweep, active implementation, customer render, confidence calibration or instrumental-entry acceptance.']}
    for p in list(held):read(p)
    raw=(json.dumps(receipt,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with (HERE/'SAVED-DBN-COMPARISON.json').open('xb') as f:f.write(raw)
    print(json.dumps({'bytes':len(raw),'sha256':sha(raw),'summary':[(x['id'],{k:{'beat_f1':v['beat_score']['f1'],'downbeat_f1':v['downbeat_score']['f1'],'windows':v['development_windows_passing']} for k,v in x['same_unchanged_scorer_results'].items()}) for x in cases]}))


if __name__=='__main__':main()
