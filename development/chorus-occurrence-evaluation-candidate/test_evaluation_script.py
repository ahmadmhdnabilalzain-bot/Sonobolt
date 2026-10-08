"""Execute the actual public scoring script; source bytes are identity-only synthetic fixtures."""
import hashlib
import json
from pathlib import Path
import runpy
import sys

import pytest

ROOT=Path(__file__).resolve().parents[2]
SCRIPT=ROOT/'scripts/evaluate_structure_pilot.py'


def sha(path):
 return hashlib.sha256(path.read_bytes()).hexdigest()


def case(tmp_path, *, alternate=False, uncertain=False):
 folder=tmp_path/'script-fixture';folder.mkdir()
 source=folder/'identity-source.bin';source.write_bytes(b'Synthetic source identity only; no music is decoded in this evaluator test.')
 ref=folder/'annotator1.txt';ref.write_text('0\tVerse\n1\tChorus\n3\tVerse\n5\tChorus\n7\tVerse\n12\tEnd',encoding='utf-8')
 annotations=[{'annotator':1,'path':str(ref),'sha256':sha(ref)}]
 if alternate:
  second=folder/'annotator2.txt';second.write_text('0\tVerse\n1\tChorus\n3\tVerse\n5\tChorus\n8\tVerse\n12\tEnd',encoding='utf-8')
  annotations.append({'annotator':2,'path':str(second),'sha256':sha(second)})
 manifest={'path':str(source),'sha256':sha(source),'annotations':annotations,
           'edition_note':'Synthetic identity fixture; no recording edition or model-quality claim.',
           'training_overlap':'not_applicable_synthetic'}
 manifest_path=folder/'manifest.json';manifest_path.write_text(json.dumps(manifest),encoding='utf-8')
 rows=[{'start_seconds':a,'end_seconds':b,'candidate_label':label,'raw_label':label}
       for a,b,label in [(0,1,'verse'),(1,3,'chorus'),(3,5,'verse'),(5,7,'chorus'),(7,12,'verse')]]
 if uncertain:rows[3]['candidate_label']=None
 prediction={'status':'complete','source_sha256':sha(source),'duration_seconds':12,'segments':rows}
 prediction_path=folder/'structure.json';prediction_path.write_text(json.dumps(prediction),encoding='utf-8')
 return {'source':source,'reference':ref,'manifest':manifest_path,'prediction':prediction_path,'output':folder/'evaluation.json'}


def run(monkeypatch, fixture, *options):
 monkeypatch.setattr(sys,'argv',[str(SCRIPT),str(fixture['manifest']),str(fixture['prediction']),str(fixture['output']),*map(str,options)])
 runpy.run_path(str(SCRIPT),run_name='__main__')
 return json.loads(fixture['output'].read_bytes())


def test_actual_script_saves_occurrence_metrics_alongside_existing_scores(monkeypatch,tmp_path):
 fixture=case(tmp_path)
 result=run(monkeypatch,fixture)
 assert result['status']=='development_comparison' and result['label_policy']=='guarded'
 assert result['source_sha256']==sha(fixture['source'])
 assert result['results'][0]['scores']['chorus_f1']==1
 selected=result['results'][0]['occurrence_evaluation']['selected']
 assert selected['occurrence_number']==2 and selected['status']=='matched'
 assert selected['end_error_seconds']==0
 assert result['selected_occurrence_number']==2 and result['selected_end_seconds'] is None
 saved=json.loads(fixture['output'].read_bytes())
 assert saved==result and result['prediction_sha256']==sha(fixture['prediction'])


def test_actual_script_preserves_separate_annotation_end_errors(monkeypatch,tmp_path):
 result=run(monkeypatch,case(tmp_path,alternate=True))
 assert [r['annotator'] for r in result['results']]==[1,2]
 first,second=[r['occurrence_evaluation']['selected'] for r in result['results']]
 assert first['reference_interval']['end_seconds']==7
 assert second['reference_interval']['end_seconds']==8
 assert first['end_error_seconds']==0 and second['end_error_seconds']==-1


def test_actual_default_guarded_policy_does_not_promote_unknown_raw_chorus(monkeypatch,tmp_path):
 result=run(monkeypatch,case(tmp_path,uncertain=True))
 occurrence=result['results'][0]['occurrence_evaluation']
 assert occurrence['prediction_count']==1
 assert occurrence['selected']['status']=='missing_prediction'
 assert result['label_policy']=='guarded'


def test_actual_explicit_raw_policy_is_separate_occurrence_diagnostic(monkeypatch,tmp_path):
 result=run(monkeypatch,case(tmp_path,uncertain=True),'--labels','raw')
 occurrence=result['results'][0]['occurrence_evaluation']
 assert occurrence['prediction_count']==2 and occurrence['selected']['status']=='matched'
 assert result['label_policy']=='raw'
 assert result['promotion_decision'].startswith('No promotion')


def test_actual_script_propagates_selected_observed_ordinal(monkeypatch,tmp_path):
 result=run(monkeypatch,case(tmp_path),'--occurrence-number','1')
 assert result['selected_occurrence_number']==1
 assert result['results'][0]['occurrence_evaluation']['selected']['reference_interval']=={'start_seconds':1,'end_seconds':3}


def test_actual_script_propagates_proposed_switch_end_without_threshold(monkeypatch,tmp_path):
 result=run(monkeypatch,case(tmp_path),'--selected-end-seconds','7.4')
 selected=result['results'][0]['occurrence_evaluation']['selected']
 assert result['selected_end_seconds']==7.4
 assert selected['end_error_seconds']==pytest.approx(.4)
 assert 'compliant' not in selected and 'passed' not in result


def test_actual_script_exports_unknown_ordinal_qualification(monkeypatch,tmp_path):
 fixture=case(tmp_path)
 fixture['reference'].write_text('0\tno_function\n.5\tVerse\n1\tChorus\n3\tVerse\n5\tChorus\n7\tVerse\n12\tEnd',encoding='utf-8')
 value=json.loads(fixture['manifest'].read_bytes());value['annotations'][0]['sha256']=sha(fixture['reference'])
 fixture['manifest'].write_text(json.dumps(value),encoding='utf-8')
 result=run(monkeypatch,fixture)
 assert result['results'][0]['occurrence_evaluation']['selected']['ordinal_is_qualified'] is False


def test_actual_script_rejects_changed_source_before_output_control(monkeypatch,tmp_path):
 fixture=case(tmp_path);fixture['source'].write_bytes(b'Changed original source')
 with pytest.raises(ValueError,match='identity mismatch'):run(monkeypatch,fixture)
 assert not fixture['output'].exists()


def test_actual_script_rejects_changed_reference_before_output_control(monkeypatch,tmp_path):
 fixture=case(tmp_path);fixture['reference'].write_text('0\tChorus\n12\tEnd',encoding='utf-8')
 with pytest.raises(ValueError,match='Reference changed'):run(monkeypatch,fixture)
 assert not fixture['output'].exists()


def test_actual_script_preserves_existing_output_control(monkeypatch,tmp_path):
 fixture=case(tmp_path);original=b'Preserved earlier evaluation';fixture['output'].write_bytes(original)
 with pytest.raises(ValueError,match='prior results are preserved'):run(monkeypatch,fixture)
 assert fixture['output'].read_bytes()==original
