"""Real parser/report contracts; no inference, audio or model boundary is simulated."""
import copy
import hashlib
import importlib.util
import os
from pathlib import Path

import pytest
from djai.contracts import validate_report

HERE=Path(__file__).resolve().parent
GOLD_ROOT=HERE.parents[1]/'benchmarks/chorus-occurrence-reference-fixtures'
SPEC=importlib.util.spec_from_file_location('djai._chorus_evaluation_candidate',HERE/'structure_evaluation.py')
subject=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(subject)
PINS={
 '1182-functions-1.txt':'7cc5b280ee91bb6c869d3231345221e54b00b59e2ae914fb93252c68908c8f41',
 '1078-functions-1.txt':'38173615c3fe94d8c167a8dbea03311df0265f78365b8f6e2149aaf8a387b210',
 '1078-functions-2.txt':'cff83581efde537af34310e19b8c273377ae23b5d86ecee1277034744f1c8ce0',
 '1054-functions-1.txt':'0a5be321ee0deef60c47a9c63a4cbc4c023036bba78819f1a40b56e9c8593f83',
 '1054-functions-2.txt':'06a294b1c2aaa26f05bfb10bd8496168e11b473dfab78ae5dc4e0a743d54c19d'}


GOLD=pytest.mark.skipif(os.environ.get('DJAI_CHORUS_REFERENCE_GOLD')!='1' or not all((GOLD_ROOT/name).is_file() for name in PINS), reason='Owned gold is outside Git; enable exact copied annotation fixtures explicitly.')

def text(name):
 raw=(GOLD_ROOT/name).read_bytes()
 assert hashlib.sha256(raw).hexdigest()==PINS[name]
 return raw.decode('utf-8')


def row(start,end,label,ordinal=None):
 return {'start_seconds':start,'end_seconds':end,'candidate_label':label,
         'raw_label':label or 'verse','alternatives':[{'label':label or 'verse','score':.8}],
         'status':'candidate' if label else 'uncertain','candidate_occurrence_number':ordinal}


def prediction(reference):
 return [row(r['start_seconds'],r['end_seconds'],
             None if set(r['labels']) & {'unknown','silence','start','end'} else r['labels'][0])
         for r in reference]


def report(rows,duration,sha='a'*64):
 result={'schema_version':'0.2.0','source':{'duration_seconds':duration,'sha256':sha},
         'analysis':{'rhythm':{'status':'unavailable','bpm':None,'beats_seconds':[]},
                     'structure':{'boundary_candidates':[]},'timbre':{'frames':[]},
                     'semantic_structure':{'source_sha256':sha,'vocabulary':['verse','chorus','intro','outro','bridge','interlude','inst','solo','post-chorus'],
                                           'segments':rows,'capability_status':'estimated'}},'evidence':[]}
 validate_report(result)
 return result


def simple():
 return subject.parse_function_reference('0\tVerse\n1\tChorus\n3\tVerse\n5\tChorus\n7\tVerse\n9\tChorus\n11\tVerse\n12\tEnd')


def test_existing_parser_and_function_metrics_remain_unchanged_control():
 reference=simple(); result=subject.evaluate_functions(reference,prediction(reference),12)
 assert result['functional_accuracy']==1 and result['chorus_f1']==1


@GOLD
def test_frozen_full_song_second_chorus_connected_to_validated_report():
 raw=text('1182-functions-1.txt');reference=subject.parse_function_reference(raw)
 bound=report(prediction(reference),177.293061224,'e63eca8c9f6a8b7da980ee16e9b7b4f243a610a21bf21ab72edac973bb9c1a44')
 before=copy.deepcopy(bound)
 result=subject.evaluate_function_reference(raw,bound)
 measured=result['occurrence_evaluation']; selected=measured['selected']
 assert result['source_sha256']==bound['source']['sha256']
 assert result['functional_evaluation']['chorus_f1']==1
 assert measured['reference_count']==3 and measured['prediction_count']==3
 assert selected['reference_interval']=={'start_seconds':75.990680272,'end_seconds':101.856530612}
 assert selected['status']=='matched' and selected['end_error_seconds']==0
 assert selected['ordinal_is_qualified'] is False  # explicit unknown passage before first annotated chorus
 assert bound==before


