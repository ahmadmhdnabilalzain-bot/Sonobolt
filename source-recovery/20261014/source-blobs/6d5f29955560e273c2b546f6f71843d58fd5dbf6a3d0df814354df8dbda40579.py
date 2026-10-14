"""Source-only narrow adaptation of reviewed GuitarSet metadata stream operator."""
import ast
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
BASE=Path(__file__).parent
PREP=BASE/'executable-preparation'
OLD=ROOT/'.runtime/guitarset-eight-bar-development-preparation/executable-preparation/dispatch_once.py'

def main():
    raw=OLD.read_bytes()
    assert (len(raw),hashlib.sha256(raw).hexdigest())==(18148,'3b56ccfa626c003f7f04568fe90aa395597873bd99323d9ae2a9213e24ec4f32')
    text=raw.decode('utf-8')
    changes=[]
    def replace(old,new,count=1):
        nonlocal text
        assert text.count(old)==count,(old,text.count(old))
        text=text.replace(old,new);changes.append({'old':old,'new':new,'occurrences':count})
    replace('Root-only two whole-source GuitarSet calls and development assessment; no activation.', 'Root-only six fixed residual-voice recipes; diagnostic observations, no vocal-absence decision.')
    replace("HERE=Path('/tmp/djai-guitarset-eight-bar-214fbc00db56440da18451a32b9d3864')", "HERE=Path('/tmp/djai-residual-six-source-fc04eeee74b64617882a50dd8788725a')\nOUTPUT=Path('/tmp/djai-residual-six-fc04eeee74b64617882a50dd8788725a')\nCASES=('C1_guitar_only','C2_singing_only','C3_equal_RMS_singing','C4_minus20dB_singing','C5_damaged_accompaniment_same_voice','C6_minus20dB_Arabic_speech')")
    replace("SELF=Path('/tmp/dispatch_guitarset_eight_bar_once_214fbc00db56440da18451a32b9d3864.py')", "SELF=Path('/tmp/dispatch_residual_six_once_fc04eeee74b64617882a50dd8788725a.py')")
    for prefix,file in (('FREEZE','payload/SOURCE-FREEZE.json'),('MANIFEST','payload/COMMAND-MANIFEST.json'),('ARCHIVE','SOURCE6.zip')):
        b=(PREP/file).read_bytes()
        tree=ast.parse(text);values={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and isinstance(n.value,ast.Constant)}
        replace(f"{prefix}_BYTES={values[prefix+'_BYTES']}",f"{prefix}_BYTES={len(b)}")
        replace(f"{prefix}_SHA='{values[prefix+'_SHA']}'",f"{prefix}_SHA='{hashlib.sha256(b).hexdigest()}'")
    replace("freeze['schema']=='guitarset-eight-bar-executable-source-freeze-v1'", "freeze['schema']=='natural-residual-six-calibration-source-v1'")
    replace("freeze['row_count']==303 and len(freeze['owned_files'])==7 and len(freeze['external_files'])==296", "freeze['row_count']==312 and len(freeze['owned_files'])==5 and len(freeze['external_files'])==307")
    replace("assert freeze['candidate_root']==str(HERE)","assert freeze['candidate_root']==str(HERE) and freeze['output_root']==str(OUTPUT)")
    replace("len(rows)==8 and len({row['path'] for row in rows})==8", "len(rows)==6 and len({row['path'] for row in rows})==6")
    replace("len(z.infolist())==8", "len(z.infolist())==6")
    replace("plan['schema']=='guitarset-whole-source-assessment-command-v1' and plan['expected_arithmetic_controls']==5", "plan['schema']=='natural-residual-six-calibration-command-v1' and tuple(plan['expected_case_ids'])==CASES")
    replace("plan['attempt']=='214fbc00db56440da18451a32b9d3864'", "plan['attempt']=='fc04eeee74b64617882a50dd8788725a' and plan['diagnostic_output_root']==str(OUTPUT)")
    replace("assert plan['production_activation'] is False and plan['natural_acceptance'] is False", "assert plan['production_activation'] is False and plan['natural_acceptance'] is False and plan['vocal_absence_certified'] is False")
    replace("(plan['maximum_model_calls'],plan['maximum_beat_calls'],plan['maximum_voice_calls'],plan['renders'],plan['original_analysis_or_separation_calls'])==(2,2,0,0,0)", "(plan['maximum_model_calls'],plan['maximum_beat_calls'],plan['maximum_voice_calls'],plan['renders'],plan['separation_calls'])==(6,0,6,0,0)")
    replace("'members':32,'total_bytes':32*1024**2", "'members':48,'total_bytes':32*1024**2")
    replace("assert HERE.parent==Path('/tmp') and not os.path.lexists(HERE)", "assert HERE.parent==OUTPUT.parent==Path('/tmp') and not os.path.lexists(HERE) and not os.path.lexists(OUTPUT)")
    replace("str(HERE/'run_assessment.py')", "str(HERE/'run_calibration.py')")
    replace("'guitarset-eight-bar-dispatch-v1'", "'natural-residual-six-dispatch-v1'")
    replace("post={'rows':303,", "post={'rows':312,")
    replace("'guitarset-eight-bar-terminal-v1'", "'natural-residual-six-terminal-v1'")
    replace("len(metadata)<31", "len(metadata)<47")
    replace("fixed=[(HERE/leaf,leaf) for leaf in ('PREDICTIONS-SEALED.json','ASSESSMENT-RESULT.json','ASSESSMENT-ERROR.json')]", "fixed=[(OUTPUT/leaf,leaf) for leaf in ('RECIPES-SEALED.json','RESULT.json')]\n    if os.path.lexists(OUTPUT):graph_dirs[OUTPUT]=parents(OUTPUT)")
    replace("'original_assessment_did_not_publish_leaf'", "'original_calibration_did_not_publish_leaf'")
    old="""    if 'ASSESSMENT-RESULT.json' in metadata:
        value=json.loads(metadata['ASSESSMENT-RESULT.json'])
        assert value['schema']=='whole-guitarset-eight-bar-assessment-runner-v1'
        assert value['deadline_monotonic']==value['started_monotonic']+600 and value['analysis_deadline_monotonic']==value['started_monotonic']+510
        assert value['natural_acceptance'] is False and value['production_activation'] is False and value['renders']==0
        if value['status']=='complete_development_assessment_only':
            assert value['model_calls']==2 and value['arithmetic_controls']['passed']==5 and len(value['cases'])==2
            assert value['reference_timing_read_before_prediction_seal'] is False
            assert 'PREDICTIONS-SEALED.json' in metadata
    allowed=('job.json','job-status.json','beat-frontends.json','worker-error.json','worker-progress.json','worker.log')
    for kind in ('worker-0','worker-1'):
        folder=HERE/kind"""
    new="""    if 'RESULT.json' in metadata:
        value=json.loads(metadata['RESULT.json'])
        assert value['schema']=='natural-residual-six-calibration-result-v1'
        assert value['deadline_monotonic']==value['started_monotonic']+600 and value['analysis_deadline_monotonic']==value['started_monotonic']+510
        assert value['natural_acceptance'] is False and value['production_activation'] is False and value['vocal_absence_certified'] is False
        assert value['separation_calls']==0 and value['case_order']==list(CASES) and value['attempted_model_calls']<=6
        if value['status']=='complete_six_diagnostic_observations_only':
            assert value['attempted_model_calls']==value['completed_model_calls']==6 and len(value['cases'])==6
            assert [row['id'] for row in value['cases']]==list(CASES) and all(row['status']=='complete_diagnostic_only' for row in value['cases'])
            assert value['reference_metric_controls']['status']=='arithmetic_controls_passed' and value['final_full_source_model_input_reproof'] is True
            assert 'RECIPES-SEALED.json' in metadata
    allowed=('job.json','job-status.json','voice-activity.json','worker-error.json','worker-progress.json','worker.log')
    for kind in CASES:
        folder=OUTPUT/kind"""
    replace(old,new)
    replace("'guitarset-eight-bar-original-metadata-stream-v1'", "'natural-residual-six-original-metadata-stream-v1'")
    replace("assert len(metadata)<=32", "assert len(metadata)<=48")
    replace("GUITARSET_EIGHT_BAR_METADATA_BEGIN", "RESIDUAL_SIX_METADATA_BEGIN")
    replace("GUITARSET_EIGHT_BAR_METADATA_END", "RESIDUAL_SIX_METADATA_END")
    tree=ast.parse(text)
    old_functions={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
    functions={n.name:ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,ast.FunctionDef)}
    assert set(old_functions)==set(functions)
    assert all(functions[n]==old_functions[n] for n in functions if n!='main')
    output=text.encode('utf-8')
    with (PREP/'dispatch_once.py').open('xb') as f:f.write(output)
    undo=text
    for edit in reversed(changes):
        assert undo.count(edit['new'])==edit['occurrences']
        undo=undo.replace(edit['new'],edit['old'])
    assert undo.encode()==raw
    delta={'schema':'natural-residual-six-stream-source-delta-v1','original_reference':{'path':OLD.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},'changes':changes,'exact_reverse_to_original':True,'all_ten_helper_ASTs_exact':True,'no_invocation':True}
    with (PREP/'OPERATOR-DELTA.json').open('xb') as f:f.write((json.dumps(delta,indent=2,sort_keys=True)+'\n').encode())
    print(json.dumps({'path':str(PREP/'dispatch_once.py'),'bytes':len(output),'sha256':hashlib.sha256(output).hexdigest(),'helpers':len(functions)-1}))

if __name__=='__main__':main()
