"""Retained metadata replay controls; no recordings, models or ASR calls."""
import copy
import json
from pathlib import Path
import pytest
import test_labelled_match as T
import replay_word_boundary as C

def setup(tmp_path):
    case=tmp_path/'case';(case/'analysis/common').mkdir(parents=True);(case/'transcription/job').mkdir(parents=True)
    old=T.descriptor([('verse',1,['sunrise skyline','gentle rain follows'])]);new=T.with_alias(copy.deepcopy(old));row=T.analysis([(10,'sun rise skyline'),(12,'gentle rain follows')]);raw=case/'transcription/job/pipeline-controlled.json';raw.write_bytes(row['raw_bytes']);(raw.parent/'lyrics.json').write_bytes(b'{}');original={'bytes':99,'sha256':'a'*64};vocal={'bytes':100,'sha256':'b'*64}
    op=tmp_path/'old.json';np=tmp_path/'new.json';C.save(op,old);C.save(np,new)
    a=T.run(old,[row]);C.save(case/'SECTION-ALIGNMENT.json',a)
    n={'schema':'playlist24-common-rate-admission-v1','status':'seven_common_rate_files_equal_length','common_frames':4410000,'sample_rate_hz':44100,'channels':2,'files':{'source':{'input_identity':original,'native_geometry':{'frames':4800000,'sample_rate_hz':48000,'channels':2}},'vocals':{'output_identity':vocal}}};C.save(case/'analysis/common/NORMALIZATION-RESULT.json',n)
    q={'order':25,'status':'full_song_ASR_complete_labelled_candidates','original_source':original,'original_native_geometry':n['files']['source']['native_geometry'],'vocal_stem_source':vocal,'shared_native_frames':4410000,'sample_rate_hz':44100,'normalization_identity':C.identity(case/'analysis/common/NORMALIZATION-RESULT.json'),'section_alignment_identity':C.identity(case/'SECTION-ALIGNMENT.json'),'descriptor_identity':C.identity(op),'transcription_identity':C.identity(raw),'genuine_public_vocal_gate_used':True,'ASR_prompt_supplied':False,'all_observed_inputs_unchanged_before_cleanup':True};C.save(case/'GENERIC-LYRICS-RESULT.json',q)
    expected=tmp_path/'pins.json';C.save(expected,{'schema':'playlist24-original-source-pins-v1','files':[dict(original,order=25)]});return case,op,np,expected,raw

def test_replay_bound_old_unresolved_then_supported_alias_without_editing_inputs(tmp_path,monkeypatch):
    for key in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(key,raising=False)
    case,old,new,expected,raw=setup(tmp_path);before=raw.read_bytes();q=C.replay(case,old,new,tmp_path/'out',expected)
    assert q['status']=='word_boundary_replay_complete' and q['old_first_main_status']=='unresolved' and q['selected_main_section']['start_word_interval_frames']==[441000,449820]
    assert raw.read_bytes()==before and q['all_inputs_unchanged'] is True and q['renderer_activation'] is False
    assert q['input_identities']['raw_ASR']==C.identity(raw) and json.loads((tmp_path/'out/SECTION-ALIGNMENT.json').read_bytes())['sections'][0]['selected_candidate']['alias_opening_has_later_canonical_full_line_support'] is True

def test_wrong_source_extra_reference_delta_and_postmatch_mutation_refuse(tmp_path,monkeypatch):
    for fault in ('source','reference','mutation'):
        d=tmp_path/fault;d.mkdir();case,old,new,expected,raw=setup(d)
        if fault=='source':p=case/'GENERIC-LYRICS-RESULT.json';q=C.read(p);q['original_source']['sha256']='f'*64;p.write_text(json.dumps(q))
        elif fault=='reference':q=C.read(new);q['reference_id']='unrelated';new.write_text(json.dumps(q))
        else:
            actual=C.M.match_labelled
            def mutate(*args,**kwargs):result=actual(*args,**kwargs);raw.write_bytes(b'changed ASR');return result
            monkeypatch.setattr(C.M,'match_labelled',mutate)
        q=C.replay(case,old,new,d/'out',expected);assert q['status']=='word_boundary_replay_refused' and not (d/'out/SECTION-ALIGNMENT.json').exists()
        if fault=='mutation':assert q['phase']=='input_readback'