def test_adjacent_split_chorus_is_one_occurrence_despite_claimed_numbers():
 refs=simple();rows=prediction(refs)
 rows[1:2]=[row(1,2,'chorus',77),row(2,3,'chorus',78)]
 result=subject.evaluate_chorus_occurrences(refs,rows,12)
 assert result['prediction_count']==3
 assert result['selected']['prediction_interval']=={'start_seconds':5,'end_seconds':7}
 assert result['selected']['ordinal_is_qualified'] is True


def test_missing_middle_chorus_selects_wrong_observed_occurrence_despite_high_f1():
 refs=simple();rows=prediction(refs);rows[3]=row(5,7,'verse')
 existing=subject.evaluate_functions(refs,rows,12)
 assert existing['chorus_f1']>.79
 result=subject.evaluate_chorus_occurrences(refs,rows,12)
 assert result['missing_reference_occurrences']==[2]
 assert result['selected']['status']=='wrong_occurrence'
 assert result['selected']['matched_reference_occurrence_number']==3
 assert result['selected']['end_error_seconds']==4


def test_known_nonchorus_extra_shifts_observed_second_and_is_false_claim():
 refs=simple();rows=prediction(refs);rows[0]=row(0,.5,'chorus');rows.insert(1,row(.5,1,'verse'))
 result=subject.evaluate_chorus_occurrences(refs,rows,12)
 assert result['false_known_region_prediction_count']==1
 assert result['selected']['status']=='wrong_occurrence'
 assert result['selected']['matched_reference_occurrence_number']==1


def test_endpoint_error_has_no_invented_threshold_or_acceptance_boolean():
 refs=simple();rows=prediction(refs);rows[3]=row(5.25,6.5,'chorus')
 result=subject.evaluate_chorus_occurrences(refs,rows,12,selected_end_seconds=7.4)
 selected=result['selected']
 assert selected['start_error_seconds']==pytest.approx(.25)
 assert selected['end_error_seconds']==pytest.approx(.4)
 assert selected['absolute_end_error_seconds']==pytest.approx(.4)
 assert 'passed' not in result and 'compliant' not in selected


def test_no_second_prediction_is_distinct_from_wrong_occurrence():
 refs=simple();rows=[row(0,1,'verse'),row(1,3,'chorus'),row(3,12,None)]
 result=subject.evaluate_chorus_occurrences(refs,rows,12)
 assert result['selected']['status']=='missing_prediction'
 assert result['selected']['prediction_interval'] is None
 assert result['selected']['end_error_seconds'] is None


def test_unknown_prediction_gap_never_merges_or_qualifies_absolute_ordinal():
 refs=subject.parse_function_reference('0\tVerse\n1\tChorus\n5\tVerse\n6\tEnd')
 rows=[row(0,1,'verse'),row(1,2,'chorus'),row(2,3,None),row(3,5,'chorus'),row(5,6,'verse')]
 result=subject.evaluate_chorus_occurrences(refs,rows,6,occurrence_number=1)
 assert result['prediction_count']==2
 assert result['prediction_occurrences'][1]['ordinal_is_qualified'] is False


def test_unknown_reference_gap_cannot_be_erased_to_join_chorus_runs():
 refs=subject.parse_function_reference('0\tVerse\n1\tChorus\n2\tno_function\n3\tChorus\n5\tVerse\n6\tEnd')
 result=subject.evaluate_chorus_occurrences(refs,prediction(refs),6)
 assert result['reference_count']==2
 assert result['selected']['reference_interval']=={'start_seconds':3,'end_seconds':5}
 assert result['selected']['ordinal_is_qualified'] is False


@pytest.mark.parametrize('annotator',[1,2])
@GOLD
def test_owned_absence_control_excludes_unknown_tail_from_false_claims(annotator):
 raw=text(f'1078-functions-{annotator}.txt');refs=subject.parse_function_reference(raw)
 rows=prediction(refs);unknown=next(r for r in rows if r['candidate_label'] is None and r['end_seconds']-r['start_seconds']>10)
 unknown['candidate_label']='chorus'
 result=subject.evaluate_function_reference(raw,report(rows,refs[-1]['end_seconds']))['occurrence_evaluation']
 assert result['reference_count']==0
 assert result['false_known_region_prediction_count']==0
 assert result['unscorable_prediction_count']==1
 assert result['selected']['status']=='reference_unknown'


@GOLD
def test_false_chorus_in_owned_known_verse_is_counted_separately():
 refs=subject.parse_function_reference(text('1078-functions-1.txt'));rows=prediction(refs)
 next(r for r in rows if r['candidate_label']=='verse')['candidate_label']='chorus'
 result=subject.evaluate_chorus_occurrences(refs,rows,refs[-1]['end_seconds'])
 assert result['false_known_region_prediction_count']==1 and result['unscorable_prediction_count']==0


@GOLD
def test_frozen_alternate_annotations_remain_separate_and_postchorus_is_not_chorus():
 first=subject.parse_function_reference(text('1054-functions-1.txt'))
 second=subject.parse_function_reference(text('1054-functions-2.txt'))
 bound=report(prediction(first),179.562131519)
 a=subject.evaluate_function_reference(text('1054-functions-1.txt'),bound)['occurrence_evaluation']
 b=subject.evaluate_function_reference(text('1054-functions-2.txt'),bound)['occurrence_evaluation']
 assert a['reference_count']==3 and b['reference_count']==2
 assert a['selected']['reference_interval']['end_seconds']==99.075714285
 assert b['selected']['reference_interval']['end_seconds']==108.849977324
 assert b['selected']['end_error_seconds']==pytest.approx(-9.774263039)


def test_simultaneous_chorus_reference_labels_preserve_parser_membership():
 refs=subject.parse_function_reference('0\tVerse\n1\tChorus\n1\tSolo\n3\tVerse\n4\tEnd')
 result=subject.evaluate_chorus_occurrences(refs,[row(0,1,'verse'),row(1,3,'chorus'),row(3,4,'verse')],4,occurrence_number=1)
 assert result['reference_count']==1 and result['selected']['status']=='matched'


def test_missing_annotation_coverage_is_unknown_not_false_negative_gold():
 refs=subject.parse_function_reference('0\tVerse\n2\tEnd')
 result=subject.evaluate_chorus_occurrences(refs,[row(0,2,'verse'),row(2,4,'chorus')],4)
 assert result['unscorable_prediction_count']==1 and result['false_known_region_prediction_count']==0
 assert result['selected']['status']=='reference_unknown'


@pytest.mark.parametrize('damage',['source_identity','overlap','nonfinite','vocabulary'])
def test_connected_api_rejects_damaged_public_report_contract(damage):
 raw='0\tVerse\n1\tChorus\n2\tVerse\n3\tEnd';refs=subject.parse_function_reference(raw)
 bound=report(prediction(refs),3)
 semantic=bound['analysis']['semantic_structure']
 if damage=='source_identity':semantic['source_sha256']='b'*64
 elif damage=='overlap':semantic['segments'][1]['start_seconds']=.5
 elif damage=='nonfinite':semantic['segments'][0]['end_seconds']=float('nan')
 else:semantic['segments'][0]['candidate_label']='invented_function'
 with pytest.raises(ValueError):subject.evaluate_function_reference(raw,bound)


@pytest.mark.parametrize('option',[{'occurrence_number':True},{'occurrence_number':0},{'selected_end_seconds':float('inf')},{'selected_end_seconds':13}])
def test_selected_instruction_geometry_rejects_nonfinite_out_of_range_or_noninteger_values(option):
 refs=simple()
 with pytest.raises(ValueError):subject.evaluate_chorus_occurrences(refs,prediction(refs),12,**option)


def test_fully_known_no_chorus_reference_is_absent_not_unknown():
 refs=subject.parse_function_reference('0\tVerse\n2\tBridge\n4\tEnd')
 result=subject.evaluate_chorus_occurrences(refs,[row(0,4,'chorus')],4)
 assert result['selected']['status']=='reference_absent'
 assert result['false_known_region_prediction_count']==1
